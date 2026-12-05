"""Same-day snapshot reruns (rerun_snapshot.py): the first run's capture at LOADED, the rerun's lookup and window, and
the rerun's restore receipt. Offline: kubectl is a fake."""
import base64
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

import campaign
import fixture_copy
import fresh_copy
import k_receipt
import populated_history
import rerun_snapshot
import fixture_catalog

HOUR_MS = 3_600_000
DAY_S = 86400


class Kube:
    """Answers the calls fixture_copy.create/capture and campaign.sync_catalog make."""

    def __init__(self, namespace):
        self.ns, self.calls, self.objects = namespace, [], {}

    def __call__(self, args, body=None):
        self.calls.append(list(args))
        if args[0] == 'create':
            meta = body['metadata']
            self.objects[meta['name']] = body
            return json.dumps({'kind': body['kind'], 'metadata': dict(meta, uid='uid-' + meta['name'])}).encode()
        if args[:2] == ['get', 'volumesnapshot']:
            return json.dumps({'status': {'readyToUse': True, 'boundVolumeSnapshotContentName': 'content-' + args[2],
                                          'restoreSize': '10Gi'}}).encode()
        if args[0] == 'patch':
            return b''
        if args[:2] == ['get', 'volumesnapshotcontent']:
            return json.dumps({'spec': {'deletionPolicy': 'Retain', 'driver': 'dobs.csi.digitalocean.com'},
                               'status': {'snapshotHandle': 'handle-' + args[2]}}).encode()
        if args[:2] == ['get', 'secrets']:
            return json.dumps({'items': [{'metadata': {'name': 'ns-postgres-password'}, 'type': 'Opaque', 'data': {'p': 'eA=='}},
                                         {'metadata': {'name': 'unrelated'}, 'type': 'Opaque', 'data': {}}]}).encode()
        raise AssertionError(args)


class RerunSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.anchor = 1795638900000   # on the 5-minute grid
        self.now_ms = self.anchor + 2 * HOUR_MS
        self.candidate = {'appImageId': 'sha256:' + 'a' * 64, 'postgresImageId': 'sha256:' + 'b' * 64,
                          'coreCommit': 'c' * 40, 'deployCommit': 'd' * 40, 'app': 'registry.test/app@sha256:' + 'a' * 64}
        self.image = 'registry.test/builder@sha256:' + '1' * 64
        self.fresh = dict(image=self.image, imageId='sha256:' + '1' * 64, streams=4, loadSeconds=1440, millicpu=1600,
                          memoryMiB=768, postgresGiB=10, storageClass='do-block-storage')
        history = populated_history.default_spec(populated_history.MODE_LOOPING_V2, self.anchor)
        self.source = {'core': 'c' * 40, 'deploy': 'd' * 40, 'harness': 'e' * 40}
        self.receipt = dict(version=1, status='LOADED', history=history, source=self.source,
                            namespaceUid='first-ns', postgresPodUid='first-pg', streams=4, image=self.image,
                            observedImageId='containerd://sha256:' + '1' * 64, tenants=200, seededTenants=200,
                            dataChecksums='on', documents=400, catalogue={'entries': 'matched'},
                            collections={name: {'documents': 100, 'witnesses': 200, 'sha256': '1' * 64,
                                                'contentSha256': '2' * 64, 'copySeconds': 2, 'indexSeconds': 1,
                                                'indexes': ['selected']} for name in fresh_copy.COLLECTIONS},
                            jobSeconds=95.7, loadSeconds=87.3, jobRetired=True, pendingAtMs=self.anchor + 1000,
                            fixture={'manifestSha256': '3' * 64, 'shiftMs': 600000},
                            isolation={'populatedControl': True, 'unboundRows': 0, 'foreignRows': 0})
        self.data_key = fixture_catalog.key(tenants=200, postgres_major=16, transport='writer-driven',
                                            history=dict(history, anchorUnixMs=self.anchor - 5))

    def tearDown(self):
        self.tmp.cleanup()

    def captured_ms(self):
        return self.captured_at_ms

    def capture(self, run_id='r6snap-ladder-a1', captured_at_ms=None):
        """The first run: cut at LOADED, then finish with the unchanged fixture_copy.capture."""
        key = rerun_snapshot.key(self.data_key, self.candidate)
        captures = self.root / 'captures'
        captures.mkdir(exist_ok=True)
        target = dict(rerun_snapshot.capture_target(captures / run_id, self.fresh, 'do-block-storage'), key=key)
        kube = Kube('ns-synth-' + run_id)
        snapshots = {'items': [{'kind': 'VolumeSnapshot', 'metadata': {'name': name, 'namespace': kube.ns}}
                               for name in fixture_copy.SNAPSHOTS.values()]}
        cut = rerun_snapshot.cut(kube, kube.ns, snapshots, lambda: self.now_ms / 1000)
        self.assertEqual((cut['status'], len(cut['objects'])), ('CUT', 4))
        environment = {'tenantCount': 200, 'images': {'app': self.candidate['app'], 'postgres': 'registry.test/pg@sha256:' + 'b' * 64}}
        control = {'candidate': self.candidate, 'alignmentCommit': 'f' * 40, 'rerunCapture': target}
        fields = rerun_snapshot.provenance(environment, control, {'inputTransport': 'writer-driven', 'slices': {'evaluator': 2}},
                                           self.receipt, {'spec': {'share': 0.1}, 'tenants': ['t1']})
        done = rerun_snapshot.finish(kube, kube.ns, run_id, target, fields, float('inf'))
        # The capture time is the wall clock; pin it so the retire time is a function of the test's clock.
        self.captured_at_ms = self.now_ms if captured_at_ms is None else captured_at_ms
        path = Path(target['directory']) / fixture_copy.MANIFEST
        manifest = json.loads(path.read_bytes())
        manifest['capturedAt'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(self.captured_at_ms / 1000))
        path.write_text(json.dumps(manifest))
        # finish creates nothing more: the snapshots are the ones cut at LOADED.
        self.assertEqual(sum(1 for c in kube.calls if c[0] == 'create'), 4)
        return key, target, done, kube

    def test_capture_round_trip_through_the_catalogue(self):
        key, target, done, kube = self.capture()
        manifest = fixture_copy.read_manifest(target['directory'])
        self.assertEqual(manifest['rerun']['candidate'], rerun_snapshot.candidate_of(self.candidate))
        self.assertEqual(manifest['rerun']['restore'], self.receipt)
        self.assertEqual(manifest['key'], key)
        self.assertEqual(json.loads((Path(target['directory']) / fixture_copy.SECRETS).read_bytes())[0]['name'], 'ns-postgres-password')
        self.assertEqual(done['sizes']['postgres'], '10Gi')
        # Published as the two catalogue objects; a later controller syncs and finds it by key.
        digest = fixture_catalog.digest(key)
        objects = campaign.catalog_objects(digest, {'key': key}, rerun_snapshot.catalog_record(target['directory'], 'r6snap-ladder-a1'))
        self.assertNotIn(campaign.CAMPAIGN_LABEL, objects[0]['metadata']['labels'])   # survives the campaign's close
        cm, secret = objects

        def call(argv, data=None):
            if argv[-3:] == ['configmap', '-l', 'app.kubernetes.io/name=fixture-catalog'] or 'configmap' in argv:
                return json.dumps({'items': [cm]})
            return json.dumps(secret)
        catalog = fixture_catalog.Catalog(campaign.sync_catalog(call, self.root / 'synced'))
        record = catalog.lookup(key, 'kubernetes')
        self.assertEqual(record['identity']['fixtureId'], 'r6snap-ladder-a1')
        mode, found = rerun_snapshot.choose({'snapshotClass': 'do-block-storage', 'from': 'r6snap-ladder-a1'}, record,
                                            self.now_ms)
        self.assertEqual(mode, 'restore')
        # The restore path's own check accepts the capture as a keyed restore of this case.
        fixture_copy.check_restore(found['manifest'], 200, environment_pg(), key=key)

    def test_key_is_the_data_spec_under_one_candidate(self):
        key = rerun_snapshot.key(self.data_key, self.candidate)
        self.assertNotIn('anchorUnixMs', key['history'])
        self.assertRegex(key['seed'], fixture_catalog.SEED)
        self.assertEqual(set(key), {'tenants', 'seed', 'transport', 'history'})   # no postgresMajor: the seed pins the image
        other = rerun_snapshot.key(self.data_key, dict(self.candidate, appImageId='sha256:' + '9' * 64))
        self.assertNotEqual(fixture_catalog.digest(key), fixture_catalog.digest(other))
        self.assertNotEqual(fixture_catalog.digest(key), fixture_catalog.digest(self.data_key))

    def test_choose_refusals(self):
        spec = {'snapshotClass': 'do-block-storage'}
        self.assertEqual(rerun_snapshot.choose(spec, None, self.now_ms), ('capture', None))
        key, target, _, _ = self.capture()
        record = {'directory': target['directory']}
        cases = [
            (spec, record, 'EXISTS'),
            (dict(spec, **{'from': 'r6snap-ladder-a1'}), None, 'MISSING'),
            (dict(spec, **{'from': 'another-run-a1'}), record, 'REFERENCE'),
        ]
        for spec_, record_, code in cases:
            with self.subTest(code), self.assertRaisesRegex(rerun_snapshot.Refused, 'K8S_RERUN_SNAPSHOT_' + code):
                rerun_snapshot.choose(spec_, record_, self.now_ms)
        mode, found = rerun_snapshot.choose(dict(spec, **{'from': 'r6snap-ladder-a1'}), record, self.now_ms)
        self.assertEqual((mode, found['window']['ageSecondsAtLaunch']), ('restore', 7200.0))
        # History age at load entry is reported, never refused (maintainer ruling 2026-12-05): an anchor 30 h old.
        mode, found = rerun_snapshot.choose(dict(spec, **{'from': 'r6snap-ladder-a1'}), record, self.now_ms + 28 * 3600_000)
        self.assertEqual((mode, found['window']['ageSecondsAtLaunch'], found['window'].get('pastOldWindow')), ('restore', 108000.0, None))
        for bad in ({}, {'snapshotClass': 'x', 'other': 1}, {'snapshotClass': 'Bad_Class'}, {'snapshotClass': 'x', 'from': ''}):
            with self.subTest(bad), self.assertRaisesRegex(rerun_snapshot.Refused, 'CONFIGURATION'):
                rerun_snapshot.validate(bad)

    def test_rerun_receipt_is_admitted_as_a_fresh_copy_receipt(self):
        _, target, _, _ = self.capture()
        manifest = fixture_copy.read_manifest(target['directory'])
        source = dict(self.source, harness='9' * 40)   # a harness fix between the runs is the point of a rerun
        start = self.now_ms - 60_000
        timings = {'claimsToStoresReadySeconds': 70.0, 'claimsToLoadedSeconds': 138.5}
        receipt = rerun_snapshot.receipt(manifest, ('rerun-ns', 'rerun-pg'), source, start, timings)
        profile = dict(history=dict(self.receipt['history'], anchorUnixMs=self.anchor - 300000),
                       population={'provisionedTenants': 200}, workload={'loadSeconds': 600, 'catchupGate': True})
        report = fresh_copy.loaded(receipt, self.fresh, profile, source, ('rerun-ns', 'rerun-pg'), self.now_ms / 1000 + 3600,
                                   clock=lambda: self.now_ms / 1000)
        self.assertEqual(report['history']['anchorUnixMs'], self.anchor)
        self.assertEqual((receipt['pendingAtMs'], receipt['restoreMode'], receipt['snapshot']['sourceLoadSeconds']),
                         (start, 'from-snapshot', 87.3))
        # History age at load entry is reported, never refused (maintainer ruling 2026-12-05).
        through = self.anchor / 1000 + DAY_S
        fresh_copy.loaded(receipt, self.fresh, profile, source, ('rerun-ns', 'rerun-pg'), through + 86400,
                          clock=lambda: self.now_ms / 1000)
        late = fresh_copy.loaded(receipt, self.fresh, profile, source, ('rerun-ns', 'rerun-pg'), through + 3600,
                                 clock=lambda: through + 1)
        self.assertGreater(late['anchorAgeMs'], DAY_S * 1000)
        self.assertIsNone(receipt['snapshot']['upgradeFrom'])
        self.assertEqual(receipt['snapshot']['capturedSource'], self.source)
        with self.assertRaisesRegex(rerun_snapshot.Refused, 'EVALUATOR_START'):
            rerun_snapshot.receipt(manifest, ('n', 'p'), source, self.receipt['pendingAtMs'] - 1, timings)
        # The K receipt reports the clone's time as the restore stage, not the first run's COPY.
        runtime = self.root / 'runtime'
        (runtime / 'packet').mkdir(parents=True)
        (runtime / 'fresh-copy-receipt.json').write_text(json.dumps(receipt))
        restored = k_receipt.transitions(runtime / 'fresh-copy-receipt.json', runtime / 'packet')['restored']
        self.assertEqual((restored['mode'], restored['loadSeconds'], restored['restoreSeconds'], restored['sourceLoadSeconds']),
                         ('from-snapshot', None, 138.5, 87.3))

    def test_standard_case_scope(self):
        import standard_case
        args = (self.root / 'template', self.root / 'binding', self.root / 'profile.json', self.root / 'out', None, None,
                'app', None, 'ns-synth-', None)
        restore = {'mode': 'restore', 'directory': str(self.root), 'rerun': {'fixtureId': 'x', 'history': {}}}
        for fixture, fresh, capture in ((restore, None, None), (None, None, {'mode': 'seed'}), (restore, self.fresh, {'mode': 'seed'}),
                                        (dict(restore, mode='seed'), self.fresh, None)):
            with self.subTest(fixture=fixture, capture=capture), \
                    self.assertRaisesRegex(Exception, 'STANDARD_RERUN_SNAPSHOT_SCOPE'):
                standard_case._materialize(*args, fixture=fixture, fresh_copy=fresh, rerun_capture=capture)

    def test_controller_selects_capture_then_restore_and_publishes(self):
        import standard_case
        from unittest.mock import patch
        app = {'reference': self.candidate['app'], 'imageId': self.candidate['appImageId'], 'core': 'c' * 40, 'deploy': 'd' * 40}
        pg = {'reference': environment_pg(), 'imageId': self.candidate['postgresImageId']}
        m = {'campaign': 'r6snap', 'standard': {'template': str(self.root), 'binding': str(self.root), 'images': {'app': app, 'postgres': pg},
                                               'freshCopy': self.fresh, 'rerunSnapshot': {'snapshotClass': 'do-block-storage'}}}
        published = []

        def call(argv, data=None):
            if argv[:2] == ['apply', '-f']:
                published.append(json.loads(data))
                return ''
            if 'configmap' in argv:
                return json.dumps({'items': [o for o in published if o['kind'] == 'ConfigMap']})
            return json.dumps(next(o for o in published if o['kind'] == 'Secret'))
        runner = campaign.StandardRunner(m, call)
        work = self.root / 'work'
        options = {'app_image': app['reference'], 'postgres_image': pg['reference']}
        seen = {}

        def prepare(template, binding, profile, directory, **kw):
            seen.update(kw)
            return {'prepared': True}
        rid = 'r6snap-ladder-a1'
        (work / (rid + '.inputs')).mkdir(parents=True)
        # The real data key from the template's binding inputs and the profile; the controller's inspect has no image Env
        # (FIXTURE_KEY_POSTGRES_MAJOR in phase 2 when the key went through standard_case.fixture_key).
        (self.root / 'binding-inputs.json').write_text(json.dumps({'inputTransport': 'writer-driven', 'images': {'postgres': pg['reference']}}))
        (work / 'p.json').write_text(json.dumps({'population': {'provisionedTenants': 200}, 'history': self.receipt['history']}))
        self.assertNotIn('Env', runner.inspect(pg['reference'])['Config'])
        with patch.object(standard_case, 'prepare', prepare), \
                patch.object(campaign.time, 'time', return_value=self.now_ms / 1000):
            _, target = runner.prepare_rerun(standard_case, rid, work / rid, work / 'p.json', None, options)
            self.assertEqual(Path(target['directory']).parent, work / 'captures')   # outside <rid>.* evidence siblings
            self.assertIn('rerun_capture', seen)
            # The run's capture (as lifecycle.py finishes it), then the controller publishes it.
            self.candidate.update(coreCommit=app['core'], deployCommit=app['deploy'])
            kube = Kube('ns-synth-' + rid)
            environment = {'tenantCount': 200, 'images': {'app': app['reference'], 'postgres': pg['reference']}}
            fields = rerun_snapshot.provenance(environment, {'candidate': self.candidate, 'alignmentCommit': 'f' * 40,
                                                             'rerunCapture': target}, {'inputTransport': 'writer-driven'},
                                               self.receipt, None)
            rerun_snapshot.finish(kube, kube.ns, rid, target, fields, float('inf'))
            (work / rid / 'runtime').mkdir(parents=True)
            runner.publish_capture(rid, work / rid, target)
            record = json.loads((work / rid / 'runtime' / rerun_snapshot.PUBLISHED).read_bytes())
            self.assertEqual((record['status'], record['fixtureId']), ('PUBLISHED', rid))
            self.assertFalse({'data', 'secrets'} & set(record))   # the evidence record carries no Secret
            self.assertNotIn('retireJob', record)   # retirement is the workstation's timer, not a cluster object
            self.assertNotIn('Job', {o['kind'] for o in published})
            # A second first run of the same candidate is refused while the snapshot is retained.
            rid2 = 'r6snap2-ladder-a1'
            (work / (rid2 + '.inputs')).mkdir()
            with self.assertRaisesRegex(rerun_snapshot.Refused, 'EXISTS'):
                runner.prepare_rerun(standard_case, rid2, work / rid2, work / 'p.json', None, options)
            # The rerun names it and restores from it.
            m['standard']['rerunSnapshot']['from'] = rid
            seen.clear()
            runner.prepare_rerun(standard_case, rid2, work / rid2, work / 'p.json', None, options)
        chosen = seen['fixture']
        self.assertEqual((chosen['mode'], chosen['rerun']['fixtureId'], chosen['lookup']), ('restore', rid, 'hit'))
        self.assertEqual(seen['fresh_copy'], self.fresh)
        self.assertNotIn('rerun_capture', seen)

    def test_prespend_finds_the_named_snapshot_from_the_catalogue_configmaps(self):
        key, target, _, _ = self.capture()
        cm, secret = campaign.catalog_objects(fixture_catalog.digest(key), {'key': key},
                                              rerun_snapshot.catalog_record(target['directory'], 'r6snap-ladder-a1'))
        asked = []

        def get_json(argv):
            asked.append(argv)
            return {'items': [cm]}
        app = {'imageId': self.candidate['appImageId'], 'core': self.candidate['coreCommit'], 'deploy': self.candidate['deployCommit']}
        m = {'standard': {'images': {'app': app, 'postgres': {'imageId': self.candidate['postgresImageId']}}, 'freshCopy': self.fresh,
                          'rerunSnapshot': {'snapshotClass': 'do-block-storage', 'from': 'r6snap-ladder-a1'}}}
        record = rerun_snapshot.prespend(m, get_json, self.now_ms / 1000)
        self.assertEqual((record['fixtureId'], record['catalogObject']), ('r6snap-ladder-a1', cm['metadata']['name']))
        self.assertTrue(all('secret' not in argv for argv in asked))   # the Secrets are never read before spend
        self.assertEqual(rerun_snapshot.prespend(m, get_json, self.now_ms / 1000 + 28 * 3600)['window']['ageSecondsAtLaunch'], 108000.0)
        with self.assertRaisesRegex(rerun_snapshot.Refused, 'MISSING'):
            rerun_snapshot.prespend(m, lambda argv: {'items': []}, self.now_ms / 1000)
        first = dict(m, standard=dict(m['standard'], rerunSnapshot={'snapshotClass': 'do-block-storage'}))
        self.assertIsNone(rerun_snapshot.prespend(first, get_json, self.now_ms / 1000))

    def test_retire_time_is_a_hold_after_capture_not_the_history_anchor(self):
        # A snapshot captured from history 30 h old retires 24 h after capture, not at anchor + 24 h (already past).
        _, target, _, _ = self.capture(captured_at_ms=self.anchor + 30 * HOUR_MS)
        identity = rerun_snapshot.catalog_record(target['directory'], 'r6snap-ladder-a1')['identity']
        self.assertEqual(identity['retireAtUnixMs'], self.anchor + 54 * HOUR_MS)
        self.assertNotIn('eligibleThroughUnixMs', identity)

    def test_records_published_before_the_hold_retire_by_their_old_field(self):
        import snapshot_retire
        # r6c3k-ladder-a1 and bm510k-ladder-a1 carry only eligibleThroughUnixMs; removable once both are retired.
        self.assertEqual(snapshot_retire.retire_at_ms({'eligibleThroughUnixMs': 5}), 5)
        self.assertEqual(snapshot_retire.retire_at_ms({'retireAtUnixMs': 7, 'eligibleThroughUnixMs': 5}), 7)
        published = {'catalogDigest': '0123456789abcdef', 'fixtureId': 'r6c3k-ladder-a1', 'providerSnapshots': {},
                     'eligibleThroughUnixMs': self.anchor + DAY_S * 1000}
        import os
        os.environ['NIGHTSCOUT_RETIRE_STATE'] = str(self.root / 'state')
        self.addCleanup(os.environ.pop, 'NIGHTSCOUT_RETIRE_STATE')
        armed = []

        def cmd(argv, timeout=90):
            if argv[0] == 'systemd-run':
                armed.append(argv)
                return ''
            if armed:
                return 'active\n'
            raise RuntimeError('inactive')
        # Past due: armed a few minutes ahead of now.
        now_s = self.anchor / 1000 + 3 * DAY_S
        record = rerun_snapshot.arm_retire_timer(published, 'do-sfo2-x', '/h/kubernetes', '/u/bin/kubectl', cmd, now_s)
        self.assertEqual(record['status'], 'ARMED')
        self.assertEqual(record['onCalendar'], time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(now_s + 300)))

    def retirement_api(self):
        import snapshot_retire
        handles = {'postgres': 'h-pg', 'vault': 'h-v'}
        contents = {'postgres': 'c-pg', 'vault': 'c-v'}
        manifest = {'fixtureId': 'r6snap-ladder-a1', 'rerun': {'candidate': {}}, 'handles': handles, 'seedContents': contents}
        until_ms = self.now_ms + HOUR_MS
        name = 'fixture-0123456789abcdef'
        cm_path = '/api/v1/namespaces/bench-control/configmaps/' + name
        secret_path = '/api/v1/namespaces/bench-control/secrets/' + name

        class Api:
            def __init__(self, fail=None):
                self.calls, self.fail = [], fail
                self.objects = {cm_path: {'data': {'fixture.json': json.dumps(manifest), 'record.json': json.dumps(
                                    {'identity': {'eligibleThroughUnixMs': until_ms}})}}, secret_path: {}}
                for part, content in contents.items():
                    self.objects[snapshot_retire.CONTENTS + content] = {
                        'metadata': {'labels': {snapshot_retire.FIXTURE_LABEL: manifest['fixtureId']}},
                        'status': {'snapshotHandle': handles[part]}}

            def request(self, method, path, body=None, content_type=None):
                self.calls.append((method, path))
                if self.fail and (method, path) == self.fail:
                    self.fail = None
                    raise OSError('one API error')
                if method == 'DELETE':
                    return self.objects.pop(path, None)
                return self.objects.get(path)
        return Api, until_ms / 1000, cm_path, secret_path

    def test_retirement_deletes_only_its_own_contents_after_the_window_and_a_retry_finishes(self):
        import os
        import snapshot_retire
        Api, until, cm_path, secret_path = self.retirement_api()
        os.environ['NIGHTSCOUT_RETIRE_STATE'] = str(self.root / 'state')
        self.addCleanup(os.environ.pop, 'NIGHTSCOUT_RETIRE_STATE')
        api = Api(fail=('DELETE', secret_path))
        # Before the window's end nothing is touched (a by-hand run).
        self.assertEqual(snapshot_retire.attempt(api, '0123456789abcdef', now=lambda: until - 1), 0)
        self.assertEqual([c for c in api.calls if c[0] != 'GET'], [])
        self.assertEqual(snapshot_retire.read_state('0123456789abcdef')['state'], 'retained')
        # One API error leaves the snapshot, records the error and asks for a retry (exit 1: systemd restarts).
        self.assertEqual(snapshot_retire.attempt(api, '0123456789abcdef', now=lambda: until), 1)
        state = snapshot_retire.read_state('0123456789abcdef')
        self.assertEqual((state['state'], state['attempt'], state['lastError']), ('retrying', 2, 'one API error'))
        first = [c for c in api.calls if c[0] != 'GET']
        self.assertEqual(first[:2], [('PATCH', snapshot_retire.CONTENTS + 'c-pg'), ('DELETE', snapshot_retire.CONTENTS + 'c-pg')])
        self.assertIn(cm_path, api.objects)   # the catalogue entry goes last, so the retry finds it
        self.assertEqual(snapshot_retire.attempt(api, '0123456789abcdef', now=lambda: until), 0)
        state = snapshot_retire.read_state('0123456789abcdef')
        self.assertEqual((state['state'], state['attempt'], state['lastError']), ('retired', 3, None))
        self.assertEqual(api.objects, {})
        self.assertEqual(snapshot_retire.retire(api, '0123456789abcdef')['result'], 'already-retired')
        # A content whose handle is not this snapshot's is never touched, and no retry is asked for (exit 2).
        api = Api()
        api.objects[snapshot_retire.CONTENTS + 'c-v']['status']['snapshotHandle'] = 'another'
        self.assertEqual(snapshot_retire.attempt(api, '0123456789abcdef', now=lambda: until), snapshot_retire.PERMANENT)
        self.assertEqual(snapshot_retire.read_state('0123456789abcdef')['state'], 'failed-permanent')
        self.assertIn(snapshot_retire.CONTENTS + 'c-v', api.objects)
        self.assertNotIn(('PATCH', snapshot_retire.CONTENTS + 'c-v'), api.calls)

    def test_retained_snapshot_arms_a_persistent_retrying_timer_at_its_window_end(self):
        import os
        import snapshot_retire
        os.environ['NIGHTSCOUT_RETIRE_STATE'] = str(self.root / 'state')
        self.addCleanup(os.environ.pop, 'NIGHTSCOUT_RETIRE_STATE')
        _, target, _, _ = self.capture()
        identity = rerun_snapshot.catalog_record(target['directory'], 'r6snap-ladder-a1')['identity']
        self.assertEqual(identity['retireAtUnixMs'], self.captured_ms() + DAY_S * 1000)
        published = {'status': 'PUBLISHED', 'catalogDigest': '0123456789abcdef', **identity}
        calls, armed = [], []

        def cmd(argv, timeout=90):   # the systemd stub of test_paid_launcher (fleet.cmd): records argv, answers is-active
            calls.append(argv)
            if argv[0] == 'systemd-run':
                armed.append(argv)
                return ''
            if argv[:3] == ['systemctl', '--user', 'is-active']:
                if armed:
                    return 'active\n'
                raise RuntimeError('inactive')
            raise AssertionError(argv)
        # The kubeconfig's credential plugin (doctl) lives on the workstation's PATH, not beside kubectl.
        with mock.patch.dict(os.environ, {'PATH': '/snap/bin:/usr/bin:/bin'}):
            record = rerun_snapshot.arm_retire_timer(published, 'do-sfo2-x', '/h/kubernetes', '/u/bin/kubectl', cmd, self.now_ms / 1000)
        run, = armed
        self.assertEqual(record['status'], 'ARMED')
        self.assertIn('--timer-property=Persistent=true', run)
        self.assertIn('--property=Restart=on-failure', run)
        self.assertIn('--property=RestartSec=300', run)
        self.assertIn('--property=RestartPreventExitStatus=2', run)
        self.assertIn('--on-calendar=2026-11-26 22:35:00 UTC', run)   # captured 2026-11-25 22:35 UTC (anchor + 2 h) + 24 h
        self.assertEqual(run[-4:], ['/h/kubernetes/snapshot_retire.py', 'retire', '0123456789abcdef', 'do-sfo2-x'])
        self.assertIn('--setenv=PATH=/u/bin:/snap/bin:/usr/bin:/bin', run)
        state = snapshot_retire.read_state('0123456789abcdef')
        self.assertEqual((state['state'], state['attempt'], state['fixtureId']), ('retained', 0, 'r6snap-ladder-a1'))
        # Asked again (verify-close re-run, or the rerun's close): the active timer is kept, not duplicated.
        self.assertEqual(rerun_snapshot.arm_retire_timer(published, 'do-sfo2-x', '/h/kubernetes', '/u/bin/kubectl', cmd,
                                                         self.now_ms / 1000)['status'], 'ALREADY_ARMED')
        self.assertEqual(len(armed), 1)
        # A window already past is armed a few minutes ahead (a past calendar time never fires).
        armed.clear()
        late = rerun_snapshot.arm_retire_timer(dict(published, catalogDigest='fedcba9876543210'), 'do-sfo2-x', '/h/kubernetes',
                                               '/u/bin/kubectl', cmd, (self.anchor + 2 * DAY_S * 1000) / 1000)
        self.assertEqual(late['status'], 'ARMED')
        self.assertIn('--on-calendar=2026-11-27 20:40:00 UTC', armed[0])
        # A timer that does not come up is refused (verify-close records it as FAILED).
        with self.assertRaisesRegex(rerun_snapshot.Refused, 'TIMER_NOT_ACTIVE'):
            rerun_snapshot.arm_retire_timer(dict(published, catalogDigest='aaaaaaaaaaaaaaaa'), 'do-sfo2-x', '/h/kubernetes',
                                            '/u/bin/kubectl', lambda argv, timeout=90: (_ for _ in ()).throw(RuntimeError('x'))
                                            if argv[0] == 'systemctl' else '', self.now_ms / 1000)

    def test_status_reports_each_step_and_checks_the_provider_once_retired(self):
        import os
        import snapshot_retire
        os.environ['NIGHTSCOUT_RETIRE_STATE'] = str(self.root / 'state')
        self.addCleanup(os.environ.pop, 'NIGHTSCOUT_RETIRE_STATE')
        digest = '0123456789abcdef'
        snapshot_retire.write_state(digest, fixtureId='f', retireAtUnix=1000, providerSnapshots={'postgres': '77'}, state='retained',
                                    attempt=0)
        row, = rerun_snapshot.status(digest, {'77', '88'}, now_s=999)
        self.assertEqual((row['state'], row['providerListed'], 'due' in row), ('retained', ['77'], False))
        self.assertTrue(rerun_snapshot.status(digest, {'77'}, now_s=1000)[0]['due'])
        snapshot_retire.write_state(digest, state='retrying', attempt=2, lastError='one API error')
        row, = rerun_snapshot.status(digest, None)
        self.assertEqual((row['state'], row['attempt'], row['lastError'], row['providerListed']), ('retrying', 2, 'one API error', 'UNMEASURED'))
        snapshot_retire.write_state(digest, state='retired', lastError=None)
        self.assertEqual(rerun_snapshot.status(digest, set())[0]['state'], 'retired')
        self.assertEqual(rerun_snapshot.status(digest, {'77'})[0]['state'], 'PROVIDER_STILL_LISTS')
        self.assertEqual([r['digest'] for r in rerun_snapshot.status(listed=set())], [digest])

    def test_fixture_key_is_data_spec_plus_postgres_major(self):
        import standard_case
        (self.root / 'binding-inputs.json').write_text(json.dumps({'inputTransport': 'writer-driven',
                                                                   'images': {'postgres': environment_pg()}}))
        profile = self.root / 'p.json'
        profile.write_text(json.dumps({'population': {'provisionedTenants': 200}, 'history': self.receipt['history']}))
        inspect = lambda ref: {'Id': self.candidate['postgresImageId'], 'Config': {'Env': ['PG_MAJOR=16'], 'Labels': {}}}
        spec = standard_case.data_spec(self.root, profile)
        self.assertEqual(standard_case.fixture_key(self.root, profile, inspect=inspect), dict(spec, postgresMajor=16))
        self.assertEqual(standard_case.fixture_key(self.root, profile, inspect=inspect),
                         fixture_catalog.key(tenants=200, postgres_major=16, transport='writer-driven', history=self.receipt['history']))
        self.assertNotIn('postgresMajor', spec)

    def test_stage_seconds(self):
        stages = [{'stage': 'fixture claims', 'monoMs': 1000.0}, {'stage': 'private-admin', 'monoMs': 71000.0}]
        self.assertEqual(rerun_snapshot.stage_seconds(stages, 'fixture claims', 'private-admin'), 70.0)
        self.assertIsNone(rerun_snapshot.stage_seconds(stages, 'fixture claims', 'serving'))


def environment_pg():
    return 'registry.test/pg@sha256:' + 'b' * 64


if __name__ == '__main__':
    unittest.main()
