#!/usr/bin/env python3
"""WAL by statement class from a capacity run's load packet (read-only; reports signals, never a gate).

Usage: wal_split.py <packet/load dir> [--active N]

Reads `statements.jsonl` (pg_stat_statements top 400 every ~30 s, cumulative walBytes/walFpi/calls/rows),
`wal-lsn.jsonl` (pg_current_wal_lsn every 10 s), `window.json`, `cohort-move.json`, `rolling-restart.json` and
`write-outcomes.jsonl`. Times are seconds from the window's loadStartedAt.

It prints, per interval, LSN bytes, statement WAL by class and role, and FPI counts, then the steady estimate
used by the WAL refit (WAL-REFIT 2026-12-02):
  steady = mid-cycle floor (after catch-up, no checkpoint start, no cohort) + one checkpoint's FPI transient / 1800 s,
where the transient is the statement WAL above the floor from the checkpoint's redo point until FPIs return to the
floor. pg_stat_statements gives FPI counts, not FPI bytes, so the transient is the excess over the floor by role.
Intervals are picked from the per-interval FPI series this prints first (checkpoint starts show as FPI jumps).
"""
import bisect, collections, json, re, sys

ROLE_GROUP = {'nsdemo_api': 'api', 'nsdemo_evaluator': 'evaluator+outbox', 'nsdemo_outbox': 'evaluator+outbox',
              'nsdemo_migration': 'cohort', 'postgres': 'instrument'}


def lsn(s):
    a, b = s.split('/')
    return (int(a, 16) << 32) + int(b, 16)


def cls(r):
    q, role = r['query'], r['role']
    if role == 'postgres': return 'instrument (postgres)'
    if role == 'nsdemo_migration': return 'cohort load (migration)'
    if 'tenant_consumer_checkpoint' in q: return 'consumer checkpoint'
    if 'nsdemo_outbox' in q: return 'outbox / notifications'
    for t in ('devicestatus', 'treatments', 'entries'):
        if '"nsdemo_%s"' % t in q and re.match(r'\s*(WITH|INSERT|UPDATE|DELETE|COPY)', q, re.I): return 'clinical ' + t
    if 'tenant_write_clock' in q: return 'write clock'
    if 'nsdemo_secrets' in q: return 'secret audit'
    return 'other'


class Packet:
    def __init__(self, d):
        self.S = [json.loads(l) for l in open(d + '/statements.jsonl')]
        self.L = [json.loads(l) for l in open(d + '/wal-lsn.jsonl')]
        self.LT = [x['at'] for x in self.L]
        w = json.load(open(d + '/window.json'))
        self.t0 = w['loadStartedAt']
        self.writes = [json.loads(l) for l in open(d + '/write-outcomes.jsonl')]

    def rel(self, i): return self.S[i]['at'] - self.t0

    def idx(self, rel):
        return min(range(len(self.S)), key=lambda i: abs(self.rel(i) - rel))

    def lsn_at(self, t):
        L, i = self.L, bisect.bisect_left(self.LT, t)
        if i == 0: return lsn(L[0]['lsn'])
        if i >= len(L): return lsn(L[-1]['lsn'])
        a, b = L[i - 1], L[i]
        return lsn(a['lsn']) + (t - a['at']) / (b['at'] - a['at']) * (lsn(b['lsn']) - lsn(a['lsn']))

    def delta(self, i, j, by=cls):
        """Statement deltas between samples i and j. A statement absent at i counts from zero only for the cohort
        loader (its statements first run in the cohort); any other unpaired row is dropped and reported."""
        A = {(r['queryid'], r['role'], r['db']): r for r in self.S[i]['rows']}
        out, unpaired = collections.defaultdict(lambda: [0, 0, 0, 0]), 0
        for r in self.S[j]['rows']:
            p = A.get((r['queryid'], r['role'], r['db']))
            if p is None:
                if r['role'] != 'nsdemo_migration': unpaired += r['walBytes']; continue
                p = {'walBytes': 0, 'walFpi': 0, 'calls': 0, 'rows': 0}
            c = out[by(r)]
            for n, k in enumerate(('walBytes', 'walFpi', 'calls', 'rows')): c[n] += r[k] - p[k]
        return out, unpaired

    def span(self, i, j):
        return self.S[j]['at'] - self.S[i]['at'], self.lsn_at(self.S[j]['at']) - self.lsn_at(self.S[i]['at'])

    def write_rate(self, i, j):
        a, b = self.rel(i), self.rel(j)
        n = sum(1 for r in self.writes if r[4] == 'accepted' and a <= r[2] / 1000 - self.t0 < b)
        return n / (b - a)


def mb_atd(bps, active): return bps * 86400 / 1e6 / active


def report(P, name, i, j, active):
    out, unp = P.delta(i, j)
    dt, lb = P.span(i, j)
    stmt = sum(v[0] for k, v in out.items() if not k.startswith('instrument'))
    print('\n## %s: rel %.0f..%.0f s (%.0f s); LSN %.1f MB, %.0f kB/s, %.2f MB per active tenant-day; statement WAL '
          '%.1f MB (LSN/statement %.3f); accepted writes %.2f/s' % (name, P.rel(i), P.rel(j), dt, lb / 1e6, lb / dt / 1e3,
          mb_atd(lb / dt, active), stmt / 1e6, lb / stmt, P.write_rate(i, j)))
    print('| class | MB | share | FPI | MB per active tenant-day |\n|---|---|---|---|---|')
    for k, v in sorted(out.items(), key=lambda kv: -kv[1][0]):
        if k.startswith('instrument'): continue
        print('| %s | %.1f | %.1f %% | %d | %.2f |' % (k, v[0] / 1e6, 100 * v[0] / stmt, v[1], mb_atd(v[0] / dt, active)))
    if unp: print('(statements absent at the start sample, dropped: %.1f MB cumulative)' % (unp / 1e6))


def by_role(P, i, j):
    out, _ = P.delta(i, j, by=lambda r: ROLE_GROUP.get(r['role'], 'other'))
    return {k: v[0] for k, v in out.items()}


def main(argv):
    d = argv[1]
    active = int(argv[argv.index('--active') + 1]) if '--active' in argv else 2990
    P = Packet(d)
    print('# per-interval series: rel s, LSN kB/s, statement FPI (all roles), cohort statement MB')
    for i in range(len(P.S) - 1):
        out, _ = P.delta(i, i + 1)
        dt, lb = P.span(i, i + 1)
        print('%3d %6.0f %6.0f %7d %6.1f' % (i, P.rel(i), lb / dt / 1e3, sum(v[1] for v in out.values()),
                                              out.get('cohort load (migration)', [0])[0] / 1e6))
    # Launch 2b intervals (from the series above, the cohort-move Job and rolling-restart.json):
    #   receipt window 5..580; cohort 156..278; checkpoint redo ~220 and ~2020 (FPI jumps at 217 and 2035);
    #   restart 588..1111, evaluator catch-up cleared ~1703; load ends 2200.
    w = (P.idx(5), P.idx(580)); c = (P.idx(156), P.idx(278)); cyc = (P.idx(217), P.idx(2005))
    floor = (P.idx(1702), P.idx(2005)); t1 = (P.idx(217), P.idx(641)); t2 = (P.idx(2035), P.idx(2187))
    report(P, 'receipt window', *w, active)
    report(P, 'cohort span', *c, active)
    report(P, 'checkpoint cycle (redo to redo, includes cohort tail, restart, catch-up)', *cyc, active)
    report(P, 'mid-cycle floor (after catch-up, before the next redo)', *floor, active)
    fdt, flb = P.span(*floor)
    fr = {k: v / fdt for k, v in by_role(P, *floor).items()}
    print('\n## steady estimate by role (B/s; transient = statement WAL above the floor)')
    for name, (a, b) in (('t1 redo ~220 to 641 (complete)', t1), ('t2 redo ~2020 to 2187 (cut by load end)', t2)):
        dt, _ = P.span(a, b)
        r = by_role(P, a, b)
        print('%s: %s' % (name, {k: '%.1f MB' % ((r.get(k, 0) - fr.get(k, 0) * dt) / 1e6) for k in fr}))
    t1x = {k: by_role(P, *t1).get(k, 0) - fr[k] * P.span(*t1)[0] for k in fr}
    stmt_floor = sum(v for k, v in fr.items() if k not in ('instrument', 'cohort'))
    lsn_factor = flb / fdt / stmt_floor
    wr = P.write_rate(*floor)
    print('floor: %s B/s; LSN/statement %.3f; accepted writes %.2f/s' % (
        {k: round(v) for k, v in fr.items()}, lsn_factor, wr))
    steady = {k: fr[k] + t1x[k] / 1800 for k in fr if k not in ('instrument', 'cohort')}
    tot = sum(steady.values())
    print('steady (floor + t1 / 1800 s): %s B/s; api %.0f B per accepted write; total %.0f B/s statement, '
          '%.0f kB/s LSN, %.2f MB per active tenant-day' % ({k: round(v) for k, v in steady.items()},
          steady['api'] / wr, tot, tot * lsn_factor / 1e3, mb_atd(tot * lsn_factor, active)))
    co, _ = P.delta(*c)
    m = co['cohort load (migration)']
    print('cohort: %.1f MB statement WAL, %d rows, %.0f B per row' % (m[0] / 1e6, m[3], m[0] / m[3]))


if __name__ == '__main__':
    main(sys.argv)
