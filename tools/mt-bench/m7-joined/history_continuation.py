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


def read_domains(sql, tables, roster, spec, at, through):
    """One query per domain checks both the retained parent and its appended rows.

    The timestamp boundary is per tenant. Secondary status samples on the
    parent's last cycle may trail its SGV by up to two seconds.
    """
    parent = parent_spec(spec)
    bounds = ','.join(f"('{row['id']}'::uuid,{parent['anchorUnixMs'] - v1.phase_ms(parent, i)}::bigint)"
                      for i, row in enumerate(roster))
    time_ms = "(extract(epoch FROM (doc->>'created_at')::timestamptz) * 1000)::bigint"
    iso = """to_char((doc->>'created_at')::timestamptz AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')"""
    marker = "doc->>'device'='" + v2.DEVICE + "'"
    devices = ','.join("'" + name + "'" for name in v2.DS_DEVICES)
    entered = "doc->>'enteredBy'='" + v2.DEVICE + "'"
    fields = ["(doc->>'" + key + "')" for key in h.FIELDS]
    entry_signature = " || '|' || ".join(fields)
    parent_entries = "md5(string_agg(" + " || ',' || ".join(fields) + ", '|' ORDER BY stamp))"
    battery = "(doc->'uploader'->>'battery')::bigint"
    insulin = "coalesce((doc->>'insulin')::numeric,0)"
    carbs = "coalesce((doc->>'carbs')::numeric,0)"
    config = {
        'entries': ("(doc->>'date')::bigint", marker, 0, entry_signature, parent_entries),
        'devicestatus': (time_ms, "doc->>'device' IN ("+devices+")", max(v2.TRIO_ENACTED_DELAY_MS, v2.LOOP_EXTRA_DELAY_MS),
                         f"{iso} || '|' || (doc->>'device') || '|' || {battery}::text", f"sum({battery})::text"),
        'treatments': (time_ms, entered, 0, f"{iso} || '|' || (doc->>'eventType') || '|' || "
                       f"round(100*{insulin})::text || '|' || {carbs}::int::text",
                       f"round(100*sum({insulin}))::text || ',' || sum({carbs})::bigint::text"),
        'profile': ('0::bigint', entered, 0, "''", "''"),
    }
    original, appended, active = {}, {}, Counter()
    known = {t['id'] for t in roster}
    for domain, (stamp, where, offset, signature, parent_value) in config.items():
        query = f"""WITH bounds(id,cut) AS (VALUES {bounds}), measured AS (
            SELECT d.tenant_id, d.doc, {stamp} AS stamp, b.cut, {signature} AS signature
            FROM {tables[domain]} d LEFT JOIN bounds b ON b.id=d.tenant_id WHERE {where}
        ), parts AS (SELECT *, stamp > cut + {offset} AS tail FROM measured)
        SELECT tenant_id::text, tail::int, count(*), sum(pg_column_size(doc)), min(stamp), max(stamp),
            count(*) FILTER (WHERE stamp BETWEEN {through-h.LOOKBACK_MS} AND {at}),
            CASE WHEN NOT tail THEN {parent_value} END,
            md5(string_agg(signature, E'\\n' ORDER BY signature COLLATE "C") FILTER (WHERE tail)),
            md5(string_agg(md5(doc::text), '' ORDER BY md5(doc::text) COLLATE "C") FILTER (WHERE tail))
            FROM parts GROUP BY tenant_id, tail"""
        for line in read_group_rows(sql, query, domain):
            ident, tail, count, size, lo, hi, hot, base, content, stored = line.split('\t')
            h.require(ident in known and tail in ('0', '1'), 'CONTINUATION_FOREIGN_TENANT')
            count, size = int(count), int(size)
            if domain == 'entries':
                active[ident] += int(hot)
            if tail == '1':
                appended.setdefault(ident, {})[domain] = dict(count=count, bytes=size, firstMs=int(lo), lastMs=int(hi),
                                                             publicMd5=content, storedMd5=stored)
            else:
                row = original.setdefault(ident, {})
                row[domain] = count
                row[domain + 'Bytes'] = size
                if domain == 'entries':
                    row['entriesMd5'] = base
                elif domain == 'devicestatus':
                    row['dsBattery'] = int(base)
                elif domain == 'treatments':
                    row['insulinX100'], row['carbs'] = map(int, base.split(','))
    return original, appended, active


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
        # Fail closed before posting if a different fixture or an earlier partial
        # append occupies this clone. A failed batch is never replayed here.
        before = v2.census(sql, tables, int(now()*1000), 0)
        verify_parent(roster, before, lineage['parentLogicalSha256'], 'before')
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
    verify_parent(roster, original, lineage['parentLogicalSha256'], 'after', before)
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
    for domain in (*DOMAINS, 'profile'):
        old_rows = sum(row.get(domain, 0) for row in original.values())
        old_bytes = sum(row.get(domain+'Bytes', 0) for row in original.values())
        new_bytes = sum(row.get(domain, {}).get('bytes', 0) for row in added.values())
        collections[domain] = dict(rows=old_rows+totals[domain], storedDocBytes=old_bytes+new_bytes)
    return {**clock, **lineage, 'logicalSha256': identity, 'appendedLogicalSha256': append_digest,
            'appendedStorageSha256': storage.hexdigest(), 'appendedRows': dict(totals), 'tenants': results,
            'activeRows': sum(active.values()), 'minimumActiveRowsPerTenant': min(active.values()),
            'minimumLastEntryMs': minimum_last,
            'collections': collections, 'rows': collections['entries']['rows'],
            'storedDocBytes': collections['entries']['storedDocBytes'],
            'seededBatches': 0 if verify_only else len(roster),
            'retainedParent': True, 'postedTenants': 0 if verify_only else len(roster)}


def attestation(receipt):
    """Compact facts retained with the child snapshot and its physical storage identity."""
    return {**{key: receipt[key] for key in ('parentAnchorUnixMs', 'parentCatalogDigest', 'parentLogicalSha256',
            'appendedLogicalSha256', 'appendedStorageSha256', 'minimumActiveRowsPerTenant', 'minimumLastEntryMs',
            'appendedRows', 'observedUnixMs', 'eligibilityThroughUnixMs')},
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
