"""Restore and bind a built fixture (fixture-files, decision fixture-files-per-catalogue) before the native load is released.

`image` is the fixture image: the selected application image, the restore tool and one built fixture directory whose
key (generator spec without its anchor, roster size, layout and catalogue ledgers) the restore checks against the
commissioned database. `streams` is the number of fixture files copied at once."""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import populated_history


FIELDS = {'image', 'imageId', 'streams', 'loadSeconds', 'millicpu', 'memoryMiB',
          'storageClass', 'postgresGiB'}
COLLECTIONS = {'entries', 'treatments', 'devicestatus', 'profile'}
DIGEST = r'sha256:[0-9a-f]{64}'
OVERHEAD_SECONDS = 60


def validate(options, profile, namespace_prefix):
    if not (isinstance(options, dict) and set(options) == FIELDS
            and re.fullmatch(r'[^\s@]+@' + DIGEST, options['image'])
            and re.fullmatch(DIGEST, options['imageId'])
            and type(options['streams']) is int and 1 <= options['streams'] <= profile['population']['provisionedTenants']
            and all(type(options[key]) is int and options[key] > 0
                    for key in ('loadSeconds', 'millicpu', 'memoryMiB', 'postgresGiB'))
            and re.fullmatch(r'[a-z0-9][a-z0-9.-]{0,62}', options['storageClass'])
            and profile['history'].get('mode') == populated_history.MODE_LOOPING_V2
            and 'continuation' not in profile['history']
            and profile['workload'].get('catchupGate') is not None
            and namespace_prefix == 'ns-synth-'):
        raise ValueError('K8S_FRESH_COPY_CONFIGURATION')
    return options


def claims(options, default_sizes):
    return {'mode': 'seed', 'storageClass': options['storageClass'],
            'sizes': dict(default_sizes, postgres=f"{options['postgresGiB']}Gi")}


def grant(options):
    return {'seconds': options['loadSeconds'] + OVERHEAD_SECONDS, 'writer': 'fresh-copy',
            'loadSeconds': options['loadSeconds'], 'overheadSeconds': OVERHEAD_SECONDS}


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


def loaded(receipt, options, profile, source, uids, work_until, *, clock=None):
    history = receipt['history']
    spec = profile['history']
    def duration(value):
        return type(value) in (int, float) and math.isfinite(value) and value > 0

    if not (receipt.get('version') == 1 and receipt.get('status') == 'LOADED'
            and receipt['source'] == source
            and (receipt['namespaceUid'], receipt['postgresPodUid']) == uids
            and receipt['image'] == options['image']
            and receipt['observedImageId'].split('@')[-1].removeprefix('containerd://').removeprefix('docker://')
                in (options['imageId'], options['image'].rsplit('@', 1)[1])
            and receipt['streams'] == options['streams']
            and receipt['tenants'] == profile['population']['provisionedTenants']
            # The import cohort (H9b) is the commissioned, empty tail: exactly that many tenants carry no history.
            and receipt['seededTenants'] == receipt['tenants'] - spec.get('unseededTailTenants', 0)
            and receipt['documents'] > 0 and set(receipt['collections']) == COLLECTIONS
            and receipt['documents'] == sum(row['documents'] for row in receipt['collections'].values())
            and duration(receipt['jobSeconds']) and duration(receipt['loadSeconds'])
            and receipt.get('jobRetired') is True
            and all(row['witnesses'] == receipt['tenants'] and row['indexes']
                    and re.fullmatch('[0-9a-f]{64}', row['sha256'])
                    and re.fullmatch('[0-9a-f]{64}', row['contentSha256'])
                    and duration(row['copySeconds']) and duration(row['indexSeconds'])
                    for row in receipt['collections'].values())
            and receipt['catalogue'] and receipt['dataChecksums'] == 'on'
            and re.fullmatch('[0-9a-f]{64}', str(receipt.get('fixture', {}).get('manifestSha256')))
            and type(receipt['fixture'].get('shiftMs')) is int and receipt['fixture']['shiftMs'] >= 0
            and receipt['isolation']['populatedControl'] is True
            and receipt['isolation']['unboundRows'] == receipt['isolation']['foreignRows'] == 0
            and type(receipt['pendingAtMs']) is int and receipt['pendingAtMs'] >= history['anchorUnixMs']
            and {k: v for k, v in history.items() if k != 'anchorUnixMs'} ==
                {k: v for k, v in spec.items() if k != 'anchorUnixMs'}):
        raise ValueError('K8S_FRESH_COPY_RECEIPT_MISMATCH')
    clock_override = {} if clock is None else {'now': clock}
    return populated_history.restored(history, work_until, populated_history.window(profile['workload']), **clock_override)


def require_catchup(record, tenants):
    samples = record['samples']
    closing = next((s for s in samples if s['readAtMs'] == record.get('caughtUpAtMs')), None)
    if not (record.get('verdict') == 'CAUGHT_UP' and closing and closing['tenants'] == tenants
            and closing['pending'] == closing['overdue'] == 0):
        raise ValueError('K8S_FRESH_COPY_CATCHUP_ROSTER')


def run(execute, options, profile, inventory, roster, source, completion, context, runtime):
    """The restore Job writes its receipt beside the other controller evidence."""
    builder = Path(__file__).parent / 'fixture-files' / 'run.py'
    spec = runtime / 'fresh-copy-spec.json'
    pins = runtime / 'fresh-copy-source.json'
    output = runtime / 'fresh-copy-receipt.json'
    spec.write_text(json.dumps({k: v for k, v in profile['history'].items() if k != 'anchorUnixMs'}))
    pins.write_text(json.dumps(source))
    execute('fresh-copy', [sys.executable, '-B', builder, '--context', context, '--inventory', inventory,
                           '--roster', roster, '--spec', spec, '--source', pins, '--output', output,
                           '--image', options['image'], '--streams', options['streams'],
                           '--consumer', completion['consumer'], '--load-timeout', options['loadSeconds'],
                           '--load-only', '--cpu', '%dm' % options['millicpu'],
                           '--memory', '%dMi' % options['memoryMiB']], grant(options)['seconds'])
    return json.loads(output.read_bytes())


# Core's evaluator bookkeeping identity (lib/server/serve/deployment-settings.js IDENTITY.evaluatorConsumer): the restore
# marks every tenant pending for "<consumer>-completed". A restore-only run has no evaluator Pod to sample it from
# (fixture.completion execs into evaluator and realtime), so it is read from the pinned core checkout instead.
SETTINGS = 'lib/server/serve/deployment-settings.js'
CONSUMER = re.compile(r"evaluatorConsumer: '(evaluator-[A-Za-z0-9_-]{1,100})'")


def evaluator_consumer(core):
    path = Path(core) / SETTINGS
    found = CONSUMER.findall(path.read_text()) if path.is_file() else []
    if len(found) != 1:
        raise ValueError('K8S_FRESH_COPY_CONSUMER_SOURCE')
    return found[0] + '-completed'


def from_snapshot(receipt, uids, source, evaluator_start_ms, snapshot):
    """The restore receipt of the snapshot's restore qualification, as the receipt of a run cloned from it.

    The data, image, streams and fixture are the qualification's; the namespace, the PostgreSQL Pod and the source are
    this run's (core and deploy must be the qualification's: the snapshot materializes one candidate). The catch-up starts
    when this run's evaluators start (they start unprimed; the pending marks are the qualification's), so pendingAtMs is
    that start and the qualification's mark is kept as snapshot.restorePendingAtMs (C5(1): max(due, catch-up start))."""
    if not (receipt.get('status') == 'LOADED' and all(receipt['source'].get(key) == source[key] for key in ('core', 'deploy'))):
        raise ValueError('K8S_FROM_SNAPSHOT_CANDIDATE_CHANGED')
    if not (type(evaluator_start_ms) is int and evaluator_start_ms >= receipt['pendingAtMs']):
        raise ValueError('K8S_FROM_SNAPSHOT_EVALUATOR_START')
    adapted = dict(receipt, source=dict(source), namespaceUid=uids[0], postgresPodUid=uids[1], pendingAtMs=evaluator_start_ms)
    adapted['snapshot'] = dict(snapshot, restorePendingAtMs=receipt['pendingAtMs'], restoreSource=receipt['source'],
                               restoreNamespaceUid=receipt['namespaceUid'], catchupStartMs=evaluator_start_ms,
                               catchupStartBasis='latest evaluator container start of this run')
    return adapted
