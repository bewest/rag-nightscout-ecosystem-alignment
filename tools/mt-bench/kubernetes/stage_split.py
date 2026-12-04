"""Per-stage latency of one load point (C5(2), C5(7); round 4, lane H4): accepted → evaluator output, and accepted →
delivered frame, as two independent stages (C2(5)–(6): frames no longer wait for the evaluator).

Carried over from the compose probe's split (artifacts browser-path-20261123/probe/split.js), which joined the core's
opt-in `CLINICAL_STAGE` records (`NS_CLINICAL_STAGE_TRACE=<fraction>`, core lib/diagnostics/clinical-stages.js) with the
probe's writes. Here the writes are the driver's accepted writes (the k6 `m7-input-accepted` lines that the M3 oracle
reads), and the records are the evaluator and realtime pod logs the case observer follows (<case>/observer/podlogs).

  accepted → evaluator output   per accepted write of a traced tenant: the first `evaluator.complete` record of that
                                tenant whose `covered` is at or after the write's stored stamp (write-outcomes.jsonl,
                                field 6[0]); lag max(0, complete.at - acceptedAt), since the evaluator can complete and
                                log before the HTTP response reaches the driver. A write with no stored stamp falls back
                                to the first complete at or after acceptance and is counted in `joinedByClock`. Grouped
                                per evaluator pod (one pod per slice), which is the stage K is sized on (C5(3)).
  accepted → frame sent         the first `realtime.frame` record of that tenant with sent > 0 at or after acceptance
                                (realtime's own send; traced tenants only).
  accepted → delivered frame    the M3 oracle's rows (m3-latency-rows.jsonl: viewer receipt), every viewed tenant. This
                                all-viewer distribution is the primary delivered-stage figure; the probe (probe_latency.py)
                                is the black-box check beside it. Given the run's measured clock bound (clock_bound_ms,
                                latency_oracle.measured_clock_bound), the rows are joined again from k6 and
                                viewer-frames.jsonl with that bound (the in-cluster oracle has no clock samples).

`tags` ({tenant: tag}, e.g. 'deep' for the fixture's deep-history slice, 'shallow' for the rest, 'untagged' for a tenant outside the roster; k_receipt.deep_tags builds
it) adds `byTag`: the steady-window stats of each stage per tag. Read pages per tag are not measured here:
pg_stat_statements has no tenant dimension (k_signals.pages_by_tag says so).

Each stage reports n, p50/p95/p99/max and the 500 ms, 1, 2, 4, 5, 10 and 30 s bands, inside the steady window (cut at a rolling
restart) and in the restart segment separately. A signal only: nothing here fails a run (C5(1)). A stage with no records
is UNMEASURED with its reason, never green. Clock basis: the driver, evaluator and realtime wall clocks; on kind they are
one host clock, on several nodes their offset is not measured here.

    python3 stage_split.py LOAD_DIR PODLOGS_DIR > stage-split.json
"""
import json
import math
import sys
from pathlib import Path

DEADLINE_MS = 120000
BANDS_MS = (500, 1000, 2000, 4000, 5000, 10000, 30000)
MARK = 'CLINICAL_STAGE '


def band_name(edge):
    return '%dms' % edge if edge < 1000 else '%ds' % (edge // 1000)


def pct(values, p):
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(p / 100 * len(s)) - 1))]


def stats(lags, unmatched=0, censored=0):
    n = len(lags)
    out = {'n': n, 'unmatched': unmatched, 'censored': censored, 'p50Ms': pct(lags, 50), 'p95Ms': pct(lags, 95),
           'p99Ms': pct(lags, 99), 'maxMs': max(lags) if lags else None, 'bands': {}}
    for edge in BANDS_MS:
        within = sum(1 for v in lags if v <= edge)
        out['bands'][band_name(edge)] = {'within': within, 'share': round(within / n, 4) if n else None}
    return out


def records(podlogs):
    """{stage: {tenant: [(at, pod, record)]}} from every *.evaluator.log and *.realtime.log, sorted by `at`."""
    out = {}
    for path in sorted(Path(podlogs).glob('*.log')):
        pod = path.name.split('.', 1)[0]
        with open(path, errors='replace') as stream:
            for line in stream:
                at = line.find(MARK)
                if at < 0:
                    continue
                try:
                    row = json.loads(line[at + len(MARK):])
                except ValueError:
                    continue
                if isinstance(row, dict) and isinstance(row.get('tenant'), str) and isinstance(row.get('at'), (int, float)):
                    out.setdefault(row.get('stage'), {}).setdefault(row['tenant'], []).append((row['at'], pod, row))
    for by_tenant in out.values():
        for rows in by_tenant.values():
            rows.sort(key=lambda r: r[0])
    return out


def first_at_or_after(rows, at, keep=lambda row: True):
    for when, pod, row in rows:
        if when >= at and keep(row):
            return when, pod
    return None


def first_covering(rows, stamp):
    """The first evaluator.complete (when, pod) whose `covered` is at or after STAMP, else None."""
    for when, pod, row in rows:
        try:
            covered = int(row.get('covered'))   # the record carries the stamp as a decimal string
        except (TypeError, ValueError):
            continue
        if covered >= stamp:
            return when, pod
    return None


def stamps(load):
    """{(tenant, domain, keyMs): stored stamp} from write-outcomes.jsonl; {} when the file is absent."""
    out = {}
    try:
        stream = open(Path(load) / 'write-outcomes.jsonl')
    except OSError:
        return out
    with stream:
        for line in stream:
            try:
                row = json.loads(line)
                if isinstance(row[6], list) and row[6] and isinstance(row[6][0], (int, float)):
                    out[(row[0], row[1], row[2])] = row[6][0]
            except (ValueError, IndexError, TypeError):
                continue
    return out


def window(load):
    def read(name):
        try:
            return json.loads((Path(load) / name).read_bytes())
        except (OSError, ValueError):
            return {}
    w = read('window.json')
    start, end = w.get('loadStartedAt'), w.get('loadEndedAt')
    cut = read('rolling-restart.json').get('restartStartedAt')
    if not (isinstance(start, (int, float)) and isinstance(end, (int, float))):
        return None
    return {'startMs': start * 1000, 'endMs': end * 1000,
            'cutMs': cut * 1000 if isinstance(cut, (int, float)) and start < cut < end else None}


def split(writes, recs, delivered, win, end_ms=None, tags=None, stored=None):
    """writes: [(tenant, domain, keyMs, acceptedAtMs, ...)]; recs: records(); delivered: M3 rows;
    stored: {(tenant, domain, keyMs): stamp} from stamps(), the evaluator join key. -> stage summary."""
    complete = recs.get('evaluator.complete', {})
    frames = recs.get('realtime.frame', {})
    traced = set(complete) | set(recs.get('evaluator.receipt', {}))
    last = end_ms if end_ms is not None else max((r[0] for rows in complete.values() for r in rows), default=None)
    segment = lambda at: 'segment' if win and win['cutMs'] is not None and at >= win['cutMs'] else 'window'
    inside = lambda at: win is None or win['startMs'] <= at <= win['endMs']
    lags = {'evaluator': {'window': [], 'segment': []}, 'sent': {'window': [], 'segment': []},
            'delivered': {'window': [], 'segment': []}}
    per_pod = {}
    by_tag = {}   # {tag: {stage: [lags]}} inside the steady window

    def tagged(stage, tenant, lag):
        if tags is not None:
            by_tag.setdefault(tags.get(tenant, 'untagged'), {}).setdefault(stage, []).append(lag)
    misses = {'evaluator': {'window': [0, 0], 'segment': [0, 0]}, 'sent': {'window': [0, 0], 'segment': [0, 0]}}

    def miss(stage, part, at):
        late = last is not None and last - at >= DEADLINE_MS
        misses[stage][part][0 if late else 1] += 1

    by_clock = 0
    for tenant, domain, key, at, *_ in writes:
        if tenant not in traced or not inside(at):
            continue
        part = segment(at)
        stamp = (stored or {}).get((tenant, domain, key))
        if stamp is None:
            by_clock += 1
            hit = first_at_or_after(complete.get(tenant, ()), at)
        else:
            hit = first_covering(complete.get(tenant, ()), stamp)
        if hit:
            lag = max(0, hit[0] - at)
            lags['evaluator'][part].append(lag)
            if part == 'window':
                per_pod.setdefault(hit[1], []).append(lag)
                tagged('evaluator', tenant, lag)
        else:
            miss('evaluator', part, at)
        sent = first_at_or_after(frames.get(tenant, ()), at, lambda row: (row.get('sent') or 0) > 0)
        if sent:
            lags['sent'][part].append(sent[0] - at)
            if part == 'window':
                tagged('sent', tenant, sent[0] - at)
        elif frames:
            miss('sent', part, at)
    for row in delivered:
        if inside(row['acceptedAtMs']):
            lags['delivered'][segment(row['acceptedAtMs'])].append(row['lagMs'])
            if segment(row['acceptedAtMs']) == 'window':
                tagged('delivered', row.get('tenant'), row['lagMs'])
    out = {'version': 1, 'kind': 'stage-split-v1', 'bandsMs': list(BANDS_MS), 'tracedTenants': len(traced),
           'joinedByClock': by_clock,
           'clockBasis': 'driver, evaluator and realtime wall clocks; one host on kind, offset not measured across nodes',
           'stages': {}}
    names = {'evaluator': 'acceptedToEvaluatorOutput', 'sent': 'acceptedToFrameSent', 'delivered': 'acceptedToDeliveredFrame'}
    for stage, name in names.items():
        if stage == 'evaluator' and not complete:
            out['stages'][name] = {'verdict': 'UNMEASURED', 'reason': 'no evaluator.complete records (NS_CLINICAL_STAGE_TRACE unset?)'}
            continue
        if stage == 'sent' and not frames:
            out['stages'][name] = {'verdict': 'UNMEASURED', 'reason': 'no realtime.frame records'}
            continue
        if stage == 'delivered' and not delivered:
            out['stages'][name] = {'verdict': 'UNMEASURED', 'reason': 'no M3 rows'}
            continue
        row = {'verdict': 'OBSERVED'}
        for part in ('window', 'segment'):
            unmatched, censored = misses[stage][part] if stage in misses else (0, 0)
            row[part] = stats(lags[stage][part], unmatched, censored)
        out['stages'][name] = row
    if per_pod:
        out['stages']['acceptedToEvaluatorOutput']['windowPerEvaluatorPod'] = {
            pod: stats(v) for pod, v in sorted(per_pod.items())}
    if tags is not None:
        out['byTag'] = {tag: {names[stage]: stats(lags_) for stage, lags_ in sorted(stages.items())}
                        for tag, stages in sorted(by_tag.items())}
        out['tagCounts'] = {tag: sum(1 for v in tags.values() if v == tag) for tag in sorted(set(tags.values()))}
    else:
        out['byTag'] = {'verdict': 'UNMEASURED', 'reason': 'no tenant tags (the fixture history spec or the roster was not given)'}
    return out


def from_load(load, podlogs, tags=None, clock_bound_ms=None):
    """The split of one retained load point; UNMEASURED with a reason when its inputs are absent. A measured clock bound
    re-joins the delivered rows with it (latency_oracle.join); without one the in-run rows are read as written."""
    load = Path(load)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'm7-joined'))
    import latency_oracle
    run_file = load / 'runid'
    if not run_file.is_file() or not Path(podlogs).is_dir():
        return {'verdict': 'UNMEASURED', 'reason': 'no runid or no observer podlogs'}
    run = run_file.read_text().strip()
    paths = [p for p in (sorted(load.glob('k6-shard-*.log')) or [load / 'k6.log']) if p.is_file()]
    writes, counts = latency_oracle.accepted(paths, run)
    delivered = []
    rows = load / 'm3-latency-rows.jsonl'
    ledger = load / 'viewer-frames.jsonl'
    rejoined = bool(clock_bound_ms) and ledger.is_file()
    if rejoined:
        _, delivered = latency_oracle.join(writes, latency_oracle.frames(ledger, run), 0, clock_bound_ms)
    elif rows.is_file():
        delivered = [json.loads(line) for line in rows.read_text().splitlines() if line.strip()]
    win = window(load)
    out = split(writes, records(podlogs), delivered, win, end_ms=win['endMs'] if win else None, tags=tags, stored=stamps(load))
    out.update(run=run, driver=counts, window=win, deliveredClockBoundMs=clock_bound_ms,
               deliveredSource='rejoined with the measured clock bound' if rejoined else 'm3-latency-rows.jsonl')
    evaluator = out['stages']['acceptedToEvaluatorOutput']
    out['verdict'] = evaluator['verdict']   # the stage K is sized on (C5(3)); the others are reported beside it
    if evaluator['verdict'] != 'OBSERVED':
        out['reason'] = evaluator['reason']
    return out


if __name__ == '__main__':
    print(json.dumps(from_load(sys.argv[1], sys.argv[2]), indent=1))
