"""Validate and identify Lane C's finished full-count prepaid proof."""
import argparse
import json
import math
from pathlib import Path
import re

TENANTS = 10000
DOMAINS = {'entries', 'devicestatus', 'treatments', 'profile'}
LEDGERS = DOMAINS | {'clock', 'control', 'eval_checkpoint'}


def read(path):
    return json.loads(path.read_bytes())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def digest(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def validate(folder):
    folder = folder.resolve()
    captured = folder / 'loaded-receipt.json'
    receipt = captured if captured.exists() else folder / 'fixture-receipt.json'
    cleanup = folder / 'absence.json'
    attestation, retired = read(receipt), read(cleanup)
    inventory = read(folder / 'inventory.json')
    inputs = read(folder / 'inputs.json')
    source = read(folder / 'source.json')
    expected = read(folder.parent / 'expected-counts.json')['full10k']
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
    require(attestation['tenants'] == attestation['seededTenants'] == inputs['tenantCount'] == TENANTS,
            'PREPAID_FIXTURE_TENANT_COUNT')
    require(attestation['source'] == source
            and source['core'] == inputs['sourceCommit'] == inventory['sourceCommit']
            and source['deploy'] == inputs['imageDeployCommit'] == inventory['imageDeployCommit'],
            'PREPAID_FIXTURE_SOURCE')
    history = attestation['history']
    require({key: value for key, value in history.items() if key != 'anchorUnixMs'} == read(folder / 'spec.json')
            and 0 < history['anchorUnixMs'] <= attestation['pendingAtMs'], 'PREPAID_FIXTURE_HISTORY')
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
        require(row['witnesses'] == TENANTS and row['indexes'] and row['rebuiltIndexes'] > 0
                and digest(row['sha256']) and digest(row['contentSha256']), f'PREPAID_FIXTURE_INDEX_WITNESS:{name}')
        shards = row['shards']
        require(seconds(row['copySeconds']) and seconds(row['indexSeconds'])
                and len(shards) == attestation['streams']
                and sum(shard['tenants'] for shard in shards) == TENANTS
                and sum(shard['documents'] for shard in shards) == row['documents']
                and all(seconds(shard['copySeconds']) for shard in shards), f'PREPAID_FIXTURE_LOAD_SHARDS:{name}')
    if status == 'VERIFIED':
        catchup = attestation['catchUp']
        final = catchup['samples'][-1]
        require(catchup['verdict'] == 'CAUGHT_UP' and final['tenants'] == TENANTS and final['pending'] == 0,
                'PREPAID_FIXTURE_VERIFIED_CATCHUP')
    return ({'case': inventory['runId'], 'fixtureStatus': status, 'receipt': str(receipt),
             'cleanup': str(cleanup), 'verifiedAbsence': True}, attestation, retired)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    evidence, _, _ = validate(args.folder)
    print(json.dumps(evidence, indent=2))

