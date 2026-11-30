"""Refit the measured cost-table coefficients from a receipt of points (drivers.json from receipt_drivers.py, any K run),
optionally leaving points out. Output is a cost-table overlay (JSON) that capmodel.py merges over inputs/cost-table.yaml.

Every coefficient is a ratio of in-window measured series (statement pages/calls/WAL per class, cAdvisor CPU and
working set, product counters) to a measured driver rate; least squares where a base term is fitted.

    python3 -I fit.py DRIVERS.json OUT.json [--exclude active-2000 ...]
"""
import json, sys
import numpy as np

SRC = 'measured: %s, in-window statements + TSDB; points %s'


def lsq(x, y, intercept=True):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if intercept and len(x) >= 2 and np.ptp(x) > 0:
        A = np.vstack([np.ones_like(x), x]).T
        (a, b), *_ = np.linalg.lstsq(A, y, rcond=None)
        return float(a), float(b)
    return 0.0, float(np.sum(x * y) / np.sum(x * x))


def fit(doc, exclude=()):
    pts = [p for p in doc['points'] if p['point'] not in exclude]
    names = ','.join(p['point'].split('-')[1] for p in pts)
    src = SRC % (doc.get('sourceLabel') or doc.get('source') or 'receipt', names)
    conf = 'medium' if len(pts) >= 3 else 'low'

    def ratio(cls, driver_fn, field='pagesPerS'):
        v = [p['classes'].get(cls, {}).get(field, 0.0) / driver_fn(p) for p in pts if driver_fn(p) > 0]
        return float(np.mean(v)) if v else 0.0
    D = lambda k: (lambda p: p['drivers'][k])
    T = lambda k: (lambda p: p['topology'][k])
    writes, reads, auth = D('postPerS'), D('getPerS'), D('authChecksPerS')
    cycles, full, rt = D('evalCyclesPerS'), D('evalFullReadsPerS'), D('rtReadsPerS')
    kev = T('kEvaluator')
    active = T('active')
    cls = {}
    for name, drv in (('api_write', writes), ('api_read', reads), ('api_authority', auth), ('eval_cycle', cycles),
                      ('rt_read', rt), ('rt_check', writes)):
        cls[name] = {'pgPages': ratio(name, drv), 'pgCalls': ratio(name, drv, 'callsPerS'), 'walBytes': ratio(name, drv, 'walBPerS'),
                     'source': src, 'confidence': conf}
    fp = [p for p in pts if p['drivers']['evalFullReadsPerS'] > 0.1]
    cls['eval_full_read'] = {'pgPages': float(np.mean([p['classes']['eval_full_read']['pagesPerS'] / p['drivers']['evalFullReadsPerS'] for p in fp])) if fp else 880.0,
                             'pgCalls': 1.0, 'walBytes': 0.0, 'source': src, 'confidence': conf}
    # scheduler scans: pages per slice per second per active tenant in the database (review C G1, DIAG-B U x H)
    for name in ('eval_sweep', 'eval_due_min'):
        cls[name] = {'pgPagesPerSlicePerActive': ratio(name, lambda p: kev(p) * active(p)),
                     'pgCallsPerSlice': ratio(name, kev, 'callsPerS'), 'walBytesPerSlice': ratio(name, kev, 'walBPerS'),
                     'source': src, 'confidence': 'low'}
    cls['base'] = {'pgPages': float(np.mean([p['classes'].get('base', {}).get('pagesPerS', 0) for p in pts])),
                   'pgCalls': float(np.mean([p['classes'].get('base', {}).get('callsPerS', 0) for p in pts])),
                   'walBytes': float(np.mean([p['classes'].get('base', {}).get('walBPerS', 0) for p in pts])), 'source': src, 'confidence': conf}

    # derived-driver ratios
    drivers = {
        'evalCyclesPerWrite': {'value': float(np.mean([p['drivers']['evalAcquisitionsPerS'] / p['drivers']['postPerS'] for p in pts])),
                               'source': src + ' (acquisition phase rate / POST rate)', 'confidence': conf},
    }
    # time-only cycles: a per-resident term and a per-active term (two-parameter fit needs >= 2 points with different active)
    a, b = lsq([active(p) for p in pts], [p['drivers']['evalTimeCyclesPerS'] for p in pts])
    res = float(np.mean([p['topology']['residents'] for p in pts]))
    drivers['evalTimeCycles'] = {'perResidentPerHour': max(a, 0) / res * 3600, 'perActivePerHour': b * 3600,
                                 'source': src + ' (time phase rate = a + b x active; a spread over residents)', 'confidence': 'low'}
    # realtime reads per watched write: only unsaturated points (realtime ELU < 0.85) carry the demand ratio
    uns = [p for p in pts if p['measured']['realtimeElu'] < 0.85]
    if uns:
        drivers['rtReadsPerWatchedWrite'] = {'value': float(np.mean([p['drivers']['rtReadsPerS'] / (p['drivers']['postPerS'] * p['topology']['served'] * p['topology']['watchedShareOfServed'] / p['topology']['active']) for p in uns])),
                                             'source': src + ' (unsaturated points only)', 'confidence': 'low'}

    roles = {}
    # api: cores = base x replicas + ms x (HTTP + recheckWeight x rechecks)
    w = 0.5
    x = [p['drivers']['httpPerS'] + w * p['drivers']['socketRechecksPerS'] for p in pts]
    y = [p['measured']['apiCpuCores'] for p in pts]
    a, b = lsq(x, y, intercept=len(pts) >= 2)
    if a < 0:
        a, b = 0.0, lsq(x, y, False)[1]
    roles['api'] = {'baseCpuCoresPerProcess': a / 2, 'cpuMsPerRequest': b * 1000, 'cpuMsPerRecheck': w * b * 1000,
                    'cpuSource': src + ' (cAdvisor api cores = base x 2 + ms x (HTTP + 0.5 x rechecks); recheck weight 0.5 assumed)',
                    'cpuConfidence': conf}
    a, b = lsq([active(p) for p in pts], [p['measured']['apiWsMiB'] for p in pts])
    roles['api']['memory'] = {'baseMiB': a / 2, 'perActiveTenantMiB': b / 2, 'source': src + ' (cAdvisor working set, 2 replicas; each replica sees every tenant)', 'confidence': 'low'}
    # evaluator: per pod cores = base + ms x cycles/s
    pods = [(q['cyclesPerS'], q['cpu'], q['residents'], q['rssMiB']) for p in pts for q in p['measured']['evaluatorPods']]
    a, b = lsq([q[0] for q in pods], [q[1] for q in pods])
    roles['evaluator'] = {'baseCpuCoresPerProcess': a, 'cpuMsPerCycle': b * 1000, 'refResidentsPerSlice': float(np.mean([q[2] for q in pods])),
                          'cpuSource': src + ' (process CPU per pod = base + ms x cycles/s, %d pods)' % len(pods), 'cpuConfidence': conf,
                          'cpuPerElu': float(np.mean([q['cpu'] / q['elu'] for p in pts for q in p['measured']['evaluatorPods']]))}
    per_res = 3.76  # EV4 live heap per resident (measured there), held fixed: residents span only 971-1,036 here
    roles['evaluator']['memory'] = {'baseMiB': float(np.mean([q[3] - per_res * q[2] for q in pods])), 'perResidentMiB': per_res,
                                    'source': src + ' (RSS per pod; slope from EV4 live heap 3.76 MiB/resident, base fitted)', 'confidence': conf}
    # realtime: cores = base + ms x reads served + us x sockets (socket upkeep: rechecks, emits, heartbeats; review C A3);
    # base 0.05 assumed; non-negative least squares (the socket term drops to 0 when the fit set cannot identify it).
    base = 0.05
    X = np.array([[p['drivers']['rtReadsPerS'], p['topology']['viewerSockets']] for p in pts], float)
    Y = np.array([p['measured']['realtimeCpuCores'] - base for p in pts])
    coef = None
    if len(pts) >= 2:
        c2, *_ = np.linalg.lstsq(X, Y, rcond=None)
        if (c2 >= 0).all():
            coef = c2
    if coef is None:
        coef = np.array([float(np.sum(X[:, 0] * Y) / np.sum(X[:, 0] ** 2)), 0.0])
    roles['realtime'] = {'cpuMsPerRead': float(coef[0] * 1000), 'cpuUsPerSocketPerS': float(coef[1] * 1e6), 'cpuMsPerSocketFrame': 0.0,
                         'cpuSource': src + ' (process CPU = 0.05 + ms x window reads served + us x sockets, NNLS)',
                         'cpuConfidence': 'low', 'cpuPerElu': float(np.mean([p['measured']['realtimeCpuCores'] / p['measured']['realtimeElu'] for p in pts]))}
    a_, b_ = lsq([p['topology']['served'] * p['topology']['watchedShareOfServed'] for p in pts], [p['measured']['realtimeWsMiB'] for p in pts])
    roles['realtime']['memory'] = {'baseMiB': a_, 'perWatchedMiB': b_, 'source': src + ' (cAdvisor working set = base + MiB x watched tenants; saturated points carry backlog)', 'confidence': 'low'}
    if not uns:
        drivers['rtReadsPerWatchedWrite'] = {'value': 1.0, 'source': 'read-derived: one read per write-clock move per watched tenant (K4 step 4 used 0.9 watched); no unsaturated point in the fit set', 'confidence': 'low'}
    # postgres: cores = us/page x blks_hit + us/call x calls (no intercept); overhead = blks_hit / attributed statement pages
    hit = [p['measured']['pgBlksHitPerS'] for p in pts]
    calls = [p['measured']['stmtCallsPerS'] - p['classes'].get('instrument', {}).get('callsPerS', 0) for p in pts]
    cpu = [p['measured']['pgCpuCores'] for p in pts]
    if len(pts) >= 2:
        A = np.vstack([hit, calls]).T
        (up, uc), *_ = np.linalg.lstsq(A, np.array(cpu), rcond=None)
        if up < 0 or uc < 0:
            up, uc = sum(cpu) / sum(hit), 0.0
    else:
        up, uc = cpu[0] / hit[0], 0.0
    roles['postgres'] = {'cpuUsPerPage': float(up * 1e6), 'cpuUsPerCall': float(uc * 1e6),
                         'cpuSource': src + ' (cAdvisor PG cores = a x blks_hit/s + b x statement calls/s)', 'cpuConfidence': 'low',
                         'pagesOverheadFactor': float(np.mean([p['measured']['pgBlksHitPerS'] / (p['measured']['stmtPagesPerS'] - p['classes'].get('instrument', {}).get('pagesPerS', 0)) for p in pts])),
                         'walLsnFactor': float(np.mean([p['measured']['walLsnBPerS'] / (p['measured']['stmtWalBPerS'] - p['classes'].get('instrument', {}).get('walBPerS', 0)) for p in pts])),
                         'overheadSource': src + ' (blks_hit / attributed statement pages; LSN bytes / statement WAL bytes)'}
    # evaluator stage latency (round-4 scheduler, FIFO/oldest-first): p95 = a / (1 - u)^n per slice
    rows = [(q['elu'], q['p95S']) for p in pts for q in p['measured']['evaluatorPods'] if q['p95S']]
    rows += [(q['elu'], q['p95S']) for e in doc.get('evaluatorExtra', []) for q in e['pods'] if q['p95S'] and 'attempt2' not in exclude]
    A = np.array([[1, -np.log(1 - u)] for u, _ in rows]); yy = np.array([np.log(v) for _, v in rows])
    (la, n), *_ = np.linalg.lstsq(A, yy, rcond=None)
    lat = {'evaluator': {'fifo': {'a': float(np.exp(la)), 'n': float(n), 'source': src + ' (+ attempt 2 slices; log p95 = log a - n log(1-ELU), %d slices)' % len(rows), 'confidence': conf}}}
    # api read p95 service term: p95 = s95 / (1 - u_api)
    lat['api'] = {'getS95': float(np.mean([p['measured']['httpP95S']['GET'] * (1 - p['measured']['apiCpuCores'] / 2 / 1.2) for p in pts])),
                  'postS95': float(np.mean([p['measured']['httpP95S']['POST'] * (1 - p['measured']['apiCpuCores'] / 2 / 1.2) for p in pts])),
                  'source': src + ' (HTTP p95 by method x (1 - api ELU), ELU = cores/replica / 1.2 assumed)', 'confidence': 'low'}
    return {'fitted': {'points': [p['point'] for p in pts], 'excluded': list(exclude)}, 'classes': cls, 'drivers': drivers,
            'roles': roles, 'latency': lat}


if __name__ == '__main__':
    args = sys.argv[1:]
    exc = []
    if '--exclude' in args:
        i = args.index('--exclude'); exc = args[i + 1:]; args = args[:i]
    doc = json.load(open(args[0]))
    out = fit(doc, exc)
    json.dump(out, open(args[1], 'w'), indent=1)
    print(json.dumps(out, indent=1)[:6000])
