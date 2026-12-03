"""catchup_alarms.py: the C5(1) gate on time-driven alarms during the unprimed catch-up (synthetic data only).

Red control (C7(4), the gate's cheapest form): a handoff never made by drain end turns the verdict FAIL and assess_stage's
refusal FAIL. A late handoff (past 120 s) is a T4 signal: reported with its figures, verdict PASS, no refusal."""
import json
import tempfile
import unittest
from pathlib import Path

import catchup_alarms as ca

IDS = ['00000000-0000-4000-8000-%012d' % i for i in range(3)]
ANCHOR, PENDING, LOAD = 1_800_000_000_000, 1_800_003_600_000, 1_800_004_200_000   # restore took an hour
ENABLED = {'tenants': IDS, 'spec': {'share': 0.1}}
RESTORED = {'pendingAtMs': PENDING, 'history': {'anchorUnixMs': ANCHOR}}


def rows(*accepted):
    return [{'tenant': t, 'acceptedAt': str(a), 'createdAt': str(PENDING), 'requests': 1} for t, a in zip(IDS, accepted) if a is not None]


class Judge(unittest.TestCase):
    def test_on_time_handoffs_pass_from_the_catchup_start(self):
        r = ca.judge(rows(PENDING + 5_000, PENDING + 60_000, PENDING + 120_000), ENABLED, RESTORED, LOAD)
        self.assertEqual(r['verdict'], 'PASS')
        self.assertEqual(r['clockStartMs'], PENDING)
        self.assertEqual(r['clockBasis'], 'catch-up start')
        self.assertEqual(r['latenessMs']['max'], 120_000)
        self.assertIsNone(ca.refusal(r))

    def test_red_control_missing_fails_and_late_is_reported(self):
        late = ca.judge(rows(PENDING + 5_000, PENDING + 120_001, PENDING + 1), ENABLED, RESTORED, LOAD)
        self.assertEqual((late['verdict'], late['late'], late['lateTenants']), ('PASS', 1, [IDS[1]]))
        self.assertIsNone(ca.refusal(late))
        missing = ca.judge(rows(PENDING + 5_000, None, PENDING + 1), ENABLED, RESTORED, LOAD)
        self.assertEqual((missing['verdict'], missing['missing']), ('FAIL', 1))
        self.assertEqual(ca.refusal(missing), ('K8S_CATCHUP_ALARMS_FAIL', 'FAIL'))
        # a request created but never accepted (no accepted_at) is missing at drain end
        unaccepted = [{'tenant': IDS[0], 'acceptedAt': None, 'createdAt': str(PENDING), 'requests': 1}] + rows(None, PENDING + 1, PENDING + 1)[0:2]
        self.assertEqual(ca.judge(unaccepted, ENABLED, RESTORED, LOAD)['missing'], 1)

    def test_due_after_the_catchup_start_starts_the_clock(self):
        quick = {'pendingAtMs': ANCHOR + 120_000, 'history': {'anchorUnixMs': ANCHOR}}   # a 2-minute restore
        spec = {'tenants': IDS, 'spec': {'share': 0.1, 'warnMins': 5}}
        due = ANCHOR + 5 * 60000 + 1
        r = ca.judge(rows(due + 1_000, due + 119_000, due + 2_000), spec, quick, due + 600_000)
        self.assertEqual((r['verdict'], r['clockStartMs'], r['clockBasis']), ('PASS', due, 'due bound'))
        self.assertEqual(ca.judge(rows(due + 1_000, due + 121_000, due), spec, quick, due + 600_000)['late'], 1)

    def test_empty_population_and_missing_inputs(self):
        self.assertEqual(ca.judge([], {'tenants': []}, RESTORED, LOAD)['verdict'], 'NOT_EXERCISED')
        early = ca.judge(rows(PENDING), ENABLED, {'pendingAtMs': ANCHOR + 60_000, 'history': {'anchorUnixMs': ANCHOR}}, ANCHOR + 300_000)
        self.assertEqual(early['verdict'], 'NOT_EXERCISED')
        self.assertIsNone(ca.refusal(early))
        absent = ca.judge(rows(PENDING), ENABLED, {}, LOAD)
        self.assertEqual(absent['verdict'], 'UNMEASURED')
        self.assertEqual(ca.refusal(absent), ('K8S_CATCHUP_ALARMS_UNMEASURED', 'UNMEASURED'))


class Record(unittest.TestCase):
    def test_read_and_failed_read(self):
        completion = {'checkpoint': 'nsdemo_eval_checkpoint'}
        seen = []
        with tempfile.TemporaryDirectory() as d:
            r = ca.record(d, ENABLED, RESTORED, LOAD, completion, lambda q: seen.append(q) or json.dumps(rows(PENDING + 1, PENDING + 2, PENDING + 3)))
            self.assertEqual(r['verdict'], 'PASS')
            self.assertEqual(json.loads((Path(d) / ca.RECORD).read_text())['verdict'], 'PASS')

            def broken(q):
                raise RuntimeError('psql')
            self.assertEqual(ca.record(d, ENABLED, RESTORED, LOAD, completion, broken)['verdict'], 'UNMEASURED')
        self.assertIn('"nsdemo_outbox".tenant_notification_requests', seen[0])
        self.assertIn("payload->'plugin'->>'name' = 'timeago'", seen[0])
        with self.assertRaises(ValueError):
            ca.query('x"; drop', IDS)
        with self.assertRaises(ValueError):
            ca.query('nsdemo_outbox', ["1' OR '1'='1"])


class Enable(unittest.TestCase):
    def test_subset_values_and_objects(self):
        roster = [{'id': '00000000-0000-4000-8000-%012d' % i, 'host': 't%04d.test' % i} for i in range(30)]
        picked = ca.subset(roster, 0.1, excluded=range(20, 30))
        self.assertEqual(picked, [roster[0]['id'], roster[10]['id']])
        self.assertEqual(ca.values({'share': 0.1}), {'TIMEAGO_ENABLE_ALERTS': 'true'})
        self.assertEqual(ca.values({'share': 0.1, 'warnMins': 5}), {'TIMEAGO_ENABLE_ALERTS': 'true', 'ALARM_TIMEAGO_WARN_MINS': '5'})
        for bad in ({}, {'share': 0}, {'share': 0.6}, {'share': 0.1, 'warnMins': 0}, {'share': 0.1, 'x': 1}):
            with self.assertRaises(ValueError):
                ca.validate(bad)
        config, job = ca.manifests(picked, {'share': 0.1}, 'ns-synth-x', 'img', {'nightscout.org/run-id': 'r1'}, {'imagePullSecrets': [{'name': 'p'}]})
        self.assertEqual(job['spec']['template']['metadata']['labels']['app.kubernetes.io/component'], 'operator')
        self.assertEqual(job['metadata']['labels']['nightscout.org/lab-actor'], 'catchup-alarms')
        self.assertEqual(job['spec']['template']['spec']['imagePullSecrets'], [{'name': 'p'}])
        self.assertEqual(json.loads(config['data']['input.json'])['ids'], picked)

    def test_enable_requires_every_tenant(self):
        class Clock:
            t = 0.0
            def time(self): return self.t
            def sleep(self, s): self.t += s
        ids = ['00000000-0000-4000-8000-%012d' % i for i in range(2)]

        def call_with(result):
            def call(argv, data=None, read=True, timeout=None):
                if argv[:2] == ['get', 'job']:
                    return json.dumps({'status': {'succeeded': 1} if not result.get('refused') else {'failed': 1}})
                if argv[0] == 'logs':
                    return json.dumps(result)
                return ''
            return call
        ok = ca.enable(call_with({'job': 'catchup-alarms', 'enabled': 2, 'refused': [], 'startedAtMs': 1, 'endedAtMs': 2}),
                       ids, {'share': 0.1}, 'ns', 'img', {}, clock=Clock())
        self.assertEqual((ok['tenants'], ok['enabledByMs']), (ids, 2))
        with self.assertRaisesRegex(ValueError, 'ENABLE_REFUSED'):
            ca.enable(call_with({'job': 'catchup-alarms', 'enabled': 1, 'refused': [{'id': ids[1], 'status': 404}], 'startedAtMs': 1, 'endedAtMs': 2}),
                      ids, {'share': 0.1}, 'ns', 'img', {}, clock=Clock())


if __name__ == '__main__':
    unittest.main()
