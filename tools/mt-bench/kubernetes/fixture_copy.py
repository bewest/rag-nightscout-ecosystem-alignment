"""Kubernetes fixture reuse through CSI VolumeSnapshots, restored into fresh run namespaces.

Mirrors the Compose cold copy (`demo.sh snapshot` / `restore-fixture`). A seed run uses claims
instead of disposable storage, completes provisioning and the primer, stops every role including
PostgreSQL and Vault, and snapshots the four claims (PostgreSQL data, Vault storage, provision
state, primer results). The seed's VolumeSnapshotContents are set to Retain and labelled with the
fixture id so the seed namespace delete keeps the provider snapshots. The original Secrets, the
snapshot handles, the PostgreSQL image digest and the source commits go to a private directory.

A restore run creates those Secrets, binds the handles statically in its own namespace (one
Retain VolumeSnapshotContent and one VolumeSnapshot per part, labelled with the run id), clones
four claims from them, then runs the ordinary provision Job (unseal, migrate up, Vault auth
rebind), role startup and a primer that finds its roster complete. The run cleanup deletes the
namespace and the run's labelled contents; the fixture's provider snapshots remain.

`delete DIR CONTEXT` ends the fixture: it sets the seed contents to Delete and deletes them; the
CSI driver deletes the provider snapshots. Disposable storage is replaced only when reuse is selected.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import time

PARTS = ('postgres', 'vault', 'provisionState', 'primerResults')
CLAIMS = {'postgres': 'fixture-postgres', 'vault': 'fixture-vault',
          'provisionState': 'fixture-provision-state', 'primerResults': 'fixture-primer-results'}
SNAPSHOTS = {part: 'snap-' + name for part, name in CLAIMS.items()}
# PostgreSQL needs its data plus about max_wal_size (default 1 GB) of WAL between checkpoints: a 1Gi claim
# filled at K=2 >=180 req/s (No space left on device, s4-k8s-20261120 f-k2-180b). 4Gi leaves room for both.
SEED_SIZES = {**dict.fromkeys(PARTS, '1Gi'), 'postgres': '4Gi'}
SECRET_PREFIXES = ('ns-config-', 'ns-credentials-')
SECRET_NAMES = ('ns-postgres-password', 'ns-ca', 'ns-vault-tls', 'ns-signing-secret')
MANIFEST, SECRETS = 'fixture.json', 'secrets.private.json'
LABEL, FIXTURE_LABEL = 'nightscout.org/run-id', 'nightscout.org/fixture'
CONTENTS = 'volumesnapshotcontents.snapshot.storage.k8s.io'


# Decision fixture-data-checksums (2026-11-25): lab and capacity PostgreSQL clusters are initialised with data
# checksums (deploy binding input postgresDataChecksums). A seed records `SHOW data_checksums` in its manifest
# while PostgreSQL still runs. Checksums are a corruption-detection aid, not a product property: a restore never
# refuses on them, it labels the fixture ON, OFF or UNRECORDED (no record, or an unreadable one).
DATA_CHECKSUMS_SQL = 'SHOW data_checksums'
DATA_CHECKSUMS_LABELS = {'on': 'ON', 'off': 'OFF'}


class Refused(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise Refused('K8S_FIXTURE_' + code)


def selection(mode, directory, storage_class=None, snapshot_class=None, postgres_size=None):
    """The run parameter recorded in the lifecycle input."""
    need(mode in ('seed', 'restore'), 'MODE')
    directory = Path(directory).resolve()
    if mode == 'seed':
        need(not directory.exists() and directory.parent.is_dir(), 'SEED_DIRECTORY')
        need(storage_class and snapshot_class, 'STORAGE_CLASSES')
        sizes = {**SEED_SIZES, **({'postgres': postgres_size} if postgres_size else {})}
        return {'mode': mode, 'directory': str(directory), 'storageClass': storage_class,
                'snapshotClass': snapshot_class, 'sizes': sizes}
    manifest = read_manifest(directory)
    return {'mode': mode, 'directory': str(directory), 'storageClass': manifest['storageClass'],
            'snapshotClass': manifest['snapshotClass']}


def read_manifest(directory):
    directory = Path(directory)
    need((directory/MANIFEST).is_file() and (directory/SECRETS).is_file(), 'RESTORE_DIRECTORY')
    need(not (directory.stat().st_mode & 0o077) and not ((directory/SECRETS).stat().st_mode & 0o077), 'PRIVATE')
    manifest = json.loads((directory/MANIFEST).read_bytes())
    need(manifest.get('version') == 1 and set(manifest.get('handles', {})) == set(PARTS) and
         set(manifest.get('sizes', {})) == set(PARTS) and manifest.get('driver'), 'MANIFEST')
    return manifest


def evaluator_slices(inventory):
    return inventory.get('slices', {}).get('evaluator', 1)


def seed_environment(inventory):
    """The seed environment the binding records (`NS_EVALUATOR_WORKERS` for evaluator K>1)."""
    value = dict(inventory.get('seed', {}).get('environment', {}))
    need(value.get('NS_EVALUATOR_WORKERS', '1') == str(evaluator_slices(inventory)), 'SEED_EVALUATOR_SLICES')
    need(value.get('NS_INPUT_TRANSPORT') == inventory.get('inputTransport') == 'writer-driven', 'SEED_INPUT_TRANSPORT')
    return value


def slices_record(inventory):
    """Recorded in the fixture manifest only for K>1, so K=1 manifests are unchanged."""
    count = evaluator_slices(inventory)
    record = {'evaluatorSlices': count} if count != 1 else {}
    record['inputTransport'] = inventory['inputTransport']
    return record


def same_fixture_data(source, target):
    """Only the migration tree and the encoder (a function of that tree) may change on a forward restore; `migrate up`
    brings the data forward. The grants digest may not (fixture_catalog.GRANT_SOURCES: a restore does not re-apply them)."""
    return {k: v for k, v in source.items() if k not in ('schema', 'encoder')} == {
        k: v for k, v in target.items() if k not in ('schema', 'encoder')}


def can_migrate_forward(repository, source, target):
    if not all(isinstance(commit, str) and re.fullmatch(r'[0-9a-f]{40}', commit) for commit in (source, target)):
        return False
    return subprocess.run(['git', '-C', str(repository), 'merge-base', '--is-ancestor', source, target],
                          stderr=subprocess.DEVNULL, timeout=15).returncode == 0


def bootstrap_origin(manifest, record):
    """The provision volume keeps the original seed core across forward migrations."""
    source = manifest.get('coreCommit')
    if 'bootstrapSeedCore' in manifest:
        origin = manifest['bootstrapSeedCore']
    else:
        # Older child manifests recorded the verified migration in their capture case.
        seed_case = record['identity'].get('seedCase')
        receipt = Path(seed_case)/'runtime/fixture-forward.json' if seed_case else None
        if receipt is None or not receipt.is_file():
            return source
        capture = receipt.with_name('fixture-capture.json')
        need(capture.is_file() and json.loads(capture.read_bytes()).get('fixtureId') == manifest['fixtureId'],
             'FORWARD_SOURCE_CHANGED')
        previous = json.loads(receipt.read_bytes())
        need(record['identity']['fixtureId'] == manifest['fixtureId']
             and previous.get('state') == 'existing-demo-unsealed'
             and previous.get('sourceCommit') == source, 'FORWARD_SOURCE_CHANGED')
        origin = previous.get('seededFrom')
    need(isinstance(origin, str) and re.fullmatch(r'[0-9a-f]{40}', origin), 'FORWARD_SOURCE_CHANGED')
    return origin


def forward_selection(manifest, origin, target):
    forward = {'sourceKey': manifest['key'], 'seededFrom': origin, 'target': target}
    if manifest['coreCommit'] != origin:
        forward['sourceCore'] = manifest['coreCommit']
    return forward


def migration_receipt(log, forward):
    """Bootstrap emits this result only after migrate up on the restored database succeeds."""
    for line in reversed(log.splitlines()):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get('state') == 'existing-demo-unsealed':
            immediate = forward.get('sourceCore', forward['seededFrom'])
            need(row.get('seededFrom') == forward['seededFrom'] and row.get('sourceCommit') == forward['target']
                 and row.get('previousSourceCommit', immediate) == immediate,
                 'FORWARD_BOOTSTRAP_SOURCE')
            return {key: row[key] for key in ('state', 'seededFrom', 'sourceCommit')}
    raise Refused('K8S_FIXTURE_FORWARD_BOOTSTRAP_MISSING')


def data_checksums(raw):
    """The server's answer to SHOW data_checksums, 'on' or 'off'; None for anything else (a label, never a refusal)."""
    value = (raw.decode(errors='replace') if isinstance(raw, bytes) else str(raw)).strip()
    return value if value in DATA_CHECKSUMS_LABELS else None


def data_checksums_label(manifest):
    """The restore label for a manifest's data-checksum record: ON, OFF or UNRECORDED."""
    return DATA_CHECKSUMS_LABELS.get(manifest.get('dataChecksums'), 'UNRECORDED')


def check_restore(manifest, tenants, postgres_image, slices=1, input_transport='writer-driven', key=None, forward=None):
    """A restore never grows or shrinks the roster and keeps the PostgreSQL data format.
    A writer-driven fixture restores at any evaluator K (decision statefulset-ordinal-scaling,
    amended), so `slices` is not checked. A keyed restore also refuses a fixture recorded under
    another key (a catalog pointing elsewhere)."""
    if forward:
        need(input_transport == 'writer-driven' and manifest.get('coreCommit') == forward.get('sourceCore', forward['seededFrom'])
             and manifest.get('bootstrapSeedCore', forward['seededFrom']) == forward['seededFrom']
             and manifest.get('key') == forward['sourceKey'] and same_fixture_data(forward['sourceKey'], key),
             'FORWARD_SOURCE_CHANGED')
    else:
        need(key is None or manifest.get('key') == key, 'KEY_CHANGED')
    need(manifest.get('inputTransport') == input_transport, 'INPUT_TRANSPORT_CHANGED')
    need(manifest['tenants'] == tenants, 'TENANTS_CHANGED')
    need(manifest['postgresImage'] == postgres_image, 'POSTGRES_IMAGE_CHANGED')
    return {'dataChecksums': data_checksums_label(manifest)}


def capture_target(chosen):
    if not chosen:
        return None
    return chosen if chosen['mode'] == 'seed' else chosen.get('captureAs')


def check_history_source(chosen, history_spec, manifest):
    import populated_history as history
    if 'captureAs' not in chosen:
        history.check_snapshot(history_spec, manifest)
        return
    import fixture_catalog
    import history_continuation
    source = history_spec['continuation']
    history.check_snapshot(history_continuation.parent_spec(history_spec), manifest)
    need(chosen['captureAs']['key']['history'] == history_spec
         and chosen['parentSnapshotHandles'] == manifest['handles']
         and fixture_catalog.digest(manifest['key']) == source['parentCatalogDigest']
         and manifest.get('historyLogicalSha256') == source['parentLogicalSha256'], 'CONTINUATION_PARENT_CHANGED')


def storage(binding_storage):
    return {**binding_storage, 'mode': 'existing-claim', 'claims': dict(CLAIMS)}


def _jsonnet(jsonnet, library, code):
    return json.loads(subprocess.check_output([jsonnet, '-J', str(library), '-e',
                                               'local f=import "ns/fixture.libsonnet";' + code], timeout=30))


def render(jsonnet, library, namespace, run_id, chosen, tenants=None, postgres_image=None, slices=1, input_transport='writer-driven'):
    """Objects created before the stores, from the deploy binding's fixture.libsonnet: empty
    claims (seed) or Retain contents, VolumeSnapshots and clones (restore)."""
    a = json.dumps
    labels = {LABEL: run_id}
    if chosen['mode'] == 'seed':
        items = _jsonnet(jsonnet, library, 'std.objectValues(f.volumes(%s,%s,%s,%s,%s))' % (
            a(namespace), a(CLAIMS), a(chosen['sizes']), a(chosen['storageClass']), a(labels)))
    else:
        manifest = read_manifest(chosen['directory'])
        check_restore(manifest, tenants, postgres_image, slices, input_transport, chosen.get('key'), chosen.get('forward'))
        sizes = claim_sizes(manifest['sizes'], chosen.get('postgresSize'))
        if 'captureAs' in chosen:
            check_history_source(chosen, chosen['captureAs']['key']['history'], manifest)
        items = _jsonnet(jsonnet, library,
            'std.flattenArrays(std.objectValues(f.imported(%s,%s,%s,%s,%s,%s))) + '
            'std.objectValues(f.claims(%s,"VolumeSnapshot",%s,%s,%s,%s,%s))' % (
            a(namespace), a(manifest['driver']), a(manifest['snapshotClass']), a(manifest['handles']), a(SNAPSHOTS),
            a(labels), a(namespace), a(SNAPSHOTS), a(CLAIMS), a(sizes), a(manifest['storageClass']), a(labels)))
    return {'apiVersion': 'v1', 'kind': 'List', 'items': items}


def gibibytes(quantity):
    """A claim or restoreSize quantity in GiB, rounded up ('90Gi', '1Ti', '96636764160')."""
    units = {'Ki': 2**10, 'Mi': 2**20, 'Gi': 2**30, 'Ti': 2**40, 'K': 10**3, 'M': 10**6, 'G': 10**9, 'T': 10**12}
    match = re.fullmatch(r'(\d+)(Ki|Mi|Gi|Ti|K|M|G|T)?', str(quantity))
    need(match is not None, 'QUANTITY')
    return -(-int(match[1]) * units.get(match[2], 1) // 2**30)


def claim_sizes(sizes, postgres_size=None):
    """The restore claims: the snapshot's sizes, with PostgreSQL's raised to `postgres_size` (the case's postgresGiB,
    from the measured restore peak) when that is larger. A claim from a snapshot is never smaller than the snapshot."""
    if postgres_size is None:
        return dict(sizes)
    return dict(sizes, postgres='%dGi' % max(gibibytes(sizes['postgres']), gibibytes(postgres_size)))


def snapshot_objects(jsonnet, library, namespace, run_id, chosen):
    items = _jsonnet(jsonnet, library, 'std.objectValues(f.snapshots(%s,%s,%s,%s,%s))' % tuple(
        json.dumps(v) for v in (namespace, chosen['snapshotClass'], CLAIMS, chosen.get('snapshotNames', SNAPSHOTS), {LABEL: run_id})))
    return {'apiVersion': 'v1', 'kind': 'List', 'items': items}


def fixture_secret(name):
    return name in SECRET_NAMES or name.startswith(SECRET_PREFIXES)


# Live steps. `k(args, body=None)` runs kubectl with the run's context and returns stdout bytes.

def import_secrets(k, namespace, run_id, directory):
    rows = json.loads((Path(directory)/SECRETS).read_bytes())
    need(rows and all(fixture_secret(row['name']) for row in rows), 'SECRETS')
    for row in rows:
        k(['create', '-f', '-', '-o', 'name'], {'apiVersion': 'v1', 'kind': 'Secret', 'type': row['type'],
          'metadata': {'name': row['name'], 'namespace': namespace, 'labels': {LABEL: run_id}}, 'data': row['data']})
    return [row['name'] for row in rows]


def create(k, namespace, items):
    made = []
    for obj in items:
        need(obj['kind'] == 'VolumeSnapshotContent' or obj['metadata'].get('namespace') == namespace, 'NAMESPACE')
        made.append(json.loads(k(['create', '-f', '-', '-o', 'json'], obj)))
    return [{'kind': m['kind'], 'name': m['metadata']['name'], 'uid': m['metadata']['uid']} for m in made]


def quiesce(k, namespace, run_id, until):
    """Stop every writer of the four claims, PostgreSQL and Vault included."""
    k(['scale', 'deployment,statefulset', '--all', '--replicas=0', '-n', namespace])
    k(['delete', 'job', '--all', '-n', namespace, '--wait=false'])
    while time.time() < until:
        if not k(['get', 'pods', '-n', namespace, '-l', LABEL + '=' + run_id, '-o', 'name']).strip():
            return
        time.sleep(2)
    raise Refused('K8S_FIXTURE_QUIESCE_DEADLINE')


def capture(k, namespace, run_id, chosen, snapshots, provenance, until):
    """After quiesce: snapshot the claims, keep the provider snapshots and the original Secrets. `provenance`
    carries the data-checksum record read before quiesce (DATA_CHECKSUMS_SQL) when it could be read."""
    create(k, namespace, snapshots['items'])
    ready = {}
    while time.time() < until and len(ready) < len(PARTS):
        for part, name in chosen.get('snapshotNames', SNAPSHOTS).items():
            if part not in ready:
                status = json.loads(k(['get', 'volumesnapshot', name, '-n', namespace, '-o', 'json'])).get('status', {})
                need(not status.get('error'), 'SNAPSHOT_ERROR')
                if status.get('readyToUse') is True:
                    ready[part] = status
        if len(ready) < len(PARTS):
            time.sleep(2)
    need(len(ready) == len(PARTS), 'SNAPSHOT_DEADLINE')
    handles, contents, sizes, drivers = {}, {}, {}, set()
    for part, status in ready.items():
        name = status['boundVolumeSnapshotContentName']
        # Retain before the seed namespace is deleted; the fixture label lets `delete` find it.
        k(['patch', 'volumesnapshotcontent', name, '--type=merge', '-p',
           json.dumps({'spec': {'deletionPolicy': 'Retain'}, 'metadata': {'labels': {FIXTURE_LABEL: run_id}}})])
        content = json.loads(k(['get', 'volumesnapshotcontent', name, '-o', 'json']))
        need(content['spec']['deletionPolicy'] == 'Retain' and content.get('status', {}).get('snapshotHandle'), 'RETAIN')
        handles[part], contents[part] = content['status']['snapshotHandle'], name
        sizes[part] = status.get('restoreSize') or chosen['sizes'][part]
        drivers.add(content['spec']['driver'])
    need(len(drivers) == 1, 'DRIVER')
    rows = [{'name': s['metadata']['name'], 'type': s['type'], 'data': s['data']}
            for s in json.loads(k(['get', 'secrets', '-n', namespace, '-o', 'json']))['items']
            if fixture_secret(s['metadata']['name'])]
    directory = Path(chosen['directory'])
    directory.mkdir(mode=0o700)
    with (directory/SECRETS).open('x') as out:
        (directory/SECRETS).chmod(0o600)
        json.dump(rows, out)
    manifest = {'version': 1, 'fixtureId': run_id, 'driver': drivers.pop(), 'snapshotClass': chosen['snapshotClass'],
                'storageClass': chosen['storageClass'], 'handles': handles, 'seedContents': contents, 'sizes': sizes,
                'secrets': sorted(r['name'] for r in rows),
                'capturedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), **provenance}
    if 'bootstrapSeedCore' in chosen:
        manifest['bootstrapSeedCore'] = chosen['bootstrapSeedCore']
    with (directory/MANIFEST).open('x') as out:
        (directory/MANIFEST).chmod(0o600)
        json.dump(manifest, out, indent=2)
    return {key: manifest[key] for key in ('fixtureId', 'driver', 'sizes', 'secrets', 'tenants', 'postgresImage',
                                           'evaluatorSlices', 'inputTransport', 'dataChecksums') if key in manifest}


def delete(k, directory, until):
    """End the fixture: Delete policy on the seed contents, delete them, confirm they are gone.
    The CSI driver then deletes the provider snapshots (confirm with the provider separately)."""
    manifest = read_manifest(directory)
    selector = FIXTURE_LABEL + '=' + manifest['fixtureId']
    for name in manifest['seedContents'].values():
        k(['patch', 'volumesnapshotcontent', name, '--type=merge', '-p', json.dumps({'spec': {'deletionPolicy': 'Delete'}})])
    k(['delete', CONTENTS, '-l', selector, '--wait=true', '--ignore-not-found=true'])
    while time.time() < until:
        if not k(['get', CONTENTS, '-l', selector, '-o', 'name']).strip():
            return {'fixtureId': manifest['fixtureId'], 'contentsAbsent': True,
                    'providerSnapshots': sorted(manifest['handles'].values())}
        time.sleep(2)
    raise Refused('K8S_FIXTURE_CONTENTS_REMAIN')


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] != 'delete':
        raise SystemExit('delete FIXTURE_DIR KUBE_CONTEXT')
    run = lambda args, body=None: subprocess.run(['kubectl', '--context', sys.argv[3], *args], check=True,
                                                 capture_output=True, timeout=180).stdout
    result = delete(run, sys.argv[2], time.time() + 300)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'m7-joined'))
    import fixture_catalog
    # The catalog stops offering this fixture; the next lookup for its key builds again.
    result['catalogRetired'] = fixture_catalog.Catalog().retire(sys.argv[2])
    print(json.dumps(result, indent=2))
