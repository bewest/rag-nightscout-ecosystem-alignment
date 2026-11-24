"""Extend a disposable looping-v2 parent with its next real clinical cycles.

The parent shape, treatment identities and profiles remain intact. A child has
its own catalog key, stored logical digest and observed half-window coverage.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import threading
import time
from urllib.parse import urlsplit
from uuid import UUID

import edge_base
import looping_history as v1
import looping_history_v2 as v2
import populated_history as h

HOUR = 3600_000
DOMAINS = ('entries', 'devicestatus', 'treatments')


def parent_spec(spec):
    parent = dict(spec)
    parent['anchorUnixMs'] = parent.pop('continuation')['parentAnchorUnixMs']
    return parent


def validate(spec):
    lineage = spec.get('continuation')
    h.require(isinstance(lineage, dict) and set(lineage) == {
        'parentAnchorUnixMs', 'parentCatalogDigest', 'parentLogicalSha256'}, 'CONTINUATION_LINEAGE')
    parent = parent_spec(spec)
    v2.validate(parent)
    h.require(isinstance(lineage['parentCatalogDigest'], str) and re.fullmatch('[0-9a-f]{16}', lineage['parentCatalogDigest'])
              and isinstance(lineage['parentLogicalSha256'], str)
              and re.fullmatch('[0-9a-f]{64}', lineage['parentLogicalSha256']), 'CONTINUATION_LINEAGE')
    h.require(type(spec['anchorUnixMs']) is int and spec['anchorUnixMs'] % v2.STEP_MS == 0
              and 0 < spec['anchorUnixMs'] - parent['anchorUnixMs'] <= v2.DAY_MS
              and parent.get('historyDays', v2.DAYS) < v2.MAX_HISTORY_DAYS
              and parent['deepHistoryDays'] < v2.MAX_DEEP_DAYS and not parent.get('unseededTailTenants'),
              'CONTINUATION_WINDOW')


def derive(parent, parent_catalog_digest, parent_logical_sha256, hours):
    h.require(isinstance(parent, dict) and 'continuation' not in parent and type(hours) is int,
              'CONTINUATION_LINEAGE')
    spec = dict(parent, anchorUnixMs=parent['anchorUnixMs'] + hours * HOUR,
                continuation=dict(parentAnchorUnixMs=parent['anchorUnixMs'], parentCatalogDigest=parent_catalog_digest,
                                  parentLogicalSha256=parent_logical_sha256))
    validate(spec)
    return spec


def extended_spec(spec):
    parent = parent_spec(spec)
    # Holding the first cycle fixed also preserves indices in treatment identifiers.
    return dict(parent, anchorUnixMs=parent['anchorUnixMs'] + v2.DAY_MS,
                historyDays=parent.get('historyDays', v2.DAYS) + 1, deepHistoryDays=parent['deepHistoryDays'] + 1)


def documents(tenant, cycles):
    first = tenant.n - v2.CYCLES_PER_DAY
    last = first + cycles - 1
    end = tenant.stamp(last)
    selected = range(first, last + 1)
    entries = v2.entries(tenant, selected)
    statuses = []
    for cycle, offset, which in tenant.ds_stamps(selected):
        stamp = tenant.stamp(cycle) + offset
        if stamp <= end:
            statuses.append(v2.STATUS[tenant.kind](tenant, cycle, h._iso(stamp), which))
    treatments = [doc for doc in v2.treatments(tenant, selected) if doc['eventType'] != 'Profile Switch']
    return dict(entries=entries, devicestatus=statuses, treatments=treatments)


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def parent_digest(roster, measured):
    known = {row['id'] for row in roster}
    h.require(set(measured) == known, 'CONTINUATION_PARENT_ROSTER')
    result = hashlib.sha256()
    for tenant in roster:
        row = measured[tenant['id']]
        checked = {key: row.get(key, 0) for key in v2.CHECKED}
        result.update((tenant['host'] + ':' + json.dumps(checked, sort_keys=True) + '\n').encode())
    return result.hexdigest()


def verify_parent(roster, measured, pinned, stage, before=None):
    known = {t['id'] for t in roster}
    if known != set(measured):
        missing = [i for i, t in enumerate(roster) if t['id'] not in measured]
        detail = dict(stage=stage, expectedTenants=len(known), observedTenants=len(measured),
                      missing=len(missing), firstMissingOrdinal=missing[0] if missing else None,
                      unexpected=len(set(measured) - known))
        raise ValueError('M7_HISTORY_CONTINUATION_PARENT_ROSTER ' + json.dumps(detail, sort_keys=True))
    digest = parent_digest(roster, measured)
    if digest == pinned:
        return
    detail = dict(stage=stage, expectedSha256=pinned, observedSha256=digest, tenants=len(roster))
    if before is not None:
        changed = {}
        for key in v2.CHECKED:
            differences = [(i, before[t['id']].get(key, 0), measured[t['id']].get(key, 0))
                           for i, t in enumerate(roster) if before[t['id']].get(key, 0) != measured[t['id']].get(key, 0)]
            if differences:
                i, old, new = differences[0]
                info = dict(tenants=len(differences), firstOrdinal=i, before=old, after=new)
                if key != 'entriesMd5':
                    info['netChange'] = sum(n - o for _, o, n in differences)
                changed[key] = info
        detail['changedFields'] = changed
    raise ValueError('M7_HISTORY_CONTINUATION_PARENT_CHANGED ' + json.dumps(detail, sort_keys=True, separators=(',', ':')))


def source_signature(domain, doc):
    if domain == 'entries':
        return '|'.join(str(doc[key]) for key in h.FIELDS)
    if domain == 'devicestatus':
        return '|'.join((doc['created_at'], doc['device'], str(doc['uploader']['battery'])))
    return '|'.join((doc['created_at'], doc['eventType'], str(round(doc.get('insulin', 0) * 100)),
                     str(doc.get('carbs', 0))))


def signature_digest(signatures):
    return hashlib.md5('\n'.join(sorted(signatures)).encode()).hexdigest()


def read_group_rows(sql, query, domain):
    # A read-only exec stream may end on a whole result row. Verify the server's
    # row count, including a completely empty domain, before consuming the census.
    framed = f"""WITH result AS MATERIALIZED ({query})
        SELECT * FROM result UNION ALL
        SELECT 'complete', NULL, count(*), NULL, NULL, NULL, NULL, NULL, NULL, NULL FROM result;"""
    for _ in range(2):
        lines = sql(framed).splitlines()
        counts = [line.split('\t') for line in lines if line.startswith('complete\t')]
        rows = [line for line in lines if not line.startswith('complete\t')]
        if len(counts) == 1 and len(counts[0]) == 10 and counts[0][2] == str(len(rows)) and all(
                len(line.split('\t')) == 10 for line in rows):
            return rows
    expected = counts[0][2] if len(counts) == 1 and len(counts[0]) == 10 else 'missing'
    raise ValueError(f'M7_HISTORY_CONTINUATION_INCOMPLETE_READ domain={domain} rows={len(rows)} expected={expected}')


# Each clinical table stores its time once, in a column indexed with the tenant (core's v1 migrations:
# entries (tenant_id, "date") bigint; devicestatus and treatments (tenant_id, created_at) text, C collation).
# The generator writes created_at in h._iso's fixed form, so text order is time order.
TIME_KEY = {'entries': ('"date"', str), 'devicestatus': ('created_at', lambda ms: "'" + h._iso(ms) + "' COLLATE \"C\""),
            'treatments': ('created_at', lambda ms: "'" + h._iso(ms) + "' COLLATE \"C\"")}
WITNESS_FIELDS = ('count', 'first', 'last')


def witness_digest(roster, witnesses):
    result = hashlib.sha256()
    for tenant in roster:
        result.update((tenant['host'] + ':' + json.dumps(witnesses[tenant['id']], sort_keys=True) + '\n').encode())
    return result.hexdigest()


def read_domains(sql, tables, roster, spec, at, through):
    """Per tenant and domain, on the (tenant_id, time) index: a witness of the retained parent (row count, first
    and last time key up to the parent's end) and the full content of the appended rows.

    The parent's content was attested when its snapshot was imported and the capture is bound to that record
    (fixture_copy.check_history_source), so it is not read again: the witness shows its extent did not change.
    Each read is a range per tenant, so the cost follows the appended rows and the 48 h window, not the history.
    The timestamp boundary is per tenant. Secondary status samples on the parent's last cycle may trail its SGV
    by up to two seconds.
    """
    parent = parent_spec(spec)
    cuts = [parent['anchorUnixMs'] - v1.phase_ms(parent, i) for i in range(len(roster))]
    time_ms = "(extract(epoch FROM (doc->>'created_at')::timestamptz) * 1000)::bigint"
    iso = """to_char((doc->>'created_at')::timestamptz AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')"""
    marker = "doc->>'device'='" + v2.DEVICE + "'"
    devices = ','.join("'" + name + "'" for name in v2.DS_DEVICES)
    entered = "doc->>'enteredBy'='" + v2.DEVICE + "'"
    fields = ["(doc->>'" + key + "')" for key in h.FIELDS]
    entry_signature = " || '|' || ".join(fields)
    battery = "(doc->'uploader'->>'battery')::bigint"
    insulin = "coalesce((doc->>'insulin')::numeric,0)"
    carbs = "coalesce((doc->>'carbs')::numeric,0)"
    config = {
        'entries': ("(doc->>'date')::bigint", marker, 0, entry_signature),
        'devicestatus': (time_ms, "doc->>'device' IN ("+devices+")", max(v2.TRIO_ENACTED_DELAY_MS, v2.LOOP_EXTRA_DELAY_MS),
                         f"{iso} || '|' || (doc->>'device') || '|' || {battery}::text"),
        'treatments': (time_ms, entered, 0, f"{iso} || '|' || (doc->>'eventType') || '|' || "
                       f"round(100*{insulin})::text || '|' || {carbs}::int::text"),
    }
    witnesses, appended, active = {row['id']: {} for row in roster}, {}, Counter()
    known = set(witnesses)
    for domain, (stamp, where, offset, signature) in config.items():
        column, literal = TIME_KEY[domain]
        bounds = ','.join(f"('{row['id']}'::uuid,{cut}::bigint,{literal(cut + offset)})" for row, cut in zip(roster, cuts))
        hot = (f"(SELECT count(*) FROM {tables[domain]} d WHERE d.tenant_id=b.id AND d.{column} BETWEEN "
               f"{through-h.LOOKBACK_MS} AND {at} AND {where})") if domain == 'entries' else '0'
        query = f"""WITH bounds(id,cut,key) AS (VALUES {bounds})
        SELECT b.id::text, 0, p.n, NULL::bigint, p.lo, p.hi, {hot}, NULL, NULL, NULL
            FROM bounds b CROSS JOIN LATERAL (SELECT count(*) AS n, min(d.{column})::text AS lo, max(d.{column})::text AS hi
                FROM {tables[domain]} d WHERE d.tenant_id=b.id AND d.{column} <= b.key) p
        UNION ALL
        SELECT b.id::text, 1, t.n, t.size, t.lo::text, t.hi::text, 0, NULL, t.content, t.stored
            FROM bounds b CROSS JOIN LATERAL (SELECT count(*) AS n, sum(pg_column_size(doc)) AS size, min(stamp) AS lo, max(stamp) AS hi,
                md5(string_agg(signature, E'\\n' ORDER BY signature COLLATE "C")) AS content,
                md5(string_agg(md5(doc::text), '' ORDER BY md5(doc::text) COLLATE "C")) AS stored
                FROM (SELECT d.doc, {stamp} AS stamp, {signature} AS signature FROM {tables[domain]} d
                      WHERE d.tenant_id=b.id AND d.{column} > b.key AND {where}) rows WHERE stamp > b.cut + {offset}) t
            WHERE t.n > 0"""
        for line in read_group_rows(sql, query, domain):
            ident, tail, count, size, lo, hi, hot_rows, _, content, stored = line.split('\t')
            h.require(ident in known and tail in ('0', '1'), 'CONTINUATION_FOREIGN_TENANT')
            if tail == '1':
                appended.setdefault(ident, {})[domain] = dict(count=int(count), bytes=int(size), firstMs=int(lo), lastMs=int(hi),
                                                             publicMd5=content, storedMd5=stored)
            else:
                h.require(domain not in witnesses[ident], 'CONTINUATION_DUPLICATE_WITNESS')
                witnesses[ident][domain] = dict(count=int(count), first=lo, last=hi)
                if domain == 'entries':
                    active[ident] += int(hot_rows)
    h.require(all(set(row) == set(config) for row in witnesses.values()), 'CONTINUATION_PARENT_ROSTER')
    return witnesses, appended, active


def verify_witness(roster, witnesses, stage, before=None, appended=None):
    """The parent is present for every tenant; before an append nothing lies beyond its end; after it, its
    count and first and last keys are what they were."""
    empty = [i for i, t in enumerate(roster) if witnesses[t['id']]['entries']['count'] == 0]
    partial = [i for i, t in enumerate(roster) if appended is not None and appended.get(t['id'])]
    changed = [i for i, t in enumerate(roster) if before is not None and before[t['id']] != witnesses[t['id']]]
    if not (empty or partial or changed):
        return
    detail = dict(stage=stage, tenants=len(roster), withoutParentEntries=len(empty), withRowsBeyondParent=len(partial),
                  changedWitness=len(changed))
    for name, found in (('firstEmptyOrdinal', empty), ('firstBeyondOrdinal', partial), ('firstChangedOrdinal', changed)):
        if found:
            detail[name] = found[0]
    if changed:
        i = changed[0]
        detail.update(before=before[roster[i]['id']], after=witnesses[roster[i]['id']])
    raise ValueError('M7_HISTORY_CONTINUATION_PARENT_CHANGED ' + json.dumps(detail, sort_keys=True, separators=(',', ':')))


def run(spec, tenants, base, sql, until, window_seconds, *, verify_only=False, post_batch=h.post, now=time.time):
    validate(spec)
    h.require(edge_base.ok(base), 'CONTINUATION_EDGE')
    h.require(isinstance(tenants, list) and tenants and type(window_seconds) is int and window_seconds >= 0,
              'CONTINUATION_INPUT')
    roster = sorted(tenants, key=lambda t: t['host'])
    h.require(all(isinstance(row.get('id'), str) and str(UUID(row['id'])) == row['id']
                  and isinstance(row['host'], str) and row['host'].endswith('.test')
                  and (verify_only or row.get('token')) for row in roster)
              and len({t['id'] for t in roster}) == len({t['host'] for t in roster}) == len(roster),
              'CONTINUATION_ROSTER')
    edge = urlsplit(base)
    h.restored(spec, until, window_seconds, now=now)
    tables = h._tables(sql)
    lineage = spec['continuation']
    parent = parent_spec(spec)
    before = None
    if not verify_only:
        # Fail closed before posting if this clone has no parent or an earlier partial append occupies it.
        # A failed batch is never replayed here. The parent's identity is the capture's catalog binding.
        first = h.restored(spec, until, window_seconds, now=now)
        before, partial, _ = read_domains(sql, tables, roster, spec, first['observedUnixMs'], first['eligibilityThroughUnixMs'])
        verify_witness(roster, before, 'before', appended=partial)
    make = v2.tenant_factory(extended_spec(spec), len(roster))
    cycles = (spec['anchorUnixMs'] - parent['anchorUnixMs']) // v2.STEP_MS
    workers, batch_size = h.seed_limits()
    failed = threading.Event()

    def process(item):
        i, tenant = item
        if failed.is_set():
            return None
        try:
            h.remaining(until, 120)
            docs = documents(make(i), cycles)
            expected = {}
            for domain, rows in docs.items():
                expected[domain] = (len(rows), signature_digest(source_signature(domain, d) for d in rows))
                if not verify_only:
                    for part in v1._batches(rows, batch_size, v2.SEED_BODY_MAX_BYTES):
                        if failed.is_set():
                            return None
                        post_batch(edge.port, tenant, part, until, path='/api/v1/' + domain, host=edge.hostname)
            return expected
        except Exception:
            failed.set()
            raise

    with ThreadPoolExecutor(max_workers=workers) as pool:
        expected = list(pool.map(process, enumerate(roster)))
    clock = h.restored(spec, until, window_seconds, now=now)
    original, added, active = read_domains(sql, tables, roster, spec, clock['observedUnixMs'], clock['eligibilityThroughUnixMs'])
    verify_witness(roster, original, 'after', before)
    roles = v2.seed_roles(parent, len(roster))
    totals = Counter()
    logical = hashlib.sha256()
    storage = hashlib.sha256()
    results = []
    for i, tenant in enumerate(roster):
        ident = tenant['id']
        public, stored, domains = {}, {}, {}
        for domain in DOMAINS:
            row = added.get(ident, {}).get(domain)
            if row is None:
                count, digest = 0, signature_digest([])
            else:
                count, digest = row['count'], row['publicMd5']
                h.require(row['bytes'] > 0 and re.fullmatch('[0-9a-f]{32}', row['storedMd5']),
                          'CONTINUATION_STORAGE_DIGEST')
                cutoff = spec['anchorUnixMs'] - v1.phase_ms(parent, i)
                h.require(cutoff - cycles*v2.STEP_MS < row['firstMs'] <= row['lastMs'] <= cutoff,
                          'CONTINUATION_INTERVAL')
                domains[domain] = row
                stored[domain] = row['storedMd5']
            if (count, digest) != expected[i][domain]:
                expected_count, expected_digest = expected[i][domain]
                detail = dict(ordinal=i, domain=domain, expectedRows=expected_count, observedRows=count,
                              expectedMd5=expected_digest, observedMd5=digest)
                raise ValueError('M7_HISTORY_CONTINUATION_APPEND_MISMATCH ' + json.dumps(detail, sort_keys=True,
                                                                                         separators=(',', ':')))
            totals[domain] += count
            public[domain] = (count, digest)
        h.require(active[ident] >= v2.CYCLES_PER_DAY, 'CONTINUATION_HALF_WINDOW')
        logical.update((tenant['host'] + ':' + canonical_digest(public) + '\n').encode())
        storage.update((tenant['host'] + ':' + canonical_digest(stored) + '\n').encode())
        results.append(dict(ordinal=i, role=roles[i], activeRows=active[ident], domains=domains))
    append_digest = logical.hexdigest()
    minimum_last = min(added[t['id']]['entries']['lastMs'] for t in roster)
    identity = canonical_digest(dict(history=spec, appendedLogicalSha256=append_digest, appendedRows=dict(totals),
                                     rosterTenants=len(roster), minimumLastEntryMs=minimum_last))
    collections = {}
    for domain in DOMAINS:
        old_rows = sum(row[domain]['count'] for row in original.values())
        new_bytes = sum(row.get(domain, {}).get('bytes', 0) for row in added.values())
        # Rows: the parent's witnessed count plus the appended rows. Bytes: the appended documents only (the
        # parent's documents are not read again).
        collections[domain] = dict(rows=old_rows+totals[domain], appendedStoredDocBytes=new_bytes)
    return {**clock, **lineage, 'logicalSha256': identity, 'appendedLogicalSha256': append_digest,
            'appendedStorageSha256': storage.hexdigest(), 'appendedRows': dict(totals), 'tenants': results,
            'activeRows': sum(active.values()), 'minimumActiveRowsPerTenant': min(active.values()),
            'minimumLastEntryMs': minimum_last,
            'collections': collections, 'rows': collections['entries']['rows'],
            'parentWitnessSha256': witness_digest(roster, original),
            'parentReadback': 'indexed witness (count, first and last key per tenant and domain); content from the import attestation',
            'seededBatches': 0 if verify_only else len(roster),
            'retainedParent': True, 'postedTenants': 0 if verify_only else len(roster)}


def attestation(receipt):
    """Compact facts retained with the child snapshot and its physical storage identity."""
    return {**{key: receipt[key] for key in ('parentAnchorUnixMs', 'parentCatalogDigest', 'parentLogicalSha256',
            'appendedLogicalSha256', 'appendedStorageSha256', 'minimumActiveRowsPerTenant', 'minimumLastEntryMs',
            'appendedRows', 'observedUnixMs', 'eligibilityThroughUnixMs', 'parentWitnessSha256')},
            'anchorUnixMs': receipt['history']['anchorUnixMs'], 'rosterTenants': len(receipt['tenants'])}


def check_attestation(spec, identity, tenants, through):
    """Bind the registered snapshot and conservative common coverage to this run's end."""
    validate(spec)
    record = (identity or {}).get('continuation')
    h.require(isinstance(record, dict) and type(tenants) is int and tenants > 0 and type(through) is int
              and record.get('rosterTenants') == tenants and record.get('anchorUnixMs') == spec['anchorUnixMs']
              and all(record.get(k) == v for k, v in spec['continuation'].items()), 'CONTINUATION_ATTESTATION')
    for field in ('appendedLogicalSha256', 'appendedStorageSha256'):
        h.require(isinstance(record.get(field), str) and re.fullmatch('[0-9a-f]{64}', record[field]),
                  'CONTINUATION_ATTESTATION')
    expected = canonical_digest(dict(history=spec, appendedLogicalSha256=record['appendedLogicalSha256'],
                                     appendedRows=record.get('appendedRows'), rosterTenants=tenants,
                                     minimumLastEntryMs=record.get('minimumLastEntryMs')))
    h.require(identity.get('historyLogicalSha256') == expected, 'CONTINUATION_ATTESTATION')
    cycles = (spec['anchorUnixMs'] - record['parentAnchorUnixMs']) // v2.STEP_MS
    totals = record.get('appendedRows')
    oldest_end = record.get('minimumLastEntryMs')
    h.require(isinstance(totals, dict) and set(totals) == set(DOMAINS)
              and all(type(n) is int and n >= 0 for n in totals.values())
              and totals['entries'] == tenants * cycles and totals['devicestatus'] >= tenants * cycles
              and type(record.get('minimumActiveRowsPerTenant')) is int
              and record['minimumActiveRowsPerTenant'] >= v2.CYCLES_PER_DAY
              and type(oldest_end) is int and spec['anchorUnixMs'] - v2.STEP_MS < oldest_end <= spec['anchorUnixMs'],
              'CONTINUATION_ATTESTATION')
    minimum = min(v2.DAYS * v2.CYCLES_PER_DAY + cycles,
                  (oldest_end - (through - h.LOOKBACK_MS)) // v2.STEP_MS + 1)
    h.require(minimum >= v2.CYCLES_PER_DAY, 'CONTINUATION_HALF_WINDOW')
    return {**record, 'minimumActiveRowsThroughWorkEnd': minimum, 'workEndUnixMs': through}
