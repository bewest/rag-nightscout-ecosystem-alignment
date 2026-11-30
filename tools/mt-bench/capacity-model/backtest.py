"""Back-test on K4: leave one point out. Coefficients are refitted (fit.fit) on the other points of the same head
(attempt 2's slices join the evaluator latency fit except when the 1,000 point is held out), then the held-out point is
predicted two ways:
  A  measured drivers (the held-out point's own request, cycle, read and recheck rates): tests the cost table;
  B  mix-driven (the K4 mix x the held-out topology): tests mix -> drivers -> resources -> latency end to end.
Error = predicted / measured - 1. Writes out/backtest-k4.json and prints a table.

    python3 -I backtest.py [DRIVERS.json [SCENARIO.yaml [OUT.json]]]
Defaults: observations/k4r2-drivers.json, scenarios/k4-r2-baseline.yaml, out/backtest-k4.json (relative to this directory).
"""
import copy, json, math, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capmodel as cm
import fit


def measured_drivers(p):
    d = p['drivers']; t = p['topology']
    watched = t['served'] * t['watchedShareOfServed']
    return {'writes': d['postPerS'], 'reads': d['getPerS'], 'http': d['httpPerS'], 'rechecks': d['socketRechecksPerS'],
            'authChecks': d['authChecksPerS'], 'evalCycles': d['evalCyclesPerS'], 'evalWriteCycles': d['evalAcquisitionsPerS'],
            'evalTimeCycles': d['evalTimeCyclesPerS'], 'evalFullReads': d['evalFullReadsPerS'], 'rtReads': d['rtReadsPerS'],
            'rtChecks': d['postPerS'], 'socketFrames': d['rtReadsPerS'] * t['viewerSockets'] / watched, 'watched': watched,
            'sockets': t['viewerSockets'], 'extra': {'pgPages': 0.0, 'apiCpuMs': 0.0, 'walBytes': 0.0}}


def observed(p):
    m = p['measured']
    pods = m['evaluatorPods']
    return {
        'api.cpuCores': m['apiCpuCores'], 'api.memMiBTotal': m['apiWsMiB'],
        'evaluator.cpuCoresTotal': sum(q['cpu'] for q in pods), 'evaluator.eluMean': sum(q['elu'] for q in pods) / len(pods),
        'evaluator.p95S(mean of slices)': sum(q['p95S'] for q in pods) / len(pods), 'evaluator.memMiBPerPod': sum(q['rssMiB'] for q in pods) / len(pods),
        'realtime.cpuCores': m['realtimeCpuCores'], 'realtime.memMiB': m['realtimeWsMiB'],
        'realtime.saturated': m['realtimeElu'] > 0.85, 'realtime.frameP95S(probe sockets)': m['probeSocketP95S'],
        'postgres.pagesPerS': m['pgBlksHitPerS'], 'postgres.cpuCores': m['pgCpuCores'], 'postgres.walBPerS': m['walLsnBPerS'],
    }


def predicted(o, mode_drivers):
    r, l = o['nominal']['resources'], o['nominal']['latency']
    return {
        'api.cpuCores': r['api']['coresTotal'], 'api.memMiBTotal': r['api']['memMiBPerPod'] * r['api']['replicas'],
        'evaluator.cpuCoresTotal': r['evaluator']['coresTotal'], 'evaluator.eluMean': r['evaluator']['elu'] / 1.04,
        'evaluator.p95S(mean of slices)': l['T1']['evaluatorP95S'], 'evaluator.memMiBPerPod': r['evaluator']['memMiBPerPod'],
        'realtime.cpuCores': r['realtime']['coresTotal'], 'realtime.memMiB': r['realtime']['memMiBPerPod'],
        'realtime.saturated': r['realtime'].get('demandElu', r['realtime']['elu']) > 0.9,
        'realtime.frameP95S(probe sockets)': l['T1']['frameP95S'],
        'postgres.pagesPerS': r['postgres']['pagesPerS'], 'postgres.cpuCores': r['postgres']['cores'], 'postgres.walBPerS': r['postgres']['walBPerS'],
    }


def main(drivers=None, scenario=None, outpath=None):
    root = Path(__file__).resolve().parent
    doc = json.loads(Path(drivers or root / 'observations/k4r2-drivers.json').read_text())
    base = cm.load_scenario(scenario or root / 'scenarios/k4-r2-baseline.yaml')
    outpath = outpath or root / 'out/backtest-k4.json'
    out = {'method': __doc__, 'points': []}
    for p in doc['points']:
        name = p['point']
        exc = [name] + (['attempt2'] if name == 'active-1000' else [])
        ov = fit.fit(doc, exc)
        cfg = copy.deepcopy(base)
        cm.merge(cfg, {k: v for k, v in ov.items() if k != 'fitted'})
        cfg['topology']['activeTenants'] = p['topology']['active']
        obs = observed(p)
        rows = {}
        for mode in ('A', 'B'):
            o = cm.evaluate(cfg, measured_drivers(p) if mode == 'A' else None)
            pr = predicted(o, mode)
            for k, v in obs.items():
                pv = pr[k]
                if mode == 'A' and k.startswith(('realtime.saturated', 'realtime.frameP95')):
                    err = 'n/a'   # measured drivers of a saturated point are already coalesced: mode A cannot see saturation
                elif isinstance(v, bool):
                    err = 'ok' if pv == v else 'MISS'
                elif saturated_frame(k, obs):
                    err = 'sat' if (isinstance(pv, float) and math.isinf(pv)) else 'MISS(pred %.1f s)' % pv
                else:
                    err = None if (isinstance(pv, float) and math.isinf(pv)) else pv / v - 1
                rows.setdefault(k, {'measured': v})['pred' + mode] = pv
                rows[k]['err' + mode] = err
        out['points'].append({'point': name, 'fittedOn': ov['fitted']['points'], 'rows': rows})
    Path(outpath).write_text(json.dumps(out, indent=1, default=lambda x: 'saturated' if isinstance(x, float) and math.isinf(x) else str(x)))
    # table
    keys = list(out['points'][0]['rows'])
    print('%-34s' % 'quantity' + ''.join('| %-30s' % p['point'] for p in out['points']))
    print('%-34s' % '' + ''.join('| %-30s' % 'measured  errA(drivers) errB(mix)' for _ in out['points']))
    for k in keys:
        line = '%-34s' % k
        for p in out['points']:
            r = p['rows'][k]
            line += '| %-9s %-9s %-10s' % (fmtv(r['measured']), fmte(r['errA']), fmte(r['errB']))
        print(line)
    # per-role summary: median |error| across held-out points, mode A and B, continuous quantities only
    print('\nper-role median |error| (held-out points; A = measured drivers, B = mix-driven):')
    roles = {}
    for p in out['points']:
        for k, r in p['rows'].items():
            for mode in 'AB':
                e = r['err' + mode]
                if isinstance(e, float):
                    grp = k.split('.')[0] + ('-latency' if 'p95' in k.lower() else '-resources')
                    roles.setdefault((grp, mode), []).append(abs(e))
    summ = {}
    for (role, mode), v in sorted(roles.items()):
        v.sort()
        med = v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
        summ.setdefault(role, {})[mode] = {'median': med, 'max': max(v), 'n': len(v)}
        print('  %-20s %s  median %4.0f %%  max %4.0f %%  (n=%d)' % (role, mode, 100 * med, 100 * max(v), len(v)))
    out['perRole'] = summ
    Path(outpath).write_text(json.dumps(out, indent=1, default=lambda x: 'saturated' if isinstance(x, float) and math.isinf(x) else str(x)))


def saturated_frame(k, obs):
    return k.startswith('realtime.frameP95') and obs['realtime.saturated']


def fmtv(v):
    if isinstance(v, bool):
        return str(v)
    return '%.3g' % v


def fmte(e):
    if e is None:
        return 'sat'
    if isinstance(e, str):
        return e
    return '%+.0f%%' % (100 * e)


if __name__ == '__main__':
    main(*sys.argv[1:4])
