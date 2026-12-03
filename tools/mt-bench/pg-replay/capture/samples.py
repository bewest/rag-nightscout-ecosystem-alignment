"""samples.py <gen.jsonl> <samples.json> <roster.json> <tenants.json>: per tenant the newest generated document of
entries, devicestatus and treatments (the capture writer re-stamps them), and the capture roster {id, cls} (deep,
looping or cgm-only) in ordinal order. Synthetic only."""
import json, sys
gen, out, roster_out, tenants = sys.argv[1:5]
ids = [t['id'] for t in json.load(open(tenants))['tenants']]
samples, roster = [], []
for line in open(gen):
    d = json.loads(line)
    s = {}
    for route, docs in d['requests']:
        k = route.rsplit('/', 1)[-1]
        if k in ('entries', 'devicestatus', 'treatments') and docs:
            key = 'date' if k == 'entries' else 'created_at'
            s[k] = max(docs, key=lambda x: x.get(key) or 0)
    samples.append(s)
    roster.append({'id': ids[d['i']], 'cls': d['role'] if d['role'] in ('deep', 'cgm-only') else 'looping', 'i': d['i']})
json.dump(samples, open(out, 'w'))
json.dump(roster, open(roster_out, 'w'))
