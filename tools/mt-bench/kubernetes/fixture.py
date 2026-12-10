"""Collect synthetic DATA credentials using the rendered deployment and its private Services."""
import json
import math
from pathlib import Path
import subprocess
import time

import kube_retry


def reader_pod(job, inventory, location, seconds):
    template = job['spec']['template']
    spec = template['spec']
    primer, = spec['containers']
    state = next(v for v in spec['volumes'] if v['name'] == 'client-state')
    results = inventory['results']['primer']
    if results['file'] != 'tenants.json' or primer['name'] != 'primer':
        raise RuntimeError('K8S_FIXTURE_RESULTS_CHANGED')
    reader = {key: primer[key] for key in ('image', 'imagePullPolicy', 'securityContext', 'resources')}
    reader.update(name='reader', command=['node', '-e', 'setTimeout(() => {}, %d)' % (max(120, seconds) * 1000)],
                  volumeMounts=[{'name': 'client-state', 'mountPath': '/results', 'readOnly': True}])
    pod = {'apiVersion': 'v1', 'kind': 'Pod',
           'metadata': {**template['metadata'], 'generateName': 'fixture-reader-', 'namespace': inventory['namespace']},
           # The reader's node PID 1 ignores SIGTERM: a 1 s grace lets read_roster's 15 s delete finish before
           # the observe census, which refuses a Pod without a rendered controller (K8S_POD_CONTROLLER).
           'spec': {**spec, 'containers': [reader], 'activeDeadlineSeconds': seconds, 'terminationGracePeriodSeconds': 1}}
    if location == 'claim':
        claim = results.get('claim')
        if not claim or state.get('persistentVolumeClaim', {}).get('claimName') != claim:
            raise RuntimeError('K8S_FIXTURE_CLAIM_REQUIRED')
        # Restores read the already commissioned roster without seeding again.
        pod['spec'].pop('initContainers', None)
        pod['spec']['volumes'] = [{'name': 'client-state', 'persistentVolumeClaim': {'claimName': claim, 'readOnly': True}}]
    elif location == 'pod' and 'emptyDir' in state and not results.get('claim'):
        # A disposable results volume lives for one Pod. Kubernetes orders the
        # shipping primer before the DATA reader and owns both containers' cleanup.
        pod['spec']['initContainers'] = [*spec.get('initContainers', []), primer]
    else:
        raise RuntimeError('K8S_FIXTURE_STORAGE_MISMATCH')
    return pod


DETACH_SECONDS = 90


def wait_detached(run, claim, cutoff, seconds=DETACH_SECONDS, clock=time):
    """Before a second Pod mounts an RWO claim the primer just released: wait (bounded) until no
    VolumeAttachment names its volume. A reader attached during the primer's detach can be
    reported attached without a device and stall in FailedMount (fixture-restore fault 2)."""
    volume = run(['get', 'pvc', claim, '-o', 'jsonpath={.spec.volumeName}']).stdout.decode().strip()
    started = clock.time()
    until = min(cutoff, started + seconds)
    while True:
        rows = json.loads(run(['get', 'volumeattachments', '-o', 'json']).stdout)['items']
        held = sorted(r['metadata']['name'] for r in rows
                      if (r.get('spec', {}).get('source') or {}).get('persistentVolumeName') == volume)
        if not held or clock.time() >= until:
            # A figure, not a stop: past the bound the reader is created as before.
            return {'volume': volume, 'waitedSeconds': round(clock.time() - started, 3), 'attachedAtCreate': held}
        clock.sleep(2)


FAILURE_STDERR_BYTES = 4000
SECRET_FLAGS = ('--token', '--password', '--client-key', '--client-certificate')


def _argv_record(argv):
    """The kubectl argv without a credential flag's value (none is expected; stdin input is never part of argv)."""
    out, hide = [], False
    for word in map(str, argv):
        if hide:
            out.append('REDACTED')
            hide = False
        elif word in SECRET_FLAGS:
            out.append(word)
            hide = True
        elif word.startswith(tuple(flag + '=' for flag in SECRET_FLAGS)):
            out.append(word.split('=', 1)[0] + '=REDACTED')
        else:
            out.append(word)
    return out


def _record_failure(directory, argv, error):
    """Keep the failing kubectl's argv, exit status and stderr tail in the collected runtime directory (phase C of
    REQUAL-CUT lost the roster read's stderr: nothing recorded it). Never raises; the caller re-raises the failure."""
    try:
        stderr = getattr(error, 'stderr', None) or b''
        if isinstance(stderr, str):
            stderr = stderr.encode(errors='replace')
        record = {'argv': _argv_record(argv), 'error': type(error).__name__,
                  'returncode': getattr(error, 'returncode', None), 'timeoutSeconds': getattr(error, 'timeout', None),
                  'stderrTail': stderr[-FAILURE_STDERR_BYTES:].decode(errors='replace'), 'time': time.time()}
        count = len(list(Path(directory).glob('kubectl-failure*.json')))
        target = Path(directory)/('kubectl-failure.json' if not count else 'kubectl-failure-%d.json' % (count + 1))
        target.write_text(json.dumps(record, indent=2) + '\n')
        target.chmod(0o600)
    except Exception:  # noqa: BLE001 - evidence only
        pass


def runner(kubectl, cutoff, record=None):
    """`record`, a directory, receives kubectl-failure.json for each call that fails (see _record_failure)."""
    def run(args, **kwargs):
        remaining = cutoff - time.time()
        if remaining <= 0:
            raise RuntimeError('K8S_FIXTURE_DEADLINE')
        argv = [*kubectl, *args]
        try:
            return kube_retry.run(argv, check=True, capture_output=True, timeout=min(remaining, 30),
                                  left=lambda: cutoff - time.time(), **kwargs)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            if record is not None:
                _record_failure(record, argv, error)
            raise
    return run


def hold_reader(run, job, inventory, cutoff, clock=time):
    """Create the claim's reader on the primer Pod's node while the primer still uses the volume,
    so the RWO volume stays attached from primer to reader. Readers created after the primer's
    detach took 14 min from creation to roster read although no VolumeAttachment remained
    (fixture-restore fault 2: 2 of 4 keyed restores on CSI v4.20.0, 2026-11-20); one attachment
    avoids the handoff."""
    while True:
        rows = json.loads(run(['get', 'pods', '-l', 'job-name=' + job['metadata']['name'], '-o', 'json']).stdout)['items']
        nodes = sorted({p['spec']['nodeName'] for p in rows if p['spec'].get('nodeName')})
        if nodes:
            break
        if clock.time() >= cutoff:
            raise RuntimeError('K8S_FIXTURE_PRIMER_UNSCHEDULED')
        clock.sleep(1)
    seconds = min(job['spec']['activeDeadlineSeconds'], max(1, math.ceil(cutoff - clock.time())))
    pod = reader_pod(job, inventory, 'claim', seconds)
    # Bound to the node directly: the attach/detach controller then keeps the volume attached.
    pod['spec']['nodeName'] = nodes[0]
    created = json.loads(run(['create', '-f', '-', '-o', 'json'], input=json.dumps(pod).encode()).stdout)
    return {'name': created['metadata']['name'], 'uid': created['metadata']['uid'], 'node': nodes[0],
            'primerPods': len(rows), 'createdAt': clock.time()}


def _keep_exits(kubectl, directory, job, reader):
    """Record the reader's and the primer's exit reasons before the reader is deleted (a lean 1k build lost its
    reader's reason: K8S_FIXTURE_POD_TERMINATED with no `lastState`). The capture never raises."""
    import exit_capture
    try:
        exit_capture.capture(kubectl, directory, job=job['metadata']['name'], names=(reader,))
    except Exception:  # noqa: BLE001 - evidence only; the caller is already failing
        pass


def read_roster(kubectl, job, inventory, directory, count, cutoff, location, held=None, inside=None):
    """`inside(kubectl, pod, rows)`, when given, runs while the reader still holds the roster (the
    vcpool connector entry, connectors/stage.py enter_in_reader); management credentials stay in the Pod."""
    from contract import tenant_projection
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    run = runner(kubectl, cutoff, directory)
    if held:
        (directory/'reader-held.json').write_text(json.dumps(held) + '\n')
        created = {'metadata': {'name': held['name'], 'uid': held['uid']}}
    else:
        seconds = min(job['spec']['activeDeadlineSeconds'], max(1, math.ceil(cutoff - time.time())))
        pod = reader_pod(job, inventory, location, seconds)
        if location == 'claim':
            detach = wait_detached(run, inventory['results']['primer']['claim'], cutoff)
            (directory/'reader-detach.json').write_text(json.dumps(detach) + '\n')
        created = json.loads(run(['create', '-f', '-', '-o', 'json'], input=json.dumps(pod).encode()).stdout)
    name = created['metadata']['name']
    try:
        while True:
            observed = json.loads(run(['get', 'pod', name, '-o', 'json']).stdout)
            if observed['metadata']['uid'] != created['metadata']['uid']:
                raise RuntimeError('K8S_FIXTURE_POD_CHANGED')
            status = observed.get('status', {})
            if any(c['type'] == 'Ready' and c['status'] == 'True' for c in status.get('conditions', [])):
                break
            if status.get('phase') in ('Failed', 'Succeeded'):
                raise RuntimeError('K8S_FIXTURE_POD_TERMINATED')
            time.sleep(1)
        # Keep management credentials inside the Pod, including on failure.
        project = """const r = require('/results/tenants.json');
const tenants = r.tenants.map(({id, host, dataToken}) => ({id, host, dataToken}));
process.stdout.write(JSON.stringify({version: r.version, tenants}));"""
        result = run(['exec', name, '-c', 'reader', '--', 'node', '-e', project], read=True)   # a pure read: repeatable
        rows = tenant_projection(json.loads(result.stdout), count)
        if inside is not None:
            inside(kubectl, name, rows)
        if location == 'pod':
            return rows, 'fresh'
        claims = inventory['storage'].get('claims', {})
        parts = ('postgres', 'vault', 'provisionState', 'primerResults')
        reuse = 'UNMEASURED'
        if all(claims.get(part) for part in parts):
            response = json.loads(run(['get', 'pvc', *(claims[part] for part in parts), '-o', 'json']).stdout)
            volumes = response['items']
            if len(volumes) == len(parts) and all(v.get('status', {}).get('phase') == 'Bound' and
                    (v['spec'].get('dataSource') or {}).get('kind') in ('VolumeSnapshot', 'PersistentVolumeClaim') for v in volumes):
                reuse = 'reused'
        return rows, reuse
    except Exception:
        # Before the delete below: the reason this reader or the primer ended is gone once the Pod is.
        _keep_exits(kubectl, directory, job, name)
        raise
    finally:
        # Kubernetes allocated this name for this reader. The owned namespace
        # cleanup remains the backstop if the API is unavailable.
        subprocess.run([*kubectl, 'delete', 'pod', name, '--ignore-not-found', '--wait', '--timeout=15s'],
                       timeout=18, capture_output=True)


def completion(kubectl, roles, pair, image, instrument):
    import commissioning_context
    script = (Path(__file__).resolve().parents[1]/'m7-joined/settings-context.cjs').read_bytes()
    def sample(role):
        target = roles[role]
        # settings-context.cjs only reads the role's settings: a pure read, repeatable on a transport error.
        return json.loads(kube_retry.check_output(
            [*kubectl, 'exec', '-i', target['workload'], '-c', target['container'], '--', 'node', '-', role],
            input=script, timeout=30, read=True))
    return commissioning_context.completion(sample('evaluator'),sample('realtime'),pair,image,instrument)


def existing(c, inventory, objects, directory, cutoff):
    """Read a commissioned fixture supplied by the operator without owning its lifecycle."""
    import kube_adapter as k
    kubectl = [c['kubectl'], '--context', c['context'], '-n', c['namespace']]
    def namespace():
        raw = kube_retry.check_output([*kubectl,'get','namespace',c['namespace'],'-o','json'],timeout=15)
        ns = json.loads(raw)['metadata']
        k.need(ns.get('labels',{}).get('nightscout.org/run-id') == c['runId'], 'FIXTURE_NAMESPACE_OWNER')
        return ns['uid']
    uid = namespace()
    primer = objects['Job/primer']
    rows, reuse = read_roster(kubectl, primer, inventory, directory, c['tenants'], cutoff, location='claim')
    observed = completion(kubectl,c['roles'],c['pins']['pair'],c['pins']['appImageId'],c['pins']['instrument'])
    k.need(namespace() == uid, 'FIXTURE_NAMESPACE_CHANGED')
    path = directory/'data-roster.private.json'
    k.write(path,rows)
    k.write(directory/'fixture.json',{'namespaceUid':uid,'location':'claim','reuse':reuse,'tenants':len(rows)})
    c.update(tenantsFile=str(path),completion=observed,primerLocation='claim')
