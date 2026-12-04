#!/usr/bin/env python3
"""UPDATE and DELETE statements that change rows in the reference run but none in the replay.

  zero-rows.py --reference <run statements.jsonl> --pieces <start,end>[;<start,end>...] \
               --run <replay out dir> --point <name> [--settle 60] [--min-calls 1]

Both sides are pg_stat_statements snapshots (sampler.cjs / the capacity run's statements.jsonl). Statements are matched by
role and normalized text (parameter numbers and a text prefix), since query ids differ between databases. The replay
window is the point's steady part, as report.py takes it. Prints rows/call on each side and marks a statement whose
reference rows/call is above 0 and whose replayed rows/call is 0 (or that was not replayed at all). Read-only.
"""
import argparse
import collections
import json
import os
import re

PREFIX = 110


def key(row):
    text = re.sub(r'\s+', ' ', row['query']).strip()
    return row['role'], re.sub(r'\$\d+', '$', text)[:PREFIX]


def writes(text):
    return bool(re.match(r'\s*(UPDATE|DELETE|WITH\b[\s\S]{0,300}\b(UPDATE|DELETE)\b)', text, re.I))


def delta(snaps, t0, t1):
    s0 = next(s for s in snaps if s['at'] >= t0)
    s1 = [s for s in snaps if s['at'] <= t1][-1]
    base = {(r['queryid'], r['role']): r for r in s0['rows']}
    out = collections.defaultdict(lambda: [0.0, 0.0])
    for r in s1['rows']:
        p = base.get((r['queryid'], r['role']))
        if p is None or not writes(r['query']):
            continue
        k = key(r)
        out[k][0] += float(r['calls']) - float(p['calls'])
        out[k][1] += float(r['rows']) - float(p['rows'])
    return out


def jl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--reference', required=True)
    ap.add_argument('--pieces', required=True)
    ap.add_argument('--run', required=True)
    ap.add_argument('--point', required=True)
    ap.add_argument('--settle', type=float, default=60)
    ap.add_argument('--min-calls', type=float, default=1)
    ap.add_argument('--json')
    a = ap.parse_args()
    ref = collections.defaultdict(lambda: [0.0, 0.0])
    snaps = jl(a.reference)
    for p in a.pieces.split(';'):
        t0, t1 = map(float, p.split(','))
        for k, v in delta(snaps, t0, t1).items():
            ref[k][0] += v[0]
            ref[k][1] += v[1]
    marks = [m for m in jl(os.path.join(a.run, 'points.jsonl')) if m['point'] == a.point and 'worker' not in m]
    start = next(m for m in marks if m['event'] == 'start')
    end = next(m for m in marks if m['event'] in ('end', 'stop-backlog'))
    t0 = (start['at'] + 1000 * (start.get('rampSeconds', 0) + a.settle)) / 1000
    t1 = end['at'] / 1000
    stm = jl(os.path.join(a.run, 'statements.jsonl'))
    for s in stm:
        s['at'] /= 1000
    rep = delta(stm, t0, t1)
    rows = []
    for k, (calls, n) in ref.items():
        if calls < a.min_calls:
            continue
        rc, rr = rep.get(k, [0.0, 0.0])
        rows.append({'role': k[0], 'text': k[1], 'refCalls': calls, 'refRowsPerCall': n / calls, 'replayCalls': rc,
                     'replayRowsPerCall': (rr / rc) if rc else None,
                     'zero': n > 0 and (rc == 0 or rr == 0)})
    rows.sort(key=lambda r: (not r['zero'], -r['refCalls']))
    for r in rows:
        f = lambda x: '-' if x is None else '%.3f' % x
        print('%-5s ref %s (%d calls)  replay %s (%d calls)  %s | %s' % ('ZERO' if r['zero'] else '', f(r['refRowsPerCall']), r['refCalls'],
              f(r['replayRowsPerCall']), r['replayCalls'], r['role'], r['text']))
    if a.json:
        json.dump(rows, open(a.json, 'w'), indent=1)


if __name__ == '__main__':
    main()
