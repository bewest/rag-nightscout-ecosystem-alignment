"""Markdown table of the K5 pre-registered predictions from out/k5-predictions.json (nominal load = the run's load)."""
import json, sys
d = json.load(open(sys.argv[1]))
f = lambda x, n=2: ('%.*f' % (n, x)) if isinstance(x, (int, float)) else str(x)
print('| point | eval cores/pod | eval ELU | eval p95 s (write->output) | eval GiB/pod | rt cores/pod | rt ELU | frame p95 s | rt GiB/pod | api cores (all) | api MiB (all) | PG pages/s | PG cores | WAL MB/active tenant-day | PG conns |')
print('|' + '---|' * 15)
for r in d:
    n = r['result']['nominal']; R = n['resources']; L = n['latency']
    ev, rt, api, pg = R['evaluator'], R['realtime'], R['api'], R['postgres']
    print('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
        r['name'], f(ev['coresPerPod']), f(ev['elu']), f(L['T1']['evaluatorP95S']), f(ev['memMiBPerPod'] / 1024, 1),
        f(rt['coresPerPod']), f(rt['elu']), f(L['T1']['frameP95S']), f(rt['memMiBPerPod'] / 1024, 1),
        f(api['coresTotal']), f(api['memMiBPerPod'] * api['replicas'], 0), f(pg['pagesPerS'], 0), f(pg['cores']),
        f(pg['walMBPerActiveTenantDay'], 1), f(pg['connections'], 0)))
