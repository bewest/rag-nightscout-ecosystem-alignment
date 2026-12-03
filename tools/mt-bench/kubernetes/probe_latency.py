"""Black-box delivered-stage latency on the probe's own clock (C5(1), maintainer ruling 2026-11-30).

The probe (m7-joined/joined-probe.cjs) writes uniquely marked SGVs (`device = <run>-probe`, key = the reading's `date`)
through the public API on a fixed schedule that does not wait for responses (open model), and its follower sockets
record every frame that carries a probe mark (`viewer-frames.jsonl`, `documents.probe`). Both ledgers are written by
the same process with Date.now(), so

    latency = first follower sighting of the mark - the write's accepted response time

Followers: the probe's sockets (frames) and, when the probe ran with --httpFollowerEvery, an HTTP reader polling the
public v1 entries API with the tenant's token (`http-reads.jsonl`). Each transport is judged alone; the verdict is FAIL
if either fails, UNMEASURED if either is unmeasured.

needs no clock offset. Nothing reads the database or a stored frame.

Per accepted mark: DELIVERED (latency known), LATE (first seen after the 120 s clinical deadline), T4_LATE (the same,
for a mark accepted inside the planned restart segment: C5(2) T4, reported and never gated), MISSING (never seen
and the frame ledger ran past the deadline), CENSORED (never seen, ledger ended before the deadline: UNMEASURED).
The segment runs from rolling-restart.json restartStartedAt to window.json loadEndedAt (a case with no restart has none).
`t4` reports its late marks with their figures, split at `recovered_ms` (measured recovery of every slice, given by the
scorer; None is reported as UNMEASURED): a late mark accepted after recovery inside the segment is still reported.
Verdict: FAIL on any LATE or MISSING; UNMEASURED with no accepted mark, no follower of a written tenant, or any CENSORED;
else PASS. p50, p95, p99 and the share within 0.5/1/2/5/15/30 s are reported, never gated (C5(1)); `n` is the sample
size behind every percentile (a probe point holds on the order of 100-200 marks, so its p99 is the maximum or near it).
With `tags` ({tenant: tag}) each transport also carries `byTag`: the same figures per tag (deep and shallow tenants; a tenant outside the tag map, such as a probe tenant, is 'untagged').

    python3 probe_latency.py LOAD_DIR [--run RUNID]   # prints probe-latency.json
"""
import argparse
import json
import math
import sys
from pathlib import Path

DEADLINE_MS = 120000
BANDS_MS = (500, 1000, 2000, 5000, 15000, 30000)


def lines(path):
    if path.is_file():
        with path.open() as stream:
            for line in stream:
                if line.strip():
                    yield json.loads(line)


def pct(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(p / 100 * len(s)) - 1))] if s else None


def band_name(edge):
    return '%dms' % edge if edge < 1000 else '%ds' % (edge // 1000)


def figures(lags):
    n = len(lags)
    return {'n': n, 'p50Ms': pct(lags, 50), 'p95Ms': pct(lags, 95), 'p99Ms': pct(lags, 99), 'maxMs': max(lags) if lags else None,
            'bands': {band_name(b): {'within': sum(1 for v in lags if v <= b), 'share': round(sum(1 for v in lags if v <= b) / n, 4) if n else None}
                      for b in BANDS_MS}}


def segment_span(load):
    """(start_ms, end_ms) of the planned restart segment, or None: restartStartedAt to the load's end (window.json)."""
    def read(name):
        try:
            return json.loads((Path(load) / name).read_bytes())
        except (OSError, ValueError):
            return {}
    cut = read('rolling-restart.json')
    began, ended = cut.get('restartStartedAt'), read('window.json').get('loadEndedAt')
    if not isinstance(began, (int, float)):
        return None
    if not isinstance(ended, (int, float)):
        ended = began + (cut.get('segmentSeconds') or 0)
    return (began * 1000, ended * 1000) if ended > began else None


def t4_report(late, span, recovered_ms):
    """The late marks accepted inside the restart segment (C5(2) T4): reported, never gated."""
    def part(rows):
        return {'late': len(rows), 'maxMs': max((lag for _, lag in rows), default=None)}
    out = {'segmentMs': list(span) if span else None, **part(late)}
    if recovered_ms is None:
        return dict(out, recovery='UNMEASURED')
    recovered_ms = min(recovered_ms, span[1]) if span else recovered_ms   # never later than the segment
    return dict(out, recoveredAtMs=recovered_ms, duringRecovery=part([r for r in late if r[0] < recovered_ms]),
                afterRecovery=part([r for r in late if r[0] >= recovered_ms]))


def score(load, run=None, tags=None, recovered_ms=None):
    load = Path(load)
    span = segment_span(load)
    in_segment = lambda at: span is not None and span[0] <= at < span[1]
    run = run or (load / 'runid').read_text().strip()
    writes, started, refused = {}, {}, 0
    for rec in lines(load / 'probe-writes.jsonl'):
        if rec.get('run') != run or rec.get('domain') != 'probe':
            continue
        key = (rec['tenant'], int(rec['key']))
        if rec['outcome'] == 'pending':
            started[key] = rec['startedAtMs']
        elif rec['outcome'] == 'accepted':
            writes[key] = rec['responseAtMs']
        elif rec['outcome'] != 'pending':
            refused += 1
    try:
        probe = json.loads((load / 'probe.json').read_text())
    except (OSError, ValueError):
        probe = {}
    # The followers watched until the probe's drain end (probe.json viewerDrainEndMs, same clock), even when the
    # last frames came earlier; quiet followers are still observation.
    drain_end = probe.get('viewerDrainEndMs') if isinstance(probe.get('viewerDrainEndMs'), (int, float)) else None

    def sightings(path, event, all_followed):
        seen, followed, ledger_end = {}, set(), None
        for row in lines(path):
            if row.get('run') != run or row.get('event') not in (event, None):
                continue
            at = row['atMs']
            followed.add(row['tenant'])
            ledger_end = at if ledger_end is None else max(ledger_end, at)
            for key, _ in (row.get('documents') or {}).get('probe', []):
                mark = (row['tenant'], int(key))
                # A sighting before the request started cannot carry the write (same clock). One may beat the HTTP
                # response; its latency is then negative and counted as such.
                if mark in writes and at >= started.get(mark, writes[mark]) and (mark not in seen or at < seen[mark]):
                    seen[mark] = at
        if drain_end is not None and (ledger_end is not None or all_followed):
            ledger_end = drain_end if ledger_end is None else max(ledger_end, drain_end)
        return seen, (None if all_followed else followed), ledger_end

    transports = {'sockets': sightings(load / 'viewer-frames.jsonl', 'viewer-frame', False)}
    # The HTTP follower polls every accepted mark's tenant, so every mark is followed; no file means nothing was seen.
    if (probe.get('args') or {}).get('httpFollowerEveryMs'):
        transports['http'] = sightings(load / 'http-reads.jsonl', 'http-read', True)
    # Realtime K > 1: execute.py writes viewer-owners.json (tenant -> realtime slice ordinal). The socket transport is
    # reported per slice, and a slice with no followed accepted mark is UNMEASURED, never green (C5(1)).
    owners = {}
    try:
        owners = json.loads((load / 'viewer-owners.json').read_text())
    except (OSError, ValueError):
        pass
    members = owners.get('members') if isinstance(owners.get('byTenant'), dict) else None
    result, rows = {}, {}
    for name, (seen, followed, ledger_end) in transports.items():
        counts = {'DELIVERED': 0, 'LATE': 0, 'T4_LATE': 0, 'MISSING': 0, 'CENSORED': 0, 'UNFOLLOWED': 0}
        by_owner = {i: dict(counts) for i in range(members or 0)}
        t4 = []   # (accepted, lag) of the late marks inside the restart segment
        for (tenant, key), accepted in sorted(writes.items()):
            if followed is not None and tenant not in followed:
                state, lag = 'UNFOLLOWED', None
            elif (tenant, key) in seen:
                lag = seen[(tenant, key)] - accepted
                state = 'DELIVERED' if lag <= DEADLINE_MS else 'T4_LATE' if in_segment(accepted) else 'LATE'
                if state == 'T4_LATE':
                    t4.append((accepted, lag))
            else:
                lag = None
                state = 'MISSING' if ledger_end is not None and ledger_end - accepted >= DEADLINE_MS else 'CENSORED'
            counts[state] += 1
            owner = owners['byTenant'].get(tenant) if members else None
            if owner in by_owner:
                by_owner[owner][state] += 1
            rows.setdefault((tenant, key), {'tenant': tenant, 'key': key, 'acceptedAtMs': accepted})[name] = {'state': state, 'latencyMs': lag}
        lags = [r[name]['latencyMs'] for r in rows.values() if r[name]['state'] in ('DELIVERED', 'LATE', 'T4_LATE')]
        if counts['LATE'] or counts['MISSING']:
            verdict = 'FAIL'
        elif not writes or counts['CENSORED'] or counts['UNFOLLOWED'] == len(writes):
            verdict = 'UNMEASURED'
        elif name == 'sockets' and members and any(sum(row.values()) == row['UNFOLLOWED'] for row in by_owner.values()):
            verdict = 'UNMEASURED'  # a realtime slice no follower socket observed
        else:
            verdict = 'PASS'
        result[name] = {'verdict': verdict, 'counts': counts, **({'byRealtimeSlice': by_owner} if members else {}), 'negative': sum(1 for v in lags if v < 0),
                        **figures(lags), 't4': t4_report(t4, span, recovered_ms)}
        if tags is not None:
            groups = {}
            for r in rows.values():
                if r[name]['state'] in ('DELIVERED', 'LATE', 'T4_LATE'):
                    groups.setdefault(tags.get(r['tenant'], 'untagged'), []).append(r[name]['latencyMs'])
            result[name]['byTag'] = {tag: figures(v) for tag, v in sorted(groups.items())}
            result[name]['byTag'].update({tag: {'verdict': 'UNMEASURED', 'reason': 'no probe mark of a %s tenant delivered' % tag, 'n': 0}
                                          for tag in sorted(set(tags.values())) if tag not in groups})
    verdicts = [v['verdict'] for v in result.values()]
    verdict = 'FAIL' if 'FAIL' in verdicts else 'UNMEASURED' if 'UNMEASURED' in verdicts else 'PASS'
    # Top level keeps the socket figures (the original shape); each transport is under `transports`.
    return {'version': 2, 'kind': 'probe-delivered-latency-v2', 'runId': run, 'clock': 'probe process Date.now()',
            'deadlineMs': DEADLINE_MS, 'verdict': verdict, 'acceptedMarks': len(writes), 'refusedOrUncertain': refused,
            **{k: v for k, v in result['sockets'].items() if k != 'verdict'}, 'transports': result,
            'rows': [rows[k] for k in sorted(rows)]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('load')
    p.add_argument('--run')
    a = p.parse_args(argv)
    json.dump(score(a.load, a.run), sys.stdout, indent=1)
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
