import json
import unittest
from pathlib import Path

import catchup_gate as g

S = g.settings({'windowSeconds': 300, 'pollSeconds': 30, 'deadlineSeconds': 1200})


def row(t, overdue=0, pending=0, over=0, count=0, tenants=1000):
    return {'readAtMs': t * 1000, 'tenants': tenants, 'overdue': overdue, 'pending': pending, 'over120s': over,
            'lagCount': count}


class Clock:
    def __init__(self):
        self.t = 0.0

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += s


class CatchupGate(unittest.TestCase):
    def test_wave_then_quiet_window(self):
        rows = [row(0, overdue=9000, pending=4000, over=10), row(60, overdue=3000, over=40), row(120, over=55),
                row(180, over=55), row(300, over=55), row(420, over=55)]
        self.assertEqual(g.caught_up(rows, S), 5)          # 120 s .. 420 s at baseline, over120s flat

    def test_late_completions_reset_the_window(self):
        rows = [row(0), row(200), row(250, over=1), row(400, over=1), row(500, over=1)]
        self.assertIsNone(g.caught_up(rows, S))            # window restarts at 250 s; 500-250 < 300
        self.assertEqual(g.caught_up(rows + [row(560, over=1)], S), 5)

    def test_overdue_or_pending_above_tolerance_is_not_caught_up(self):
        self.assertIsNone(g.caught_up([row(t, overdue=1) for t in range(0, 900, 60)], S))
        self.assertIsNone(g.caught_up([row(t, pending=2) for t in range(0, 900, 60)], S))
        tolerant = dict(S, toleranceTenants=2)
        self.assertIsNotNone(g.caught_up([row(t, pending=2) for t in range(0, 900, 60)], tolerant))

    def test_wait_reports_warmup_and_refuses_at_the_deadline(self):
        clock = Clock()
        series = iter([row(0, overdue=500)] + [row(30 * i) for i in range(1, 40)])
        def fetch():
            return json.dumps({k: str(v) for k, v in next(series).items()})
        result = g.wait(fetch, S, clock)
        self.assertEqual(result['verdict'], 'CAUGHT_UP')
        self.assertEqual(result['warmupSeconds'], 330.0)
        clock = Clock()
        def busy():
            return json.dumps({k: str(v) for k, v in row(int(clock.t), overdue=7).items()})
        with self.assertRaises(g.NotCaughtUp) as caught:
            g.wait(busy, S, clock)
        self.assertEqual(caught.exception.record['code'], 'K8S_CATCHUP_NOT_REACHED')

    def test_settings_and_binding_refusals(self):
        self.assertIsNone(g.settings(None))
        self.assertEqual(g.settings(True)['windowSeconds'], 30)       # decision catchup-gate-short-confirmation
        self.assertEqual(g.settings(True)['deadlineSeconds'], 3600)
        for bad in ({'windowSeconds': 10, 'pollSeconds': 30}, {'other': 1}, {'deadlineSeconds': 20}):
            with self.assertRaises(ValueError):
                g.settings(bad)
        with self.assertRaises(ValueError):
            g.query({'checkpoint': 'x;', 'consumer': 'evaluator-a-completed', 'writerDriven': {'lifecycle': 'l'}}, 60)
        sql = g.query({'checkpoint': 'nsdemo_eval_checkpoint', 'consumer': 'evaluator-x-completed',
                       'writerDriven': {'lifecycle': 'nsdemo_lifecycle'}}, 60)
        self.assertIn('work_due_at < (SELECT t FROM now_ms) - 60000', sql)
        self.assertIn("'oldestPendingAgeMs', coalesce((SELECT t FROM now_ms) - min(work_pending_at), 0)", sql)
        raw = json.dumps({k: str(v) for k, v in dict(row(5), oldestPendingAgeMs=7000).items()})
        self.assertEqual(g.decode(raw)['oldestPendingAgeMs'], 7000)

    def test_execute_gates_viewer_priming(self):
        text = Path(g.__file__).with_name('execute.py').read_text()
        self.assertIn('catchup_gate.wait(', text)
        self.assertLess(text.index('catchup_gate.wait('), text.index("str(d / 'probe.cjs')"))
        # The gate's stage function must not shadow the `catchup` module (execute.py imports it for catchup.observer).
        import execute
        self.assertTrue(hasattr(execute.catchup, 'observer'))
        self.assertNotIn('\ndef catchup(', text)



D = g.settings(True)


class ShortConfirmation(unittest.TestCase):
    """Decision catchup-gate-short-confirmation (2026-11-25): admit after 30 s at baseline, keep sampling after."""

    def test_default_window_admits_after_thirty_seconds_at_baseline(self):
        rows = [row(0, overdue=900), row(30, pending=4), row(60), row(90)]
        self.assertEqual(g.caught_up(rows, D), 3)                 # 60 s .. 90 s at baseline
        self.assertIsNone(g.caught_up(rows[:3], D))

    def test_pending_inside_the_confirmation_window_still_blocks(self):
        rows = [row(0), row(30, pending=1), row(60), row(90)]
        self.assertEqual(g.caught_up(rows, D), 3)                 # restarts at 60 s
        self.assertIsNone(g.caught_up([row(0), row(30, pending=1), row(60)], D))
        self.assertIsNone(g.caught_up([row(t, pending=1 if t % 60 else 0) for t in range(0, 600, 30)], D))
        self.assertIsNone(g.caught_up([row(0), row(30, over=1), row(45, over=2)], D))

    def test_recurring_backlog_is_reported_not_raised(self):
        admitted = row(90)
        after = [dict(row(120), oldestPendingAgeMs=2000), dict(row(150, pending=3), oldestPendingAgeMs=5000),
                 dict(row(180, overdue=2, over=4), oldestPendingAgeMs=130000), dict(row(210, over=4), oldestPendingAgeMs=0)]
        r = g.recurrence(after, D, admitted)
        self.assertEqual(r['verdict'], 'OBSERVED')
        self.assertTrue(r['recurringBacklog'])
        self.assertEqual(r['firstBacklogAfterAdmissionSeconds'], 60.0)
        self.assertEqual((r['backlogSamples'], r['maxPending'], r['maxOverdue'], r['over120sGrowth']), (2, 3, 2, 4))
        self.assertEqual((r['maxOldestPendingAgeSeconds'], r['pendingPastClinicalDeadlineSamples']), (130.0, 1))
        quiet = g.recurrence([dict(row(120), oldestPendingAgeMs=0)], D, admitted)
        self.assertFalse(quiet['recurringBacklog'])
        self.assertIsNone(quiet['firstBacklogAfterAdmissionSeconds'])
        self.assertEqual(g.recurrence([], D, admitted)['verdict'], 'UNMEASURED')
        # Inside a tenant tolerance, a pending mark older than the overdue grace is still backlog.
        tolerant = dict(D, toleranceTenants=5)
        self.assertFalse(g.recurrence([dict(row(120, pending=2), oldestPendingAgeMs=50000)], tolerant, admitted)['recurringBacklog'])
        self.assertTrue(g.recurrence([dict(row(120, pending=2), oldestPendingAgeMs=70000)], tolerant, admitted)['recurringBacklog'])

    def test_sampler_counts_missed_reads_and_never_raises(self):
        answers = iter([json.dumps({k: str(v) for k, v in row(1).items()}), RuntimeError('lost'),
                        json.dumps({k: str(v) for k, v in row(2, pending=1).items()})])
        def fetch():
            value = next(answers)
            if isinstance(value, Exception):
                raise value
            return value
        logged = []
        sampler = g.Sampler(fetch, D, row(0), log=logged.append)
        sampler.sample(); sampler.sample()
        r = sampler.stop()                                         # closing sample at the end of drain
        self.assertEqual((r['samples'], r['missedSamples'], len(logged)), (2, 1, 2))
        self.assertTrue(r['recurringBacklog'])

    def test_execute_samples_from_admission_through_drain(self):
        text = Path(g.__file__).with_name('execute.py').read_text()
        start, finish = text.index('backlog = start_backlog_sampler('), text.index('finish_backlog_sampler(out, backlog)')
        self.assertLess(text.index('admitted = wait_for_catchup('), start)
        self.assertLess(start, text.index("str(d / 'probe.cjs')"))
        self.assertLess(text.index('wait_observed(process, k.deadline(c), midpoint_failure)'), finish)

    def test_backlog_sampler_unavailable_is_a_record(self):
        import tempfile
        import execute
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertIsNone(execute.start_backlog_sampler(out, out, {'completion': {}}, None, None, True, {}))
            self.assertEqual(json.loads((out / 'catchup-backlog.json').read_text())['code'],
                             'K8S_CATCHUP_BACKLOG_SAMPLER_UNAVAILABLE')

    def test_grant_and_preflight_carry_the_new_window(self):
        import budget, preflight
        profile = {'workload': {'pointId': 'p1', 'catchupGate': True, 'loadSeconds': 60},
                   'population': {'provisionedTenants': 10}}
        inputs = budget.point(profile)['components']['catchup']
        self.assertEqual(inputs['seconds'], 3600)
        self.assertEqual((inputs['from']['windowSeconds'], inputs['from']['pollSeconds']), (30, 30))
        self.assertEqual(preflight.catchup_inputs([profile])['p1']['windowSeconds'], 30)
        self.assertEqual(preflight.catchup_inputs([{'workload': {}, 'population': {'provisionedTenants': 1}}]),
                         {'point': {'verdict': 'NOT_SELECTED'}})


if __name__ == '__main__':
    unittest.main()


class GateBeforeAccess(unittest.TestCase):
    """Round 2 (2026-11-24): the access witness runs after the catch-up gate reports CAUGHT_UP (lanel-c4-02/03 timed out
    the witness during the 10k post-restore catch-up), and the load stage reuses that record as its warm-up."""

    def test_attach_runs_the_gate_before_access(self):
        text = Path(g.__file__).with_name('attach.py').read_text()
        self.assertIn("execute('catchup'", text)
        self.assertLess(text.index("execute('catchup'"), text.index("witness=access('access')"))

    def test_adapter_has_a_catchup_command(self):
        text = Path(g.__file__).with_name('adapter.py').read_text()
        self.assertIn("'catchup'", text)
        self.assertIn('gate_before_access(', text)

    def test_load_stage_reuses_the_pre_access_record(self):
        import tempfile
        import execute
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp); out = d / 'load'; out.mkdir()
            record = {'verdict': 'CAUGHT_UP', 'warmupSeconds': 412.0, 'caughtUpAtMs': 1, 'samples': []}
            (d / 'catchup-gate.json').write_text(json.dumps(record))
            got = execute.wait_for_catchup(d, out, {'completion': {}}, None, None, {'windowSeconds': 300})
            self.assertEqual(got['warmupSeconds'], 412.0)
            self.assertEqual(got['gatedBefore'], 'access')
            self.assertEqual(json.loads((out / 'catchup.json').read_text())['gatedBefore'], 'access')
