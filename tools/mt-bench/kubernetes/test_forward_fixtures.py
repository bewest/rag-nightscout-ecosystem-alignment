"""Forward fixtures (2026-12-05, maintainer): a fixture or snapshot from an older candidate runs under a newer one.

Nothing compares the fixture's catalogue, encoder or candidate with the run's: the candidate's bootstrap migrates the
database (a snapshot is restored before the provision Job runs; fixture files are copied after it, at their own columns)
and a schema that does not fit fails there, loudly. The receipts record which fixture or snapshot and which candidate,
as facts. Red on alignment main e543084f73 (CASE_CATALOGUE, K8S_RERUN_SNAPSHOT_CANDIDATE, K8S_RERUN_SNAPSHOT_MISSING);
green on the forward-fixtures branch."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import campaign
import case_file
import fixture_catalog
import fresh_copy
import rerun_snapshot
import test_k_case as kc
import test_rerun_snapshot as trs

NEWER = {'core': 'f' * 40, 'deploy': '9' * 40}


class FixtureFromAnOlderCatalogue(unittest.TestCase):
    def test_a_k_case_renders_on_a_fixture_built_at_an_older_catalogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = kc.k_case(tmp)
            c.pop('catalogue', None)
            c.pop('encoder', None)
            receipt = Path(tmp) / 'builder.json'
            doc = json.loads(receipt.read_bytes())
            doc.update(catalogue=dict(kc.LEDGERS, devicestatus='a2280ebf' + '0' * 56), encoder='1ed526e625532b93')
            receipt.write_text(json.dumps(doc))
            case_file.build_manifest(c, check_git=False)


class SnapshotFromAnOlderCandidate(unittest.TestCase):
    setUp = trs.RerunSnapshotTests.setUp
    tearDown = trs.RerunSnapshotTests.tearDown
    capture = trs.RerunSnapshotTests.capture

    def test_the_rerun_receipt_is_an_upgrade_from_the_snapshot_candidate(self):
        _, target, _, _ = self.capture()
        manifest = trs.fixture_copy.read_manifest(target['directory'])
        source = dict(self.source, **NEWER)
        start = self.now_ms - 60_000
        receipt = rerun_snapshot.receipt(manifest, ('rerun-ns', 'rerun-pg'), source, start, {'claimsToLoadedSeconds': 1.0})
        self.assertEqual(receipt['source'], source)
        self.assertEqual(receipt['snapshot']['upgradeFrom'], {'core': self.source['core'], 'deploy': self.source['deploy']})
        profile = dict(history=receipt['history'], population={'provisionedTenants': 200},
                       workload={'loadSeconds': 600, 'catchupGate': True})
        fresh_copy.loaded(receipt, self.fresh, profile, source, ('rerun-ns', 'rerun-pg'), self.now_ms / 1000 + 3600,
                          clock=lambda: self.now_ms / 1000)

    def test_prespend_finds_a_snapshot_of_another_candidate_and_fixture_image(self):
        key, target, _, _ = self.capture()
        cm, _ = campaign.catalog_objects(fixture_catalog.digest(key), {'key': key},
                                         rerun_snapshot.catalog_record(target['directory'], 'r6snap-ladder-a1'))
        app = {'imageId': 'sha256:' + '7' * 64, 'core': NEWER['core'], 'deploy': NEWER['deploy']}
        m = {'standard': {'images': {'app': app, 'postgres': {'imageId': self.candidate['postgresImageId']}},
                          'freshCopy': dict(self.fresh, image='registry.test/builder@sha256:' + '2' * 64),
                          'rerunSnapshot': {'snapshotClass': 'do-block-storage', 'from': 'r6snap-ladder-a1'}}}
        record = rerun_snapshot.prespend(m, lambda argv: {'items': [cm]}, self.now_ms / 1000, 3600)
        self.assertEqual(record['fixtureId'], 'r6snap-ladder-a1')

    def test_the_controller_restores_a_snapshot_captured_by_an_older_candidate(self):
        import standard_case
        app = {'reference': self.candidate['app'], 'imageId': self.candidate['appImageId'], 'core': 'c' * 40, 'deploy': 'd' * 40}
        pg = {'reference': trs.environment_pg(), 'imageId': self.candidate['postgresImageId']}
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
        work = self.root / 'work'
        seen = {}

        def prepare(template, binding, profile, directory, **kw):
            seen.update(kw)
            return {'prepared': True}
        rid = 'r6snap-ladder-a1'
        (work / (rid + '.inputs')).mkdir(parents=True)
        (self.root / 'binding-inputs.json').write_text(json.dumps({'inputTransport': 'writer-driven', 'images': {'postgres': pg['reference']}}))
        (work / 'p.json').write_text(json.dumps({'population': {'provisionedTenants': 200}, 'history': self.receipt['history']}))
        runner = campaign.StandardRunner(m, call)
        options = {'app_image': app['reference'], 'postgres_image': pg['reference']}
        with patch.object(standard_case, 'prepare', prepare), \
                patch.object(campaign.time, 'time', return_value=self.now_ms / 1000):
            _, target = runner.prepare_rerun(standard_case, rid, work / rid, work / 'p.json', None, 10**10, options)
            self.candidate.update(coreCommit=app['core'], deployCommit=app['deploy'])
            kube = trs.Kube('ns-synth-' + rid)
            environment = {'tenantCount': 200, 'images': {'app': app['reference'], 'postgres': pg['reference']}}
            fields = rerun_snapshot.provenance(environment, {'candidate': self.candidate, 'alignmentCommit': 'f' * 40,
                                                             'rerunCapture': target}, {'inputTransport': 'writer-driven'},
                                               self.receipt, None)
            rerun_snapshot.finish(kube, kube.ns, rid, target, fields, float('inf'))
            (work / rid / 'runtime').mkdir(parents=True)
            runner.publish_capture(rid, work / rid, target)
            # A newer candidate: another app image and core; its rerun names the older candidate's snapshot.
            newer = dict(app, imageId='sha256:' + '7' * 64, core=NEWER['core'], deploy=NEWER['deploy'])
            m['standard']['images']['app'] = newer
            m['standard']['rerunSnapshot']['from'] = rid
            runner = campaign.StandardRunner(m, call)   # its inspect answers the newer image id and revisions
            rid2 = 'r6up-ladder-a1'
            (work / (rid2 + '.inputs')).mkdir()
            seen.clear()
            runner.prepare_rerun(standard_case, rid2, work / rid2, work / 'p.json', None, int(self.now_ms / 1000) + 3600, options)
        chosen = seen['fixture']
        self.assertEqual((chosen['mode'], chosen['rerun']['fixtureId'], chosen['lookup']), ('restore', rid, 'hit'))


if __name__ == '__main__':
    unittest.main()
