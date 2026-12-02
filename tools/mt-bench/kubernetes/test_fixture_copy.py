"""Kubernetes CSI snapshot fixture reuse offline: rendered objects and a recorded seed, restore and delete."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import kube_adapter  # puts m7-joined (fixture_catalog) on the path when this module runs alone
import fixture_copy as fc
import run_cleanup as rc

NS, RID = 'ns-synth-seed-1', 'seed-1'
PG = 'r/pg@sha256:' + '2'*64
JSONNET = Path(os.environ.get('K8S_JSONNET', '/mnt/data/nightscout-workspace/artifacts/staging-k8s-environment-20261117/tools/jsonnet-0.21.0/jsonnet'))
BINDING = os.environ.get('K8S_FIXTURE_BINDING')


class Cluster:
    """Recorded kubectl replies for one seed namespace after its primer completed."""
    def __init__(self, pods=0, retain=True):
        self.calls, self.pods, self.retain, self.policy, self.contents = [], pods, retain, {}, set()
        self.secrets = [{'metadata': {'name': n}, 'type': 'Opaque', 'data': {'k': 'c3ludGhldGlj'}}
                        for n in ('ns-postgres-password', 'ns-ca', 'ns-vault-tls', 'ns-signing-secret', 'ns-config-api',
                                  'ns-credentials-vault', 'registry-pull', 'default-token')]
    def __call__(self, args, body=None):
        self.calls.append((args, body))
        if args[:2] == ['get', 'pods']:
            self.pods = max(0, self.pods - 1)
            return ('pod/x\n' if self.pods else '').encode()
        if args[0] == 'create':
            return json.dumps({**body, 'metadata': {**body['metadata'], 'uid': 'u-' + body['metadata']['name']}}).encode()
        if args[:2] == ['get', 'volumesnapshot']:
            self.contents.add('content-' + args[2])
            return json.dumps({'status': {'readyToUse': True, 'boundVolumeSnapshotContentName': 'content-' + args[2],
                                          'restoreSize': '1Gi'}}).encode()
        if args[0] == 'patch':
            if self.retain:
                self.policy[args[2]] = json.loads(args[-1])['spec']['deletionPolicy']
            return b''
        if args[:2] == ['get', 'volumesnapshotcontent']:
            return json.dumps({'spec': {'deletionPolicy': self.policy.get(args[2], 'Delete'), 'driver': 'dobs.csi.digitalocean.com'},
                               'status': {'snapshotHandle': 'handle-' + args[2]}}).encode()
        if args[:2] == ['get', 'secrets']:
            return json.dumps({'items': self.secrets}).encode()
        if args[:2] == ['delete', fc.CONTENTS]:
            self.contents = {c for c in self.contents if self.policy.get(c) != 'Delete'}
        if args[:2] == ['get', fc.CONTENTS]:
            return ''.join(c + '\n' for c in self.contents).encode()
        return b''


class FixtureCopy(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def seeded(self, cluster=None, **provenance):
        cluster = cluster or Cluster(pods=2)
        chosen = fc.selection('seed', self.root/'fixture-8', 'do-block-storage', 'do-block-storage')
        fc.quiesce(cluster, NS, RID, 1e12)
        snapshots = {'items': [{'kind': 'VolumeSnapshot', 'metadata': {'name': n, 'namespace': NS}} for n in fc.SNAPSHOTS.values()]}
        summary = fc.capture(cluster, NS, RID, chosen, snapshots,
                             {'tenants': 8, 'postgresImage': PG, 'coreCommit': 'a'*40, 'deployCommit': 'b'*40,
                              'dataChecksums': 'on', **provenance}, 1e12)
        return cluster, chosen, summary

    def test_derived_capture_reads_only_new_snapshot_names(self):
        cluster = Cluster()
        target = fc.selection('seed', self.root/'child', 'do-block-storage', 'do-block-storage')
        target['snapshotNames'] = {part: 'child-' + name for part, name in fc.SNAPSHOTS.items()}
        base = {'mode': 'restore', 'directory': str(self.root/'parent'), 'captureAs': target}
        snapshots = {'items': [{'kind': 'VolumeSnapshot', 'metadata': {'name': name, 'namespace': NS}}
                               for name in target['snapshotNames'].values()]}
        fc.capture(cluster, NS, RID, fc.capture_target(base), snapshots, {'dataChecksums': 'on'}, 1e12)
        manifest = fc.read_manifest(target['directory'])
        self.assertEqual(manifest['handles'], {p: 'handle-content-' + name for p, name in target['snapshotNames'].items()})
        self.assertTrue(set(fc.SNAPSHOTS.values()).isdisjoint(target['snapshotNames'].values()))

    def test_continuation_capture_binds_its_verified_parent(self):
        import fixture_catalog
        import history_continuation
        import looping_history_v2 as generator
        spec = generator.default_spec(1795463400000, deepHistoryTenants=0)
        key = {'history': spec}
        digest = fixture_catalog.digest(key)
        child = history_continuation.derive(spec, digest, 'c' * 64, 4)
        manifest = {'key': key, 'history': spec, 'historyLogicalSha256': 'c' * 64,
                    'handles': {part: part + '-parent' for part in fc.PARTS}}
        chosen = {'mode': 'restore', 'captureAs': {'key': {'history': child}}, 'parentSnapshotHandles': manifest['handles']}
        fc.check_history_source(chosen, child, manifest)
        for changed in ({'key': dict(key, tenants=123)}, {'historyLogicalSha256': 'a' * 64},
                        {'handles': dict(manifest['handles'], postgres='unrelated')}):
            with self.assertRaisesRegex(fc.Refused, 'CONTINUATION_PARENT_CHANGED'):
                fc.check_history_source(chosen, child, dict(manifest, **changed))

    def test_seed_stops_writers_then_keeps_retained_handles_and_only_fixture_secrets(self):
        cluster, chosen, summary = self.seeded()
        verbs = [c[0][:2] for c in cluster.calls]
        self.assertEqual(verbs[0], ['scale', 'deployment,statefulset'])
        self.assertLess(verbs.index(['get', 'pods']), verbs.index(['create', '-f']))
        directory = Path(chosen['directory'])
        self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
        for name in (fc.MANIFEST, fc.SECRETS):
            self.assertEqual((directory/name).stat().st_mode & 0o777, 0o600)
        manifest = fc.read_manifest(directory)
        self.assertTrue(all(h.startswith('handle-content-') for h in manifest['handles'].values()))
        self.assertEqual((manifest['driver'], manifest['postgresImage'], manifest['coreCommit']),
                         ('dobs.csi.digitalocean.com', PG, 'a'*40))
        # The deployment signing Secret travels with the fixture (deployment-signing-secret amendment).
        self.assertEqual(manifest['secrets'], sorted(['ns-postgres-password', 'ns-ca', 'ns-vault-tls', 'ns-signing-secret',
                                                      'ns-config-api', 'ns-credentials-vault']))
        self.assertEqual(set(cluster.policy.values()), {'Retain'})
        self.assertTrue(all(fc.FIXTURE_LABEL in c[0][-1] for c in cluster.calls if c[0][0] == 'patch'))
        self.assertEqual(summary['tenants'], 8)

    def test_the_seal_secrets_are_fixture_secrets_so_a_new_fixture_captures_them(self):
        for name in ('ns-credentials-seal', 'ns-config-seal', 'ns-config-api'):
            self.assertTrue(fc.fixture_secret(name), name)
        self.assertFalse(fc.fixture_secret('ns-pull-secret'))

    def test_lifecycle_seeds_the_seal_secrets_after_the_seed_and_before_the_stores(self):
        text = (Path(__file__).parent/'lifecycle.py').read_text()
        seed = text.index("secret_script,'seed',ns"); seal = text.index("secret_script,'seal-seed',ns"); stores = text.index("install('stores')", seal)
        self.assertLess(text.index('fixture_copy.import_secrets'), seal)
        self.assertLess(seed, seal); self.assertLess(seal, stores)

    def test_seed_records_data_checksums_and_captures_without_the_record(self):
        # Decision fixture-data-checksums: the manifest carries SHOW data_checksums when it could be read.
        _, chosen, summary = self.seeded()
        self.assertEqual(fc.read_manifest(chosen['directory'])['dataChecksums'], 'on')
        self.assertEqual(summary['dataChecksums'], 'on')
        self.assertEqual(fc.data_checksums(b'on\n'), 'on')
        self.assertEqual(fc.data_checksums('off'), 'off')
        for raw in (b'', b'ERROR', b'true'):
            self.assertIsNone(fc.data_checksums(raw))
        chosen = fc.selection('seed', self.root/'fixture-unrecorded', 'do-block-storage', 'do-block-storage')
        snapshots = {'items': [{'kind': 'VolumeSnapshot', 'metadata': {'name': n, 'namespace': NS}} for n in fc.SNAPSHOTS.values()]}
        fc.capture(Cluster(pods=2), NS, RID, chosen, snapshots, {'tenants': 8, 'postgresImage': PG}, 1e12)
        self.assertNotIn('dataChecksums', fc.read_manifest(chosen['directory']))

    def test_restore_labels_data_checksums_and_never_refuses_on_them(self):
        manifest = {'tenants': 8, 'postgresImage': PG, 'inputTransport': 'writer-driven', 'capturedAt': '2026-11-26T00:00:00Z'}
        self.assertEqual(fc.check_restore(manifest, 8, PG), {'dataChecksums': 'UNRECORDED'})
        self.assertEqual(fc.check_restore(dict(manifest, dataChecksums='on'), 8, PG), {'dataChecksums': 'ON'})
        self.assertEqual(fc.check_restore(dict(manifest, dataChecksums='off'), 8, PG), {'dataChecksums': 'OFF'})
        self.assertEqual(fc.check_restore(dict(manifest, dataChecksums='yes'), 8, PG), {'dataChecksums': 'UNRECORDED'})

    def test_a_content_that_will_not_retain_refuses_before_writing_the_fixture(self):
        with self.assertRaisesRegex(fc.Refused, 'RETAIN'):
            self.seeded(Cluster(retain=False))
        self.assertFalse((self.root/'fixture-8').exists())

    def test_restore_creates_the_seed_secrets_and_refuses_another_population_or_postgres_image(self):
        _, chosen, _ = self.seeded()
        cluster = Cluster()
        self.assertEqual(len(fc.import_secrets(cluster, 'ns-synth-restore-1', 'restore-1', chosen['directory'])), 6)
        self.assertTrue(all(b['metadata']['labels'] == {fc.LABEL: 'restore-1'} for _, b in cluster.calls))
        seeded = fc.read_manifest(chosen['directory'])
        # A fixture without the writer-driven record (a pgstream seed) is refused.
        with self.assertRaisesRegex(fc.Refused, 'INPUT_TRANSPORT_CHANGED'):
            fc.check_restore(seeded, 8, PG)
        manifest = {**seeded, **fc.slices_record({'inputTransport':'writer-driven'})}
        fc.check_restore(manifest, 8, PG)
        record = fc.slices_record({'inputTransport':'writer-driven', 'slices':{'evaluator':2}})
        fc.check_restore({**manifest, **record}, 8, PG, 2, 'writer-driven')
        # K-free: a writer-driven fixture seeded at K=2 (or K=1) restores at K=1 and K=2.
        fc.check_restore({**manifest, **record}, 8, PG, 1, 'writer-driven')
        fc.check_restore({**manifest, 'inputTransport': 'writer-driven'}, 8, PG, 2, 'writer-driven')
        with self.assertRaisesRegex(fc.Refused, 'TENANTS_CHANGED'):
            fc.check_restore(manifest, 3000, PG)
        with self.assertRaisesRegex(fc.Refused, 'POSTGRES_IMAGE_CHANGED'):
            fc.check_restore(manifest, 8, 'r/pg@sha256:' + '3'*64)

    def test_deleting_the_fixture_sets_delete_policy_before_removing_its_contents(self):
        cluster, chosen, _ = self.seeded()
        result = fc.delete(cluster, chosen['directory'], 1e12)
        self.assertTrue(result['contentsAbsent'])
        self.assertEqual(set(cluster.policy.values()), {'Delete'})
        verbs = [c[0][:2] for c in cluster.calls]
        self.assertLess(max(i for i, v in enumerate(verbs) if v[0] == 'patch'), verbs.index(['delete', fc.CONTENTS]))

    def test_a_seed_directory_must_be_new_and_reuse_selects_existing_claims(self):
        (self.root/'taken').mkdir()
        with self.assertRaisesRegex(fc.Refused, 'SEED_DIRECTORY'):
            fc.selection('seed', self.root/'taken', 'do-block-storage', 'do-block-storage')
        self.assertEqual(fc.storage({'mode': 'disposable'}), {'mode': 'existing-claim', 'claims': fc.CLAIMS})

    def test_fixture_runs_delete_their_labelled_snapshot_contents(self):
        self.assertIn(fc.CONTENTS, rc.delete_commands(NS, RID, 120, rc.FIXTURE_SCOPED)[1][1])
        self.assertNotIn(fc.CONTENTS, rc.delete_commands(NS, RID, 120)[1][1])

    @unittest.skipUnless(BINDING and JSONNET.is_file(), 'needs K8S_FIXTURE_BINDING (deploy checkout) and jsonnet 0.21')
    def test_rendered_restore_binds_handles_in_the_fresh_namespace(self):
        _, chosen, _ = self.seeded(inputTransport='writer-driven')
        library = Path(BINDING)/'bindings/kubernetes/lib'
        seed = fc.render(str(JSONNET), library, NS, RID, chosen)['items']
        self.assertEqual(sorted(o['metadata']['name'] for o in seed), sorted(fc.CLAIMS.values()))
        self.assertTrue(all('dataSource' not in o['spec'] for o in seed))
        restore = fc.selection('restore', chosen['directory'])
        items = fc.render(str(JSONNET), library, 'ns-synth-restore-1', 'restore-1', restore, 8, PG)['items']
        self.assertEqual([o['kind'] for o in items], ['VolumeSnapshotContent', 'VolumeSnapshot']*4 + ['PersistentVolumeClaim']*4)
        for o in items:
            self.assertEqual(o['metadata']['labels'], {fc.LABEL: 'restore-1'})
            if o['kind'] == 'VolumeSnapshotContent':
                self.assertEqual(o['spec']['deletionPolicy'], 'Retain')
                self.assertTrue(o['spec']['source']['snapshotHandle'].startswith('handle-'))
                self.assertEqual(o['spec']['volumeSnapshotRef']['namespace'], 'ns-synth-restore-1')
            else:
                self.assertEqual(o['metadata']['namespace'], 'ns-synth-restore-1')
        claims = [o for o in items if o['kind'] == 'PersistentVolumeClaim']
        self.assertEqual({o['spec']['dataSource']['name'] for o in claims}, set(fc.SNAPSHOTS.values()))
        snaps = fc.snapshot_objects(str(JSONNET), library, NS, RID, chosen)['items']
        self.assertEqual({o['spec']['source']['persistentVolumeClaimName'] for o in snaps}, set(fc.CLAIMS.values()))
        with self.assertRaisesRegex(fc.Refused, 'TENANTS_CHANGED'):
            fc.render(str(JSONNET), library, 'ns-synth-restore-2', 'restore-2', restore, 9, PG)


if __name__ == '__main__':
    unittest.main()


class KeyedFixture(unittest.TestCase):
    """`standard --fixture reuse|build`: the catalog decides between restore and build-then-register."""
    def setUp(self):
        import standard_case
        import fixture_catalog
        self.sc, self.root = standard_case, Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.catalog = fixture_catalog.Catalog(self.root/'catalog.json')
        self.key = fixture_catalog.key(tenants=8, encoder=None, postgres_image='sha256:' + 'b'*64,
                                       schema='migrations-tree:' + 'c'*40, transport='writer-driven')
        self.prepared, self.launched = [], []
        def prepare(template, binding, profile, output, *, fixture, **options):
            self.prepared.append((output.name, fixture))
            return {'case': output.name}
        def fixture_key(*args, **kwargs):
            return self.key
        patches = [mock.patch.object(self.sc, 'prepare', prepare), mock.patch.object(self.sc, 'fixture_key', fixture_key)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def launch(self, bound):
        # What the seed lifecycle leaves behind: the captured manifest and Secrets in the fixture directory.
        _, chosen = self.prepared[-1]
        cluster = Cluster(pods=1)
        snapshots = {'items': [{'kind': 'VolumeSnapshot', 'metadata': {'name': n, 'namespace': NS}} for n in fc.SNAPSHOTS.values()]}
        fc.capture(cluster, NS, RID, chosen, snapshots, {'tenants': 8, 'postgresImage': PG, 'key': chosen['key'], 'dataChecksums': 'on',
                                                       'coreCommit': getattr(self, 'source', None),
                                                       **fc.slices_record({'inputTransport': 'writer-driven'})}, 1e12)
        self.launched.append(bound)

    def run_keyed(self, action, name, launch=None, **options):
        return self.sc.keyed(action, self.root, self.root, self.root/'profile.json', self.root/name, catalog=self.catalog,
                             storage_class='do-block-storage', snapshot_class='do-block-storage',
                             launch=launch or self.launch, app_image='x', core=self.root, **options)

    def test_restore_forward_uses_ancestor_and_preserves_fixture_identity(self):
        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.root), *args], text=True).strip()
        git('init', '-q')
        def commit(message):
            git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit',
                '--allow-empty', '-qm', message)
            return git('rev-parse', 'HEAD')
        original = commit('original')
        self.source = commit('seed')
        target = commit('candidate')
        self.run_keyed('build', 'seed')
        saved = self.key
        # A later core with a new migration: the migrations tree and the encoder VERSION (a function of it) both move.
        self.key = {**saved, 'schema': 'migrations-tree:' + 'd'*40, 'encoder': 'e'*16}
        with mock.patch.object(self.sc, 'resolve_image', return_value={'core': target}):
            self.run_keyed('reuse', 'forward')
        chosen = self.prepared[-1][1]
        self.assertEqual((chosen['mode'], chosen['lookup'], len(self.launched)), ('restore', 'forward', 1))
        self.assertEqual(chosen['forward'], {'sourceKey': saved, 'seededFrom': self.source, 'target': target})
        manifest = fc.read_manifest(chosen['directory'])
        fc.check_restore(manifest, 8, PG, key=self.key, forward=chosen['forward'])
        for field, value in [('history', {'mode': 'other'}), ('seed', 'other'), ('postgresImage', 'other'),
                             ('transport', 'pgstream'), ('tenants', 10), ('grants', '9'*16)]:
            with self.subTest(field=field), self.assertRaisesRegex(fc.Refused, 'FORWARD_SOURCE_CHANGED'):
                fc.check_restore(manifest, 8, PG, key={**self.key, field: value}, forward=chosen['forward'])
        self.assertFalse(fc.can_migrate_forward(self.root, target, self.source))
        self.assertFalse(fc.can_migrate_forward(self.root, '', target))
        manifest_path = Path(chosen['directory'])/fc.MANIFEST
        with mock.patch.object(self.sc, 'resolve_image', return_value={'core': target}):
            manifest_path.write_text(json.dumps(dict(manifest, bootstrapSeedCore=original)))
            result = self.run_keyed('build', 'validated-chain')
            self.assertEqual(result['forward'], {'sourceKey': saved, 'seededFrom': original, 'sourceCore': self.source, 'target': target})
            manifest_path.write_text(json.dumps(dict(manifest, bootstrapSeedCore=target)))
            with self.assertRaisesRegex(RuntimeError, 'FIXTURE_FORWARD_ANCESTRY'):
                self.run_keyed('build', 'wrong-origin')
        manifest_path.write_text(json.dumps(manifest))
        with mock.patch.object(self.sc, 'resolve_image', return_value={'core': '1'*40}):
            self.run_keyed('reuse', 'unrelated')
        self.assertEqual(self.prepared[-2][1]['mode'], 'seed')
        self.assertEqual(len(self.launched), 2)

    def test_previously_migrated_child_checks_original_seed_and_immediate_source(self):
        original, immediate, target = '1'*40, '2'*40, '3'*40
        manifest = {'fixtureId': RID, 'coreCommit': immediate, 'key': self.key, 'tenants': 8,
                    'postgresImage': PG, 'inputTransport': 'writer-driven'}
        record = {'identity': {'fixtureId': RID, 'seedCase': str(self.root)}}
        previous = {'state': 'existing-demo-unsealed', 'seededFrom': original, 'sourceCommit': immediate}
        runtime = self.root/'runtime'
        runtime.mkdir()
        (runtime/'fixture-capture.json').write_text(json.dumps({'fixtureId': RID}))
        receipt = runtime/'fixture-forward.json'
        receipt.write_text(json.dumps(previous))
        target_key = dict(self.key, schema='migrations-tree:'+'9'*40)
        for source in [manifest, dict(manifest, bootstrapSeedCore=original)]:
            origin = fc.bootstrap_origin(source, record)
            forward = fc.forward_selection(source, origin, target)
            self.assertEqual((forward['seededFrom'], forward['sourceCore']), (original, immediate))
            fc.check_restore(source, 8, PG, key=target_key, forward=forward)
            migrated = dict(previous, sourceCommit=target)
            self.assertEqual(fc.migration_receipt(json.dumps(migrated), forward), migrated)
            with self.assertRaisesRegex(fc.Refused, 'FORWARD_BOOTSTRAP_SOURCE'):
                fc.migration_receipt(json.dumps(dict(migrated, seededFrom=immediate)), forward)
            with self.assertRaisesRegex(fc.Refused, 'FORWARD_BOOTSTRAP_SOURCE'):
                fc.migration_receipt(json.dumps(dict(migrated, previousSourceCommit=original)), forward)
            with self.assertRaisesRegex(fc.Refused, 'FORWARD_SOURCE_CHANGED'):
                fc.check_restore(dict(source, coreCommit=original), 8, PG, key=target_key, forward=forward)
        receipt.write_text(json.dumps(dict(previous, sourceCommit=target)))
        with self.assertRaisesRegex(fc.Refused, 'FORWARD_SOURCE_CHANGED'):
            fc.bootstrap_origin(manifest, record)
        receipt.unlink()
        self.assertEqual(fc.bootstrap_origin(dict(manifest, bootstrapSeedCore=original), record), original)
        self.assertEqual(fc.bootstrap_origin(manifest, record), immediate)

    def test_restore_forward_requires_the_migrated_seed_at_the_expected_core(self):
        forward = {'seededFrom': 'old', 'target': 'new'}
        row = {'state': 'existing-demo-unsealed', 'seededFrom': 'old', 'sourceCommit': 'new'}
        self.assertEqual(fc.migration_receipt(json.dumps(row), forward), row)
        for change in [{'seededFrom': 'another'}, {'sourceCommit': 'other'}, {'state': 'fresh'}]:
            with self.subTest(change=change), self.assertRaisesRegex(fc.Refused, 'FORWARD_BOOTSTRAP'):
                fc.migration_receipt(json.dumps({**row, **change}), forward)

    def test_a_miss_builds_registers_and_restores_then_the_next_run_hits(self):
        self.assertEqual(self.run_keyed('reuse', 'run-1'), {'case': 'run-1'})
        (seed_case, seed), (restore_case, restore) = self.prepared
        self.assertEqual((seed_case, seed['mode'], seed['key']), ('run-1-seed', 'seed', self.key))
        self.assertEqual((restore_case, restore['mode'], restore['lookup']), ('run-1', 'restore', 'miss'))
        self.assertEqual(restore['directory'], seed['directory'])
        self.assertEqual(len(self.launched), 1)
        self.prepared.clear()
        self.run_keyed('reuse', 'run-2')
        [(case, chosen)] = self.prepared
        self.assertEqual((case, chosen['mode'], chosen['lookup'], chosen['directory']), ('run-2', 'restore', 'hit', seed['directory']))
        self.assertEqual(len(self.launched), 1)
        record = self.catalog.lookup(self.key, 'kubernetes')
        self.assertEqual(sorted(record['identity']['volumeSnapshotContents'].values()), sorted('content-' + n for n in fc.SNAPSHOTS.values()))

    def test_writer_publication_is_reserved_for_traffic_case_on_catalog_miss(self):
        volume = self.root/'traffic-volume.json'
        with mock.patch.object(self.sc, 'prepare', wraps=self.sc.prepare) as prepare:
            self.run_keyed('reuse', 'run', writer_publication=volume)
        seed, traffic = prepare.call_args_list
        self.assertNotIn('writer_publication', seed.kwargs)
        self.assertEqual(traffic.kwargs['writer_publication'], volume)

    def test_build_ahead_registers_without_a_restore_and_is_idempotent(self):
        self.assertEqual(self.run_keyed('build', 'seed-a')['fixture'], 'miss')
        self.assertEqual([c for c, f in self.prepared], ['seed-a'])
        self.assertEqual(self.run_keyed('build', 'seed-b')['fixture'], 'hit')
        self.assertEqual(len(self.launched), 1)

    def test_child_restores_the_registered_parent_and_registers_independent_snapshots(self):
        import history_continuation
        import looping_history_v2 as v2
        parent = v2.default_spec(1795463400000, deepHistoryTenants=0)
        self.key = dict(self.key, history=parent)
        def capture(_):
            _, selected = self.prepared[-1]
            output = fc.capture_target(selected)
            names = output.get('snapshotNames', fc.SNAPSHOTS)
            snapshots = {'items': [{'kind': 'VolumeSnapshot', 'metadata': {'name': n, 'namespace': NS}}
                                   for n in names.values()]}
            fc.capture(Cluster(), NS, self.prepared[-1][0], output, snapshots, {
                'key': self.key, 'history': self.key['history'], 'historyLogicalSha256': 'c' * 64,
                'tenants': 8, 'postgresImage': PG, 'coreCommit': 'a' * 40, 'dataChecksums': 'on',
                'inputTransport': 'writer-driven'}, 1e12)
        first = self.run_keyed('build', 'parent', launch=capture)
        original = fc.read_manifest(first['directory'])
        original['bootstrapSeedCore'] = 'b' * 40
        (Path(first['directory'])/fc.MANIFEST).write_text(json.dumps(original))
        child = history_continuation.derive(parent, first['digest'], original['historyLogicalSha256'], 4)
        self.key = dict(self.key, history=child)
        with mock.patch.object(self.sc, 'resolve_image', return_value={'core': 'a' * 40}):
            second = self.run_keyed('build', 'child', launch=capture)
        selected = self.prepared[-1][1]
        self.assertEqual((selected['mode'], selected['directory'], selected['digest']),
                         ('restore', first['directory'], first['digest']))
        self.assertEqual(selected['captureAs']['directory'], second['directory'])
        self.assertEqual(fc.read_manifest(second['directory'])['bootstrapSeedCore'], 'b' * 40)
        self.assertNotEqual(first['digest'], second['digest'])
        self.assertEqual(original, fc.read_manifest(first['directory']))
        self.assertTrue(set(original['handles'].values()).isdisjoint(fc.read_manifest(second['directory'])['handles'].values()))
        self.run_keyed('reuse', 'traffic')
        self.assertEqual(self.prepared[-1][1]['digest'], second['digest'])

    def test_a_failed_build_is_recorded_and_the_next_lookup_builds_again(self):
        def broken(bound):
            raise RuntimeError('K8S_JOB_FAILED_PROVISION')
        with self.assertRaisesRegex(RuntimeError, 'PROVISION'):
            self.run_keyed('reuse', 'run-1', launch=broken)
        self.assertIsNone(self.catalog.lookup(self.key, 'kubernetes'))
        self.prepared.clear()
        self.run_keyed('reuse', 'run-2')
        self.assertEqual([f['mode'] for c, f in self.prepared], ['seed', 'restore'])

    def test_a_restore_refuses_a_fixture_recorded_under_another_key(self):
        self.run_keyed('build', 'seed-a')
        manifest = fc.read_manifest(self.prepared[0][1]['directory'])
        fc.check_restore(manifest, 8, PG, 1, key=self.key)
        with self.assertRaisesRegex(fc.Refused, 'KEY_CHANGED'):
            fc.check_restore(manifest, 8, PG, 1, key={**self.key, 'tenants': 9})
