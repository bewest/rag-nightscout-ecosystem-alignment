"""Read logical contents from a kind API reference and a kind COPY fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from run import fetch, save

DOMAINS = ('entries', 'devicestatus', 'treatments', 'profile')


def logical(kube, prefix, roster, *, control=False, copy_reference=False):
    ids = ','.join("'" + row['id'] + "'::uuid" for row in sorted(roster, key=lambda row: row['host']))
    output = {}
    for domain in DOMAINS:
        document = "doc - ARRAY['srvCreated','srvModified']"
        if not copy_reference:
            document += " - '_id'"
        if control and domain == 'entries':
            # Mutate a single field in the comparison input only.
            first = f"""SELECT min(r."_id" COLLATE "C") FROM "{prefix}_{domain}"."{domain}" r WHERE r.tenant_id=b.id"""
            document = f"""CASE WHEN b.ord=1 AND d."_id"=({first}) THEN ({document}) - 'sgv' ELSE {document} END"""
        query = f"""SELECT b.ord::int, count(d.doc), count(*) FILTER (
          WHERE d.doc IS NOT NULL AND (d.id_kind IS DISTINCT FROM 'objectid'
            OR coalesce(d.doc->>'_id','') !~ '^[0-9a-f]{{24}}$'
            OR jsonb_typeof(d.doc->'srvCreated') IS DISTINCT FROM 'number'
            OR jsonb_typeof(d.doc->'srvModified') IS DISTINCT FROM 'number'
            OR (d.doc->>'srvCreated')::bigint > (d.doc->>'srvModified')::bigint
            OR coalesce((d.doc->>'srvModified')::bigint > c.last_stamp, true))),
          encode(sha256(convert_to(coalesce(string_agg(({document})::text, E'\\n'
                                                       ORDER BY ({document})::text COLLATE "C"),''),'UTF8')),'hex')
        FROM unnest(ARRAY[{ids}]) WITH ORDINALITY b(id,ord)
        JOIN "{prefix}_clock".tenant_write_clock c ON c.tenant_id=b.id
        LEFT JOIN "{prefix}_{domain}"."{domain}" d ON d.tenant_id=b.id
        GROUP BY b.ord ORDER BY b.ord;"""
        rows = [line.split('|') for line in fetch(kube, query, timeout=120).splitlines()]
        if len(rows) != len(roster) or any(int(bad) for _, _, bad, _ in rows):
            raise ValueError('BULK_FIXTURE_IDENTITY_OR_CLOCK_' + domain.upper())
        output[domain] = rows
    return output


def compare(reference, bulk):
    result = {}
    for domain in DOMAINS:
        first, second = reference[domain], bulk[domain]
        mismatches = [int(a[0]) - 1 for a, b in zip(first, second, strict=True) if a != b]
        result[domain] = {'documents': sum(int(x[1]) for x in first),
                          'referenceSha256': hashlib.sha256(json.dumps(first).encode()).hexdigest(),
                          'bulkSha256': hashlib.sha256(json.dumps(second).encode()).hexdigest(),
                          'mismatchedTenants': len(mismatches), 'firstMismatches': mismatches[:10]}
    return {'verdict': 'FAIL' if any(x['mismatchedTenants'] for x in result.values()) else 'PASS',
            'collections': result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', required=True)
    parser.add_argument('--prefix', default='nsdemo')
    parser.add_argument('--reference', required=True)
    parser.add_argument('--bulk', required=True)
    parser.add_argument('--reference-roster', required=True, type=Path)
    parser.add_argument('--bulk-roster', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--control', action='store_true')
    parser.add_argument('--copy-reference', action='store_true',
                        help='Include deterministic storage IDs when comparing two COPY fixtures')
    a = parser.parse_args()
    if (not a.context.startswith('kind-') or not re.fullmatch('[a-z][a-z0-9_]{0,23}', a.prefix)
            or a.reference == a.bulk or not all(x.startswith('ns-synth-') for x in (a.reference, a.bulk))):
        parser.error('compare needs two owned synthetic namespaces in kind')
    ref = json.loads(a.reference_roster.read_bytes())
    bulk = json.loads(a.bulk_roster.read_bytes())
    if len(ref) != len(bulk) or not all(re.fullmatch(r'[a-f0-9-]{36}', row['id']) and row['host'].endswith('.test')
                                       for row in (*ref, *bulk)):
        parser.error('invalid synthetic roster')
    kube = lambda ns: ['kubectl', '--context', a.context, '-n', ns]
    result = compare(
        logical(kube(a.reference), a.prefix, ref, copy_reference=a.copy_reference),
        logical(kube(a.bulk), a.prefix, bulk, copy_reference=a.copy_reference, control=a.control))
    save(a.output, result)
    if result['verdict'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
