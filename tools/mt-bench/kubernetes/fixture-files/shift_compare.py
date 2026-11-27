"""Compare a clock-moved restore with a reference at the build anchor, leaf by leaf, without the restore's field list.

Each side's logical documents (the domain views plus sealed device-status days, server stamps and storage IDs removed) are read per tenant in roster
order. Documents are paired by a shift-invariant key (the document with every ISO-8601 UTC text and every number inside
the history window masked, then those values with the shift taken off). A paired leaf must be equal, or both be times
whose difference is exactly the shift. The report lists, per path, how many leaves moved and how many in-window values
did not; anything but a known non-time path among the unmoved ones fails.

    python3 shift_compare.py --reference-psql '<command>' --moved-psql '<command>' --prefix nsdemo \\
        --roster roster.json --shift-ms N --build-anchor-ms A --output report.json [--control]
`<command>` runs psql against one database and reads the query on stdin (docker exec -i ... or kubectl exec -i ...).
"""
import argparse
import collections
import datetime
import json
import re
import shlex
import subprocess
import sys

DOMAINS = ('entries', 'devicestatus', 'treatments', 'profile')
ISO = re.compile(r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,3})?Z$')
DAY_MS = 86_400_000
KNOWN_NOT_TIME = {'pumpId'}


def iso_ms(text):
    return round(datetime.datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp() * 1000)


def rows(command, prefix, domain, ids):
    values = ','.join("'" + i + "'::uuid" for i in ids)
    query = f"""COPY (SELECT b.ord, (d.doc - ARRAY['srvCreated','srvModified'] - '_id')::text
      FROM unnest(ARRAY[{values}]) WITH ORDINALITY b(id, ord)
      JOIN "{prefix}_{domain}"."{domain}" d ON d.tenant_id=b.id ORDER BY b.ord) TO STDOUT;"""
    proc = subprocess.Popen(shlex.split(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1 << 20)
    proc.stdin.write(query)
    proc.stdin.close()
    for line in proc.stdout:
        ordinal, doc = line.rstrip('\n').split('\t', 1)
        # COPY text format escapes backslashes; jsonb text holds no tab or newline.
        yield int(ordinal), json.loads(doc.replace('\\\\', '\\'))
    if proc.wait() != 0:
        raise SystemExit('psql failed for ' + domain)


def sealed(command, prefix, keys, ids):
    """Sealed device-status days (core lib/storage/devicestatus-days.js: zstd body, a header line, then each jsonb text)."""
    values = ','.join("'" + i + "'::uuid" for i in ids)
    query = f"""COPY (SELECT b.ord, encode(d.body, 'hex')
      FROM unnest(ARRAY[{values}]) WITH ORDINALITY b(id, ord)
      JOIN "{keys}".storage_tenant_keys k ON k.tenant_id=b.id
      JOIN "{prefix}_devicestatus".devicestatus_days d ON d.tenant=k.tenant_key ORDER BY b.ord, d.day) TO STDOUT;"""
    proc = subprocess.Popen(shlex.split(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1 << 20)
    proc.stdin.write(query)
    proc.stdin.close()
    for line in proc.stdout:
        ordinal, body = line.rstrip('\n').split('\t', 1)
        text = subprocess.run(['zstd', '-dcq'], input=bytes.fromhex(body), stdout=subprocess.PIPE, check=True).stdout.decode()
        lines = text.split('\n')
        header = json.loads(lines[0])
        if header.get('v') != 1 or len(header['k']) != len(lines) - 1:
            raise SystemExit('sealed body')
        for member in lines[1:]:
            doc = json.loads(member)
            for key in ('srvCreated', 'srvModified', '_id'):
                doc.pop(key, None)
            yield int(ordinal), doc
    if proc.wait() != 0:
        raise SystemExit('psql failed for sealed devicestatus')


def merged(*streams):
    """Tenant groups from several ordinal-ordered streams, combined per ordinal."""
    groups = [by_tenant(s) for s in streams]
    heads = [next(g, None) for g in groups]
    while any(h is not None for h in heads):
        ordinal = min(h[0] for h in heads if h is not None)
        docs = []
        for i, h in enumerate(heads):
            if h is not None and h[0] == ordinal:
                docs += h[1]
                heads[i] = next(groups[i], None)
        yield ordinal, docs


def by_tenant(stream):
    current, docs = None, []
    for ordinal, doc in stream:
        if ordinal != current and current is not None:
            yield current, docs
            docs = []
        current = ordinal
        docs.append(doc)
    if current is not None:
        yield current, docs


class Window:
    def __init__(self, anchor, shift):
        self.lo, self.hi, self.shift = anchor - 401 * DAY_MS, anchor + 101 * DAY_MS, shift

    def time(self, value, moved):
        """The instant of a time-like leaf (ISO text or an in-window number), with the shift taken off a moved side."""
        off = self.shift if moved else 0
        if isinstance(value, str) and ISO.match(value):
            ms = iso_ms(value)
            if self.lo + off <= ms <= self.hi + off:
                return ms - off
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and self.lo + off <= value <= self.hi + off:
            return value - off
        return None

    def key(self, doc, moved):
        times = []

        def mask(value):
            if isinstance(value, dict):
                return {k: mask(v) for k, v in value.items()}
            if isinstance(value, list):
                return [mask(v) for v in value]
            t = self.time(value, moved)
            if t is not None:
                times.append(t)
                return '<t>'
            return value
        masked = json.dumps(mask(doc), sort_keys=True, separators=(',', ':'))
        return masked, tuple(times)


def leaves(a, b, path, report, window):
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            report['mismatch'][path + '{keys}'] += 1
            return
        for k in a:
            leaves(a[k], b[k], path + '/' + k, report, window)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            report['mismatch'][path + '[len]'] += 1
            return
        for x, y in zip(a, b):
            leaves(x, y, path + '[]', report, window)
        return
    key = path.rsplit('/', 1)[-1]
    ref_time = window.time(a, False)
    if a == b:
        if ref_time is not None and window.shift:
            report['unmoved'][path] += 1
        return
    if ref_time is not None and type(a) is type(b):
        moved = iso_ms(b) if isinstance(b, str) and ISO.match(b) else b
        base = iso_ms(a) if isinstance(a, str) else a
        if isinstance(moved, (int, float)) and moved - base == window.shift:
            report['moved'][path] += 1
            return
    report['mismatch'][path] += 1
    report['examples'].append(path) if len(report['examples']) < 10 else None


def tenants(command, prefix, keys, domain, ids):
    if domain == 'devicestatus':
        return merged(rows(command, prefix, domain, ids), sealed(command, prefix, keys, ids))
    return by_tenant(rows(command, prefix, domain, ids))


def compare(reference, moved, prefix, ids, window, control=False, keys='nsdemo_storagekeys'):
    result = {}
    for domain in DOMAINS:
        report = {'moved': collections.Counter(), 'unmoved': collections.Counter(), 'mismatch': collections.Counter(), 'examples': []}
        counts = [0, 0]
        bad_tenants = set()
        left = tenants(reference, prefix, keys, domain, ids)
        right_iter = tenants(moved, prefix, keys, domain, ids)
        pending = next(right_iter, None)
        for ordinal, ref_docs in left:
            while pending is not None and pending[0] < ordinal:
                bad_tenants.add(pending[0])
                pending = next(right_iter, None)
            moved_docs = pending[1] if pending is not None and pending[0] == ordinal else []
            if pending is not None and pending[0] == ordinal:
                pending = next(right_iter, None)
            if control and domain == 'entries' and ordinal == 1 and moved_docs:
                moved_docs[0] = {k: v for k, v in moved_docs[0].items() if k != 'sgv'}
            counts[0] += len(ref_docs)
            counts[1] += len(moved_docs)
            if len(ref_docs) != len(moved_docs):
                bad_tenants.add(ordinal)
                continue
            before = sum(report['mismatch'].values())
            a = sorted(ref_docs, key=lambda d: window.key(d, False))
            b = sorted(moved_docs, key=lambda d: window.key(d, True))
            for x, y in zip(a, b):
                leaves(x, y, '', report, window)
            if sum(report['mismatch'].values()) != before:
                bad_tenants.add(ordinal)
        while pending is not None:
            bad_tenants.add(pending[0])
            pending = next(right_iter, None)
        unexpected = sorted(p for p in report['unmoved'] if p.rsplit('/', 1)[-1] not in KNOWN_NOT_TIME)
        result[domain] = {'referenceDocuments': counts[0], 'movedDocuments': counts[1], 'mismatchedTenants': len(bad_tenants),
                          'firstMismatches': sorted(bad_tenants)[:10], 'movedLeaves': dict(sorted(report['moved'].items())),
                          'unmovedInWindowLeaves': dict(sorted(report['unmoved'].items())), 'unexpectedUnmovedPaths': unexpected,
                          'mismatchedLeaves': dict(sorted(report['mismatch'].items())), 'examples': report['examples']}
    verdict = 'PASS' if all(r['mismatchedTenants'] == 0 and not r['unexpectedUnmovedPaths'] for r in result.values()) else 'FAIL'
    return {'verdict': verdict, 'shiftMs': window.shift, 'collections': result}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--reference-psql', required=True)
    p.add_argument('--moved-psql', required=True)
    p.add_argument('--prefix', default='nsdemo')
    p.add_argument('--storage-keys', default='nsdemo_storagekeys')
    p.add_argument('--roster', required=True, help='JSON list of {id, host}; compared in host order')
    p.add_argument('--shift-ms', type=int, required=True)
    p.add_argument('--build-anchor-ms', type=int, required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--control', action='store_true', help='Remove one sgv on the moved side; the entries comparison must fail')
    a = p.parse_args()
    roster = json.load(open(a.roster))
    ids = [r['id'] for r in sorted(roster, key=lambda r: r['host'])]
    result = compare(a.reference_psql, a.moved_psql, a.prefix, ids, Window(a.build_anchor_ms, a.shift_ms), a.control, a.storage_keys)
    with open(a.output, 'x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    print(json.dumps({'verdict': result['verdict'], **{d: {k: r[k] for k in ('referenceDocuments', 'mismatchedTenants', 'unexpectedUnmovedPaths')}
                                                          for d, r in result['collections'].items()}}))
    sys.exit(0 if result['verdict'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
