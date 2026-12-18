"""Rolling restart of the stateless roles under load (plan section 9, "cloud-native behaviour"; lane H, K deliverable).

After the measured window the load keeps running for a segment, and each declared role gets one `kubectl rollout restart`
in turn. The harness only restarts and observes; it decides no verdict (the K gates are the assessors over the whole load).
Recorded per role: the workload and its update strategy, pod restarts, OOM kills, readiness transitions per pod, the time
each replaced pod took from SIGTERM to gone (observed at the polling interval), and when the rollout settled. Reconnects are
the client-observed disconnects the probe counted (`probe.json` window), joined by `finish`.

Case file: `rollingRestart: {segmentSeconds, roles, perRoleSeconds[, sliceSeconds]}`; case_file adds segmentSeconds to the load
and hands the measured window to this module as `windowSeconds`. A sliced set rolls one Pod at a time and each waits for its
predecessor's readiness (realtime: priming), so its time grows with K: `sliceSeconds: {realtime: s, evaluator: s}` is the
measured time per slice, and case_file records `roleSeconds` = max(perRoleSeconds, K x sliceSeconds) for those roles
(perRoleSeconds for the rest). The segment must hold every role's allowance, or the restart runs into the drain. The
allowance is the time a role is given to settle, not a gate (T4).
"""
import datetime as dt
import json
import threading
import time
from pathlib import Path

ROLES = ('api', 'realtime', 'evaluator', 'connector')
COMPONENT = {'api': 'api', 'realtime': 'realtime', 'evaluator': 'evaluator', 'connector': 'vcpool'}
LABEL = 'app.kubernetes.io/component'
POLL_SECONDS = 1.0


SLICED = ('realtime', 'evaluator')


def positive(value):
    return type(value) is int and value > 0


def allowances(spec, slices):
    """{role: seconds}: max(perRoleSeconds, K x sliceSeconds[role]) for a role with a per-slice time, else perRoleSeconds."""
    per, by_slice = spec['perRoleSeconds'], spec.get('sliceSeconds') or {}
    return {role: max(per, slices[role] * by_slice[role]) if role in by_slice else per for role in spec['roles']}


def validate(spec, slices=None):
    """SLICES ({role: K}) is needed only to check a spec that carries sliceSeconds but no roleSeconds yet."""
    base = {'segmentSeconds', 'roles', 'perRoleSeconds'}
    if not (isinstance(spec, dict) and base <= set(spec) <= base | {'windowSeconds', 'sliceSeconds', 'roleSeconds'}
            and all(positive(spec[k]) for k in ('segmentSeconds', 'perRoleSeconds') + (('windowSeconds',) if 'windowSeconds' in spec else ()))
            and isinstance(spec['roles'], list) and spec['roles'] and len(set(spec['roles'])) == len(spec['roles'])
            and set(spec['roles']) <= set(ROLES)):
        raise ValueError('K8S_ROLLING_RESTART')
    by_slice = spec.get('sliceSeconds')
    if by_slice is not None and not (isinstance(by_slice, dict) and by_slice and set(by_slice) <= set(SLICED) & set(spec['roles'])
                                     and all(positive(v) for v in by_slice.values())):
        raise ValueError('K8S_ROLLING_RESTART')
    seconds = spec.get('roleSeconds')
    if seconds is not None:
        if not (isinstance(seconds, dict) and set(seconds) == set(spec['roles']) and all(positive(v) for v in seconds.values())):
            raise ValueError('K8S_ROLLING_RESTART')
    elif by_slice is not None and slices is not None:
        seconds = allowances(spec, slices)
    else:
        seconds = {role: spec['perRoleSeconds'] for role in spec['roles']}
    if spec['segmentSeconds'] < sum(seconds.values()):
        raise ValueError('K8S_ROLLING_RESTART')
    return spec


def epoch(text):
    return dt.datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp() if text else None


def pod_row(pod):
    meta, status = pod['metadata'], pod.get('status', {})
    ready = next((c for c in status.get('conditions', []) if c.get('type') == 'Ready'), {})
    containers = []
    for c in status.get('containerStatuses', []):
        last = (c.get('lastState') or {}).get('terminated') or {}
        containers.append({'name': c['name'], 'restartCount': c.get('restartCount', 0), 'lastTerminated': last.get('reason')})
    return {'name': meta['name'], 'uid': meta['uid'], 'ready': ready.get('status') == 'True',
            'deletionTimestamp': epoch(meta.get('deletionTimestamp')), 'grace': meta.get('deletionGracePeriodSeconds'),
            'containers': containers}


def workloads(get, role):
    found = []
    for kind in ('deployments', 'statefulsets'):
        for item in get(kind)['items']:
            if (item['metadata'].get('labels') or {}).get(LABEL) == COMPONENT[role]:
                strategy = item['spec'].get('strategy') or item['spec'].get('updateStrategy') or {}
                found.append({'kind': kind, 'name': item['metadata']['name'], 'replicas': item['spec'].get('replicas', 1),
                              'strategy': strategy.get('type')})
    return found


def role_pods(get, role):
    return [pod_row(p) for p in get('pods')['items'] if (p['metadata'].get('labels') or {}).get(LABEL) == COMPONENT[role]]


def restart_role(role, call, get, *, clock=time.time, sleep=time.sleep, seconds=300, poll=POLL_SECONDS):
    """One rollout restart of every workload of `role`; returns the role's record."""
    found = workloads(get, role)
    if not found:
        return {'role': role, 'status': 'ABSENT', 'reason': 'no workload labelled %s=%s' % (LABEL, COMPONENT[role])}
    wanted = sum(w['replicas'] for w in found)
    before = role_pods(get, role)
    old = {p['uid'] for p in before}
    began = clock()
    for w in found:
        call(['rollout', 'restart', '%s/%s' % (w['kind'], w['name'])])
    samples, terminating, gone, ready_seen, oom = [], {}, {}, {}, set()
    settled = None
    while clock() - began < seconds:
        now = clock()
        pods = role_pods(get, role)
        samples.append({'at': round(now - began, 3), 'pods': [(p['name'], p['ready'], p['deletionTimestamp'] is not None) for p in pods]})
        live = {p['uid'] for p in pods}
        for p in pods:
            prior = ready_seen.setdefault(p['uid'], [])
            if not prior or prior[-1][1] != p['ready']:
                prior.append((round(now - began, 3), p['ready']))
            if p['deletionTimestamp'] is not None and p['uid'] not in terminating:
                terminating[p['uid']] = p['deletionTimestamp'] - (p['grace'] or 0)   # when SIGTERM was sent
            for c in p['containers']:
                if c['lastTerminated'] == 'OOMKilled':
                    oom.add((p['uid'], c['name']))
        for uid in old - live:
            gone.setdefault(uid, now)
        fresh = [p for p in pods if p['uid'] not in old]
        if not (old & live) and len(fresh) >= wanted and all(p['ready'] for p in fresh):
            settled = now - began
            break
        sleep(poll)
    after = role_pods(get, role)
    drain = {uid: round(gone[uid] - terminating[uid], 3) for uid in gone if uid in terminating}
    return {'role': role, 'status': 'SETTLED' if settled is not None else 'NOT_SETTLED', 'workloads': found,
            'strategy': sorted({w['strategy'] for w in found if w['strategy']}),
            'replicasWanted': wanted, 'settledSeconds': None if settled is None else round(settled, 3), 'boundSeconds': seconds,
            'replacedPods': len(old), 'sigtermToGoneSeconds': drain,
            'readinessTransitions': {uid: seq for uid, seq in ready_seen.items()},
            'podRestarts': sum(c['restartCount'] for p in after for c in p['containers'])
                           - sum(c['restartCount'] for p in before for c in p['containers']),
            'containerRestartsAfter': sum(c['restartCount'] for p in after for c in p['containers']),
            'oomKilled': sorted('%s/%s' % pair for pair in oom), 'samples': samples}


def run(spec, call, get, out, *, clock=time.time, sleep=time.sleep, cancel=None, begin=None, settle=None):
    """Wait out the measured window, then restart each role in turn. Writes <out>/rolling-restart.json."""
    cancel = cancel or threading.Event()
    begin = clock() if begin is None else begin
    seconds = {role: (spec.get('roleSeconds') or {}).get(role, spec['perRoleSeconds']) for role in spec['roles']}
    doc = {'version': 1, 'windowSeconds': spec['windowSeconds'], 'segmentSeconds': spec['segmentSeconds'], 'roleSeconds': seconds,
           'roles': []}
    path = Path(out) / 'rolling-restart.json'

    def save():
        path.write_text(json.dumps(doc, indent=2) + '\n')

    save()
    while clock() - begin < spec['windowSeconds']:
        if cancel.is_set():
            doc['status'] = 'CANCELLED'
            return save()
        sleep(1)
    doc['restartStartedAt'] = clock()
    for role in spec['roles']:
        if cancel.is_set():
            doc['status'] = 'CANCELLED'
            return save()
        try:
            doc['roles'].append(restart_role(role, call, get, clock=clock, sleep=sleep, seconds=seconds[role]))
        except Exception as error:   # a role that cannot be restarted is a recorded gap, never a pass
            doc['roles'].append({'role': role, 'status': 'UNMEASURED', 'code': type(error).__name__})
        save()
    doc['restartEndedAt'] = clock()
    if settle is not None:
        # Replaced pods are new Kubernetes objects: the run's later observations compare against a baseline taken after the
        # restart (execute.py writes it where active_baseline reads it), or they refuse K8S_POD_ROSTER_CHANGED.
        try:
            settle()
            doc['baselineAfterRestart'] = 'REFRESHED'
        except Exception as error:
            doc['baselineAfterRestart'] = {'verdict': 'UNMEASURED', 'code': str(error)[:120] or type(error).__name__}
    doc['status'] = 'DONE'
    save()


def start(spec, client, out, cancel, settle=None):
    """Start the restarter beside the driver (execute.py). The thread is joined by the caller after the load."""
    def call(argv):
        client.call(argv, read=False)

    def get(kind):
        return client.get(kind)

    thread = threading.Thread(target=run, args=(spec, call, get, out), kwargs={'cancel': cancel, 'settle': settle}, daemon=True)
    thread.start()
    return thread


def finish(out, probe_window):
    """Join the client-observed disconnects (probe.json window.reasons and serverDisconnectAt) into the record."""
    path = Path(out) / 'rolling-restart.json'
    try:
        doc = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    began, ended = doc.get('restartStartedAt'), doc.get('restartEndedAt')
    at = [t / 1000 for t in (probe_window or {}).get('serverDisconnectAt', []) if isinstance(t, (int, float))]
    doc['clientObserved'] = {
        'reasons': (probe_window or {}).get('reasons'),
        'serverDisconnectsInSegment': None if began is None else sum(1 for t in at if began <= t <= (ended or float('inf'))),
        'note': 'client-observed disconnects over the whole probe; a socket.io client reconnects on its own'}
    path.write_text(json.dumps(doc, indent=2) + '\n')
    return doc


def segment_signals(out):
    """Split the run's unexpected HTTP responses and uncertain writes into the measured window and the restart segment
    (K decision 2026-11-28: restart-time 502/504 and uncertain writes are reported signals, the decided gates judge the case).
    Reads the driver's request trace (k6-scheduling.csv.gz) and the write ledger (write-outcomes.jsonl) in <out>; writes the
    result into rolling-restart.json under `segmentSignals`. Returns None when the restart did not start."""
    import csv
    import gzip
    path = Path(out) / 'rolling-restart.json'
    try:
        doc = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    began = doc.get('restartStartedAt')
    if began is None:
        return None
    cut = began * 1000
    http = {'window': {'unexpected': 0, 'statuses': {}}, 'segment': {'unexpected': 0, 'statuses': {}}}
    trace = Path(out) / 'k6-scheduling.csv.gz'
    if trace.is_file():
        with gzip.open(trace, 'rt', newline='') as stream:
            for row in csv.DictReader(stream):
                if row['metric_name'] != 'http_reqs' or row['expected_response'] != 'false':
                    continue
                side = http['segment' if int(row['timestamp']) >= cut else 'window']
                side['unexpected'] += 1
                side['statuses'][row['status']] = side['statuses'].get(row['status'], 0) + 1
    writes = {'window': {'uncertain': 0}, 'segment': {'uncertain': 0}}
    ledger = Path(out) / 'write-outcomes.jsonl'
    if ledger.is_file():
        with ledger.open() as stream:
            for line in stream:
                row = json.loads(line)
                if row[4] == 'uncertain':
                    writes['segment' if row[2] >= cut else 'window']['uncertain'] += 1
    doc['segmentSignals'] = {'basis': 'k6-scheduling.csv.gz http_reqs with expected_response false; write-outcomes.jsonl outcome uncertain; split at restartStartedAt',
                             'traceRead': trace.is_file(), 'ledgerRead': ledger.is_file(), 'http': http, 'writes': writes}
    path.write_text(json.dumps(doc, indent=2) + '\n')
    return doc['segmentSignals']


def window_clean(out):
    """True when a restart segment ran, both of its sources were read, and the measured window holds no unexpected response and no
    uncertain write: the existing accounting then judges the window and the segment is only reported. False otherwise."""
    try:
        signals = json.loads((Path(out) / 'rolling-restart.json').read_bytes()).get('segmentSignals')
    except (OSError, ValueError):
        return False
    return bool(signals and signals['traceRead'] and signals['ledgerRead']
                and signals['http']['window']['unexpected'] == 0 and signals['writes']['window']['uncertain'] == 0)
