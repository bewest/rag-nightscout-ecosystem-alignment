"""Controls for receipt admission before releasing ordinary traffic."""
import copy
import unittest

import campaign
import fresh_copy
import populated_history


class FreshCopyTests(unittest.TestCase):
    def setUp(self):
        self.image_id = 'sha256:' + '1'*64
        self.options = dict(image='registry.test/builder@'+self.image_id, imageId=self.image_id,
                            streams=4, loadSeconds=1440,
                            millicpu=1600, memoryMiB=768, postgresGiB=100, storageClass='do-block-storage')
        self.source = {'core': 'c'*40, 'deploy': 'd'*40, 'harness': 'a'*40}
        self.uids = ('namespace-uid', 'postgres-uid')
        self.at = 1795639000
        self.anchor = 1795638900000
        history = populated_history.default_spec(populated_history.MODE_LOOPING_V2, self.anchor)
        self.profile = dict(history=dict(history, anchorUnixMs=self.anchor-300000),
                            population={'provisionedTenants': 10000},
                            workload={'loadSeconds': 2400, 'catchupGate': True})
        self.receipt = dict(version=1, status='LOADED', history=history, source=self.source,
                            namespaceUid=self.uids[0], postgresPodUid=self.uids[1], streams=4,
                            image=self.options['image'], observedImageId='containerd://'+self.image_id,
                            tenants=10000, seededTenants=10000, dataChecksums='on', documents=400,
                            catalogue={'entries':'matched'},
                            collections={name: {'documents':100, 'witnesses':10000,
                                               'sha256':'1'*64, 'contentSha256':'2'*64,
                                               'copySeconds':2, 'indexSeconds':1, 'indexes':['selected']}
                                         for name in fresh_copy.COLLECTIONS},
                            jobSeconds=12, loadSeconds=10, jobRetired=True, pendingAtMs=self.anchor+1000,
                            fixture={'manifestSha256': '3'*64, 'shiftMs': 600000},
                            isolation={'populatedControl':True, 'unboundRows':0, 'foreignRows':0})

    def validate(self, receipt, uids=None, until=None):
        return fresh_copy.loaded(receipt, self.options, self.profile, self.source,
                                 uids or self.uids, until or self.at+6000, clock=lambda: self.at)

    def test_loaded_fresh_clock_is_authoritative(self):
        report = self.validate(self.receipt)
        self.assertEqual(report['history']['anchorUnixMs'], self.anchor)
        self.assertEqual(fresh_copy.grant(self.options)['seconds'], 1500)

    def test_load_only_restore_retires_its_job_before_the_census(self):
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location('bulk_run', Path(fresh_copy.__file__).parent/'fixture-files'/'run.py')
        run = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run)
        calls, full, left = [], [], {'items': []}
        def call(kube, args, value=None, timeout=30):
            calls.append(args[:3])
            full.append(args)
            return __import__('json').dumps(left) if args[0] == 'get' else ''
        self.assertIs(run.retire(['kubectl'], call), True)
        self.assertEqual(calls, [['delete', 'job', 'bulk-fixture'], ['delete', 'configmap', 'bulk-fixture'],
                                 ['delete', 'networkpolicy', 'bulk-fixture'], ['get', 'pods', '-l']])
        self.assertIn('--cascade=foreground', full[0])
        # Red control: a builder Pod still present after the delete is refused.
        left['items'] = [{'metadata': {'name': 'bulk-fixture-x'}}]
        with self.assertRaisesRegex(ValueError, 'BULK_FIXTURE_JOB_NOT_RETIRED'):
            run.retire(['kubectl'], call)

    def test_copy_allowance_follows_the_grant(self):
        options = dict(self.options, loadSeconds=5400)
        self.assertEqual(fresh_copy.validate(options, self.profile, 'ns-synth-'), options)
        self.assertEqual(fresh_copy.grant(options)['seconds'], 5460)

    def test_an_import_tail_is_admitted_and_a_seeded_tenant_in_it_is_refused(self):
        # H9b: the import cohort is the fixture's commissioned, empty tail (history unseededTailTenants).
        self.profile['history']['unseededTailTenants'] = 10
        self.assertEqual(fresh_copy.validate(self.options, self.profile, 'ns-synth-'), self.options)
        tail = dict(self.receipt, history=dict(self.receipt['history'], unseededTailTenants=10), seededTenants=9990)
        self.assertEqual(self.validate(tail)['history']['unseededTailTenants'], 10)
        # Red: one seeded tenant inside the import range, or a fixture without the tail, is refused.
        for receipt in (dict(tail, seededTenants=9991), dict(self.receipt)):
            with self.assertRaisesRegex(ValueError, 'K8S_FRESH_COPY_RECEIPT_MISMATCH'):
                self.validate(receipt)
        with self.assertRaisesRegex(ValueError, 'K8S_FRESH_COPY_CONFIGURATION'):
            fresh_copy.validate(self.options, dict(self.profile, history=dict(self.profile['history'], continuation={})), 'ns-synth-')

    def test_refuses_unfinished_mismatched_or_expired_receipts(self):
        for key, value in [('status','UNMEASURED'), ('tenants',9999), ('streams',1), ('jobRetired', None),
                           ('source',dict(self.source, deploy='5'*40)),
                           ('observedImageId','sha256:'+'2'*64),
                           ('dataChecksums','off'),
                           ('isolation',dict(self.receipt['isolation'], foreignRows=1)),
                           ('pendingAtMs', self.anchor-1),
                           ('fixture', {'manifestSha256': None, 'shiftMs': 0}),
                           ('fixture', {'manifestSha256': '3'*64, 'shiftMs': -300000}),
                           ('history',dict(self.receipt['history'], seed=1))]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,'FRESH_COPY_RECEIPT'):
                self.validate(dict(self.receipt, **{key:value}))
        with self.assertRaisesRegex(ValueError,'FRESH_COPY_RECEIPT'):
            self.validate(self.receipt, ('namespace-uid', 'recreated-postgres'))
        # maintainer ruling 2026-12-04 (execution log): the 24 h bound is judged at load entry, not at the run's end: a run that ends after the window is admitted; a restore that finishes after it is refused.
        through = populated_history.eligible_through_ms(self.receipt['history'])/1000
        self.validate(self.receipt, until=through+86400)
        with self.assertRaisesRegex(ValueError,'OUTSIDE_CLINICAL_WINDOW'):
            fresh_copy.loaded(self.receipt, self.options, self.profile, self.source, self.uids, through+3600,
                              clock=lambda: through+1)

    def test_native_gate_requires_the_whole_roster(self):
        sample = {'readAtMs': 5000, 'tenants': 10000, 'pending': 0, 'overdue': 0}
        record = {'verdict': 'CAUGHT_UP', 'caughtUpAtMs': 5000, 'samples': [sample]}
        fresh_copy.require_catchup(record, 10000)
        for key, value in [('tenants', 9999), ('pending', 1), ('overdue', 1)]:
            record['samples'] = [dict(sample, **{key:value})]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'FRESH_COPY_CATCHUP_ROSTER'):
                fresh_copy.require_catchup(record, 10000)

    def test_old_prefix_and_mixed_fixture_refused(self):
        standard = dict(template='template', binding='binding', core='core', profile=self.profile,
                        images={role: dict(reference=self.options['image'], imageId=self.image_id)
                                for role in ('app','postgres')},
                        freshCopy=self.options, namespacePrefix='ns-synth-')
        m = dict(standard=standard, maxAttempts=1, cases=[{'name':'ladder'}])
        campaign.StandardRunner.validate(m)
        for attr, value in [('namespacePrefix','nominal-'), ('fixture',{'action':'reuse'})]:
            bad = copy.deepcopy(m)
            bad['standard'][attr] = value
            with self.subTest(attr=attr), self.assertRaises(ValueError if attr=='namespacePrefix' else campaign.Refused):
                campaign.StandardRunner.validate(bad)


if __name__ == '__main__':
    unittest.main()
