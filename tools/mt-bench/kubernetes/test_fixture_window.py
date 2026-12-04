"""The fixture's 24 h clinical-window bound is judged at load entry, and offline before spend (SOAK-WINDOW, 2026-12-04).

The SOAK launch of 2026-12-03 (case soak-ladder-a1, 200 tenants, 50 h) refused its own window with
M7_HISTORY_OUTSIDE_CLINICAL_WINDOW about 5.5 min into a paid restore: the bound was judged at the run's end, the
preflight passed `history={}` for a fresh COPY, and the controller recorded only K8S_CONTROLLER_ATTACH_FAILED.
Maintainer ruling (execution log, 2026-12-04): the bound applies at load entry (restore + catch-up) for every case.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined')]

import budget
import controller_attach
import populated_history as h
import preflight

AT = 1_796_338_000.0          # 2026-12-03T22:46:40Z, off the 5-min grid
HOUR = 3600
SPEC = {'mode': 'synthetic-history-looping-2d-v2', 'anchorUnixMs': 0, 'seed': 20261131, 'cgmOnlyPercent': 25,
        'cgmOnlyWithoutProfilePercent': 50, 'deepHistoryTenants': 0, 'deepHistoryDays': 90, 'phaseSpreadMs': 299000}


def profile(load_seconds, catchup=1200, tenants=8):
    return {'history': SPEC, 'population': {'provisionedTenants': tenants, 'ordinaryRosterTenants': tenants},
            'phases': {}, 'workload': {'loadSeconds': load_seconds, 'setupSeconds': 60, 'jwtSetupConcurrency': 16,
                                       'logicalPollingClients': tenants, 'pointId': 'p',
                                       'catchupGate': {'deadlineSeconds': catchup}}}


def refused(plan):
    return [r for r in plan['refusals'] if r['code'] == 'K8S_GRANT_AFTER_FIXTURE_ELIGIBILITY']


class LoadEntryGrant(unittest.TestCase):
    def history(self):
        return preflight.fixture_history(profile(0), AT, restored=False, fresh_copy=True)

    def test_fresh_copy_history_is_anchored_at_the_case_start_on_the_grid(self):
        self.assertEqual(self.history()['anchorUnixMs'], 1_796_337_900_000)
        self.assertEqual(preflight.fixture_history(profile(0), AT, restored=False, fresh_copy=False), {})
        self.assertEqual(preflight.fixture_history(profile(0), AT, restored=True, fresh_copy=False), SPEC)

    def test_a_case_with_catchup_alarms_is_judged_on_the_earlier_anchor_it_restores(self):
        alarms = profile(0)
        alarms['workload']['catchupAlarms'] = {'share': 0.1, 'warnMins': 5}
        history = preflight.fixture_history(alarms, AT, restored=False, fresh_copy=True)
        self.assertEqual(history['anchorUnixMs'], 1_796_337_600_000)       # due (anchor + 5 min + 1 ms) before AT

    def test_a_soak_whose_load_starts_inside_the_window_is_granted(self):
        plan = budget.grant([profile(50 * HOUR)], 1500, at=AT, history=self.history(), seed={'seconds': 960})
        self.assertEqual(refused(plan), [])
        self.assertGreater(plan['workUntil'], plan['fixtureEligibleThrough'])
        point = plan['points'][0]['components']
        self.assertEqual(plan['loadEntryBy'], AT + 1500 + 960 + sum(point[k]['seconds'] for k in budget.BEFORE_LOAD))

    def test_a_load_entry_after_the_window_is_refused_offline(self):
        plan = budget.grant([profile(HOUR)], 1500, at=AT, history=self.history(), seed={'seconds': 24 * HOUR})
        [row] = refused(plan)
        self.assertEqual(row['loadEntryAfterEligibilitySeconds'], round(plan['loadEntryBy'] - plan['fixtureEligibleThrough'], 3))

    def test_every_points_load_entry_is_judged(self):
        first = budget.grant([profile(23 * HOUR)], 1500, at=AT, history=self.history())
        self.assertEqual(refused(first), [])
        ladder = budget.grant([profile(23 * HOUR), profile(HOUR)], 1500, at=AT, history=self.history())
        self.assertEqual(len(refused(ladder)), 1)

    def test_the_seeds_after_load_census_is_not_before_load(self):
        seed = {'seconds': 30 * HOUR, 'beforeLoadSeconds': 600}
        self.assertEqual(refused(budget.grant([profile(HOUR)], 1500, at=AT, history=self.history(), seed=seed)), [])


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
        self.assertEqual(self.run_child('M7_HISTORY_OUTSIDE_CLINICAL_WINDOW'),
                         'K8S_CONTROLLER_ATTACH_FAILED:M7_HISTORY_OUTSIDE_CLINICAL_WINDOW')
        self.assertEqual(self.run_child(''), 'K8S_CONTROLLER_ATTACH_FAILED')


if __name__ == '__main__':
    unittest.main()
