"""H8 K profile: sets, k3, stageBounds, the catalogue pin and the refusals before workload entry; H9 sets in the case."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import case_file
import standard_case
import test_case_file as tc

LEDGERS = {kind: format(i + 1, '064x') for i, kind in enumerate(('entries', 'treatments', 'devicestatus', 'profile'))}
SETS = {'served': [[0, 900]], 'follower': [[900, 1000]]}


def k_case(tmp, **changes):
    c = tc.case(tmp)
    c['workload'] = {'driverShape': 'looping-v2', 'catchupGate': {'deadlineSeconds': 296}, 'loadSeconds': 600}
    c.update(sets=copy.deepcopy(SETS), k3={'count': 100, 'cadenceSeconds': 300}, catalogue=dict(LEDGERS),
             stageBounds={'restore': 797, 'catchup': 296})
    c.update(changes)
    builder = Path(tmp) / 'builder.json'
    receipt = json.loads(builder.read_bytes())
    receipt['catalogue'] = dict(LEDGERS)
    builder.write_text(json.dumps(receipt))
    return c


class KCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def build(self, **changes):
        return case_file.build_manifest(k_case(self.tmp.name, **changes), check_git=False)

    def refuses(self, code, **changes):
        with self.assertRaisesRegex(case_file.CaseError, code):
            self.build(**changes)

    def test_a_k_case_carries_the_sets_the_bounds_and_the_follower_share(self):
        m = self.build()
        profile = m['standard']['profile']
        self.assertEqual(profile['population']['sets'], SETS)
        self.assertEqual((profile['population']['ordinaryRosterTenants'], profile['population']['connectorShare']), (900, 0.1))
        self.assertEqual(m['standard']['stageBounds'], {'restore': 797, 'catchup': 296})
        self.assertEqual(profile['workload']['runProfile'], 'service-envelope')
        group = standard_case.connector_group(profile)
        self.assertEqual((group['order'], group['sets']), ('host', SETS), 'the connector group is the follower set, in host order')

    def test_sets_that_overlap_or_leave_the_roster_are_refused_at_validation(self):
        self.refuses('CASE_SETS_OVERLAP', sets={'served': [[0, 901]], 'follower': [[900, 1000]]})
        self.refuses('CASE_SETS_OUT_OF_RANGE_FOLLOWER', sets={'served': [[0, 900]], 'follower': [[900, 1001]]})
        self.refuses('CASE_SETS_SERVED_NOT_PREFIX', sets={'served': [[1, 900]], 'follower': [[900, 1000]]})

    def test_the_follower_count_is_the_follower_set(self):
        self.refuses('CASE_K3_COUNT_IS_THE_FOLLOWER_SET', k3={'count': 300, 'cadenceSeconds': 300})
        self.refuses('CASE_K3', k3={'count': 100})

    def test_a_catalogue_or_checksum_mismatch_is_refused_before_workload_entry(self):  # control (a)
        other = dict(LEDGERS, entries='f' * 64)
        self.refuses('CASE_CATALOGUE_MISMATCH', catalogue=other)
        self.refuses('CASE_CATALOGUE', catalogue={'entries': 'short'})

    def test_an_encoder_mismatch_is_refused_and_a_lean_k_case_names_its_encoder(self):
        receipt = Path(self.tmp.name) / 'builder.json'
        c = k_case(self.tmp.name, encoder='1' * 16)
        doc = json.loads(receipt.read_bytes())
        doc['encoder'] = '1' * 16
        receipt.write_text(json.dumps(doc))
        case_file.build_manifest(c, check_git=False)
        c['encoder'] = '2' * 16
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_ENCODER_MISMATCH'):
            case_file.build_manifest(c, check_git=False)
        self.refuses('CASE_ENCODER', encoder='short')
        lean = k_case(self.tmp.name, storageLayout='lean', storageKeysNamespace='nsdemo_storagekeys')
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_ENCODER'):
            case_file.validate(lean)
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_K_FIELD_WITHOUT_SETS'):
            case_file.validate(dict(tc.case(self.tmp.name), encoder='1' * 16))

    def test_a_warm_up_storage_request_before_the_window_is_refused(self):  # control (b)
        for key in ('warmupSeconds', 'cacheWarmUp'):
            self.refuses('CASE_WARMUP_BEFORE_WINDOW', workload={'driverShape': 'looping-v2', 'catchupGate': {}, key: 60})

    def test_a_time_only_drain_is_refused_not_dropped(self):  # control (c)
        self.refuses('CASE_DRAIN_SECONDS', workload={'driverShape': 'looping-v2', 'catchupGate': {}, 'drainSeconds': 300})
        # a K base that still carries the retired window is refused too
        base = Path(self.tmp.name) / 'base.json'
        c = k_case(self.tmp.name)
        doc = json.loads(base.read_bytes())
        doc['standard']['profile']['workload']['drainSeconds'] = 300
        base.write_text(json.dumps(doc))
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_DRAIN_SECONDS_IN_BASE'):
            case_file.build_manifest(c, check_git=False)
        # a case without sets keeps today's behaviour: the old window is dropped
        plain = case_file.build_manifest(tc.case(self.tmp.name), check_git=False)
        self.assertNotIn('drainSeconds', plain['standard']['profile']['workload'])

    def test_a_k_case_runs_the_service_envelope_with_looping_driver_and_catch_up(self):
        self.refuses('CASE_K_RUN_PROFILE', runProfile='storage-latency')
        self.refuses('CASE_SETS_REQUIRE_LOOPING_DRIVER', workload={'catchupGate': {}})
        self.refuses('CASE_K_CATCHUP_GATE', workload={'driverShape': 'looping-v2'})

    def test_k_fields_need_sets_and_bounds_are_stages(self):
        c = tc.case(self.tmp.name)
        c['k3'] = {'count': 1, 'cadenceSeconds': 300}
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_K_FIELD_WITHOUT_SETS'):
            case_file.validate(c)
        self.refuses('CASE_STAGE_BOUNDS', stageBounds={'window': 10})
        # k2 (the cohort case) is a track-2 field and is not accepted yet
        self.refuses('CASE_UNKNOWN_FIELD:k2', k2={})


if __name__ == '__main__':
    unittest.main()


class KBase(unittest.TestCase):
    """The clean K base (k-base/campaign.json): the candidate 10k-readiness base minus its retired time-only drain
    (source sha256 261332a8fed17c81ab6d4945432b8474b7dc1921054d777705f7a7b4962fef0c, `drainSeconds: 300` removed)."""
    BASE = Path(__file__).parent / 'k-base/campaign.json'

    def test_the_base_has_no_drain_window_and_a_looping_catch_up_workload(self):
        w = json.loads(self.BASE.read_bytes())['standard']['profile']['workload']
        self.assertNotIn('drainSeconds', w)
        self.assertIn(w['driverShape'], ('looping-v1', 'looping-v2'))
        self.assertIsNotNone(w['catchupGate'])

    def test_a_k_case_builds_from_it_where_the_old_base_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = k_case(tmp, tenants=3000, sets={'served': [[0, 2700]], 'follower': [[2700, 3000]]},
                       k3={'count': 300, 'cadenceSeconds': 300})
            c['base'] = str(self.BASE)
            c['workload'] = {'loadSeconds': 600}
            builder = Path(tmp) / 'builder.json'
            receipt = json.loads(builder.read_bytes())
            receipt['tenants'] = 3000
            builder.write_text(json.dumps(receipt))
            m = case_file.build_manifest(c, check_git=False)
            self.assertNotIn('drainSeconds', m['standard']['profile']['workload'])
            self.assertEqual(m['standard']['profile']['population']['ordinaryRosterTenants'], 2700)
            old = json.loads(self.BASE.read_bytes())
            old['standard']['profile']['workload']['drainSeconds'] = 300
            (Path(tmp) / 'old.json').write_text(json.dumps(old))
            c['base'] = str(Path(tmp) / 'old.json')
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_DRAIN_SECONDS_IN_BASE'):
                case_file.build_manifest(c, check_git=False)


class FreshCopyConnectors(unittest.TestCase):
    """Followers on a fresh COPY fixture: the connectors are entered after the restore (the connector-entry Job in the load stage),
    never in the reader before it, and a restored case with connectors is no longer refused."""

    def test_attach_enters_connectors_after_the_restore_with_a_second_reader(self):
        text = (Path(__file__).parent / 'attach.py').read_text()
        self.assertIn("None if 'freshCopy' in control else inside)", text)       # not in the first reader, before the restore
        self.assertIn("runtime/'connector-reader'", text)                         # a second reader after it
        self.assertLess(text.index("'identity': list(uids)}"), text.index("runtime/'connector-reader'"))
        self.assertNotIn("if cfg.get('connectors') or read(runtime/'fixture.json')['reuse'] == 'reused':", text)
        self.assertIn("if read(runtime/'fixture.json')['reuse'] == 'reused':", text)


class Points(unittest.TestCase):
    """The 1k served segment (ruling k-1k-segment-built): earlier points on the same restore, then the measured window."""
    BASE = Path(__file__).parent / 'k-base/campaign.json'
    BIG = {'served': [[0, 2700]], 'follower': [[2700, 3000]]}

    def build(self, **changes):
        with tempfile.TemporaryDirectory() as tmp:
            c = k_case(tmp, tenants=3000, sets=copy.deepcopy(self.BIG), k3={'count': 300, 'cadenceSeconds': 300})
            c['base'] = str(self.BASE)
            c['workload'] = {'loadSeconds': 600}
            c.update(changes)
            builder = Path(tmp) / 'builder.json'
            receipt = json.loads(builder.read_bytes())
            receipt['tenants'] = 3000
            builder.write_text(json.dumps(receipt))
            return case_file.build_manifest(c, check_git=False)

    def test_earlier_points_run_a_smaller_served_prefix_and_only_the_last_has_the_restart(self):
        m = self.build(points=[{'servedTenants': 1000, 'loadSeconds': 300}],
                       rollingRestart={'segmentSeconds': 400, 'roles': ['api', 'connector'], 'perRoleSeconds': 100})
        s = m['standard']
        first, later = s['profile'], s['caseDefaults']['nextPoints']
        both = [first, *later]
        self.assertEqual([p['workload']['pointId'] for p in both], ['active-1000', 'active-2700'])
        self.assertEqual([p['population']['ordinaryRosterTenants'] for p in both], [1000, 2700])
        self.assertEqual([p['workload']['loadSeconds'] for p in both], [300, 1000])
        self.assertEqual(['rollingRestart' in p['workload'] for p in both], [False, True])
        self.assertEqual(first['workload']['logicalPollingClients'], 2600)   # the viewer mix sets sockets per served tenant (workloads/profile.py)
        self.assertEqual({json.dumps(p['population']['sets'], sort_keys=True) for p in both}, {json.dumps(self.BIG, sort_keys=True)})

    def test_the_restart_segment_and_each_earlier_point_lengthen_the_case_window(self):
        plain = self.build()['caseDeadlineSeconds']
        restart = {'segmentSeconds': 400, 'roles': ['api', 'connector'], 'perRoleSeconds': 100}
        self.assertEqual(self.build(rollingRestart=restart)['caseDeadlineSeconds'] - plain, 400)
        both = self.build(rollingRestart=restart, points=[{'servedTenants': 1000, 'loadSeconds': 300}])
        # Each earlier point adds the budget's whole grant for it (setup, priming, catch-up, load, drain, export), the
        # figure the campaign preflight compares with the window; a fixed load + 1100 s per point fell short at 3k (lanes
        # KL and KP found it independently; one rule kept at the harness merge).
        import budget
        earlier = budget.point(both['standard']['profile'])['seconds']
        self.assertGreater(earlier, 300 + 1100)
        self.assertEqual(both['caseDeadlineSeconds'] - plain, 400 + earlier)
        # Two earlier points: the window grows by the sum of their grants, nothing else.
        two = self.build(rollingRestart=restart, points=[{'servedTenants': 500, 'loadSeconds': 300},
                                                         {'servedTenants': 1000, 'loadSeconds': 300}])
        grants = [budget.point(p)['seconds'] for p in [two['standard']['profile'], *two['standard']['caseDefaults']['nextPoints'][:-1]]]
        self.assertEqual(len(grants), 2)
        self.assertEqual(two['caseDeadlineSeconds'] - plain, 400 + sum(grants))

    def test_the_import_set_is_the_unseeded_tail_and_idle(self):
        sets = {'served': [[0, 2690]], 'follower': [[2690, 2990]], 'import': [[2990, 3000]]}
        m = self.build(sets=sets)
        p = m['standard']['profile']
        self.assertEqual((p['history']['unseededTailTenants'], p['population']['ordinaryRosterTenants']), (10, 2690))
        self.assertNotIn('unseededTailTenants', self.build()['standard']['profile']['history'])
        for bad, code in (({'served': [[0, 2680]], 'follower': [[2680, 2980]], 'import': [[2980, 2990]]}, 'IMPORT_NOT_TAIL'),
                          ({'served': [[0, 2690]], 'follower': [[2690, 2990]], 'import': [[2985, 3000]]}, 'OVERLAP')):
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_SETS_' + code):
                self.build(sets=bad)

    def test_the_measured_point_opens_the_viewers_of_its_served_set_and_a_disagreeing_case_value_is_refused(self):
        m = self.build(points=[{'servedTenants': 1000, 'loadSeconds': 300}])
        final = m['standard']['caseDefaults']['nextPoints'][-1]
        self.assertEqual(final['workload']['logicalPollingClients'], 7020)
        self.assertEqual(self.build(workload={'loadSeconds': 600, 'logicalPollingClients': 7020})['standard']['profile']
                         ['workload']['logicalPollingClients'], 7020)
        # Found live: 520 sockets planned for 140 served tenants; the probe bound 364 and the viewer ledger was unusable.
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_K_VIEWERS_FOLLOW_THE_SERVED_SET:7020'):
            self.build(workload={'loadSeconds': 600, 'logicalPollingClients': 7000})

    def test_a_point_must_serve_a_prefix_of_the_served_set(self):
        for points in ([{'servedTenants': 2700}], [{'servedTenants': 5}, {'servedTenants': 5}], [], [{'loadSeconds': 5}]):
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_POINTS'):
                self.build(points=points)
