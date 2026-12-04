#!/usr/bin/env python3
"""Render, fit and run one case file (case_file.py) on its target.

  rehearse.py render CASE.json OUT [--base-render DIR]   offline: manifest, case render, preflights, controller render
  rehearse.py diff A_DIR B_DIR                           which rendered files differ (ignoring nothing)
  rehearse.py fit CASE.json OUT --live CONTEXT          requests summed against allocatable, with the stated headroom (a report)
  rehearse.py run CASE.json OUT --context C              prepaid or kind: store, controller, collection, retirement and absence
  rehearse.py resume CASE.json OUT --context C           re-attach to a run whose runner was killed or left it (same OUT; idempotent)
  rehearse.py stop CASE.json OUT --context C             explicit stop: retire a left or orphaned run and verify absence

`render` and `fit` without --live create nothing and call nothing. `fit --live` only reads (`kubectl get nodes`,
`get pods -A`). `run` creates Kubernetes objects and exists for the live phase. A live run retires on completion, its
deadline, an interrupt or `stop`; any other failure after its apply leaves it for `resume` (prepaid.run).
"""
import argparse
import json
import os
import re
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined')]

import case_file


def save(path, value):
    import campaign
    Path(path).write_bytes(campaign.jdump(value) + b'\n')


def capacity_prediction(spec):
    """The pre-registered capacity prediction of a case's `capacityModel` (tools/mt-bench/capacity-model): a convergence
    signal, never a gate, so an unreadable scenario is a recorded gap and the render goes on."""
    sys.path.append(str(HERE.parent / 'capacity-model'))
    try:
        import prediction
        return prediction.predict(spec)
    except Exception as error:
        return {'version': 1, 'kind': 'capacity-prediction', 'verdict': 'UNMEASURED', 'reason': type(error).__name__ + ': ' + str(error)[:200],
                'spec': spec}


def render(case, out, controller_image=None):
    """The offline render of a case file: the same files attempt 1's render wrote, derived from the case file only."""
    import campaign
    import preflight
    import standard_case
    from workloads import profile as workload_profile
    out = Path(out)
    if controller_image:
        case = dict(case, pins=dict(case['pins'], controllerImage=controller_image))
    out.mkdir(mode=0o700)
    m = case_file.build_manifest(case)
    campaign.validate(m)
    s = m['standard']
    save(out/'campaign.json', m)
    save(out/'profile.json', s['profile'])
    save(out/'binding.json', s['caseDefaults']['binding'])
    plan = preflight.campaign(m, store_dir=str(out))
    save(out/'campaign-preflight.json', plan)
    if plan['verdict'] != 'PASS':
        raise case_file.CaseError('CAMPAIGN_PREFLIGHT:' + json.dumps(plan['refusals']))
    runner = campaign.StandardRunner(m, None)
    rid = campaign.run_id(m, m['cases'][0]['name'], 1)
    directory = out/rid
    window = m['caseDeadlineSeconds'] - 300
    d = s['caseDefaults']
    # Every later point, as the controller passes them (campaign.StandardRunner.run): each is validated and rendered here,
    # so a point the controller would refuse is refused before spend.
    next_points = []
    for index, point in enumerate(d.get('nextPoints', []), start=2):
        next_points.append(out/('profile-%d.json' % index))
        save(next_points[-1], point)
    standard_case.prepare(Path(s['template']), Path(s['binding']), out/'profile.json', directory, next_points=next_points,
        core=Path(s['core']), namespace_prefix=s['namespacePrefix'],
        app_image=s['images']['app']['reference'], postgres_image=s['images']['postgres']['reference'],
        binding_extra=out/'binding.json', inspect=runner.inspect, node_pool=d.get('nodePool'), node_name=d.get('nodeName'), taint=d.get('taint'),
        controller_job=(campaign.CONTROL_NS, campaign.controller_name(m)), window_seconds=window,
        fresh_copy=s['freshCopy'], stage_bounds=s.get('stageBounds'))
    observed = preflight.case(directory, port_range=m['controllerPortRange'], window_seconds=window)
    save(out/'case-preflight.json', observed)
    if observed['verdict'] != 'PASS':
        raise case_file.CaseError('CASE_PREFLIGHT:' + json.dumps(observed['refusals']))
    claims = json.loads((directory/'stages/fresh-copy-claims.json').read_bytes())['items']
    shape = json.loads((out/'profile.json').read_bytes())
    rates = workload_profile.describe(shape)['shapeRequestsPerSecond']
    save(out/'verify.json', dict(verdict='PASS', case=rid, viewer={'sockets': shape['workload']['logicalPollingClients']},
         rates=rates, catchup=observed['catchupGate'], claims=len(claims), mode='fresh-copy',
         builder=s['freshCopy']['image'], controller=m['controllerImage'], caseDeadlineSeconds=m['caseDeadlineSeconds'],
         tenants=case['tenants'], slices=dict(case['slices'], evaluator=case_file.evaluator_k(case)),
         evaluatorTenantsPerSlice=case.get('evaluatorTenantsPerSlice'),
         tenantsPerEvaluatorSlice=round(case_file.tenants_per_slice(case), 1),
         target=case['target']['kind'], storageLayout=case['storageLayout'],
         requestOverrides={k: case[k] for k in ('resources', 'controllerResources', 'postgresSettings') if k in case}))
    save(out/'controller-render.json', campaign.render(m))
    if case.get('capacityModel'):
        save(out/'capacity-prediction.json', capacity_prediction(case['capacityModel']))
    return m


# Fields that follow the clock, the checkout or the output directory, not the inputs.
VOLATILE = {'startsAt', 'workUntil', 'cleanupUntil', 'at', 'experimentSha256', 'alignmentCommit', 'instrumentDirectory',
            'caseDirectory', 'sealedAt', 'generatedAt', 'nativeLoadCustodyFile', 'tenantsFile', 'commit', 'sha256', 'runSha256',
            'storeFreeBytes', 'tmpdirFreeBytes', 'instrument'}
HARNESS_TREE = re.compile(r'/worktrees/alignment/[^/"]+')


def normalized(value, roots):
    if isinstance(value, dict):
        return {k: normalized(v, roots) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [normalized(v, roots) for v in value]
    if isinstance(value, str):
        for root in roots:
            value = value.replace(str(root), '<out>')
        return HARNESS_TREE.sub('/worktrees/alignment/<harness>', value)
    return value


STORE_PORT = 18426   # the evidence-store port-forward's local port unless `run --store-port` names another


def kube_reader(context):
    import subprocess

    def read(*args):
        return json.loads(subprocess.run(['kubectl', '--context', context, '--request-timeout=30s', *args, '-o', 'json'],
                                         check=True, capture_output=True, text=True, timeout=60).stdout)
    return read


def fit(case, out, read):
    """Requests of a rendered case summed against allocatable, with the stated headroom (prepaid.fit): on a prepaid
    target over its two named nodes, on a kind target over the cluster's schedulable nodes. Counts every Deployment and
    StatefulSet, the load driver and the controller, and no Job that finishes before the load. A report, never a refusal.
    `read` answers `get nodes` and `get pods -A` only."""
    import prepaid
    need = case_file.need
    kind = case['target']['kind']
    need(kind in ('prepaid', 'kind'), 'FIT_TARGET_NOT_PREPAID_OR_KIND')
    nodes_json = read('get', 'nodes')
    names = ({case['target']['nodes'][k] for k in ('big', 'small')} if kind == 'prepaid'
             else prepaid.schedulable_nodes(nodes_json))
    need(names, 'FIT_NO_SCHEDULABLE_NODE')
    rows = prepaid.planned(out, case, nodes=names)
    _, detail = prepaid.free_capacity(nodes_json, read('get', 'pods', '-A'), set(names))
    report = prepaid.fit(rows, detail, prepaid.finished_jobs(out, case))
    report['case'] = case['name']
    report['target'] = kind
    report['readOnly'] = ['get nodes', 'get pods -A']
    report['limits'] = ('a sum of requests against allocatable, not the scheduler\'s placement: a pod pinned to a full node '
                        'can still wait; on kind every node shares the host, so allocatable is the host, not a lane budget')
    save(Path(out)/'fit.json', report)
    return report


def store_answers(port, urlopen=None):
    """True when the evidence store answers HTTP on 127.0.0.1:port. A TCP accept is not enough: kubectl port-forward
    listens before the store does (kind rehearsal, 2026-11-26). Shared by the rehearsal and the paid launcher."""
    import urllib.error
    import urllib.request
    try:
        (urlopen or urllib.request.urlopen)('http://127.0.0.1:%d/' % port, timeout=3).close()
        return True
    except urllib.error.HTTPError:
        return True   # the store answered (an anonymous request is refused)
    except (urllib.error.URLError, OSError):
        return False


def die_with_parent():
    """`preexec_fn` for a child that must not outlive the runner: the kernel sends it SIGTERM when its parent thread
    exits, including after `kill -9` of the runner (Linux; elsewhere no effect, and `reclaim` is the backstop)."""
    try:
        import ctypes
        import signal
        ctypes.CDLL('libc.so.6', use_errno=True).prctl(1, signal.SIGTERM)   # PR_SET_PDEATHSIG = 1
    except (OSError, AttributeError):
        pass


def proc_cmdline(pid):
    """argv of process PID from /proc, or None when it does not exist."""
    try:
        return Path('/proc/%d/cmdline' % pid).read_bytes().decode(errors='replace').rstrip('\0').split('\0')
    except OSError:
        return None


def port_held(port):
    import socket
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            return True
    except OSError:
        return False


def reclaim(pidfile, port, held=None, cmdline=None, kill=None, sleep=None):
    """Free the store port for a resume. Free: nothing to do. Held by the `kubectl port-forward` this lane recorded in
    `pidfile` (the runner was killed and its child lived on): that process is stopped and the port must then be free.
    Held by anything else (no record, a different process, a recorded one that is gone): refused,
    STORE_PORT_HELD_BY_OTHER. Returns 'free' or 'stopped-recorded-forward'."""
    import os
    import signal
    import time
    held, cmdline, sleep = held or port_held, cmdline or proc_cmdline, sleep or time.sleep
    kill = kill or os.kill
    if not held(port):
        return 'free'
    try:
        record = json.loads(Path(pidfile).read_text())
        pid, argv = int(record['pid']), list(record['argv'])
    except (OSError, ValueError, KeyError, TypeError):
        raise RuntimeError('STORE_PORT_HELD_BY_OTHER: no recorded forward')
    if cmdline(pid) != argv or 'port-forward' not in argv:
        raise RuntimeError('STORE_PORT_HELD_BY_OTHER: pid %d is not the recorded forward' % pid)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            kill(pid, sig)
        except ProcessLookupError:
            pass
        for _ in range(10):
            if cmdline(pid) != argv and not held(port):
                return 'stopped-recorded-forward'
            sleep(0.5)
    raise RuntimeError('STORE_PORT_HELD_BY_OTHER: recorded forward pid %d did not stop' % pid)


def utc():
    import time
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


class Forward:
    """kubectl port-forward to the evidence store, for the workstation's apply, status, collect and close.

    Ready means an HTTP answer from the store through the tunnel, not a local TCP accept: kubectl listens before the
    store does, and a connection it cannot forward can end the port-forward (seen on kind, 2026-11-26). A dead
    tunnel is restarted before each campaign.py call; a live one that has not answered for `seconds` is stopped and
    started again."""

    def __init__(self, context, namespace, port, log=None, spawn=None, probe=None, sleep=None, seconds=180, kubectl='kubectl',
                 pidfile=None, resume=False):
        import subprocess
        import time
        self.argv = [kubectl, '--context', context, '-n', namespace, 'port-forward', 'service/s3', '%d:8333' % port,
                     '--address=127.0.0.1']
        self.port, self.log, self.seconds = port, log, seconds
        self.spawn = spawn or (lambda argv, out: subprocess.Popen(argv, stdout=out, stderr=out, preexec_fn=die_with_parent))
        self.pidfile, self.resume = pidfile, resume
        self.probe = probe or self.answers
        self.sleep = sleep or time.sleep
        self.process = None
        self.starts = 0
        self.unanswering = None   # pid of a live forward stopped because it never answered (ensure)

    def answers(self):
        return store_answers(self.port)

    def launch(self):
        """Start the port-forward. forward.log gets one line first, `<UTC> forward start: <reason>` (initial, resume, or
        restart after exit <code>), so restarts are counted by reason; the new process's pid and argv are recorded in
        `pidfile` for a resume to find after a kill -9 of the runner."""
        import subprocess
        if self.process is None:
            reason = 'resume' if self.resume and self.starts == 0 else 'initial'
        elif self.unanswering:
            reason = 'restart after no answer (pid %s stopped)' % self.unanswering
        else:
            reason = 'restart after exit %s' % self.process.poll()
        self.unanswering = None
        out = open(self.log, 'ab') if self.log else subprocess.DEVNULL
        if self.log:
            out.write(('%s forward start: %s\n' % (utc(), reason)).encode())
            out.flush()
        self.process = self.spawn(self.argv, out)
        self.starts += 1
        if self.log:
            out.close()   # the child holds its own descriptor
        if self.pidfile:
            Path(self.pidfile).write_text(json.dumps({'pid': getattr(self.process, 'pid', None), 'argv': self.argv,
                                                      'startedUtc': utc(), 'reason': reason}))

    def ensure(self):
        for _ in range(self.seconds // 2):
            if self.process is None or self.process.poll() is not None:
                self.launch()
            if self.probe():
                return
            self.sleep(2)
        if self.alive():
            # Alive but no answer for the whole window: a port-forward that can open no stream does not exit (DEEP-COHORT
            # attempt 2: 1,561 stream errors over 2.5 h from one live process). Stop it by its own pid, so the next
            # ensure (hold's or keep_tunnel's back-off) starts a fresh one.
            pid = getattr(self.process, 'pid', None)
            if self.log:
                with open(self.log, 'ab') as out:
                    # `seconds` sets the probe count (one per 2 s pause); a probe that times out (3 s) makes the window
                    # longer than `seconds` (kind, 2026-12-03: a SIGSTOPped forward was stopped after about 8 min).
                    out.write(('%s forward stop: no answer in %d probes (%d s window), pid %s\n' % (
                        utc(), self.seconds // 2, self.seconds, pid)).encode())
            self.stop()
            self.unanswering = pid
        raise RuntimeError('STORE_FORWARD_NOT_READY')

    start = ensure

    def alive(self):
        return self.process is not None and self.process.poll() is None

    def keep(self):
        """Called while the tunnel is in use: a port-forward that ended (`lost connection to pod` after one API-server
        error) is started again on the same port, for `seconds` at most; fails only if it cannot come back. A live
        process is not enough: kubectl runs before it listens, so the store must answer (paid relaunch 2026-12-03 applied
        in the same second the forward started and was refused)."""
        if not self.alive() or not self.probe():
            self.ensure()

    def hold(self, give_up, clock=None, sleep=None):
        """`ensure` repeated with back-off (10, 20, 40, 60 s) until the tunnel answers or `give_up` (a clock reading,
        the run's own deadline) passes: a forward outage of minutes costs attempts, not the run. The evidence stays in the
        in-cluster store meanwhile."""
        import time
        import prepaid
        clock, sleep, pause = clock or time.monotonic, sleep or self.sleep, prepaid.BACKOFF[0]
        while True:
            try:
                return self.ensure()
            except RuntimeError as error:
                if str(error) != 'STORE_FORWARD_NOT_READY' or clock() >= give_up:
                    raise
                sleep(pause)
                pause = min(prepaid.BACKOFF[1], pause * 2)

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except Exception:  # noqa: BLE001 - a process that ignores TERM is killed
                self.process.kill()
                self.process.wait(timeout=5)


def shell(argv, data=None, env=None):
    import subprocess
    done = subprocess.run(argv, input=data, text=True, capture_output=True, timeout=900,
                          env=dict(os.environ, **env) if env else None)
    if done.returncode:
        # The failing step's own message (campaign.py prints {"error": code} on stderr); never the input data.
        raise RuntimeError('STEP_FAILED exit=%d argv=%s stderr=%s' % (done.returncode, argv[:6], done.stderr[-3000:]))
    return done.stdout


def run_prepaid(case, out, context, port=None, resume=False):
    """Live: the prepaid target (the store and controller on the two named nodes) or a kind target (a local kind
    context, no request fit). Always retires what it created. A case whose evidence goes to an external bucket
    (evidence_bucket.py) creates no store and opens no port-forward: `campaign.py apply` creates the campaign's bucket
    and its key (into the controller's Secret only), the workstation reads the bucket with its own account-level key
    from its environment, and close (or retirement) revokes the key and deletes the bucket. Nothing is written to OUT."""
    import evidence_bucket
    import prepaid
    import secrets
    need = case_file.need
    external = evidence_bucket.of_case(case)
    port = STORE_PORT if port is None else port
    need(type(port) is int and 1024 <= port <= 65535, 'RUN_STORE_PORT')
    kind = case['target']['kind']
    need(kind in ('prepaid', 'kind'), 'RUN_TARGET_NOT_PREPAID_OR_KIND')
    if kind == 'kind':
        need(context.startswith('kind-') and ({'pullSecretSource'} if external else {'storeNamespace', 'pullSecretSource'})
             <= set(case['target']), 'RUN_KIND_TARGET')
        report = {'verdict': 'NOT-APPLICABLE', 'target': 'kind', 'context': context}
    elif resume:
        report = {'verdict': 'RESUME'}
    else:
        report = fit(case, out, kube_reader(context))
    if external is not None:
        try:
            env = evidence_bucket.workstation_env(evidence_bucket.manifest_store(external, case['campaign']))
        except evidence_bucket.Refused as error:
            raise case_file.CaseError('RUN_' + str(error)) from None
        Path(out).mkdir(parents=True, exist_ok=True)
        return prepaid.run(case, out, context, shell, report, store_env=env, forward=None, resume=resume)
    keys = Path(out)/'store-env.private.json'   # the run's throwaway synthetic store keys; resume reads the same ones
    if resume:
        env = json.loads(keys.read_text())
    else:
        env = {'NS_EVIDENCE_ENDPOINT': 'http://127.0.0.1:%d' % port, 'NS_EVIDENCE_BUCKET': case['campaign'],
               'NS_EVIDENCE_ACCESS_KEY': secrets.token_hex(15), 'NS_EVIDENCE_SECRET_KEY': secrets.token_hex(32),
               'NS_EVIDENCE_REGION': 'us-east-1', 'NS_EVIDENCE_ADDRESSING': 'path'}
        Path(out).mkdir(parents=True, exist_ok=True)
        keys.write_text(json.dumps(env))
        keys.chmod(0o600)
    forward = Forward(context, case['target']['storeNamespace'], port, log=Path(out)/'forward.log',
                      pidfile=Path(out)/'forward.pid.json', resume=resume)
    if resume:   # the killed runner's port-forward child may still hold the port: stop the recorded one, refuse any other holder
        reclaim(Path(out)/'forward.pid.json', port)
    import time
    try:   # the run's own deadline, from the rendered manifest prepaid.run reads (an unrendered OUT: six hours); a resume
        m = json.loads((Path(out)/'campaign.json').read_bytes())   # keeps the deadline recorded at the run's apply
        window = prepaid.deadline_left(out, m) if resume else prepaid.window(m)
    except (OSError, ValueError, KeyError):
        window = 6 * 3600
    give_up = time.monotonic() + window
    sh = through_forward(shell, forward, give_up=give_up)
    return prepaid.run(case, out, context, sh, report, store_env=env, forward=forward, resume=resume)


def through_forward(run, forward, tries=3, give_up=None):
    """`run(argv, data, env)` for the workstation's campaign.py calls with the store tunnel kept up: the tunnel is
    restored before each call, and a status, collect or close call that fails while the tunnel is down is asked again
    (a killed port-forward mid-call). `apply` creates objects and is never repeated."""
    def sh(argv, data=None, env=None):
        call = 'campaign.py' in ' '.join(map(str, argv[:3]))
        restore = (lambda: forward.hold(give_up)) if give_up is not None else forward.ensure
        if call and forward.process is not None:
            restore()
        for attempt in range(tries):
            try:
                return run(argv, data, env)
            except RuntimeError:
                if not call or forward.process is None or forward.alive() or attempt == tries - 1 or str(argv[3]) == 'apply':
                    raise
                restore()
    return sh


def diff(a, b, normalize=False, rename=None):
    """Files of two renders that differ. With normalize, clock, checkout and output-directory fields are ignored and
    each differing file reports the paths of the JSON values that differ."""
    a, b = Path(a), Path(b)
    back = lambda text: [text := text.replace(new, old) for old, new in rename or ()][-1] if rename else text
    names = lambda d, mapped=False: {(back(str(p.relative_to(d))) if mapped else str(p.relative_to(d))): p
                                     for p in d.rglob('*') if p.is_file()}
    left_names, right_names = names(a), names(b, True)
    rows = {'onlyA': sorted(set(left_names) - set(right_names)), 'onlyB': sorted(set(right_names) - set(left_names)),
            'differ': []}
    for name in sorted(set(left_names) & set(right_names)):
        left, right = left_names[name].read_bytes(), right_names[name].read_bytes()
        if not normalize:
            if left != right:
                rows['differ'].append(name)
            continue
        try:
            one = normalized(json.loads(left), (a.resolve(),))
            two = normalized(json.loads(right), (b.resolve(),))
            if rename:
                text = json.dumps(two)
                for old, new in rename:
                    text = text.replace(new, old)
                two = json.loads(text)
        except ValueError:
            one, two = left.replace(str(a.resolve()).encode(), b'<out>'), right.replace(str(b.resolve()).encode(), b'<out>')
            if one != two:
                rows['differ'].append({'file': name, 'paths': ['<bytes>']})
            continue
        if one != two:
            rows['differ'].append({'file': name, 'paths': paths(one, two)})
    return rows


def paths(a, b, prefix=''):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for key in sorted(set(a) | set(b)):
            out += paths(a.get(key, '<absent>'), b.get(key, '<absent>'), prefix + '/' + key)
        return out
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in paths(u, v, '%s[%d]' % (prefix, i))]
    return [] if a == b else [prefix]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='action', required=True)
    a = s.add_parser('render'); a.add_argument('case', type=Path); a.add_argument('out', type=Path)
    a.add_argument('--controller-image', help='digest-pinned controller image (the case file may leave it null: the image is built from the commit that holds the case file)')
    a = s.add_parser('fit'); a.add_argument('case', type=Path); a.add_argument('out', type=Path); a.add_argument('--live', metavar='CONTEXT', required=True, help='read-only: get nodes, get pods -A')
    a = s.add_parser('run'); a.add_argument('case', type=Path); a.add_argument('out', type=Path); a.add_argument('--context', required=True)
    a.add_argument('--store-port', type=int, default=STORE_PORT, help='local port of the evidence-store port-forward (default %(default)s); one per concurrent lane')
    a = s.add_parser('resume', help='re-attach to a run whose runner was killed: same store keys, forward reopened, collect and retire')
    a.add_argument('case', type=Path); a.add_argument('out', type=Path); a.add_argument('--context', required=True)
    a.add_argument('--store-port', type=int, default=STORE_PORT)
    a = s.add_parser('stop', help='explicit stop of a run left for resume (or whose runner was killed): retire its namespaces and verify absence; collects nothing')
    a.add_argument('case', type=Path); a.add_argument('out', type=Path); a.add_argument('--context', required=True)
    a = s.add_parser('diff'); a.add_argument('a', type=Path); a.add_argument('b', type=Path); a.add_argument('--normalize', action='store_true')
    a.add_argument('--rename', metavar='OLD=NEW', help='B names NEW where A names OLD (campaign id, controller digest)', action='append', default=[])
    args = p.parse_args(argv)
    os.umask(0o077)
    if args.action == 'render':
        render(case_file.load(args.case), args.out, args.controller_image)
        return 0
    if args.action == 'run':
        record = run_prepaid(case_file.load(args.case), args.out, args.context, port=args.store_port)
        print(json.dumps(record, indent=1))
        return 0 if (record.get('finalStatus') or {}).get('state') == 'scored' else 1
    if args.action == 'resume':
        record = run_prepaid(case_file.load(args.case), args.out, args.context, port=args.store_port, resume=True)
        print(json.dumps(record, indent=1))
        return 0 if (record.get('finalStatus') or {}).get('state') == 'scored' else 1
    if args.action == 'stop':
        import evidence_bucket
        import prepaid
        case = case_file.load(args.case)
        external = evidence_bucket.of_case(case)
        env = evidence_bucket.workstation_env(evidence_bucket.manifest_store(external, case['campaign'])) if external else None
        print(json.dumps(prepaid.stop(case, args.out, args.context, shell, store_env=env), indent=1))
        return 0
    if args.action == 'fit':
        report = fit(case_file.load(args.case), args.out, kube_reader(args.live))
        print(json.dumps({k: report[k] for k in ('verdict', 'allocatable', 'requestedByOthers', 'requested', 'headroom',
                                                 'headroomShare', 'statedHeadroomShare') if k in report}, indent=1))
        return 0
    result = diff(args.a, args.b, args.normalize, [tuple(pair.split('=', 1)) for pair in args.rename])
    print(json.dumps(result, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
