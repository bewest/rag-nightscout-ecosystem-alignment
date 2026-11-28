"""Offline checks of execute.py helpers (no cluster)."""
import importlib.util
from pathlib import Path
import unittest


# This directory also sits below kubernetes/execute.py.  Loading this sibling
# as the top-level name ``execute`` poisons sys.modules for every Kubernetes
# test collected after this file.
_SPEC = importlib.util.spec_from_file_location('p95_matched_execute', Path(__file__).with_name('execute.py'))
execute = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(execute)

SAMPLE = '''# HELP process_cpu_seconds_total x
process_cpu_seconds_total{role="evaluator"} 12.5
nightscout_evaluator_phase_seconds_count{role="evaluator",slice="0",phase="acquisition"} 7
nightscout_evaluator_phase_seconds_count{role="evaluator",slice="0",phase="time"} 30
nightscout_evaluator_phase_seconds_sum{role="evaluator",slice="0",phase="time"} 1.5
nightscout_evaluator_pending_tenants{role="evaluator",slice="0"} 0
'''
FOUR = ['entries\tnsdemo_entries', 'treatments\tnsdemo_treatments', 'devicestatus\tnsdemo_devicestatus', 'profile\tnsdemo_profile']


class Helpers(unittest.TestCase):
    def test_metrics_sample(self):
        class Fake:
            def metrics(self, pod, port=19002):
                return SAMPLE
        s = execute.evaluator_sample(Fake(), slices=1)['slices'][0]
        self.assertEqual((s['cpuSeconds'], s['acquisitionCount'], s['timeCount'], s['timeSum'], s['pendingTenants']),
                         (12.5, 7, 30, 1.5, 0))

    def test_table_discovery_admits_views(self):
        queries = []
        found = execute.discover_tables(lambda q: queries.append(q) or '\n'.join(FOUR))
        self.assertEqual(found['entries'], '"nsdemo_entries"."entries"')
        self.assertIn("'v'", queries[0])

    def test_table_discovery_refuses_ambiguity_and_gaps(self):
        with self.assertRaises(execute.Stop):
            execute.discover_tables(lambda q: '\n'.join(FOUR + ['entries\tnsdemo_other']))
        with self.assertRaises(execute.Stop):
            execute.discover_tables(lambda q: '\n'.join(FOUR[:3]))


if __name__ == '__main__':
    unittest.main()
