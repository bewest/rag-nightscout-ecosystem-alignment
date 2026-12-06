"""The K receipt: one `k-receipt.json` per sealed K case (round 3, lane H8).

It binds what ran (identity, the fixture and catalogue it restored, the tenant sets) to the condition transitions the
run recorded and the verdicts of the existing assessors. It reads retained evidence files only and invents nothing: a
field whose source file is absent is `UNMEASURED`, and a signal with no producer wired here is `NO-INSTRUMENT`; neither
is green. `build` is a receipt, not a gate. `collected` (end of file) is the one place a paid or prepaid run's C5(1)
verdict is computed: the gate lines over a collected attempt, beside the same signals.

  runtime/                     the case directory's runtime folder
    fresh-copy-receipt.json      restored (LOADED receipt of fixture-files/restore.cjs, via run.py)
    packet/catchup-gate.json     caught up (catch-up gate record)
    packet/load/setup-window.json, viewer-prime.json   ready (first frames, driver JWT setup)
    packet/load/window.json      window start and end
    packet/load/drain.json       drain end (the condition drain)

Signals, per load point (runtime/points/<id>/packet/load in points mode, else runtime/packet/load), each from one producer
file, `UNMEASURED` with a reason when that file is absent or holds nothing inside the point's window. The window is the
controller's measured load window (window.json loadStartedAt to loadEndedAt), cut at rolling-restart.json restartStartedAt
when a restart segment ran, so the restart is not in the steady figures.
  roleUsage        <case>/cluster-tsdb.tar (cluster-metrics/snapshot.sh, kubelet cAdvisor) when present, else
                   <case>/observer/samples.jsonl (case_observer, kubectl top pods --containers): CPU millicores and working
                   set per container name summed over its pods per sample (api, evaluator, realtime, vcpool = connector,
                   postgres = PostgreSQL CPU and memory, the exporter and others as they appear)
  blockReads       <load>/metrics-tsdb.tar via metrics-snapshot.json (labMetrics; postgres_exporter pg_stat_database):
                   increase of blks_read and blks_hit per database over the window
  connections      the same snapshot: pg_stat_database_numbackends per database, max and mean over the window
  wal              <load>/wal-lsn.jsonl (wal_lsn.py): `steady` is the same difference with the cohort load's span left out and
                   the full-page-image counts shown beside it (statements.jsonl); the whole-window figure includes both.
                   An LSN difference, pg_current_wal_lsn() read by the controller
                   every 10 s; the exporter has no pg_stat_wal
  connectorPolls   <load>/upstream-counters.jsonl (connectors/stage.py): the synthetic upstream's request counter read
                   when scoring starts and at collection; requests to the source, not a per-connector poll count
  followerLag      <load>/connector-score.json (connectors/score.cjs): per upstream record, source availability (its
                   timestamp) to stored (the tenant API's srvCreated), and to first sight by the scorer (poll period
                   resolution); its window is the scorer's, scoring start to collection, restart segment included
  importThroughput <load>/cohort-move.json and cohort-plan.json (cohort_move.py, case field cohortMove): per-tenant load seconds
                   (the gap between consecutive load receipts of the cohort verb, the first from the load request) and rows per
                   domain from GET /v1/migration/status, cohort wall time, and the probe's socket latency p95 for marks accepted
                   inside vs outside the load interval (probe-latency-rows.jsonl); NOT_SELECTED when the case has no cohort
  catchupAlarms    <load>/catchup-alarms.json (catchup_alarms.py, case field catchupAlarms): the C5(1) alarm gate's record,
                   repeated here beside the signals (the gate itself is judged in execute.assess_stage); NOT_SELECTED without
                   an alarm subset
  clinicalTiming, evaluatorP95, isolation, restartSegment, realtimeCpuPerRead, socketEditDelete, workloadClasses
                   round 5, defined in k_instr.py
  stageSplit       <case>/observer/podlogs CLINICAL_STAGE records joined with the driver's accepted writes and the M3 rows
                   (stage_split.py): accepted → evaluator output (per evaluator pod, the stage K is sized on), accepted →
                   frame sent and accepted → delivered frame, each in the 0.5/1/2/4/5/10/30 s bands, window and restart segment;
                   `byTag` splits the steady window into deep and shallow tenants (deep_tags)
  sliceRows, bindingResource, pagesByTag
                   round 5 (lane HS), defined in k_signals.py: per-slice rows per role, the first-binding-resource line
                   (pg_stat_activity wait-event samples in statements.jsonl, cluster CPU and throttling), the deep/shallow
                   read pages (UNMEASURED with its reason)
  probeLatency     probe_latency.py re-scored over the point's probe ledgers with the deep/shallow tags: p50, p95, p99 and
                   the sample size n beside each, in the 0.5/1/2/5/15/30 s bands; the black-box check beside the m3 figure
"""
import hashlib
import re
import json
from pathlib import Path

import case_file
import k_instr
import k_signals
import probe_latency
import stage_split
import tenant_sets

UNMEASURED = {'verdict': 'UNMEASURED'}
NOT_SELECTED = {'verdict': 'NOT_SELECTED'}
SIGNALS = ('roleUsage', 'blockReads', 'connections', 'wal', 'connectorPolls', 'followerLag', 'importThroughput', 'catchupAlarms',
           'stageSplit', 'clinicalTiming', 'evaluatorP95', 'isolation', 'restartSegment', 'realtimeCpuPerRead',
           'socketEditDelete', 'sliceRows', 'bindingResource', 'pagesByTag', 'probeLatency', 'workloadClasses')
BLOCKS = {'blksRead': 'sum by (datname) (increase(pg_stat_database_blks_read[{w}s]))',
          'blksHit': 'sum by (datname) (increase(pg_stat_database_blks_hit[{w}s]))'}
CONNECTIONS = {'max': 'max by (datname) (max_over_time(pg_stat_database_numbackends[{w}s]))',
               'mean': 'max by (datname) (avg_over_time(pg_stat_database_numbackends[{w}s]))'}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    try:
        value = json.loads(Path(path).read_bytes())
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def member_ids(roster, ranges):
    """Tenant ids of the ordinals in `ranges` over the roster in host order."""
    by_host = sorted(roster, key=lambda row: row['host'])
    return [by_host[i]['id'] for i in tenant_sets.ordinals(ranges)]


def sets_section(case, roster):
    parsed = tenant_sets.validate(case['sets'], case['tenants'])
    out = {}
    for name in tenant_sets.NAMES:
        ids = member_ids(roster, parsed[name]) if parsed[name] else []
        out[name] = {'ranges': case['sets'].get(name, []), 'count': len(ids),
                     'rangesSha256': tenant_sets.digest(case['sets'].get(name, [])),
                     'idsSha256': hashlib.sha256('\n'.join(ids).encode()).hexdigest()}
    return out


def transitions(restore, packet):
    """Condition transitions: the restore (RESTORE, the first point's receipt in points mode) and one point's catch-up,
    ready, window and drain (PACKET, that point's packet directory)."""
    packet = Path(packet)
    restored = read(restore)
    gate = read(packet / 'catchup-gate.json')
    setup = read(packet / 'load/setup-window.json')
    window = read(packet / 'load/window.json')
    drain = read(packet / 'load/drain.json')
    prime = packet / 'load/viewer-prime.json'

    def at(value, *path):
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        return value if value is not None else None

    restore = {'status': at(restored, 'status'), 'pendingAtMs': at(restored, 'pendingAtMs'),
               'loadSeconds': at(restored, 'loadSeconds')} if restored else UNMEASURED
    if restored and at(restored, 'restoreMode') == 'from-snapshot':
        # A same-day rerun (rerun_snapshot.py): its restore stage is the clone of the first run's snapshot (T4), timed
        # here; the COPY time it did not run is the first run's, shown beside it, never as this run's.
        restore = dict(restore, mode='from-snapshot', loadSeconds=None,
                       restoreSeconds=at(restored, 'snapshot', 'claimsToLoadedSeconds'),
                       claimsToStoresReadySeconds=at(restored, 'snapshot', 'claimsToStoresReadySeconds'),
                       sourceLoadSeconds=at(restored, 'snapshot', 'sourceLoadSeconds'),
                       fixtureId=at(restored, 'snapshot', 'fixtureId'))
    return {
        'restored': restore,
        'caughtUp': {'verdict': gate['verdict'], 'caughtUpAtMs': gate.get('caughtUpAtMs')} if gate and 'verdict' in gate else UNMEASURED,
        'ready': {'setupUntilUnixMs': at(setup, 'setupUntilUnixMs'),
                  'viewerPrimeSha256': sha256(prime) if prime.is_file() else None} if setup else UNMEASURED,
        'window': {'startSeconds': window['loadStartedAt'], 'endSeconds': window.get('loadEndedAt')}
                  if window and 'loadStartedAt' in window else UNMEASURED,
        'drainEnd': {'startedAtMs': drain['startedAtMs'], 'endAtMs': drain['endAtMs']}
                    if drain and 'startedAtMs' in drain and 'endAtMs' in drain else UNMEASURED,
    }


def assessors(load, served_ids, judge):
    """The existing assessor (m7-joined/assessor.py) over one point's load, restricted to the tenants that point served
    (a prefix of the served set) while the follower group runs."""
    load = Path(load)
    if not load.is_dir():
        return UNMEASURED
    try:
        product = judge(load, list(served_ids))
    except Exception as error:   # the assessor's own refusal is a measurement gap, never a pass
        return {'verdict': 'UNMEASURED', 'code': type(error).__name__}
    return {'verdict': product['verdict'], 'servedTenants': len(served_ids),
            'components': {name: {'verdict': c['verdict'], 'codes': c.get('codes')}
                           for name, c in product.get('components', {}).items()}}


def unmeasured(reason):
    return {'verdict': 'UNMEASURED', 'reason': reason}


def load_dirs(runtime):
    """[(pointId or None, load directory)] in run order."""
    runtime = Path(runtime)
    control = read(runtime.parent / 'lifecycle-input.json') or {}
    points = control.get('loadPoints') or []
    if points:
        return [(point, runtime / 'points' / point / 'packet' / 'load') for point in points]
    return [(None, runtime / 'packet' / 'load')]


def steady_window(load):
    window = read(load / 'window.json') or {}
    start, end = window.get('loadStartedAt'), window.get('loadEndedAt')
    if not (isinstance(start, (int, float)) and isinstance(end, (int, float)) and end > start):
        return None
    restart = read(load / 'rolling-restart.json') or {}
    cut = restart.get('restartStartedAt')
    basis = 'controller load window'
    if isinstance(cut, (int, float)) and start < cut < end:
        end, basis = cut, 'controller load window, cut at the rolling restart'
    return {'basis': basis, 'start': start, 'end': end, 'seconds': round(end - start, 3)}


def cohort_span(load):
    """[(start, end)] epoch seconds of the cohort load (cohort-move.json), to leave out of a steady WAL figure."""
    result = (read(load / 'cohort-move.json') or {}).get('result') or {}
    lo, hi = result.get('startedAtMs'), result.get('loadEndedAtMs')
    return [(lo / 1000, hi / 1000)] if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi > lo else []


def role_usage(samples, window):
    import case_observer as o
    from datetime import datetime
    if not Path(samples).is_file():
        return unmeasured('no observer/samples.jsonl')
    roles, used, failed = {}, 0, 0
    for line in Path(samples).read_text().splitlines():
        try:
            row = json.loads(line)
            at = datetime.fromisoformat(row['at']).timestamp()
        except (ValueError, KeyError, TypeError):
            continue
        if not window['start'] <= at < window['end']:
            continue
        if not row.get('podUsage'):
            failed += 'podUsageError' in row
            continue
        used += 1
        total = {}
        for entry in row['podUsage']:
            fields = entry.split()
            if len(fields) < 4:
                continue
            cell = total.setdefault(fields[1], [0.0, 0.0, 0])
            cell[0] += o.mc(fields[2])
            cell[1] += o.mib(fields[3])
            cell[2] += 1
        for container, (cpu, memory, pods) in total.items():
            cell = roles.setdefault(container, {'cpuMillicores': [], 'workingSetMiB': [], 'pods': []})
            cell['cpuMillicores'].append(cpu)
            cell['workingSetMiB'].append(memory)
            cell['pods'].append(pods)
    if not used:
        return unmeasured('no usage sample inside the window' + (' (kubectl top failed in %d samples: no metrics API?)' % failed
                                                                    if failed else ''))
    return {'verdict': 'OBSERVED', 'samples': used, 'source': 'kubectl top pods --containers (metrics-server)',
            'byContainer': {c: {'podsMax': max(v['pods']), 'cpuMillicores': o.distribution(v['cpuMillicores']),
                                'workingSetMiB': o.distribution(v['workingSetMiB'])} for c, v in sorted(roles.items())}}


def role_usage_cluster(archive, namespace, window, local, step=60):
    """Per container name in the run namespace, from the cluster metrics stack's retained TSDB (cluster-metrics/,
    kubelet cAdvisor): CPU millicores (2 m rate) and working set MiB, summed over the container's pods at each step."""
    import case_observer as o
    if not Path(archive).is_file():
        return None
    selector = '{namespace="%s",container!="",container!="POD"}' % namespace
    prom = local(archive)
    try:
        series = {
            'cpuMillicores': prom.query_range('1000 * sum by (container)(rate(container_cpu_usage_seconds_total%s[2m]))' % selector,
                                              window['start'], window['end'], step),
            'workingSetMiB': prom.query_range('sum by (container)(container_memory_working_set_bytes%s) / 1048576' % selector,
                                              window['start'], window['end'], step),
            'pods': prom.query_range('count by (container)(container_memory_working_set_bytes%s)' % selector,
                                     window['start'], window['end'], step)}
    finally:
        prom.close()
    roles = {}
    for name, rows in series.items():
        for row in rows:
            roles.setdefault(row['labels'].get('container'), {})[name] = [float(v) for _, v in row['values']]
    roles.pop(None, None)
    if not roles:
        return unmeasured('no cAdvisor series for namespace %s inside the window' % namespace)
    return {'verdict': 'OBSERVED', 'source': 'cluster Prometheus (kubelet cAdvisor), cluster-tsdb.tar', 'stepSeconds': step,
            'byContainer': {c: {'podsMax': int(max(v.get('pods') or [0])),
                                'cpuMillicores': o.distribution(v.get('cpuMillicores', [])),
                                'workingSetMiB': o.distribution(v.get('workingSetMiB', []))} for c, v in sorted(roles.items())}}


def prometheus(load, window, local):
    receipt = read(load / 'metrics-snapshot.json')
    if receipt is None:
        return (unmeasured('no metrics-snapshot.json (labMetrics off or no load stage)'),) * 2
    if receipt.get('verdict') != 'OBSERVED' or not (load / receipt.get('file', 'metrics-tsdb.tar')).is_file():
        return (unmeasured('metrics snapshot ' + str(receipt.get('code') or 'file absent')),) * 2
    w = max(1, int(window['end'] - window['start']))
    try:
        server = local(load / receipt.get('file', 'metrics-tsdb.tar'))
        try:
            def run(queries):
                out = {}
                for name, expr in queries.items():
                    for row in server.query(expr.format(w=w), window['end']):
                        out.setdefault(row['labels'].get('datname', ''), {})[name] = row['value']
                return out
            blocks, connections = run(BLOCKS), run(CONNECTIONS)
        finally:
            server.close()
    except Exception as error:   # an unread snapshot is a gap, never a pass
        return (unmeasured('local Prometheus ' + type(error).__name__),) * 2
    common = {'snapshotSha256': receipt.get('sha256'), 'windowSeconds': w}
    return ({'verdict': 'OBSERVED', 'source': 'postgres_exporter pg_stat_database_blks_read/blks_hit, increase over the window',
             'byDatabase': blocks, **common} if blocks else unmeasured('no pg_stat_database series in the snapshot'),
            {'verdict': 'OBSERVED', 'source': 'postgres_exporter pg_stat_database_numbackends, max and mean over the window',
             'byDatabase': connections, **common} if connections else unmeasured('no pg_stat_database series in the snapshot'))


def connector_polls(path):
    path = Path(path)
    if not path.is_file():
        return unmeasured('no upstream-counters.jsonl')
    rows = []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row.get('requests'), int):
            rows.append(row)
    if len(rows) < 2 or rows[-1]['at'] <= rows[0]['at']:
        return unmeasured('fewer than two upstream counter reads')
    first, last = rows[0], rows[-1]
    seconds = last['at'] - first['at']
    return {'verdict': 'OBSERVED', 'source': 'synthetic upstream /healthz counters, scoring start to collection',
            'requests': last['requests'] - first['requests'], 'refused': last['refused'] - first['refused'],
            'served': last['served'] - first['served'], 'seconds': round(seconds, 3),
            'requestsPerSecond': round((last['requests'] - first['requests']) / seconds, 3),
            'scope': 'every connector request to its source (records and authorization), window and restart segment and drain'}


def follower_lag(path):
    score = read(path)
    if score is None:
        return unmeasured('no connector-score.json')
    if score.get('kind') != 'vcpool-connector-score':
        return unmeasured('connector score ' + str(score.get('code') or score.get('verdict')))
    return {'verdict': 'OBSERVED',
            'definition': 'per upstream record: stored = srvCreated - availability (record timestamp); visible = first sight '
                          'by the scorer - availability (resolution: the scorer poll period)',
            'window': score.get('window'), 'live': score.get('live'), 'misses': score.get('misses'), 'late': score.get('late'),
            'duplicates': score.get('duplicates'), 'scorerVerdict': score.get('verdict')}


def guarded(function, *args):
    try:
        return function(*args)
    except Exception as error:   # an unread snapshot is a gap, never a pass
        return unmeasured(type(error).__name__)


def deep_tags(case, roster):
    """{tenant id: 'deep' | 'shallow'} for the case's tenants: the fixture history spec of the base manifest names the deep-history
    ordinals (m7-joined/looping_history_v2.roles) and the roster in host order maps ordinals to ids. None when the spec or the
    roster cannot say, and the stage figures by tag then read UNMEASURED."""
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'm7-joined'))
        import looping_history_v2 as v2
        history = read(case['base'])['standard']['profile']['history']
        roles = v2.roles(history, case['tenants'])
        by_host = sorted(roster, key=lambda row: row['host'])
        return {by_host[i]['id']: ('deep' if role == 'deep' else 'shallow') for i, role in enumerate(roles)}
    except Exception:   # no history spec in the base, a short roster: tags are a gap, never a guess
        return None


def harness_checkout():
    """The harness checkout this receipt was built from (F34: every K5 record cites the branch head until it merges)."""
    import subprocess
    here = str(Path(__file__).resolve().parent)

    def git(*args):
        try:
            return subprocess.run(['git', '-C', here, *args], capture_output=True, text=True, timeout=30, check=True).stdout.strip() or None
        except Exception:
            return None
    return {'head': git('rev-parse', 'HEAD'), 'branch': git('rev-parse', '--abbrev-ref', 'HEAD'),
            'dirty': bool(git('status', '--porcelain', '--', here))}


def selected_signals(load, selected, window):
    """The case-selected actors' signals: the cohort's import throughput and the alarm gate's record."""
    import cohort_move
    out = {}
    out['importThroughput'] = guarded(cohort_move.throughput, load, window) if 'cohortMove' in selected else NOT_SELECTED
    if 'catchupAlarms' in selected:
        out['catchupAlarms'] = read(load / 'catchup-alarms.json') or unmeasured('no catchup-alarms.json')
    else:
        out['catchupAlarms'] = NOT_SELECTED
    return out


def point_signals(case_dir, load, local, tags=None, selected=frozenset(), clock_bound_ms=None):
    window = steady_window(load)
    if window is None:
        return {'window': unmeasured('no window.json'), **{name: unmeasured('no window.json') for name in SIGNALS},
                **selected_signals(load, selected, None)}
    import wal_lsn
    split = stage_split.from_load(load, Path(case_dir) / 'observer' / 'podlogs', tags=tags, clock_bound_ms=clock_bound_ms)
    blocks, connections = prometheus(load, window, local)
    rows, binding = hs_signals(case_dir, load, window, local)
    return {'window': window,
            # The cluster metrics stack's cAdvisor series when its snapshot was retained, else the kubectl top samples.
            'roleUsage': (role_usage_cluster(Path(case_dir) / 'cluster-tsdb.tar',
                                             (read(load / 'before.json') or {}).get('namespace', {}).get('name'), window, local)
                          or role_usage(Path(case_dir) / 'observer' / 'samples.jsonl', window)),
            'blockReads': blocks, 'connections': connections,
            'wal': dict(wal_lsn.over(load / wal_lsn.FILE, window['start'], window['end']),
                        steady=wal_lsn.steady(load / wal_lsn.FILE, window['start'], window['end'], cohort_span(load),
                                              load / 'statements.jsonl')),
            'connectorPolls': connector_polls(load / 'upstream-counters.jsonl'),
            'followerLag': follower_lag(load / 'connector-score.json'),
            **selected_signals(load, selected, window),
            'stageSplit': split,
            # Round 5 (k_instr.py): reductions of the split and the retained files, signals only.
            'clinicalTiming': k_instr.clinical_timing(split),
            'evaluatorP95': k_instr.evaluator_p95(split),
            'isolation': k_instr.isolation(load),
            'restartSegment': k_instr.restart_segment(load),
            'realtimeCpuPerRead': guarded(k_instr.realtime_cpu_per_read, load, window, local, case_dir),
            'socketEditDelete': k_instr.socket_edit_delete(load, window),
            'sliceRows': rows, 'bindingResource': binding, 'pagesByTag': k_signals.pages_by_tag(),
            'probeLatency': guarded(probe_summary, load, tags),
            'workloadClasses': guarded(k_instr.workload_classes, load, window, None, local)}


def probe_summary(load, tags):
    if not (load / 'probe-writes.jsonl').is_file() or not (load / 'runid').is_file():
        return unmeasured('no probe-writes.jsonl or runid')
    score = probe_latency.score(load, tags=tags)
    keep = ('verdict', 'counts', 'n', 'p50Ms', 'p95Ms', 'p99Ms', 'maxMs', 'bands', 'byTag')
    return {'verdict': 'OBSERVED', 'probeVerdict': score['verdict'], 'acceptedMarks': score['acceptedMarks'],
            'transports': {name: {k: v[k] for k in keep if k in v} for name, v in score['transports'].items()}}


def hs_signals(case_dir, load, window, local):
    """Per-slice rows and the binding-resource line (k_signals.py) from the point's load snapshot, the cluster snapshot and
    statements.jsonl; each input absent is named in the line."""
    receipt = read(load / 'metrics-snapshot.json')
    archive = load / (receipt or {}).get('file', 'metrics-tsdb.tar')
    if not receipt or receipt.get('verdict') != 'OBSERVED' or not archive.is_file():
        gap = unmeasured('no retained metrics snapshot')
        return gap, k_signals.binding_resource(gap, k_signals.activity(load / 'statements.jsonl', window), None)
    try:
        server = local(archive)
        try:
            rows = k_signals.slice_rows(server, window, read(load / 'viewer-owners.json'))
        finally:
            server.close()
        figures = None
        namespace = (read(load / 'before.json') or {}).get('namespace', {}).get('name')
        if (Path(case_dir) / 'cluster-tsdb.tar').is_file() and namespace:
            cluster_server = local(Path(case_dir) / 'cluster-tsdb.tar')
            try:
                figures = k_signals.cluster(cluster_server, namespace, window)
            finally:
                cluster_server.close()
    except Exception as error:   # an unread snapshot is a gap, never a pass
        gap = unmeasured('local Prometheus ' + type(error).__name__)
        return gap, k_signals.binding_resource(gap, k_signals.activity(load / 'statements.jsonl', window), None)
    return rows, k_signals.binding_resource(rows, k_signals.activity(load / 'statements.jsonl', window), figures,
                                            node_cores(Path(case_dir) / 'kind-node-cpuset.txt'),
                                            k_signals.host_memory(Path(case_dir) / 'host-memory.log', window))


def node_cores(path):
    """Cores of a cpuset pin recorded in the case directory ('... cpuset=0-8'), or None: then the kubelet's allocatable is the base."""
    import re
    try:
        match = re.search(r'cpuset=([0-9,-]+)', Path(path).read_text())
        return sum(int(b) - int(a) + 1 if b else 1 for a, _, b in (part.partition('-') for part in match.group(1).split(','))) if match else None
    except (OSError, ValueError):
        return None


def signals(runtime, local=None, tags=None, case=None, clock_bound_ms=None):
    if local is None:
        import case_observer
        local = case_observer.LocalPrometheus
    selected = frozenset(field for field in ('cohortMove', 'catchupAlarms') if field in (case or {}))
    return [{'pointId': point, **point_signals(Path(runtime).parent, load, local, tags, selected, clock_bound_ms)}
            for point, load in load_dirs(runtime)]


def restore_receipt(runtime):
    """The fresh COPY restore receipt: the first point's in points mode (later points reuse its restore)."""
    runtime = Path(runtime)
    loads = load_dirs(runtime)
    first = loads[0][1].parent.parent if loads[0][0] is not None else runtime
    return first / 'fresh-copy-receipt.json'


def served_counts(case, points):
    """Tenants each point served, in run order: the case's earlier points, then the whole served set."""
    served = tenant_sets.size(tenant_sets.validate(case['sets'], case['tenants'])['served'])
    earlier = [p['servedTenants'] for p in case.get('points', [])]
    return (earlier + [served])[-points:] if points else [served]


def capacity_score(case, runtime, local=None):
    """The `capacityModel` section: the render's pre-registered prediction (capacity-prediction.json, found beside the case
    or in a parent) scored against the drivers extracted from this run's retained receipt (capacity-model/receipt_drivers.py).
    The prediction error per quantity and per role is a convergence signal (C7(6)); a gap is UNMEASURED, never a failure."""
    import sys
    sys.path.append(str(Path(__file__).resolve().parent.parent / 'capacity-model'))
    case_dir = Path(runtime).parent
    found = next((d / 'capacity-prediction.json' for d in (case_dir, *case_dir.parents) if (d / 'capacity-prediction.json').exists()), None)
    if found is None:
        return unmeasured('no capacity-prediction.json from render')
    prediction_doc = json.loads(found.read_text())
    if prediction_doc.get('verdict') == 'UNMEASURED':
        return prediction_doc
    import prediction
    import receipt_drivers
    import tempfile
    with tempfile.TemporaryDirectory() as scratch:
        doc = receipt_drivers.receipt(case_dir, Path(scratch) / 'drivers.json', prom_factory=local)
    return {**prediction.score(prediction_doc, doc), 'prediction': str(found.name), 'predictionSha256': sha256(found)}


def build(case, runtime, roster, *, evidence_id, judge, heads=None, local=None):
    """The receipt of one sealed K case. `roster` is the commissioned roster rows (id, host). One entry per load point
    (the 1k segment, then the measured window), each with its transitions, the assessor over the tenants it served and
    its signals."""
    case_file.need(case_file.k_case(case), 'CASE_RECEIPT_ONLY_FOR_K')
    pins = case['pins']
    builder = case_file.read(pins['builder']['receipt'])
    restore = restore_receipt(runtime)
    restored = read(restore) or {}
    fixture = restored.get('fixture') or {}
    parsed = tenant_sets.validate(case['sets'], case['tenants'])
    served_ids = member_ids(roster, parsed['served'])
    loads = load_dirs(runtime)
    counts = served_counts(case, len(loads))
    per_signals = signals(runtime, local, tags=deep_tags(case, roster), case=case)
    points = [{'pointId': point, 'servedTenants': count, 'transitions': transitions(restore, load.parent),
               'assessors': assessors(load, served_ids[:count], judge),
               # signals only, no thresholds (no-invented-gates)
               'signals': {k: v for k, v in sig.items() if k != 'pointId'}}
              for (point, load), count, sig in zip(loads, counts, per_signals)]
    return {
        'version': 2, 'kind': 'k-receipt', 'case': case['name'], 'evidenceId': evidence_id,
        'identity': {
            'heads': {'core': pins['core']['commit'], 'deploy': pins['deploy']['commit'], 'harness': pins['harness'],
                      **(heads or {})},
            'images': {'app': pins['appImage']['reference'], 'postgres': pins['postgresImage']['reference'],
                       'fixture': builder.get('reference'), 'controller': pins['controllerImage']},
            # Facts, not gates (forward fixtures, 2026-12-05): the catalogue the fixture was built at and the one the
            # candidate's bootstrap left in the database it was restored into.
            'catalogue': {'fixture': builder.get('catalogue'), 'database': restored.get('catalogue')},
            'fixture': {'keySha256': fixture.get('keySha256'), 'manifestSha256': fixture.get('manifestSha256')},
            'base': {'path': case['base'], 'sha256': sha256(case['base'])},
            'stageBounds': case.get('stageBounds'),
            'harnessCheckout': harness_checkout(),
        },
        'sets': sets_section(case, roster),
        'points': points,
        **({'capacityModel': guarded(capacity_score, case, runtime, local)} if case.get('capacityModel') else {}),
    }


# ---------------------------------------------------------------- the C5(1) verdict of a collected run (lane R6-VERDICT)
#
# The one place a paid or prepaid run's C5(1) verdict is computed: over the collected attempt (SEAL.json + files/) on the
# workstation, after collection (paid-launcher/run.py score, prepaid.run). With latencyObservation offline-v1 the in-run
# outcome gate has no output, frame or access events (witnessSql off), so its clinical and isolation components read
# UNMEASURED; the gates below read the offline sources that measured them. A gate whose source is absent stays UNMEASURED
# (C5(1)); signals beside them decide nothing.

GATES = ('acceptedStored', 'clinicalDeadline', 'clinicalOutputScope', 'isolation', 'datastore', 'failedCompletions')
RANK = {'PASS': 0, 'NOT_SELECTED': 0, 'UNMEASURED': 1, 'FAIL': 2}
# write_outcomes.py findings that belong to the clinical paths; every other finding is storage-side.
LEDGER_CLINICAL = frozenset({'missing', 'expected-viewer-delivery-missing', 'durable-coverage-unmeasured',
                             'viewer-observation-censored', 'viewer-binding-or-frame-ledger-missing'})
LEDGER_SCOPE = frozenset({'foreign_output'})
FAILURE_LINE = re.compile(r'^(\S+) evaluator tenant \S+ entered failure: code=([A-Z0-9_]+)')


def worst(*verdicts):
    verdicts = [v if v in RANK else 'UNMEASURED' for v in verdicts] or ['UNMEASURED']
    top = max(verdicts, key=RANK.get)
    return 'PASS' if top == 'NOT_SELECTED' else top


def ledger(outcomes):
    """write_outcomes.score (result.json writeOutcomes) split into its storage, clinical-path and scope findings."""
    if not isinstance(outcomes, dict):
        return {'verdict': 'UNMEASURED', 'reason': 'no writeOutcomes'}, unmeasured('no writeOutcomes'), unmeasured('no writeOutcomes')
    verdict = outcomes.get('verdict', 'UNMEASURED')
    failures, unknowns = set(outcomes.get('failures') or ()), set(outcomes.get('unknowns') or ())

    def part(names):
        bad, gaps = sorted(failures & names), sorted(unknowns & names)
        if verdict == 'PASS':
            return {'verdict': 'PASS'}
        if not failures and not unknowns:   # a refusal with no classified finding: the ledger's own verdict
            return {'verdict': verdict if verdict in RANK else 'UNMEASURED', 'code': outcomes.get('code')}
        return {'verdict': 'FAIL' if bad else 'UNMEASURED' if gaps else 'PASS', 'failures': bad, 'unknowns': gaps}
    storage = part((failures | unknowns) - LEDGER_CLINICAL - LEDGER_SCOPE)
    return storage, part(LEDGER_CLINICAL), part(LEDGER_SCOPE)


def stage_gate(stage):
    """One stage_split stage against the 120 s deadline. The steady window gates; the restart segment is T4 (C5(2)): its
    figures are reported beside it, a late input in it never fails. An input never matched by the end of the load stays
    UNMEASURED in either part."""
    stage = stage or {}
    if stage.get('verdict') != 'OBSERVED':
        return unmeasured(stage.get('reason') or 'stage not observed')
    parts = {name: stage[name] for name in ('window', 'segment') if stage.get(name)}
    if not parts or not sum(p['n'] for p in parts.values()):
        return unmeasured('no traced input')
    late = (stage.get('window') or {}).get('maxMs')
    late = late is not None and late >= k_instr.DEADLINE_MS
    gaps = sum(p['unmatched'] + p['censored'] for p in parts.values())
    return {'verdict': 'FAIL' if late else 'UNMEASURED' if gaps else 'PASS',
            **{name: {k: p[k] for k in ('n', 'maxMs', 'unmatched', 'censored')} for name, p in parts.items()},
            **({'t4SegmentLate': True} if (stage.get('segment') or {}).get('maxMs') is not None
               and stage['segment']['maxMs'] >= k_instr.DEADLINE_MS else {})}


def catchup_gate(alarms):
    """Post-restore catch-up alarms (C5(1)): lateness is a T4 signal, reported with its figures and never a FAIL; an alarm
    never handed off by drain end fails."""
    out = {k: v for k, v in alarms.items() if k in ('verdict', 'reason', 'tenants', 'handedOff', 'late', 'missing', 'latenessMs')}
    if out.get('verdict') == 'FAIL':
        out['verdict'] = 'FAIL' if out.get('missing') else 'PASS'
    return out


def recovered_ms(signal):
    """When the planned restart's recovery ended, in epoch ms, measured: the later of the last role's settle
    (restartSegment.restartEndedAt) and every restarted realtime Pod's priming end (realtimeCpuPerRead.priming). None
    when a Pod's priming is unmeasured; the probe report then says recovery is UNMEASURED."""
    priming = (signal.get('realtimeCpuPerRead') or {}).get('priming') or {}
    pods = list((priming.get('byPod') or {}).values())
    ended = (signal.get('restartSegment') or {}).get('restartEndedAt')
    if not pods or ended is None or any(p.get('verdict') != 'OBSERVED' for p in pods):
        return None
    return max([ended * 1000] + [(p['processStart'] + p['recoverySeconds']) * 1000 for p in pods])


# C5(1), failed completions (amended 2026-12-05): one rule in every window. Only an untyped code (OTHER) or a code of
# authority or scope fails; every other code is reported, and its effect on users is judged by the clinical deadline.
HARD = frozenset(('OTHER', 'LIFECYCLE_WINDOW_ROLE_UNSAFE', 'PLATFORM_SERVING_IDENTITY_UNSAFE',
                  'LIFECYCLE_WINDOW_TENANT_AUTHORITY_REFUSED', 'LIFECYCLE_WINDOW_SCOPE_INVALID',
                  'LIFECYCLE_WINDOW_BINDING_CHANGED'))


def failed_completion_fails(code):
    return code in HARD


def failed_completions(case_dir, load):
    """The evaluator scheduler's failed-cycle line (core lib/pgstream/activity-scheduler.js: one `entered failure: code=`
    line per failing episode) in the followed evaluator logs, from the evaluator's start to the end of the drain, each
    line placed by time in the steady window or the T4 segment (the restart cut stage_split.window gives the deadline
    gate: the segment starts at the rolling restart; a line before load start is startup, T4 under C5(2), `beforeLoad`). HARD above says which codes fail."""
    followers = read_list(Path(case_dir) / 'observer/podlogs/followers.json')
    logs = [f for f in followers if f.get('container') == 'evaluator']
    if not logs:
        return unmeasured('no followed evaluator log (the case sets no roleEnv)')
    if any(f.get('truncatedAtCap') for f in logs):
        return unmeasured('an evaluator log was truncated at its cap')
    end = (read(Path(load) / 'drain.json') or {}).get('endAtMs')
    if not isinstance(end, (int, float)):
        return unmeasured('no drain end')
    win = stage_split.window(load) or {}
    cut, begin = win.get('cutMs'), win.get('startMs')
    from datetime import datetime
    by_window, after = {'steady': {}, 't4': {}, 'beforeLoad': {}}, 0
    for f in logs:
        path = Path(case_dir) / 'observer/podlogs' / f['file']
        if not path.is_file():
            return unmeasured('evaluator log %s absent' % f['file'])
        for line in path.read_text(errors='replace').splitlines():
            match = FAILURE_LINE.match(line)
            if not match:
                continue
            at = datetime.fromisoformat(match.group(1)[:26].rstrip('Z') + '+00:00').timestamp() * 1000
            if at > end:
                after += 1
                continue
            code = match.group(2)
            name = 'beforeLoad' if begin is not None and at < begin else 't4' if cut is not None and at >= cut else 'steady'
            window = by_window[name]
            window[code] = window.get(code, 0) + 1
    failing = {}
    for name, codes in by_window.items():
        for code, count in codes.items():
            if failed_completion_fails(code):
                failing[code] = failing.get(code, 0) + count
    return {'verdict': 'FAIL' if failing else 'PASS',
            'source': 'evaluator scheduler failed-cycle log lines, evaluator start to drain end, by window',
            'byWindow': by_window, 'failing': failing, 'afterDrainEnd': after, 'logs': len(logs)}


def read_list(path):
    try:
        value = json.loads(Path(path).read_bytes())
        return value if isinstance(value, list) else []
    except (OSError, ValueError):
        return []


def scheduled_jobs(case_dir, load):
    """Signal: scheduled Jobs (CronJob runs) the census saw fail (after.json scheduledJobs), each with its exit and the
    last line of its log (observer/exits). Not a gate (C5(1))."""
    after = read(Path(load) / 'after.json')
    if after is None or not isinstance(after.get('scheduledJobs'), dict):
        return unmeasured('no after.json scheduledJobs')
    exits = {row.get('podUid'): row for row in read_list(Path(case_dir) / 'observer/exits/exits.json')}
    failed = []
    for pod in after['scheduledJobs'].values():
        if pod.get('phase') != 'Failed':
            continue
        row = exits.get(pod.get('uid')) or {}
        terminated = row.get('terminated') or {}
        tail = None
        log = Path(case_dir) / 'observer/exits' / row['logFile'] if row.get('logFile') else None
        if log and log.is_file():
            lines = [l.split(' ', 1)[-1] for l in log.read_text(errors='replace').splitlines() if l.strip()]
            tail = lines[-1][:200] if lines else None
        failed.append({'job': pod.get('job'), 'workload': pod.get('workload'), 'exitCode': terminated.get('exitCode'),
                       'reason': terminated.get('reason'), 'finishedAt': terminated.get('finishedAt'), 'logTail': tail})
    return {'verdict': 'OBSERVED', 'pods': len(after['scheduledJobs']), 'failed': failed}


def c5(case_dir, load, signal, case):
    """The C5(1) gate lines of one load point."""
    load = Path(load)
    result = read(load / 'result.json') or {}
    components = (read(load / 'outcome-gate.json') or {}).get('components') or {}
    component = lambda name: components.get(name) or unmeasured('no outcome-gate.json ' + name)
    outcomes = result.get('writeOutcomes')
    storage, clinical, scope = ledger(outcomes)

    stored = component('storedWrites')
    reported = {name: ((outcomes or {}).get(name) or {}).get('reported', {}).get('uncertain')
                for name in ('ordinaryRequests', 'ordinaryDocuments', 'probeRequests')}
    accepted = {'verdict': worst(stored['verdict'], storage['verdict']),
                'sources': {'outcomeGate.storedWrites': {k: stored.get(k) for k in ('verdict', 'accepted', 'stored', 'notStored', 'codes')},
                            'writeOutcomes': storage},
                'uncertainReported': reported}

    split = (signal.get('stageSplit') or {}).get('stages') or {}
    # The probe is scored again over the retained ledgers, with the restart segment split out (the in-run record of an
    # older run judged the segment); a load directory without them keeps the recorded figure.
    probe = (probe_latency.score(load, recovered_ms=recovered_ms(signal)) if (load / 'probe-writes.jsonl').is_file()
             and (load / 'runid').is_file() else result.get('probeDelivered') or unmeasured('no probeDelivered in result.json'))
    paths = {'evaluatorOutput': stage_gate(split.get('acceptedToEvaluatorOutput')),
             'deliveredFrame': stage_gate(split.get('acceptedToDeliveredFrame')),
             'probeDelivered': {'verdict': probe.get('verdict', 'UNMEASURED'), 'counts': probe.get('counts'), 'maxMs': probe.get('maxMs'),
                                'httpMaxMs': ((probe.get('transports') or {}).get('http') or {}).get('maxMs'),
                                't4': {name: (t.get('t4') or {}) for name, t in (probe.get('transports') or {}).items()}},
             'catchupAlarms': catchup_gate(signal.get('catchupAlarms') or unmeasured('no catchupAlarms')),
             'outputAtDrain': clinical}
    deadline = {'verdict': worst(*(p.get('verdict') for p in paths.values())), 'deadlineMs': k_instr.DEADLINE_MS, 'paths': paths,
                }

    durable = ((outcomes or {}).get('documentCounts') or {}).get('durable') or {}
    breaches = component('isolation').get('codes') or []
    foreign = durable.get('FOREIGN_OUTPUT', 0) or 'FOREIGN_OUTPUT' in breaches or 'FOREIGN_FRAME' in breaches
    # write_outcomes marks a write that stored nothing and was never acknowledged (a refused 503) UNMEASURED and raises
    # durable-coverage-unmeasured only for a write that owes an output; count only those.
    owing_unmeasured = 'durable-coverage-unmeasured' in set((outcomes or {}).get('unknowns') or ())
    covered = bool(durable) and 'COVERED' in durable and set(durable) <= {'COVERED', 'UNMEASURED'} and not owing_unmeasured
    output_scope = {'verdict': 'FAIL' if foreign or scope['verdict'] == 'FAIL' else 'PASS' if covered else 'UNMEASURED',
                    'source': 'end-of-drain readback (write_outcomes): output of the input tenant, current generation and phase, '
                              'state and output checks (COVERED)', 'durable': durable}

    access = signal.get('isolation') or unmeasured('no isolation signal')
    gate_isolation = component('isolation')
    isolation = {'verdict': 'FAIL' if gate_isolation.get('verdict') == 'FAIL' or access.get('accessVerdict') == 'FAIL' else
                 'PASS' if access.get('accessVerdict') == 'PASS' and (access.get('crossTenantChecks') or 0) > 0
                 and not access.get('unmeasuredCases') else 'UNMEASURED',
                 'access': {k: access.get(k) for k in ('verdict', 'reason', 'accessVerdict', 'crossTenantChecks', 'unmeasuredCases')},
                 'outcomeGate': {k: gate_isolation.get(k) for k in ('verdict', 'codes')}}

    datastore = component('datastore')
    gates = {'acceptedStored': accepted, 'clinicalDeadline': deadline, 'clinicalOutputScope': output_scope,
             'isolation': isolation, 'datastore': {k: datastore.get(k) for k in ('verdict', 'codes', 'observations', 'reason')},
             'failedCompletions': failed_completions(case_dir, load)}
    return {'verdict': worst(*(gates[name]['verdict'] for name in GATES)), 'gates': gates}


def verify_seal(attempt):
    seal = json.loads((Path(attempt) / 'SEAL.json').read_bytes())
    root = (Path(attempt) / 'files').resolve()
    # Files collect left out because they failed their seal (campaign.collect, <case>/attempt-N.seal-check.json): absent.
    missing = (read(Path(attempt).parent / (Path(attempt).name + '.seal-check.json')) or {}).get('missingFromSeal') or []
    for relative, record in seal['files'].items():
        path = (root / relative).resolve()
        if relative in missing and not path.exists():
            continue
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size != record['bytes'] or sha256(path) != record['sha256']:
            raise ValueError('SEAL_MISMATCH:' + relative)
    return {'status': seal.get('status'), 'files': len(seal['files']), 'sealSha256': sha256(Path(attempt) / 'SEAL.json'),
            **({'missingFromSeal': missing} if missing else {})}


def collected(attempt, case, local=None, out=None, clock_bound_ms=None):
    """The run receipt of one collected attempt (<collected>/<case>/attempt-<n>: SEAL.json + files/), written to OUT
    (default <attempt>/k-receipt.json, beside the seal and outside what it lists): the signals of every load point, the failed scheduled Jobs and the C5(1)
    gate lines, whose worst is the run's verdict. CLOCK_BOUND_MS is the run's measured clock bound
    (latency_oracle.measured_clock_bound over the observer's clock-samples.jsonl); the delivered-frame join allows it."""
    attempt = Path(attempt)
    seal = verify_seal(attempt)
    files = attempt / 'files'
    runtime = files / 'runtime'
    points = []
    for (point, load), signal in zip(load_dirs(runtime), signals(runtime, local, case=case, clock_bound_ms=clock_bound_ms)):
        signal = {k: v for k, v in signal.items() if k != 'pointId'}
        points.append({'pointId': point, 'c5': c5(files, load, signal, case),
                       'scheduledJobs': scheduled_jobs(files, load), 'signals': signal})
    receipt = {'version': 1, 'kind': 'k-run-receipt', 'case': case.get('name'), 'seal': seal,
               'harnessCheckout': harness_checkout(), 'clockBoundMs': clock_bound_ms,
               'verdict': worst(*(p['c5']['verdict'] for p in points)), 'points': points}
    outage = store_outage(attempt)
    if outage:
        receipt['storeOutage'] = outage   # a reported signal; it decides nothing
    Path(out or attempt / 'k-receipt.json').write_text(json.dumps(receipt, indent=1, default=str) + '\n')
    return receipt


def store_outage(attempt):
    """The controller's evidence-store outage record of this attempt (campaign.py, evidence_store.Outage), or None: the
    collected status row has it whole (the seal included), the packet file up to the seal."""
    attempt = Path(attempt)
    try:
        number = int(attempt.name.rsplit('-', 1)[1])
        for row in json.loads((attempt.parent / 'status.json').read_bytes()).get('attempts', []):
            if row.get('attempt') == number and row.get('storeOutage'):
                return dict(row['storeOutage'], source='status.json')
    except (OSError, ValueError, IndexError, AttributeError):
        pass
    packet = read(attempt / 'files' / 'campaign-store-outage.json')
    return dict(packet, source='packet') if packet else None


def lines(receipt):
    """The verdict as text: one line per C5(1) gate and one per failed scheduled Job (signal)."""
    out = ['C5(1) verdict %s (%s)' % (receipt['verdict'], receipt.get('case'))]
    for point in receipt['points']:
        for name in GATES:
            gate = point['c5']['gates'][name]
            extra = gate.get('reason') or ''
            if name == 'clinicalDeadline':
                extra = ', '.join('%s %s' % (k, v.get('verdict')) for k, v in gate['paths'].items())
            out.append('  gate %-20s %-10s %s' % (name, gate['verdict'], extra))
        jobs = point['scheduledJobs']
        for job in jobs.get('failed') or ():
            out.append('  signal scheduledJob FAILED %s exit %s %s: %s' % (job['job'], job['exitCode'], job['reason'], job['logTail']))
        if jobs.get('verdict') != 'OBSERVED':
            out.append('  signal scheduledJobs UNMEASURED %s' % jobs.get('reason'))
    for rel in (receipt.get('seal') or {}).get('missingFromSeal') or ():
        out.append('  signal missingFromSeal %s: failed its seal at collect, not kept; signals reading it are UNMEASURED' % rel)
    for window in (receipt.get('storeOutage') or {}).get('windows', ()):
        out.append('  signal storeOutage %s -> %s, %d operations retried %s' % (
            window.get('startedAt'), window.get('endedAt'), window.get('operationsRetried', 0), window.get('operations')))
    return out


def no_prometheus(archive):
    raise OSError('LOCAL_PROMETHEUS_DISABLED')


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='C5(1) verdict of a collected attempt; writes <attempt>/k-receipt.json')
    parser.add_argument('case', type=Path)
    parser.add_argument('attempt', type=Path)
    parser.add_argument('--out', type=Path, help='where to write the receipt (default <attempt>/k-receipt.json)')
    parser.add_argument('--no-prometheus', action='store_true', help='leave the snapshot-backed signals UNMEASURED (no container)')
    parser.add_argument('--clock-samples', type=Path, help="the run's observer clock-samples.jsonl (its measured clock bound)")
    args = parser.parse_args(argv)
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'm7-joined'))
    import latency_oracle
    receipt = collected(args.attempt, case_file.load(args.case), local=no_prometheus if args.no_prometheus else None,
                        out=args.out, clock_bound_ms=latency_oracle.measured_clock_bound(args.clock_samples))
    print('\n'.join(lines(receipt)))
    return {'PASS': 0, 'FAIL': 1}.get(receipt['verdict'], 3)


if __name__ == '__main__':
    raise SystemExit(main())
