"""cohort_move.py: the migrating cohort's plan, objects, collection and importThroughput (synthetic data only)."""
import json
import tempfile
import unittest
from pathlib import Path

import cohort_move as cm

SPEC = {'tenants': 3, 'historyDays': 14, 'startAfterSeconds': 120}
LABELS = {'nightscout.org/run-id': 'r1'}


class Validate(unittest.TestCase):
    def test_fields_and_ranges(self):
        self.assertEqual(cm.validate(SPEC)['deadlineSeconds'], cm.DEFAULT_DEADLINE)
        for bad in ({}, dict(SPEC, tenants=0), dict(SPEC, tenants=51), dict(SPEC, historyDays=0), dict(SPEC, extra=1),
                    dict(SPEC, startAfterSeconds=-1), dict(SPEC, tenants='3'), dict(SPEC, deadlineSeconds=10)):
            with self.assertRaises(ValueError):
                cm.validate(bad)
        with self.assertRaisesRegex(ValueError, 'START_OUTSIDE_THE_LOAD'):
            cm.validate(SPEC, load_seconds=120)

    def test_deep_and_per_site_depths(self):
        # BRIEF-DEEP-COHORT: 3-6-year sites, one depth per site, L-COH's source shape.
        deep = dict(SPEC, tenants=2, historyDays=[1095, 2190], sourceShape='lcoh-v1', deadlineSeconds=14400)
        self.assertEqual(cm.validate(deep)['historyDays'], [1095, 2190])
        self.assertEqual(cm.validate(dict(SPEC, historyDays=2190))['historyDays'], 2190)
        for bad in (dict(deep, historyDays=[1095]), dict(deep, historyDays=[1095, 0]), dict(deep, historyDays=[1095, 2201]),
                    dict(deep, historyDays=[1095, '2190']), dict(deep, sourceShape='other'), dict(SPEC, historyDays=2201)):
            with self.assertRaises(ValueError):
                cm.validate(bad)
        p = cm.plan('run-1', deep, 1_800_000_000_000, token=lambda: 'synthetic-root')
        starts = [r['historyStartMs'] for r in cm.public(p)['tenants']]
        self.assertEqual(starts, [1_800_000_000_000 - 1095 * 86400000, 1_800_000_000_000 - 2190 * 86400000])
        self.assertEqual(p['historyStartMs'], min(starts))
        sites = cm.upstream_sites(p)
        self.assertEqual(sites['cohort-1'], {'secret': 'synthetic-root', 'historyStartMs': starts[1], 'shape': 'lcoh-v1'})
        env = {e['name']: e['value'] for e in cm.manifests(p, 'ns-synth-x', 'img', LABELS)[1]['spec']['template']['spec']['containers'][0]['env']}
        self.assertEqual(env['COHORT_LOAD_TIMEOUT_MS'], str(14400 * 1000))


class Plan(unittest.TestCase):
    def setUp(self):
        counter = iter(range(100))
        self.p = cm.plan('run-1', SPEC, 1_800_000_000_000, token=lambda: 'synthetic-root-%02d-0123456789' % next(counter))

    def test_ids_sites_and_origins(self):
        rows = self.p['tenants']
        self.assertEqual([r['site'] for r in rows], ['cohort-0', 'cohort-1', 'cohort-2'])
        self.assertEqual(rows[0]['tenant'], cm.tenant_id('run-1', 'cohort-0'))
        self.assertNotEqual(cm.tenant_id('run-1', 'cohort-0'), cm.tenant_id('run-2', 'cohort-0'))
        self.assertRegex(rows[0]['tenant'], '^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
        self.assertEqual(rows[1]['legacyUpstream'], 'http://cohort-1:1337')
        self.assertEqual(rows[1]['hostname'], 'cohort-1.test')
        self.assertEqual(self.p['historyStartMs'], 1_800_000_000_000 - 14 * 86400000)

    def test_secrets_stay_out_of_public_objects(self):
        roots = set(self.p['roots'].values())
        public = json.dumps([cm.public(self.p), cm.move_plan(self.p), cm.manifests(self.p, 'ns-synth-x', 'img@sha256:' + '0' * 64, LABELS)])
        self.assertFalse(any(root in public for root in roots))
        secret = cm.secret_manifest(self.p, 'ns-synth-x', LABELS)
        self.assertEqual(secret['metadata']['name'], 'ns-migration-cohort')
        tenant = self.p['tenants'][0]['tenant']
        self.assertEqual(secret['stringData'][tenant], self.p['roots'][tenant])
        self.assertEqual(secret['stringData'][tenant + '.json'], '{}')
        sites = cm.upstream_sites(self.p)
        self.assertEqual(sites['cohort-0'], {'secret': self.p['roots'][tenant], 'historyStartMs': self.p['historyStartMs']})

    def test_job_is_an_operator_lab_actor_on_the_app_image(self):
        placement = {'nodeSelector': {'pool': 'app'}, 'imagePullSecrets': [{'name': 'registry-x'}], 'other': 1}
        config, job = cm.manifests(self.p, 'ns-synth-x', 'img@sha256:' + '0' * 64, LABELS, placement)
        for obj in (config, job):
            self.assertEqual(obj['metadata']['labels']['nightscout.org/run-id'], 'r1')
            self.assertEqual(obj['metadata']['labels']['nightscout.org/lab-actor'], 'cohort-move')
        pod = job['spec']['template']
        self.assertEqual(pod['metadata']['labels']['app.kubernetes.io/component'], 'operator')
        self.assertEqual(pod['metadata']['labels']['nightscout.org/run-id'], 'r1')
        spec = pod['spec']
        self.assertEqual(spec['nodeSelector'], {'pool': 'app'})
        self.assertNotIn('other', spec)
        self.assertEqual(job['spec']['backoffLimit'], 0)
        container = spec['containers'][0]
        self.assertEqual(container['image'], 'img@sha256:' + '0' * 64)
        self.assertEqual({e['name']: e['value'] for e in container['env']}['NS_MOVE_ADMIN_URL'], 'http://admin:1342')
        self.assertFalse(any('PG' in e['name'] or 'postgres' in e['value'] for e in container['env']))
        self.assertEqual(json.loads(config['data']['plan.json'])['tenants'][0]['source'], 'http://cohort-0:1337')
        self.assertIn('/opt/app/deploy/multitenant/move.js', config['data'][cm.RUNNER])


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now

    def sleep(self, s):
        self.now += s


class Collect(unittest.TestCase):
    def test_actor_applies_after_the_offset_and_records_the_result_line(self):
        p = cm.plan('run-1', dict(SPEC, startAfterSeconds=0), 1_800_000_000_000, token=lambda: 'synthetic-root-0123456789')
        calls = []
        result = {'version': 1, 'cohort': p['cohort'], 'enrollAttempts': 2, 'startedAtMs': 1, 'loadStartedAtMs': 2, 'loadEndedAtMs': 3,
                  'load': {'ok': True}, 'tenants': []}

        def call(argv, data=None, read=True, timeout=None):
            calls.append(argv)
            if argv[:2] == ['get', 'job']:
                return json.dumps({'status': {'succeeded': 1, 'startTime': 's', 'completionTime': 'e'}})
            if argv[0] == 'logs':
                return '{"phase":"enroll"}\n' + json.dumps(result) + '\n'
            return ''
        with tempfile.TemporaryDirectory() as d:
            actor = cm.Actor(call, p, 'ns-synth-x', 'img', LABELS, d, clock=FakeClock()).start(started=0)
            actor._thread.join(5)
            record = actor.finish(until=2000)
            self.assertEqual(record['verdict'], 'OBSERVED')
            self.assertEqual(record['jobState'], 'succeeded')
            self.assertEqual(record['result']['enrollAttempts'], 2)
            self.assertEqual(json.loads((Path(d) / 'cohort-move.json').read_text())['result'], result)
        self.assertEqual(calls[0][:3], ['apply', '-f', '-'])

    def test_not_started_or_silent_job_is_unmeasured(self):
        p = cm.plan('run-1', dict(SPEC, startAfterSeconds=10_000), 1_800_000_000_000, token=lambda: 'synthetic-root-0123456789')
        with tempfile.TemporaryDirectory() as d:
            actor = cm.Actor(lambda *a, **k: '', p, 'ns', 'img', LABELS, d, clock=FakeClock()).start(started=0)
            self.assertEqual(actor.finish(until=0)['verdict'], 'UNMEASURED')
        self.assertIsNone(cm.result_line('{"phase":"enroll"}\nnot json\n'))


class Throughput(unittest.TestCase):
    def write(self, d, record, rows=()):
        (Path(d) / 'cohort-move.json').write_text(json.dumps(record))
        (Path(d) / 'probe-latency-rows.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))

    def test_site_days_per_second_from_the_plan(self):
        result = {'version': 1, 'startedAtMs': 100_000, 'loadStartedAtMs': 110_000, 'loadEndedAtMs': 170_000, 'load': {'ok': True},
                  'tenants': [{'tenant': 'a', 'loadOk': True, 'loadAt': 130_000, 'rows': {'entries': 1}},
                              {'tenant': 'b', 'loadOk': True, 'loadAt': 170_000, 'rows': {'entries': 1}}]}
        with tempfile.TemporaryDirectory() as d:
            self.write(d, {'verdict': 'OBSERVED', 'result': result})
            self.assertEqual(cm.throughput(d)['siteDays'], 'UNMEASURED')
            (Path(d) / 'cohort-plan.json').write_text(json.dumps({'tenants': [{'tenant': 'a', 'historyDays': 40}, {'tenant': 'b', 'historyDays': 100}]}))
            out = cm.throughput(d)
        self.assertEqual([(t['historyDays'], t['loadSeconds'], t['siteDaysPerSecond']) for t in out['tenants']], [(40, 20.0, 2.0), (100, 40.0, 2.5)])
        self.assertEqual((out['siteDays'], out['siteDaysPerSecond']), (140, 2.3333))

    def test_figures_and_frames_inside_vs_outside_the_load(self):
        result = {'version': 1, 'cohort': 'c', 'enrollAttempts': 1, 'startedAtMs': 100_000, 'loadStartedAtMs': 110_000, 'loadEndedAtMs': 170_000,
                  'load': {'ok': True},
                  'tenants': [{'tenant': 'b', 'loadOk': True, 'loadAt': 150_000, 'rows': {'entries': 20, 'devicestatus': 20}},
                              {'tenant': 'a', 'loadOk': True, 'loadAt': 130_000, 'rows': {'entries': 10, 'devicestatus': 10}}]}
        rows = [{'acceptedAtMs': 120_000, 'sockets': {'state': 'DELIVERED', 'latencyMs': 900}},
                {'acceptedAtMs': 160_000, 'sockets': {'state': 'LATE', 'latencyMs': 130_000}},
                {'acceptedAtMs': 60_000, 'sockets': {'state': 'DELIVERED', 'latencyMs': 300}},
                {'acceptedAtMs': 200_000, 'sockets': {'state': 'DELIVERED', 'latencyMs': 400}},
                {'acceptedAtMs': 10_000, 'sockets': {'state': 'DELIVERED', 'latencyMs': 99_999}},   # before the steady window
                {'acceptedAtMs': 65_000, 'sockets': {'state': 'MISSING', 'latencyMs': None}}]
        with tempfile.TemporaryDirectory() as d:
            self.write(d, {'verdict': 'OBSERVED', 'result': result}, rows)
            out = cm.throughput(d, {'start': 50, 'end': 300})
        self.assertEqual(out['verdict'], 'OBSERVED')
        self.assertEqual([(t['tenant'], t['loadSeconds']) for t in out['tenants']], [('a', 20.0), ('b', 20.0)])
        self.assertEqual(out['rowsPerDomain'], {'entries': 30, 'devicestatus': 30})
        self.assertEqual(out['loadSeconds'], 60.0)
        self.assertEqual(out['cohortWallSeconds'], 70.0)
        frames = out['servedFrames']
        self.assertEqual(frames['insideLoad'], {'n': 2, 'p95Ms': 130_000, 'p50Ms': 900})
        self.assertEqual(frames['outsideLoad'], {'n': 2, 'p95Ms': 400, 'p50Ms': 300})
        self.assertEqual(out['statusDuringLoad'], {'verdict': 'UNMEASURED', 'reason': 'no status reads during the load'})

    def test_status_during_the_load_is_summarized(self):
        polls = [{'t': 60_000, 'ms': 40, 'code': 200, 'loaded': 0, 'running': 1}, {'t': 120_000, 'ms': 35, 'code': 200, 'loaded': 1, 'running': 1},
                 {'t': 180_000, 'ms': 30_001, 'code': 'TimeoutError'}, {'t': 240_000, 'ms': 50, 'code': 200, 'loaded': 2, 'running': 0}]
        self.assertEqual(cm.status_during_load(polls), {'verdict': 'OBSERVED', 'reads': 4, 'answered': 3, 'failed': {'TimeoutError': 1},
                                                         'p50Ms': 40, 'p95Ms': 50, 'maxMs': 50, 'loadedFirst': 0, 'loadedLast': 2,
                                                         'readsShowingRunning': 2})
        self.assertEqual(cm.status_during_load([])['verdict'], 'UNMEASURED')
        self.assertEqual(cm.status_during_load(None)['verdict'], 'UNMEASURED')

    def test_missing_evidence_is_unmeasured_never_green(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(cm.throughput(d)['verdict'], 'UNMEASURED')
            self.write(d, {'verdict': 'UNMEASURED', 'reason': 'not started before drain'})
            self.assertEqual(cm.throughput(d)['reason'], 'not started before drain')
            self.write(d, {'verdict': 'OBSERVED', 'result': {'version': 1, 'enrollAttempts': 12, 'enroll': {'ok': False}}})
            self.assertEqual(cm.throughput(d)['verdict'], 'UNMEASURED')
            (Path(d) / 'probe-latency-rows.jsonl').unlink()
            self.write(d, {'verdict': 'OBSERVED', 'result': {'version': 1, 'enrollAttempts': 1, 'startedAtMs': 1, 'loadStartedAtMs': 2, 'loadEndedAtMs': 3, 'tenants': []}})
            (Path(d) / 'probe-latency-rows.jsonl').unlink()
            self.assertEqual(cm.throughput(d)['servedFrames']['verdict'], 'UNMEASURED')


if __name__ == '__main__':
    unittest.main()
