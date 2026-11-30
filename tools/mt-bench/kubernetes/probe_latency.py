"""Black-box delivered-stage latency on the probe's own clock (C5(1), maintainer ruling 2026-11-30).

The probe (m7-joined/joined-probe.cjs) writes uniquely marked SGVs (`device = <run>-probe`, key = the reading's `date`)
through the public API on a fixed schedule that does not wait for responses (open model), and its follower sockets
record every frame that carries a probe mark (`viewer-frames.jsonl`, `documents.probe`). Both ledgers are written by
the same process with Date.now(), so

    latency = first follower frame carrying the mark - the write's accepted response time

needs no clock offset. Nothing reads the database or a stored frame.

Per accepted mark: DELIVERED (latency known), LATE (first seen after the 120 s clinical deadline), MISSING (never seen
and the frame ledger ran past the deadline), CENSORED (never seen, ledger ended before the deadline: UNMEASURED).
Verdict: FAIL on any LATE or MISSING; UNMEASURED with no accepted mark, no follower of a written tenant, or any CENSORED;
else PASS. p95 and the share within 1/2/5/15/30 s are reported, never gated (C5(1)).

    python3 probe_latency.py LOAD_DIR [--run RUNID]   # prints probe-latency.json
"""
import argparse
import json
import math
import sys
from pathlib import Path

DEADLINE_MS = 120000
BANDS_MS = (1000, 2000, 5000, 15000, 30000)


def lines(path):
    if path.is_file():
        with path.open() as stream:
            for line in stream:
                if line.strip():
                    yield json.loads(line)


def pct(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(p / 100 * len(s)) - 1))] if s else None


def score(load, run=None):
    load = Path(load)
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
    seen, followed, ledger_end = {}, set(), None
    for frame in lines(load / 'viewer-frames.jsonl'):
        if frame.get('run') != run:
            continue
        at = frame['atMs']
        followed.add(frame['tenant'])
        ledger_end = at if ledger_end is None else max(ledger_end, at)
        for key, _ in (frame.get('documents') or {}).get('probe', []):
            mark = (frame['tenant'], int(key))
            # A frame before the request started cannot carry the write (same clock). A frame may beat the HTTP
            # response; its latency is then negative and counted as such.
            if mark in writes and at >= started.get(mark, writes[mark]) and (mark not in seen or at < seen[mark]):
                seen[mark] = at
    # The followers watched until the probe's drain end (probe.json viewerDrainEndMs, same clock), even when the
    # last frames came earlier; quiet sockets are still observation.
    try:
        drain_end = json.loads((load / 'probe.json').read_text()).get('viewerDrainEndMs')
    except (OSError, ValueError):
        drain_end = None
    if isinstance(drain_end, (int, float)) and ledger_end is not None:
        ledger_end = max(ledger_end, drain_end)
    rows, counts = [], {'DELIVERED': 0, 'LATE': 0, 'MISSING': 0, 'CENSORED': 0, 'UNFOLLOWED': 0}
    for (tenant, key), accepted in sorted(writes.items()):
        if tenant not in followed:
            state, lag = 'UNFOLLOWED', None
        elif (tenant, key) in seen:
            lag = seen[(tenant, key)] - accepted
            state = 'DELIVERED' if lag <= DEADLINE_MS else 'LATE'
        else:
            lag = None
            state = 'MISSING' if ledger_end is not None and ledger_end - accepted >= DEADLINE_MS else 'CENSORED'
        counts[state] += 1
        rows.append({'tenant': tenant, 'key': key, 'acceptedAtMs': accepted, 'state': state, 'latencyMs': lag})
    lags = [r['latencyMs'] for r in rows if r['state'] in ('DELIVERED', 'LATE')]
    if counts['LATE'] or counts['MISSING']:
        verdict = 'FAIL'
    elif not writes or counts['CENSORED'] or counts['UNFOLLOWED'] == len(writes):
        verdict = 'UNMEASURED'
    else:
        verdict = 'PASS'
    measured = len(lags)
    return {'version': 1, 'kind': 'probe-delivered-latency-v1', 'runId': run, 'clock': 'probe process Date.now()',
            'deadlineMs': DEADLINE_MS, 'verdict': verdict, 'acceptedMarks': len(writes), 'refusedOrUncertain': refused,
            'counts': counts, 'negative': sum(1 for v in lags if v < 0), 'p50Ms': pct(lags, 50), 'p95Ms': pct(lags, 95), 'maxMs': max(lags) if lags else None,
            'bands': {'%ds' % (b // 1000): {'within': sum(1 for v in lags if v <= b),
                                            'share': round(sum(1 for v in lags if v <= b) / measured, 4) if measured else None}
                      for b in BANDS_MS},
            'rows': rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('load')
    p.add_argument('--run')
    a = p.parse_args(argv)
    json.dump(score(a.load, a.run), sys.stdout, indent=1)
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
