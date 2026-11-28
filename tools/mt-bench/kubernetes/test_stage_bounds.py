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


if __name__ == '__main__':
    unittest.main()
