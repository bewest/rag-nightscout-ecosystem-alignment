"""H3 stage stop bounds (diagnostic, not a gate) and H5 (a storage-latency stage list has no priming)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

import case_file
import stage_bounds as sb
import test_case_file as tc


class Bounds(unittest.TestCase):
    def test_bound_is_twice_the_measured_time_scaled_linearly_to_the_tenant_count(self):
        # 10k restore 1,328 s; commissioning 674.8 s; 5k catch-up 246.2 s; 26,000 sockets 838.9 s (BRIEF-H table).
        self.assertEqual(sb.bounds(3000), {'restore': 797, 'commissioning': 405, 'catchup': 296, 'viewer-priming': 504})
        self.assertEqual(sb.bound('restore', 10000), 2656)
        self.assertIsNone(sb.bound('window', 3000), 'a stage with no measurement keeps its existing default')

    def test_declared_bounds_are_known_stages_with_positive_whole_seconds(self):
        sb.validate({'restore': 797})
        for bad in ({}, {'window': 5}, {'restore': 0}, {'restore': 1.5}, {'restore': True}, []):
            with self.assertRaisesRegex(ValueError, 'K8S_STAGE_BOUNDS'):
                sb.validate(bad)

    def test_attach_labels_map_to_stages_only_when_the_case_declares_a_bound(self):
        self.assertEqual(sb.effective('fresh-copy', {'restore': 797}), ('restore', 797))
        self.assertEqual(sb.effective('catchup', {'restore': 797}), (None, None))
        self.assertEqual(sb.effective('prepare', {'restore': 797, 'catchup': 1}), (None, None))
        self.assertEqual(sb.effective('catchup', None), (None, None))


class StalledStage(unittest.TestCase):
    """The red control: a stalled stub stage stops at its bound with stage-stop.json and the namespace still present."""

    def test_a_stalled_stub_stops_at_its_bound_and_the_namespace_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            live = Path(tmp)
            cluster = {'ns-synth-x'}
            stalled = [sys.executable, '-c', 'import time; time.sleep(30)']
            with self.assertRaises(sb.StageStop) as stop:
                sb.run_bounded('catchup', 1, stalled, live, progress=lambda: 'sample 3 of 5', receipt='packet/catchup-gate.json',
                               run=lambda argv, timeout: subprocess.run(argv, timeout=timeout))
            self.assertEqual(str(stop.exception), 'K8S_STAGE_STOP_CATCHUP')
            doc = json.loads((live / 'stage-stop.json').read_bytes())
            self.assertEqual((doc['stage'], doc['boundSeconds'], doc['lastProgress'], doc['receipt'], doc['hold']),
                             ('catchup', 1, 'sample 3 of 5', 'packet/catchup-gate.json', True))
            self.assertLess(doc['elapsedSeconds'], 5)
            # The lifecycle's `finally` cleanup: held, so it does not run and the namespace is still present.
            result = sb.cleanup_unless_held(live, lambda: cluster.clear() or {'deleted': True})
            self.assertIsNone(result)
            self.assertEqual(cluster, {'ns-synth-x'})
            self.assertTrue((live / 'held.json').is_file())

    def test_without_a_stop_the_cleanup_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            cluster = {'ns-synth-x'}
            self.assertEqual(sb.cleanup_unless_held(Path(tmp), lambda: cluster.clear() or {'deleted': True}), {'deleted': True})
            self.assertEqual(cluster, set())

    def test_a_finished_stage_writes_no_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = sb.run_bounded('restore', 30, [sys.executable, '-c', 'pass'], tmp, run=lambda argv, timeout: subprocess.run(argv, timeout=timeout))
            self.assertEqual(result.returncode, 0)
            self.assertFalse((Path(tmp) / 'stage-stop.json').exists())
            self.assertFalse(sb.held(tmp))


class CallSites(unittest.TestCase):
    """H3 wiring: the helpers the three scripts call, and that each script calls them."""

    def test_the_scripts_call_the_helpers(self):
        here = Path(__file__).parent
        for script, names in (('attach.py', ('stage_bounds.effective', 'stage_bounds.stop_if_bound')),
                              ('lifecycle.py', ('stage_bounds.wait_commissioning', 'stage_bounds.cleanup_unless_held')),
                              ('execute.py', ('stage_bounds.priming_breached',))):
            text = (here / script).read_text()
            for name in names:
                self.assertIn(name, text, script)

    def test_a_timeout_at_the_stage_bound_is_a_stop_and_one_at_the_work_deadline_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            sb.stop_if_bound('restore', 797, 900, tmp, 0, 'tail', 'log', clock=lambda: 5)   # the work deadline came first
            sb.stop_if_bound(None, None, 900, tmp, 0, 'tail', 'log', clock=lambda: 5)
            self.assertFalse((Path(tmp) / 'stage-stop.json').exists())
            with self.assertRaises(sb.StageStop):
                sb.stop_if_bound('restore', 797, 797, tmp, 0, 'tail', 'log', clock=lambda: 5)
            doc = json.loads((Path(tmp) / 'stage-stop.json').read_bytes())
            self.assertEqual((doc['stage'], doc['boundSeconds'], doc['lastProgress'], doc['receipt']), ('restore', 797, 'tail', 'log'))

    def test_commissioning_stops_at_its_bound_but_not_at_the_default_window(self):
        def stalled(name, seconds):
            self.calls.append((name, seconds))
            raise RuntimeError('K8S_JOB_DEADLINE_PROVISION')
        self.calls = []
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(sb.StageStop):
                sb.wait_commissioning(stalled, {'commissioning': 405}, 3600, tmp, clock=iter([0, 406]).__next__)
            self.assertEqual(self.calls, [('provision', 405)])
            self.assertEqual(json.loads((Path(tmp) / 'stage-stop.json').read_bytes())['stage'], 'commissioning')
            (Path(tmp) / 'stage-stop.json').unlink()
            for declared in (None, {'catchup': 5}, {'commissioning': 3600}):
                with self.assertRaisesRegex(RuntimeError, 'K8S_JOB_DEADLINE_PROVISION'):
                    sb.wait_commissioning(stalled, declared, 3600, tmp, clock=iter([0, 1]).__next__)
            self.assertFalse((Path(tmp) / 'stage-stop.json').exists())
            sb.wait_commissioning(lambda n, s: None, {'commissioning': 405}, 3600, tmp)

    def test_viewer_priming_stops_after_its_bound_only_while_the_probe_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {'NS_STAGE_BOUND_VIEWER_PRIMING': '504', 'NS_STAGE_STOP_DIR': tmp}
            sb.priming_breached(env, 0, True, 'p', clock=lambda: 503)
            sb.priming_breached(env, 0, False, 'p', clock=lambda: 900)
            sb.priming_breached({}, 0, True, 'p', clock=lambda: 9000)
            self.assertFalse((Path(tmp) / 'stage-stop.json').exists())
            with self.assertRaises(sb.StageStop):
                sb.priming_breached(env, 0, True, 'p', clock=lambda: 505)
            self.assertTrue(sb.held(tmp))


class StorageStageList(unittest.TestCase):
    """H5: viewer priming only in the primed profile; the storage-latency stage list contains no priming stage."""

    def stages(self, profile):
        with tempfile.TemporaryDirectory() as tmp:
            c = tc.case(tmp)
            c['runProfile'] = profile
            c['workload'] = {'logicalPollingClients': 520, 'viewerSetup': {'transport': 'websocket-first'}, 'catchupGate': {}}
            workload = case_file.build_manifest(c, check_git=False)['standard']['profile']['workload']
            return sb.stage_list(workload)

    def test_storage_latency_lists_no_priming_and_service_envelope_does(self):
        self.assertNotIn('viewer-priming', self.stages('storage-latency'))
        self.assertEqual(self.stages('storage-latency'), ['catchup', 'connection-setup', 'window', 'drain'])
        self.assertEqual(self.stages('service-envelope'),
                         ['catchup', 'connection-setup', 'viewer-priming', 'window', 'drain'])


class PendingPods(unittest.TestCase):
    PODS = {'items': [
        {'metadata': {'name': 'bulk-fixture-x', 'ownerReferences': [{'kind': 'Job', 'name': 'bulk-fixture'}]},
         'spec': {'nodeSelector': {'kubernetes.io/hostname': 'big'}},
         'status': {'phase': 'Pending', 'conditions': [{'type': 'PodScheduled', 'status': 'False', 'reason': 'Unschedulable',
                                                        'message': '0/2 nodes are available: 1 Insufficient cpu.'}]}},
        {'metadata': {'name': 'api-0'}, 'status': {'phase': 'Running'}}]}
    EVENTS = {'items': [{'involvedObject': {'kind': 'Pod', 'name': 'bulk-fixture-x'}, 'type': 'Warning',
                         'reason': 'FailedScheduling', 'message': '0/2 nodes are available: 1 Insufficient cpu.', 'count': 31}]}

    def setUp(self):
        self.calls = []

    def fake(self, argv, **kw):
        import subprocess
        self.calls.append(argv)
        body = self.PODS if 'pods' in argv else self.EVENTS
        return subprocess.CompletedProcess(argv, 0, json.dumps(body).encode(), b'')

    def test_a_bound_stop_records_the_waiting_pods_with_their_scheduler_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = sb.pending_pods(['kubectl', '-n', 'ns'], tmp, run=self.fake)
            (pod,) = doc['pods']
            self.assertEqual((pod['name'], pod['owner'], pod['conditions'][0]['message'], pod['events'][0]['reason']),
                             ('bulk-fixture-x', [['Job', 'bulk-fixture']], '0/2 nodes are available: 1 Insufficient cpu.', 'FailedScheduling'))
            self.assertEqual(json.loads((Path(tmp) / sb.PENDING_FILE).read_bytes()), doc)

    def test_a_failed_read_is_recorded_and_the_stop_still_raises(self):
        def broken(argv, **kw):
            import subprocess
            raise subprocess.TimeoutExpired(argv, 20)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(len(sb.pending_pods(['kubectl'], tmp, run=broken)['errors']), 2)
            with self.assertRaises(sb.StageStop):
                sb.stop_if_bound('restore', 797, 797, tmp, 0, 'tail', 'log', clock=lambda: 5, kubectl=['/bin/false'])
            self.assertTrue((Path(tmp) / sb.PENDING_FILE).is_file())


if __name__ == '__main__':
    unittest.main()
