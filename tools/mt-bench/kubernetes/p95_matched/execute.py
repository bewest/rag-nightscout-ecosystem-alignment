"""Run one arm of the matched 1k read-latency comparison on the two prepaid workers, then clean up.

    python3 -B execute.py arm-a --out <artifact dir> --release <lane C release record>
    python3 -B execute.py arm-b --out <artifact dir> --release <lane C release record>

Arm A first. It fixes the shared anchor (<out>/matched-anchor.json); arm B refuses to start without it, more
than 20 h after it (the seeder's 24 h clinical window), or concurrently with arm A. Each arm owns one new namespace
(ns-synth-p95m-<arm>) and the run label nightscout.org/run-id=p95m-<arm>; cleanup is unconditional.

Stages (each timestamped in <arm>/stages.jsonl):
  guard -> live fit -> namespace, pull secret, seeded secrets -> provision Job -> serving roles -> roster (primer)
  -> API seed through a loopback edge forward (identical generator, seed and anchor in both arms) -> census
  -> settle (evaluator pending 0 for 30 s) -> VACUUM (ANALYZE) -> settle -> evaluator CPU window (600 s)
  -> evaluator window reads -> HTTP reads (probe Pod) -> 288-treatment write/resend lock hold -> sizes -> cleanup.
"""
import argparse
import contextlib
import json
import os
from pathlib import Path
import random
import re
import signal
import socket
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
KUBE = HERE.parent
M7 = KUBE.parent / 'm7-joined'
sys.path[:0] = [str(KUBE), str(M7)]
import fixture  # noqa: E402
import kube_adapter  # noqa: E402
import resource_budget as budget  # noqa: E402
import run_cleanup  # noqa: E402

os.umask(0o077)
CONTEXT = 'do-sfo2-do-helloworld'
BIG = 'bigger-tenant-runners-3jmrn8'
SMALL = 'additional-apps-3jmx4l'
PULL = 'k1-private-registry'
ARTIFACTS = Path('/mnt/data/nightscout-workspace/artifacts')
DEPLOY_REPO = Path(os.environ.get('P95_DEPLOY_REPO', '/mnt/data/nightscout-workspace/worktrees/deploy/p95-1k-matched-20261126'))
SPEC = ARTIFACTS / 'bulk-fixture-20261125/prepaid/one1k/spec.json'   # the prepaid 1k generator spec, anchor added
STEP_MS = 300_000
DEADLINES = dict(setup=2700, seed=5400, settle=2700, cpu_window=600, reads=2400, arm=4 * 3600)
REPEATS = 3
LOCK_TENANTS = 10
POLL_SECONDS = 8


class Stop(Exception):
    """A stop condition from the runbook: record it, clean up, report."""


def now():
    return time.time()


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def stage(folder, name, **detail):
    with (folder / 'stages.jsonl').open('a') as handle:
        handle.write(json.dumps(dict(at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), t=now(), stage=name, **detail)) + '\n')
    print(name, json.dumps(detail)[:300], flush=True)


def kubectl(args, *, stdin=None, seconds=60, binary=False):
    result = subprocess.run(['kubectl', '--context', CONTEXT, *args], input=stdin, text=not binary,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=seconds)
    if result.returncode:
        raise RuntimeError(f'kubectl {" ".join(args[:4])} failed: {(result.stderr or "")[-400:]}')
    return result.stdout


# ---------------------------------------------------------------------------------------------- guards

def guard(arm, out, release):
    if not release.is_file() or not release.resolve().is_relative_to(ARTIFACTS):
        raise Stop('GUARD_RELEASE_RECORD: need the lane C worker release record under the artifact root')
    # Read-only: any other synthetic namespace with Pods on either worker means the workers are still held.
    pods = json.loads(kubectl(['get', 'pods', '-A', '-o', 'json'], seconds=90))['items']
    held = sorted({p['metadata']['namespace'] for p in pods
                   if p['spec'].get('nodeName') in (BIG, SMALL) and p['metadata']['namespace'].startswith('ns-synth-')
                   and p['status'].get('phase') not in ('Succeeded', 'Failed')})
    if held:
        raise Stop(f'GUARD_WORKERS_HELD: {held}')
    other = 'arm-b' if arm == 'arm-a' else 'arm-a'
    if kubectl(['get', 'namespace', f'ns-synth-p95m-{other}', '--ignore-not-found', '-o', 'name']).strip():
        raise Stop('GUARD_OTHER_ARM_LIVE: arms never run concurrently')
    if arm == 'arm-b':
        anchor = out / 'matched-anchor.json'
        if not anchor.is_file() or not (out / 'arm-a/results/http.json').is_file():
            raise Stop('GUARD_ARM_A_INCOMPLETE: arm B needs arm A results and its anchor')
        age = now() * 1000 - json.loads(anchor.read_bytes())['anchorUnixMs']
        if age > 20 * 3600 * 1000:
            raise Stop('GUARD_ANCHOR_STALE: re-run both arms with a new anchor')
    fit = json.loads((out / arm / 'fit.json').read_bytes())
    if not fit['ready']:
        raise Stop('GUARD_ARM_NOT_READY: arm B needs its built image (prepare.py --arm-b-image)')


def live_fit(folder):
    requested = json.loads((folder / 'fit.json').read_bytes())['requested']
    result = {}
    for name in (BIG, SMALL):
        node = json.loads(kubectl(['get', 'node', name, '-o', 'json']))
        conditions = {row['type']: row['status'] for row in node['status']['conditions']}
        if (conditions.get('Ready') != 'True' or node['spec'].get('unschedulable') or node['spec'].get('taints') or
                any(conditions.get(k) != 'False' for k in ('DiskPressure', 'MemoryPressure', 'PIDPressure'))):
            raise Stop(f'FIT_WORKER_UNAVAILABLE: {name} {conditions} {node["spec"].get("taints")}')
        alloc = node['status']['allocatable']
        remaining = {key: budget.quantity(alloc[res], res == 'cpu', kube_adapter.need) for res, key in budget.DIMENSIONS}
        pods = json.loads(kubectl(['get', 'pods', '-A', '--field-selector', f'spec.nodeName={name}', '-o', 'json']))
        for pod in pods['items']:
            if pod['status'].get('phase') in ('Succeeded', 'Failed'):
                continue
            spec = pod['spec']
            for container in spec['containers'] + spec.get('initContainers', []):
                requests = container.setdefault('resources', {}).setdefault('requests', {})
                for res, _ in budget.DIMENSIONS:
                    requests.setdefault(res, '0')
            for key, value in budget.pod_budget(spec, budget.REQUESTS, kube_adapter.need).items():
                remaining[key] -= value
        result[name] = {'available': remaining, 'requests': requested[name],
                        'slack': {k: remaining[k] - v for k, v in requested[name].items()}}
    write(folder / 'live-fit.json', result)
    if any(v < 0 for n in result.values() for v in n['slack'].values()):
        raise Stop('FIT_REFUSED: the released placement cannot fit the rendered requests')


def pressure_check():
    for name in (BIG, SMALL):
        node = json.loads(kubectl(['get', 'node', name, '-o', 'json']))
        bad = [row['type'] for row in node['status']['conditions']
               if row['type'] in ('MemoryPressure', 'DiskPressure', 'PIDPressure') and row['status'] != 'False']
        if bad:
            raise Stop(f'WORKER_PRESSURE: {name} {bad}')


# ---------------------------------------------------------------------------------------------- helpers

class Namespace:
    def __init__(self, namespace):
        self.namespace = namespace

    def __call__(self, args, **opts):
        return kubectl(['-n', self.namespace, *args], **opts)

    def sql(self, query, seconds=600):
        return self(['exec', '-i', 'postgres-0', '-c', 'postgres', '--', 'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U',
                     'postgres', '-d', 'nightscout_compose_test', '-At', '-F', '\t'], stdin=query, seconds=seconds)

    def metrics(self, pod, port=19002):
        script = f"fetch('http://127.0.0.1:{port}/metrics').then(r=>r.text()).then(t=>process.stdout.write(t))"
        return self(['exec', pod, '-c', pod.rsplit('-', 1)[0], '--', 'node', '-e', script], seconds=30)


def parse_metrics(text):
    rows = {}
    for line in text.splitlines():
        if not line or line.startswith('#'):
            continue
        match = re.match(r'([a-zA-Z_:][a-zA-Z0-9_:]*)(\{[^}]*\})?\s+([-+0-9.eEInfa]+)', line)
        if match:
            rows[(match[1], match[2] or '')] = float(match[3])
    return rows


def evaluator_sample(ns, slices=2):
    sample = {'t': now(), 'slices': {}}
    for i in range(slices):
        rows = parse_metrics(ns.metrics(f'evaluator-{i}'))
        pick = lambda name, phase=None: sum(v for (n, labels), v in rows.items()
                                            if n == name and (phase is None or f'phase="{phase}"' in labels))
        sample['slices'][i] = {
            'cpuSeconds': pick('process_cpu_seconds_total'), 'pendingTenants': pick('nightscout_evaluator_pending_tenants'),
            'queuedCycles': pick('nightscout_evaluator_queued_cycles'), 'residents': pick('nightscout_evaluator_resident_tenants'),
            **{f'{p}Count': pick('nightscout_evaluator_phase_seconds_count', p) for p in ('acquisition', 'time', 'begin', 'completion')},
            **{f'{p}Sum': pick('nightscout_evaluator_phase_seconds_sum', p) for p in ('acquisition', 'time', 'begin', 'completion')}}
    return sample


def settle(ns, folder, deadline, label):
    """Writer-driven backlog cleared: evaluator pending tenants 0 on every slice for 30 s (decision
    catchup-gate-short-confirmation). Time cycles keep running at 1k (queued cycles are recorded, not gated): with
    NS_EVALUATOR_RESIDENT_MAX=96 per slice most time cycles are cold. Not reaching it is recorded, not fatal; the
    scorer qualifies every read of an unsettled arm."""
    quiet_since, samples, began = None, [], now()
    while now() < deadline:
        pressure_check()
        sample = evaluator_sample(ns)
        samples.append(sample)
        if sum(s['pendingTenants'] for s in sample['slices'].values()) == 0:
            quiet_since = quiet_since or sample['t']
            if sample['t'] - quiet_since >= 30:
                break
        else:
            quiet_since = None
        time.sleep(10)
    settled = bool(quiet_since) and samples[-1]['t'] - quiet_since >= 30
    summary = dict(label=label, settled=settled, seconds=round(now() - began, 1),
                   lastPending=sum(s['pendingTenants'] for s in samples[-1]['slices'].values()),
                   lastQueued=sum(s['queuedCycles'] for s in samples[-1]['slices'].values()))
    write(folder / f'settle-{label}.json', dict(summary, samples=samples))
    return summary


@contextlib.contextmanager
def edge_forward(ns, folder):
    """Loopback forward to the edge Service for the seeder (edge_base admits only 127.0.0.1); restarted if it dies."""
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    stop = threading.Event()
    log = (folder / 'edge-forward.log').open('a')

    def supervise():
        while not stop.is_set():
            proc = subprocess.Popen(['kubectl', '--context', CONTEXT, '-n', ns.namespace, 'port-forward',
                                     'svc/edge', f'{port}:8080', '--address', '127.0.0.1'], stdout=log, stderr=log)
            while proc.poll() is None and not stop.is_set():
                time.sleep(1)
            if proc.poll() is None:
                proc.terminate()
                proc.wait(10)
            elif not stop.is_set():
                log.write(f'forward exited {proc.returncode} at {now()}, restarting\n')
                time.sleep(2)

    thread = threading.Thread(target=supervise, daemon=True)
    thread.start()
    for _ in range(60):
        with contextlib.suppress(OSError), socket.create_connection(('127.0.0.1', port), 1):
            break
        time.sleep(1)
    try:
        yield f'http://127.0.0.1:{port}'
    finally:
        stop.set()
        thread.join(15)
        log.close()


def discover_tables(sql):
    """The seeder's clinical relations, admitting views: lean entries and treatments are logical views over their
    physical rows with the same tenant_id and doc columns (core lib/storage/lean-clinical-layout.js)."""
    raw = sql("""SELECT c.relname, n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind IN ('r','p','v') AND n.nspname LIKE 'nsdemo%'
          AND c.relname IN ('entries','devicestatus','treatments','profile');""")
    found = {}
    for line in raw.splitlines():
        rel, nsp = line.split('\t')
        if rel in found:
            raise Stop('SEED_TABLE_AMBIGUOUS')
        found[rel] = '"' + nsp + '"."' + rel + '"'
    if set(found) != {'entries', 'devicestatus', 'treatments', 'profile'}:
        raise Stop('SEED_TABLES')
    return found


def seed(ns, folder, roster, anchor):
    """Identical generator, seed and anchor in both arms, through the product API (looping_history_v2)."""
    import looping_history_v2 as g
    import populated_history as h
    original = h._tables
    h._tables = discover_tables
    spec = dict(json.loads(SPEC.read_bytes()), anchorUnixMs=anchor)
    g.validate(spec)
    write(folder / 'spec.json', spec)
    try:
        with edge_forward(ns, folder) as base:
            began = time.monotonic()
            result = g.run(spec, roster, base, ns.sql, now() + DEADLINES['seed'], 0)
            result['wallSeconds'] = time.monotonic() - began
    finally:
        h._tables = original
    tenants = result.pop('tenants', None)
    write(folder / 'seed.json', dict(result, tenantCount=len(tenants or [])))
    return result


def probe_pod(ns, inventory, image, folder):
    """A long-lived Pod in the arm's app image on the larger worker, holding the probe scripts and the private roster."""
    files = {name: (HERE / name).read_text() for name in ('probe_http.cjs',)}
    ns(['create', 'configmap', 'p95-probe', *[f'--from-file={k}={HERE / k}' for k in files]])
    ns(['create', 'secret', 'generic', 'p95-roster', '--from-file=roster.json=' + str(folder / 'roster.private.json')])
    label = {'app.kubernetes.io/component': 'p95-probe', 'nightscout.org/run-id': inventory['runId']}
    hardened = {'runAsUser': 1000, 'runAsGroup': 1000, 'runAsNonRoot': True, 'readOnlyRootFilesystem': True,
                'allowPrivilegeEscalation': False, 'capabilities': {'drop': ['ALL']}}
    pod = {'apiVersion': 'v1', 'kind': 'Pod', 'metadata': {'name': 'p95-probe', 'labels': label},
           'spec': {'nodeSelector': {'kubernetes.io/hostname': BIG}, 'restartPolicy': 'Never',
                    'imagePullSecrets': [{'name': PULL}], 'automountServiceAccountToken': False,
                    'containers': [{'name': 'probe', 'image': image, 'workingDir': '/tmp',
                                    'command': ['node', '-e', 'setInterval(() => {}, 1 << 30)'],
                                    'resources': {'requests': {'cpu': '100m', 'memory': '192Mi', 'ephemeral-storage': '64Mi'}},
                                    'securityContext': hardened,
                                    'volumeMounts': [{'name': 'probe', 'mountPath': '/probe'}, {'name': 'roster', 'mountPath': '/roster'},
                                                     {'name': 'out', 'mountPath': '/out'}, {'name': 'tmp', 'mountPath': '/tmp'}]}],
                    'volumes': [{'name': 'probe', 'configMap': {'name': 'p95-probe'}},
                                {'name': 'roster', 'secret': {'secretName': 'p95-roster'}},
                                {'name': 'out', 'emptyDir': {'sizeLimit': '32Mi'}}, {'name': 'tmp', 'emptyDir': {'sizeLimit': '16Mi'}}]}}
    ns(['create', '-f', '-'], stdin=json.dumps(pod))
    ns(['wait', '--for=condition=Ready', 'pod/p95-probe', '--timeout=300s'], seconds=320)


def lock_hold(ns, roster, anchor, folder):
    """Clock-row hold for one 288-treatment v1 write and its resend, read server-side: a DO loop in the database
    tries FOR KEY SHARE NOWAIT on the tenant's tenant_write_clock row (the writer holds FOR UPDATE until COMMIT) and
    reports each unavailable span. Its own lock is released every iteration (COMMIT); both arms carry it equally."""
    # probe_http.cjs indexes the host-sorted roster; use the same order here.
    ordered = sorted(roster, key=lambda r: r['host'])
    trials = []
    for index, tenant in enumerate(ordered[:LOCK_TENANTS]):
        if not re.fullmatch('[0-9a-f-]{36}', tenant['id']):
            raise Stop('LOCK_TENANT_ID')
        for mode in ('write', 'resend'):
            poller = f"""DO $$
DECLARE deadline timestamptz := clock_timestamp() + interval '{POLL_SECONDS} seconds'; got boolean; busy boolean := false;
  started timestamptz; first timestamptz; spans int := 0;
BEGIN
  LOOP
    EXIT WHEN clock_timestamp() > deadline;
    BEGIN
      PERFORM 1 FROM nsdemo_clock.tenant_write_clock WHERE tenant_id = '{tenant['id']}'::uuid FOR KEY SHARE NOWAIT;
      got := true;
    EXCEPTION WHEN lock_not_available THEN got := false;
    END;
    IF NOT got AND NOT busy THEN busy := true; started := clock_timestamp();
    ELSIF got AND busy THEN busy := false; spans := spans + 1;
      RAISE NOTICE 'P95HOLD %', round(extract(epoch FROM clock_timestamp() - started)::numeric * 1000, 3);
    END IF;
    COMMIT;
  END LOOP;
  IF busy THEN RAISE NOTICE 'P95HOLD_OPEN'; END IF;
END $$;"""
            proc = subprocess.Popen(['kubectl', '--context', CONTEXT, '-n', ns.namespace, 'exec', '-i', 'postgres-0', '-c',
                                     'postgres', '--', 'psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-U', 'postgres', '-d',
                                     'nightscout_compose_test'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True)
            proc.stdin.write(poller)
            proc.stdin.close()
            time.sleep(2)
            client = json.loads(ns(['exec', 'p95-probe', '--', 'node', '/probe/probe_http.cjs', 'write', '/roster/roster.json',
                                    str(anchor), str(index), str(index), mode], seconds=120).strip().splitlines()[-1])
            _, err = proc.communicate(timeout=POLL_SECONDS + 60)
            holds = [float(x) for x in re.findall(r'P95HOLD ([0-9.]+)', err)]
            trials.append(dict(tenant=index, mode=mode, client=client, holdsMs=holds, open='P95HOLD_OPEN' in err,
                               pollerExit=proc.returncode))
    write(folder / 'results/lock-hold.json', trials)
    return trials


def sizes(ns, folder):
    rows = ns.sql("""SELECT n.nspname, c.relname, c.relkind, pg_total_relation_size(c.oid), coalesce(s.n_live_tup, 0)
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace LEFT JOIN pg_stat_user_tables s ON s.relid=c.oid
        WHERE n.nspname LIKE 'nsdemo%' AND c.relkind IN ('r','p','m') ORDER BY 4 DESC;""")
    data = [dict(zip(('schema', 'relation', 'kind', 'totalBytes', 'liveRows'), line.split('\t'))) for line in rows.splitlines()]
    write(folder / 'results/relation-sizes.json', data)


# ---------------------------------------------------------------------------------------------- run

def run(arm, out):
    folder = out / arm
    inventory = json.loads((folder / 'inventory.json').read_bytes())
    inputs = json.loads((folder / 'inputs.json').read_bytes())
    manifests = json.loads((folder / 'manifest.json').read_bytes())['items']
    namespace, run_id, image = inputs['namespace'], inputs['runId'], inputs['images']['app']
    (folder / 'results').mkdir(exist_ok=True)
    ns = Namespace(namespace)
    kube = ['kubectl', '--context', CONTEXT, '-n', namespace]
    arm_deadline = now() + DEADLINES['arm']
    setup_deadline = now() + DEADLINES['setup']

    def create(items):
        if items:
            ns(['create', '-f', '-'], stdin=json.dumps({'apiVersion': 'v1', 'kind': 'List', 'items': items}), seconds=120)

    def wait(workload, job=False):
        seconds = int(setup_deadline - now())
        if seconds <= 0:
            raise Stop('SETUP_DEADLINE')
        command = ['wait', '--for=condition=complete', workload] if job else ['rollout', 'status', workload]
        ns([*command, f'--timeout={seconds}s'], seconds=seconds + 15)

    cleanup_required = False
    try:
        if kubectl(['get', 'namespace', namespace, '--ignore-not-found', '-o', 'name']).strip():
            raise Stop('NAMESPACE_EXISTS: choose a new run id')
        cleanup_required = True
        stage(folder, 'apply', namespace=namespace, image=image)
        create([o for o in manifests if o['kind'] == 'Namespace'])
        create([o for o in manifests if o['kind'] == 'ClusterRoleBinding'])
        pull = subprocess.check_output(['doctl', 'registry', 'docker-config', '--context', 'default', '--expiry-seconds',
                                        str(DEADLINES['arm'] + 1800), '--read-write=false', '--http-retry-max', '0'],
                                       text=True, timeout=45)
        ns(['create', 'secret', 'generic', PULL, '--type=kubernetes.io/dockerconfigjson',
            '--from-file=.dockerconfigjson=/dev/stdin', '-o', 'name'], stdin=pull)
        del pull
        env = {k: v for k, v in os.environ.items() if k not in ('NS_EVALUATOR_WORKERS', 'NS_INPUT_TRANSPORT')}
        env.update(inventory['seed']['environment'], NS_KUBE_CONTEXT=CONTEXT, NS_RUN_ID=run_id)
        deploy = json.loads((folder / 'fit.json').read_bytes())['source']['deploy']
        secrets = subprocess.run(['git', '-C', DEPLOY_REPO, 'show', f'{deploy}:bindings/kubernetes/scripts/secrets.sh'],
                                 check=True, stdout=subprocess.PIPE).stdout
        script = folder / 'secrets.sh'
        script.write_bytes(secrets)
        subprocess.run(['bash', script, 'seed', namespace, image], env=env, check=True, timeout=120,
                       stdout=subprocess.DEVNULL)
        primer = next(o for o in manifests if o['kind'] == 'Job' and o['metadata']['name'] == 'primer')
        serving = [o for o in manifests if o['kind'] == 'Deployment' or (o['kind'] == 'StatefulSet' and o['metadata']['name'] == 'evaluator')]
        foundation = [o for o in manifests if o not in serving and o is not primer and o['kind'] not in ('Namespace', 'ClusterRoleBinding')]
        create(foundation)
        wait('job/provision', job=True)
        stage(folder, 'provisioned')
        create(serving)
        for name in ('deployment/admin', 'deployment/tenant-admin', 'deployment/api', 'deployment/edge'):
            wait(name)
        roster, _ = fixture.read_roster(kube, primer, inventory, folder / 'prime', 1000, setup_deadline, 'pod')
        (folder / 'roster.private.json').write_text(json.dumps(roster))
        wait('statefulset/evaluator')
        pod = json.loads(ns(['get', 'pod', 'postgres-0', '-o', 'json']))
        if pod['spec']['nodeName'] != BIG:
            raise Stop('PLACEMENT_POSTGRES')
        placement = {p['metadata']['name']: p['spec'].get('nodeName') for p in json.loads(ns(['get', 'pods', '-o', 'json']))['items']}
        write(folder / 'placement.json', placement)
        stage(folder, 'serving', tenants=len(roster), placement=placement)

        anchor_file = out / 'matched-anchor.json'
        if arm == 'arm-a':
            anchor = int(now() * 1000) // STEP_MS * STEP_MS
            write(anchor_file, {'anchorUnixMs': anchor, 'fixedBy': arm, 'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())})
        else:
            anchor = json.loads(anchor_file.read_bytes())['anchorUnixMs']
        stage(folder, 'seed-start', anchor=anchor, offsetMs=int(now() * 1000) - anchor)
        result = seed(ns, folder, roster, anchor)
        stage(folder, 'seeded', rows=result.get('rows'), logicalSha256=result.get('logicalSha256'), wallSeconds=result['wallSeconds'])
        if arm == 'arm-b':
            reference = json.loads((out / 'arm-a/seed.json').read_bytes())
            if (reference.get('logicalSha256'), reference.get('rows')) != (result.get('logicalSha256'), result.get('rows')):
                raise Stop('CORPUS_MISMATCH: arm B census differs from arm A')

        settled = [settle(ns, folder, min(arm_deadline, now() + DEADLINES['settle']), 'seed')]
        stage(folder, 'settle-1', **settled[-1])
        began = time.monotonic()
        ns.sql('VACUUM (ANALYZE);', seconds=1800)
        stage(folder, 'vacuum-analyze', seconds=time.monotonic() - began)
        settled.append(settle(ns, folder, min(arm_deadline, now() + DEADLINES['settle']), 'vacuum'))
        stage(folder, 'settle-2', **settled[-1])
        write(folder / 'results/settle.json', {'settled': all(x['settled'] for x in settled), 'gates': settled})

        first = evaluator_sample(ns)
        time.sleep(DEADLINES['cpu_window'])
        last = evaluator_sample(ns)
        write(folder / 'results/evaluator-cpu.json', {'first': first, 'last': last, 'anchorOffsetMs': int(first['t'] * 1000) - anchor})
        stage(folder, 'evaluator-cpu-window')

        tenants = ','.join(sorted(r['id'] for r in roster))
        window = ns(['exec', '-i', 'evaluator-0', '-c', 'evaluator', '--', 'node', '-', str(anchor), str(REPEATS), tenants],
                    stdin=(HERE / 'probe_window.cjs').read_text(), seconds=DEADLINES['reads'])
        (folder / 'results/window.json').write_text(window)
        stage(folder, 'window-reads')

        probe_pod(ns, inventory, image, folder)
        ns(['exec', 'p95-probe', '--', 'node', '/probe/probe_http.cjs', 'reads', '/roster/roster.json', str(anchor),
            str(REPEATS), '/out/http.json'], seconds=DEADLINES['reads'])
        (folder / 'results/http.json').write_text(ns(['exec', 'p95-probe', '--', 'cat', '/out/http.json'], seconds=120))
        stage(folder, 'http-reads')
        after = evaluator_sample(ns)
        write(folder / 'results/evaluator-after-reads.json', after)

        lock_hold(ns, roster, anchor, folder)
        stage(folder, 'lock-hold')
        sizes(ns, folder)
        stage(folder, 'complete')
    finally:
        if cleanup_required:
            try:
                result = run_cleanup.cleanup(lambda args: kubectl(args, seconds=180), namespace, run_id)
                write(folder / 'absence.json', result)
                stage(folder, 'cleanup', absent=True)
            except Exception as error:  # noqa: BLE001 - recorded, then re-raised by the caller
                stage(folder, 'cleanup-failed', error=str(error)[:300])
                raise


def stop(signum, frame):
    raise Stop(f'INTERRUPTED_{signum}')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('arm', choices=('arm-a', 'arm-b'))
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--release', type=Path, required=True)
    args = cli.parse_args()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    folder = args.out / args.arm
    if (folder / 'absence.json').exists() or (folder / 'roster.private.json').exists():
        raise SystemExit('This arm was entered before: re-render with a new run id or move its outputs aside')
    try:
        guard(args.arm, args.out, args.release)
        live_fit(folder)
        run(args.arm, args.out)
    except Stop as error:
        stage(folder, 'stopped', reason=str(error))
        raise SystemExit(f'STOPPED: {error}')
