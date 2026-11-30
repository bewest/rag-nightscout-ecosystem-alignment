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
                       restartStartedAt, the time the evaluator backlog took to clear, and pages read in the segment.
  realtime_cpu_per_read  realtime process CPU seconds per realtime-role statement, per realtime slice, over the steady window.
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


def backlog_clear(path, began, ended):
    """Seconds from the end of the restart to the first catch-up sample with nothing pending and nothing overdue. 0 when the
    first sample at or after the end is already clear. Resolution is the sampler's poll period."""
    path = Path(path)
    if not path.is_file():
        return unmeasured('no catchup-backlog.jsonl')
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    rows = [r for r in rows if isinstance(r.get('readAtMs'), (int, float))]
    inside = [r for r in rows if r['readAtMs'] >= began * 1000]
    if not inside:
        return unmeasured('no backlog sample after the restart began')
    clear = lambda r: r.get('pending') == 0 and r.get('overdue') == 0
    after = [r for r in inside if r['readAtMs'] >= ended * 1000]
    first_clear = next((r for r in after if clear(r)), None)
    return {'verdict': 'OBSERVED', 'samples': len(inside),
            'maxPending': max(r.get('pending', 0) for r in inside), 'maxOverdue': max(r.get('overdue', 0) for r in inside),
            'maxOldestPendingAgeMs': max(r.get('oldestPendingAgeMs', 0) for r in inside),
            'clearAfterRestartSeconds': round(first_clear['readAtMs'] / 1000 - ended, 1) if first_clear else None,
            'cleared': first_clear is not None, 'resolutionSeconds': 30}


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
            'segmentSeconds': doc.get('segmentSeconds'),
            'roles': {r['role']: {'status': r.get('status'), 'settledSeconds': r.get('settledSeconds'),
                                  'replacedPods': r.get('replacedPods'), 'podRestarts': r.get('podRestarts')}
                      for r in doc.get('roles', [])},
            'unexpectedHttp': {'count': segment.get('unexpected'), 'statuses': segment.get('statuses')} if segment else unmeasured('no segmentSignals'),
            'typedRefusals': refused if refused is not None else unmeasured('no write-outcomes.jsonl'),
            'uncertainWrites': uncertain if uncertain is not None else unmeasured('no write-outcomes.jsonl'),
            'evaluatorCatchup': backlog_clear(load / 'catchup-backlog.jsonl', began, ended), 'pages': pages}


def realtime_cpu_per_read(load, window, local):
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
    finally:
        server.close()
    if not cpu or not reads:
        return unmeasured('no realtime process CPU or realtime statement series')
    return {'verdict': 'OBSERVED', 'windowSeconds': w,
            'basis': 'process_cpu_seconds_total increase / nightscout_pg_statements_total increase (role realtime), per pod',
            'bySlice': {pod: {'cpuSeconds': round(cpu[pod], 2), 'reads': round(reads[pod]),
                              'cpuMsPerRead': round(1000 * cpu[pod] / reads[pod], 3) if reads.get(pod) else None}
                        for pod in sorted(cpu) if pod in reads}}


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
