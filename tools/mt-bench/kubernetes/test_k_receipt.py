"""H8 K receipt: assembled from retained evidence only; a missing source is UNMEASURED, never green."""
import json
from pathlib import Path
import tempfile
import unittest

import k_receipt
import test_k_case as kc


def roster(n):
    return [{'id': '3000%04x-3333-4333-8333-%012x' % (i, i), 'host': 't%d.example.test' % i} for i in range(n)]


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class Receipt(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.case = kc.k_case(self.tmp.name)
        self.runtime = Path(self.tmp.name) / 'runtime'
        self.seen = []

    def judge(self, folder, ids):
        self.seen.append((Path(folder).name, list(ids)))
        return {'verdict': 'PASS', 'components': {'clinical': {'verdict': 'PASS', 'codes': []}}}

    def build(self):
        return k_receipt.build(self.case, self.runtime, roster(1000), evidence_id='ev-1', judge=self.judge)

    def test_without_evidence_every_transition_is_unmeasured_and_signals_have_no_instrument(self):
        r = self.build()
        (point,) = r['points']
        self.assertEqual({v['verdict'] for v in point['transitions'].values()}, {'UNMEASURED'})
        self.assertEqual(point['assessors'], k_receipt.UNMEASURED)
        self.assertEqual({k: v['verdict'] for k, v in point['signals'].items()},
                         {**{name: 'UNMEASURED' for name in k_receipt.SIGNALS}, 'window': 'UNMEASURED',
                          'importThroughput': 'NOT_SELECTED', 'catchupAlarms': 'NOT_SELECTED'})
        self.assertEqual(self.seen, [])

    def evidence(self, packet):
        put(packet / 'catchup-gate.json', {'verdict': 'CAUGHT_UP', 'caughtUpAtMs': 9})
        put(packet / 'load/setup-window.json', {'setupUntilUnixMs': 11})
        put(packet / 'load/viewer-prime.json', {'x': 1})
        put(packet / 'load/window.json', {'loadStartedAt': 100.0, 'loadEndedAt': 700.0})
        put(packet / 'load/drain.json', {'startedAtMs': 700000, 'endAtMs': 850000})

    def test_transitions_sets_identity_and_assessors_restricted_to_the_served_set(self):
        put(self.runtime / 'fresh-copy-receipt.json', {'status': 'LOADED', 'pendingAtMs': 5, 'loadSeconds': 700.5,
                                                       'fixture': {'keySha256': 'a' * 64, 'manifestSha256': 'b' * 64}})
        self.evidence(self.runtime / 'packet')
        r = self.build()
        (point,) = r['points']
        t = point['transitions']
        self.assertEqual((t['restored']['status'], t['caughtUp']['caughtUpAtMs'], t['window']['endSeconds'], t['drainEnd']['endAtMs']),
                         ('LOADED', 9, 700.0, 850000))
        self.assertEqual(len(t['ready']['viewerPrimeSha256']), 64)
        self.assertEqual((r['identity']['fixture']['manifestSha256'], r['identity']['catalogue']), ('b' * 64, kc.LEDGERS))
        self.assertEqual({k: v['count'] for k, v in r['sets'].items()}, {'served': 900, 'follower': 100, 'import': 0})
        (folder, ids), = self.seen
        by_host = sorted(roster(1000), key=lambda row: row['host'])
        self.assertEqual((folder, ids), ('load', [row['id'] for row in by_host[:900]]), 'followers are not assessed')
        self.assertEqual((point['assessors']['verdict'], point['assessors']['servedTenants']), ('PASS', 900))

    def test_points_take_the_restore_from_the_first_point_and_assess_each_point_over_its_served_prefix(self):
        self.case['points'] = [{'servedTenants': 300, 'loadSeconds': 60}]
        put(self.runtime.parent / 'lifecycle-input.json', {'loadPoints': ['active-300', 'active-900']})
        put(self.runtime / 'points/active-300/fresh-copy-receipt.json', {'status': 'LOADED', 'fixture': {'manifestSha256': 'c' * 64}})
        for point in ('active-300', 'active-900'):
            self.evidence(self.runtime / 'points' / point / 'packet')
        r = self.build()
        self.assertEqual([(p['pointId'], p['servedTenants'], p['transitions']['restored']['status'], p['transitions']['caughtUp']['verdict'])
                          for p in r['points']], [('active-300', 300, 'LOADED', 'CAUGHT_UP'), ('active-900', 900, 'LOADED', 'CAUGHT_UP')])
        self.assertEqual(r['identity']['fixture']['manifestSha256'], 'c' * 64)
        self.assertEqual([len(ids) for _, ids in self.seen], [300, 900])

    def test_an_assessor_that_refuses_is_unmeasured_never_a_pass(self):
        (self.runtime / 'packet/load').mkdir(parents=True)
        r = k_receipt.build(self.case, self.runtime, roster(1000), evidence_id='ev-1', judge=lambda *a: 1 / 0)
        self.assertEqual(r['points'][0]['assessors'], {'verdict': 'UNMEASURED', 'code': 'ZeroDivisionError'})


class FakePrometheus:
    calls = []

    def __init__(self, archive):
        FakePrometheus.calls.append(Path(archive).name)

    def query(self, expr, at):
        value = {'blks_read': 40.0, 'blks_hit': 960.0, 'numbackends': 12.0}
        name = next(k for k in value if k in expr)
        return [{'labels': {'datname': 'nightscout_compose_test'}, 'value': value[name]}]

    def close(self):
        pass


def iso(seconds):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


class Signals(unittest.TestCase):
    """Each signal from its one producer file; the red control removes one file and sees only that field UNMEASURED."""
    PRODUCERS = {'roleUsage': '../observer/samples.jsonl', 'blockReads': 'metrics-snapshot.json',
                 'wal': 'wal-lsn.jsonl', 'connectorPolls': 'upstream-counters.jsonl', 'followerLag': 'connector-score.json',
                 'stageSplit': '../observer/podlogs/evaluator-0.evaluator.log'}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.runtime = Path(self.tmp.name) / 'runtime'

    def point(self, load, start=1000.0, end=1600.0, restart=None):
        put(load / 'window.json', {'loadStartedAt': start, 'loadEndedAt': end})
        if restart:
            put(load / 'rolling-restart.json', {'restartStartedAt': restart})
        put(load / 'metrics-snapshot.json', {'verdict': 'OBSERVED', 'file': 'metrics-tsdb.tar', 'sha256': 'c' * 64})
        (load / 'metrics-tsdb.tar').write_bytes(b'tar')
        (load / 'wal-lsn.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in (
            {'at': start - 5, 'lsn': '0/0'}, {'at': start + 5, 'lsn': '0/1000'}, {'at': start + 15, 'error': 'Refused'},
            {'at': end - 5, 'lsn': '1/1000'}, {'at': end + 5, 'lsn': '2/0'})))
        (load / 'upstream-counters.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in (
            {'at': start, 'requests': 10, 'refused': 0, 'served': 5}, {'at': start + 100, 'requests': 310, 'refused': 1, 'served': 905})))
        put(load / 'connector-score.json', {'kind': 'vcpool-connector-score', 'verdict': 'PASS', 'window': {'from': 1},
                                            'live': {'scored': 9, 'stored': {'p95': 300000}}, 'misses': 0, 'late': 0, 'duplicates': 0})
        # Stage split: one accepted write of a traced tenant, its evaluator completion 1.5 s later, its frame 0.4 s later.
        tenant, run = '11111111-1111-4111-8111-111111111111', 'run-1'
        (load / 'runid').write_text(run)
        msg = json.dumps({'event': 'm7-input-accepted', 'run': run, 'tenant': tenant, 'domain': 'entries',
                          'key': int(start * 1000) + 10, 'acceptedAtMs': int(start * 1000) + 100})
        (load / 'k6.log').write_text('time="x" level=info msg=%s source=console\n' % json.dumps(msg))
        logs = self.runtime.parent / 'observer' / 'podlogs'
        logs.mkdir(parents=True, exist_ok=True)
        stage = lambda name, at, **f: '2026-11-29T00:00:00Z CLINICAL_STAGE ' + json.dumps({'stage': name, 'at': at, 'tenant': tenant, **f}) + '\n'
        (logs / 'evaluator-0.evaluator.log').write_text(stage('evaluator.complete', int(start * 1000) + 1600, changed=True))
        (logs / 'realtime-0.realtime.log').write_text(stage('realtime.frame', int(start * 1000) + 500, sent=1, held=1))
        samples = self.runtime.parent / 'observer' / 'samples.jsonl'
        samples.parent.mkdir(parents=True, exist_ok=True)
        with samples.open('a') as out:
            for at in (start + 10, start + 20, end + 50):
                out.write(json.dumps({'at': iso(at), 'podUsage': ['api-a api 100m 200Mi', 'api-b api 300m 100Mi',
                                                                  'postgres-0 postgres 2 1Gi', 'vcpool-0 vcpool 5m 50Mi']}) + '\n')

    def signals(self):
        return k_receipt.signals(self.runtime, local=FakePrometheus)

    def test_every_producer_present_is_observed(self):
        self.point(self.runtime / 'packet/load')
        (s,) = self.signals()
        self.assertEqual({k: v['verdict'] for k, v in s.items() if k not in ('pointId', 'window')},
                         {**{name: 'OBSERVED' for name in k_receipt.SIGNALS}, 'importThroughput': 'NOT_SELECTED', 'catchupAlarms': 'NOT_SELECTED',
                          # round 5: producers this fixture does not hold stay UNMEASURED
                          **{name: 'UNMEASURED' for name in ('isolation', 'restartSegment', 'realtimeCpuPerRead', 'socketEditDelete', 'workloadClasses')},
                          # lane HS: the fake Prometheus answers no role series, there is no probe ledger, and pages by tag are never measured
                          **{name: 'UNMEASURED' for name in ('sliceRows', 'bindingResource', 'pagesByTag', 'probeLatency')}})
        usage = s['roleUsage']
        self.assertEqual(usage['samples'], 2, 'a sample outside the window is not counted')
        self.assertEqual((usage['byContainer']['api']['podsMax'], usage['byContainer']['api']['cpuMillicores']['median']), (2, 400.0))
        self.assertEqual(usage['byContainer']['postgres']['cpuMillicores']['median'], 2000.0)
        self.assertEqual(s['wal']['bytes'], (1 << 32), 'first to last good sample inside the window')
        self.assertEqual(s['blockReads']['byDatabase']['nightscout_compose_test'], {'blksRead': 40.0, 'blksHit': 960.0})
        self.assertEqual(s['connections']['byDatabase']['nightscout_compose_test']['max'], 12.0)
        self.assertEqual((s['connectorPolls']['requests'], s['connectorPolls']['requestsPerSecond']), (300, 3.0))
        self.assertEqual(s['followerLag']['live']['stored']['p95'], 300000)
        stages = s['stageSplit']['stages']
        self.assertEqual(stages['acceptedToEvaluatorOutput']['window']['p95Ms'], 1500)
        self.assertEqual(stages['acceptedToEvaluatorOutput']['windowPerEvaluatorPod']['evaluator-0']['n'], 1)
        self.assertEqual(stages['acceptedToFrameSent']['window']['p50Ms'], 400)
        self.assertEqual(stages['acceptedToEvaluatorOutput']['window']['bands']['2s'], {'within': 1, 'share': 1.0})
        self.assertEqual(stages['acceptedToDeliveredFrame']['verdict'], 'UNMEASURED')   # no M3 rows in this packet

    def test_removing_one_producer_makes_only_its_field_unmeasured(self):
        for field, name in self.PRODUCERS.items():
            with self.subTest(field=field):
                root = Path(self.tmp.name) / field
                self.runtime = root / 'runtime'
                load = self.runtime / 'packet/load'
                self.point(load)
                (root / name.removeprefix('../') if name.startswith('../') else load / name).unlink()
                (s,) = self.signals()
                gone = {field} | ({'connections'} if field == 'blockReads' else set())
                # round 5: producers this fixture never holds, and the reductions of the stage split
                gone |= {'isolation', 'restartSegment', 'realtimeCpuPerRead', 'socketEditDelete', 'workloadClasses'}
                gone |= {'sliceRows', 'bindingResource', 'pagesByTag', 'probeLatency'}   # lane HS, see test_every_producer_present_is_observed
                gone |= {'clinicalTiming', 'evaluatorP95'} if field == 'stageSplit' else set()
                self.assertEqual({k for k, v in s.items() if isinstance(v, dict) and v.get('verdict') == 'UNMEASURED'}, gone)

    def test_each_point_has_its_own_signals_and_the_restart_is_cut_from_the_window(self):
        put(Path(self.tmp.name) / 'lifecycle-input.json', {'loadPoints': ['k1k', 'k3k']})
        self.point(self.runtime / 'points/k1k/packet/load', 1000.0, 1600.0)
        self.point(self.runtime / 'points/k3k/packet/load', 2000.0, 3000.0, restart=2600.0)
        first, last = self.signals()
        self.assertEqual((first['pointId'], last['pointId']), ('k1k', 'k3k'))
        self.assertEqual((last['window']['end'], last['window']['seconds']), (2600.0, 600.0))
        self.assertEqual(first['roleUsage']['samples'], 2)
        self.assertEqual(last['wal']['verdict'], 'UNMEASURED', 'one LSN sample before the cut: no difference')


class SelectedActors(unittest.TestCase):
    """A case that selects the cohort and the alarm subset reads their records; absent records are UNMEASURED."""
    def test_selected_signals(self):
        with tempfile.TemporaryDirectory() as tmp:
            load = Path(tmp)
            sel = frozenset({'cohortMove', 'catchupAlarms'})
            absent = k_receipt.selected_signals(load, sel, None)
            self.assertEqual({k: v['verdict'] for k, v in absent.items()}, {'importThroughput': 'UNMEASURED', 'catchupAlarms': 'UNMEASURED'})
            put(load / 'catchup-alarms.json', {'verdict': 'PASS', 'tenants': 3})
            put(load / 'cohort-move.json', {'verdict': 'OBSERVED', 'result': {'version': 1, 'enrollAttempts': 1, 'startedAtMs': 1,
                'loadStartedAtMs': 2, 'loadEndedAtMs': 3002, 'load': {'ok': True}, 'tenants': [{'tenant': 'a', 'loadOk': True, 'loadAt': 3002, 'rows': {'entries': 5}}]}})
            present = k_receipt.selected_signals(load, sel, {'start': 0, 'end': 10})
            self.assertEqual(present['catchupAlarms']['verdict'], 'PASS')
            self.assertEqual(present['importThroughput']['verdict'], 'OBSERVED')
            self.assertEqual(present['importThroughput']['tenants'][0]['loadSeconds'], 3.0)
            self.assertEqual({k: v['verdict'] for k, v in k_receipt.selected_signals(load, frozenset(), None).items()},
                             {'importThroughput': 'NOT_SELECTED', 'catchupAlarms': 'NOT_SELECTED'})


if __name__ == '__main__':
    unittest.main()
