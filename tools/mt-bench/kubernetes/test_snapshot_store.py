"""Restore qualification and runs from its capture (lane R6-RESTONLY): case fields, the premade-window age check (red
control), exact kept-snapshot exemption, private custody round trip, the snapshot receipt, claim sizes and the signals."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import time
import unittest

import case_file
import fixture_copy
import fresh_copy
import restore_only
import snapshot_store
import volume_warm
from test_case_file import case as make_case

DAY = 86_400_000
LOOPING = {'mode': 'synthetic-history-looping-2d-v2'}


class CaseFields(unittest.TestCase):
    def test_restore_only_and_from_snapshot_validate(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = make_case(tmp)
            ok = dict(c, restoreOnly={'snapshotClass': 'do-block-storage', 'keepDirectory': '/keep'})
            self.assertIs(case_file.validate(ok), ok)
            for bad in ({'snapshotClass': 'x'}, {'snapshotClass': 'x', 'keepDirectory': 'relative'}):
                with self.assertRaisesRegex(case_file.CaseError, 'CASE_RESTORE_ONLY'):
                    case_file.validate(dict(c, restoreOnly=bad))
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_RESTORE_ONLY_RUNS_ALONE'):
                case_file.validate(dict(ok, fromSnapshot={'fixtureId': 'a-ladder-a1', 'directory': '/keep'}))
            fs = dict(c, fromSnapshot={'fixtureId': 'r6rq3k-ladder-a1', 'directory': '/keep'})
            self.assertIs(case_file.validate(fs), fs)
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_FROM_SNAPSHOT'):
                case_file.validate(dict(c, fromSnapshot={'fixtureId': 'Bad_Id', 'directory': '/keep'}))
            no_copy = {k: v for k, v in fs.items() if k != 'freshCopy'}
            with self.assertRaises(case_file.CaseError):
                case_file.validate(no_copy)

    def test_manifest_carries_the_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, case_file.WORKSPACE = case_file.WORKSPACE, Path(tmp) / 'ws'
            self.addCleanup(setattr, case_file, 'WORKSPACE', old)
            c = make_case(tmp)
            core = case_file.pin_checkout('core', c['pins']['core']['commit']) / 'scripts'
            core.mkdir(parents=True)
            (core / 'seal-devicestatus.js').write_text("'use strict';\n\nconst AHEAD_DAYS = 7;\n")
            m = case_file.build_manifest(dict(c, fromSnapshot={'fixtureId': 'r6rq3k-ladder-a1', 'directory': '/keep'}), check_git=False)
            self.assertEqual(m['standard']['fromSnapshot'], {'fixtureId': 'r6rq3k-ladder-a1', 'directory': '/keep',
                                                             'premadeDays': 7, 'premadeSource': 'scripts/seal-devicestatus.js:3'})
            m = case_file.build_manifest(dict(c, restoreOnly={'snapshotClass': 's', 'keepDirectory': '/keep'}), check_git=False)
            self.assertEqual(m['standard']['restoreOnly'], {'snapshotClass': 's', 'keepDirectory': '/keep', 'campaign': 'b1'})
            self.assertEqual(snapshot_store.expected_ids(m['standard']), ['b1-ladder-a1'])


def manifest(anchor, captured=None, fixture_id='q-ladder-a1'):
    return {'version': 1, 'fixtureId': fixture_id, 'driver': 'dobs.csi.digitalocean.com', 'snapshotClass': 's',
            'storageClass': 's', 'handles': {p: 'h-' + p for p in fixture_copy.PARTS},
            'seedContents': {p: 'c-' + p for p in fixture_copy.PARTS},
            'sizes': {**dict.fromkeys(fixture_copy.PARTS, '1Gi'), 'postgres': '60Gi'}, 'secrets': ['ns-ca'],
            'capturedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime((captured or anchor) / 1000)),
            'restore': {'history': dict(LOOPING, anchorUnixMs=anchor)}}


class Age(unittest.TestCase):
    window = {'premadeDays': 7, 'premadeSource': 'scripts/seal-devicestatus.js:38'}

    def test_inside_and_outside_the_premade_window(self):
        anchor = 1_796_000_000_000 // 300_000 * 300_000
        horizon = (anchor // DAY + 8) * DAY
        inside = snapshot_store.age(manifest(anchor), self.window, 3600, anchor + 3600_000)
        self.assertTrue(inside['insideWindow'])
        self.assertEqual(inside['premadeHorizonUnixMs'], horizon)
        self.assertEqual(inside['ageSecondsAtLaunch'], 3600.0)
        self.assertIs(snapshot_store.require_inside(inside), inside)
        # Red control: the run ends one millisecond after the last premade day.
        late = snapshot_store.age(manifest(anchor), self.window, 0, horizon + 1)
        self.assertFalse(late['insideWindow'])
        with self.assertRaisesRegex(snapshot_store.Refused, 'K8S_SNAPSHOT_OUTSIDE_PREMADE_WINDOW'):
            snapshot_store.require_inside(late)
        edge = snapshot_store.age(manifest(anchor), self.window, 0, horizon)
        self.assertTrue(edge['insideWindow'])

    def test_clinical_window_reported_beside_it(self):
        anchor = 1_796_000_000_000 // 300_000 * 300_000
        record = snapshot_store.age(manifest(anchor), self.window, 0, anchor + 25 * 3600_000)
        self.assertTrue(record['insideWindow'])
        self.assertFalse(record['insideClinicalWindow'])

    def test_unknown_window_refused(self):
        with self.assertRaisesRegex(snapshot_store.Refused, 'PREMADE_WINDOW_UNKNOWN'):
            snapshot_store.age(manifest(0), {}, 0, 0)

    def test_premade_window_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(snapshot_store.premade_window(tmp, required=False), {})
            with self.assertRaisesRegex(snapshot_store.Refused, 'PREMADE_WINDOW_SOURCE'):
                snapshot_store.premade_window(tmp)


class Kept(unittest.TestCase):
    def content(self, name, fixture=None, run=None):
        labels = {}
        if fixture:
            labels[snapshot_store.FIXTURE_LABEL] = fixture
        if run:
            labels['nightscout.org/run-id'] = run
        return {'metadata': {'name': name, 'labels': labels}, 'spec': {'deletionPolicy': 'Retain'}}

    def test_exactly_the_named_fixture(self):
        items = [self.content('a', 'q-ladder-a1'), self.content('b', 'q-ladder-a2'), self.content('c')]
        self.assertEqual(snapshot_store.kept(items, ['q-ladder-a1']), ['a'])

    def test_census_counts_other_fixture_labels_of_the_campaign(self):
        import campaign
        contents = [self.content('kept', 'q-ladder-a1'), self.content('stray', 'q-ladder-a9'),
                    self.content('other', 'z-ladder-a1'), self.content('run', run='q-ladder-a1')]

        def call(argv, data=None, check=True):
            if argv[:2] == ['get', 'volumesnapshotcontents']:
                return json.dumps({'items': contents})
            if 'namespace' in argv and '--ignore-not-found=true' in argv:
                return ''
            return json.dumps({'items': []})

        class Store:
            def bucket_exists(self):
                return False
        m = {'campaign': 'q', 'standard': {'restoreOnly': {'campaign': 'q'}}}
        result = campaign.census(m, Store(), call)
        self.assertEqual(result['retainedByFixture'], ['kept'])
        self.assertEqual(result['billable']['volumeSnapshotContents'], ['run', 'stray'])


class Custody(unittest.TestCase):
    def test_publish_export_import_sync_round_trip(self):
        objects = {}

        def k(args, body=None):          # controller-side kubectl (lifecycle k)
            objects[(body['kind'], body['metadata']['name'])] = body
            return b'ok'

        def call(argv, data=None, check=True):   # workstation / controller kubectl caller
            if argv[:1] == ['-n'] and argv[2] == 'get':
                kind = {'configmap': 'ConfigMap', 'secret': 'Secret'}[argv[3]]
                return json.dumps(objects[(kind, argv[4])])
            if argv[:1] == ['apply']:
                body = json.loads(data)
                objects[(body['kind'], body['metadata']['name'])] = body
                return 'applied'
            raise AssertionError(argv)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            source = tmp / 'q-ladder-a1'
            snapshot_store.write_private(source, json.dumps(manifest(1_796_000_000_000)), b'[{"name":"ns-ca","data":"c3ludGhldGljLXBheWxvYWQ="}]')
            snapshot_store.publish(k, 'q-ladder-a1', 'q', source)
            cm = objects[('ConfigMap', 'snapshot-q-ladder-a1')]
            self.assertEqual(cm['metadata']['labels'], {'nightscout.org/campaign': 'q', 'nightscout.org/fixture': 'q-ladder-a1'})
            self.assertNotIn('c3ludGhldGljLXBheWxvYWQ', json.dumps(cm))   # the Secrets' data travel only in the Secret
            keep = tmp / 'keep'
            exported = snapshot_store.export(call, 'q-ladder-a1', keep)
            self.assertEqual(exported['fixtureId'], 'q-ladder-a1')
            self.assertEqual(stat.S_IMODE(os.stat(keep / 'q-ladder-a1').st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(os.stat(keep / 'q-ladder-a1' / fixture_copy.SECRETS).st_mode), 0o600)
            with self.assertRaises(FileExistsError):    # never overwritten
                snapshot_store.export(call, 'q-ladder-a1', keep)
            objects.clear()
            snapshot_store.import_(call, 'q-ladder-a1', keep, 'p3k')
            self.assertEqual(objects[('Secret', 'snapshot-q-ladder-a1')]['metadata']['labels']['nightscout.org/campaign'], 'p3k')
            synced = snapshot_store.sync(call, 'q-ladder-a1', tmp / 'work')
            self.assertEqual((synced / fixture_copy.SECRETS).read_bytes(), b'[{"name":"ns-ca","data":"c3ludGhldGljLXBheWxvYWQ="}]')
            self.assertEqual(fixture_copy.selection('restore', synced)['snapshotClass'], 's')

    def test_wrong_fixture_label_refused(self):
        bad = {'metadata': {'labels': {'nightscout.org/fixture': 'other'}}, 'data': {}}
        call = lambda argv, data=None, check=True: json.dumps(bad)
        with self.assertRaisesRegex(snapshot_store.Refused, 'OBJECT_LABEL'):
            snapshot_store.export(call, 'q-ladder-a1', '/nonexistent')


class Receipt(unittest.TestCase):
    receipt = {'status': 'LOADED', 'source': {'core': 'a' * 40, 'deploy': 'd' * 40, 'harness': 'e' * 40},
               'namespaceUid': 'old-ns', 'postgresPodUid': 'old-pg', 'pendingAtMs': 1000, 'history': {'anchorUnixMs': 900}}

    def test_from_snapshot_is_this_runs_receipt(self):
        source = {'core': 'a' * 40, 'deploy': 'd' * 40, 'harness': 'f' * 40}
        out = fresh_copy.from_snapshot(self.receipt, ('ns', 'pg'), source, 5000, {'fixtureId': 'q-ladder-a1'})
        self.assertEqual((out['namespaceUid'], out['postgresPodUid'], out['pendingAtMs'], out['source']), ('ns', 'pg', 5000, source))
        self.assertEqual(out['snapshot']['restorePendingAtMs'], 1000)
        self.assertEqual(out['snapshot']['restoreSource']['harness'], 'e' * 40)
        self.assertEqual(self.receipt['pendingAtMs'], 1000)   # the capture's receipt is not changed

    def test_another_candidate_or_an_early_start_refused(self):
        with self.assertRaisesRegex(ValueError, 'CANDIDATE_CHANGED'):
            fresh_copy.from_snapshot(self.receipt, ('ns', 'pg'), {'core': 'b' * 40, 'deploy': 'd' * 40, 'harness': 'f'}, 5000, {})
        with self.assertRaisesRegex(ValueError, 'EVALUATOR_START'):
            fresh_copy.from_snapshot(self.receipt, ('ns', 'pg'), dict(self.receipt['source']), 999, {})

    def test_consumer_from_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / fresh_copy.SETTINGS
            path.parent.mkdir(parents=True)
            path.write_text("const IDENTITY = Object.freeze({\n  evaluatorConsumer: 'evaluator-compose-demo', realtimeConsumer: 'r',\n")
            self.assertEqual(fresh_copy.evaluator_consumer(tmp), 'evaluator-compose-demo-completed')
            with self.assertRaisesRegex(ValueError, 'CONSUMER_SOURCE'):
                fresh_copy.evaluator_consumer(Path(tmp) / 'missing')


class ClaimSizes(unittest.TestCase):
    def test_never_smaller_than_the_snapshot(self):
        sizes = {'postgres': '60Gi', 'vault': '1Gi'}
        self.assertEqual(fixture_copy.claim_sizes(sizes, '90Gi')['postgres'], '90Gi')
        self.assertEqual(fixture_copy.claim_sizes(sizes, '40Gi')['postgres'], '60Gi')
        self.assertEqual(fixture_copy.claim_sizes({'postgres': str(60 * 2**30 + 1)}, '10Gi')['postgres'], '61Gi')
        self.assertEqual(fixture_copy.claim_sizes(sizes), sizes)


class Signals(unittest.TestCase):
    def test_sample_parse_and_peaks(self):
        raw = '100 900 50 1200 2000 9000\n7|3\n'
        row = restore_only.parse_sample(raw)
        self.assertEqual((row['walBytes'], row['baseBytes'], row['tempBytes'], row['volumeUsedBytes']), (100, 850, 50, 2000))
        rows = [dict(row, atMs=1), dict(restore_only.parse_sample('300 100 0 500 2500 9000\n9|4'), atMs=2), {'atMs': 3, 'error': 'x'}]
        out = restore_only.peaks(rows)
        self.assertEqual(out['peak']['walBytes'], 300)
        self.assertEqual(out['peak']['baseBytes'], 850)
        self.assertEqual(out['atVolumePeak']['atMs'], 2)
        self.assertEqual((out['samples'], out['failedSamples']), (3, 1))
        self.assertEqual(restore_only.peaks([{'atMs': 1, 'error': 'x'}])['status'], 'UNMEASURED')

    def test_sampler_records_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            def read():
                raise RuntimeError('exec')
            sampler = restore_only.Sampler(read, Path(tmp) / 'disk.jsonl', interval=0.01)
            sampler.sample()
            self.assertIn('error', json.loads((Path(tmp) / 'disk.jsonl').read_text()))

    def test_allocation_split_and_tenant_days(self):
        doc = {'databaseBytes': 1000, 'relations': [{'owner_schema': 'a', 'component': 'data', 'bytes': 600},
                                                    {'owner_schema': 'a', 'component': 'index', 'bytes': 100},
                                                    {'owner_schema': 'b', 'component': 'data', 'bytes': 200}]}
        split = restore_only.allocation_split(doc)
        self.assertEqual(split['schemas'], {'a': 700, 'b': 200})
        self.assertEqual(split['components'], {'data': 800, 'index': 100})
        fixture = {'tenants': [{'seeded': True, 'domains': {'entries': {'count': 2, 'first': 0, 'last': 2 * DAY}}},
                               {'seeded': True, 'domains': {'entries': {'count': 2, 'first': DAY, 'last': 2 * DAY}}},
                               {'seeded': False, 'domains': {}}]}
        days = restore_only.tenant_days(fixture)
        self.assertEqual((days['tenantDays'], days['seededTenants']), (3.0, 2))
        self.assertEqual(restore_only.bytes_per_tenant_day(900, days), 300.0)

    def test_fixture_manifest_found_by_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'fixture200').mkdir()
            body = json.dumps({'tenants': []}).encode()
            (Path(tmp) / 'fixture200' / 'MANIFEST.json').write_bytes(body)
            receipt = Path(tmp) / 'fixture200.r2.receipt.json'
            self.assertEqual(restore_only.fixture_manifest_for(receipt, hashlib.sha256(body).hexdigest()), {'tenants': []})
            self.assertIsNone(restore_only.fixture_manifest_for(receipt, '0' * 64))

    def test_warm(self):
        ticks = iter([0.0, 4.0])
        out = volume_warm.warm(lambda args, seconds: b'4000\n', 60, clock=lambda: next(ticks))
        self.assertEqual((out['status'], out['bytes'], out['seconds'], out['bytesPerSecond']), ('MEASURED', 4000, 4.0, 1000.0))

        def fails(args, seconds):
            raise RuntimeError('exec')
        self.assertEqual(volume_warm.warm(fails, 60)['status'], 'UNMEASURED')


class Outcome(unittest.TestCase):
    def test_restore_only_outcome(self):
        import campaign
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp) / 'runtime'
            runtime.mkdir()
            self.assertEqual(campaign.restore_only_outcome(Path(tmp), 1)['state'], 'failed')
            (runtime / 'restore-only.json').write_text(json.dumps({'status': 'LOADED'}))
            (runtime / 'fixture-capture.json').write_text('{}')
            self.assertEqual(campaign.restore_only_outcome(Path(tmp), 0)['state'], 'failed')   # not yet published
            (runtime / 'snapshot-published.json').write_text('{}')
            self.assertEqual(campaign.restore_only_outcome(Path(tmp), 0)['verdict'], 'OBSERVED')


if __name__ == '__main__':
    unittest.main()
