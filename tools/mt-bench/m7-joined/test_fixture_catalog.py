"""Fixture key and local catalog: a hit restores, a miss builds then registers."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import fixture_catalog as fc

ENC, PG = 'a'*16, 'sha256:' + 'b'*64
SCHEMA = 'migrations-tree:' + 'c'*40


def key(**changes):
    return fc.key(**{'tenants': 8, 'encoder': ENC, 'postgres_image': PG, 'schema': SCHEMA, **changes})


class Key(unittest.TestCase):
    def test_every_field_changes_the_digest(self):
        base = fc.digest(key())
        for change in ({'tenants': 9}, {'encoder': 'd'*16}, {'encoder': None}, {'postgres_image': 'sha256:' + 'e'*64},
                       {'schema': 'migrations-tree:' + 'f'*40}, {'transport': 'writer-driven'}, {'seed': 'other'},
                       {'evaluator_slices': 2}, {'history': {'mode': 'synthetic-sgv-6h-v1', 'anchorMs': 1}}):
            self.assertNotEqual(fc.digest(key(**change)), base, change)
        self.assertEqual(fc.digest(key()), base)

    def test_the_application_image_is_not_in_the_key(self):
        # Brief HARNESS-PINS item 3: a later image with the same migrations tree and encoder restores the same fixture.
        self.assertNotIn('image', key())
        with self.assertRaises(TypeError):
            fc.key(tenants=8, image='sha256:' + 'a'*64, postgres_image=PG, schema=SCHEMA)

    def test_image_inputs_are_read_from_the_image_in_one_run(self):
        calls = []
        def run(argv, **kw):
            calls.append(argv)
            return answers.pop(0)
        answers = ['{"encoder":"0123456789abcdef","grants":"fedcba9876543210"}', '{"encoder":null,"grants":"fedcba9876543210"}',
                   '{"encoder":"not-a-version","grants":"fedcba9876543210"}', '{"encoder":null}']
        self.assertEqual(fc.image_inputs('img@sha256:' + 'a'*64, run=run), {'encoder': '0123456789abcdef', 'grants': 'fedcba9876543210'})
        self.assertIsNone(fc.image_inputs('img', run=run)['encoder'])
        for _ in range(2):
            with self.assertRaises(fc.Refused):
                fc.image_inputs('img', run=run)
        self.assertEqual(calls[0][:8], ['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'node', 'img@sha256:' + 'a'*64])
        self.assertEqual(json.loads(calls[0][-1]), list(fc.GRANT_SOURCES))

    def test_grants_digest_is_a_key_field(self):
        # Ruling 2026-12-02 item 3 (temporary): a different grants/policy digest is a different fixture.
        self.assertNotEqual(fc.digest(key(grants='1'*16)), fc.digest(key(grants='2'*16)))
        with self.assertRaises(fc.Refused):
            key(grants='short')

    @unittest.skipUnless(shutil.which('node'), 'node is not installed')
    def test_grants_digest_moves_with_a_grant_source_and_not_with_an_unrelated_file(self):
        # The image's own script, run with this machine's node against a scratch /opt/app stand-in.
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)
            for name in fc.GRANT_SOURCES + ('lib/server/unrelated.js',):
                (app/name).parent.mkdir(parents=True, exist_ok=True)
                (app/name).write_text('// ' + name + '\n')
            script = fc.IMAGE_SCRIPT.replace("'/opt/app/'", repr(str(app) + '/'))

            def read():
                return json.loads(subprocess.check_output(['node', '-e', script, json.dumps(fc.GRANT_SOURCES)], text=True))['grants']
            base = read()
            (app/'lib/server/unrelated.js').write_text('// changed\n')
            self.assertEqual(read(), base)                       # an unrelated core change: same key (hit)
            (app/'deploy/multitenant/registry-bootstrap.js').write_text('// another Vault policy\n')
            self.assertNotEqual(read(), base)                    # a grant source change: another key (miss)

    def test_the_ordinary_seed_history_is_no_history(self):
        ordinary = {'additionalSeedRows': 0, 'mode': 'existing-provisioner-only', 'retention': 'UNMEASURED'}
        self.assertEqual(key(history=ordinary), key())

    def test_evaluator_k_leaves_the_key_only_for_a_k_free_transport(self):
        # Writer-driven fixtures are K-free: one seed serves K=1 and K=2.
        self.assertIn('writer-driven', fc.K_FREE_TRANSPORTS)
        self.assertNotIn('evaluatorSlices', key(transport='writer-driven'))
        self.assertEqual(fc.digest(key(transport='writer-driven', evaluator_slices=2)), fc.digest(key(transport='writer-driven')))
        self.assertEqual(key(transport='writer-driven')['transport'], 'writer-driven')
        # pgstream keeps K.
        self.assertEqual(key()['evaluatorSlices'], 1)
        self.assertNotEqual(fc.digest(key(evaluator_slices=2)), fc.digest(key()))

    def test_malformed_inputs_refuse(self):
        for change in ({'tenants': 0}, {'encoder': 'sha256:' + 'a'*64}, {'encoder': 'A'*16}, {'transport': 'mongo'}, {'seed': '/abs/dir'},
                       {'schema': 'abc'}, {'evaluator_slices': 0}):
            with self.assertRaises(fc.Refused):
                key(**change)

    def test_schema_is_the_migrations_tree_at_the_image_commit(self):
        repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, repo)
        git = lambda *a: subprocess.run(['git', '-C', str(repo), *a], check=True, capture_output=True, text=True).stdout.strip()
        git('init', '-q')
        (repo/'migrations').mkdir()
        (repo/'migrations/a.json').write_text('{}')
        (repo/'README').write_text('x')
        git('add', '.'); git('-c', 'user.name=t', '-c', 'user.email=t@example.test', 'commit', '-qm', 'one')
        first = git('rev-parse', 'HEAD')
        (repo/'README').write_text('y')
        git('-c', 'user.name=t', '-c', 'user.email=t@example.test', 'commit', '-qam', 'docs only')
        docs = git('rev-parse', 'HEAD')
        (repo/'migrations/a.json').write_text('{"v":2}')
        git('-c', 'user.name=t', '-c', 'user.email=t@example.test', 'commit', '-qam', 'schema')
        self.assertEqual(fc.schema(repo, first), fc.schema(repo, docs))
        self.assertNotEqual(fc.schema(repo, first), fc.schema(repo, git('rev-parse', 'HEAD')))


class CatalogFile(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.catalog = fc.Catalog(self.root/'catalog.json')

    def built(self, value, platform='kubernetes'):
        directory = self.catalog.reserve(value, platform)
        directory.mkdir(mode=0o700)
        return self.catalog.register(value, platform, {'id': directory.name})

    def test_miss_build_register_then_hit_on_that_platform_only(self):
        self.assertIsNone(self.catalog.lookup(key(), 'kubernetes'))
        record = self.built(key())
        self.assertEqual(self.catalog.lookup(key(), 'kubernetes')['directory'], record['directory'])
        self.assertIsNone(self.catalog.lookup(key(), 'compose'))
        self.assertIsNone(self.catalog.lookup(key(tenants=9), 'kubernetes'))
        self.assertEqual(self.catalog.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(Path(str(self.catalog.path) + '.lock').stat().st_mode & 0o777, 0o600)

    def test_a_building_record_is_not_a_hit_and_refuses_a_second_live_builder(self):
        self.catalog.reserve(key(), 'kubernetes')
        self.assertIsNone(self.catalog.lookup(key(), 'kubernetes'))
        with self.assertRaisesRegex(fc.Refused, 'BUILD_IN_PROGRESS'):
            self.catalog.reserve(key(), 'kubernetes')

    def test_a_dead_builder_or_a_failed_build_can_be_rebuilt(self):
        self.catalog.reserve(key(), 'kubernetes')
        with mock.patch.object(fc, '_alive', return_value=False):
            self.catalog.reserve(key(), 'kubernetes')
        self.catalog.failed(key(), 'kubernetes', 'K8S_X')
        self.assertIsNone(self.catalog.lookup(key(), 'kubernetes'))
        self.built(key())
        self.assertIsNotNone(self.catalog.lookup(key(), 'kubernetes'))

    def test_a_ready_fixture_is_not_built_twice_and_a_retired_one_misses(self):
        record = self.built(key())
        with self.assertRaisesRegex(fc.Refused, 'ALREADY_BUILT'):
            self.catalog.reserve(key(), 'kubernetes')
        self.assertTrue(self.catalog.retire(record['directory']))
        self.assertIsNone(self.catalog.lookup(key(), 'kubernetes'))
        self.built(key())

    def test_a_missing_directory_is_a_miss(self):
        record = self.built(key())
        os.rmdir(record['directory'])
        self.assertIsNone(self.catalog.lookup(key(), 'kubernetes'))

    def test_list_reads_the_catalog(self):
        self.built(key())
        self.assertEqual(json.loads(json.dumps(self.catalog.entries()))[fc.digest(key())]['key'], key())


if __name__ == '__main__':
    unittest.main()


class ComposeRunner(unittest.TestCase):
    """runner.py `prepare.fixture: reuse`: the catalog decides between restore and build-then-register."""
    def setUp(self):
        import runner
        self.runner, self.root = runner, Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.catalog = fc.Catalog(self.root/'catalog.json')
        self.builds = []
        p = mock.patch.object(runner, 'fixture_key', lambda config, seed: key(seed=seed))
        p.start()
        self.addCleanup(p.stop)

    def build(self, config, value, root, catalog):
        directory = catalog.reserve(value, 'compose')
        directory.mkdir(mode=0o700)
        (directory/'key.json').write_text(json.dumps(value))
        self.builds.append((config, root.name))
        return catalog.register(value, 'compose', {'buildCase': str(root)})

    def test_a_hand_named_snapshot_is_refused_and_no_request_is_plain(self):
        with self.assertRaisesRegex(Exception, 'M7_FIXTURE_BY_KEY_REQUIRED'):
            self.runner.fixture_request({'prepare': {'fixture-snapshot': '/x'}})
        self.assertIsNone(self.runner.fixture_request({'prepare': {'tenants': 8}}))
        with self.assertRaisesRegex(Exception, 'M7_FIXTURE_REQUEST'):
            self.runner.fixture_request({'prepare': {'fixture': 'latest'}})

    def test_a_miss_builds_once_then_runs_restore_the_same_copy(self):
        config, seed = self.runner.fixture_request({'prepare': {'tenants': 8, 'fixture': 'reuse', 'fixture-seed': 'n8'}})
        self.assertNotIn('fixture', config['prepare'])
        first, keyed = self.runner.resolve_fixture(config, seed, self.root/'run-1', self.catalog, self.build)
        self.assertEqual((keyed['lookup'], self.builds[0][1]), ('miss', 'run-1-seed'))
        self.assertNotIn('fixture-snapshot', self.builds[0][0]['prepare'])
        second, keyed = self.runner.resolve_fixture(config, seed, self.root/'run-2', self.catalog, self.build)
        self.assertEqual((keyed['lookup'], len(self.builds)), ('hit', 1))
        self.assertEqual(first['prepare']['fixture-snapshot'], second['prepare']['fixture-snapshot'])
        self.assertEqual(keyed['key']['seed'], 'n8')

    def test_a_copy_recorded_under_another_key_is_refused(self):
        config, seed = self.runner.fixture_request({'prepare': {'fixture': 'reuse'}})
        _, keyed = self.runner.resolve_fixture(config, seed, self.root/'run-1', self.catalog, self.build)
        (Path(keyed['snapshot'])/'key.json').write_text(json.dumps(key(tenants=9)))
        with self.assertRaisesRegex(Exception, 'M7_FIXTURE_KEY_CHANGED'):
            self.runner.resolve_fixture(config, seed, self.root/'run-2', self.catalog, self.build)
