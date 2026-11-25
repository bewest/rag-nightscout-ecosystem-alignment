"""Run and bind a fresh COPY fixture before the native load is released."""
import json
import re
import subprocess
import sys
from pathlib import Path

import populated_history


FIELDS = {'image', 'imageId', 'streams', 'loadSeconds', 'catchupSeconds', 'millicpu', 'memoryMiB',
          'storageClass', 'postgresGiB'}
COLLECTIONS = {'entries', 'treatments', 'devicestatus', 'profile'}
DIGEST = r'sha256:[0-9a-f]{64}'
OVERHEAD_SECONDS = 60


def validate(options, profile, namespace_prefix):
    def seconds(key, low):
        return type(options[key]) is int and low <= options[key] <= 3600
    if not (isinstance(options, dict) and set(options) == FIELDS
            and re.fullmatch(r'[^\s@]+@' + DIGEST, options['image'])
            and re.fullmatch(DIGEST, options['imageId'])
            and type(options['streams']) is int and 1 <= options['streams'] <= profile['population']['provisionedTenants']
            and seconds('loadSeconds', 1) and seconds('catchupSeconds', 31)
            and all(type(options[key]) is int and options[key] > 0 for key in ('millicpu', 'memoryMiB', 'postgresGiB'))
            and re.fullmatch(r'[a-z0-9][a-z0-9.-]{0,62}', options['storageClass'])
            and profile['history'].get('mode') == populated_history.MODE_LOOPING_V2
            and not {'continuation', 'unseededTailTenants'}.intersection(profile['history'])
            and namespace_prefix == 'ns-synth-'):
        raise ValueError('K8S_FRESH_COPY_CONFIGURATION')
    return options


def claims(options, default_sizes):
    return {'mode': 'seed', 'storageClass': options['storageClass'],
            'sizes': dict(default_sizes, postgres=f"{options['postgresGiB']}Gi")}


def grant(options):
    return {'seconds': options['loadSeconds'] + options['catchupSeconds'] + OVERHEAD_SECONDS,
            'writer': 'fresh-copy', 'loadSeconds': options['loadSeconds'],
            'catchupSeconds': options['catchupSeconds'], 'overheadSeconds': OVERHEAD_SECONDS}


def identity(kubectl, expected_run):
    def get(kind, name):
        raw = subprocess.check_output([*kubectl, 'get', kind, name, '-o', 'json'], timeout=15)
        return json.loads(raw)['metadata']
    namespace = get('namespace', kubectl[kubectl.index('-n') + 1])
    postgres = get('pod', 'postgres-0')
    for item in (namespace, postgres):
        if item.get('labels', {}).get('nightscout.org/run-id') != expected_run or item.get('deletionTimestamp'):
            raise ValueError('K8S_FRESH_COPY_OWNERSHIP')
    return namespace['uid'], postgres['uid']


def verified(receipt, options, profile, source, uids, work_until, *, clock=None):
    history = receipt['history']
    spec = profile['history']
    if not (receipt.get('version') == 1 and receipt.get('status') == 'VERIFIED'
            and receipt['source'] == source
            and (receipt['namespaceUid'], receipt['postgresPodUid']) == uids
            and receipt['image'] == options['image']
            and receipt['observedImageId'].split('@')[-1].removeprefix('containerd://').removeprefix('docker://')
                in (options['imageId'], options['image'].rsplit('@', 1)[1])
            and receipt['streams'] == options['streams']
            and receipt['tenants'] == receipt['seededTenants'] == profile['population']['provisionedTenants']
            and receipt['documents'] > 0 and set(receipt['collections']) == COLLECTIONS
            and receipt['documents'] == sum(row['documents'] for row in receipt['collections'].values())
            and all(row['witnesses'] > 0 for row in receipt['collections'].values())
            and receipt['catalogue'] and receipt['dataChecksums'] == 'on'
            and receipt['isolation']['populatedControl'] is True
            and receipt['isolation']['unboundRows'] == receipt['isolation']['foreignRows'] == 0
            and receipt['catchUp']['verdict'] == 'CAUGHT_UP'
            and receipt['catchUp']['samples'][-1]['tenants'] == receipt['tenants']
            and receipt['catchUp']['samples'][-1]['pending'] == 0
            and {k: v for k, v in history.items() if k != 'anchorUnixMs'} ==
                {k: v for k, v in spec.items() if k != 'anchorUnixMs'}):
        raise ValueError('K8S_FRESH_COPY_RECEIPT_MISMATCH')
    clock_override = {} if clock is None else {'now': clock}
    return populated_history.restored(history, work_until, populated_history.window(profile['workload']), **clock_override)


def run(execute, options, profile, inventory, roster, source, completion, context, runtime):
    """The builder writes its receipt beside the other controller evidence."""
    builder = Path(__file__).parent / 'bulk-fixture' / 'run.py'
    spec = runtime / 'fresh-copy-spec.json'
    pins = runtime / 'fresh-copy-source.json'
    output = runtime / 'fresh-copy-receipt.json'
    spec.write_text(json.dumps({k: v for k, v in profile['history'].items() if k != 'anchorUnixMs'}))
    pins.write_text(json.dumps(source))
    execute('fresh-copy', [sys.executable, '-B', builder, '--context', context, '--inventory', inventory,
                           '--roster', roster, '--spec', spec, '--source', pins, '--output', output,
                           '--image', options['image'], '--streams', options['streams'],
                           '--consumer', completion['consumer'], '--load-timeout', options['loadSeconds'],
                           '--catchup-timeout', options['catchupSeconds'], '--cpu', '%dm' % options['millicpu'],
                           '--memory', '%dMi' % options['memoryMiB']], grant(options)['seconds'])
    return json.loads(output.read_bytes())
