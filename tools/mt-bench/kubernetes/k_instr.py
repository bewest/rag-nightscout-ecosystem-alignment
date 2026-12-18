"""K receipt signals added in round 5 (X2-K5-instr). Signals only: nothing here fails a run (no-invented-gates).

Each function reads retained evidence files and returns `{'verdict': 'OBSERVED', ...}` or `{'verdict': 'UNMEASURED', 'reason'}`.

  clinical_timing      stage_split.py's accepted -> evaluator output and accepted -> delivered frame, reduced to n, p95, max
                       and the records that never matched, against the 120 s clinical deadline. The assessor's `clinical`
                       component stays UNMEASURED on K (no per-input output witness events are collected there); this is the
                       measured timing.
  evaluator_p95        the same evaluator stage per evaluator pod (one pod per slice), p95 against the 5 s level.
  isolation            packet/access.json (the access diagnostic: own-token, cross-token, invalid-token and the cross-token
                       socket observation, per witness tenant). The assessor's `isolation` component stays
                       ISOLATION_UNWITNESSED on K; this is the existing witness, named rather than duplicated.
  restart_segment      the rolling restart as its own segment: unexpected HTTP, typed refusals and uncertain writes after
                       restartStartedAt, the time the evaluator's catch-up backlog took to return to the run's own pre-restart range
                       (counted from the evaluator's own restart; a reported signal), and pages read in the segment.
  realtime_cpu_per_read  realtime process CPU seconds per realtime-role statement, per realtime slice, over the steady window;
                       and under `priming`, process CPU per priming full read per restarted realtime Pod and per node with the
                       node's CPU model (process_cpu_seconds_total and nightscout_realtime_window_full_reads_total rates
                       while the Pod's full reads run after its restart in the rolling-restart segment; RECOVERY-DIAG's method).
  workload_classes     the client mix (workloads/client_mix.py) by class: k6 request, event and document counts and per-second
                       rates over the steady window, upload and edit/delete counts, the socket_edit_delete statements, calls of
                       statements naming devicestatus_days (sealed reads), and the evaluator time-cycle count variance.
  socket_edit_delete   UPDATE and DELETE statement rates from pg_stat_statements over the steady window (statements.jsonl).
                       The product counts socket dbUpdate/dbRemove nowhere; these are the statements that reach the database.
"""
import json
import re
from pathlib import Path

import statement_window

DEADLINE_MS = 120000
EVALUATOR_LEVEL_MS = 5000   # the reported level for the evaluator stage, not a gate


def unmeasured(reason):
    return {'verdict': 'UNMEASURED', 'reason': reason}


def read(path):
    try:
        return json.loads(Path(path).read_bytes())
    except (OSError, ValueError):
        return None


def clinical_timing(split):
    if not isinstance(split, dict) or 'stages' not in split:
        return unmeasured((split or {}).get('reason') or 'no stage split')
    out = {'verdict': 'OBSERVED', 'deadlineMs': DEADLINE_MS, 'source': 'stage_split.py over observer/podlogs and the driver ledger',
           'stages': {}}
    for name in ('acceptedToEvaluatorOutput', 'acceptedToDeliveredFrame'):
        stage = split['stages'].get(name) or {}
        window = stage.get('window')
        if stage.get('verdict') != 'OBSERVED' or not window:
            out['stages'][name] = unmeasured(stage.get('reason') or 'stage not observed')
            continue
        out['stages'][name] = {'verdict': 'OBSERVED', 'n': window['n'], 'p50Ms': window.get('p50Ms'), 'p95Ms': window['p95Ms'],
                               'p99Ms': window.get('p99Ms'), 'maxMs': window['maxMs'], 'bands': window.get('bands'),
                               'unmatched': window['unmatched'], 'censored': window['censored']}
    # F30: the same stages split by tag (deep-history tenants against shallow ones), steady window.
    tagged = split.get('byTag')
    out['byTag'] = {tag: {name: {k: v[k] for k in ('n', 'p50Ms', 'p95Ms', 'p99Ms', 'maxMs', 'bands')}
                          for name, v in stages.items() if name in ('acceptedToEvaluatorOutput', 'acceptedToDeliveredFrame')}
                    for tag, stages in sorted(tagged.items())} if tagged and 'verdict' not in tagged else \
        unmeasured((tagged or {}).get('reason') or 'no stage split by tag')
    if all(s['verdict'] != 'OBSERVED' for s in out['stages'].values()):
        return unmeasured('no clinical stage observed: ' + '; '.join(s['reason'] for s in out['stages'].values()))
    return out


def evaluator_p95(split):
    stage = ((split or {}).get('stages') or {}).get('acceptedToEvaluatorOutput') or {}
    pods = stage.get('windowPerEvaluatorPod')
    if not pods:
        return unmeasured(stage.get('reason') or 'no per-evaluator-pod split')
    return {'verdict': 'OBSERVED', 'levelMs': EVALUATOR_LEVEL_MS, 'basis': 'accepted -> evaluator output per evaluator pod, steady window',
            'bySlice': {pod: {'n': v['n'], 'p95Ms': v['p95Ms'], 'aboveLevel': v['p95Ms'] is not None and v['p95Ms'] > EVALUATOR_LEVEL_MS,
                              'shareWithin5s': v['bands']['5s']['share']} for pod, v in sorted(pods.items())}}


def isolation(load):
    doc = read(Path(load).parent / 'access.json')
    if doc is None:
        return unmeasured('no packet/access.json')
    return {'verdict': 'OBSERVED', 'source': 'packet/access.json (access diagnostic)', 'accessVerdict': doc.get('verdict'),
            'crossTenantChecks': doc.get('crossTenantChecks'), 'unmeasuredCases': doc.get('unmeasuredCases'),
            'witnessTenants': len(doc.get('witnessTenants') or []), 'scope': doc.get('scope')}


def evaluator_restart_start(doc):
    """When the evaluator role's own roll began, in epoch seconds: restartStartedAt plus the settle time of every role restarted
    before it (the roller restarts roles one after another and records no per-role start). None when the evaluator was not
    restarted or an earlier role has no settle time."""
    start = doc.get('restartStartedAt')
    for record in doc.get('roles') or []:
        if record.get('role') == 'evaluator':
            return start
        if not isinstance(record.get('settledSeconds'), (int, float)):
            return None
        start += record['settledSeconds']
    return None


def backlog_clear(path, doc):
    """Seconds from the start of the evaluator's own restart (evaluator_restart_start, derived from rolling-restart.json) to the
    first catch-up sample at or after it where `pending` and `oldestPendingAgeMs` are both at or below their maximum over the
    samples taken before the restart began, in the same run: the backlog is back inside the run's own steady range. No fixed
    bound. UNMEASURED when there is no evaluator restart or no pre-restart sample. Reported, never gated. Resolution is the
    sampler's poll period."""
    path = Path(path)
    if not path.is_file():
        return unmeasured('no catchup-backlog.jsonl')
    began = doc['restartStartedAt']
    start = evaluator_restart_start(doc)
    if start is None:
        return unmeasured('no evaluator restart with settled earlier roles in rolling-restart.json')
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    rows = [r for r in rows if isinstance(r.get('readAtMs'), (int, float))]
    before = [r for r in rows if r['readAtMs'] < began * 1000]
    if not before:
        return unmeasured('no backlog sample before the restart began, so no steady range to compare against')
    inside = [r for r in rows if r['readAtMs'] >= began * 1000]
    if not inside:
        return unmeasured('no backlog sample after the restart began')
    steady_pending = max(r.get('pending', 0) for r in before)
    steady_oldest = max(r.get('oldestPendingAgeMs', 0) for r in before)
    back = lambda r: r.get('pending', 0) <= steady_pending and r.get('oldestPendingAgeMs', 0) <= steady_oldest
    first = next((r for r in inside if r['readAtMs'] >= start * 1000 and back(r)), None)
    return {'verdict': 'OBSERVED', 'samples': len(inside),
            'maxPending': max(r.get('pending', 0) for r in inside), 'maxOverdue': max(r.get('overdue', 0) for r in inside),
            'maxOldestPendingAgeMs': max(r.get('oldestPendingAgeMs', 0) for r in inside),
            'basis': 'first sample at or after the evaluator restart began with pending and oldestPendingAgeMs within the '
                     'run\'s own pre-restart maximum',
            'steadyBeforeRestart': {'samples': len(before), 'maxPending': steady_pending, 'maxOldestPendingAgeMs': steady_oldest},
            'clearAfterEvaluatorRestartSeconds': round(first['readAtMs'] / 1000 - start, 1) if first else None,
            'cleared': first is not None, 'resolutionSeconds': 30}


SLICED_ROLES = ('realtime', 'evaluator')
SOFT_RECOVERY_SECONDS = 300   # ruling 82ea55e93f: restart recovery per slice is a T4 signal against a soft 5 minutes


def per_slice(record):
    """A sliced role's one-at-a-time roll: seconds from the role's restart (then from the previous replacement's
    readiness) to each replacement Pod's readiness, against the soft 5 minutes. A replacement is a Pod uid whose first
    observed state is not ready. Reported, never gated."""
    ready = sorted(next((t for t, ok in seq if ok), None) or float('inf')
                   for seq in (record.get('readinessTransitions') or {}).values() if seq and not seq[0][1])
    steps, last = [], 0.0
    for t in ready:
        steps.append(None if t == float('inf') else round(t - last, 1))
        last = t if t != float('inf') else last
    return {'perSliceSeconds': steps, 'softTargetSeconds': SOFT_RECOVERY_SECONDS,
            'overSoftTarget': sum(1 for x in steps if x is not None and x > SOFT_RECOVERY_SECONDS),
            'notReadyWithinBound': sum(1 for x in steps if x is None)}


def restart_segment(load, statements=None):
    load = Path(load)
    doc = read(load / 'rolling-restart.json')
    if doc is None or doc.get('restartStartedAt') is None:
        return unmeasured('no rolling-restart.json with a started restart')
    began, ended = doc['restartStartedAt'], doc.get('restartEndedAt') or doc['restartStartedAt']
    signals = doc.get('segmentSignals') or {}
    segment = signals.get('http', {}).get('segment') or {}
    refused = uncertain = None
    ledger = load / 'write-outcomes.jsonl'
    if ledger.is_file():
        refused = uncertain = 0
        for line in ledger.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row[2] >= began * 1000:
                refused += row[4] == 'refused'
                uncertain += row[4] == 'uncertain'
    pages = unmeasured('no statements.jsonl')
    path = Path(statements) if statements else load / 'statements.jsonl'
    if path.is_file():
        win = statement_window.window(statement_window.samples(path), began, ended)
        if win.get('verdict') == 'MEASURED':
            by_role = {}
            for row in win['statements']:
                by_role[row['role']] = by_role.get(row['role'], 0) + row['pagesPerSecond'] * win['seconds']
            pages = {'verdict': 'OBSERVED', 'seconds': win['seconds'], 'pagesByRole': {r: round(v) for r, v in sorted(by_role.items())},
                     'pagesTotal': round(sum(by_role.values()))}
        else:
            pages = unmeasured(win.get('code'))
    return {'verdict': 'OBSERVED', 'restartStartedAt': began, 'restartEndedAt': ended,
            'segmentSeconds': doc.get('segmentSeconds'), 'roleSeconds': doc.get('roleSeconds'),
            'roles': {r['role']: dict({'status': r.get('status'), 'settledSeconds': r.get('settledSeconds'),
                                       'boundSeconds': r.get('boundSeconds'),
                                       'replacedPods': r.get('replacedPods'), 'podRestarts': r.get('podRestarts')},
                                      **per_slice(r) if r.get('role') in SLICED_ROLES else {})
                      for r in doc.get('roles', [])},
            'unexpectedHttp': {'count': segment.get('unexpected'), 'statuses': segment.get('statuses')} if segment else unmeasured('no segmentSignals'),
            'typedRefusals': refused if refused is not None else unmeasured('no write-outcomes.jsonl'),
            'uncertainWrites': uncertain if uncertain is not None else unmeasured('no write-outcomes.jsonl'),
            'evaluatorCatchup': backlog_clear(load / 'catchup-backlog.jsonl', doc), 'pages': pages}


def realtime_cpu_per_read(load, window, local, case_dir=None):
    receipt = read(Path(load) / 'metrics-snapshot.json')
    if not receipt or receipt.get('verdict') != 'OBSERVED' or not (Path(load) / receipt.get('file', 'metrics-tsdb.tar')).is_file():
        return unmeasured('no retained metrics snapshot')
    w = max(1, int(window['end'] - window['start']))
    server = local(Path(load) / receipt.get('file', 'metrics-tsdb.tar'))
    try:
        cpu = {r['labels'].get('pod'): r['value'] for r in server.query(
            'sum by (pod)(increase(process_cpu_seconds_total{role="realtime"}[%ds]))' % w, window['end'])}
        reads = {r['labels'].get('pod'): r['value'] for r in server.query(
            'sum by (pod)(increase(nightscout_pg_statements_total{role="realtime"}[%ds]))' % w, window['end'])}
        try:
            priming = priming_cpu_per_full_read(load, server, case_dir)
        except Exception as error:   # the priming figure is a signal; its gap never hides the steady figure
            priming = unmeasured(type(error).__name__)
    finally:
        server.close()
    if not cpu or not reads:
        return dict(unmeasured('no realtime process CPU or realtime statement series'), priming=priming)
    return {'verdict': 'OBSERVED', 'windowSeconds': w,
            'basis': 'process_cpu_seconds_total increase / nightscout_pg_statements_total increase (role realtime), per pod',
            'bySlice': {pod: {'cpuSeconds': round(cpu[pod], 2), 'reads': round(reads[pod]),
                              'cpuMsPerRead': round(1000 * cpu[pod] / reads[pod], 3) if reads.get(pod) else None}
                        for pod in sorted(cpu) if pod in reads},
            'priming': priming}


PRIMING_STEP_SECONDS = 5
PRIMING_TAIL_SECONDS = 600   # after the restart's bound, for slices still rolling (launch 2b: last start +210 s)
PRIMING_FLAT_SECONDS = 30    # priming has ended when the next 30 s add at most PRIMING_FLAT_READS full reads
PRIMING_FLAT_READS = 2       # steady full reads (deletes, checks) run at about one per 30 s per slice (launch 2b)


def priming_cpu_per_full_read(load, server, case_dir=None):
    """Process CPU per priming full read of each realtime Pod restarted in the rolling restart, and per node with its CPU
    model (signal; maintainer -98 2026-12-02: whether the 8168 nodes cost ~3x the workstation per priming read). From the
    retained snapshot, per Pod, the new process's counters (the old process's series is stale-marked at its deletion):
    from its first sample to the first sample after which the next 30 s add at most 2 full reads,
    increase(process_cpu_seconds_total) / increase(nightscout_realtime_window_full_reads_total) (RECOVERY-DIAG's series).
    Node: load/after.json; CPU model: the case observer's nodes.json."""
    doc = read(Path(load) / 'rolling-restart.json') or {}
    began = doc.get('restartStartedAt')
    realtime = next((r for r in doc.get('roles', []) if r.get('role') == 'realtime'), None)
    if began is None or realtime is None or realtime.get('status') not in ('SETTLED', 'NOT_SETTLED'):
        return unmeasured('no realtime restart in rolling-restart.json')
    until = (doc.get('restartEndedAt') or began) + PRIMING_TAIL_SECONDS
    starts = {r['labels'].get('pod'): r['value'] for r in server.query(
        'max by (pod)(max_over_time(process_start_time_seconds{role="realtime"}[%ds]))' % max(1, int(until - began)), until)
        if r['value'] is not None}
    restarted = {pod: start for pod, start in starts.items() if start >= began}
    if not restarted:
        return unmeasured('no realtime process started inside the restart segment')

    def series(expr):
        out = {}
        for row in server.query_range(expr, began, until, PRIMING_STEP_SECONDS):
            out[row['labels'].get('pod')] = sorted((float(t), float(v)) for t, v in row['values'])
        return out
    reads = series('sum by (pod)(nightscout_realtime_window_full_reads_total{role="realtime"})')
    cpu = series('sum by (pod)(process_cpu_seconds_total{role="realtime"})')
    if not reads:
        return unmeasured('no nightscout_realtime_window_full_reads_total series')
    pods_after = (read(Path(load) / 'after.json') or {}).get('pods') or {}
    models = read(Path(case_dir) / 'observer' / 'nodes.json') if case_dir else None
    by_pod = {}
    for pod, start in sorted(restarted.items()):
        node = (pods_after.get(pod) or {}).get('nodeName')
        row = {'node': node, 'cpuModel': ((models or {}).get(node) or {}).get('cpuModel', 'UNMEASURED') if node else 'UNMEASURED',
               'processStart': start}
        samples = [(t, v) for t, v in reads.get(pod) or () if t >= start]
        drop = max((i for i in range(1, len(samples)) if samples[i][1] < samples[i - 1][1]), default=0)
        samples = samples[drop:]   # a sample still read from the old process's series ends at the reset
        at = dict(samples)
        end = next((t for t, v in samples if v > samples[0][1] and t + PRIMING_FLAT_SECONDS <= samples[-1][0]
                    and max(w for u, w in samples if u <= t + PRIMING_FLAT_SECONDS) - v <= PRIMING_FLAT_READS), None)
        used = dict(cpu.get(pod) or ())
        if not samples or end is None or samples[0][0] not in used or end not in used:
            by_pod[pod] = dict(row, verdict='UNMEASURED', reason='no priming full reads, no end of priming, or no CPU samples')
            continue
        first = samples[0][0]
        n, c = at[end] - at[first], used[end] - used[first]
        by_pod[pod] = dict(row, verdict='OBSERVED', fromSeconds=round(first - start, 1), primingSeconds=round(end - first, 1),
                           recoverySeconds=round(end - start, 1),
                           overSoftTarget=end - start > SOFT_RECOVERY_SECONDS,
                           fullReads=round(n), cpuSeconds=round(c, 2),
                           fullReadsPerSecond=round(n / (end - first), 2) if end > first else None,
                           cpuMsPerFullRead=round(1000 * c / n, 1) if n else None)
    by_node = {}
    for pod, row in by_pod.items():
        if row['verdict'] == 'OBSERVED':
            cell = by_node.setdefault(row['node'] or 'UNMEASURED', {'cpuModel': row['cpuModel'], 'pods': [], 'fullReads': 0, 'cpuSeconds': 0.0})
            cell['pods'].append(pod)
            cell['fullReads'] += row['fullReads']
            cell['cpuSeconds'] = round(cell['cpuSeconds'] + row['cpuSeconds'], 2)
    for cell in by_node.values():
        cell['cpuMsPerFullRead'] = round(1000 * cell['cpuSeconds'] / cell['fullReads'], 1) if cell['fullReads'] else None
    return {'verdict': 'OBSERVED' if any(r['verdict'] == 'OBSERVED' for r in by_pod.values()) else 'UNMEASURED',
            'softTargetSeconds': SOFT_RECOVERY_SECONDS,
            'basis': 'per restarted realtime Pod (new process): increase of process_cpu_seconds_total / increase of '
                     'nightscout_realtime_window_full_reads_total from its first sample to the end of priming (the next %d s add '
                     '<= %d full reads); node from after.json, CPU model from observer/nodes.json' % (PRIMING_FLAT_SECONDS, PRIMING_FLAT_READS),
            'byPod': by_pod, 'byNode': dict(sorted(by_node.items()))}


EDIT = re.compile(r'^\s*(UPDATE|DELETE)\b', re.I)


def socket_edit_delete(load, window, statements=None):
    path = Path(statements) if statements else Path(load) / 'statements.jsonl'
    if not path.is_file():
        return unmeasured('no statements.jsonl')
    win = statement_window.window(statement_window.samples(path), window['start'], window['end'])
    if win.get('verdict') != 'MEASURED':
        return unmeasured(win.get('code'))
    out = {}
    for row in win['statements']:
        match = EDIT.match(row['query'])
        if match:
            cell = out.setdefault(row['role'], {'UPDATE': 0, 'DELETE': 0})
            cell[match.group(1).upper()] += row['calls']
    summary = read(Path(load) / 'k6-summary.json') or {}
    http = (summary.get('metrics') or {}).get('m7_edit_delete_requests')
    return {'verdict': 'OBSERVED', 'source': 'pg_stat_statements via statements.jsonl', 'seconds': win['seconds'],
            'callsByRole': out,
            'perSecondByRole': {r: {k: round(v / win['seconds'], 4) for k, v in c.items()} for r, c in sorted(out.items())},
            'httpEditDeleteRequests': (http.get('values', http) or {}).get('count') if isinstance(http, dict) else None,
            'note': 'statements that reach the database, by role; REST edits and deletes are included, socket dbUpdate/dbRemove '
                    'are not counted by the product (round 6)'}


MIX_CLASSES = ('v3_last_modified', 'v3_history', 'range_read', 'backlog')
UPLOAD_SHAPES = ('w_sgv', 'w_devicestatus', 'w_treatments_v3')
TIME_CYCLE_QUERY = 'sum(increase(nightscout_evaluator_phase_seconds_count{phase="time"}[30s]))'
SERIES = re.compile(r'^(m7_[a-z_]+)(?:\{(.*)\})?$')


def counter(row):
    if not isinstance(row, dict):
        return None
    value = row.get('count', (row.get('values') or {}).get('count'))
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def mix_series(metrics):
    """k6 summary counters named m7_mix_*: {metric: [(tags, count)]}."""
    out = {}
    for name, row in metrics.items():
        match = SERIES.match(name)
        count = counter(row)
        if match and match.group(1).startswith('m7_mix_') and count is not None:
            tags = dict(t.split(':', 1) for t in match.group(2).split(',')) if match.group(2) else {}
            out.setdefault(match.group(1), []).append((tags, count))
    return out


def time_cycle_variance(tsdb, window):
    """Evaluator time-cycle count per 30 s bin (review B's query) from an opened retained TSDB reader (`query_range`): bins, mean,
    sd, min, max. A 120 s point gives about 4 bins: a signal only."""
    start, end = window['start'], window['end']
    rows = tsdb.query_range(TIME_CYCLE_QUERY, start, end, 30)
    values = [float(v) for _, v in (rows[0]['values'] if rows else [])]
    if not values:
        return unmeasured('no nightscout_evaluator_phase_seconds_count{phase="time"} series in the window')
    mean = sum(values) / len(values)
    sd = (sum((v - mean) ** 2 for v in values) / (len(values) - 1)) ** 0.5 if len(values) > 1 else None
    return {'verdict': 'OBSERVED', 'query': TIME_CYCLE_QUERY, 'binSeconds': 30, 'bins': len(values), 'mean': round(mean, 2),
            'sd': None if sd is None else round(sd, 2), 'min': min(values), 'max': max(values)}


def devicestatus_days(load, window, statements=None):
    path = Path(statements) if statements else Path(load) / 'statements.jsonl'
    if not path.is_file():
        return unmeasured('no statements.jsonl')
    win = statement_window.window(statement_window.samples(path), window['start'], window['end'])
    if win.get('verdict') != 'MEASURED':
        return unmeasured(win.get('code'))
    rows = [r for r in win['statements'] if 'devicestatus_days' in r['query']]
    if not rows:
        # The retained text is cut at 160 characters: a statement that names the table later is invisible here.
        return unmeasured('no retained statement text names devicestatus_days (text is cut at 160 characters), so zero is not shown')
    by_role = {}
    for r in rows:
        by_role[r['role']] = by_role.get(r['role'], 0) + r['calls']
    return {'verdict': 'OBSERVED', 'seconds': win['seconds'], 'callsByRole': by_role, 'statements': len(rows),
            'perSecond': round(sum(by_role.values()) / win['seconds'], 4)}


def workload_classes(load, window, statements=None, local=None):
    """The client mix by class. Counts are the k6 run's (the summary has no windowed counts); rates divide by the steady window
    seconds, so a run longer than the window overstates them (read-derived). Signals only."""
    summary = read(Path(load) / 'k6-summary.json')
    metrics = (summary or {}).get('metrics')
    if not isinstance(metrics, dict):
        return unmeasured('no k6-summary.json')
    series = mix_series(metrics)
    if not series:
        return unmeasured('no m7_mix_* counters in k6-summary.json (clientMix off, or the counters were not retained)')
    seconds = max(1.0, float(window['end'] - window['start']))
    classes = {}
    for name in MIX_CLASSES:
        ops, status = {}, {}
        for tags, count in series.get('m7_mix_requests', []):
            if tags.get('mix_class') == name:
                ops[tags['op']] = ops.get(tags['op'], 0) + count
                status[tags['status_class']] = status.get(tags['status_class'], 0) + count
        total = sum(ops.values())
        events = sum(c for t, c in series.get('m7_mix_events', []) if t.get('mix_class') == name)
        documents = sum(c for t, c in series.get('m7_mix_documents', []) if t.get('mix_class') == name)
        if not any(t.get('mix_class') == name for t, _ in series.get('m7_mix_requests', [])):
            continue   # the class was not configured
        classes[name] = {'requests': total, 'requestsPerSecond': round(total / seconds, 4), 'events': events,
                         'eventsPerSecond': round(events / seconds, 5), 'documents': documents,
                         'documentsPerSecond': round(documents / seconds, 4), 'byOp': dict(sorted(ops.items())),
                         'statusClasses': {k: v for k, v in sorted(status.items()) if v}}
    uploads = {}
    for shape in UPLOAD_SHAPES:
        count = counter(metrics.get('m7_http_attempts{http_shape:%s}' % shape))
        uploads[shape] = count if count is not None else 'UNMEASURED'
    edit = {}
    for key, row in metrics.items():
        match = re.match(r'^m7_edit_delete\{op:([a-z0-9_]+),status_class:([a-z0-9]+)\}$', key)
        if match and counter(row):
            edit[match.group(1)] = edit.get(match.group(1), 0) + counter(row)
    out = {'verdict': 'OBSERVED', 'basis': 'k6 counters over the run, per second over the steady window', 'windowSeconds': seconds,
           'classes': classes, 'httpMixRequests': sum(c for _, c in series.get('m7_mix_http_requests', [])),
           'uploadAttemptsByShape': uploads, 'editDeleteByOp': dict(sorted(edit.items())),
           'socketEditDelete': socket_edit_delete(load, window, statements),
           'devicestatusDays': devicestatus_days(load, window, statements),
           'timeCycleVariance': unmeasured('no retained metrics snapshot or no reader')}
    snapshot = read(Path(load) / 'metrics-snapshot.json')
    if local is not None and snapshot and snapshot.get('verdict') == 'OBSERVED' and (Path(load) / snapshot.get('file', 'metrics-tsdb.tar')).is_file():
        try:
            server = local(Path(load) / snapshot.get('file', 'metrics-tsdb.tar'))
            try:
                out['timeCycleVariance'] = time_cycle_variance(server, window)
            finally:
                server.close()
        except Exception as error:   # an unread snapshot is a gap, never a pass
            out['timeCycleVariance'] = unmeasured(type(error).__name__)
    return out
