"""Validate and identify the full-count restore proof the paid launcher requires before it buys nodes.

Two proof shapes:

- **fixture files** (the current path): the LOADED receipt `fixture-files/restore.cjs` prints, for one built fixture
  directory restored at the case's tenant count and COPY streams. The folder holds `receipt.json` (or
  `loaded-receipt.json` from `fixture-files/run.py --load-only`), that fixture's `MANIFEST.json`, and `tool-image` (the
  tool image the restore ran, written by `restore-local.sh`). Counts, seeded tenants, catalogue and history come from
  the MANIFEST, which must be the one the receipt restored (`fixture.manifestSha256`). `bind_files` then ties the proof
  to the case: the builder receipt's manifest, tool image and catalogue, the case's streams and history.
- **Lane C's historical prepaid proof** (document or lean J6 layout, `expected-counts.json` beside the folder): a lean
  receipt must show the lean load (that namespace, minimal WAL, COPY FREEZE, one stream); a document receipt carries
  none of those."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

DOMAINS = {'entries', 'devicestatus', 'treatments', 'profile'}
LEDGERS = DOMAINS | {'clock', 'control', 'eval_checkpoint'}
LEAN_DOMAINS = {'entries', 'treatments'}
LEAN_RECEIPT = ('storageKeysNamespace', 'walLevel', 'copyFreeze')


def read(path):
    return json.loads(path.read_bytes())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def digest(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def layout(inputs, inventory, attestation):
    """'lean' or 'document', refusing a binding or receipt that mixes them."""
    keys = inputs.get('storageKeysNamespace')
    require(keys == inventory.get('storageKeysNamespace'), 'PREPAID_FIXTURE_LAYOUT_BINDING')
    if keys is None:
        require(not any(key in attestation for key in LEAN_RECEIPT), 'PREPAID_FIXTURE_LAYOUT_RECEIPT')
        return 'document'
    settings = inputs.get('postgresSettings', {})
    require(isinstance(keys, str) and keys and settings.get('wal_level') == 'minimal'
            and str(settings.get('max_wal_senders')) == '0', 'PREPAID_FIXTURE_LEAN_BINDING')
    require(attestation.get('storageKeysNamespace') == keys and attestation.get('walLevel') == 'minimal'
            and attestation.get('copyFreeze') is True and attestation.get('streams') == 1, 'PREPAID_FIXTURE_LEAN_LOAD')
    return 'lean'


def files_proof(folder, receipt, attestation):
    """A fixture-files restore receipt, checked against the MANIFEST it restored."""
    manifest_path = folder / 'MANIFEST.json'
    data = manifest_path.read_bytes()
    manifest = json.loads(data)
    fixture = attestation['fixture']
    require(attestation['version'] == 1 and attestation['status'] == 'LOADED', 'FIXTURE_PROOF_STATUS')
    require(hashlib.sha256(data).hexdigest() == fixture['manifestSha256'] and manifest['keySha256'] == fixture['keySha256'],
            'FIXTURE_PROOF_MANIFEST')
    key = manifest['key']
    tenants = key['tenants']
    require(attestation['tenants'] == tenants and attestation['seededTenants'] == manifest['seededTenants'],
            'FIXTURE_PROOF_TENANT_COUNT')
    counts = manifest['documents']
    collections = attestation['collections']
    require(set(collections) == DOMAINS == set(counts)
            and all(collections[name]['documents'] == counts[name] for name in DOMAINS)
            and attestation['documents'] == sum(counts.values()), 'FIXTURE_PROOF_DOCUMENT_COUNT')
    require(attestation['dataChecksums'] == 'on' and attestation['catalogue'] == key['catalogue']
            and set(key['catalogue']) >= LEDGERS and all(digest(v) for v in key['catalogue'].values()),
            'FIXTURE_PROOF_CATALOGUE')
    history = attestation['history']
    require({k: v for k, v in history.items() if k != 'anchorUnixMs'} == key['generator']
            and 0 < history['anchorUnixMs'] <= attestation['pendingAtMs'], 'FIXTURE_PROOF_HISTORY')
    require(all(re.fullmatch(r'[0-9a-f]{40}', str(attestation['source'].get(k))) for k in ('core', 'deploy', 'harness')),
            'FIXTURE_PROOF_SOURCE')
    keys = key['layout'].get('storageKeysNamespace')
    require(attestation.get('storageKeysNamespace') == keys, 'FIXTURE_PROOF_LAYOUT')
    isolation = attestation['isolation']
    require(isolation['login'] == 'api' and isolation['populatedControl'] is True and isolation['scopes'] == 2
            and isolation['foreignRows'] == isolation['unboundRows'] == 0, 'PREPAID_FIXTURE_ISOLATION')
    require(seconds(attestation['loadSeconds']), 'PREPAID_FIXTURE_LOAD_TIME')
    for name, row in collections.items():
        require(row['witnesses'] == tenants and row['indexes'] and row['rebuiltIndexes'] > 0 and row['files'] >= 1
                and digest(row['sha256']) and digest(row['contentSha256']), f'PREPAID_FIXTURE_INDEX_WITNESS:{name}')
        seal = row.get('seal')
        if seal is not None:
            require(seal['hot'] + seal['sealedDocuments'] == row['documents'], f'FIXTURE_PROOF_SEAL_CENSUS:{name}')
    # Cleanup: a Kubernetes restore leaves absence.json; a local restore (restore-local.sh) removes its database
    # container unless FIXTURE_KEEP kept it, which it records in `container`.
    absence = folder / 'absence.json'
    if absence.exists():
        retired = read(absence)
        require(retired['absent'] is True and retired.get('namespace') == attestation.get('namespace'), 'PREPAID_FIXTURE_CLEANUP')
    else:
        retired = {'absent': True, 'namespace': None, 'local': True}
        require(not (folder / 'container').exists() and 'namespace' not in attestation, 'PREPAID_FIXTURE_CLEANUP')
    tool = (folder / 'tool-image').read_text().strip()
    require(re.fullmatch(r'[^\s@]+@sha256:[0-9a-f]{64}', tool), 'FIXTURE_PROOF_TOOL_IMAGE')
    request = folder / 'request.json'
    run_id = attestation.get('runId') or (read(request).get('runId') if request.exists() else None) or 'local'
    return ({'case': run_id, 'fixtureStatus': 'LOADED', 'storageLayout': 'lean' if keys else 'document',
             'receipt': str(receipt), 'cleanup': str(absence if absence.exists() else folder), 'verifiedAbsence': True,
             'kind': 'fixture-files', 'manifestSha256': fixture['manifestSha256'], 'toolImage': tool,
             'streams': attestation['streams'], 'walLevel': attestation.get('walLevel')}, attestation, retired)


def bind_files(admitted, receipt, builder, options, history):
    """The fixture-files proof is the case's: the builder receipt's fixture (MANIFEST digest, key, tool image) and the
    case's COPY streams and history; the restored catalogue is the builder's. A Kubernetes restore also names the fixture
    image it pulled."""
    require(admitted.get('kind') == 'fixture-files', 'FIXTURE_PROOF_KIND')
    require(receipt['fixture']['manifestSha256'] == builder['manifestSha256'] == admitted['manifestSha256']
            and receipt['fixture']['keySha256'] == builder['keySha256'], 'PREPAID_FIXTURE_CANDIDATE_MISMATCH:manifest')
    require(admitted['toolImage'] == builder['toolImage'] and builder['reference'] == options['image'],
            'PREPAID_FIXTURE_CANDIDATE_MISMATCH:image')
    require('image' not in receipt or receipt['image'] == options['image'], 'PREPAID_FIXTURE_CANDIDATE_MISMATCH:image')
    require(receipt['streams'] == options['streams'], 'PREPAID_FIXTURE_CANDIDATE_MISMATCH:streams')
    # Keyed by what the fixture depends on, not by commits (brittle-check-removal): the restored catalogue ledgers are the
    # builder's (the MANIFEST's catalogue is checked against the restore in files_proof).
    require(receipt['catalogue'] == builder['catalogue'], 'PREPAID_FIXTURE_CANDIDATE_MISMATCH:catalogue')
    observed = {k: v for k, v in receipt['history'].items() if k != 'anchorUnixMs'}
    require(observed == {k: v for k, v in history.items() if k != 'anchorUnixMs'}, 'PREPAID_FIXTURE_CANDIDATE_MISMATCH:history')


def validate(folder):
    folder = folder.resolve()
    captured = folder / 'loaded-receipt.json'
    receipt = next((folder / n for n in ('loaded-receipt.json', 'fixture-receipt.json', 'receipt.json')
                    if (folder / n).exists()), folder / 'fixture-receipt.json')
    if 'fixture' in read(receipt):
        return files_proof(folder, receipt, read(receipt))
    cleanup = folder / 'absence.json'
    attestation, retired = read(receipt), read(cleanup)
    inventory = read(folder / 'inventory.json')
    inputs = read(folder / 'inputs.json')
    source = read(folder / 'source.json')
    # The tenant count is the proof's own binding; run.py preflight requires it to equal the case's.
    tenants = inputs['tenantCount']
    expected = read(folder.parent / 'expected-counts.json')['full%dk' % (tenants // 1000)]
    status = attestation['status']
    require(retired['absent'] is True
            and retired['namespace'] == inventory['namespace'] == inputs['namespace']
            and retired['runId'] == inventory['runId'] == inputs['runId'],
            'PREPAID_FIXTURE_CLEANUP')
    require(attestation['namespaceUid'] and attestation['postgresPodUid'] and attestation['observedImageId'],
            'PREPAID_FIXTURE_JOB_BINDING')
    if receipt == captured:
        binding = read(folder / 'loaded-capture-binding.json')
        require(status == 'LOADED' and attestation['builderPodUid'] and attestation['jobCompletedAt']
                and attestation['namespace'] == inventory['namespace'] and attestation['runId'] == inventory['runId']
                and all(binding[key] and binding[key] == attestation[key]
                        for key in ('namespace', 'runId', 'namespaceUid', 'postgresPodUid', 'jobUid', 'jobStartedAt')),
                'PREPAID_FIXTURE_CAPTURE_BINDING')
    if retired.get('namespaceUid') is not None:
        require(attestation['namespaceUid'] == retired['namespaceUid'], 'PREPAID_FIXTURE_NAMESPACE_UID')
    require(attestation['version'] == 1 and status in ('LOADED', 'VERIFIED'), 'PREPAID_FIXTURE_STATUS')
    require(attestation['tenants'] == attestation['seededTenants'] == inputs['tenantCount'] == tenants,
            'PREPAID_FIXTURE_TENANT_COUNT')
    require(attestation['source'] == source
            and source['core'] == inputs['sourceCommit'] == inventory['sourceCommit']
            and source['deploy'] == inputs['imageDeployCommit'] == inventory['imageDeployCommit'],
            'PREPAID_FIXTURE_SOURCE')
    history = attestation['history']
    require({key: value for key, value in history.items() if key != 'anchorUnixMs'} == read(folder / 'spec.json')
            and 0 < history['anchorUnixMs'] <= attestation['pendingAtMs'], 'PREPAID_FIXTURE_HISTORY')
    storage = layout(inputs, inventory, attestation)
    collections = attestation['collections']
    actual = {key: row['documents'] for key, row in collections.items()}
    require(set(collections) == DOMAINS and actual == expected['collections']
            and attestation['documents'] == expected['documents'] == sum(actual.values()),
            'PREPAID_FIXTURE_DOCUMENT_COUNT')
    require(attestation['dataChecksums'] == 'on' and set(attestation['catalogue']) == LEDGERS
            and all(digest(value) for value in attestation['catalogue'].values()), 'PREPAID_FIXTURE_CHECKSUMS')
    isolation = attestation['isolation']
    require(isolation['login'] == 'api' and isolation['populatedControl'] is True and isolation['scopes'] == 2
            and isolation['foreignRows'] == isolation['unboundRows'] == 0, 'PREPAID_FIXTURE_ISOLATION')
    require(seconds(attestation['loadSeconds']) and seconds(attestation['jobSeconds']), 'PREPAID_FIXTURE_LOAD_TIME')
    for name, row in collections.items():
        require(row['witnesses'] == tenants and row['indexes'] and row['rebuiltIndexes'] > 0
                and digest(row['sha256']) and digest(row['contentSha256']), f'PREPAID_FIXTURE_INDEX_WITNESS:{name}')
        shards = row['shards']
        require(seconds(row['copySeconds']) and seconds(row['indexSeconds'])
                and len(shards) == attestation['streams']
                and sum(shard['tenants'] for shard in shards) == tenants
                and sum(shard['documents'] for shard in shards) == row['documents']
                and all(seconds(shard['copySeconds']) for shard in shards), f'PREPAID_FIXTURE_LOAD_SHARDS:{name}')
        if storage == 'lean' and name in LEAN_DOMAINS:
            require(any(index.startswith(name + '_') for index in row['indexes']), f'PREPAID_FIXTURE_LEAN_INDEX:{name}')
    if status == 'VERIFIED':
        catchup = attestation['catchUp']
        final = catchup['samples'][-1]
        require(catchup['verdict'] == 'CAUGHT_UP' and final['tenants'] == tenants and final['pending'] == 0,
                'PREPAID_FIXTURE_VERIFIED_CATCHUP')
    return ({'case': inventory['runId'], 'fixtureStatus': status, 'storageLayout': storage, 'receipt': str(receipt),
             'cleanup': str(cleanup), 'verifiedAbsence': True}, attestation, retired)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    evidence, _, _ = validate(args.folder)
    print(json.dumps(evidence, indent=2))

