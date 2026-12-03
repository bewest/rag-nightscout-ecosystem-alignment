"""gen.py <n> <anchorUnixMs> <deepTenants> <deepDays>: one JSON line per tenant ordinal {i, role, kind, requests} from
the capacity fixture's generator (synthetic-history-looping-2d-v2, the round-6 spec; the deep slice is the first
<deepTenants> ordinals at <deepDays>). Synthetic data only. (From RT-PRIME-PROFILE's lab gen.py.)"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'm7-joined'))
import looping_history_v2 as h
n, anchor, deep, days = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
spec = h.default_spec(anchor, phaseSpreadMs=299000, deepHistoryTenants=deep, deepHistoryDays=days)
h.validate(spec)
make = h.tenant_factory(spec, n)
for i in range(n):
    t = make(i)
    sys.stdout.write(json.dumps({'i': i, 'role': t.role, 'kind': getattr(t, 'kind', None),
                                 'requests': [[r, d] for r, d in h.seed_requests(t)]}, separators=(',', ':')) + '\n')
    sys.stdout.flush()
