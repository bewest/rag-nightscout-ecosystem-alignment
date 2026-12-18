"""Join synthetic document identities to terminal SQL state and assigned viewer slots."""
import argparse
import itertools
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import kube_adapter as k
import accepted_inputs
from latency_oracle import key_ms


# Tenants per readback transaction. The readback used to be one READ ONLY transaction over every tenant (205 s at 3k in
# K4's shake-out); its snapshot held the xmin horizon and inflated the evaluator's min(work_due_at) ~20x for its whole
# duration (DIAG-round4-postfreeze-statements-20261130). Each tenant's row is still built inside one snapshot.
READBACK_TENANTS = 64


def sql_inputs(since, tenants=None, exclude=None):
    """Read new rows on tenant/time ranges (the one schema's lean rows; adapter.STORED). Each run marker and batch
    member survives the read. TENANTS / EXCLUDE: only these tenant ids, or every tenant but these (uuid strings)."""
    def ids(values):
        k.need(all(re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}', v) for v in values), 'TENANT_ID')
        return "'{" + ','.join(values) + "}'::uuid[]"
    where = ('WHERE k.tenant_id = ANY(' + ids(tenants) + ')' if tenants is not None else
             'WHERE NOT (k.tenant_id = ANY(' + ids(exclude) + '))' if exclude is not None else '')
    event_type = ("(SELECT x.value FROM " + k.LABELS + " x WHERE x.label_key=e.event_type AND x.tenant_id=k.tenant_id "
                  "AND x.kind='eventType')")
    parts = []
    # domain: the document's own time as the key (entries date, device status created_at, treatments created_at in ms),
    # the detail (treatments eventType) and its srvModified.
    for domain, key, detail, stamp in (
        ('entries', '(e.date::numeric)::text', "''", 'e.srv_modified'),
        ('devicestatus', 'e.created_at', "''", 'e."srvModified"'),
        ('treatments', 'e.created_ms::text', event_type, 'e.srv_modified'),
    ):
        rows, marker = k.marked_rows(domain)
        _, _, _, column, literal = k.STORED[domain]
        markers = "('@run@','@run@-probe')" if domain == 'entries' else "('@run@')"
        parts.append(f"""SELECT k.tenant_id, '{domain}' AS domain, d.marker,
          json_build_array(d.key,d.detail) AS key, to_jsonb(d.stamp) AS stamp
          FROM {k.KEYS} k
          CROSS JOIN LATERAL (SELECT {marker} AS marker, {key} AS key, {detail} AS detail, {stamp} AS stamp
            FROM {rows} WHERE e.tenant=k.tenant_key AND e.{column} >= {literal(since)}
            AND {marker} IN {markers} OFFSET 0) d {where}""")
    # Profile is a document table keyed by tenant_id; the write clock has one row per provisioned tenant.
    parts.append(f"""SELECT k.tenant_id, 'profile' AS domain, d.doc->>'enteredBy' AS marker,
          json_build_array(d.doc->>'mills','') AS key, d.doc->'srvModified' AS stamp
          FROM {k.SCHEMA}.tenant_write_clock k
          CROSS JOIN LATERAL (SELECT doc FROM {k.SCHEMA}.profile WHERE tenant_id=k.tenant_id
            AND (doc->'startDate') >= to_jsonb('{k._iso_ms(since)}'::text)
            AND doc->>'enteredBy' IN ('@run@') OFFSET 0) d {where}""")
    return ' UNION ALL '.join(parts)


def snapshot(d, out, c, objects, client, run, *, since=None):
    baseline = k.active_baseline(d)
    pod, container = k.selected_pod(c, baseline, 'postgres')
    if since is not None:
        k.devicestatus_sealed(lambda query: k.postgres_read(client, pod, container, query), since)
    name = 'write-baseline.json' if since is None else 'write-readback.jsonl'
    target = out / name
    temp = target.with_suffix('.collecting')
    if since is None:
        queries = [accepted_inputs.writer_queries(c['completion'], run)[0]]
    else:
        # Short transactions: the baseline's tenants in batches, then any other tenant in one last read.
        known = sorted(read(out/'write-baseline.json', {}).get('tenants', {}))
        batches = [dict(tenants=known[i:i+READBACK_TENANTS]) for i in range(0, len(known), READBACK_TENANTS)]
        batches.append(dict(exclude=known) if known else {})
        queries = ['SELECT * FROM (' + accepted_inputs.writer_queries(c['completion'], run, inputs=sql_inputs(since, **batch))[1]
                   .rstrip().removesuffix(';') + ') AS observed;' for batch in batches]
    # Fetch in batches and stream to disk. Only successful psql exits seal
    # the file, including an empty result from a valid source.
    class Rows:
        def run(self, argv, **kwargs):
            with temp.open('ab') as stream:
                result = subprocess.run(argv, **{**kwargs, 'stdout':stream})
            return subprocess.CompletedProcess(argv, result.returncode, stdout=b'', stderr=result.stderr)
    k.need(not temp.exists(), 'WRITE_READBACK_COLLECTING_EXISTS')
    for query in queries:
        k.postgres_read(client, pod, container, query, timeout=k.table_read_seconds(c), rows=Rows())
    temp.replace(target)
    k.write(out/(name+'.receipt.json'), {'run':run, 'pins':c['pins'], 'namespaceUid':baseline['namespace']['uid'],
                                         'sha256':k.digest(target)})


def read(path, default=None):
    if not path.is_file():
        return default
    return json.loads(path.read_bytes())


def lines(path):
    if path.is_file():
        with path.open() as src:
            for line in src:
                yield json.loads(line)


BATCH = 10000


def issued(load, run, db):
    """The driver's and the probe's write records into table w (identity, seq, [outcome, started, responded]).
    Returns the request outcome counts, the probe outcome counts and whether any record lacked its documents."""
    requests = Counter()
    legacy = False
    seq = 0
    batch = []
    def add(identity, record):
        nonlocal seq
        seq += 1
        batch.append((*identity, seq, json.dumps(record)))
        if len(batch) >= BATCH:
            db.executemany('INSERT INTO w VALUES (?,?,?,?,?,?)', batch)
            batch.clear()
    for path in sorted(load.glob('k6-shard-*.log')) or [load/'k6.log']:
        if not path.exists():
            continue
        with path.open() as src:
            for line in src:
                if not re.search(r'm7-(?:input|profile)-(?:accepted|uncertain|refused)', line):
                    continue
                match = re.search(r'\bmsg=("(?:[^"\\]|\\.)*")', line)
                rec = json.loads(json.loads(match[1]) if match else json.loads(line)['msg'])
                k.need(rec['run'] == run, 'IDENTITY_RUN_CHANGED')
                outcome = rec['event'].split('-')[-1]
                at = rec.get('responseAtMs', rec.get('acceptedAtMs'))
                domain = rec['domain']
                requests[outcome] += 1
                if 'documents' not in rec:
                    legacy = True
                for key, detail in rec.get('documents', [[rec['key'], '']]):
                    identity = (rec['tenant'], domain, key_ms(domain, str(key)), detail)
                    add(identity, (outcome, at-rec['requestToAcceptanceMs'], at))
    # The probe's ledger: one attempt and its response per mark (a few per tenant-minute), held here to check the pairs.
    probes = {}
    for rec in lines(load/'probe-writes.jsonl'):
        k.need(rec['run'] == run, 'IDENTITY_RUN_CHANGED')
        key = (rec['tenant'], 'probe', int(rec['key']), '')
        if rec['outcome'] == 'pending':
            k.need(key not in probes, 'DUPLICATE_PROBE_IDENTITY')
        else:
            k.need(probes.get(key) == ('pending',rec['startedAtMs'],None), 'PROBE_RESPONSE_WITHOUT_ATTEMPT')
        probes[key] = (rec['outcome'],rec['startedAtMs'],rec.get('responseAtMs'))
    for key, item in probes.items():
        add(key, item)
    db.executemany('INSERT INTO w VALUES (?,?,?,?,?,?)', batch)
    return requests, Counter(outcome for outcome,_,_ in probes.values()), legacy


def readback(load, run, sink):
    """Each stored input of the end-of-drain readback, judged against the baseline, to sink(identity, (stamp, covered,
    revision)). Returns whether the readback answered (any row)."""
    base = read(load/'write-baseline.json')
    for name in ('write-baseline.json','write-readback.jsonl'):
        path = load/name
        if path.is_file():
            receipt = read(load/(name+'.receipt.json'),{})
            config = read(load.parent/'run.json',{})
            stage = read(load/'before.json',{})
            k.need(receipt.get('run') == run and receipt.get('pins') == config.get('pins') and
                   receipt.get('namespaceUid') == stage.get('namespace',{}).get('uid') and
                   receipt.get('sha256') == k.digest(path), 'WRITE_READBACK_CHANGED')
    complete = False
    for row in lines(load/'write-readback.jsonl'):
        k.need(base and row['identity'] == base['identity'], 'WRITE_DATABASE_CHANGED')
        complete = True
        tenant = row['tenant']
        if tenant is None:
            continue
        floor = base['tenants'].get(tenant)
        for domain, marker, packed, stamp in row['inputs']:
            key, detail = packed
            k.need(marker in (run,run+'-probe') and (marker == run or domain == 'entries'), 'IDENTITY_RUN_CHANGED')
            identity = (tenant, 'probe' if marker != run else domain, key_ms(domain, str(key)), detail)
            covered = 'UNMEASURED'
            if row.get('outputTenant') not in (None, tenant):
                covered = 'FOREIGN_OUTPUT'
            elif floor and str(row['generation']) == floor[0] and row['phase'] == 'active' and type(stamp) is int and int(floor[1]) < stamp <= row['clock'] and row['stateOK']:
                if row['outputAbsent']:
                    covered = 'MISSING'
                elif row['outputOK'] and type(row['completed']) is int and type(row['observed']) is int:
                    # An end-of-drain level that covers the whole observed window
                    # covers every stored input in it, including coalesced writes.
                    # The work ledger is the proof: the completed cycle read up to
                    # `evaluated` (the row's checkpoint) and completed every observed
                    # version. The body's inputCheckpoint may be older: core keeps an
                    # unchanged body (same computed results, so the same digest)
                    # while it advances the clock (typed-checkpoint.js complete(),
                    # contract C2(2)), e.g. after a note treatment.
                    if int(row['inputCheckpoint']) <= row['evaluated'] and stamp <= row['evaluated'] and stamp <= row['observed'] == row['completed']:
                        covered = 'COVERED'
                    elif row['evaluated'] < stamp:
                        covered = 'MISSING'
            sink(identity, (stamp, covered, row['revision']))
    return complete


def access_layers(packet):
    access = read(packet/'access.json') or read(packet/'access-failure.json') or {}
    def layer(row):
        if row.get('responseLayer'):
            return row['responseLayer']
        if row['case'] == 'cross-token-socket':
            if row.get('connected'):
                return 'application-authorize-reply' if row.get('authorizeReply') else 'socket-observation'
            if row.get('engineOpened') is False and (row.get('firstError') or {}).get('status'):
                return 'http-before-engine-open'
        if row['case'] == 'own-token-exchange' and row.get('status') == 200:
            return 'application-exchange'
        return 'http-response-origin-unverified' if row.get('status') else 'unobserved'
    return {'verdict':access.get('verdict','UNMEASURED'), 'records':[
        {'case':r['case'],'tenantIndex':r['tenantIndex'],'layer':layer(r),'status':r.get('status',(r.get('firstError') or {}).get('status'))}
        for r in access.get('records',[])]}


def frames(load, run, db):
    """Viewer bindings, and every key a bound viewer slot received into table v (identity, slot). The join keeps a
    slot only for an identity with exactly one write record: unique run-marked identities do not need cross-Pod
    wall-clock ordering."""
    probe = read(load/'probe.json', {})
    bindings = defaultdict(set)
    slots = set()
    for binding in probe.get('viewerBindings', []):
        slot = binding['socket']
        k.need(slot not in slots, 'DUPLICATE_VIEWER_SLOT')
        slots.add(slot)
        bindings[binding['tenant']].add(slot)
    planned = read(load.parent/'run.json',{}).get('workload',{}).get('logicalPollingClients')
    available = ('viewerBindings' in probe and len(slots) == planned and
                 slots == set(range(len(slots))) and (load/'viewer-frames.jsonl').is_file())
    last_frame = {}
    batch = []
    for row in lines(load/'viewer-frames.jsonl'):
        k.need(row['run'] == run and row['version'] == 2, 'IDENTITY_FRAME_RUN_CHANGED')
        slot, tenant, at = row['socket'], row['tenant'], row['atMs']
        if 'viewerBindings' not in probe:
            continue
        k.need(slot in bindings[tenant], 'IDENTITY_VIEWER_BINDING_CHANGED')
        last_frame[slot] = max(last_frame.get(slot,at), at)
        keys = [(kind, key, '') for kind, values in row['keys'].items() for key in values]
        keys.extend((kind, key, detail) for kind, values in row.get('documents',{}).items() for key,detail in values)
        batch.extend((tenant, kind, key, detail, slot) for kind, key, detail in keys)
        if len(batch) >= BATCH:
            db.executemany('INSERT INTO v VALUES (?,?,?,?,?)', batch)
            batch.clear()
    db.executemany('INSERT INTO v VALUES (?,?,?,?,?)', batch)
    return bindings, available, last_frame


def count(metrics, name):
    row = metrics.get(name,{})
    return row.get('values',row).get('count')


WRITES = 'SELECT rec FROM w WHERE t=? AND d=? AND k=? AND det IS ? ORDER BY seq'
STORED = 'SELECT res FROM r WHERE t=? AND d=? AND k=? AND det IS ? ORDER BY seq'
RECEIVED = 'SELECT DISTINCT slot FROM v WHERE t=? AND d=? AND k=? AND det IS ? ORDER BY slot'


def score(load, rows_path=None):
    """The end-of-drain write outcome per identity. Writes, stored rows and received frames go to a scratch SQLite
    file (spill.py) and are joined there in identity order, so memory does not grow with the run's length."""
    import spill
    run = (load/'runid').read_text().strip()
    with spill.scratch('write-outcomes-') as db:
        db.execute('CREATE TABLE w(t, d, k, det, seq, rec)')
        db.execute('CREATE TABLE r(t, d, k, det, seq, res)')
        db.execute('CREATE TABLE v(t, d, k, det, slot)')
        ordinary, probes, legacy = issued(load, run, db)
        pending, seq = [], itertools.count(1)
        def stored(identity, result):
            pending.append((*identity, next(seq), json.dumps(result)))
            if len(pending) >= BATCH:
                db.executemany('INSERT INTO r VALUES (?,?,?,?,?,?)', pending)
                pending.clear()
        observed = readback(load, run, stored)
        db.executemany('INSERT INTO r VALUES (?,?,?,?,?,?)', pending)
        assigned, view_observed, last_frame = frames(load, run, db)
        for table in 'wrv':
            db.execute('CREATE INDEX %s_identity ON %s(t, d, k, det)' % (table, table))
        any_write = db.execute('SELECT 1 FROM w LIMIT 1').fetchone() is not None
        metrics = read(load/'k6-summary.json',{}).get('metrics',{})
        probe_log = read(load/'probe-accounting.json',{})
        probe_expected = Counter()
        for row in probe_log.get('byTenant',{}).values():
            probe_expected.update({k:row.get(k,0) for k in ('accepted','uncertain','refused','pending')})
        expected = {outcome:count(metrics, name) for outcome, name in [
            ('accepted','writes_ok'),('uncertain','writes_uncertain'),('refused','writes_refused')]}
        # A partially retained summary can omit a global counter. The native
        # driver emits the same outcome once on exactly one of these three shapes.
        for outcome, value in expected.items():
            if value is None:
                parts = [count(metrics, f'm7_http_write_outcome{{http_shape:{shape},outcome:{outcome}}}')
                         for shape in ('w_sgv','w_devicestatus','w_treatments_v3')]
                if all(type(n) is int for n in parts):
                    expected[outcome] = sum(parts)
        expected_documents = {s:count(metrics,'writes_'+ ('ok' if s=='accepted' else s)+'_documents') for s in ('accepted','uncertain')}
        issues = set()
        if not metrics or any(n is None or ordinary[s] != n for s,n in expected.items()):
            issues.add('ordinary-response-identities-incomplete')
        if not probe_log or not probe_log.get('admissionsClosed') or probes != probe_expected:
            issues.add('probe-response-identities-incomplete')
        if legacy:
            issues.add('legacy-first-document-per-request')
        if not observed:
            issues.add('no-storage-identity-readback')
        if not view_observed:
            issues.add('viewer-binding-or-frame-ledger-missing')
        window = read(load/'window.json',{})
        # The in-cluster writer may have a clock offset from the viewer. Its
        # termination was observed by this controller after every HTTP response.
        native = window.get('driverTransport') == 'in-cluster-k6-service'
        native_ended = window.get('loadProcessEndedAt')
        totals = {stage:Counter() for stage in ('response','storage','durable','viewer','slots')}
        ordinary_docs = Counter()
        violated = set()
        censored = {'rows': 0, 'slots': set()}
        def emit(stream):
            for ident in db.execute('SELECT t, d, k, det FROM w UNION SELECT t, d, k, det FROM r ORDER BY 1, 2, 3, 4'):
                tenant, domain, key, detail = ident
                records = [json.loads(rec) for rec, in db.execute(WRITES, ident)]
                results = [tuple(json.loads(res)) for res, in db.execute(STORED, ident)]
                if len(records) > 1:
                    issues.add('ambiguous-issued-identity')
                if len(results) > 1:
                    violated.add('duplicate-stored-identity')
                outcome, _, responded = records[0] if len(records)==1 else ('AMBIGUOUS' if records else 'UNATTRIBUTED',None,None)
                status = 'PRESENT' if len(results)==1 else 'DUPLICATE' if results else 'ABSENT' if observed else 'UNMEASURED'
                durable = results[0][1] if len(results)==1 else 'UNMEASURED'
                if domain != 'probe':
                    ordinary_docs.update(s for s,_,_ in records)
                if outcome == 'UNATTRIBUTED' and results:
                    issues.add('storage-row-without-writer-identity')
                if outcome == 'accepted' and status == 'ABSENT':
                    violated.add('acknowledged-document-absent')
                if outcome == 'refused' and results:
                    violated.add('refused-document-stored')
                if outcome in ('uncertain','pending') and not observed:
                    issues.add('uncertain-storage-unobserved')
                if durable in ('FOREIGN_OUTPUT','MISSING'):
                    violated.add(durable.lower())
                owes = outcome=='accepted' or bool(results)
                if owes and durable == 'UNMEASURED':
                    issues.add('durable-coverage-unmeasured')
                slots = assigned.get(tenant,set())
                delivered = {slot for slot, in db.execute(RECEIVED, ident)} if len(records) == 1 else set()
                if not owes:
                    viewer = 'NO_CONFIRMED_WRITE' if status != 'UNMEASURED' else 'UNMEASURED'
                elif not view_observed:
                    viewer = 'UNMEASURED'
                elif not slots:
                    viewer = 'UNVIEWED'
                elif slots == delivered:
                    viewer = 'DELIVERED'
                else:
                    # Missing rows on a slot whose observation ended early remain
                    # censored. Do not turn a truncated ledger into a lost frame.
                    missed = slots-delivered
                    lower_bound = responded if domain == 'probe' or not native else (int(native_ended*1000) if native_ended else None)
                    if lower_bound is not None and any(last_frame.get(slot,0) >= lower_bound+120000 for slot in missed):
                        viewer = 'MISSING'
                        violated.add('expected-viewer-delivery-missing')
                    elif delivered:
                        # Another viewer of the tenant received the write, so its delivery is measured; only these slots'
                        # observation ended (a socket that stopped reconnecting). Reported (viewerCensored), not an unknown.
                        viewer = 'CENSORED'
                        censored['rows'] += 1
                        censored['slots'].update(missed)
                    else:
                        viewer = 'CENSORED'
                        issues.add('viewer-observation-censored')
                for stage,value in [('response',outcome),('storage',status),('durable',durable),('viewer',viewer)]:
                    totals[stage][value] += 1
                if owes and view_observed:
                    totals['slots'].update(expected=len(slots),delivered=len(delivered))
                if stream is not None:
                    stream.write(json.dumps([*ident,outcome,status,results[0] if len(results)==1 else None,
                        viewer,sorted(slots),sorted(delivered)],separators=(',',':'))+'\n')
        if rows_path:
            with rows_path.open('w') as stream:
                emit(stream)
        else:
            emit(None)
        if any(n is not None and n != ordinary_docs[s] for s,n in expected_documents.items()):
            issues.add('ordinary-document-identities-incomplete')
        verdict = 'FAIL' if violated else 'UNMEASURED' if issues or not any_write else 'PASS'
        aggregate = read(load/'stored-counts.json')
        by_domain = Counter()
        for row in (aggregate or {}).values():
            by_domain.update(row)
        return {'version':1,'runId':run,'verdict':verdict,'storageCountsByDomain':dict(by_domain) if aggregate is not None else None,'failures':sorted(violated),'unknowns':sorted(issues),
                'documentCounts':totals,
                'viewerCensored':{'deliveredElsewhere':censored['rows'],'slots':sorted(censored['slots'])},'ordinaryRequests':{'recorded':ordinary,'reported':expected},
                'ordinaryDocuments':{'recorded':ordinary_docs,'reported':expected_documents},
                'probeRequests':{'recorded':probes,'reported':probe_expected},
                'access':access_layers(load.parent)}


def readback_resolution(out):
    """What the in-cluster readback says about the run's uncertain writes, read from <out>/write-outcomes.jsonl.
    None when the ledger is absent. A write is resolved when its stored identity was observed (PRESENT or ABSENT);
    `unresolved` counts uncertain or pending rows the readback could not resolve (UNMEASURED, ambiguous or unattributed)
    and `acceptedAbsent` acknowledged writes missing from storage. `uncertainPresent` and `uncertain` split by ordinary/probe."""
    path = Path(out) / 'write-outcomes.jsonl'
    if not path.is_file():
        return None
    r = {'unresolved': 0, 'acceptedAbsent': 0, 'uncertain': {'ordinary': 0, 'probe': 0}, 'uncertainPresent': {'ordinary': 0, 'probe': 0}}
    for row in lines(path):
        domain, outcome, status = row[1], row[4], row[5]
        side = 'probe' if domain == 'probe' else 'ordinary'
        if outcome == 'accepted' and status in ('ABSENT', 'DUPLICATE'):
            r['acceptedAbsent'] += 1
        if outcome in ('uncertain', 'pending'):
            r['uncertain'][side] += 1
            if status == 'PRESENT':
                r['uncertainPresent'][side] += 1
            elif status != 'ABSENT':
                r['unresolved'] += 1
        elif outcome in ('AMBIGUOUS', 'UNATTRIBUTED'):
            r['unresolved'] += 1
    return r


def attach_access(result, packet):
    """Use the last measured access check; preserve each independent load outcome."""
    authority = access_layers(packet)
    result['authority'] = authority
    result.setdefault('loadVerdict', result.get('verdict','UNMEASURED'))
    if 'FAIL' in (result['loadVerdict'], authority['verdict']):
        result['verdict'] = 'FAIL'
    elif authority['verdict'] != 'PASS':
        result['verdict'] = 'UNMEASURED'
    else:
        result['verdict'] = result['loadVerdict']


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('load',type=Path)
    p.add_argument('--rows',type=Path)
    a = p.parse_args()
    print(json.dumps(score(a.load,a.rows),indent=2))
