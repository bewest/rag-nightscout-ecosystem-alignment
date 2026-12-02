"""R5-CM: the capacity model in the harness. Receipt extraction from any K run, the back-test it feeds, and the
`capacityModel` case field (prediction at render, error at score). Convergence signals, never gates."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CM = HERE.parent / 'capacity-model'
sys.path.insert(0, str(CM))

import backtest
import capmodel
import case_file
import k_receipt
import mixmap
import prediction
import receipt_drivers
import rehearse
import statement_sampler
import statement_window

K4 = Path('/mnt/data/nightscout-workspace/artifacts/round4-campaign-K4-20261129')
K4_RUN = K4 / 'runs/shakeout-r2'
OBS = CM / 'observations/k4r2-drivers.json'
EXPECTED = (CM / 'out/backtest-k4.txt').read_text()
SCENARIO = CM / 'scenarios/k4-r2-baseline.yaml'


def run_backtest(drivers_path, out):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        backtest.main(str(drivers_path), str(SCENARIO), str(out))
    return buf.getvalue()


def close(a, b, path=''):
    """Recursive equality, floats to 1e-9 relative; fields a newer sampler adds are ignored."""
    if isinstance(b, dict):
        assert isinstance(a, dict), path
        for k, v in b.items():
            assert k in a, path + '/' + k
            close(a[k], v, path + '/' + k)
    elif isinstance(b, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            close(x, y, '%s[%d]' % (path, i))
    elif isinstance(b, float) or isinstance(a, float):
        assert abs(a - b) <= 1e-9 * max(1, abs(b)), '%s %r != %r' % (path, a, b)
    else:
        assert a == b, '%s %r != %r' % (path, a, b)


class Fake:
    """A network-less stand-in for case_observer.LocalPrometheus: answers each query by the series it names."""
    def __init__(self, archive):
        self.archive = archive

    def close(self):
        pass

    def query(self, expr, at):
        row = lambda value, **labels: {'labels': labels, 'value': value}
        pods = lambda value, *names: [row(value, pod=n) for n in names]
        if 'count by(namespace)' in expr:
            return [row(1.0, namespace='ns-test')]
        if 'container_cpu_usage' in expr:
            return [row(v, container=c) for c, v in (('api', .4), ('evaluator', 1.2), ('realtime', .3), ('postgres', 1.1))]
        if 'container_memory' in expr:
            return [row(v, container=c) for c, v in (('api', 800.), ('evaluator', 8000.), ('realtime', 1500.), ('postgres', 5000.))]
        if 'by(phase)' in expr:
            return [row(v, phase=p) for p, v in (('acquisition', 4.0), ('begin', 9.0), ('time', 5.0))]
        if 'http_request_seconds_bucket' in expr:
            return [row(.02, method='GET'), row(.05, method='POST')]
        if 'http_request_seconds_count' in expr:
            return [row(5.0, method='POST', route='/api/v1/entries', status_class='2xx'),
                    row(8.0, method='GET', route='/api/v1/entries', status_class='2xx'), row(.1, method='GET', route='/x', status_class='5xx')]
        if 'eventloop_utilization' in expr and 'realtime' in expr:
            return pods(.4, 'realtime-0')
        if 'eventloop_utilization' in expr:
            return pods(.3, 'evaluator-0', 'evaluator-1')
        if 'process_cpu_seconds_total' in expr:
            return [row(v, role=r, pod=p) for r, p, v in (('api', 'api-a', .2), ('api', 'api-b', .2), ('evaluator', 'evaluator-0', .6),
                                                         ('evaluator', 'evaluator-1', .6), ('realtime', 'realtime-0', .3))]
        if 'process_resident_memory' in expr:
            return [row(4000., role='evaluator', pod=p) for p in ('evaluator-0', 'evaluator-1')]
        if 'phase="begin"' in expr:
            return pods(4.5, 'evaluator-0', 'evaluator-1')
        if 'resident_tenants' in expr:
            return pods(500., 'evaluator-0', 'evaluator-1')
        if 'completion_lag' in expr and 'by(pod,le)' in expr:
            return pods(1.0, 'evaluator-0', 'evaluator-1')
        if 'frame_lag' in expr:
            return [row(.2)]
        if 'pending_tenants' in expr or 'blks' in expr:
            return [row(1000.)]
        raise AssertionError('unexpected query ' + expr)


def synthetic_run(root):
    """A run with one point under points/active-100, on invented numbers."""
    load = Path(root) / 'files/runtime/points/active-100/packet/load'
    load.mkdir(parents=True)
    w = lambda name, value: (load / name).write_text(json.dumps(value))
    w('window.json', {'loadStartedAt': 1000.0, 'loadEndedAt': 1100.0})
    w('before.json', {'namespace': {'name': 'ns-test'}})
    w('driver-plans.json', {'manifest': {'tenants': 100, 'provisionedTenants': 400, 'cadence': {
        'logicalPollingClients': 150, 'probeTenants': 5, 'probeEveryMs': 5000,
        'viewerSetup': {'mix': {'shares': [[0, 20], [1, 80]]}}}}})
    w('probe-latency.json', {'transports': {'sockets': {'p95Ms': 300, 'counts': {'n': 3}}, 'http': {'p95Ms': 120}}})
    (load / 'wal-lsn.jsonl').write_text('\n'.join(json.dumps({'at': 1000 + i * 10, 'lsn': '0/%X' % (0x1000000 + i * 500000)}) for i in range(11)) + '\n')
    (load / 'metrics-tsdb.tar').write_bytes(b'')
    (load.parent / 'run.json').write_text(json.dumps({'connectors': {'sets': {'follower': [[100, 120], [130, 140]]}}}))
    (Path(root) / 'files/cluster-tsdb.tar').write_bytes(b'')
    row = lambda role, text, calls, wal: {'queryid': text[:6], 'role': role, 'db': 'd', 'toplevel': True, 'query': text, 'calls': calls,
                                          'hit': calls * 10, 'read': 0, 'execMs': calls * 0.2, 'walBytes': wal, 'walFpi': calls // 10, 'rows': calls}
    snap = lambda at, k: {'at': at, 'info': {'stats_reset': 'r'}, 'rows': [
        row('nsdemo_api', 'SELECT NOT EXISTS (SELECT 1)', 2000 * k, 0), row('nsdemo_api', 'INSERT INTO x', 500 * k, 100000 * k),
        row('nsdemo_realtime', 'WITH w AS MATERIALIZED (SELECT 1)', 400 * k, 0), row('nsdemo_evaluator', 'UPDATE y SET', 900 * k, 50000 * k),
        row('postgres', 'SELECT pg_stat', 10 * k, 0)]}
    (load / 'statements.jsonl').write_text('\n'.join(json.dumps(s) for s in (snap(996, 1), snap(1050, 6), snap(1104, 11))) + '\n')
    return Path(root) / 'files'


class Extractor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.case_dir = synthetic_run(self.tmp.name)

    def drivers(self):
        return receipt_drivers.receipt(self.case_dir, Path(self.tmp.name) / 'drivers.json', prom_factory=Fake, node_cores=8)

    def test_any_run_shape_gives_drivers_topology_and_class_costs(self):
        (p,) = self.drivers()['points']
        t, d, m = p['topology'], p['drivers'], p['measured']
        self.assertEqual((p['point'], t['served'], t['followers'], t['provisioned']), ('active-100', 100, 30, 400))
        self.assertEqual((t['kEvaluator'], t['kRealtime'], t['apiReplicas'], t['watchedShareOfServed']), (2, 1, 2, 0.8))
        self.assertEqual((d['postPerS'], d['getPerS']), (5.0, 8.0), 'only 2xx requests count')
        self.assertAlmostEqual(d['authChecksPerS'], 20000 / 108.0)   # statement call rate over the sampled bracket (996 to 1104 s)
        self.assertAlmostEqual(d['rtReadsPerS'], 4000 / 108.0)
        self.assertEqual((m['nodeCores'], m['apiCpuCores'], m['pgCpuCores']), (8, .4, 1.1))
        # the sampler's WAL and row columns reach the class costs; the instrument role is its own class
        self.assertGreater(p['classes']['api_write']['walBPerS'], 0)
        self.assertGreater(p['classes']['api_write']['rowsPerS'], 0)
        self.assertIn('instrument', p['classes'])
        self.assertAlmostEqual(m['walLsnBPerS'], 50000.0)

    def test_a_missing_statement_bracket_is_unmeasured_not_a_zero(self):
        out = receipt_drivers.statements_window([{'at': 5, 'rows': [{}]}], 0, 100)
        self.assertEqual((out['verdict'], out['code']), ('UNMEASURED', 'STATEMENT_WINDOW_NOT_BRACKETED'))

    def test_a_stats_reset_inside_the_window_is_refused(self):
        a = {'at': 1, 'info': {'stats_reset': 'a'}, 'rows': [{'x': 1}]}
        b = dict(a, at=9, info={'stats_reset': 'b'})
        self.assertEqual(receipt_drivers.statements_window([a, b], 0, 10)['code'], 'STATEMENT_STATS_RESET_IN_WINDOW')


class SamplerColumns(unittest.TestCase):
    def test_the_sampler_reads_wal_and_rows(self):
        for column in ('wal_bytes', 'wal_fpi', 's.rows'):
            self.assertIn(column, statement_sampler.QUERY)

    def test_the_window_carries_them_when_the_sampler_did(self):
        row = lambda at, k, extra: {'at': at, 'info': {'stats_reset': 'r'}, 'rows': [
            dict({'queryid': '1', 'role': 'a', 'query': 'q', 'calls': 10 * k, 'hit': 100 * k, 'read': 0, 'execMs': k}, **extra)]}
        got = statement_window.window([row(0, 1, {'walBytes': 1000, 'walFpi': 2, 'rows': 10}), row(100, 11, {'walBytes': 21000, 'walFpi': 12, 'rows': 210})], 0, 100)
        r = got['statements'][0]
        self.assertEqual((r['walBytesPerSecond'], r['walFpiPerSecond'], r['rowsPerSecond']), (200.0, 0.1, 2.0))
        old = statement_window.window([row(0, 1, {}), row(100, 11, {})], 0, 100)['statements'][0]
        self.assertNotIn('walBytesPerSecond', old)


class CapacityModelField(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.scenario = Path(self.tmp.name) / 'one-point.yaml'
        self.scenario.write_text(
            'include: [inputs/cost-table.yaml, inputs/fitted-k4r2.json, inputs/mixes/k4-looping-v2.yaml, inputs/nodes-do.yaml]\n'
            'topology: {tenants: 400, kEvaluator: 2, kRealtime: 1, apiReplicas: 2, appNode: kind-16, pgNode: kind-16, minAppNodes: 1}\n'
            'question: {kind: predict}\nsweep:\n  - {name: p1, set: {topology.activeTenants: 130}}\n')

    def test_the_case_schema_takes_the_field_and_refuses_a_malformed_one(self):
        import test_k_case as kc
        case = kc.k_case(self.tmp.name)
        case_file.validate(case)
        case['capacityModel'] = {'scenario': 'scenarios/k5-predictions.yaml', 'overlays': ['inputs/overlays/ev.yaml']}
        case_file.validate(case)
        for bad in ({'scenario': 'x', 'overlays': 'ev'}, {'overlays': []}, {'scenario': 'x', 'gate': True}, 'x'):
            with self.assertRaises(case_file.CaseError, msg=bad):
                case_file.validate(dict(case, capacityModel=bad))

    def test_render_writes_the_prediction_with_its_input_hashes(self):
        spec = {'scenario': str(self.scenario), 'overlays': ['inputs/overlays/ev.yaml']}
        doc = rehearse.capacity_prediction(spec)
        self.assertEqual((doc['kind'], doc['preRegistered'], [p['name'] for p in doc['points']]), ('capacity-prediction', True, ['p1']))
        self.assertIn('inputs/overlays/ev.yaml', doc['inputSha256'])
        self.assertIn('evaluator.p95S(mean of slices)', doc['points'][0]['quantities'])
        # an overlay changes the prediction: a config-only question
        plain = rehearse.capacity_prediction({'scenario': str(self.scenario)})
        self.assertNotEqual(plain['points'][0]['quantities']['evaluator.p95S(mean of slices)'],
                            doc['points'][0]['quantities']['evaluator.p95S(mean of slices)'])

    def test_an_unreadable_scenario_is_a_recorded_gap_not_a_failed_render(self):
        doc = rehearse.capacity_prediction({'scenario': '/no/such.yaml'})
        self.assertEqual(doc['verdict'], 'UNMEASURED')

    def test_score_writes_the_error_per_role_against_the_prediction(self):
        run = synthetic_run(self.tmp.name + '/run')
        pred = rehearse.capacity_prediction({'scenario': str(self.scenario)})
        (run / 'capacity-prediction.json').write_text(json.dumps(pred))
        runtime = run / 'runtime'
        got = k_receipt.capacity_score({}, runtime, local=Fake)
        self.assertEqual(got['verdict'], 'SCORED', got)
        self.assertEqual(got['points'][0]['prediction'], 'p1')
        self.assertIn('evaluator-resources', got['perRole'])
        self.assertIsInstance(got['points'][0]['rows']['api.cpuCores']['error'], float)

    def test_no_prediction_is_unmeasured_and_never_fails_the_receipt(self):
        runtime = Path(self.tmp.name) / 'empty' / 'runtime'
        runtime.mkdir(parents=True)
        self.assertEqual(k_receipt.capacity_score({}, runtime)['verdict'], 'UNMEASURED')


class WorkloadMixKeyMap(unittest.TestCase):
    def test_wm_mix_feeds_the_model_by_key_map_keeping_its_labels(self):
        got = mixmap.build(2690)['mix']['families']['served']['rates']
        self.assertAlmostEqual(got['read_v3_sync']['perHour'], 0.273 * 0.5 * 12 * 2)    # AAPS share x polling share x chains/h x 2 requests
        self.assertAlmostEqual(got['read_range_90d']['perHour'], 2 * 0.142857 / 24, places=6)
        self.assertAlmostEqual(got['catchup_burst']['perHour'], 2 / 2690)                # one event per 1,800 s for the run
        self.assertEqual({r['label'] for r in got.values()}, {'assumed'})
        # a config-only question: the model accepts the addition for every class it names
        cfg = capmodel.load_scenario(CM / 'scenarios/k5-predictions.yaml')
        capmodel.merge(cfg, mixmap.build(2690))
        capmodel.evaluate(cfg)


@unittest.skipUnless(K4_RUN.exists() and shutil.which('docker'), 'retained K4 run or docker not available')
class EffectOnRetainedK4(unittest.TestCase):
    """C7(3): the generic extractor on K4 shakeout-r2 gives the drivers of observations/k4r2-drivers.json, the refit
    reproduces out/backtest-k4.txt, and a corrupted driver moves the back-test."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / 'drivers.json'
        try:
            cls.doc = receipt_drivers.receipt(K4_RUN, cls.out, node_cores=16, evaluator_slices=K4 / 'step5/samples.json',
                                              source_label=json.loads(OBS.read_text())['source'])
        except OSError as error:
            raise unittest.SkipTest('local Prometheus unavailable: %s' % error)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_drivers_match_the_recorded_k4_drivers(self):
        close(json.loads(self.out.read_text()), json.loads(OBS.read_text()))

    def test_refit_reproduces_the_k4_back_test(self):
        self.assertEqual(run_backtest(self.out, Path(self.tmp.name) / 'bt.json'), EXPECTED)

    def test_red_control_a_corrupted_driver_changes_the_back_test(self):
        bad = json.loads(self.out.read_text())
        bad['points'][1]['drivers']['postPerS'] *= 2
        path = Path(self.tmp.name) / 'bad.json'
        path.write_text(json.dumps(bad))
        got = run_backtest(path, Path(self.tmp.name) / 'bt-bad.json')
        self.assertNotEqual(got, EXPECTED)
        self.assertIn('api.cpuCores', got)


class RecordedBackTest(unittest.TestCase):
    """The same reproduction from the committed receipt alone (no cluster, no Prometheus)."""
    def test_committed_drivers_reproduce_the_back_test_and_a_corrupt_driver_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_backtest(OBS, Path(tmp) / 'a.json'), EXPECTED)
            bad = json.loads(OBS.read_text())
            bad['points'][2]['drivers']['postPerS'] *= 2
            (Path(tmp) / 'bad.json').write_text(json.dumps(bad))
            self.assertNotEqual(run_backtest(Path(tmp) / 'bad.json', Path(tmp) / 'b.json'), EXPECTED)


class LaunchTwoBRefit(unittest.TestCase):
    """REGROUP-E: the launch-2b overlay reproduces the run's 8168 slices; C5(3) as amended 2026-12-02 sizes K by T1 at
    planned peak only and reports planned-restart recovery as a T4 signal (KSIZE-STEADY)."""
    def test_back_fit_and_steady_sizing(self):
        cfg = capmodel.load_scenario(CM / 'scenarios/r6-sizing-refit.yaml')
        cfg['topology'].update(activeTenants=2990)
        cfg['mix']['peakFactor'] = {'value': 1.0}
        o = capmodel.evaluate(cfg)
        n = o['nominal']['resources']
        self.assertAlmostEqual(n['evaluator']['coresPerPod'] / 1.04, 1.02, delta=0.1)   # measured 1.003-1.037 per 8168 slice
        self.assertAlmostEqual(n['realtime']['coresPerPod'] / 1.04, 0.39, delta=0.04)   # measured 0.377-0.403
        self.assertAlmostEqual(o['recovery']['realtime']['recoverSMean'], 20 + 2990 / 6 * 0.24, places=6)
        cfg = capmodel.load_scenario(CM / 'scenarios/r6-sizing-refit.yaml')
        got = capmodel.c53_density(cfg)
        self.assertEqual((got['realtime']['boundBy'], got['realtime']['k'], got['evaluator']['k']), ('T1 at peak', 3, 6))
        self.assertAlmostEqual(got['realtime']['recoverSMean'], 20 + 3000 / 3 * 0.24, places=6)   # reported, not a bound
        c, o, notes = capmodel.k_for_n(cfg)
        self.assertNotIn('realtime.recovery', o['binding']['ratios'])
        self.assertEqual((c['topology']['kEvaluator'], c['topology']['kRealtime']), (6, 3))
        self.assertEqual(capmodel.evaluator_restart_wait(100, 0.5, 0.1, 20, 300), 20 + 100 * 20 / 300 * 0.1 / 0.5)


if __name__ == '__main__':
    unittest.main()
