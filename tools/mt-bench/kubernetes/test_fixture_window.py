"""A load past the old 24 h mark of its history is granted: history age at load entry is reported, never refused
(maintainer ruling 2026-12-05). A refusal code from the load run still reaches the attach failure."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined')]

import budget
import controller_attach

AT = 1_796_338_000.0
HOUR = 3600


def profile(load_seconds, catchup=1200, tenants=8):
    return {'population': {'provisionedTenants': tenants, 'ordinaryRosterTenants': tenants},
            'phases': {}, 'workload': {'loadSeconds': load_seconds, 'setupSeconds': 60, 'jwtSetupConcurrency': 16,
                                       'logicalPollingClients': tenants, 'pointId': 'p',
                                       'catchupGate': {'deadlineSeconds': catchup}}}


class LoadEntryGrant(unittest.TestCase):
    def test_a_load_entry_past_the_old_24_h_mark_is_granted(self):
        plan = budget.grant([profile(HOUR)], 1500, at=AT, seed={'seconds': 24 * HOUR})
        self.assertEqual(plan['refusals'], [])
        plan = budget.grant([profile(23 * HOUR), profile(HOUR)], 1500, at=AT)
        self.assertEqual(plan['refusals'], [])


class AttachCause(unittest.TestCase):
    def run_child(self, code):
        with tempfile.TemporaryDirectory() as tmp:
            failure = Path(tmp) / 'phase-failure.json'
            script = ('import json,sys\n'
                      f'json.dump({{"pointId": None, "code": {code!r}}}, open({str(failure)!r}, "w")) if {code!r} else None\n'
                      'sys.exit(1)\n')
            with self.assertRaises(RuntimeError) as caught:
                controller_attach.run([sys.executable, '-c', script], None, 10, lambda row: None, failure)
            return str(caught.exception)

    def test_the_load_runs_refusal_code_reaches_the_attach_failure(self):
        self.assertEqual(self.run_child('M7_HISTORY_ANCHOR_IN_FUTURE'),
                         'K8S_CONTROLLER_ATTACH_FAILED:M7_HISTORY_ANCHOR_IN_FUTURE')
        self.assertEqual(self.run_child(''), 'K8S_CONTROLLER_ATTACH_FAILED')


if __name__ == '__main__':
    unittest.main()
