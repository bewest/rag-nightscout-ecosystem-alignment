#!/usr/bin/env python3
"""Per-point PostgreSQL figures from one PG-SCALE replay run directory (read-only).

  report.py <run dir> [--templates templates.json] [--reference mix-d-steady.json --reference-tenants 3000] [--settle 60]

Reads <run>/points.jsonl (driver point marks), pgstats.jsonl and statements.jsonl (sampler), pgcpu.jsonl (PostgreSQL
container CPU, pgcpu.sh) and driver.jsonl. Each point's window is its start + ramp + settle seconds to its end. Per point:
PostgreSQL container cores (mean, p50, p90, max over 5 s samples), host busy share of the PostgreSQL node, WAL bytes/s
(LSN) and full-page images/s, checkpoints timed/requested and buffers written, block reads/s and read ms per read
(track_io_timing), buffer hit ratio, ungranted lock samples, connections (mean/max), statements per class (calls/s,
ms/call, blocks/call, WAL bytes/call, by the design note's replay classes), driver client p95 per class, start-delay p95
and backlog. With --reference (mix.py output of the measured run) each class is compared per 1,000 tenants.
"""
import argparse
import collections
import json
import os
import re

WRITE = {'INSERT', 'UPDATE', 'DELETE', 'COPY', 'WITH-INSERT', 'WITH-UPDATE', 'WITH-DELETE'}
DATA = ('entries.', 'treatments.', 'devicestatus.', 'storagekeys.', 'profile.', 'food.', 'activity.')


def klass(role, query):
    """mix.py's statement class (role, verb, first schema.table), then classes.py's replay group."""
    q = query.strip()
    role = role.replace('nsdemo_', '')
    verb = q.split(None, 1)[0].upper() if q else '?'
    if verb == 'WITH':
        m = re.search(r'\)\s*(SELECT|INSERT|UPDATE|DELETE)\b', q, re.I)
        verb = 'WITH-' + (m.group(1).upper() if m else 'SELECT')
    m = re.search(r'(?:FROM|INTO|UPDATE|JOIN)\s+"?(nsdemo_\w+)"?\."?(\w+)"?', q, re.I)
    t = (m.group(1).replace('nsdemo_', '') + '.' + m.group(2)) if m else '-'
    if verb in ('BEGIN', 'COMMIT', 'ROLLBACK', 'SET', 'SELECT') and t == '-':
        t = 'control' if verb != 'SELECT' else 'func/other'
    return group(role, verb, t)


def group(role, verb, t):
    if role in ('evaluator', 'realtime'):
        if t.startswith('storagekeys.') and verb.endswith('SELECT'):
            return role + ': window read'
        if verb in WRITE:
            return role + ': write (checkpoint/output)'
        if verb in ('BEGIN', 'COMMIT', 'ROLLBACK', 'SET'):
            return role + ': transaction control'
        return role + ': control/lookup'
    if role == 'api':
        if verb in WRITE:
            return 'api: write'
        if verb in ('BEGIN', 'COMMIT', 'ROLLBACK', 'SET'):
            return 'api: transaction control'
        if t.startswith(DATA) or (verb == 'WITH-SELECT' and t == '-'):
            return 'api: data read'
        return 'api: control/lookup'
    if role.startswith('lifetime_'):
        return 'lifetime fences (api/evaluator/realtime)'
    if role in ('outbox', 'suppression'):
        return 'outbox/suppression'
    if role == 'postgres':
        return 'observer (superuser)'
    return 'other background'


def jl(path):
    if not os.path.exists(path):
        return []
    out = []
    for line in open(path):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def pct(xs, q):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run')
    ap.add_argument('--reference')
    ap.add_argument('--reference-tenants', type=int, default=3000)
    ap.add_argument('--settle', type=float, default=60)
    ap.add_argument('--json')
    a = ap.parse_args()
    marks = jl(os.path.join(a.run, 'points.jsonl'))
    stats = [s for s in jl(os.path.join(a.run, 'pgstats.jsonl')) if 'lsn' in s]
    stmts = jl(os.path.join(a.run, 'statements.jsonl'))
    cpu = jl(os.path.join(a.run, 'pgcpu.jsonl'))
    drv = [x for f in sorted(os.listdir(a.run)) if f.startswith('driver-') and f.endswith('.jsonl') for x in jl(os.path.join(a.run, f))]
    ref = json.load(open(a.reference)) if a.reference else None
    refc = collections.defaultdict(lambda: collections.defaultdict(float))
    if ref:
        for c in ref['classes']:
            g = group(c['role'], c['verb'], c['table'])
            for f in ('calls_per_s', 'execMs_per_s', 'hit_per_s', 'read_per_s', 'walBytes_per_s'):
                refc[g][f] += c[f] / (a.reference_tenants / 1000)
    results = []
    starts = {m['point']: m for m in marks if m['event'] == 'start'}
    ends = {m['point']: m for m in marks if m['event'] in ('end', 'stop-backlog')}
    for name, m in starts.items():
        if name not in ends:
            continue
        t0 = (m['at'] + 1000 * (m.get('rampSeconds', 0) + a.settle)) / 1000
        t1 = ends[name]['at'] / 1000
        if t1 - t0 < 30:
            t0 = m['at'] / 1000
        win = [s for s in stats if t0 <= s['at'] / 1000 <= t1]
        res = {'point': name, 'tenants': m['tenants'], 'rateFactor': m.get('rateFactor', 1), 'windowSeconds': t1 - t0,
               'stoppedForBacklog': ends[name]['event'] == 'stop-backlog'}
        if len(win) >= 2:
            s0, s1 = win[0], win[-1]
            dt = (s1['at'] - s0['at']) / 1000
            d = lambda f, g=lambda s: s: (float(g(s1)[f]) - float(g(s0)[f])) / dt
            db = lambda f: d(f, lambda s: s['db'])
            reads, hits = db('blks_read'), db('blks_hit')
            res.update({
                'walBytesPerS': (float(s1['lsn']) - float(s0['lsn'])) / dt,
                'walFpiPerS': d('wal_fpi', lambda s: s['wal']),
                'checkpointsTimed': s1['bgwriter']['checkpoints_timed'] - s0['bgwriter']['checkpoints_timed'],
                'checkpointsRequested': s1['bgwriter']['checkpoints_req'] - s0['bgwriter']['checkpoints_req'],
                'checkpointBuffersPerS': d('buffers_checkpoint', lambda s: s['bgwriter']),
                'blockReadsPerS': reads, 'blockHitsPerS': hits, 'bufferHitRatio': hits / (hits + reads) if hits + reads else None,
                'readMsPerRead': (db('blk_read_time') / reads) if reads else None,
                'commitsPerS': db('xact_commit'), 'rollbacksPerS': db('xact_rollback'), 'tempBytesPerS': db('temp_bytes'),
                'connectionsMean': sum(s['connections'] for s in win) / len(win), 'connectionsMax': max(s['connections'] for s in win),
                'lockWaitSamples': sum(sum(l['n'] for l in (s.get('locksWaiting') or [])) for s in win),
                'lockWaitSamplesWithAny': sum(1 for s in win if s.get('locksWaiting')),
                'waitEvents': dict(collections.Counter(w for s in win for b in (s.get('backends') or []) if b['state'] == 'active' and b['wait']
                                                       for w in [b['wait']] * b['n']).most_common(8)),
                'samples': len(win)})
        cw = [c for c in cpu if t0 <= c['at'] / 1000 <= t1]
        cores, busy = [], []
        for x, y in zip(cw, cw[1:]):
            dt = (y['at'] - x['at']) / 1000
            if dt > 0 and x.get('cgroupUsageUs') is not None:
                cores.append((y['cgroupUsageUs'] - x['cgroupUsageUs']) / 1e6 / dt)
            if y['hostTotal'] > x['hostTotal']:
                busy.append(1 - (y['hostIdle'] - x['hostIdle']) / (y['hostTotal'] - x['hostTotal']))
        res['pgCores'] = {'mean': sum(cores) / len(cores) if cores else None, 'p50': pct(cores, .5), 'p90': pct(cores, .9), 'max': max(cores) if cores else None}
        res['pgHostBusy'] = {'mean': sum(busy) / len(busy) if busy else None, 'p90': pct(busy, .9)}
        sw = [s for s in stmts if t0 <= s['at'] / 1000 <= t1]
        classes = {}
        if len(sw) >= 2:
            s0, s1 = sw[0], sw[-1]
            dt = (s1['at'] - s0['at']) / 1000
            r0 = {(r['queryid'], r['role'], r['toplevel']): r for r in s0['rows']}
            agg = collections.defaultdict(lambda: collections.defaultdict(float))
            for r in s1['rows']:
                p = r0.get((r['queryid'], r['role'], r['toplevel']), None)
                g = klass(r['role'], r['query'])
                for f in ('calls', 'execMs', 'hit', 'read', 'walBytes', 'readMs', 'rows'):
                    agg[g][f] += float(r[f]) - (float(p[f]) if p else 0.0)
            for g, v in sorted(agg.items()):
                if v['calls'] <= 0:
                    continue
                row = {'callsPerS': v['calls'] / dt, 'execMsPerS': v['execMs'] / dt, 'msPerCall': v['execMs'] / v['calls'],
                       'blocksPerCall': (v['hit'] + v['read']) / v['calls'], 'walBytesPerCall': v['walBytes'] / v['calls'],
                       'rowsPerCall': v['rows'] / v['calls']}
                if ref and g in refc:
                    k = m['tenants'] * m.get('rateFactor', 1) / 1000
                    rc = refc[g]
                    row['reference'] = {'callsPerS': rc['calls_per_s'] * k,
                                        'msPerCall': rc['execMs_per_s'] / rc['calls_per_s'] if rc['calls_per_s'] else None,
                                        'blocksPerCall': (rc['hit_per_s'] + rc['read_per_s']) / rc['calls_per_s'] if rc['calls_per_s'] else None,
                                        'walBytesPerCall': rc['walBytes_per_s'] / rc['calls_per_s'] if rc['calls_per_s'] else None}
                    row['callsRatio'] = row['callsPerS'] / row['reference']['callsPerS'] if row['reference']['callsPerS'] else None
                classes[g] = row
            res['statementsPerS'] = sum(c['callsPerS'] for g, c in classes.items() if not g.startswith('observer'))
            res['execCores'] = sum(c['execMsPerS'] for g, c in classes.items() if not g.startswith('observer')) / 1000
        res['classes'] = classes
        dw = [x for x in drv if x['point'] == name and t0 <= x['at'] / 1000 <= t1]
        lat = collections.defaultdict(lambda: [0] * 140)
        for x in dw:
            for g, c in x['classes'].items():
                for b, v in c.get('hist', []):
                    lat[g][b] += v

        def hq(h, q):
            n = sum(h)
            acc = 0
            for b, v in enumerate(h):
                acc += v
                if n and acc >= q * n:
                    return 10 * 10 ** ((b + 1) / 20)
            return None
        workers = max(1, len({x.get('worker') for x in dw}))
        res['driver'] = {'issuedPerS': sum(x['issued'] for x in dw) / max(1, 10 * len(dw) / workers),
                         'startDelayP95usMax': max((x['startDelayP95us'] or 0) for x in dw) if dw else None,
                         'queuedMax': max((x['queued'] for x in dw), default=None),
                         'errors': dict(sum((collections.Counter(x['errors']) for x in dw), collections.Counter()).most_common(10)),
                         'clientP95usByClass': {g: hq(h, .95) for g, h in lat.items()},
                         'clientP50usByClass': {g: hq(h, .5) for g, h in lat.items()},
                         'loadHostBusyMean': (sum(x['host']['busy'] for x in dw) / len(dw)) if dw else None}
        results.append(res)
    if a.json:
        json.dump(results, open(a.json, 'w'), indent=1)
    for r in results:
        print('== %s: %d tenants x%.2f, %.0f s' % (r['point'], r['tenants'], r['rateFactor'], r['windowSeconds']))
        for k in ('pgCores', 'pgHostBusy', 'statementsPerS', 'execCores', 'walBytesPerS', 'walFpiPerS', 'checkpointsTimed',
                  'checkpointsRequested', 'blockReadsPerS', 'readMsPerRead', 'bufferHitRatio', 'connectionsMean', 'connectionsMax',
                  'lockWaitSamplesWithAny', 'waitEvents', 'driver'):
            if k in r:
                print('  %s: %s' % (k, json.dumps(r[k], default=lambda x: round(x, 4) if isinstance(x, float) else x)))
        print('  %-44s %9s %9s %8s %8s %9s %9s %8s %8s' % ('class', 'calls/s', 'ref', 'ratio', 'ms/call', 'ref', 'blk/call', 'ref', 'wal B/c'))
        for g, c in r['classes'].items():
            rf = c.get('reference') or {}
            f = lambda x, n=3: ('%.*f' % (n, x)) if isinstance(x, (int, float)) else '-'
            print('  %-44s %9s %9s %8s %8s %9s %9s %8s %8s' % (g[:44], f(c['callsPerS'], 1), f(rf.get('callsPerS'), 1), f(c.get('callsRatio'), 2),
                  f(c['msPerCall']), f(rf.get('msPerCall')), f(c['blocksPerCall'], 1), f(rf.get('blocksPerCall'), 1), f(c['walBytesPerCall'], 0)))


if __name__ == '__main__':
    main()
