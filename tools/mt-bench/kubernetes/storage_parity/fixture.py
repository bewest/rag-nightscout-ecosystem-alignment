#!/usr/bin/env python3
"""Make one nested HTTP seed stream from the pinned synthetic uploader model."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HARNESS = Path('/mnt/data/nightscout-workspace/worktrees/alignment/downstream-harness-20261124')
PIN = 'e40134fdddf4e67f5290967db8dbc35463ae93fb'
KINDS = ('loop', 'trio', 'aaps', 'cgm')
LONG_DEPTHS = (30, 60)
DEFAULT_LONG_DAYS = 60
BATCH = 288
DAY_MS = 86_400_000


def canonical(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode()


def event_ms(collection, doc):
    if collection == 'entries':
        return doc['date']
    value = datetime.fromisoformat(doc['created_at'])
    return round(value.timestamp() * 1000)


def model():
    def git(*args):
        return subprocess.check_output(['git', '-C', HARNESS, *args], text=True).strip()
    if git('rev-parse', 'HEAD') != PIN or git('status', '--porcelain'):
        raise ValueError('Harness source mismatch. Resume after confirming the owner pin.')
    sys.path.insert(0, str(HARNESS / 'tools/mt-bench/m7-joined'))
    import looping_history_v2
    return looping_history_v2


def generate(anchor, replicates, output, long_days):
    depths = (2, 14, long_days)
    stream_model = model()
    roster_size = len(KINDS) * replicates
    if replicates < 1:
        raise ValueError('Uploader replication count must be positive')
    for seed in range(20261121, 20262121):
        spec = stream_model.default_spec(anchor, seed=seed, cgmOnlyPercent=25,
                                         phaseSpreadMs=299_000, historyDays=depths[-1])
        candidates = defaultdict(list)
        for ordinal, role in enumerate(stream_model.roles(spec, roster_size)):
            kind = 'cgm' if role == 'cgm-only' else stream_model.kind(spec, ordinal)
            candidates[kind].append(ordinal)
        if all(len(candidates[kind]) == replicates for kind in KINDS):
            break
    else:
        raise ValueError('Uploader model did not supply the requested balanced roster')
    make = stream_model.tenant_factory(spec, roster_size)
    ordinals = [ordinal for kind in KINDS for ordinal in candidates[kind]]
    roster = []
    totals = defaultdict(Counter)
    common_hash = hashlib.sha256()
    whole_hash = hashlib.sha256()
    batches = 0
    output.mkdir(mode=0o700)
    with (output / 'arrivals.jsonl').open('xb') as handle:
        for ordinal in ordinals:
            tenant = make(ordinal)
            slot = len(roster)
            roster.append(dict(slot=slot, ordinal=ordinal, kind=tenant.kind, hasProfile=tenant.has_profile))
            for route, docs in stream_model.seed_requests(tenant):
                collection = route.rsplit('/', 1)[1]
                groups = defaultdict(list)
                for doc in docs:
                    if collection == 'profile':
                        depth = depths[0]
                    else:
                        event = event_ms(collection, doc)
                        depth = next(d for d in depths if anchor - d * DAY_MS < event <= anchor + 2_000)
                    groups[depth].append(doc)
                arrival_order = depths if collection == 'profile' else tuple(reversed(depths))
                for depth in arrival_order:
                    rows = groups[depth]
                    limit = 1 if collection == 'profile' else BATCH
                    parts = stream_model.v1._batches(rows, limit, stream_model.SEED_BODY_MAX_BYTES)
                    for part in parts:
                        payload = part[0] if collection == 'profile' else part
                        body = canonical(payload)
                        batch = canonical(dict(sequence=batches, slot=slot, minDays=depth, route=route,
                                               bodySha256=hashlib.sha256(body).hexdigest(), body=payload)) + b'\n'
                        if len(body) > stream_model.SEED_BODY_MAX_BYTES:
                            raise ValueError(f'Fixture batch exceeds runner body limit at sequence {batches}')
                        handle.write(batch)
                        whole_hash.update(batch)
                        if depth == depths[0]:
                            common_hash.update(batch)
                        batches += 1
                        for d in depths:
                            if d >= depth:
                                totals[slot][d, collection, 'documents'] += len(part)
                                totals[slot][d, collection, 'requestBodyBytes'] += len(body)
    for row in roster:
        row['counts'] = {d: {k: {metric: totals[row['slot']][d, k, metric]
                                          for metric in ('documents', 'requestBodyBytes')}
                             for k in ('entries', 'devicestatus', 'treatments', 'profile')} for d in depths}
    manifest = dict(harness=PIN, spec=spec, depths=depths, profilePolicy='fixed generated profile prelude for all history depths',
                    batches=batches, arrivalSha256=whole_hash.hexdigest(), recentSha256=common_hash.hexdigest(),
                    tenants=roster)
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    verify(output)


def verify(directory):
    manifest = json.loads((directory / 'manifest.json').read_text())
    sizes = tuple(manifest['depths'])
    if manifest['harness'] != PIN or len(sizes) != 3 or sizes[:2] != (2, 14) or sizes[-1] not in LONG_DEPTHS:
        raise ValueError('Fixture manifest pin or depth mismatch')
    whole, recent = hashlib.sha256(), hashlib.sha256()
    depth_hashes = {d: hashlib.sha256() for d in sizes}
    counts = Counter()
    seen = 0
    roster = {tenant['slot']: tenant for tenant in manifest['tenants']}
    with (directory / 'arrivals.jsonl').open('rb') as handle:
        for seen, line in enumerate(handle, 1):
            batch = json.loads(line)
            if (batch['sequence'] != seen - 1 or batch['slot'] not in roster or batch['minDays'] not in sizes
                    or hashlib.sha256(canonical(batch['body'])).hexdigest() != batch['bodySha256']):
                raise ValueError(f'Arrival sequence/content mismatch at line {seen}')
            whole.update(line)
            min_days = batch['minDays']
            collection = batch['route'].rsplit('/', 1)[1]
            docs = [batch['body']] if collection == 'profile' else batch['body']
            if not docs:
                raise ValueError(f'Empty arrival batch at line {seen}')
            if collection != 'profile':
                anchor = manifest['spec']['anchorUnixMs']
                for doc in docs:
                    stamp = event_ms(collection, doc)
                    if not anchor - min_days * DAY_MS < stamp <= anchor + 2_000:
                        raise ValueError(f'Event outside announced depth at line {seen}')
                    previous = sizes[sizes.index(min_days) - 1] if min_days != sizes[0] else 0
                    if previous and stamp > anchor - previous * DAY_MS:
                        raise ValueError(f'Recent upload inside older increment at line {seen}')
            if min_days == sizes[0]:
                recent.update(line)
            for depth in sizes:
                if depth >= min_days:
                    depth_hashes[depth].update(line)
                    counts[batch['slot'], depth, collection] += len(docs)
    if (seen, whole.hexdigest(), recent.hexdigest()) != (manifest['batches'], manifest['arrivalSha256'], manifest['recentSha256']):
        raise ValueError('Arrival stream or common recent digest mismatch')
    for tenant in roster.values():
        for depth, collections in tenant['counts'].items():
            for collection, metrics in collections.items():
                if counts[tenant['slot'], int(depth), collection] != metrics['documents']:
                    raise ValueError('Authored row census mismatch')
    return dict(batches=seen, recentSha256=recent.hexdigest(),
                depthSha256={d: h.hexdigest() for d, h in depth_hashes.items()},
                documents={d: sum(n for (_, depth, _), n in counts.items() if d == depth) for d in sizes})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--anchor-ms', type=int)
    parser.add_argument('--replicates', type=int, default=2)
    parser.add_argument('--long-days', type=int, choices=LONG_DEPTHS, default=DEFAULT_LONG_DAYS)
    args = parser.parse_args()
    if args.anchor_ms is not None:
        generate(args.anchor_ms, args.replicates, args.directory, args.long_days)
    print(json.dumps(verify(args.directory), indent=2))


if __name__ == '__main__':
    main()
