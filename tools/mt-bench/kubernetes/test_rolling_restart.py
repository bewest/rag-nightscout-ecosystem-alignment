"""Rolling restart of stateless roles under load: a fake cluster with a clock, no kubectl."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

import case_file
import rolling_restart as rr
import test_k_case as kc


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat().replace('+00:00', 'Z')


class Cluster:
    """One workload per role. After `rollout restart` the old pod is terminating for 3 s (grace 30) and a new pod becomes
    Ready 5 s after the restart; `oom` marks the new pod's container as having been OOM killed once."""

    def __init__(self, roles=('api',), strategy='RollingUpdate', oom=False):
        self.t = 1000.0
        self.roles, self.strategy, self.oom = roles, strategy, oom
        self.restarted = {}
        self.calls = []

    def clock(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds

    def call(self, argv):
        self.calls.append(argv)
        self.restarted[argv[2].split('/')[1]] = self.t

    def pod(self, role, uid, ready, deleting=None, restarts=0, oom=False):
        meta = {'name': role + '-' + uid, 'uid': uid, 'labels': {rr.LABEL: rr.COMPONENT[role]}}
        if deleting:
            meta.update(deletionTimestamp=iso(deleting), deletionGracePeriodSeconds=30)
        last = {'terminated': {'reason': 'OOMKilled'}} if oom else {}
        return {'metadata': meta, 'status': {'conditions': [{'type': 'Ready', 'status': 'True' if ready else 'False'}],
                'containerStatuses': [{'name': 'main', 'restartCount': restarts, 'lastState': last}]}}

    def get(self, kind):
        if kind in ('deployments', 'statefulsets'):
            return {'items': [{'metadata': {'name': r, 'labels': {rr.LABEL: rr.COMPONENT[r]}},
                               'spec': {'replicas': 1, 'strategy' if kind == 'deployments' else 'updateStrategy': {'type': self.strategy}}}
                              for r in self.roles] if kind == 'deployments' else []}
        pods = []
        for role in self.roles:
            at = self.restarted.get(role)
            age = None if at is None else self.t - at
            if age is None:
                pods.append(self.pod(role, 'old-' + role, True))
                continue
            if age < 3:
                pods.append(self.pod(role, 'old-' + role, True, deleting=at + 30))
            if age >= 1:
                pods.append(self.pod(role, 'new-' + role, age >= 5, restarts=1 if self.oom else 0, oom=self.oom))
        return {'items': pods}


class Restart(unittest.TestCase):
    def run_role(self, cluster, role='api', seconds=60):
        return rr.restart_role(role, cluster.call, cluster.get, clock=cluster.clock, sleep=cluster.sleep, seconds=seconds)

    def test_a_rollout_is_restarted_observed_and_settles(self):
        c = Cluster()
        record = self.run_role(c)
        self.assertEqual(c.calls, [['rollout', 'restart', 'deployments/api']])
        self.assertEqual((record['status'], record['replacedPods'], record['strategy'], record['oomKilled']),
                         ('SETTLED', 1, ['RollingUpdate'], []))
        self.assertGreaterEqual(record['settledSeconds'], 5)
        self.assertEqual(record['podRestarts'], 0)
        # SIGTERM was sent at deletionTimestamp - grace, so the old pod took about 3 s to go (polling resolution 1 s)
        self.assertEqual(list(record['sigtermToGoneSeconds'].values()), [3.0])
        self.assertEqual(record['readinessTransitions']['new-api'][-1][1], True)

    def test_oom_kills_and_restarts_are_counted(self):
        record = self.run_role(Cluster(oom=True))
        self.assertEqual((record['oomKilled'], record['podRestarts']), (['new-api/main'], 1))

    def test_a_rollout_that_does_not_settle_is_not_settled(self):
        c = Cluster()
        record = rr.restart_role('api', c.call, c.get, clock=c.clock, sleep=c.sleep, seconds=4)
        self.assertEqual((record['status'], record['settledSeconds']), ('NOT_SETTLED', None))

    def test_a_role_with_no_workload_is_absent_not_ok(self):
        c = Cluster()
        record = rr.restart_role('connector', c.call, c.get, clock=c.clock, sleep=c.sleep)
        self.assertEqual((record['status'], c.calls), ('ABSENT', []))

    def test_the_segment_waits_for_the_window_then_restarts_each_role_in_turn(self):
        c = Cluster(roles=('api', 'realtime'))
        with tempfile.TemporaryDirectory() as tmp:
            spec = {'windowSeconds': 600, 'segmentSeconds': 300, 'roles': ['api', 'realtime'], 'perRoleSeconds': 60}
            rr.run(spec, c.call, c.get, tmp, clock=c.clock, sleep=c.sleep)
            doc = json.loads((Path(tmp) / 'rolling-restart.json').read_bytes())
            self.assertEqual(doc['status'], 'DONE')
            self.assertGreaterEqual(doc['restartStartedAt'] - 1000.0, 600)
            self.assertEqual([r['role'] for r in doc['roles']], ['api', 'realtime'])
            self.assertEqual([x[2] for x in c.calls], ['deployments/api', 'deployments/realtime'])
            joined = rr.finish(tmp, {'reasons': {'transport close': 4},
                                     'serverDisconnectAt': [(doc['restartStartedAt'] + 2) * 1000, 1000]})
            self.assertEqual(joined['clientObserved']['serverDisconnectsInSegment'], 1)

    def test_the_baseline_is_refreshed_after_the_last_role_and_a_failure_to_do_so_is_recorded(self):
        for settle, expect in ((lambda: None, 'REFRESHED'), (lambda: (_ for _ in ()).throw(RuntimeError('K8S_POD_ROSTER_CHANGED')), {'verdict': 'UNMEASURED', 'code': 'K8S_POD_ROSTER_CHANGED'})):
            c = Cluster()
            with tempfile.TemporaryDirectory() as tmp:
                rr.run({'windowSeconds': 1, 'segmentSeconds': 60, 'roles': ['api'], 'perRoleSeconds': 30}, c.call, c.get, tmp,
                       clock=c.clock, sleep=c.sleep, settle=settle)
                self.assertEqual(json.loads((Path(tmp) / 'rolling-restart.json').read_bytes())['baselineAfterRestart'], expect)

    def test_a_failing_restart_is_a_recorded_gap(self):
        c = Cluster()
        c.call = lambda argv: (_ for _ in ()).throw(OSError('lost'))
        with tempfile.TemporaryDirectory() as tmp:
            rr.run({'windowSeconds': 1, 'segmentSeconds': 60, 'roles': ['api'], 'perRoleSeconds': 30}, c.call, c.get, tmp,
                   clock=c.clock, sleep=c.sleep)
            doc = json.loads((Path(tmp) / 'rolling-restart.json').read_bytes())
            self.assertEqual(doc['roles'][0]['status'], 'UNMEASURED')


class SegmentSignals(unittest.TestCase):
    """K decision: restart-time 5xx and uncertain writes are signals; the measured window is still judged."""

    def write(self, tmp, began, rows, writes, trace=True):
        import csv
        import gzip
        (Path(tmp) / 'rolling-restart.json').write_text(json.dumps({'restartStartedAt': began, 'roles': []}))
        if trace:
            with gzip.open(Path(tmp) / 'k6-scheduling.csv.gz', 'wt', newline='') as f:
                w = csv.writer(f)
                w.writerow(['metric_name', 'timestamp', 'metric_value', 'check', 'error_code', 'expected_response', 'status'])
                for at, expected, status in rows:
                    w.writerow(['http_reqs', at, 1, '', '', expected, status])
                w.writerow(['data_sent', 1, 0, '', '', '', ''])
        (Path(tmp) / 'write-outcomes.jsonl').write_text(''.join(
            json.dumps(['t', 'devicestatus', at, '', outcome, 'ABSENT']) + '\n' for at, outcome in writes))

    def test_failures_after_the_restart_start_are_the_segments_not_the_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, 1000, [(900000, 'true', '200'), (1000500, 'false', '502'), (1001000, 'false', '504')],
                       [(900000, 'accepted'), (1000600, 'uncertain')])
            signals = rr.segment_signals(tmp)
            self.assertEqual(signals['http']['segment'], {'unexpected': 2, 'statuses': {'502': 1, '504': 1}})
            self.assertEqual((signals['http']['window']['unexpected'], signals['writes']['segment']['uncertain']), (0, 1))
            self.assertTrue(rr.window_clean(tmp))

    def test_a_failure_inside_the_window_still_fails_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, 1000, [(500000, 'false', '502')], [])
            rr.segment_signals(tmp)
            self.assertFalse(rr.window_clean(tmp))
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, 1000, [], [(500000, 'uncertain')])
            rr.segment_signals(tmp)
            self.assertFalse(rr.window_clean(tmp))

    def test_unread_sources_never_clear_the_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(tmp, 1000, [], [], trace=False)
            rr.segment_signals(tmp)
            self.assertFalse(rr.window_clean(tmp))
        self.assertFalse(rr.window_clean('/nonexistent'))


class CaseField(unittest.TestCase):
    def build(self, **changes):
        with tempfile.TemporaryDirectory() as tmp:
            c = kc.k_case(tmp)
            c['workload'] = dict(c['workload'], loadSeconds=600)
            c.update(changes)
            return case_file.build_manifest(c, check_git=False)['standard']['profile']['workload']

    def test_the_window_is_the_case_load_and_the_segment_extends_the_load(self):
        w = self.build(rollingRestart={'segmentSeconds': 300, 'roles': ['api', 'realtime', 'evaluator', 'connector'], 'perRoleSeconds': 75})
        self.assertEqual((w['loadSeconds'], w['rollingRestart']['windowSeconds']), (900, 600))

    def test_bad_specs_are_refused(self):
        for spec in ({'segmentSeconds': 100, 'roles': ['api', 'realtime'], 'perRoleSeconds': 75},   # does not fit
                     {'segmentSeconds': 300, 'roles': ['edge'], 'perRoleSeconds': 75},
                     {'segmentSeconds': 300, 'roles': [], 'perRoleSeconds': 75},
                     {'segmentSeconds': 300, 'roles': ['api']}):
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_ROLLING_RESTART'):
                self.build(rollingRestart=spec)
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_ROLLING_RESTART_NEEDS_VIEWERS'):
            self.build(rollingRestart={'segmentSeconds': 300, 'roles': ['api'], 'perRoleSeconds': 75}, runProfile='storage-latency')


class SliceAllowance(unittest.TestCase):
    """A sliced set rolls one Pod at a time: its allowance is K x the measured per-slice time (harness-setnames)."""
    SPEC = {'segmentSeconds': 2040, 'roles': ['api', 'evaluator', 'connector', 'realtime'], 'perRoleSeconds': 400,
            'sliceSeconds': {'evaluator': 40, 'realtime': 270}}

    def test_k_times_the_slice_time_with_the_per_role_floor(self):
        self.assertEqual(rr.allowances(self.SPEC, {'evaluator': 6, 'realtime': 3}),
                         {'api': 400, 'evaluator': 400, 'connector': 400, 'realtime': 810})

    def test_the_segment_must_hold_every_allowance(self):
        rr.validate(self.SPEC, {'evaluator': 6, 'realtime': 3})
        with self.assertRaisesRegex(ValueError, 'K8S_ROLLING_RESTART'):
            rr.validate(dict(self.SPEC, segmentSeconds=2000), {'evaluator': 6, 'realtime': 3})
        with self.assertRaisesRegex(ValueError, 'K8S_ROLLING_RESTART'):
            rr.validate(dict(self.SPEC, sliceSeconds={'api': 10}))
        with self.assertRaisesRegex(ValueError, 'K8S_ROLLING_RESTART'):
            rr.validate(dict(self.SPEC, roleSeconds={'api': 400}))

    def test_each_role_is_given_its_own_allowance(self):
        seen = []
        original = rr.restart_role
        rr.restart_role = lambda role, call, get, **kw: seen.append((role, kw['seconds'])) or {'role': role, 'status': 'SETTLED'}
        try:
            spec = dict(self.SPEC, windowSeconds=1, roleSeconds=rr.allowances(self.SPEC, {'evaluator': 6, 'realtime': 3}))
            with tempfile.TemporaryDirectory() as tmp:
                c = Cluster()
                rr.run(spec, c.call, c.get, tmp, clock=c.clock, sleep=c.sleep)
                doc = json.loads((Path(tmp) / 'rolling-restart.json').read_bytes())
        finally:
            rr.restart_role = original
        self.assertEqual(seen, [('api', 400), ('evaluator', 400), ('connector', 400), ('realtime', 810)])
        self.assertEqual(doc['roleSeconds']['realtime'], 810)

    def test_the_case_records_the_allowance_from_its_authored_k(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = kc.k_case(tmp)
            c['workload'] = dict(c['workload'], loadSeconds=600)
            c['slices'] = {'evaluator': 6, 'realtime': 3}
            c.pop('evaluatorTenantsPerSlice', None)
            c['rollingRestart'] = dict(self.SPEC)
            w = case_file.build_manifest(c, check_git=False)['standard']['profile']['workload']
        self.assertEqual(w['rollingRestart']['roleSeconds'], {'api': 400, 'evaluator': 400, 'connector': 400, 'realtime': 810})
        self.assertEqual(w['loadSeconds'], 600 + 2040)


if __name__ == '__main__':
    unittest.main()


class LedgerOrder(unittest.TestCase):
    """Lane KL (2026-11-29): assess_stage judged the window (load_checks -> window_clean, which needs the write ledger)
    before write_outcomes.score wrote write-outcomes.jsonl, so a restart-segment 5xx failed the case with
    the whole-run HTTP accounting even when the window was clean. Round 4 (H4): HTTP counts are a signal, not a gate."""

    def test_a_segment_only_5xx_is_judged_on_the_window_because_the_ledger_is_written_first(self):
        import gzip
        import csv
        from contextlib import ExitStack
        from unittest.mock import patch
        import execute
        import kube_adapter as k
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp); out = d / 'load'; out.mkdir()
            (out / 'runid').write_text('synthetic-ledger-order')
            (out / 'rolling-restart.json').write_text(json.dumps({'restartStartedAt': 1000, 'roles': []}))
            with gzip.open(out / 'k6-scheduling.csv.gz', 'wt', newline='') as f:
                w = csv.writer(f)
                w.writerow(['metric_name', 'timestamp', 'metric_value', 'check', 'error_code', 'expected_response', 'status'])
                w.writerow(['http_reqs', 900000, 1, '', '', 'true', '200'])
                w.writerow(['http_reqs', 1000500, 1, '', '', 'false', '502'])   # in the restart segment only
            k.write(out / 'k6-summary.json', {'metrics': {}})
            seen = {}

            def score(load, rows_path=None):
                rows_path.write_text(json.dumps(['t', 'devicestatus', 1000600, '', 'uncertain', 'ABSENT']) + '\n')
                return {'verdict': 'PASS'}

            def run_wide(metrics):
                # The whole-run HTTP accounting counts the segment's 502, so it alone would fail the case.
                seen['ledgerAtJudgement'] = (out / 'write-outcomes.jsonl').is_file()
                return {'httpVerdict': 'FAIL', 'shapes': {'w_sgv': {'attempts': 2, 'httpVerdict': 'FAIL'}}}

            c = {'pins': {}, 'tier': 'discovery', 'workload': {'logicalPollingClients': 0},
                 'completion': {'kind': 'evaluator-work-v2', 'writerDriven': True}}
            with ExitStack() as stack:
                for target, name, value in ((execute, 'completion', None), (execute, 'roster', [{'id': 'a'}]),
                                            (execute, 'stored_writes', {}), (execute, 'assess_progress', {'verdict': 'PASS'})):
                    stack.enter_context(patch.object(target, name, return_value=value))
                stack.enter_context(patch('write_outcomes.score', side_effect=score))
                stack.enter_context(patch('http_accounting.assess', side_effect=run_wide))
                stack.enter_context(patch('outcome_gate.judge_kubernetes_load', return_value={
                    'verdict': 'PASS', 'instrument': {}, 'components': {}}))
                try:
                    execute.assess_stage(d, out, c, {}, None)
                except k.Refused:
                    pass   # other measures (clinical, frames) have no inputs here; only the HTTP judgement is under test
            result = json.loads((out / 'result.json').read_bytes())
            self.assertTrue(seen['ledgerAtJudgement'])
            self.assertTrue(json.loads((out / 'rolling-restart.json').read_bytes())['segmentSignals']['ledgerRead'])
            self.assertNotIn('code', result['loadFunctionalChecks'])
            self.assertEqual(result['writeOutcomes']['verdict'], 'PASS')
