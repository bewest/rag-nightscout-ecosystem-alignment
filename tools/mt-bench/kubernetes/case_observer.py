#!/usr/bin/env python3
"""Observe one prepared standard Kubernetes case: figures only.

A cluster-resident campaign runs `observe` inside its controller Pod beside the launch (campaign.py), writes
into the case directory and uploads it with the case's evidence, so a workstation only launches and collects;
`summarize` then runs on the collected directory. The commands below run the same observer from a workstation.

  case_observer.py run CASE_DIR OUT_DIR        launch the case (experiment.py launch) and observe it
  case_observer.py observe CASE_DIR OUT_DIR    observe a case launched separately
  case_observer.py summarize CASE_DIR OUT_DIR  steady per-Pod usage, nodes and CPU models (stdout JSON)

An ordered multi-point case reports these figures per point, from each packet's window and snapshot.

Reads only; never creates, scales or deletes. Stops at verified absence or the cleanup deadline.

OUT_DIR/samples.jsonl, one row per interval: stage, placement (Pod NODE PHASE), node top for every
node the case uses and `kubectl top pods --containers` (one line per Pod and container, so each
evaluator ordinal is its own row). API reads only; no exec.
OUT_DIR/nodes.json: /proc/cpuinfo `model name` per node, read once from one running case Pod there
(the observer's only exec).
Database and process figures (event-loop lag and utilization, evaluator phase time per slice,
pending-work age, statements per write by role, pg_stat_statements,
pg_stat_io) come from the run's own Prometheus when the binding input sets
`labMetrics.enabled`: the controller retains a TSDB snapshot before teardown
(a point's packet/load/metrics-tsdb.tar, execute.metrics_snapshot) and `summarize` evaluates PromQL on it at the
steady-window bookends with a local, network-less Prometheus of the same version. Without the
component those figures are UNMEASURED; the observer no longer samples /proc, pg_stat_activity or
pg_stat_statements by exec.
OUT_DIR/podlogs/: only when the case's binding input sets `roleEnv` (diagnostics requested), one
`kubectl logs -f --timestamps` follower per Pod and container of each named role, started when the
Pod runs and stopped at teardown, each file bounded by --log-cap-bytes (so container log rotation
loses nothing inside the window).
OUT_DIR/exits/: whenever a Pod's container restartCount rises (any role, init containers included), the
sample that sees it saves `kubectl logs --previous` (bounded by EXIT_LOG_BYTES) as
`<pod>.<container>.<count>.previous.log` and one row in exits.json with `lastState.terminated` (exit code,
reason, signal, start and finish time). After the controller writes runtime/terminal-pods.json (its last read before
namespace deletion) the observer samples every 2 s so a late exit is still captured. A restart that the Pod's
replacement or the namespace deletion removed before a sample is recorded by the next sample's restartCount only.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from statistics import median

import set_names

LABEL = 'nightscout.org/run-id'
HERE = Path(__file__).resolve().parent
MODEL = re.compile(r'^model name\s*:\s*(.+)$', re.M)
TRAFFIC = 'attach released runtime'
EXIT_LOG_BYTES = 1 << 20
EXIT_LOG_TAIL_LINES = 5000
SWEEP_SECONDS = 2


def read(path, default=None):
    path = Path(path)
    return json.loads(path.read_bytes()) if path.is_file() else default


def now():
    return datetime.now(timezone.utc).isoformat()


class Case:
    """The prepared case: identity, pinned node and the roles whose logs were asked for."""

    def __init__(self, directory):
        self.d = Path(directory).resolve()
        e = read(self.d/'environment.json')
        self.context, self.namespace, self.run = e['context'], e['namespace'], e['runId']
        self.cleanup_seconds = e['cleanupDeadlineSeconds']
        self.node = (read(self.d/'native-run-template.json', {}).get('nativeLoad') or {}).get('nodeName')
        self.runtime = self.d/'runtime'
        inputs = read(self.d/'binding-inputs.json', {})
        self.log_roles = sorted(inputs.get('roleEnv') or {})
        rendered = read(self.d/'render.json', [])
        self.followed = {}
        for role in self.log_roles:
            # roleEnv is keyed by role; the workload is the one labelled with that component (deploy A1 names the
            # sliced sets evaluator-k<K> / realtime-k<K>, set_names.py), its selector carrying the slices label.
            spec = set_names.role_object(rendered, role)['spec']
            selector, containers = spec['selector']['matchLabels'], [c['name'] for c in spec['template']['spec']['containers']]
            self.followed[role] = (selector, [role] if role in containers else containers)


def manifests(value):
    if isinstance(value, list):
        return [x for item in value for x in manifests(item)]
    if isinstance(value, dict) and value.get('kind') == 'List':
        return manifests(value['items'])
    if isinstance(value, dict) and 'apiVersion' in value and 'kind' in value:
        return [value]
    return [x for item in value.values() for x in manifests(item)] if isinstance(value, dict) else []


class Kubectl:
    def __init__(self, case, run=subprocess.run, popen=subprocess.Popen):
        self.base = ['kubectl', '--context', case.context, '-n', case.namespace]
        self.run, self.popen = run, popen

    def __call__(self, *args, timeout=12):
        return self.run(self.base + ['--request-timeout=8s', *args], capture_output=True, text=True,
                        check=True, timeout=timeout).stdout

    def follow(self, pod, container, since=None):
        argv = self.base + ['logs', '-f', '--timestamps', pod, '-c', container]
        if since:
            argv.append('--since-time=' + since)
        return self.popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def stamp_key(line):
    """RFC3339Nano trims trailing zeros; compare seconds, then the fraction padded to 9 digits."""
    head = line.split(b' ', 1)[0].decode(errors='replace')
    seconds, _, fraction = head.rstrip('Z').partition('.')
    return seconds, fraction.ljust(9, '0')


class Follower:
    """One `kubectl logs -f` per Pod and container, appended to one bounded file. A follower that
    ends while its Pod still runs restarts from the last timestamp written (lines at or before it
    are dropped)."""

    def __init__(self, kubectl, path, pod, container, cap):
        self.kubectl, self.path, self.pod, self.container, self.cap = kubectl, Path(path), pod, container, cap
        self.bytes, self.last, self.starts, self.truncated = 0, None, 0, False
        self.process, self.thread, self.lock = None, None, threading.Lock()

    def alive(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self):
        if self.alive() or self.truncated:
            return
        since = None
        if self.last:
            seconds, fraction = self.last
            since = seconds + '.' + fraction + 'Z'
        self.process = self.kubectl.follow(self.pod, self.container, since)
        self.starts += 1
        self.thread = threading.Thread(target=self.copy, args=(self.process, self.last), daemon=True)
        self.thread.start()

    def copy(self, process, after):
        with self.path.open('ab') as out:
            for line in process.stdout:
                key = stamp_key(line)
                if after is not None and key <= after:
                    continue
                if self.bytes + len(line) > self.cap:
                    self.truncated = True
                    process.terminate()
                    break
                out.write(line)
                self.bytes += len(line)
                self.last = key
        process.wait()

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
        if self.thread:
            self.thread.join(timeout=10)

    def record(self):
        return {'pod': self.pod, 'container': self.container, 'file': self.path.name, 'bytes': self.bytes,
                'starts': self.starts, 'truncatedAtCap': self.truncated, 'capBytes': self.cap}


def labelled(pod, selector):
    labels = pod['metadata'].get('labels', {})
    return all(labels.get(k) == v for k, v in selector.items())


def cpu_model(kubectl, pods, node):
    """`model name` from one running case Pod on the node; any running container that has `cat`."""
    for pod in pods:
        if pod['spec'].get('nodeName') != node or pod.get('status', {}).get('phase') != 'Running':
            continue
        for row in pod['status'].get('containerStatuses', []):
            if 'running' not in (row.get('state') or {}):
                continue
            try:
                found = MODEL.search(kubectl('exec', pod['metadata']['name'], '-c', row['name'], '--',
                                             'cat', '/proc/cpuinfo', timeout=20))
            except (subprocess.SubprocessError, OSError):
                continue
            if found:
                return {'cpuModel': found[1].strip(), 'readFrom': pod['metadata']['name'] + '/' + row['name'], 'at': now()}
    return None


def sample(case, kubectl, state):
    row = {'at': now()}
    stages = read(case.runtime/'stages.json', [])
    row['stage'] = stages[-1]['stage'] if stages else None
    meta = json.loads(kubectl('get', 'ns', case.namespace, '-o', 'json'))['metadata']
    custody = read(case.runtime/'custody.json', {})
    if meta['uid'] != custody.get('namespaceUid') or meta.get('labels', {}).get(LABEL) != case.run:
        raise LookupError('NAMESPACE_CHANGED')
    terminating = bool(meta.get('deletionTimestamp'))
    pods = json.loads(kubectl('get', 'pods', '-l', LABEL + '=' + case.run, '-o', 'json'))['items']
    row['placement'] = ['%s %s %s' % (p['metadata']['name'], p['spec'].get('nodeName') or '<none>',
                                      p.get('status', {}).get('phase')) for p in pods]
    nodes = sorted({p['spec']['nodeName'] for p in pods if p['spec'].get('nodeName')})
    row['offNode'] = [line for line in row['placement'] if case.node and line.split()[1] not in (case.node, '<none>')]
    # Exits and role logs first: they need only the Pod list, and a metrics read that fails (no Metrics API, or no
    # metrics yet for a new Pod) must not skip them (kind rehearsal, 2026-11-26: every sample failed at `top pods`).
    follow(case, kubectl, state, pods, terminating)
    exits(case, kubectl, state, pods)
    finals(kubectl, state, pods)
    row['nodes'] = {}
    for node in nodes:
        try:
            row['nodes'][node] = kubectl('top', 'node', node, '--no-headers').strip()
        except subprocess.SubprocessError:
            row['nodes'][node] = None
    # Lane-compatible field: the pinned node's line (or the only node).
    pinned = case.node or (nodes[0] if len(nodes) == 1 else None)
    if pinned in row['nodes']:
        row['nodeTop'] = row['nodes'][pinned]
    try:
        row['podUsage'] = kubectl('top', 'pods', '--containers', '--no-headers', '-l', LABEL + '=' + case.run).splitlines()
    except subprocess.SubprocessError as error:
        row['podUsage'] = None
        row['podUsageError'] = type(error).__name__
    for node in nodes:
        if node not in state['nodes']:
            found = cpu_model(kubectl, pods, node)
            if found:
                state['nodes'][node] = found
                write_json(state['out']/'nodes.json', state['nodes'])
    return row


def follow(case, kubectl, state, pods, terminating):
    if not case.followed:
        return
    logs = state['out']/'podlogs'
    logs.mkdir(exist_ok=True)
    for role, (selector, containers) in case.followed.items():
        for pod in pods:
            name = pod['metadata']['name']
            running = pod.get('status', {}).get('phase') == 'Running' and not pod['metadata'].get('deletionTimestamp')
            if not labelled(pod, selector) or not running or terminating:
                continue
            for container in containers:
                keyed = (name, container)
                if keyed not in state['followers']:
                    state['followers'][keyed] = Follower(kubectl, logs/('%s.%s.log' % (name, container)), name,
                                                         container, state['cap'])
                state['followers'][keyed].start()
    write_json(logs/'followers.json', [f.record() for f in state['followers'].values()])


def container_rows(pod):
    status = pod.get('status', {})
    return status.get('initContainerStatuses', []) + status.get('containerStatuses', [])


def exits(case, kubectl, state, pods):
    """Save the previous container's log and termination record for every restartCount that rose since last seen.
    Never raises: a failed log read is a row with its error, so the exit code and reason still reach the evidence."""
    directory = state['out']/'exits'
    seen = state.setdefault('restarts', {})
    rows = state.setdefault('exits', [])
    changed = False
    for pod in pods:
        name = pod['metadata']['name']
        uid = pod['metadata'].get('uid') or name
        for status in container_rows(pod):
            key, count = (uid, status['name']), status.get('restartCount', 0)
            if count <= seen.get(key, 0):
                continue
            row = {'pod': name, 'podUid': uid, 'container': status['name'], 'restartCount': count,
                   'previousSeenCount': seen.get(key, 0), 'at': now(),
                   'lastTerminated': (status.get('lastState') or {}).get('terminated')}
            directory.mkdir(exist_ok=True, mode=0o700)
            file = '%s.%s.%d.previous.log' % (name, status['name'], count)
            try:
                text = kubectl('logs', name, '-c', status['name'], '--previous', '--timestamps',
                               '--tail=%d' % EXIT_LOG_TAIL_LINES, '--limit-bytes=%d' % EXIT_LOG_BYTES,
                               '--request-timeout=30s', timeout=40)
                (directory/file).write_text(text)
                row.update(logFile=file, logBytes=len(text.encode()), limitBytes=EXIT_LOG_BYTES,
                           tailLines=EXIT_LOG_TAIL_LINES)
            except (subprocess.SubprocessError, OSError) as error:
                row['logError'] = type(error).__name__
                detail = getattr(error, 'stderr', None)
                if detail:
                    row['logErrorText'] = detail.strip()[:300]
            seen[key] = count
            rows.append(row)
            changed = True
    if changed:
        write_json(directory/'exits.json', rows)


def finals(kubectl, state, pods):
    """A container that ended and will not restart (restartPolicy Never: the bulk-fixture builder Job, the primer, a
    reader): save its termination record (`state.terminated`: exit code, reason, signal, times) and its log, once.
    `exits` sees only restarts, so without this a Pod that dies once and is then deleted loses its reason.
    Never raises: a failed log read is a row with its error."""
    directory = state['out']/'exits'
    seen = state.setdefault('finals', set())
    rows = state.setdefault('exits', [])
    changed = False
    for pod in pods:
        name = pod['metadata']['name']
        uid = pod['metadata'].get('uid') or name
        for status in container_rows(pod):
            ended = (status.get('state') or {}).get('terminated')
            key = (uid, status['name'])
            if not ended or ended.get('exitCode') == 0 or key in seen:
                continue
            row = {'pod': name, 'podUid': uid, 'container': status['name'], 'restartCount': status.get('restartCount', 0),
                   'final': True, 'at': now(), 'terminated': ended}
            directory.mkdir(exist_ok=True, parents=True, mode=0o700)
            file = '%s.%s.final.log' % (name, status['name'])
            try:
                text = kubectl('logs', name, '-c', status['name'], '--timestamps', '--tail=%d' % EXIT_LOG_TAIL_LINES,
                               '--limit-bytes=%d' % EXIT_LOG_BYTES, '--request-timeout=30s', timeout=40)
                (directory/file).write_text(text)
                row.update(logFile=file, logBytes=len(text.encode()), limitBytes=EXIT_LOG_BYTES, tailLines=EXIT_LOG_TAIL_LINES)
            except (subprocess.SubprocessError, OSError) as error:
                row['logError'] = type(error).__name__
                detail = getattr(error, 'stderr', None)
                if detail:
                    row['logErrorText'] = detail.strip()[:300]
            seen.add(key)
            rows.append(row)
            changed = True
    if changed:
        write_json(directory/'exits.json', rows)


def write_json(path, value):
    temp = Path(str(path) + '.partial')
    temp.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')
    os.replace(temp, path)


def controller_sample(root=Path('/')):
    """What the controller Pod itself holds, read from its own /proc and cgroup when the observer runs inside it:
    TCP sockets in use and in TIME_WAIT (the viewer actor's source ports), the ephemeral port range, and the
    cgroup's current and peak memory. A field that cannot be read is absent."""
    row = {}
    try:
        for line in (root/'proc/net/sockstat').read_text().splitlines():
            if line.startswith('TCP:'):
                fields = line.split()[1:]
                found = dict(zip(fields[::2], map(int, fields[1::2])))
                row.update(tcpInUse=found.get('inuse'), tcpTimeWait=found.get('tw'))
        low, high = (root/'proc/sys/net/ipv4/ip_local_port_range').read_text().split()
        row['portRange'] = [int(low), int(high)]
    except (OSError, ValueError):
        pass
    for key, name in (('memoryBytes', 'memory.current'), ('memoryPeakBytes', 'memory.peak')):
        try:
            row[key] = int((root/'sys/fs/cgroup'/name).read_text())
        except (OSError, ValueError):
            pass
    return row


def observe(case, out, *, interval=15, cap=2 << 30, kubectl=None, stop=None, clock=time, local=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    kubectl = kubectl or Kubectl(case)
    state = {'out': out, 'nodes': read(out/'nodes.json', {}), 'followers': {}, 'cap': cap}
    cutoff = clock.monotonic() + case.cleanup_seconds
    stop = stop or (lambda: False)
    try:
        with (out/'samples.jsonl').open('a') as rows:
            while clock.monotonic() < cutoff and not (case.runtime/'absence.json').exists() and not stop():
                if not (case.runtime/'custody.json').exists():
                    clock.sleep(2)
                    continue
                started = clock.monotonic()
                try:
                    row = sample(case, kubectl, state)
                except LookupError:
                    break
                except (subprocess.SubprocessError, OSError, KeyError, ValueError) as error:
                    row = {'at': now(), 'error': type(error).__name__}
                if local is not None:
                    row['controller'] = local()
                row['collectionSeconds'] = round(clock.monotonic() - started, 3)
                rows.write(json.dumps(row) + '\n')
                rows.flush()
                pace = SWEEP_SECONDS if (case.runtime/'terminal-pods.json').exists() else interval
                clock.sleep(max(1, pace - row['collectionSeconds']))
    finally:
        for follower in state['followers'].values():
            follower.stop()
        if state['followers']:
            write_json(out/'podlogs'/'followers.json', [f.record() for f in state['followers'].values()])
    return state


def mc(value):
    return float(value[:-1]) if value.endswith('m') else float(value) * 1000


def mib(value):
    for suffix, scale in (('Ki', 1 / 1024), ('Mi', 1), ('Gi', 1024)):
        if value.endswith(suffix):
            return float(value[:-2]) * scale
    return float(value) / (1 << 20)


def distribution(values):
    return {'n': len(values), 'min': min(values), 'median': median(values), 'max': max(values)} if values else None


def point_ids(case_dir):
    """Read the launcher's ordered load points, including any that ended without a packet."""
    return read(Path(case_dir)/'lifecycle-input.json', {}).get('loadPoints', [])


def window(case, point=None):
    """Select the executor bookends for this point, with its own controller window as a fallback."""
    result = read(case.d/'runtime'/'result.json') or read(case.d/'result.json')
    if not result and (point is None or case.d.parent.name == 'raw' and case.d.parent.parent.name == case.d.name):
        result = read(case.d.parent.parent/'result.json')
    result = result or {}
    if point is not None:
        result = next((row for row in result.get('points', []) if row['pointId'] == point), {})
    shards = (result.get('measurements') or {}).get('byShard') or []
    windows = shards[0].get('executorWindows', {}) if len(shards) == 1 else {}
    if windows:
        return ('k6 executor start to steady end',
                min(v['executorStartMs'] for v in windows.values()), max(v['steadyEndMs'] for v in windows.values()))
    if point is not None:
        start, end = load_window(case, point)
        if start is not None and end > start:
            return 'controller load window', start, end
        return 'UNMEASURED', None, None
    return ('stage ' + TRAFFIC, None, None)


# The binding's Prometheus image (deploy lab-metrics.libsonnet), run locally on a copy of the
# retained snapshot with no network.
PROMETHEUS_IMAGE = 'prom/prometheus@sha256:63805ebb8d2b3920190daf1cb14a60871b16fd38bed42b857a3182bc621f4996'
# Steady-window figures; {w} is the window in seconds, evaluated at its end.
WRITES = 'sum(increase(nightscout_http_request_seconds_count{{workload="api",method=~"POST|PUT|PATCH|DELETE",status_class="2xx"}}[{w}s]))'
QUERIES = {
    'targets': 'min_over_time(up[{w}s])',
    'cpuCores': 'rate(process_cpu_seconds_total{{job="roles"}}[{w}s])',
    'eventLoopUtilization': 'rate(nodejs_eventloop_utilization_histogram_sum[{w}s]) / rate(nodejs_eventloop_utilization_histogram_count[{w}s])',
    'eventLoopLagMeanSeconds': 'avg_over_time(nodejs_eventloop_lag_mean_seconds[{w}s])',
    'eventLoopLagP99MaxSeconds': 'max_over_time(nodejs_eventloop_lag_p99_seconds[{w}s])',
    'phaseBusySecondsPerSecond': 'sum by (pod, slice, phase) (rate(nightscout_evaluator_phase_seconds_sum[{w}s]))',
    'phaseMeanSeconds': 'sum by (pod, slice, phase) (rate(nightscout_evaluator_phase_seconds_sum[{w}s])) / sum by (pod, slice, phase) (rate(nightscout_evaluator_phase_seconds_count[{w}s]))',
    'phaseP95Seconds': 'histogram_quantile(0.95, sum by (pod, slice, phase, le) (rate(nightscout_evaluator_phase_seconds_bucket[{w}s])))',
    'pendingOldestAgeMaxSeconds': 'max_over_time(nightscout_evaluator_pending_oldest_age_seconds[{w}s])',
    'pendingOldestAgeMeanSeconds': 'avg_over_time(nightscout_evaluator_pending_oldest_age_seconds[{w}s])',
    'queuedCyclesMax': 'max_over_time(nightscout_evaluator_queued_cycles[{w}s])',
    'evaluatorTenants': 'max_over_time(nightscout_evaluator_tenants[{w}s])',
    'apiWrites2xx': WRITES,
    'statementsPerWriteByRole': 'sum by (role) (increase(nightscout_pg_statements_total[{w}s])) / scalar(' + WRITES + ')',
    'statementsByApplication': 'sum by (role, application_name) (increase(nightscout_pg_statements_total[{w}s]))',
    'statementClientMeanSeconds': 'sum by (role) (increase(nightscout_pg_statement_seconds_total[{w}s])) / sum by (role) (increase(nightscout_pg_statements_total[{w}s]))',
    # api 503 storage refusals by code and where produced (core nightscout_storage_refusals_total).
    'storageRefusalsByCodePhase': 'sum by (code, phase) (increase(nightscout_storage_refusals_total[{w}s]))',
    'httpP95Seconds': 'histogram_quantile(0.95, sum by (method, status_class, le) (rate(nightscout_http_request_seconds_bucket[{w}s])))',
    'activeBackendsByApplication': 'sum by (application_name, wait_event_type) (avg_over_time(ns_activity_backends{{backend_type="client backend",state="active"}}[{w}s]))',
    'statIoSecondsByBackend': 'sum by (backend_type) (increase(ns_stat_io_read_seconds[{w}s]) + increase(ns_stat_io_write_seconds[{w}s]) + increase(ns_stat_io_fsync_seconds[{w}s]))',
    'statIoReadsByBackend': 'sum by (backend_type) (increase(ns_stat_io_reads[{w}s]))',
    'topStatementsSeconds': 'topk(25, sum by (queryid) (increase(pg_stat_statements_seconds_total[{w}s])))',
    'topStatementsCalls': 'topk(25, sum by (queryid) (increase(pg_stat_statements_calls_total[{w}s])))',
    'statementText': 'max by (queryid, query) (last_over_time(pg_stat_statements_query_id[{w}s]))',
}
def load_directory(case, point=None):
    """Resolve the packet for one load phase in current and earlier layouts."""
    if point is not None:
        if not re.fullmatch(r'[a-z0-9](?:[-a-z0-9]{0,29}[a-z0-9])?', point):
            raise ValueError('INVALID_WORKLOAD_POINT')
        return case.d/'runtime'/'points'/point/'packet'/'load'
    for path in (case.d/'runtime'/'packet'/'load', case.d/'load'):
        if path.is_dir():
            return path
    return case.d/'runtime'/'packet'/'load'


def load_window(case, point=None):
    """Fallback bookends: the controller's load window (seconds), as ms."""
    value = read(load_directory(case, point)/'window.json') or {}
    if value.get('loadStartedAt') and value.get('loadEndedAt'):
        return value['loadStartedAt'] * 1000, value['loadEndedAt'] * 1000
    return None, None


class LocalPrometheus:
    """A network-less Prometheus on a private copy of the snapshot; queried through docker exec."""

    def __init__(self, archive, run=subprocess.run):
        import tarfile, tempfile, uuid
        self.run = run
        self.dir = tempfile.mkdtemp(prefix='case-observer-tsdb-')
        with tarfile.open(archive) as tar:
            tar.extractall(self.dir, filter='data')
        self.name = 'case-observer-tsdb-' + uuid.uuid4().hex[:12]
        self.run(['docker', 'run', '-d', '--rm', '--name', self.name, '--network', 'none', '--user', '%d:%d' % (os.getuid(), os.getgid()),
                  '-v', self.dir + ':/prometheus', PROMETHEUS_IMAGE, '--config.file=/etc/prometheus/prometheus.yml',
                  '--storage.tsdb.path=/prometheus', '--storage.tsdb.retention.time=100y', '--web.listen-address=127.0.0.1:9090'],
                 check=True, capture_output=True, timeout=120)
        for _ in range(120):
            if self.get('/-/ready', check=False):
                return
            time.sleep(1)
        raise OSError('LOCAL_PROMETHEUS_NOT_READY')

    def get(self, path, check=True):
        r = self.run(['docker', 'exec', self.name, 'wget', '-qO-', 'http://127.0.0.1:9090' + path],
                     capture_output=True, text=True, timeout=60)
        if check and r.returncode:
            raise OSError('LOCAL_PROMETHEUS_QUERY_FAILED')
        return r.stdout if r.returncode == 0 else None

    def query(self, expr, at):
        from urllib.parse import urlencode
        body = json.loads(self.get('/api/v1/query?' + urlencode({'query': expr, 'time': '%.3f' % at})))
        return [{'labels': {k: v for k, v in row['metric'].items() if k not in ('instance', 'server')},
                 'value': None if row['value'][1] in ('NaN', '+Inf', '-Inf') else float(row['value'][1])}
                for row in body['data']['result']]

    def query_range(self, expr, start, end, step):
        from urllib.parse import urlencode
        body = json.loads(self.get('/api/v1/query_range?' + urlencode(
            {'query': expr, 'start': '%.3f' % start, 'end': '%.3f' % end, 'step': '%ds' % step})))
        return [{'labels': {k: v for k, v in row['metric'].items() if k not in ('instance', 'server')},
                 'values': [(t, v) for t, v in row['values'] if v not in ('NaN', '+Inf', '-Inf')]}
                for row in body['data']['result']]

    def close(self):
        import shutil
        self.run(['docker', 'rm', '-f', self.name], capture_output=True, timeout=60)
        shutil.rmtree(self.dir, ignore_errors=True)


def prometheus_figures(case, start, end, local=LocalPrometheus, *, point=None, basis=None):
    """PromQL at the steady-window bookends over the retained snapshot; UNMEASURED when absent."""
    load = load_directory(case, point)
    receipt = read(load/'metrics-snapshot.json')
    if receipt is None:
        return {'verdict': 'UNMEASURED', 'reason': 'no metrics-snapshot.json in the load stage (labMetrics off or no load stage)'}
    if receipt.get('verdict') != 'OBSERVED':
        return {'verdict': 'UNMEASURED', 'reason': receipt.get('code')}
    basis = basis or 'k6 executor start to steady end'
    if start is None:
        start, end = load_window(case, point)
        basis = 'controller load window'
    if start is None or end <= start:
        return {'verdict': 'UNMEASURED', 'reason': 'no steady window'}
    w = max(1, int((end - start) / 1000))
    server = local(load/receipt['file'])
    try:
        figures = {name: server.query(expr.format(w=w), end / 1000) for name, expr in QUERIES.items()}
    finally:
        server.close()
    text = {row['labels'].get('queryid'): row['labels'].get('query') for row in figures.pop('statementText')}
    for name in ('topStatementsSeconds', 'topStatementsCalls'):
        for row in figures[name]:
            row['query'] = (text.get(row['labels'].get('queryid')) or '')[:160]
    return {'verdict': 'OBSERVED', 'window': {'basis': basis, 'startMs': start, 'endMs': end, 'seconds': w},
            'snapshotSha256': receipt.get('sha256'), 'figures': figures,
            'scope': 'event-loop utilization is the main thread\'s non-idle wall share, not /proc CPU; '
                     'statements per write divide every observed pool\'s statements by api 2xx write requests'}


def summarize(case, out):
    points = point_ids(case.d)
    if points:
        return {'run': case.run, 'points': [dict(pointId=point, **summarize_point(case, out, point))
                                           for point in points]}
    return summarize_point(case, out)


def summarize_point(case, out, point=None):
    out = Path(out)
    label, start, end = window(case, point)
    pods, roles, nodes, placement = {}, {}, {}, {}
    used = 0
    for line in (out/'samples.jsonl').read_text().splitlines():
        row = json.loads(line)
        if 'podUsage' not in row:
            continue
        at = datetime.fromisoformat(row['at']).timestamp() * 1000
        in_window = (start <= at < end if start is not None else point is None and row.get('stage') == TRAFFIC)
        if not in_window:
            continue
        used += 1
        for entry in row.get('placement', []):
            name, node, _ = entry.split()
            placement[name] = node
        total = {}
        for entry in row['podUsage']:
            fields = entry.split()
            if len(fields) < 4:
                continue
            pod, container, cpu, memory = fields[:4]
            cell = pods.setdefault(pod, {}).setdefault(container, {'cpuMillicores': [], 'workingSetMiB': []})
            cell['cpuMillicores'].append(mc(cpu))
            cell['workingSetMiB'].append(mib(memory))
            sums = total.setdefault(container, [0.0, 0.0, 0])
            sums[0] += mc(cpu)
            sums[1] += mib(memory)
            sums[2] += 1
        for container, (cpu, memory, count) in total.items():
            cell = roles.setdefault(container, {'cpuMillicores': [], 'workingSetMiB': [], 'pods': []})
            cell['cpuMillicores'].append(cpu)
            cell['workingSetMiB'].append(memory)
            cell['pods'].append(count)
        for node, top in (row.get('nodes') or {}).items():
            fields = (top or '').split()
            if len(fields) >= 4:
                cell = nodes.setdefault(node, {'cpuMillicores': [], 'cpuPercent': [], 'memoryMiB': []})
                cell['cpuMillicores'].append(mc(fields[1]))
                cell['cpuPercent'].append(float(fields[2].rstrip('%')))
                cell['memoryMiB'].append(mib(fields[3]))
    models = read(out/'nodes.json', {})
    every = sorted(set(nodes) | set(models) | set(placement.values()) - {'<none>'})
    return {
        'run': case.run, 'window': label, 'samples': used,
        'nodes': [{'name': node, 'cpuModel': (models.get(node) or {}).get('cpuModel', 'UNMEASURED'),
                   **{k: distribution(v) for k, v in nodes.get(node, {}).items()}} for node in every],
        # Per Pod: each evaluator ordinal separately, with the node it ran on.
        'steadyPodUsage': {pod: {'node': placement.get(pod), **{c: {k: distribution(v) for k, v in cell.items()}
                                                                for c, cell in containers.items()}}
                           for pod, containers in sorted(pods.items())},
        # Per container name, summed over its Pods in each sample (K=1: the one Pod).
        'steadyContainerUsage': {c: {'pods': max(cell['pods']), 'cpuMillicores': distribution(cell['cpuMillicores']),
                                     'workingSetMiB': distribution(cell['workingSetMiB'])}
                                 for c, cell in sorted(roles.items())},
        'podLogs': read(out/'podlogs'/'followers.json'),
        'containerExits': read(out/'exits'/'exits.json'),
        'prometheus': prometheus_figures(case, start, end, point=point, basis=label),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('run', 'observe', 'summarize'))
    parser.add_argument('case', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--interval', type=float, default=15)
    parser.add_argument('--log-cap-bytes', type=int, default=2 << 30, help='per Pod and container (default 2 GiB)')
    a = parser.parse_args(argv)
    os.umask(0o077)
    case = Case(a.case)
    if a.action == 'summarize':
        print(json.dumps(summarize(case, a.out), indent=2))
        return 0
    if a.action == 'observe':
        observe(case, a.out, interval=a.interval, cap=a.log_cap_bytes)
        return 0
    a.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (a.out/'launch.log').open('x') as log:
        controller = subprocess.Popen([sys.executable, '-B', str(HERE/'experiment.py'), 'launch',
                                       str(case.d/'lifecycle-bound.json')], stdout=log, stderr=subprocess.STDOUT)
        observe(case, a.out, interval=a.interval, cap=a.log_cap_bytes,
                stop=lambda: controller.poll() is not None)
        rc = controller.wait()
    print(json.dumps({'case': case.run, 'controllerExit': rc}))
    return rc


if __name__ == '__main__':
    sys.exit(main())
