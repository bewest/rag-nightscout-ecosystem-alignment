"""The restore qualification's restore (C5(4)(1), case field restoreOnly; lane R6-RESTONLY).

Run by lifecycle.py after the stores, the provision Job, the private admin and the primer; the serving roles are never
installed. It reads the roster, enables the catch-up alarm subset through admin (as attach.py does, so the snapshot
carries it), runs the fresh COPY restore Job (fresh_copy.run) under the paid PostgreSQL settings, and reports:

  restore time       the restore receipt's loadSeconds and jobSeconds (T4);
  peak disk          every 10 s from the PostgreSQL Pod: du of pg_wal, base (less base/pgsql_tmp), base/pgsql_tmp, the
                     whole data directory, df of the volume, and pg_stat_database temp_bytes/temp_files (cumulative);
  size at LOADED     storage_parity/postgres-allocation.sql (database bytes, WAL directory, relations) with a per-schema
                     and per-component split; bytes per tenant-day is computed on the workstation (`tenant_days`) from the
                     fixture MANIFEST, which the controller does not hold.

Then CHECKPOINT (timed). lifecycle.py quiesces and captures the four claims (fixture_copy.capture) and publishes the
capture (snapshot_store.publish). Output: runtime/restore-only.json, runtime/restore-disk.jsonl,
runtime/restore-allocation.json. Signals only: nothing here is a gate; a failed sample is a row with its error."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined'), str(HERE / 'connectors')]

DATABASE = 'nightscout_compose_test'
POD, CONTAINER = 'postgres-0', 'postgres'
INTERVAL_SECONDS = 10
COMPONENTS = ('walBytes', 'baseBytes', 'tempBytes', 'dataBytes', 'volumeUsedBytes', 'tempBytesWrittenCumulative')
# One exec per sample: sizes in bytes, then the cumulative temporary-file counters of the application database.
SAMPLE = r'''d="$PGDATA"; s() { v=$(du -sb "$1" 2>/dev/null | cut -f1); echo "${v:-0}"; }
set -- $(df -B1 --output=used,size "$d" | tail -1)
printf '%s %s %s %s %s %s\n' "$(s "$d/pg_wal")" "$(s "$d/base")" "$(s "$d/base/pgsql_tmp")" "$(s "$d")" "$1" "$2"
psql -X -qAt -U postgres -d ''' + DATABASE + r''' -c "SELECT temp_bytes, temp_files FROM pg_stat_database WHERE datname = current_database()"'''


def parse_sample(raw):
    sizes, temp = raw.strip().splitlines()[:2]
    wal, base, tmp, data, used, size = (int(x) for x in sizes.split())
    temp_bytes, temp_files = (int(x) for x in temp.split('|'))
    return {'walBytes': wal, 'baseBytes': base - tmp, 'tempBytes': tmp, 'dataBytes': data, 'volumeUsedBytes': used,
            'volumeSizeBytes': size, 'tempBytesWrittenCumulative': temp_bytes, 'tempFilesWrittenCumulative': temp_files}


class Sampler:
    """Every INTERVAL_SECONDS until stopped; rows to a JSON-lines file. A failed read is a row with its error."""

    def __init__(self, read, path, interval=INTERVAL_SECONDS, clock=time):
        self.read, self.path, self.interval, self.clock = read, Path(path), interval, clock
        self.rows, self.stop_event = [], threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def sample(self):
        row = {'atMs': int(self.clock.time() * 1000)}
        try:
            row.update(parse_sample(self.read()))
        except Exception as error:  # noqa: BLE001 - a signal, never a stop
            row['error'] = type(error).__name__ + ': ' + str(error)[:200]
        self.rows.append(row)
        with self.path.open('a') as out:
            out.write(json.dumps(row) + '\n')
        return row

    def loop(self):
        while not self.stop_event.is_set():
            self.sample()
            self.stop_event.wait(self.interval)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=60)
        return peaks(self.rows, self.interval)


def peaks(rows, interval=INTERVAL_SECONDS):
    good = [r for r in rows if 'error' not in r]
    out = {'intervalSeconds': interval, 'samples': len(rows), 'failedSamples': len(rows) - len(good)}
    if not good:
        return dict(out, status='UNMEASURED')
    out['peak'] = {name: max(r[name] for r in good) for name in COMPONENTS}
    at = max(good, key=lambda r: r['volumeUsedBytes'])
    out['atVolumePeak'] = {k: v for k, v in at.items()}
    out['volumeSizeBytes'] = good[-1]['volumeSizeBytes']
    out['firstAtMs'], out['lastAtMs'] = good[0]['atMs'], good[-1]['atMs']
    return dict(out, status='MEASURED')


def allocation_split(doc):
    """Per-schema and per-component bytes of postgres-allocation.sql's relations (each physical fork counted once)."""
    schemas, components = {}, {}
    for row in doc.get('relations') or []:
        schemas[row['owner_schema']] = schemas.get(row['owner_schema'], 0) + row['bytes']
        components[row['component']] = components.get(row['component'], 0) + row['bytes']
    keys = ('serverVersion', 'databaseBytes', 'relationBytes', 'unattributedDatabaseBytes', 'walDirectoryBytes',
            'walEndLsn', 'temporaryFilesWrittenBytes')
    return {**{k: doc.get(k) for k in keys}, 'schemas': dict(sorted(schemas.items(), key=lambda kv: -kv[1])),
            'components': components, 'relations': len(doc.get('relations') or [])}


def tenant_days(manifest):
    """Tenant-days at rest from a fixture MANIFEST: for each seeded tenant, the span of its entries (first to last reading)
    in days, summed. The denominator of bytes per tenant-day; stated with the receipt."""
    total, tenants = 0.0, 0
    for row in manifest['tenants']:
        entries = (row.get('domains') or {}).get('entries') or {}
        if row.get('seeded') and entries.get('count') and entries.get('first') is not None:
            total += (entries['last'] - entries['first']) / 86_400_000
            tenants += 1
    return {'tenantDays': round(total, 3), 'seededTenants': tenants,
            'basis': 'sum over seeded tenants of the entries span (first to last reading) in days, fixture MANIFEST.json'}


def bytes_per_tenant_day(database_bytes, days):
    if not (isinstance(database_bytes, int) and days['tenantDays'] > 0):
        return None
    return round(database_bytes / days['tenantDays'], 1)


def fixture_manifest_for(receipt_path, manifest_sha256):
    """The fixture directory beside a builder receipt (out/fixture3k.r2.receipt.json -> out/fixture3k/MANIFEST.json),
    accepted only when its digest is the restore's."""
    path = Path(receipt_path)
    candidate = path.parent / path.name.split('.', 1)[0] / 'MANIFEST.json'
    if not candidate.is_file() or hashlib.sha256(candidate.read_bytes()).hexdigest() != manifest_sha256:
        return None
    return json.loads(candidate.read_bytes())


def summarize(attempt, builder_receipt):
    """The restore qualification's report over a collected attempt (signals, T4 and volume): restore time, peak disk by
    component, size at LOADED, bytes per tenant-day at rest over the fixture MANIFEST's tenant-days, and the capture."""
    runtime = Path(attempt) / 'files' / 'runtime'
    load = lambda name: json.loads((runtime / name).read_text()) if (runtime / name).is_file() else None
    doc, capture = load('restore-only.json') or {}, load('fixture-capture.json')
    fixture = fixture_manifest_for(builder_receipt, doc.get('fixtureManifestSha256'))
    days = tenant_days(fixture) if fixture else None
    loaded = doc.get('loaded') or {}
    return {'status': doc.get('status', 'UNMEASURED'), 'restoreSeconds': doc.get('restoreSeconds'), 'disk': doc.get('disk'),
            'loaded': {k: v for k, v in loaded.items() if k != 'relations'}, 'checkpointSeconds': doc.get('checkpointSeconds'),
            'walLevel': doc.get('walLevel'), 'tenantDays': days,
            'bytesPerTenantDayAtRest': bytes_per_tenant_day(loaded.get('databaseBytes'), days) if days else None,
            'snapshot': capture, 'captured': bool(capture) and doc.get('status') == 'LOADED'}


def main(control_path):
    from lifecycle_config import fixture_config
    import fixture
    import fresh_copy
    import kube_adapter as k
    control = fixture_config(Path(control_path))
    d = Path(control['caseDirectory'])
    runtime = d / 'runtime'
    read = lambda f: json.loads(Path(f).read_bytes())
    e, m = read(d / 'environment.json'), read(d / 'intent.json')
    ns, rid = e['namespace'], e['runId']
    until = __import__('datetime').datetime.fromisoformat(read(runtime / 'deadlines.json')['workUntil']).timestamp() - 5
    kub = ['kubectl', '--context', e['context'], '-n', ns]
    os.umask(0o077)

    def write(path, value):
        Path(path).write_text(json.dumps(value, indent=2) + '\n')

    def execute(label, args, seconds):
        remaining = min(seconds, until - time.time())
        if remaining <= 0:
            raise RuntimeError('RESTORE_ONLY_WORK_DEADLINE')
        with (runtime / (label + '.log')).open('xb') as log:
            result = subprocess.run([str(x) for x in args], stdout=log, stderr=subprocess.STDOUT, timeout=remaining)
        if result.returncode:
            raise RuntimeError('RESTORE_ONLY_' + label.upper().replace('-', '_'))

    def psql(sql, seconds=600, read_only=True):
        data = ('BEGIN READ ONLY;\n' + sql + '\nROLLBACK;\n') if read_only else sql + '\n'
        return subprocess.run([*kub, 'exec', '-i', POD, '-c', CONTAINER, '--', 'psql', '-X', '-qAt', '-v', 'ON_ERROR_STOP=1',
                               '-U', 'postgres', '-d', DATABASE], input=data.encode(), capture_output=True, check=True,
                              timeout=max(1, min(seconds, until - time.time()))).stdout.decode()

    inventory = read(d / 'inventory.json')
    primer = next(obj for obj in k.manifests(read(d / 'render.json')) if k.key(obj) == 'Job/primer')
    held = read(runtime / 'fixture-reader.json') if (runtime / 'fixture-reader.json').exists() else None
    location = 'pod' if m['primerLocation'] == 'controller' else m['primerLocation']
    private = runtime / 'fixture'
    tenants, _ = fixture.read_roster(kub, primer, inventory, private, e['tenantCount'], until, location, held, None)
    roster = private / 'data-roster.private.json'
    write(roster, tenants)
    roster.chmod(0o600)
    alarms = m['profile']['workload'].get('catchupAlarms')
    enabled = None
    if alarms is not None:
        # As attach.py: timeago alerts through admin before the restore, so the snapshot carries the alarm subset and a
        # run from it starts its catch-up unprimed with the same tenants enabled.
        import catchup_alarms, tenant_sets
        import stage as connector_stage
        sets = m['profile']['population'].get('sets')
        tail = tenant_sets.ordinals(tenant_sets.validate(sets, len(tenants))['import']) if sets else []
        placement = dict(inventory.get('placement') or {}, imagePullSecrets=inventory.get('imagePullSecrets') or [])
        enabled = catchup_alarms.enable(connector_stage.kubectl_call(kub), catchup_alarms.subset(tenants, alarms['share'], tail),
                                        alarms, ns, e['images']['app'], {'nightscout.org/run-id': rid}, placement,
                                        seconds=max(60, min(900, int(until - time.time()))))
        write(runtime / 'catchup-alarms-enable.json', enabled)
    options = control['freshCopy']
    uids = fresh_copy.identity(kub, rid)
    pins = {'core': control['candidate']['coreCommit'], 'deploy': control['candidate']['deployCommit'],
            'harness': k.instrument()['commit']}
    completion = {'consumer': fresh_copy.evaluator_consumer(control['coreRepository'])}

    def sample():
        return subprocess.run([*kub, 'exec', POD, '-c', CONTAINER, '--', 'sh', '-c', SAMPLE], capture_output=True,
                              check=True, timeout=30).stdout.decode()
    sampler = Sampler(sample, runtime / 'restore-disk.jsonl').start()
    started = time.time()
    try:
        receipt = fresh_copy.run(execute, options, m['profile'], d / 'inventory.json', roster, pins, completion,
                                 e['context'], runtime)
    finally:
        restore_seconds = round(time.time() - started, 3)
    loaded_at = int(time.time() * 1000)
    if fresh_copy.identity(kub, rid) != uids:
        raise ValueError('K8S_FRESH_COPY_DATABASE_OR_ROSTER_CHANGED')
    fresh_copy.loaded(receipt, options, m['profile'], pins, uids, until)
    sql = (HERE / 'storage_parity' / 'postgres-allocation.sql').read_text().rstrip().rstrip(';') + ';'
    try:
        raw = psql(sql).strip().splitlines()
        allocation = json.loads(raw[-1])
        write(runtime / 'restore-allocation.json', allocation)
        loaded = dict(allocation_split(allocation), status='MEASURED')
    except Exception as error:  # noqa: BLE001
        loaded = {'status': 'UNMEASURED', 'reason': type(error).__name__}
    began = time.monotonic()
    psql('CHECKPOINT;', seconds=1800, read_only=False)
    checkpoint_seconds = round(time.monotonic() - began, 3)
    sampler.sample()
    disk = sampler.stop()
    result = {'version': 1, 'status': 'LOADED', 'runId': rid, 'tenants': receipt['tenants'],
              'seededTenants': receipt['seededTenants'], 'documents': receipt['documents'],
              'restoreSeconds': {'job': receipt['jobSeconds'], 'load': receipt['loadSeconds'], 'wall': restore_seconds,
                                 'timings': receipt.get('timings')},
              'walLevel': receipt.get('walLevel'), 'postgres': receipt.get('postgres'), 'loadedAtMs': loaded_at,
              'disk': disk, 'loaded': loaded, 'checkpointSeconds': checkpoint_seconds,
              'fixtureManifestSha256': receipt['fixture']['manifestSha256'], 'consumer': completion['consumer'],
              'catchupAlarms': enabled, 'receipt': receipt}
    write(runtime / 'restore-only.json', result)
    return result


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('restore_only.py LIFECYCLE_INPUT')
    main(sys.argv[1])
