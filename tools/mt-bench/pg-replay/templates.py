#!/usr/bin/env python3
"""Build replay templates from a real-roles capture (capture.cjs JSON lines) and fit their rates to a measured run.

  templates.py --capture <dir> --roster <tenants.json> --keys <keys.tsv> --target <run statements.jsonl>
               --pieces <start,end>[;<start,end>...] --tenants 3000 --out templates.json [--report fit.json]

1. Units: each client's statements in order; BEGIN ... COMMIT/ROLLBACK is one transaction, any other statement alone is
   one unit. The unit's tenant is the roster UUID found in its parameters or text (none: a global unit).
2. Kinds: units with the same login and the same statement texts (tenant UUIDs in text masked). Up to 60 samples per kind,
   spread over source tenants; each sample keeps its parameters, first result rows and capture time.
3. Parameter typing per kind and position, from every sample: 'tenant' (always the unit's tenant id), 'key' (always the
   unit tenant's storage key), 'bind' (always equal to a cell of an earlier statement's first row in the same unit:
   optimistic guards), 'timeMs'/'timeS' (a number or decimal text inside the capture window); everything else is replayed
   from the sample, with tenant ids replaced, embedded ISO times moved and, in INSERT statements, identifiers made fresh.
4. Rates: run-d per-statement calls/s over the steady pieces (pg_stat_statements deltas, role and normalized text) are
   the targets; the kinds' per-second rates solve a weighted non-negative least squares over statement classes
   (role + normalized text prefix), so counts per class and transaction shape follow the measured run. A class of the
   run that no kind covers is reported as uncovered (calls/s and exec ms/s), never invented.
"""
import argparse
import collections
import glob
import json
import re
import statistics
import sys

import numpy as np
from scipy.optimize import nnls

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from report import klass  # noqa: E402  the design note's replay classes
CONNECTIONS_PER_1K = 62.0  # run d: 185 client backends mean at 3,000 provisioned (read-derived, linear)

UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', re.I)
TXN_BEGIN = re.compile(r'^\s*(BEGIN|START TRANSACTION)\b', re.I)
TXN_END = re.compile(r'^\s*(COMMIT|ROLLBACK|END)\b', re.I)
SAMPLES = 60


def norm(text, cut=None):
    """Normalized text for matching a capture statement to a pg_stat_statements row: constants and parameters as '?'."""
    t = re.sub(r"'(?:[^']|'')*'", '?', text)
    t = re.sub(r'\$\d+', '?', t)
    t = re.sub(r'\b\d+(?:\.\d+)?\b', '?', t)
    t = re.sub(r'\b(?:true|false|null)\b', '?', t, flags=re.I)  # pg_stat_statements jumbles these as constants too
    t = re.sub(r'\s+', ' ', t).strip().lower()
    return t[:cut] if cut else t


def load_capture(path, since_ms=0, rename=()):
    rows = []
    for f in sorted(glob.glob(path + '/capture-*.jsonl')):
        with open(f) as stream:
            for line in stream:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue  # a line cut by the container stop
                if r['t0'] // 1000 >= since_ms:
                    for old, new in rename:  # the capture stack's schema names that differ from the target's
                        if r.get('text') and old in r['text']:
                            r['text'] = r['text'].replace(old, new)
                    rows.append(r)
    return rows


def parts(text):
    """The statements of one simple-protocol query string (node-postgres sends 'BEGIN ...;WITH ...;COMMIT' as one query
    when it has no parameters; pg_stat_statements counts each part). Splits on ';' outside quotes and comments."""
    out, cur, i, n = [], [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch in "'\"":
            j = i + 1
            while j < n:
                if text[j] == ch:
                    if j + 1 < n and text[j + 1] == ch:
                        j += 2
                        continue
                    break
                j += 1
            cur.append(text[i:j + 1]); i = j + 1; continue
        if ch == '$':
            m = re.match(r'\$[A-Za-z_]*\$', text[i:])
            if m:
                end = text.find(m.group(0), i + len(m.group(0)))
                end = n if end < 0 else end + len(m.group(0))
                cur.append(text[i:end]); i = end; continue
        if text.startswith('--', i):
            j = text.find('\n', i); j = n if j < 0 else j
            cur.append(text[i:j]); i = j; continue
        if text.startswith('/*', i):
            j = text.find('*/', i + 2); j = n if j < 0 else j + 2
            cur.append(text[i:j]); i = j; continue
        if ch == ';':
            out.append(''.join(cur)); cur = []; i += 1; continue
        cur.append(ch); i += 1
    out.append(''.join(cur))
    return [x.strip() for x in out if x.strip()]


def units(rows):
    by_client = collections.defaultdict(list)
    for r in rows:
        by_client[(r['role'], r['proc'], r['client'])].append(r)
    for key, seq in by_client.items():
        seq.sort(key=lambda r: r['t0'])
        cur = None
        for r in seq:
            if r.get('error'):
                cur = None  # a failed statement ends the unit; the unit is dropped
                continue
            ps = parts(r['text']) if r['text'] else ['']
            if TXN_BEGIN.match(ps[0]):
                if len(ps) > 1 and TXN_END.match(ps[-1]):
                    cur = None
                    yield [r]  # the whole transaction in one query string
                else:
                    cur = [r]
                continue
            if cur is not None:
                cur.append(r)
                if TXN_END.match(ps[-1]):
                    yield cur
                    cur = None
                continue
            yield [r]


LABEL_COLUMNS = {'device': 'device', 'type': 'type', 'direction': 'direction', 'entered_by': 'enteredBy',
                 'event_type': 'eventType'}


def mark_labels(value, label_of, label_list, label_index):
    """Lean rows carry per-installation label ids (storage_labels.label_key) in their JSON; the capture database's ids
    mean nothing in the fixture. Each id becomes the marker "@@label:<n>@@" (n indexes templates.labels, [kind, value]);
    the driver puts in the id the replayed unit's own intern_storage_label statement returned for that kind and value."""
    raw = value['json'] if isinstance(value, dict) and 'json' in value else value
    if not isinstance(raw, str) or '[' not in raw[:2]:
        return value
    try:
        doc = json.loads(raw)
    except ValueError:
        return value
    if not isinstance(doc, list) or not any(isinstance(o, dict) for o in doc):
        return value
    changed = False
    for o in doc:
        if not isinstance(o, dict):
            continue
        for col, kind in LABEL_COLUMNS.items():
            v = o.get(col)
            if isinstance(v, int) and v in label_of and label_of[v][0] == kind:
                key = label_of[v]
                if key not in label_index:
                    label_index[key] = len(label_list)
                    label_list.append(list(key))
                o[col] = '@@label:%d@@' % label_index[key]
                changed = True
    if not changed:
        return value
    text = json.dumps(doc, separators=(',', ':'))
    return {**value, 'json': text} if isinstance(value, dict) else text


def flat_strings(value):
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        for k in ('json', 'text', 'date', 'bigint'):
            if k in value:
                return [value[k]]
    return [str(value)] if not isinstance(value, dict) else []


def scalar(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and re.fullmatch(r'-?\d{1,19}', value):
        return int(value)
    if isinstance(value, dict) and 'bigint' in value:
        return int(value['bigint'])
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--capture', required=True)
    ap.add_argument('--roster', required=True, help='JSON list of {id, cls} for the capture tenants')
    ap.add_argument('--keys', required=True, help='TSV tenant_id<TAB>tenant_key of the capture database')
    ap.add_argument('--target', required=True, help='run statements.jsonl (pg_stat_statements snapshots)')
    ap.add_argument('--pieces', required=True)
    ap.add_argument('--tenants', type=int, required=True, help='provisioned tenants of the target run')
    ap.add_argument('--exclude-roles', default='postgres', help='logins never replayed (the observer)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--report')
    ap.add_argument('--since-ms', type=int, default=0, help='capture rows before this epoch ms are ignored (seeding)')
    ap.add_argument('--labels', help='TSV label_key<TAB>kind<TAB>value of the capture database (storage_labels): lean '
                    'row label ids in replayed JSON become markers the driver resolves from the unit\'s own interning')
    ap.add_argument('--rename', default='nsdemo_storage_keys=nsdemo_storagekeys',
                    help='old=new[,old=new]: schema names of the capture stack renamed to the target layout')
    a = ap.parse_args()

    roster = {t['id'].lower(): t for t in json.load(open(a.roster))}
    keys = {}
    for line in open(a.keys):
        p = line.split()
        if len(p) == 2:
            keys[p[0].lower()] = int(p[1])
    label_of = {}
    if a.labels:
        for line in open(a.labels):
            p = line.rstrip('\n').split('\t')
            if len(p) == 3 and p[0].isdigit():
                label_of[int(p[0])] = (p[1], p[2])
    label_list, label_index = [], {}
    rows = load_capture(a.capture, a.since_ms, [tuple(x.split('=', 1)) for x in a.rename.split(',') if x])
    lo = min(r['t0'] for r in rows) // 1000 - 3 * 86400000 * 400  # history reaches back up to the deep slice's year
    hi = max(r['t0'] for r in rows) // 1000 + 86400000
    cap_lo = min(r['t0'] for r in rows) // 1000
    cap_hi = max(r['t0'] for r in rows) // 1000
    excluded = set(a.exclude_roles.split(','))

    kinds = {}
    for u in units(rows):
        login = u[0]['user']
        if not login or login in excluded:
            continue
        found = set()
        for r in u:
            found.update(m.lower() for m in UUID.findall(r['text']))
            for p in r['params']:
                for s in flat_strings(p):
                    found.update(m.lower() for m in UUID.findall(s))
        tenants = [t for t in found if t in roster]
        # A unit naming several tenants (a sweep over a tenant list) is replayed as captured, a global unit; its
        # tenants are the capture stack's first ordinals, which the fixture shares (same roster seed).
        tenant = tenants[0] if len(tenants) == 1 else None
        texts = tuple(UUID.sub('<uuid>', r['text']) if tenant and tenant in r['text'].lower() else r['text'] for r in u)
        sig = (login, texts)
        k = kinds.setdefault(sig, {'login': login, 'texts': texts, 'units': [], 'tenants': collections.Counter()})
        k['tenants'][tenant] += 1
        k['units'].append((tenant, u))

    out_kinds = []
    for n, ((login, texts), k) in enumerate(sorted(kinds.items(), key=lambda kv: -len(kv[1]['units']))):
        all_units = k['units']
        # samples spread over source tenants
        by_tenant = collections.defaultdict(list)
        for tenant, u in all_units:
            by_tenant[tenant].append(u)
        picked = []
        while len(picked) < SAMPLES and any(by_tenant.values()):
            for tenant in list(by_tenant):
                if by_tenant[tenant]:
                    picked.append((tenant, by_tenant[tenant].pop(len(by_tenant[tenant]) // 2)))
                    if len(picked) >= SAMPLES:
                        break
        statements = []
        for i, text in enumerate(texts):
            nparams = max(len(u[i]['params']) for _, u in picked)
            specs = []
            for j in range(nparams):
                vals = [(tenant, u, u[i]['params'][j] if j < len(u[i]['params']) else None) for tenant, u in picked]
                spec = {'t': 'sample'}
                if all(tenant and isinstance(v, str) and v.lower() == tenant for tenant, _, v in vals):
                    spec = {'t': 'tenant'}
                elif all(tenant and scalar(v) is not None and keys.get(tenant) == scalar(v) for tenant, _, v in vals) \
                        and len({scalar(v) for _, _, v in vals}) > 1:
                    spec = {'t': 'key'}
                else:
                    bind = None
                    for s in range(i):
                        cols = None
                        for tenant, u, v in vals:
                            first = u[s].get('first') or {}
                            sv = None if v is None else (v if isinstance(v, str) else (str(v) if not isinstance(v, dict) else None))
                            match = {c for c, cv in first.items() if isinstance(cv, str) and sv is not None and cv == sv}
                            cols = match if cols is None else cols & match
                            if not cols:
                                break
                        if cols:
                            bind = {'t': 'bind', 's': s, 'col': sorted(cols)[0]}
                    if bind and any(v is not None and len(str(v)) > 1 for _, _, v in vals):
                        spec = bind
                    else:
                        nums = [scalar(v) for _, _, v in vals]
                        if nums and all(x is not None for x in nums):
                            if all(cap_lo - 400 * 86400000 <= x <= cap_hi + 86400000 for x in nums):
                                spec = {'t': 'timeMs'}
                            elif all(cap_lo // 1000 - 400 * 86400 <= x <= cap_hi // 1000 + 86400 for x in nums):
                                spec = {'t': 'timeS'}
                specs.append(spec)
            gaps = [max(0, u[i]['t0'] - u[i - 1]['t1']) for _, u in picked] if i else [0]
            fresh = bool(re.match(r'^\s*(INSERT|WITH\b[\s\S]*\bINSERT\b)', text, re.I))
            statements.append({'text': text, 'params': specs, 'gapUs': int(statistics.median(gaps)), 'fresh': fresh,
                               'norm': norm(text)})
        samples = []
        for tenant, u in picked:
            params = [r['params'] for r in u]
            if label_of:
                params = [[mark_labels(v, label_of, label_list, label_index) for v in ps] for ps in params]
            samples.append({'tenant': {'id': tenant, 'cls': roster[tenant].get('cls', 'looping')} if tenant else None,
                            't0Ms': u[0]['t0'] // 1000, 'params': params})
        flat = [x for t in texts for x in (parts(t) or [t])]
        # the kind's class: its heaviest statement's group (write, then data or window read, then the rest)
        groups = [klass(login, t) for t in flat]
        rank = lambda g: 0 if 'write' in g else 1 if ('data read' in g or 'window read' in g) else 2 if 'transaction control' not in g else 3
        kind_cls = min(groups, key=rank)
        out_kinds.append({'id': 'k%03d' % n, 'login': login, 'cls': kind_cls, 'units': len(all_units),
                          'sourceTenants': len([t for t in k['tenants'] if t]), 'statements': statements, 'samples': samples,
                          'captureMs': [statistics.median([(u[-1]['t1'] - u[0]['t0']) / 1000 for _, u in picked])]})

    # ---- targets from the measured run
    snaps = [json.loads(l) for l in open(a.target)]
    pieces = [tuple(map(float, p.split(','))) for p in a.pieces.split(';')]
    target = collections.defaultdict(lambda: collections.defaultdict(float))
    seconds = 0.0
    for p0, p1 in pieces:
        s0 = next(s for s in snaps if s['at'] >= p0)
        s1 = [s for s in snaps if s['at'] <= p1][-1]
        seconds += s1['at'] - s0['at']
        r0 = {(r['queryid'], r['role']): r for r in s0['rows']}
        for r in s1['rows']:
            p = r0.get((r['queryid'], r['role']))
            if not p:
                continue
            key = (r['role'], norm(r['query'], 160))
            for f in ('calls', 'execMs', 'hit', 'read', 'rows', 'walBytes'):
                target[key][f] += float(r[f]) - float(p[f])
    for key in target:
        for f in target[key]:
            target[key][f] /= seconds

    # ---- classes: (role, normalized prefix); the capture statement joins the class whose prefix it starts with
    classes = sorted(k for k in target if k[0] not in excluded)
    index = {c: i for i, c in enumerate(classes)}
    by_role = collections.defaultdict(list)
    for c in classes:
        by_role[c[0]].append(c)

    def class_of(login, text):
        t = norm(text)
        best = None
        for c in by_role.get(login, []):
            if t.startswith(c[1]) or c[1].startswith(t[:len(c[1])]) and len(t) >= len(c[1]):
                if best is None or len(c[1]) > len(best[1]):
                    best = c
        return best

    A = np.zeros((len(classes), len(out_kinds)))
    unmatched_capture = collections.Counter()
    for j, k in enumerate(out_kinds):
        for st in k['statements']:
            st['classes'] = []
            for part in parts(st['text']) or [st['text']]:
                c = class_of(k['login'], part)
                st['classes'].append(None if c is None else '%s|%s' % c)
                if c is None:
                    unmatched_capture[(k['login'], norm(part)[:100])] += 1
                else:
                    A[index[c], j] += 1
    b = np.array([target[c]['calls'] for c in classes])
    w = 1.0 / np.sqrt(b + 1.0)
    rates, _ = nnls(A * w[:, None], b * w, maxiter=50 * A.shape[1])
    fitted = A @ rates
    for j, k in enumerate(out_kinds):
        k['ratePerTenantPerS'] = float(rates[j]) / a.tenants
        k['ratePer3kPerS'] = float(rates[j])
    kept = [k for k in out_kinds if k['ratePerTenantPerS'] > 0]
    logins = collections.Counter()
    occupancy = collections.Counter()  # connections busy per 1,000 tenants (rate x captured unit duration)
    for k in kept:
        logins[k['login']] += k['ratePer3kPerS'] * sum(len(parts(st['text']) or [1]) for st in k['statements'])
        occupancy[k['login']] += k['ratePerTenantPerS'] * 1000 * k['captureMs'][0] / 1000
    total = sum(logins.values()) or 1.0

    report = {'seconds': seconds, 'pieces': pieces, 'captureUnits': sum(k['units'] for k in out_kinds),
              'kindsBuilt': len(out_kinds), 'kindsKept': len(kept), 'classes': []}
    covered_calls = covered_exec = all_calls = all_exec = 0.0
    for i, c in enumerate(classes):
        t = target[c]
        row = {'role': c[0], 'text': c[1][:120], 'targetCallsPerS': t['calls'], 'fittedCallsPerS': float(fitted[i]),
               'execMsPerS': t['execMs'], 'msPerCall': t['execMs'] / t['calls'] if t['calls'] else None,
               'blocksPerCall': (t['hit'] + t['read']) / t['calls'] if t['calls'] else None,
               'walBytesPerCall': t['walBytes'] / t['calls'] if t['calls'] else None, 'covered': bool(A[i].sum())}
        report['classes'].append(row)
        all_calls += t['calls']
        all_exec += t['execMs']
        if row['covered']:
            covered_calls += t['calls']
            covered_exec += t['execMs']
    report['coverage'] = {'callsShare': covered_calls / all_calls if all_calls else None,
                          'execShare': covered_exec / all_exec if all_exec else None,
                          'targetCallsPerS': all_calls, 'fittedCallsPerS': float(fitted.sum())}
    report['unmatchedCapture'] = [{'login': l, 'text': t, 'n': n} for (l, t), n in unmatched_capture.most_common(40)]
    templates = {'version': 1, 'labels': label_list, 'window': {'loMs': lo, 'hiMs': hi}, 'targetTenants': a.tenants,
                 'logins': {l: {'share': v / total, 'occupancyPer1k': occupancy[l],
                                 'poolPer1k': max(1.0, CONNECTIONS_PER_1K * v / total, 2 * occupancy[l])} for l, v in logins.items()},
                 'kinds': kept}
    json.dump(templates, open(a.out, 'w'))
    if a.report:
        json.dump(report, open(a.report, 'w'), indent=1)
    print(json.dumps({k: report[k] for k in ('captureUnits', 'kindsBuilt', 'kindsKept', 'coverage')}))


if __name__ == '__main__':
    main()
