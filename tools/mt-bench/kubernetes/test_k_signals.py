"""Lane HS (round 5): sub-second bands, per-slice rows, the first-binding-resource line, deep/shallow tags and the k-base
cleanup. Signals only: nothing here asserts a gate, and a candidate that was not looked at keeps the line UNMEASURED."""
import json
from pathlib import Path
import tempfile
import unittest

import k_receipt
import k_signals
import weak_scaling
import stage_split
import test_k_case as kc
import test_k_receipt as tr

WINDOW = {'start': 1000.0, 'end': 1600.0}
DEEP, SHALLOW = '30000001-3333-4333-8333-000000000001', '30000002-3333-4333-8333-000000000002'


class Fake:
    """A Prometheus that answers by the metric each query names; `elu` overrides the event-loop figure."""
    def __init__(self, elu=0.2, pods=None, with_cluster=False):
        self.elu, self.cluster = elu, with_cluster
        self.pods = pods or {'evaluator': ['evaluator-0', 'evaluator-1'], 'realtime': ['realtime-0'], 'api': ['api-a']}

    def query(self, expr, at):
        role = next((r for r in ('evaluator', 'realtime', 'api') if 'role="%s"' % r in expr), None)
        if 'eventloop_utilization' in expr:
            return [{'labels': {'pod': p}, 'value': self.elu} for p in self.pods[role]]
        if 'process_cpu_seconds_total' in expr:
            return [{'labels': {'pod': p}, 'value': 0.5} for p in self.pods[role]]
        if 'resident_tenants' in expr and 'max by' in expr:
            return [{'labels': {'pod': p, 'slice': str(i)}, 'value': 1.0} for i, p in enumerate(self.pods['evaluator'])]
        if 'resident_tenants' in expr:
            return [{'labels': {'pod': p}, 'value': 1500.0} for p in self.pods['evaluator']]
        if 'connected_sockets' in expr:
            return [{'labels': {'pod': 'realtime-0'}, 'value': 6000.0}]
        if 'phase="completion"' in expr or 'frame_lag_seconds_count' in expr and 'rate' in expr or 'request_seconds_count' in expr and 'rate' in expr:
            return [{'labels': {'pod': p}, 'value': 4.5} for p in self.pods[role or ('realtime' if 'frame' in expr else 'evaluator')]]
        if 'quantile' in expr:
            return [{'labels': {'pod': p}, 'value': 0.8} for p in self.pods[role or ('realtime' if 'frame' in expr else 'evaluator')]]
        if '_count' in expr:
            return [{'labels': {'pod': p}, 'value': 1200.0} for p in self.pods[role or ('realtime' if 'frame' in expr else 'evaluator')]]
        return []

    def close(self):
        pass


CLUSTER = {'throttledShare': {'evaluator': 0.02, 'postgres': 0.0}, 'cpuCores': {'postgres': 1.6}, 'limit': {}, 'request': {'postgres': 2.5}}


def statements(path, waits=True):
    rows = [{'at': 1000 + 30 * i, 'info': {'stats_reset': 'r'}, 'rows': [],
             **({'waits': {'Running': 2, 'IO:DataFileRead': 1, 'Lock:transactionid': 1}, 'states': {'active': 4, 'idle': 30}} if waits else {})}
            for i in range(21)]
    Path(path).write_text(''.join(json.dumps(r) + '\n' for r in rows))


class Bands(unittest.TestCase):
    def test_the_split_reports_500_ms_and_1_s_bands_p50_p99_and_n(self):
        out = stage_split.stats([300, 700, 900, 1500, 2500, 6000])
        self.assertEqual(list(out['bands'])[:3], ['500ms', '1s', '2s'])
        self.assertEqual((out['n'], out['p50Ms'], out['p99Ms']), (6, 900, 6000))
        self.assertEqual((out['bands']['500ms']['within'], out['bands']['1s']['within']), (1, 3))

    def split(self, tags):
        writes = [(t, 'entries', 1, at) for t, at in ((DEEP, 1000), (SHALLOW, 1000), (SHALLOW, 2000))]
        recs = {'evaluator.complete': {DEEP: [(4000, 'e0', {})], SHALLOW: [(1400, 'e0', {}), (2300, 'e0', {})]}}
        delivered = [{'tenant': DEEP, 'acceptedAtMs': 1000, 'lagMs': 5000}, {'tenant': SHALLOW, 'acceptedAtMs': 1000, 'lagMs': 400}]
        return stage_split.split(writes, recs, delivered, None, tags=tags)

    def test_deep_and_shallow_tenants_are_split_by_tag(self):
        out = self.split({DEEP: 'deep', SHALLOW: 'shallow'})
        by = out['byTag']
        self.assertEqual((by['deep']['acceptedToEvaluatorOutput']['p95Ms'], by['shallow']['acceptedToEvaluatorOutput']['n']), (3000, 2))
        self.assertEqual((by['deep']['acceptedToDeliveredFrame']['p50Ms'], by['shallow']['acceptedToDeliveredFrame']['p50Ms']), (5000, 400))
        self.assertEqual(out['tagCounts'], {'deep': 1, 'shallow': 1})

    def test_a_complete_logged_before_acceptance_is_joined_on_the_stored_stamp(self):
        # the evaluator completed and logged 0.8 s before the HTTP response reached the driver; the later recheck must not win
        writes = [(DEEP, 'devicestatus', 7, 10000)]
        recs = {'evaluator.complete': {DEEP: [(9200, 'e0', {'covered': '500'}), (190000, 'e0', {'covered': '500'})]}}
        out = stage_split.split(writes, recs, [], None, stored={(DEEP, 'devicestatus', 7): 500})
        window = out['stages']['acceptedToEvaluatorOutput']['window']
        self.assertEqual((window['n'], window['maxMs']), (1, 0))
        self.assertEqual(out['joinedByClock'], 0)
        # a write with no stored stamp keeps the clock join and is counted
        clock = stage_split.split(writes, recs, [], None)
        self.assertEqual((clock['stages']['acceptedToEvaluatorOutput']['window']['maxMs'], clock['joinedByClock']), (180000, 1))

    def test_red_control_without_tags_the_split_by_tag_is_unmeasured(self):
        self.assertEqual(self.split(None)['byTag']['verdict'], 'UNMEASURED')


class SteadyWal(unittest.TestCase):
    def test_the_cohort_span_is_left_out_and_full_page_images_are_shown_beside_the_pieces(self):
        import wal_lsn
        with tempfile.TemporaryDirectory() as tmp:
            lsn, stm = Path(tmp) / 'wal.jsonl', Path(tmp) / 'statements.jsonl'
            # 100 B/s outside the cohort span (40-60 s), 1,000 B/s inside it
            lsn.write_text(''.join(json.dumps({'at': t, 'lsn': '0/%X' % (100 * t + (900 * (min(t, 60) - 40) if t > 40 else 0))}) + '\n'
                                   for t in range(0, 101, 10)))
            stm.write_text(''.join(json.dumps({'at': t, 'rows': [{'walFpi': 5 if t < 70 else 25}]}) + '\n' for t in range(0, 101, 10)))
            out = wal_lsn.steady(lsn, 0, 100, [(40, 60)], stm)
        self.assertEqual((out['verdict'], out['bytesPerSecond'], [p['fullPageImages'] for p in out['pieces']]), ('OBSERVED', 100.0, [0, 20]))
        self.assertEqual(out['seconds'], 80.0)


class Rows(unittest.TestCase):
    def test_per_slice_rows_carry_k_served_watched_rate_elu_cpu_and_stage_p95_with_n(self):
        rows = k_signals.slice_rows(Fake(), WINDOW, {'byTenant': {DEEP: 0, SHALLOW: 0}})
        ev, rt = rows['roles']['evaluator'], rows['roles']['realtime']
        self.assertEqual((ev['K'], rt['K']), (2, 1))
        row = ev['bySlice']['evaluator-1']
        self.assertEqual((row['slice'], row['served'], row['completionsPerSecond'], row['elu'], row['cpuCores'], row['stageP95Seconds'], row['stageN']),
                         ('1', 1500.0, 4.5, 0.2, 0.5, 0.8, 1200.0))
        self.assertEqual((rt['bySlice']['realtime-0']['watched'], rt['bySlice']['realtime-0']['served'], rt['bySlice']['realtime-0']['slice']),
                         (6000.0, 2, 0))
        self.assertEqual(k_signals.slice_rows(Fake(pods={'evaluator': [], 'realtime': [], 'api': []}), WINDOW)['verdict'], 'UNMEASURED')


class Binding(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'statements.jsonl'

    def line(self, elu=0.2, waits=True, cluster=CLUSTER):
        statements(self.path, waits)
        return k_signals.binding_resource(k_signals.slice_rows(Fake(elu), WINDOW), k_signals.activity(self.path, WINDOW), cluster)

    def test_with_every_candidate_measured_the_line_names_the_highest_and_marks_bound_only_at_elu_09(self):
        line = self.line(0.95)
        self.assertEqual((line['verdict'], line['firstBinding'], line['bound']), ('OBSERVED', 'elu:evaluator', True))
        calm = self.line(0.2)
        self.assertEqual((calm['verdict'], calm['bound']), ('OBSERVED', False))
        self.assertIn('no decided bound crossed', calm['line'])
        self.assertEqual(calm['candidates']['waitEvents']['ratio'], 0.5)
        self.assertEqual((calm['firstBinding'], calm['candidates']['activeBackends']['ratio']), ('postgresCpu', None))
        self.assertEqual(calm['poolWaits']['verdict'], 'NO-INSTRUMENT')

    def test_red_control_without_the_statement_and_wait_event_input_the_line_is_unmeasured_and_names_no_resource(self):
        for line in (self.line(0.2, waits=False), self.line(0.95, waits=False)):
            self.assertEqual((line['verdict'], line['firstBinding']), ('UNMEASURED', None))
            self.assertIn('waitEvents', line['reason'])
        self.assertIn('no statements.jsonl', k_signals.binding_resource(
            k_signals.slice_rows(Fake(), WINDOW), k_signals.activity(Path(self.tmp.name) / 'absent.jsonl', WINDOW), CLUSTER)['reason'])
        self.assertEqual(self.line(0.2, cluster=None)['verdict'], 'UNMEASURED')

    def test_a_container_without_a_cpu_limit_has_no_throttling_series_and_that_is_measured_not_missing(self):
        nolimit = {**CLUSTER, 'throttledShare': {}, 'cpuCores': {'postgres': 1.6, 'evaluator': 0.5}}
        line = self.line(0.2, cluster=nolimit)
        self.assertEqual((line['verdict'], line['candidates']['cpuThrottling']['ratio']), ('OBSERVED', 0.0))
        self.assertEqual(self.line(0.2, cluster={**CLUSTER, 'throttledShare': {}, 'cpuCores': {}})['verdict'], 'UNMEASURED')

    def test_node_cpu_against_allotted_cores_flags_a_placement_limitation_as_a_signal_not_a_failure(self):
        busy = {**CLUSTER, 'nodeCpu': {'used': 8.03, 'allocatable': 16.0}}
        # kubelet allocatable alone (16 cores): 0.50, not flagged; the 9-core cpuset pin: 0.89, flagged and named first.
        self.assertFalse(self.line(0.79, cluster=busy)['placementLimitation'])
        pinned = k_signals.binding_resource(k_signals.slice_rows(Fake(0.79), WINDOW), k_signals.activity(self.path, WINDOW), busy, 9)
        self.assertEqual((pinned['verdict'], pinned['firstBinding'], pinned['bound'], pinned['placementLimitation']),
                         ('OBSERVED', 'nodeCpu', False, True))
        self.assertIn('placement limitation', pinned['line'])
        # without the node series the same case still names the event loop and carries no flag
        calm = self.line(0.79)
        self.assertEqual((calm['firstBinding'], calm['placementLimitation']), ('elu:evaluator', False))
        self.assertEqual(self.line(0.2, cluster={**CLUSTER, 'nodeCpu': {'used': None, 'allocatable': None}})['candidates']['nodeCpu']['ratio'], None)

    def test_host_memory_min_available_and_max_major_fault_rate_flag_a_placement_limitation_not_a_failure(self):
        import host_memory
        statements(self.path)
        f = Path(self.tmp.name) / 'host-memory.log'
        total = 64144 * 1024
        # one sample before the window anchors the rate; ample memory, ~5 faults/s: observed, not flagged
        f.write_text(''.join('%d %d %d %d\n' % (t, 42240 * 1024, total, 1000 + 5 * (t - 900)) for t in range(900, 1700, 100)))
        calm = k_signals.host_memory(f, WINDOW)
        self.assertEqual((calm['verdict'], calm['placementLimitation'], calm['majorFaultsPerSecMax']), ('OBSERVED', False, 5.0))
        # K5 rerun shape: 2.3 GB available and ~6,600 major faults/s
        f.write_text(''.join('%d %d %d %d\n' % (t, (2300 if t >= 1200 else 42240) * 1024, total, 1000 + 6600 * max(0, t - 1200)) for t in range(900, 1700, 100)))
        tight = k_signals.host_memory(f, WINDOW)
        self.assertEqual((tight['availableMinMiB'], tight['majorFaultsPerSecMax'], tight['placementLimitation']), (2300, 6600.0, True))
        line = k_signals.binding_resource(k_signals.slice_rows(Fake(0.2), WINDOW), k_signals.activity(self.path, WINDOW), CLUSTER, None, tight)
        self.assertEqual((line['verdict'], line['placementLimitation'], line['candidates']['hostMemory']['ratio']), ('OBSERVED', True, None))
        self.assertIn('host memory low', line['line'])
        self.assertFalse(line['bound'])
        # no sampler file or no sample in the window: reported UNMEASURED on the candidate, the line stays OBSERVED
        gone = k_signals.host_memory(Path(self.tmp.name) / 'absent.log', WINDOW)
        self.assertEqual(gone['verdict'], 'UNMEASURED')
        quiet = k_signals.binding_resource(k_signals.slice_rows(Fake(0.2), WINDOW), k_signals.activity(self.path, WINDOW), CLUSTER, None, gone)
        self.assertEqual((quiet['verdict'], quiet['placementLimitation']), ('OBSERVED', False))
        self.assertTrue(quiet['candidates']['hostMemory']['measure'].startswith('UNMEASURED'))
        # the sampler writes the line the reader parses
        meminfo, vmstat = Path(self.tmp.name) / 'meminfo', Path(self.tmp.name) / 'vmstat'
        meminfo.write_text('MemTotal:       65683456 kB\nMemAvailable:   43253760 kB\n')
        vmstat.write_text('pgfault 5\npgmajfault 77\n')
        self.assertEqual(host_memory.sample(meminfo, vmstat, clock=lambda: 1234.5), '1234 43253760 65683456 77')

    def test_node_cores_reads_a_recorded_cpuset(self):
        import k_receipt
        f = Path(self.tmp.name) / 'cpuset.txt'
        f.write_text('kind node cpuset=0-8\n')
        self.assertEqual(k_receipt.node_cores(f), 9)
        f.write_text('cpuset=0-3,8,10-11')
        self.assertEqual(k_receipt.node_cores(f), 7)
        self.assertIsNone(k_receipt.node_cores(Path(self.tmp.name) / 'absent'))

    def test_activity_ignores_samples_outside_the_window(self):
        statements(self.path)
        self.assertEqual(k_signals.activity(self.path, {'start': 5000, 'end': 6000})['verdict'], 'UNMEASURED')

    def test_pages_by_tag_is_unmeasured_with_its_reason(self):
        self.assertIn('no tenant dimension', k_signals.pages_by_tag()['reason'])


class Tags(unittest.TestCase):
    def test_deep_tags_follow_the_history_spec_and_the_roster_in_host_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = kc.k_case(tmp, tenants=3000)
            case['base'] = str(Path(k_receipt.__file__).parent / 'k-base/campaign.json')
            roster = [{'id': '3000%04x-3333-4333-8333-%012x' % (i, i), 'host': 't%05d.example.test' % i} for i in range(3000)]
            tags = k_receipt.deep_tags(case, roster)
            self.assertEqual(sum(v == 'deep' for v in tags.values()), 100)
            self.assertEqual(tags[roster[119]['id']], 'deep')   # ordinal 119 is the first deep tenant of seed 20261121
            self.assertEqual(tags[roster[118]['id']], 'shallow')
            case['base'] = str(Path(tmp) / 'absent.json')
            self.assertIsNone(k_receipt.deep_tags(case, roster))

    def test_the_receipt_cites_the_harness_checkout(self):
        got = k_receipt.harness_checkout()
        self.assertRegex(got['head'], '^[0-9a-f]{40}$')


class KBase(unittest.TestCase):
    """F33: the round-3 evaluator requests and the three evaluator switches are gone from k-base (the deploy binding sizes the
    evaluator, deploy 9e5a169 / evaluator-switches-adopted)."""
    def test_no_round_3_evaluator_request_or_switch(self):
        base = json.loads((Path(k_receipt.__file__).parent / 'k-base/campaign.json').read_bytes())
        binding = base['standard']['caseDefaults']['binding']
        self.assertNotIn('evaluator', binding['resources'])
        self.assertEqual([e['name'] for e in binding['roleEnv']['evaluator']], ['NS_CLINICAL_STAGE_TRACE'])
        text = json.dumps(base)
        for name in ('NS_EVALUATOR_ORDER', 'NS_CONSUMER_PASS_PREREAD', 'NS_CONSUMER_ONE_SELECT'):
            self.assertNotIn(name, text)


class WeakScaling(unittest.TestCase):
    def l2(self, tmp):
        case = kc.k_case(tmp, tenants=3000, sets={'served': [[0, 2700]], 'follower': [[2700, 3000]]}, k3={'count': 300, 'cadenceSeconds': 300})
        case['slices'] = {'evaluator': 4, 'realtime': 2}
        case['rollingRestart'] = {'segmentSeconds': 60}
        return case

    def test_the_l3_case_is_half_the_topology_at_half_the_served_load_on_the_same_fixture(self):
        import case_file
        with tempfile.TemporaryDirectory() as tmp:
            l2 = self.l2(tmp)
            l3 = weak_scaling.l3_case(l2)
            self.assertEqual((l3['slices'], l3['sets']['served'], l3['tenants']), ({'evaluator': 2, 'realtime': 1}, [[0, 1350]], 3000))
            self.assertEqual(l3['sets']['follower'], l2['sets']['follower'])
            self.assertNotIn('rollingRestart', l3)
            self.assertEqual((l3['pins'], l3['catalogue']), (l2['pins'], l2['catalogue']))
            self.assertEqual(l2['slices'], {'evaluator': 4, 'realtime': 2}, 'the L2 case is not edited')
            l2['slices'] = {'evaluator': 1, 'realtime': 1}
            with self.assertRaisesRegex(case_file.CaseError, 'L3_L2_TOPOLOGY'):
                weak_scaling.l3_case(l2)

    def rows(self, k_eval, k_rt, per_eval, per_rt):
        return {'verdict': 'OBSERVED', 'roles': {
            'evaluator': {'K': k_eval, 'bySlice': {'e%d' % i: {'completionsPerSecond': per_eval} for i in range(k_eval)}},
            'realtime': {'K': k_rt, 'bySlice': {'r%d' % i: {'framesPerSecond': per_rt} for i in range(k_rt)}}}}

    def test_ratio_is_per_slice_l3_over_l2_with_its_prediction_error(self):
        got = weak_scaling.ratio(self.rows(4, 2, 10.0, 8.0), self.rows(2, 1, 8.6, 8.0), predicted={'evaluator': 0.86})
        self.assertEqual((got['roles']['evaluator']['ratio'], got['roles']['evaluator']['error'], got['roles']['realtime']['ratio']), (0.86, 0.0, 1.0))
        self.assertEqual(got['roles']['realtime'].get('error'), None)

    def test_red_control_a_missing_role_is_unmeasured_not_a_ratio(self):
        l3 = self.rows(2, 1, 8.6, 8.0)
        l3['roles']['evaluator']['bySlice']['e0']['completionsPerSecond'] = None
        got = weak_scaling.ratio(self.rows(4, 2, 10.0, 8.0), l3)
        self.assertEqual((got['roles']['evaluator']['verdict'], got['roles']['realtime']['verdict']), ('UNMEASURED', 'OBSERVED'))
        self.assertEqual(weak_scaling.ratio({'verdict': 'UNMEASURED'}, l3)['verdict'], 'UNMEASURED')


if __name__ == '__main__':
    unittest.main()
