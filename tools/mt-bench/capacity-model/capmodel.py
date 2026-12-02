#!/usr/bin/env python3
"""Capacity model as data: cost table x mix x topology -> per-role load, utilisation, latency, binding resource, cost.

    python3 capmodel.py SCENARIO.yaml [--set path=value ...] [--json]

A scenario lists `include` files (cost table, fitted overlay, overlays, mix, nodes) deep-merged in order, then its own
`topology`, `question` and `sweep`. Questions: predict | k-for-n | density | db-bind | sweep. Nothing here is a gate:
every output is a predicted signal (C5(1)-(2)); the only gate stays the 120 s clinical deadline, modelled only as
saturation (utilisation >= 1: the backlog grows without bound).

Model (stated; see MODEL.md for assumptions):
  drivers    fleet rates/s from the mix (writes, reads, authority checks, evaluator cycles, realtime reads, ...)
  resources  role cores = base x processes + sum(driver rate x cpuMs) x platform factor;
             PG pages/s = sum(rate x pages) x overhead; PG cores = pages x us/page + calls x us/call; WAL = sum x LSN factor
  latency    each Node process is one server (its event loop); u = cores / cpuPerElu.
             M/M/1: response p95 = ln(20) x S / (1 - u).  Evaluator round 4 (FIFO waves): p95 = a (R/1000)^b / (1-u)^n.
             Evaluator with EV (priority to writes, M/G/1 non-preemptive): p95 = s95 + 3 x u S (1+cs2)/2 / (1 - u_w).
             Frame = [evaluator mean if hinted by the evaluator] + flush + debounce x burst share + ln(20) S_read/(1-u_rt).
             PostgreSQL: M/M/c wait, Sakasegawa: Wq = S rho^(sqrt(2(c+1))-1) / (c (1-rho)), added per statement.
"""
import copy, json, math, sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
LN20 = math.log(20)
INF = float('inf')


# ---------------------------------------------------------------- loading
def num(x, default=None):
    if isinstance(x, dict):
        return x.get('value', default)
    return default if x is None else x


def merge(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            merge(a[k], v)
        else:
            a[k] = copy.deepcopy(v)
    return a


def load_file(p):
    p = Path(p)
    if not p.is_absolute():
        p = ROOT / p
    with open(p) as f:
        return json.load(f) if p.suffix == '.json' else yaml.safe_load(f)


def setpath(cfg, path, value):
    cur = cfg
    parts = path.split('.')
    for k in parts[:-1]:
        cur = cur.setdefault(k, {})
    cur[parts[-1]] = value


def getpath(cfg, path, default=None):
    cur = cfg
    for k in path.split('.'):
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


def load_scenario(path, sets=(), overlays=()):
    """`overlays` are extra include files merged after the scenario's own includes (a case's capacityModel.overlays)."""
    sc = load_file(path)
    cfg = {}
    for inc in list(sc.get('include', [])) + list(overlays):
        merge(cfg, load_file(inc))
    merge(cfg, {k: v for k, v in sc.items() if k != 'include'})
    cfg['appliedOverlays'] = [Path(i).stem for i in list(sc.get('include', [])) + list(overlays) if 'overlays/' in str(i)]
    for s in sets:
        k, v = s.split('=', 1)
        setpath(cfg, k, yaml.safe_load(v))
    return cfg


# ---------------------------------------------------------------- drivers
def families(cfg, active):
    mix = cfg['mix']
    fams = mix['families']
    dflt = mix.get('defaults', {})
    absolute = sum(f.get('tenants', 0) for f in fams.values())
    rest = max(active - absolute, 0)
    out = []
    for name, f in fams.items():
        n = f['tenants'] if 'tenants' in f else f.get('share', 0) * rest
        rates = {}
        for op, r in dflt.get('rates', {}).items():
            rates[op] = r['perHour'] if isinstance(r, dict) else r
        for op, r in f.get('rates', {}).items():
            rates[op] = r['perHour'] if isinstance(r, dict) else r
        out.append({'name': name, 'n': n, 'rates': rates,
                    'watched': num(f.get('watchedShare'), num(dflt.get('watchedShare'), 0.0)),
                    'spw': num(f.get('socketsPerWatched'), num(dflt.get('socketsPerWatched'), 1.0)),
                    'burst': num(f.get('burstWriteShare'), num(dflt.get('burstWriteShare'), 0.0))})
    return out


def drivers(cfg, peak=False):
    t = cfg['topology']
    N = t['tenants']
    active = t.get('activeTenants', num(t.get('activeShare'), 1.0) * N)
    residents = t.get('residentTenants', N)          # C8(1): every owned tenant is resident
    pf = num(cfg['mix'].get('peakFactor'), 1.0) if peak else 1.0
    D = cfg['drivers']
    ops = cfg['operations']
    d = {'tenants': N, 'active': active, 'residents': residents, 'peakFactor': pf, 'byOp': {}}
    writes = reads = watched = sockets = wwrites = burst_w = 0.0
    extra = {'pgPages': 0.0, 'apiCpuMs': 0.0, 'walBytes': 0.0}
    for f in families(cfg, active):
        fw = 0.0
        for op, per_h in f['rates'].items():
            if op not in ops:
                raise SystemExit('mix rate for unknown operation %r (family %s)' % (op, f['name']))
            r = f['n'] * per_h / 3600 * pf
            d['byOp'][op] = d['byOp'].get(op, 0.0) + r
            o = ops[op]
            if o['kind'] == 'write':
                writes += r; fw += r
            else:
                reads += r
            for k, key in (('pgPages', 'extraPgPages'), ('apiCpuMs', 'extraApiCpuMs'), ('walBytes', 'extraWalBytes')):
                extra[k] += r * o.get(key, 0)
        watched += f['n'] * f['watched']
        sockets += f['n'] * f['watched'] * f['spw']
        wwrites += fw * f['watched']
        burst_w += fw * f['watched'] * f['burst']
    d.update(writes=writes, reads=reads, http=writes + reads, watched=watched, sockets=sockets, watchedWrites=wwrites,
             burstShare=(burst_w / wwrites) if wwrites else 0.0, extra=extra)
    d['rechecks'] = watched / num(D['socketRecheckSeconds'])
    d['authChecks'] = d['http'] + d['rechecks']
    tc = D['evalTimeCycles']
    d['evalTimeCycles'] = residents * tc['perResidentPerHour'] / 3600 + active * tc['perActivePerHour'] / 3600
    d['evalWriteCycles'] = writes * num(D['evalCyclesPerWrite'])
    d['evalCycles'] = d['evalTimeCycles'] + d['evalWriteCycles']
    d['evalFullReads'] = residents * num(D['evalSelfChecksPerResidentPerHour']) / 3600
    d['rtReads'] = wwrites * num(D['rtReadsPerWatchedWrite'])
    d['rtFullReads'] = watched * num(D.get('rtSelfChecksPerWatchedPerHour'), 0.0) / 3600
    d['rtChecks'] = writes * num(D['rtChecksPerWrite'])
    d['socketFrames'] = d['rtReads'] * (sockets / watched if watched else 0.0)
    return d


def apply_measured_drivers(d, m):
    """Replace mix-derived driver rates with measured ones (back-test stage 2)."""
    for k, v in m.items():
        d[k] = v
    return d


# ---------------------------------------------------------------- resources
def node(cfg, name):
    return cfg['nodes']['types'][name]


def cpu_factor(cfg, node_name):
    return num(cfg['platform']['cpuFactor'][node(cfg, node_name)['platform']])


def resources(cfg, d):
    t = cfg['topology']
    C, R = cfg['classes'], cfg['roles']
    K, Krt, A = t['kEvaluator'], t['kRealtime'], t['apiReplicas']
    imb = num(cfg['drivers']['shardImbalance'])
    fa, fp = cpu_factor(cfg, t['appNode']), cpu_factor(cfg, t['pgNode'])
    rate = {'writes': d['writes'], 'reads': d['reads'], 'authChecks': d['authChecks'], 'evalCycles': d['evalCycles'],
            'evalFullReads': d['evalFullReads'], 'rtReads': d['rtReads'], 'rtFullReads': d['rtFullReads'],
            'rtChecks': d['rtChecks'], 'one': 1.0}
    pages = calls = wal = 0.0
    by_class = {}
    for name, c in C.items():
        if c.get('driver') == 'sliceActive':
            p = K * d['active'] * c.get('pgPagesPerSlicePerActive', 0)
            q = K * c.get('pgCallsPerSlice', 0)
            w = K * c.get('walBytesPerSlice', 0)
        else:
            r = rate[c['driver']]
            p, q, w = r * c.get('pgPages', 0), r * c.get('pgCalls', 0), r * c.get('walBytes', 0)
        by_class[name] = {'pagesPerS': p, 'callsPerS': q, 'walBPerS': w}
        pages += p; calls += q; wal += w
    pages += d['extra']['pgPages']; wal += d['extra']['walBytes']
    pg = R['postgres']
    pages_total = pages * num(pg['pagesOverheadFactor'])
    pg_cores = (pages_total * num(pg['cpuUsPerPage']) + calls * num(pg['cpuUsPerCall'])) / 1e6 * fp
    wal_bps = wal * num(pg['walLsnFactor'])

    ra = R['api']
    api_cores = A * num(ra['baseCpuCoresPerProcess']) * fa + (d['http'] * num(ra['cpuMsPerRequest']) + d['rechecks'] * num(ra['cpuMsPerRecheck']) + d['extra']['apiCpuMs']) / 1000 * fa
    api_pod = api_cores / A
    re_ = R['evaluator']
    full_ms = C.get('eval_full_read', {}).get('cpuMs', {}).get('evaluator', 0)
    # cpuScale: a per-role correction fitted from a paid campaign where the cost table under- or over-states a role
    ev_pod = (num(re_['baseCpuCoresPerProcess']) + (d['evalCycles'] * num(re_['cpuMsPerCycle']) + d['evalFullReads'] * full_ms) / 1000 / K * imb) * fa * num(re_.get('cpuScale'), 1.0)
    res_slice = d['residents'] / K * imb
    rr = R['realtime']
    rt_full_ms = C.get('rt_full_read', {}).get('cpuMs', {}).get('realtime', 0)
    rt_work_ms = (d['rtReads'] * num(rr['cpuMsPerRead']) + d['socketFrames'] * num(rr['cpuMsPerSocketFrame'])
                  + d['sockets'] * num(rr.get('cpuUsPerSocketPerS'), 0.0) / 1000
                  + d['rtChecks'] * num(rr['cpuMsPerCheck']) + d['rechecks'] * num(rr['cpuMsPerRecheck'])
                  + d['rtFullReads'] * rt_full_ms)
    rt_pod = (num(rr['baseCpuCoresPerProcess']) + rt_work_ms / 1000 / Krt * imb) * fa * num(rr.get('cpuScale'), 1.0)
    watched_slice = d['watched'] / Krt * imb
    sockets_slice = d['sockets'] / Krt * imb
    mem = {
        'api': num(ra['memory']['baseMiB']) + num(ra['memory']['perActiveTenantMiB']) * d['active'],
        'evaluator': num(re_['memory']['baseMiB']) + num(re_['memory']['perResidentMiB']) * res_slice,
        'realtime': num(rr['memory']['baseMiB']) + num(rr['memory']['perWatchedMiB']) * watched_slice + num(rr['memory'].get('perSocketMiB'), 0) * sockets_slice,
    }
    conns = (A * num(ra['connectionsPerProcess']) + K * num(re_['connectionsPerProcess']) + Krt * num(rr['connectionsPerProcess'])
             + num(R['connector']['connections']) + num(R['fixed']['connections']))
    u = {'api': api_pod / num(ra['cpuPerElu']), 'evaluator': ev_pod / num(re_['cpuPerElu']), 'realtime': rt_pod / num(rr['cpuPerElu'])}
    # evaluator write-cycle share of busy time (for the priority model)
    u_w = u['evaluator'] * (d['evalWriteCycles'] / d['evalCycles']) if d['evalCycles'] else 0.0
    pg_vcpu = node(cfg, t['pgNode'])['vcpu']
    return {
        'api': {'replicas': A, 'coresTotal': api_cores, 'coresPerPod': api_pod, 'elu': u['api'], 'memMiBPerPod': mem['api']},
        'evaluator': {'slices': K, 'coresTotal': ev_pod * K / imb, 'coresPerPod': ev_pod, 'elu': u['evaluator'], 'eluWrites': u_w,
                      'residentsPerSlice': res_slice, 'cyclesPerSlice': d['evalCycles'] / K * imb, 'memMiBPerPod': mem['evaluator']},
        'realtime': {'slices': Krt, 'coresTotal': rt_pod * Krt / imb, 'coresPerPod': rt_pod, 'elu': u['realtime'],
                     'watchedPerSlice': watched_slice, 'socketsPerSlice': sockets_slice, 'readsPerSlice': d['rtReads'] / Krt * imb,
                     'memMiBPerPod': mem['realtime']},
        'postgres': {'pagesPerS': pages_total, 'callsPerS': calls, 'cores': pg_cores, 'vcpu': pg_vcpu, 'rho': pg_cores / pg_vcpu,
                     'walBPerS': wal_bps, 'walGBPerDay': wal_bps * 86400 / 1e9,
                     'walMBPerActiveTenantDay': wal_bps * 86400 / 1e6 / d['active'] if d['active'] else 0.0,
                     'connections': conns, 'maxConnections': num(pg['maxConnections']), 'memGiB': num(pg['memoryGiB']),
                     'byClass': by_class},
        'connector': {'cores': num(R['connector']['cpuCores']) * fa, 'memMiB': num(R['connector']['memoryMiB'])},
        'fixed': {'cores': num(R['fixed']['cpuCores']) * fa, 'memMiB': num(R['fixed']['memoryMiB'])},
    }


# ---------------------------------------------------------------- latency
def mm1_p95(s, u):
    return INF if u >= 1 else LN20 * s / (1 - u)


def pg_wait_s(cfg, res):
    pg = res['postgres']
    c, rho = pg['vcpu'], pg['rho']
    if rho >= 1:
        return INF
    s = num(cfg['roles']['postgres']['statementMeanMs']) / 1000
    return s * rho ** (math.sqrt(2 * (c + 1)) - 1) / (c * (1 - rho))


def latency(cfg, d, res):
    L = cfg['latency']
    fa = cpu_factor(cfg, cfg['topology']['appNode'])
    ev, rt, api = res['evaluator'], res['realtime'], res['api']
    le = L['evaluator']
    u = ev['elu']
    if le['model'] == 'fifo':
        f = le['fifo']
        rr = ev['residentsPerSlice'] / num(cfg['roles']['evaluator']['refResidentsPerSlice'])
        ev95 = INF if u >= 1 else f['a'] * rr ** f['b'] / (1 - u) ** f['n']
        ev_mean = ev95 / 5.0   # K4: mean 0.24 s at p95 1.1-1.5 s (lagSum/lagCount, review B probes)
    else:
        p = le['priority']
        s, smean = p['s95'] * fa, p['sMean'] * fa
        uw = ev['eluWrites']
        wq = INF if (u >= 1 or uw >= 1) else u * smean * (1 + p['cs2']) / 2 / (1 - uw)
        ev95 = s + 3 * wq
        ev_mean = smean + wq
    lr = L['realtime']
    s_read = num(cfg['roles']['realtime']['cpuMsPerRead']) / 1000 * fa * num(cfg['roles']['realtime'].get('cpuScale'), 1.0)
    q95 = mm1_p95(s_read, rt['elu'])
    stage = num(lr['flushS']) + num(lr['debounceS']) * d['burstShare'] + q95 + num(lr.get('deliveryS'), 0.0)
    frame95 = stage + (ev_mean if lr['hintSource'] == 'evaluator' else 0.0)
    w = pg_wait_s(cfg, res)
    calls_get = cfg['classes']['api_read']['pgCalls'] + cfg['classes']['api_authority']['pgCalls']
    la = L['api']
    get95 = (INF if api['elu'] >= 1 else la['getS95'] * fa / (1 - api['elu'])) + calls_get * w
    post95 = (INF if api['elu'] >= 1 else la['postS95'] * fa / (1 - api['elu'])) + (cfg['classes']['api_write']['pgCalls'] + cfg['classes']['api_authority']['pgCalls']) * w
    # T3: occasional operations add their extra pages at the PG page cost (p95 factor 3)
    t3 = {}
    for op, o in cfg['operations'].items():
        if o.get('tier') == 'T3' and d['byOp'].get(op):
            extra_s = 3 * (o.get('extraPgPages', 0) * num(cfg['roles']['postgres']['cpuUsPerPage']) / 1e6 * cpu_factor(cfg, cfg['topology']['pgNode']) + o.get('extraApiCpuMs', 0) / 1000 * fa)
            t3[op] = (get95 if o['kind'] == 'read' else post95) + extra_s
    return {'T1': {'evaluatorP95S': ev95, 'evaluatorMeanS': ev_mean, 'frameP95S': frame95, 'realtimeQueueP95S': q95},
            'T2': {'apiGetP95S': get95, 'apiPostP95S': post95, 'pgWaitPerStatementMs': w * 1000},
            'T3': t3}


# ---------------------------------------------------------------- recovery from a planned restart (C5(3))
def largest_slice(mean, k, z):
    """Expected largest slice under hash ownership: mean + z sd of Binomial(N, 1/K)."""
    return mean + z * math.sqrt(mean * (1 - 1 / k)) if k > 1 else mean


def per_platform(entry, platform, fa):
    """A measured per-CPU-class value when the node's platform has one, else the kind basis x the CPU factor."""
    by = entry.get('byPlatform', {})
    if platform in by:
        return num(by[platform]), 'measured ' + platform
    return num(entry['kindBasis']) * fa, 'kind basis x %.2f' % fa


def evaluator_restart_wait(n, u, r, gap, touch):
    """Fluid model of one evaluator slice after its restart: every owned tenant pays a residency rebuild of r main-thread
    seconds at its first cycle; first cycles arrive spread over `touch` s; the thread has 1 - u free beside live work.
    Writes accepted during the `gap` (pod down) queue first. Returns the worst write wait in seconds."""
    x = 1 - u
    if x <= 0:
        return INF
    q0 = n * gap / touch * r
    lam = n * r / touch
    if lam > x:
        return (q0 + (lam - x) * (touch - gap)) / x
    return gap + q0 / x


def recovery(cfg, res):
    """C5(3): planned tenants per slice is 0.8 x the largest density that recovers from a planned restart inside the
    deadline. The ratio is max(mean slice / (0.8 x that density), largest slice / that density); <= 1 fits."""
    R = cfg.get('recovery')
    if not R:
        return {}
    t = cfg['topology']
    deadline = num(cfg['sizing']['clinicalDeadlineS'])
    margin = num(R.get('plannedShare'), 0.8)
    z = num(R.get('largestSliceZ'), 3.0)
    plat = node(cfg, t['appNode'])['platform']
    fa = cpu_factor(cfg, t['appNode'])
    out = {}
    rr = R.get('realtime')
    if rr:
        k = t['kRealtime']
        mean = res['active'] / k
        big = largest_slice(mean, k, z)
        c, src = per_platform(rr['primeMainThreadSPerTenant'], plat, fa)
        s0 = num(rr['startS'])
        nstar = (deadline - s0) / c
        out['realtime'] = {'tenantsPerSliceMean': mean, 'tenantsPerSliceLargest': big, 'primeSPerTenant': c, 'source': src,
                           'recoverSMean': s0 + c * mean, 'recoverSLargest': s0 + c * big, 'densityAtDeadline': nstar,
                           'plannedDensity': margin * nstar, 'ratio': max(mean / (margin * nstar), big / nstar)}
    er = R.get('evaluator')
    if er:
        k = t['kEvaluator']
        ev = res['evaluator']
        mean = res['active'] / k
        big = largest_slice(mean, k, z)
        r, src = per_platform(er['rebuildMainThreadSPerTenant'], plat, fa)
        gap, touch = num(er['gapS']), num(er['firstTouchS'])
        base_u = num(cfg['roles']['evaluator']['baseCpuCoresPerProcess']) * fa / num(cfg['roles']['evaluator']['cpuPerElu'])
        u = ev['elu']                       # nominal load at the restart (a planned restart is scheduled; see README)
        per = (u - base_u) / (mean * num(cfg['drivers']['shardImbalance']))
        def wait(n):
            return evaluator_restart_wait(n, base_u + per * n, r, gap, touch)
        lo, hi = 1.0, 100000.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if wait(mid) <= deadline else (lo, mid)
        out['evaluator'] = {'tenantsPerSliceMean': mean, 'tenantsPerSliceLargest': big, 'rebuildSPerTenant': r, 'source': src,
                            'recoverSMean': wait(mean), 'recoverSLargest': wait(big), 'densityAtDeadline': lo,
                            'plannedDensity': margin * lo, 'ratio': max(mean / (margin * lo), big / lo)}
    return out


# ---------------------------------------------------------------- evaluation, binding, cost
def evaluate(cfg, measured_drivers=None):
    cands = cfg['topology'].get('pgNodeCandidates')
    if cands:
        # smallest PostgreSQL node whose peak cores stay within the headroom and whose memory holds the working set
        h = num(cfg['sizing']['peakHeadroom'])
        for cand in cands:
            cfg['topology']['pgNode'] = cand
            r = resources(cfg, drivers(cfg, peak=True))['postgres']
            nd = node(cfg, cand)
            if r['cores'] <= nd['vcpu'] * h and r['memGiB'] <= nd['memGiB'] * cfg['nodes']['allocatable']['mem']:
                break
    out = {}
    for which in ('nominal', 'peak'):
        d = drivers(cfg, peak=(which == 'peak'))
        if measured_drivers:
            apply_measured_drivers(d, measured_drivers)
        res = resources(cfg, d)
        # A saturated realtime slice serves only what its event loop can: reads coalesce and rechecks slow (K4 2,000 and
        # 2,690: realtime ELU held at 0.90 while demand rose; reads per write-clock move fell 0.65 -> 0.25, measured).
        umax = num(cfg['latency']['realtime'].get('saturatedElu'), 0.9)
        demand_u = res['realtime']['elu']
        if demand_u > umax:
            f = umax / demand_u
            for k in ('rtReads', 'socketFrames', 'rechecks', 'rtChecks'):
                d[k] *= f
            d['authChecks'] = d['http'] + d['rechecks']
            res = resources(cfg, d)
            res['realtime']['demandElu'] = demand_u
            res['realtime']['elu'] = demand_u      # latency sees the demand: the queue grows
        out[which] = {'drivers': d, 'resources': res, 'latency': latency(cfg, d, res)}
    n = out['nominal']
    out['recovery'] = recovery(cfg, dict(n['resources'], active=n['drivers']['active']))
    out['binding'] = binding(cfg, out)
    out['cost'] = cost(cfg, out)
    return out


def binding(cfg, out):
    S = cfg['sizing']
    h = num(S['peakHeadroom'])
    T = S['targets']
    n, p = out['nominal'], out['peak']
    cap = node(cfg, cfg['topology']['appNode'])['memGiB'] * cfg['nodes']['allocatable']['mem'] * 1024
    pg_vcpu = p['resources']['postgres']['vcpu']
    r = {
        'evaluator.elu@peak': p['resources']['evaluator']['elu'] / h,
        'evaluator.T1p95@peak': p['latency']['T1']['evaluatorP95S'] / T['T1']['peakS'],
        'evaluator.T1p95@nominal': n['latency']['T1']['evaluatorP95S'] / T['T1']['nominalS'],
        'evaluator.memory/pod-vs-node': p['resources']['evaluator']['memMiBPerPod'] / cap,
        'realtime.elu@peak': p['resources']['realtime']['elu'] / h,
        'realtime.frameP95@peak': p['latency']['T1']['frameP95S'] / T['T1']['peakS'],
        'realtime.frameP95@nominal': n['latency']['T1']['frameP95S'] / T['T1']['nominalS'],
        'realtime.memory/pod-vs-node': p['resources']['realtime']['memMiBPerPod'] / cap,
        'api.elu@peak': p['resources']['api']['elu'] / h,
        'api.T2p95@peak': p['latency']['T2']['apiGetP95S'] / T['T2']['peakS'],
        'postgres.cpu@peak': p['resources']['postgres']['cores'] / (pg_vcpu * h),
        'postgres.connections': p['resources']['postgres']['connections'] / p['resources']['postgres']['maxConnections'],
    }
    for role, v in out.get('recovery', {}).items():
        r[role + '.recovery'] = v['ratio']
    first = max(r, key=lambda k: r[k])
    return {'ratios': r, 'first': first, 'firstRatio': r[first], 'fits': all(v <= 1 for v in r.values())}


def cost(cfg, out):
    t = cfg['topology']
    p, n = out['peak']['resources'], out['nominal']['resources']
    margin = num(cfg['sizing']['requestMemoryMargin'])
    pods = []
    for role, count, key in (('api', t['apiReplicas'], 'api'), ('evaluator', t['kEvaluator'], 'evaluator'), ('realtime', t['kRealtime'], 'realtime')):
        for _ in range(int(math.ceil(count - 1e-9))):
            pods.append((role, p[key]['coresPerPod'], p[key]['memMiBPerPod'] * margin / 1024))
    pods.append(('connector', p['connector']['cores'], p['connector']['memMiB'] * margin / 1024))
    pods.append(('fixed', p['fixed']['cores'], p['fixed']['memMiB'] * margin / 1024))
    an = node(cfg, t['appNode'])
    al = cfg['nodes']['allocatable']
    ccap, mcap = an['vcpu'] * al['cpu'] * num(cfg['sizing']['peakHeadroom']), an['memGiB'] * al['mem']
    # first-fit decreasing by memory, CPU at peak within the headroom
    bins = []
    for pod in sorted(pods, key=lambda x: -x[2]):
        for b in bins:
            if b[0] + pod[1] <= ccap and b[1] + pod[2] <= mcap:
                b[0] += pod[1]; b[1] += pod[2]; b[2].append(pod[0]); break
        else:
            bins.append([pod[1], pod[2], [pod[0]]])
    app_nodes = max(len(bins), t.get('minAppNodes', 2))
    unfit = [x for x in pods if x[1] > ccap or x[2] > mcap]
    # PostgreSQL node: given, or the smallest candidate with peak cores within headroom and memory for its working set
    pg_name = t['pgNode']
    need = p['postgres']['cores'] / cpu_factor(cfg, pg_name)
    for cand in t.get('pgNodeCandidates', []):
        f = cpu_factor(cfg, cand)
        nd = node(cfg, cand)
        if need * f <= nd['vcpu'] * num(cfg['sizing']['peakHeadroom']) and p['postgres']['memGiB'] <= nd['memGiB'] * al['mem']:
            pg_name = cand
            break
    usd = app_nodes * an['usdPerHour'] + node(cfg, pg_name)['usdPerHour']
    return {'appNode': t['appNode'], 'appNodes': app_nodes, 'pgNode': pg_name, 'usdPerHour': usd, 'usdPerMonth': usd * 730,
            'usdPerTenantMonth': usd * 730 / t['tenants'], 'podsUnfit': [x[0] for x in unfit],
            'appCpuPeak': sum(x[1] for x in pods), 'appMemGiB': sum(x[2] for x in pods),
            'nominalRequestsCpu': sum((n['api']['coresPerPod'] * t['apiReplicas'], n['evaluator']['coresPerPod'] * t['kEvaluator'],
                                       n['realtime']['coresPerPod'] * t['kRealtime']))}


# ---------------------------------------------------------------- solvers
def fits_role(o, role):
    keys = [k for k in o['binding']['ratios'] if k.startswith(role + '.')]
    return all(o['binding']['ratios'][k] <= 1 for k in keys)


def k_for_n(cfg, kmax=None):
    """Smallest evaluator K, realtime K and api replicas that keep every ratio of that role <= 1."""
    c = copy.deepcopy(cfg)
    km = cfg.get('sizing', {}).get('kMax', {})
    lim = {'evaluator': ('kEvaluator', kmax or int(num(km.get('evaluator'), 32))),
           'realtime': ('kRealtime', int(num(km.get('realtime'), 32))), 'api': ('apiReplicas', 64)}
    notes = {}
    for role, (key, top) in lim.items():
        lo = 2 if role == 'api' else 1
        for k in range(lo, top + 1):
            c['topology'][key] = k
            if fits_role(evaluate(c), role):
                break
        else:
            notes[role] = 'no %s <= %d meets the %s targets' % (key, top, role)
    o = evaluate(c)
    return c, o, notes


def density(cfg, role='evaluator'):
    """Largest tenants per slice (fleet N fixed) for which the role's T1 holds at planned peak with headroom."""
    c = copy.deepcopy(cfg)
    key = {'evaluator': 'kEvaluator', 'realtime': 'kRealtime'}[role]
    N = c['topology']['tenants']
    best = None
    for k in range(1, 65):
        c['topology'][key] = k
        if fits_role(evaluate(c), role):
            best = k
            break
    if best is None:
        return None
    # continuous: bisection on tenants per slice with K = N / per-slice (fractional K allowed for the answer)
    lo, hi = 1.0, float(N)
    for _ in range(40):
        mid = (lo + hi) / 2
        c['topology'][key] = N / mid
        ok = fits_role(evaluate(c), role)
        lo, hi = (mid, hi) if ok else (lo, mid)
    c['topology'][key] = N / lo
    o = evaluate(c)
    return {'role': role, 'kMin': best, 'maxTenantsPerSlice': lo, 'bindingAtMax': max((k for k in o['binding']['ratios'] if k.startswith(role)), key=lambda k: o['binding']['ratios'][k])}


def c53_density(cfg):
    """C5(3) as worded: planned tenants per slice = 0.8 x the largest density that meets T1 at planned peak (p95 <= 2 s,
    both T1 stages) and recovers from a planned restart inside the deadline; K = ceil(active / planned). Densities are
    per mean slice (imbalance 1); the recovery term carries its own largest-slice check."""
    t0 = cfg['topology']
    N = t0.get('activeTenants', num(t0.get('activeShare'), 1.0) * t0['tenants'])
    share = num(cfg.get('recovery', {}).get('plannedShare'), 0.8)
    crit = {'evaluator': ('kEvaluator', 'evaluator.T1p95@peak'), 'realtime': ('kRealtime', 'realtime.frameP95@peak')}
    out = {}
    for role, (key, t1) in crit.items():
        def at(per):
            c = copy.deepcopy(cfg)
            c['drivers']['shardImbalance'] = {'value': 1.0}
            c['topology'][key] = N / per
            return evaluate(c)
        def largest(ok):
            top = 4.0 * N                   # fractional K below 1 is allowed in the arithmetic, not as an answer
            if ok(top):
                return top
            lo, hi = 1.0, top
            for _ in range(40):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if ok(mid) else (lo, mid)
            return lo
        d_t1 = largest(lambda per: at(per)['binding']['ratios'][t1] <= 1)
        o = at(d_t1)
        d_rec = o['recovery'].get(role, {}).get('densityAtDeadline', INF)
        planned = share * min(d_t1, d_rec)
        out[role] = {'densityT1Peak': d_t1, 'densityRecovery': d_rec, 'planned': planned,
                     'boundBy': 'T1 at peak' if d_t1 <= d_rec else 'recovery', 'k': int(math.ceil(N / planned - 1e-9))}
    return out


def db_bind(cfg, nmax=50000, step=500):
    c = copy.deepcopy(cfg)
    last = None
    for N in range(step, nmax + 1, step):
        c['topology']['tenants'] = N
        if 'activeTenants' in c['topology']:
            del c['topology']['activeTenants']
        cc, o, notes = k_for_n(c)
        r = o['binding']['ratios']
        if r['postgres.cpu@peak'] > 1 or r['postgres.connections'] > 1:
            return {'tenants': N, 'binds': 'postgres.cpu@peak' if r['postgres.cpu@peak'] > 1 else 'postgres.connections',
                    'pgCores': o['peak']['resources']['postgres']['cores'], 'connections': o['peak']['resources']['postgres']['connections'],
                    'previous': last, 'topology': {k: cc['topology'][k] for k in ('kEvaluator', 'kRealtime', 'apiReplicas')}}
        last = {'tenants': N, 'pgCores': o['peak']['resources']['postgres']['cores'], 'connections': o['peak']['resources']['postgres']['connections']}
    return {'tenants': None, 'note': 'postgres does not bind up to %d' % nmax, 'previous': last}


# ---------------------------------------------------------------- reporting
def fmt(x, nd=2):
    if x is None:
        return '-'
    if isinstance(x, float):
        return 'sat' if math.isinf(x) else ('%.*f' % (nd, x))
    return str(x)


def summary(cfg, o, title=''):
    t = cfg['topology']
    L = []
    L.append('== %s  N=%s active=%.0f K_eval=%s K_rt=%s api=%s app=%s pg=%s mix=%s overlays=%s' % (
        title, t['tenants'], o['nominal']['drivers']['active'], fmt(t['kEvaluator']), fmt(t['kRealtime']), t['apiReplicas'],
        t['appNode'], o['cost']['pgNode'], cfg['mix']['name'], ','.join(cfg.get('appliedOverlays', [])) or '-'))
    for which in ('nominal', 'peak'):
        d, r, l = o[which]['drivers'], o[which]['resources'], o[which]['latency']
        L.append('  [%s x%.2f] writes %.1f/s reads %.1f/s auth %.1f/s cycles %.1f/s (time %.1f) rtReads %.1f/s watched %.0f sockets %.0f' % (
            which, d['peakFactor'], d['writes'], d['reads'], d['authChecks'], d['evalCycles'], d['evalTimeCycles'], d['rtReads'], d['watched'], d['sockets']))
        L.append('    api      %.3f cores/pod ELU %.2f mem %.0f MiB/pod | T2 GET p95 %s s POST %s s' % (
            r['api']['coresPerPod'], r['api']['elu'], r['api']['memMiBPerPod'], fmt(l['T2']['apiGetP95S']), fmt(l['T2']['apiPostP95S'])))
        L.append('    evaluator %.3f cores/pod ELU %.2f (writes %.2f) mem %.2f GiB/pod res/slice %.0f | T1 output p95 %s s' % (
            r['evaluator']['coresPerPod'], r['evaluator']['elu'], r['evaluator']['eluWrites'], r['evaluator']['memMiBPerPod'] / 1024,
            r['evaluator']['residentsPerSlice'], fmt(l['T1']['evaluatorP95S'])))
        L.append('    realtime %.3f cores/pod ELU %.2f mem %.2f GiB/pod watched/slice %.0f | T1 frame p95 %s s' % (
            r['realtime']['coresPerPod'], r['realtime']['elu'], r['realtime']['memMiBPerPod'] / 1024, r['realtime']['watchedPerSlice'], fmt(l['T1']['frameP95S'])))
        pg = r['postgres']
        L.append('    postgres %.0f pages/s %.0f calls/s %.2f cores (rho %.2f of %d vCPU) WAL %.1f GB/day (%.1f MB/active tenant-day) conns %.0f/%d' % (
            pg['pagesPerS'], pg['callsPerS'], pg['cores'], pg['rho'], pg['vcpu'], pg['walGBPerDay'], pg['walMBPerActiveTenantDay'], pg['connections'], pg['maxConnections']))
        if l['T3']:
            L.append('    T3 p95: ' + ', '.join('%s %s s' % (k, fmt(v)) for k, v in l['T3'].items()))
    for role, v in o.get('recovery', {}).items():
        L.append('    recovery %-9s mean slice %.0f -> %s s, largest %.0f -> %s s; density at %ss %.0f, planned (x%s) %.0f [%s]' % (
            role, v['tenantsPerSliceMean'], fmt(v['recoverSMean'], 0), v['tenantsPerSliceLargest'], fmt(v['recoverSLargest'], 0),
            fmt(num(cfg['sizing']['clinicalDeadlineS']), 0), v['densityAtDeadline'], fmt(num(cfg['recovery'].get('plannedShare'), 0.8)),
            v['plannedDensity'], v['source']))
    b = o['binding']
    L.append('  binding: first %s (%.2f of limit); fits=%s' % (b['first'], b['firstRatio'], b['fits']))
    L.append('  cost: %d x %s + %s = $%.3f/h, $%.0f/month, $%.3f per tenant-month%s' % (
        o['cost']['appNodes'], o['cost']['appNode'], o['cost']['pgNode'], o['cost']['usdPerHour'], o['cost']['usdPerMonth'], o['cost']['usdPerTenantMonth'],
        ('; UNFIT pods: %s' % o['cost']['podsUnfit']) if o['cost']['podsUnfit'] else ''))
    return '\n'.join(L)


def run(path, sets=(), as_json=False, overlays=()):
    cfg = load_scenario(path, sets, overlays)
    q = cfg.get('question', {'kind': 'predict'})
    results = []
    points = cfg.get('sweep') or [{'name': q.get('name', Path(path).stem), 'set': {}}]
    for pt in points:
        c = copy.deepcopy(cfg)
        for inc in pt.get('include', []):
            merge(c, load_file(inc))
            if 'overlays/' in str(inc):
                c['appliedOverlays'] = c.get('appliedOverlays', []) + [Path(inc).stem]
        for k, v in pt.get('set', {}).items():
            setpath(c, k, v)
        kind = pt.get('solve', q['kind'])
        rec = {'name': pt['name'], 'kind': kind}
        if kind in ('k-for-n', 'sweep-k'):
            c, o, notes = k_for_n(c)
            rec['notes'] = notes
        elif kind == 'double-from-previous' and results:
            for key in ('kEvaluator', 'kRealtime', 'apiReplicas'):
                c['topology'][key] = 2 * results[-1]['topology'][key]
            o = evaluate(c)
        else:
            o = evaluate(c)
        if kind == 'density':
            rec['density'] = {r: density(c, r) for r in q.get('roles', ['evaluator', 'realtime'])}
        if kind == 'c5-3':
            rec['c53'] = c53_density(c)
        if kind == 'db-bind':
            rec['dbBind'] = db_bind(c, q.get('nmax', 50000), q.get('step', 500))
        rec['summary'] = summary(c, o, pt['name'])
        rec['result'] = o
        rec['topology'] = c['topology']
        results.append(rec)
        if not as_json:
            print(rec['summary'])
            for k in ('notes', 'density', 'dbBind', 'c53'):
                if rec.get(k):
                    print('  %s: %s' % (k, json.dumps(rec[k], default=str)))
    return results


if __name__ == '__main__':
    args = sys.argv[1:]
    as_json = '--json' in args
    args = [a for a in args if a != '--json']
    sets = []
    while '--set' in args:
        i = args.index('--set'); sets.append(args[i + 1]); del args[i:i + 2]
    res = run(args[0], sets, as_json)
    if as_json:
        def clean(x):
            if isinstance(x, float) and math.isinf(x):
                return 'saturated'
            if isinstance(x, dict):
                return {k: clean(v) for k, v in x.items()}
            if isinstance(x, list):
                return [clean(v) for v in x]
            return x
        print(json.dumps(clean([{k: v for k, v in r.items() if k != 'summary'} for r in res]), indent=1, default=str))
