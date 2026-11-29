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
APPEND_RECIPE = 'calendar-append-v1'


def parent_spec(spec):
    parent = dict(spec)
    parent['anchorUnixMs'] = parent.pop('continuation')['parentAnchorUnixMs']
    return parent


def validate(spec):
    lineage = spec.get('continuation')
    keys = {'parentAnchorUnixMs', 'parentCatalogDigest', 'parentLogicalSha256'}
    h.require(isinstance(lineage, dict) and (set(lineage) == keys or
              (set(lineage) == keys | {'appendRecipe'} and lineage['appendRecipe'] == APPEND_RECIPE)),
              'CONTINUATION_LINEAGE')
    parent = parent_spec(spec)
    v2.validate(parent)
    h.require(isinstance(lineage['parentCatalogDigest'], str) and re.fullmatch('[0-9a-f]{16}', lineage['parentCatalogDigest'])
              and isinstance(lineage['parentLogicalSha256'], str)
              and re.fullmatch('[0-9a-f]{64}', lineage['parentLogicalSha256']), 'CONTINUATION_LINEAGE')
    h.require(type(spec['anchorUnixMs']) is int and spec['anchorUnixMs'] % v2.STEP_MS == 0
              and 0 < spec['anchorUnixMs'] - parent['anchorUnixMs'] <= v2.DAY_MS
              and ('appendRecipe' in lineage or (parent.get('historyDays', v2.DAYS) < v2.MAX_HISTORY_DAYS
                   and parent['deepHistoryDays'] < v2.MAX_DEEP_DAYS)) and not parent.get('unseededTailTenants'),
              'CONTINUATION_WINDOW')


def derive(parent, parent_catalog_digest, parent_logical_sha256, hours):
    h.require(isinstance(parent, dict) and 'continuation' not in parent and type(hours) is int,
              'CONTINUATION_LINEAGE')
    spec = dict(parent, anchorUnixMs=parent['anchorUnixMs'] + hours * HOUR,
                continuation=dict(parentAnchorUnixMs=parent['anchorUnixMs'], parentCatalogDigest=parent_catalog_digest,
                                  parentLogicalSha256=parent_logical_sha256, appendRecipe=APPEND_RECIPE))
    validate(spec)
    return spec


def extended_spec(spec):
    parent = parent_spec(spec)
    # Holding the first cycle fixed also preserves indices in treatment identifiers.
    return dict(parent, anchorUnixMs=parent['anchorUnixMs'] + v2.DAY_MS,
                historyDays=parent.get('historyDays', v2.DAYS) + 1, deepHistoryDays=parent['deepHistoryDays'] + 1)


def documents(tenant, cycles, *, calendar_ids=False):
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
    treatments = [doc for doc in v2.treatments(tenant, selected, calendar_ids=calendar_ids) if doc['eventType'] != 'Profile Switch']
    return dict(entries=entries, devicestatus=statuses, treatments=treatments)


def append_generator(spec, tenants):
    """Unversioned, already-sealed children keep their original grid, generator state and IDs."""
    parent = parent_spec(spec)
    cycles = (spec['anchorUnixMs'] - parent['anchorUnixMs']) // v2.STEP_MS
    if 'appendRecipe' not in spec['continuation']:
        make = v2.tenant_factory(extended_spec(spec), tenants)
        return lambda ordinal: documents(make(ordinal), cycles)
    # A fresh child always uses the same two days of synthetic warm-up. Per-tenant phase and
    # treatment scheduling use the original calendar grid. The series stops at the requested cut.
    days = v2.DAYS + 1
    window = dict(parent, anchorUnixMs=parent['anchorUnixMs'] + v2.DAY_MS, historyDays=days, deepHistoryDays=days)
    make = v2.tenant_factory(window, tenants, series_cycles=v2.DAYS * v2.CYCLES_PER_DAY + cycles)
    return lambda ordinal: documents(make(ordinal), cycles, calendar_ids=True)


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


def jsonb_text(value):
    """PostgreSQL JSONB text for the generator's finite JSON values after the v1 Node JSON round trip."""
    def ordered(v):
        if isinstance(v, dict):
            return {k: ordered(v[k]) for k in sorted(v, key=lambda k: (len(k.encode()), k.encode()))}
        if isinstance(v, list):
            return [ordered(x) for x in v]
        if isinstance(v, float) and v.is_integer():
            return int(v)
        return v
    return json.dumps(ordered(value), ensure_ascii=False, allow_nan=False)


def authored_rows(domain, rows):
    # Multitenant v1 stores the Loop override UUID _id as its public identifier.
    # Both that UUID and the identifier supplied by AAPS belong to the authored payload.
    hashes, keys = [], set()
    for doc in rows:
        projection = dict(doc)
        if domain == 'treatments' and '_id' in projection:
            projection['identifier'] = projection.pop('_id')
        keys.update(projection)
        hashes.append(hashlib.md5(jsonb_text(projection).encode()).hexdigest())
    return signature_digest(hashes), keys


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


def audit_parent(sql, tables, roster, spec):
    """At archive import, recompute the seed's signed logical digest on the parent side of the cut."""
    parent = parent_spec(spec)
    base = {}
    cuts = [(row['id'], parent['anchorUnixMs'] - v1.phase_ms(parent, i)) for i, row in enumerate(roster)]
    for domain in DOMAINS:
        column, literal = TIME_KEY[domain]
        offset = max(v2.TRIO_ENACTED_DELAY_MS, v2.LOOP_EXTRA_DELAY_MS) if domain == 'devicestatus' else 0
        bounds = ','.join(f"('{ident}'::uuid,{literal(cut + offset)})" for ident, cut in cuts)
        base[domain] = f'(SELECT d.* FROM {tables[domain]} d JOIN (VALUES {bounds}) b(id,key) ON d.tenant_id=b.id AND d.{column}<=b.key) parent_rows'
    base['profile'] = tables['profile']
    measured = v2.census(sql, base, parent['anchorUnixMs'], 0)
    verify_parent(roster, measured, spec['continuation']['parentLogicalSha256'], 'archive-import')


def read_domains(sql, tables, roster, spec, authored_keys=None):
    """Seek the signed parent's terminal SGV and measure only this clone's tail for each tenant.

    Secondary status samples on the parent's last cycle may trail its SGV by up to two seconds.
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
    appended = {}
    known = {row['id'] for row in roster}
    for domain, (stamp, where, offset, signature) in config.items():
        column, literal = TIME_KEY[domain]
        bounds = ','.join(f"('{row['id']}'::uuid,{cut}::bigint,{literal(cut + offset)})" for row, cut in zip(roster, cuts))
        # A signed parent guarantees the historical rows. The point lookup detects an absent/wrong
        # roster or a missing terminal SGV before the first POST, without visiting the intervening rows.
        anchor = (f"COALESCE((SELECT 1 FROM {tables[domain]} d WHERE d.tenant_id=b.id AND d.{column}=b.key AND {where} LIMIT 1), 0)"
                  if domain == 'entries' else '1')
        table_range = f"FROM {tables[domain]} d WHERE d.tenant_id=b.id AND d.{column} > b.key AND {where}"
        header = f"WITH bounds(id,cut,key) AS (VALUES {bounds})"
        if authored_keys is None:
            query = f"""{header} SELECT b.id::text, ({anchor})::int, (EXISTS (SELECT 1 {table_range}))::int,
                        NULL, NULL, NULL, NULL, NULL, NULL, NULL FROM bounds b"""
        else:
            row_hash = 'NULL::text'
            keys = sorted(authored_keys[domain])
            if keys:
                h.require(all(re.fullmatch('[A-Za-z][A-Za-z0-9_]*', key) for key in keys),
                          'CONTINUATION_AUTHORED_FIELDS')
                fields = ','.join("'" + k + "'" for k in keys)
                selected = f"k IN ({fields})"
                if domain == 'treatments':
                    selected += " AND (k <> 'identifier' OR doc->>'app' = 'AAPS' OR doc->>'eventType' = 'Temporary Override')"
                row_hash = f"md5((SELECT jsonb_object_agg(k,v) FROM jsonb_each(doc) p(k,v) WHERE {selected})::text)"
            query = f"""{header}
                SELECT b.id::text, ({anchor})::int, t.n, t.size, t.lo::text, t.hi::text, 0, t.authored, t.content, t.stored
                FROM bounds b CROSS JOIN LATERAL (
                    SELECT count(*) AS n, sum(pg_column_size(doc)) AS size, min(stamp) AS lo, max(stamp) AS hi,
                        md5(string_agg(row_hash, E'\\n' ORDER BY row_hash COLLATE "C")) AS authored,
                        md5(string_agg(signature, E'\\n' ORDER BY signature COLLATE "C")) AS content,
                        md5(string_agg(md5(doc::text), '' ORDER BY md5(doc::text) COLLATE "C")) AS stored
                    FROM (SELECT doc, {stamp} AS stamp, {signature} AS signature, {row_hash} AS row_hash {table_range}) rows
                    WHERE stamp > b.cut + {offset}) t"""
        seen = set()
        for line in read_group_rows(sql, query, domain):
            ident, anchored, count, size, lo, hi, _, authored_md5, content, stored = line.split('\t')
            h.require(ident in known and ident not in seen, 'CONTINUATION_ROSTER')
            h.require(anchored == '1' and (authored_keys is not None or count == '0'), 'CONTINUATION_PARENT_CHANGED')
            seen.add(ident)
            if int(count):
                appended.setdefault(ident, {})[domain] = dict(count=int(count), bytes=int(size), firstMs=int(lo),
                                                             lastMs=int(hi), publicMd5=content, storedMd5=stored,
                                                             authoredMd5=authored_md5)
        h.require(seen == known, 'CONTINUATION_ROSTER')
    return appended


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
    check_authored = 'appendRecipe' in lineage
    parent = parent_spec(spec)
    if not verify_only:
        # Fail closed before posting if this clone has no parent or an earlier partial append occupies it.
        # A failed batch is never replayed here. The parent's identity is the capture's catalog binding.
        read_domains(sql, tables, roster, spec)
    make_documents = append_generator(spec, len(roster))
    cycles = (spec['anchorUnixMs'] - parent['anchorUnixMs']) // v2.STEP_MS
    workers, batch_size = h.seed_limits()
    failed = threading.Event()

    def process(item):
        i, tenant = item
        if failed.is_set():
            return None
        try:
            h.remaining(until, 120)
            docs = make_documents(i)
            expected = {}
            for domain, rows in docs.items():
                expected[domain] = (len(rows), signature_digest(source_signature(domain, d) for d in rows),
                                    *(authored_rows(domain, rows) if check_authored else (None, set())))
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
    authored_keys = {domain: set().union(*(e[domain][3] for e in expected)) for domain in DOMAINS}
    added = read_domains(sql, tables, roster, spec, authored_keys)
    roles = v2.seed_roles(parent, len(roster))
    totals = Counter()
    inherited = Counter()
    active = {}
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
            expected_count, expected_digest, expected_authored, _ = expected[i][domain]
            observed_authored = row['authoredMd5'] if row else signature_digest([])
            if ((count, digest) != (expected_count, expected_digest) or
                    (check_authored and observed_authored != expected_authored)):
                detail = dict(ordinal=i, domain=domain, expectedRows=expected_count, observedRows=count,
                              expectedMd5=expected_digest, observedMd5=digest,
                              expectedAuthoredMd5=expected_authored, observedAuthoredMd5=observed_authored)
                raise ValueError('M7_HISTORY_CONTINUATION_APPEND_MISMATCH ' + json.dumps(detail, sort_keys=True,
                                                                                         separators=(',', ':')))
            totals[domain] += count
            public[domain] = (count, digest)
        parent_rows = v2.rows_per_tenant(parent, roles[i], v2.kind(parent, i))
        inherited.update({domain: parent_rows[domain] for domain in DOMAINS})
        # The attested parent has an SGV on every cycle, and the entire appended SGV sequence
        # was just verified. Count that joined grid inside the declared clinical horizon.
        last = domains['entries']['lastMs']
        active[ident] = min(parent_rows['entries'] + domains['entries']['count'],
                            (last - (clock['eligibilityThroughUnixMs'] - h.LOOKBACK_MS)) // v2.STEP_MS + 1)
        h.require(active[ident] >= v2.CYCLES_PER_DAY, 'CONTINUATION_HALF_WINDOW')
        logical.update((tenant['host'] + ':' + canonical_digest(public) + '\n').encode())
        storage.update((tenant['host'] + ':' + canonical_digest(stored) + '\n').encode())
        results.append(dict(ordinal=i, role=roles[i], activeRows=active[ident], domains=domains))
    append_digest = logical.hexdigest()
    minimum_last = min(added[t['id']]['entries']['lastMs'] for t in roster)
    storage_digest = storage.hexdigest()
    identity = child_identity(spec, append_digest, storage_digest, dict(totals), len(roster), minimum_last)
    collections = {}
    for domain in DOMAINS:
        new_bytes = sum(row.get(domain, {}).get('bytes', 0) for row in added.values())
        collections[domain] = dict(rows=inherited[domain]+totals[domain], appendedStoredDocBytes=new_bytes)
    return {**clock, **lineage, 'logicalSha256': identity, 'appendedLogicalSha256': append_digest,
            'appendedStorageSha256': storage_digest, 'appendedRows': dict(totals), 'tenants': results,
            'activeRows': sum(active.values()), 'minimumActiveRowsPerTenant': min(active.values()),
            'minimumLastEntryMs': minimum_last,
            'collections': collections, 'rows': collections['entries']['rows'],
            'appendReadback': ('all authored fields, including v1 treatment UUID mapping, per tenant and domain'
                               if check_authored else 'legacy per-row public signatures and stored document digest'),
            'parentReadback': 'signed import and terminal SGV per tenant',
            'rowCountSource': 'attested parent fixture shape and independent append readback',
            'seededBatches': 0 if verify_only else len(roster),
            'retainedParent': True, 'postedTenants': 0 if verify_only else len(roster)}


def child_identity(spec, public_digest, storage_digest, totals, tenants, minimum_last):
    fields = dict(history=spec, appendedLogicalSha256=public_digest, appendedRows=totals,
                  rosterTenants=tenants, minimumLastEntryMs=minimum_last)
    if 'appendRecipe' in spec['continuation']:
        fields['appendedStorageSha256'] = storage_digest
    return canonical_digest(fields)


def attestation(receipt):
    """Compact facts retained with the child snapshot and its physical storage identity."""
    return {**{key: receipt[key] for key in ('parentAnchorUnixMs', 'parentCatalogDigest', 'parentLogicalSha256',
            'appendedLogicalSha256', 'appendedStorageSha256', 'minimumActiveRowsPerTenant', 'minimumLastEntryMs',
            'appendedRows', 'observedUnixMs', 'eligibilityThroughUnixMs')},
            **{k: receipt[k] for k in ('appendRecipe', 'parentReadback', 'appendReadback', 'parentWitnessSha256') if k in receipt},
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
    expected = child_identity(spec, record['appendedLogicalSha256'], record['appendedStorageSha256'],
                              record.get('appendedRows'), tenants, record.get('minimumLastEntryMs'))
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
