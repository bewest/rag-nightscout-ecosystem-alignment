"""M3: offline end-to-end latency oracle (lane mt-plannable-scale-20261121, E3).

After the run, join the load driver's accepted writes (the k6 `m7-input-accepted`
lines, with the driver clock's `acceptedAtMs`) to the first realtime `dataUpdate`
frame on any viewer of that tenant carrying the run marker and exact write key
in the right domain (the probe's `--frameLedger` lines). The key is the
document's own `date` (entries, treatments) or `created_at` (devicestatus), and
the frame carries the same values, so the frame identifies the write without
an id. Nothing reads the database.

    lag = frame receipt (viewer clock) + offset - acceptance (driver clock)

where offset = driver clock - viewer clock, measured and passed in. A frame matches from the request start less the
run's measured clock bound (the workstation observer's clock-samples.jsonl, worst pair over the run; viewer and
writer included): across pods the viewer can receive a delta a few ms before the driver's own request start on its
clock. The lag is computed as above, so such a row is slightly negative. Without a measured bound (kind: one host
clock) the cutoff is the request start. Only tenants
with a viewer are joined; the rest are counted as unviewed. A write whose frame
never arrived is `unmatched`; it is `censored` if the ledger ends less than the
120 s deadline after its acceptance.

    python3 latency_oracle.py --k6 DIR --frames FILE --run RUNID [--offset-ms N] [--clock-samples FILE] [--rows OUT.jsonl] > m3-latency.json
"""
import argparse
import bisect
import datetime
import json
import math
import re
import sys
from pathlib import Path

DEADLINE_MS = 120000
EDGES_MS = (1000, 2000, 4000, 5000, 10000, 30000, 120000)
# 2/4/5/10/30 s: the reported latency bands (C5(2): nominal p95 2-5 s, the 30 s heavy-load marker; H4/K4 brief rev 3).
# A band is a reported figure, never a gate (C5(1)).
BANDS_MS = (2000, 4000, 5000, 10000, 30000)
DOMAINS = ('entries', 'devicestatus', 'treatments')


def key_ms(domain, key):
    if re.fullmatch(r'-?[0-9]{1,16}', key):
        return int(key)
    try:
        instant = datetime.datetime.fromisoformat(key.replace('Z', '+00:00'))
        if instant.tzinfo is None:
            return None
        return (instant - datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)) // datetime.timedelta(milliseconds=1)
    except ValueError:
        return None


def accepted(paths, run):
    """Rows (tenant, domain, keyMs, acceptedAtMs, requestMs) and refusal counts."""
    rows, counts = [], {'lines': 0, 'malformed': 0, 'otherRun': 0, 'noAcceptanceTime': 0}
    for path in paths:
        with open(path, errors='replace') as stream:
            for line in stream:
                if 'm7-input-accepted' not in line:
                    continue
                counts['lines'] += 1
                try:
                    match = re.search(r'\bmsg=("(?:[^"\\]|\\.)*")', line)
                    row = json.loads(json.loads(match[1]) if match else json.loads(line)['msg'])
                except (ValueError, KeyError, TypeError):
                    counts['malformed'] += 1
                    continue
                if row.get('run') != run:
                    counts['otherRun'] += 1
                    continue
                at, domain = row.get('acceptedAtMs'), row.get('domain')
                key = key_ms(domain, str(row.get('key')))
                if domain not in DOMAINS or key is None or not isinstance(row.get('tenant'), str):
                    counts['malformed'] += 1
                    continue
                if type(at) is not int:
                    counts['noAcceptanceTime'] += 1
                    continue
                rows.append((row['tenant'], domain, key, at, row.get('requestToAcceptanceMs')))
    return rows, counts


def frames(path, run):
    by = {}
    with open(path) as stream:
        for line in stream:
            row = json.loads(line)
            if row.get('event') == 'viewer-frame' and (row.get('version') != 2 or row.get('run') == run):
                by.setdefault(row['tenant'], []).append(row)
    for rows in by.values():
        rows.sort(key=lambda r: r['atMs'])
    return by


def pct(values, p):
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(p / 100 * len(s)) - 1))]


def measured_clock_bound(path):
    """The run's measured clock bound in ms: the largest `worstPairBoundMs` in the observer's clock-samples.jsonl
    (paid-launcher/observe-case.py clocks()), or None when the file is absent or holds no sample (not measured)."""
    path = Path(path) if path else None
    if path is None or not path.is_file():
        return None
    bounds = [json.loads(line).get('worstPairBoundMs') for line in path.read_text().splitlines() if line.strip()]
    bounds = [b for b in bounds if isinstance(b, (int, float)) and b >= 0]
    return math.ceil(max(bounds)) if bounds else None


def join(writes, by_tenant, offset_ms=0, clock_bound_ms=None):
    end, sightings, legacy = {}, {}, set()
    for tenant, frames_seen in by_tenant.items():
        for frame in frames_seen:
            if frame.get('version') != 2:
                legacy.add(tenant)
                continue
            end[tenant] = frame['atMs']
            for domain in DOMAINS:
                for key in frame['keys'][domain]:
                    sightings.setdefault((tenant, domain, key), []).append(frame['atMs'])
    out, rows = {d: {'lags': [], 'unmatched': 0, 'censored': 0, 'unviewed': 0, 'legacyUnmeasured': 0} for d in DOMAINS}, []
    for tenant, domain, key, at, request in writes:
        series, bucket = by_tenant.get(tenant), out[domain]
        if not series:
            bucket['unviewed'] += 1
            continue
        times = sightings.get((tenant, domain, key), ())
        # Frames sent before the request started cannot reflect it (viewer clock), up to the measured clock bound.
        start = at - (request if isinstance(request, (int, float)) else 0) - offset_ms - (clock_bound_ms or 0)
        index = bisect.bisect_left(times, start)
        if index == len(times):
            if tenant in legacy:
                bucket['legacyUnmeasured'] += 1
            elif end[tenant] + offset_ms - at < DEADLINE_MS:
                bucket['censored'] += 1
            else:
                bucket['unmatched'] += 1
            continue
        first = times[index]
        lag = first + offset_ms - at
        bucket['lags'].append(lag)
        rows.append({'tenant': tenant, 'domain': domain, 'keyMs': key, 'acceptedAtMs': at, 'frameAtMs': first, 'lagMs': lag})
    summary = {}
    for domain, b in out.items():
        lags = b['lags']
        summary[domain] = {'matched': len(lags), 'unmatched': b['unmatched'], 'censored': b['censored'], 'unviewed': b['unviewed'],
                           'legacyUnmeasured': b['legacyUnmeasured'],
                           'p50Ms': pct(lags, 50), 'p95Ms': pct(lags, 95), 'p99Ms': pct(lags, 99), 'maxMs': max(lags) if lags else None,
                           'negative': sum(1 for v in lags if v < 0),
                           **{'within%dMs' % e: sum(1 for v in lags if v <= e) for e in EDGES_MS}}
    return summary, rows


def overall(summary, rows):
    """All domains pooled: p50/p95/p99 of the matched lags and, per 2/4/5/10/30 s band, the count under it, the share of
    matched writes and the share of viewed writes (matched + unmatched + censored; censored counts against the band,
    the conservative reading). Writes of tenants without a viewer are not part of either share."""
    lags = [r['lagMs'] for r in rows]
    n = len(lags)
    unmatched = sum(b['unmatched'] for b in summary.values())
    censored = sum(b['censored'] for b in summary.values())
    viewed = n + unmatched + censored
    out = {'matched': n, 'unmatched': unmatched, 'censored': censored, 'unviewed': sum(b['unviewed'] for b in summary.values()),
           'p50Ms': pct(lags, 50), 'p95Ms': pct(lags, 95), 'p99Ms': pct(lags, 99), 'maxMs': max(lags) if lags else None, 'bands': {}}
    for edge in BANDS_MS:
        within = sum(1 for v in lags if v <= edge)
        out['bands']['%ds' % (edge // 1000)] = {'within': within, 'shareOfMatched': round(within / n, 4) if n else None,
                                                'shareOfViewedWrites': round(within / viewed, 4) if viewed else None}
    return out


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--k6', required=True, help='directory with k6.log or k6-shard-*.log')
    p.add_argument('--frames', required=True)
    p.add_argument('--run', required=True)
    p.add_argument('--offset-ms', type=int, default=0, help='driver clock minus viewer clock, measured')
    p.add_argument('--clock-samples', help='the observer clock-samples.jsonl; its worst pair bound widens the cutoff')
    p.add_argument('--rows')
    a = p.parse_args(argv)
    bound = measured_clock_bound(a.clock_samples)
    folder = Path(a.k6)
    paths = sorted(folder.glob('k6-shard-*.log')) or [folder / 'k6.log']
    writes, counts = accepted([x for x in paths if x.is_file()], a.run)
    summary, rows = join(writes, frames(a.frames, a.run), a.offset_ms, bound)
    if a.rows:
        with open(a.rows, 'x') as stream:
            for row in rows:
                stream.write(json.dumps(row) + '\n')
    json.dump({'version': 2, 'kind': 'm3-offline-latency-v2', 'runId': a.run, 'offsetMs': a.offset_ms,
               'offsetBasis': 'driver clock minus viewer clock; 0 means not measured or same host',
               'clockBoundMs': bound, 'clockBoundBasis': 'worst pair over the run (clock-samples.jsonl); null: not measured, cutoff at request start',
               'deadlineMs': DEADLINE_MS, 'driver': counts, 'domains': summary, 'overall': overall(summary, rows)}, sys.stdout, indent=1)
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
