"""Fixture key and local catalog: a hit restores, a miss builds then registers."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

import fixture_catalog as fc

APP, LATER = 'sha256:' + 'a'*64, 'sha256:' + 'd'*64


def key(**changes):
    return fc.key(**{'tenants': 8, 'postgres_major': 16, **changes})


class Key(unittest.TestCase):
    def test_every_field_changes_the_digest(self):
        base = fc.digest(key())
        for change in ({'tenants': 9}, {'postgres_major': 17}, {'transport': 'writer-driven'}, {'seed': 'other'},
                       {'evaluator_slices': 2}, {'history': {'mode': 'synthetic-sgv-6h-v1', 'anchorMs': 1}}):
            self.assertNotEqual(fc.digest(key(**change)), base, change)
        self.assertEqual(fc.digest(key()), base)

    def test_the_key_holds_only_what_the_data_is(self):
        # Ruling "fixture identity is the data spec" (2026-12-02): no image, migrations tree or encoder in the key.
        self.assertEqual(sorted(key()), ['evaluatorSlices', 'history', 'postgresMajor', 'seed', 'tenants', 'transport'])
        self.assertEqual(sorted(key(transport='writer-driven')), ['history', 'postgresMajor', 'seed', 'tenants', 'transport'])

    def test_the_postgres_major_is_read_from_the_image_environment(self):
        self.assertEqual(fc.postgres_major(['PATH=/x', 'PG_MAJOR=16', 'PG_VERSION=16.15']), 16)
        with self.assertRaises(fc.Refused):
            fc.postgres_major(['PATH=/x'])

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
        for change in ({'tenants': 0}, {'postgres_major': '16'}, {'transport': 'mongo'}, {'seed': '/abs/dir'},
                       {'evaluator_slices': 0}):
            with self.assertRaises(fc.Refused):
                key(**change)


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

    def test_a_refused_entry_is_a_miss_for_that_image_only_and_the_next_build_replaces_it(self):
        old = self.built(key())
        self.catalog.refuse(key(), 'kubernetes', APP, 'MIG_DRIFT')
        self.assertIsNone(self.catalog.lookup(key(), 'kubernetes', APP))
        self.assertIsNotNone(self.catalog.lookup(key(), 'kubernetes', LATER))
        self.assertIsNotNone(self.catalog.lookup(key(), 'kubernetes'))
        with self.assertRaisesRegex(fc.Refused, 'ALREADY_BUILT'):
            self.catalog.reserve(key(), 'kubernetes', LATER)
        directory = self.catalog.reserve(key(), 'kubernetes', APP)
        directory.mkdir(mode=0o700)
        new = self.catalog.register(key(), 'kubernetes', {})
        self.assertEqual((new['replaces'], 'refusedBy' in new), (old['directory'], False))
        self.assertEqual(self.catalog.lookup(key(), 'kubernetes', APP)['directory'], str(directory))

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
        for name, value in (('fixture_key', lambda config, seed: key(seed=seed)), ('fixture_image', lambda config: APP)):
            p = mock.patch.object(runner, name, value)
            p.start()
            self.addCleanup(p.stop)

    def build(self, config, value, root, catalog, image=None):
        directory = catalog.reserve(value, 'compose', image)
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

    def run_directory(self, lookup, log):
        root = self.root/'run'
        root.mkdir()
        (root/'fixture-key.json').write_text(json.dumps({'key': key(), 'image': LATER, 'lookup': lookup}))
        (root/'fixture').mkdir()
        (root/'fixture/deployment-stages.json').write_text(json.dumps([{'name': 'bootstrap', **log}]))
        return root

    def test_a_migrate_up_refusal_of_a_restored_copy_is_recorded_against_the_image(self):
        record = self.built_compose()
        root = self.run_directory('hit', {'migrateRefusal': 'MIG_DRIFT'})
        self.assertEqual(self.runner.refused_restore(root, self.catalog), 'MIG_DRIFT')
        self.assertIsNone(self.catalog.lookup(key(), 'compose', LATER))
        self.assertEqual(self.catalog.lookup(key(), 'compose', APP)['directory'], record['directory'])

    def test_other_deploy_failures_and_fresh_builds_record_nothing(self):
        self.built_compose()
        for lookup, log in (('hit', {}), ('miss', {'migrateRefusal': 'MIG_DRIFT'})):
            root = self.run_directory(lookup, log)
            self.assertIsNone(self.runner.refused_restore(root, self.catalog))
            shutil.rmtree(root)
        self.assertIsNotNone(self.catalog.lookup(key(), 'compose', LATER))

    def test_a_refused_attempt_is_set_aside_and_the_run_goes_again_once(self):
        target, attempts = self.root/'out', []
        def attempt():
            target.mkdir()
            attempts.append(target.name)
            if len(attempts) == 1:
                raise Exception('M7_FIXTURE_REFUSED:MIG_DRIFT')
            return 'done'
        self.assertEqual(self.runner.rebuilding(target, attempt), 'done')
        self.assertEqual((len(attempts), (self.root/'out-refused').is_dir()), (2, True))
        with self.assertRaisesRegex(Exception, 'M7_RUNNER_POINT_INCOMPLETE'):
            self.runner.rebuilding(self.root/'x', lambda: (_ for _ in ()).throw(Exception('M7_RUNNER_POINT_INCOMPLETE')))

    def built_compose(self):
        directory = self.catalog.reserve(key(), 'compose')
        directory.mkdir(mode=0o700)
        return self.catalog.register(key(), 'compose', {})

    def test_a_copy_recorded_under_another_key_is_refused(self):
        config, seed = self.runner.fixture_request({'prepare': {'fixture': 'reuse'}})
        _, keyed = self.runner.resolve_fixture(config, seed, self.root/'run-1', self.catalog, self.build)
        (Path(keyed['snapshot'])/'key.json').write_text(json.dumps(key(tenants=9)))
        with self.assertRaisesRegex(Exception, 'M7_FIXTURE_KEY_CHANGED'):
            self.runner.resolve_fixture(config, seed, self.root/'run-2', self.catalog, self.build)
