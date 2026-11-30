"""Driver rates and per-role measurements for every point of any K run, from its retained receipt (read-only).

Per point (load window only, steady segment: cut at the rolling restart when one ran) it reads
  <run>/**/packet/load/                 (points/<point>/ in points mode)  window.json, rolling-restart.json (optional), driver-plans.json, wal-lsn.jsonl,
                                        probe-latency.json, metrics-tsdb.tar (lab TSDB, read through case_observer.LocalPrometheus)
  <run>/cluster-tsdb.tar                cAdvisor series (container CPU and working set)
  <load>/statements.jsonl, else <run>/wal/statements.jsonl
                                        pg_stat_statements snapshots (statement_sampler.py; walBytes, walFpi and rows when the
                                        sampler carries them, which the harness sampler does since round 5)
  <run>/fit.json                        node cores (optional)
and writes one drivers.json (the receipt fit.py and backtest.py read): per point drivers, topology, measured figures and
in-window statement cost per class (classes and driver statements come from statement-map.yaml). Nothing here is a gate.

    python3 -I receipt_drivers.py RUN_DIR OUT.json [--cluster-tsdb TAR] [--statements JSONL] [--namespace NS]
        [--node-cores N] [--platform NAME] [--source-label TEXT] [--evaluator-slices JSON] [--points a,b]
"""
import argparse
import glob
import json
import os
import re
import sys
import tarfile
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'kubernetes'))


def lsn(s):
    hi, lo = s.split('/')
    return (int(hi, 16) << 32) + int(lo, 16)


def by(rows, key='pod'):
    return {(lab.get(key) or ''): v for lab, v in rows}


def load_map(path=None):
    return yaml.safe_load(open(path or HERE / 'statement-map.yaml'))


def rule_hits(rule, r):
    if rule['role'] != r['role'] and rule['role'] != '*':
        return False
    if 'match' in rule and not re.search(rule['match'], r['query']):
        return False
    if 'minPagesPerCall' in rule and r['pagesPerCall'] < rule['minPagesPerCall']:
        return False
    return True


def classify(stmts, smap):
    out = {}
    for r in stmts:
        cls = None
        for rule in smap['rules']:
            if rule_hits(rule, r):
                cls = rule['class']
                break
        cls = cls or smap['default']
        o = out.setdefault(cls, {'callsPerS': 0.0, 'pagesPerS': 0.0, 'walBPerS': 0.0, 'walFpiPerS': 0.0, 'rowsPerS': 0.0,
                                 'execMsPerS': 0.0, 'n': 0})
        o['callsPerS'] += r['callsPerS']; o['pagesPerS'] += r['pagesPerS']; o['walBPerS'] += r['walBPerS']
        o['walFpiPerS'] += r['walFpiPerS']; o['rowsPerS'] += r['rowsPerS']
        o['execMsPerS'] += r['msPerCall'] * r['callsPerS']; o['n'] += 1
    return out


def driver_calls(stmts, smap, name):
    rule = smap['driverStatements'][name]
    return sum(r['callsPerS'] for r in stmts if rule_hits(rule, r))


def statements_window(snaps, st, en, slack=6):
    """Per-statement in-window deltas between the first and last snapshot inside [st - slack, en + slack]."""
    ins = [s for s in snaps if st - slack <= s['at'] <= en + slack and s.get('rows')]
    if len(ins) < 2:
        return {'verdict': 'UNMEASURED', 'code': 'STATEMENT_WINDOW_NOT_BRACKETED'}
    a, b = ins[0], ins[-1]
    if a.get('info', {}).get('stats_reset') != b.get('info', {}).get('stats_reset'):
        return {'verdict': 'UNMEASURED', 'code': 'STATEMENT_STATS_RESET_IN_WINDOW'}
    dt = b['at'] - a['at']
    key = lambda r: (r['role'], r['queryid'])
    first = {key(r): r for r in a['rows']}
    rows = []
    for r in b['rows']:
        p = first.get(key(r), {})
        dc = r['calls'] - p.get('calls', 0)
        if dc <= 0:
            continue
        dp = (r['hit'] + r['read']) - (p.get('hit', 0) + p.get('read', 0))
        rate = lambda f: (r.get(f, 0) - p.get(f, 0)) / dt
        rows.append({'role': r['role'], 'queryid': r['queryid'], 'query': r['query'][:200], 'callsPerS': dc / dt,
                     'pagesPerCall': dp / dc, 'pagesPerS': dp / dt, 'msPerCall': (r['execMs'] - p.get('execMs', 0)) / dc,
                     'walBPerS': rate('walBytes'), 'walFpiPerS': rate('walFpi'), 'rowsPerS': rate('rows')})
    rows.sort(key=lambda x: -x['pagesPerS'])
    return {'verdict': 'MEASURED', 'bracket': [a['at'], b['at'], dt], 'window': [st, en], 'statements': rows,
            'totalPagesPerS': sum(x['pagesPerS'] for x in rows), 'totalCallsPerS': sum(x['callsPerS'] for x in rows),
            'totalWalBPerS': sum(x['walBPerS'] for x in rows),
            'totalExecMsPerS': sum(x['msPerCall'] * x['callsPerS'] for x in rows)}


def read_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def point_name(load):
    """The point id of a load directory: points/<id>/packet/load, else 'point'."""
    return load.parent.parent.name if load.parent.parent.parent.name == 'points' else 'point'


def before_namespace(load):
    try:
        return json.load(open(load / 'before.json'))['namespace']['name']
    except (OSError, KeyError, TypeError, ValueError):
        return None


def point_window(load):
    w = json.load(open(load / 'window.json'))
    st, en = w['loadStartedAt'], w['loadEndedAt']
    rr = json.load(open(load / 'rolling-restart.json')) if (load / 'rolling-restart.json').exists() else {}
    if rr.get('restartStartedAt'):
        en = rr['restartStartedAt']
    return st, en, int(en - st)


def lab_series(prom, st, en, dur):
    """The lab TSDB figures of one point (product and postgres_exporter series), evaluated at the end of the steady window."""
    W = '[%ds]' % dur
    r = {'window': [st, en, dur]}
    q = lambda e: [(x['labels'], x['value']) for x in prom.query(e % {'W': W}, en)]
    r['eluByPod'] = q('sum by(pod)(increase(nodejs_eventloop_utilization_histogram_sum{role="evaluator"}%(W)s))/sum by(pod)(increase(nodejs_eventloop_utilization_histogram_count{role="evaluator"}%(W)s))')
    r['cpuByRolePod'] = q('sum by(role,pod)(rate(process_cpu_seconds_total%(W)s))')
    r['rssMiBByRolePod'] = q('sum by(role,pod)(avg_over_time(process_resident_memory_bytes%(W)s))/1048576')
    r['cyclesPerSecByPod'] = q('sum by(pod)(rate(nightscout_evaluator_phase_seconds_count{phase="begin"}%(W)s))')
    r['residentsByPod'] = q('avg by(pod)(avg_over_time(nightscout_evaluator_resident_tenants%(W)s))')
    for qq in ('0.5', '0.95'):
        r['evalLagP' + qq + 'ByPod'] = q('histogram_quantile(' + qq + ', sum by(pod,le)(increase(nightscout_evaluator_completion_lag_seconds_bucket%(W)s)))')
        r['rtFrameLagP' + qq] = q('histogram_quantile(' + qq + ', sum by(le)(increase(nightscout_realtime_frame_lag_seconds_bucket%(W)s)))')
    r['httpRateByMethodRoute'] = q('sum by(method,route,status_class)(rate(nightscout_http_request_seconds_count%(W)s))')
    r['blksHitPerS'] = q('sum(rate(pg_stat_database_blks_hit%(W)s))')
    r['blksReadPerS'] = q('sum(rate(pg_stat_database_blks_read%(W)s))')
    r['rtPendingTenantsAvg'] = q('avg(avg_over_time(nightscout_realtime_pending_tenants%(W)s))')
    r['rtElu'] = q('sum by(pod)(increase(nodejs_eventloop_utilization_histogram_sum{role="realtime"}%(W)s))/sum by(pod)(increase(nodejs_eventloop_utilization_histogram_count{role="realtime"}%(W)s))')
    return r


def discover_namespace(prom, at):
    rows = prom.query('count by(namespace)(container_memory_working_set_bytes{container="evaluator"})', at)
    names = sorted({x['labels'].get('namespace') for x in rows if x['labels'].get('namespace')})
    if len(names) != 1:
        raise SystemExit('cluster TSDB namespace is ambiguous or missing (%r): pass --namespace' % names)
    return names[0]


def cluster_series(prom, ns, st, en, dur):
    W = '[%ds]' % dur

    def q(e):
        return {(x['labels'].get('container') or 'node'): round(float(x['value']), 3) for x in prom.query(e, en)}
    sel = 'namespace="%s",container!="",container!="POD"' % ns
    return {'cpuCores': q('sum by(container)(rate(container_cpu_usage_seconds_total{%s}%s))' % (sel, W)),
            'wsMiBavg': q('sum by(container)(avg_over_time(container_memory_working_set_bytes{%s}%s))/1048576' % (sel, W))}


def followers_of(run_json):
    sets = (run_json.get('connectors') or {}).get('sets', {}).get('follower') or []
    return sum(hi - lo for lo, hi in sets)


def watched_share(plan):
    shares = plan['cadence'].get('viewerSetup', {}).get('mix', {}).get('shares')
    if not shares:
        return None
    total = sum(w for _, w in shares)
    return sum(w for n, w in shares if n > 0) / total


def build_point(name, load, v, c, st_doc, smap, node_cores, platform, followers):
    st0, en0, _dur = v['window']
    plan = json.load(open(load / 'driver-plans.json'))['manifest']
    served = plan['tenants']
    rates = {}
    for lab, val in v['httpRateByMethodRoute']:
        if lab.get('status_class') == '2xx' and val:
            rates[lab['method'] + ' ' + lab['route']] = val
    post = sum(x for k, x in rates.items() if k.startswith('POST'))
    get = sum(x for k, x in rates.items() if k.startswith('GET'))
    stm = st_doc['statements']
    auth = driver_calls(stm, smap, 'authChecks')
    rtreads = driver_calls(stm, smap, 'rtReads')
    evfull = driver_calls(stm, smap, 'evalFullReads')
    wl = [x for x in read_jsonl(load / 'wal-lsn.jsonl') if st0 - 6 <= x['at'] <= en0 + 6]
    wal_bps = (lsn(wl[-1]['lsn']) - lsn(wl[0]['lsn'])) / (wl[-1]['at'] - wl[0]['at'])
    probe = json.load(open(load / 'probe-latency.json'))
    # the lab TSDB has no phase-rate series other than the counts below; the evaluator phase split is read from it
    phase = by(v['phaseRate'], 'phase')
    evcpu = {k: x for k, x in by(v['cpuByRolePod']).items() if k.startswith('evaluator')}
    elu, cyc, res = by(v['eluByPod']), by(v['cyclesPerSecByPod']), by(v['residentsByPod'])
    p95, p50 = by(v['evalLagP0.95ByPod']), by(v['evalLagP0.5ByPod'])
    rss = by(v['rssMiBByRolePod'])
    ev = [{'pod': pod, 'elu': elu[pod], 'cpu': evcpu.get(pod), 'cyclesPerS': cyc.get(pod), 'residents': res.get(pod),
           'p95S': p95.get(pod), 'p50S': p50.get(pod), 'rssMiB': rss.get(pod)} for pod in sorted(elu)]
    pods_by_role = {}
    for lab, _ in v['cpuByRolePod']:
        pods_by_role.setdefault(lab.get('role'), set()).add(lab.get('pod'))
    cadence = plan['cadence']
    rt_elu = by(v['rtElu'])
    rt_pods = sorted(rt_elu)
    classes = classify(stm, smap)
    ws = watched_share(plan)
    return {
        'point': name, 'segment': 'steady', 'window': [st0, en0, v['window'][2]], 'statementBracketS': st_doc['bracket'][2],
        'topology': {'served': served, 'followers': followers, 'active': served + followers,
                     'provisioned': plan['provisionedTenants'],
                     'residents': sum(x['residents'] for x in ev), 'kEvaluator': len(ev), 'kRealtime': len(rt_pods),
                     'apiReplicas': len(pods_by_role.get('api', ())),
                     'viewerSockets': cadence.get('logicalPollingClients'), 'watchedShareOfServed': ws,
                     'probeTenants': cadence.get('probeTenants'), 'probeEveryMs': cadence.get('probeEveryMs')},
        'drivers': {
            'httpByRoute': rates, 'postPerS': post, 'getPerS': get, 'httpPerS': post + get,
            'authChecksPerS': auth, 'socketRechecksPerS': auth - (post + get),
            'evalAcquisitionsPerS': phase['acquisition'], 'evalTimeCyclesPerS': phase['time'], 'evalCyclesPerS': phase['begin'],
            'evalFullReadsPerS': evfull, 'rtReadsPerS': rtreads,
            'rtReadsPerPost': rtreads / post, 'evalAcqPerPost': phase['acquisition'] / post,
        },
        'measured': {
            'apiCpuCores': c['cpuCores']['api'], 'apiWsMiB': c['wsMiBavg']['api'],
            'evaluatorCpuCores': c['cpuCores']['evaluator'], 'evaluatorWsMiB': c['wsMiBavg']['evaluator'], 'evaluatorPods': ev,
            'realtimeCpuCores': c['cpuCores']['realtime'], 'realtimeWsMiB': c['wsMiBavg']['realtime'],
            'realtimeElu': rt_elu[rt_pods[0]], 'realtimeFrameLagP95S': v['rtFrameLagP0.95'][0][1],
            'realtimePendingTenantsAvg': v['rtPendingTenantsAvg'][0][1],
            'probeSocketP95S': probe['transports']['sockets']['p95Ms'] / 1000, 'probeHttpP95S': probe['transports']['http']['p95Ms'] / 1000,
            'probeCounts': probe['transports']['sockets']['counts'],
            'pgCpuCores': c['cpuCores']['postgres'], 'pgWsMiB': c['wsMiBavg']['postgres'],
            'pgBlksHitPerS': v['blksHitPerS'][0][1], 'pgBlksReadPerS': v['blksReadPerS'][0][1],
            'stmtPagesPerS': st_doc['totalPagesPerS'], 'stmtCallsPerS': st_doc['totalCallsPerS'], 'stmtExecMsPerS': st_doc['totalExecMsPerS'],
            'stmtWalBPerS': st_doc['totalWalBPerS'], 'walLsnBPerS': wal_bps,
            'walMBPerActiveTenantDay': wal_bps * 86400 / 1e6 / (served + followers),
            'httpP95S': by(v['httpP95'], 'method'),
            'nodeCores': node_cores, 'platform': platform,
        },
        'classes': classes,
    }


def phase_and_http_p95(prom, en, dur):
    W = '[%ds]' % dur
    q = lambda e: [(x['labels'], x['value']) for x in prom.query(e % {'W': W}, en)]
    return {'phaseRate': q('sum by(phase)(rate(nightscout_evaluator_phase_seconds_count%(W)s))'),
            'httpP95': q('histogram_quantile(0.95, sum by(method,le)(rate(nightscout_http_request_seconds_bucket%(W)s)))')}


def receipt(run, out, cluster_tsdb=None, statements=None, namespace=None, node_cores=None, platform='kind-local',
            source_label=None, evaluator_slices=None, only=None, prom_factory=None, smap=None):
    from case_observer import LocalPrometheus
    prom_factory = prom_factory or LocalPrometheus
    run = Path(run)
    smap = smap or load_map()
    cluster_tsdb = cluster_tsdb or run / 'cluster-tsdb.tar'
    if node_cores is None:
        fit = run / 'fit.json'
        node_cores = json.load(open(fit))['allocatable']['millicpus'] / 1000 if fit.exists() else None
    loads = sorted(Path(p).parent for p in glob.glob(str(run / '**/packet/load/metrics-tsdb.tar'), recursive=True))
    if only:
        loads = [l for l in loads if point_name(l) in only]
    if not loads:
        raise SystemExit('no packet/load/metrics-tsdb.tar under %s' % run)
    points, cl = [], None
    try:
        for load in loads:
            name = point_name(load)
            st, en, dur = point_window(load)
            lab = prom_factory(str(load / 'metrics-tsdb.tar'))
            try:
                v = lab_series(lab, st, en, dur)
                v.update(phase_and_http_p95(lab, en, dur))
            finally:
                lab.close()
            cl = cl or prom_factory(str(cluster_tsdb))
            ns = namespace or before_namespace(load) or discover_namespace(cl, en)
            c = cluster_series(cl, ns, st, en, dur)
            spath = Path(statements) if statements else (load / 'statements.jsonl' if (load / 'statements.jsonl').exists()
                                                         else run / 'wal' / 'statements.jsonl')
            sw = statements_window(read_jsonl(spath), st, en)
            if sw['verdict'] != 'MEASURED':
                raise SystemExit('%s: statements %s' % (name, sw['code']))
            run_json = json.load(open(load.parent / 'run.json')) if (load.parent / 'run.json').exists() else {}
            points.append(build_point(name, load, v, c, sw, smap, node_cores, platform, followers_of(run_json)))
    finally:
        if cl:
            cl.close()
    doc = {'source': source_label or str(run.name), 'sourceLabel': source_label or str(run.name), 'points': points}
    if evaluator_slices:
        a2 = json.load(open(evaluator_slices))[0]
        doc['evaluatorExtra'] = [{'point': 'attempt2-' + points[0]['point'], 'pods': [
            {'pod': k, 'elu': x['elu'], 'cpu': x['cpuCores'], 'cyclesPerS': x['cyclesPerSec'], 'residents': x['residents'],
             'p95S': x['evalStageP95S'], 'p50S': x['evalStageP50S']} for k, x in a2['slices'].items()]}]
    json.dump(doc, open(out, 'w'), indent=1)
    return doc


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('run'); p.add_argument('out')
    p.add_argument('--cluster-tsdb'); p.add_argument('--statements'); p.add_argument('--namespace')
    p.add_argument('--node-cores', type=float); p.add_argument('--platform', default='kind-local')
    p.add_argument('--source-label'); p.add_argument('--evaluator-slices'); p.add_argument('--points')
    a = p.parse_args(argv)
    doc = receipt(a.run, a.out, a.cluster_tsdb, a.statements, a.namespace, a.node_cores, a.platform, a.source_label,
                  a.evaluator_slices, a.points.split(',') if a.points else None)
    for r in doc['points']:
        d, m = r['drivers'], r['measured']
        print(r['point'], 'POST %.1f GET %.1f auth %.1f acq %.1f time %.1f rt %.2f | api %.3f ev %.3f rt %.3f pg %.3f wal %.0f B/s' % (
            d['postPerS'], d['getPerS'], d['authChecksPerS'], d['evalAcquisitionsPerS'], d['evalTimeCyclesPerS'], d['rtReadsPerS'],
            m['apiCpuCores'], m['evaluatorCpuCores'], m['realtimeCpuCores'], m['pgCpuCores'], m['walLsnBPerS']))


if __name__ == '__main__':
    main()
