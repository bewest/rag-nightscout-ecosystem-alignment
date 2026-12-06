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
                                                       'catalogue': {'entries': 'c' * 64},
                                                       'fixture': {'keySha256': 'a' * 64, 'manifestSha256': 'b' * 64}})
        self.evidence(self.runtime / 'packet')
        r = self.build()
        (point,) = r['points']
        t = point['transitions']
        self.assertEqual((t['restored']['status'], t['caughtUp']['caughtUpAtMs'], t['window']['endSeconds'], t['drainEnd']['endAtMs']),
                         ('LOADED', 9, 700.0, 850000))
        self.assertEqual(len(t['ready']['viewerPrimeSha256']), 64)
        # The fixture's catalogue (its builder receipt) and the database's (the restore receipt): facts, not compared.
        self.assertEqual((r['identity']['fixture']['manifestSha256'], r['identity']['catalogue']),
                         ('b' * 64, {'fixture': kc.LEDGERS, 'database': {'entries': 'c' * 64}}))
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


class StoreOutageSignal(unittest.TestCase):
    """The controller's store outage (campaign.py) in the run receipt: a reported signal, read from the collected status
    row (whole) or else the packet file (up to the seal); never a gate."""

    def test_status_row_first_then_packet_then_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            attempt = Path(t) / 'ladder' / 'attempt-1'
            self.assertIsNone(k_receipt.store_outage(attempt))
            window = {'startedAt': 10.0, 'endedAt': 250.0, 'operationsRetried': 7, 'operations': {'sync': 4, 'put': 3}}
            put(attempt / 'files' / 'campaign-store-outage.json', {'use': 'signal', 'windows': [dict(window, operationsRetried=4)]})
            self.assertEqual(k_receipt.store_outage(attempt)['source'], 'packet')
            put(attempt.parent / 'status.json', {'attempts': [{'attempt': 1, 'storeOutage': {'use': 'signal', 'windows': [window]}}]})
            got = k_receipt.store_outage(attempt)
            self.assertEqual((got['source'], got['windows'][0]['operationsRetried']), ('status.json', 7))
            text = k_receipt.lines({'verdict': 'PASS', 'case': 'c', 'points': [], 'storeOutage': got})
            self.assertEqual(text[1], "  signal storeOutage 10.0 -> 250.0, 7 operations retried {'sync': 4, 'put': 3}")


class RunVerdict(unittest.TestCase):
    """k_receipt.c5 / collected: the C5(1) gate lines of a collected run from the offline sources (offline-v1)."""
    DRAIN_END = 1796171260632   # 2026-12-02T00:27:40.632Z

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.attempt = Path(self.tmp.name) / 'attempt-1'
        self.files = self.attempt / 'files'
        self.load = self.files / 'runtime/packet/load'
        stage = lambda n, ms: {'verdict': 'OBSERVED', 'window': {'n': n, 'maxMs': ms, 'unmatched': 0, 'censored': 0},
                               'segment': {'n': n, 'maxMs': ms, 'unmatched': 0, 'censored': 0}}
        self.signal = {'stageSplit': {'stages': {'acceptedToEvaluatorOutput': stage(75, 1879),
                                                 'acceptedToDeliveredFrame': stage(949, 81388)}},
                       'catchupAlarms': {'verdict': 'PASS', 'tenants': 20, 'handedOff': 20, 'late': 0, 'missing': 0},
                       'isolation': {'verdict': 'OBSERVED', 'accessVerdict': 'PASS', 'crossTenantChecks': 2, 'unmeasuredCases': 0}}
        # The in-run outcome gate under offline-v1: no output, frame or access events.
        put(self.load / 'outcome-gate.json', {'verdict': 'UNMEASURED', 'components': {
            'storedWrites': {'verdict': 'PASS', 'accepted': 3086, 'stored': 3086, 'notStored': 0, 'codes': []},
            'clinical': {'verdict': 'UNMEASURED', 'codes': ['CLINICAL_TIMING_UNMEASURED']},
            'isolation': {'verdict': 'UNMEASURED', 'codes': ['ISOLATION_UNWITNESSED']},
            'datastore': {'verdict': 'PASS', 'codes': []}}})
        put(self.load / 'result.json', {'verdict': 'OBSERVED',
            'writeOutcomes': {'verdict': 'PASS', 'failures': [], 'unknowns': [], 'documentCounts': {'durable': {'COVERED': 3145}},
                              'ordinaryRequests': {'reported': {'uncertain': 0}}},
            'probeDelivered': {'verdict': 'PASS', 'counts': {'DELIVERED': 320}, 'maxMs': 66315}})
        put(self.load / 'drain.json', {'startedAtMs': self.DRAIN_END - 150000, 'endAtMs': self.DRAIN_END})
        self.evaluator_log()

    def evaluator_log(self, *lines):
        logs = self.files / 'observer/podlogs'
        put(logs / 'followers.json', [{'container': 'evaluator', 'file': 'evaluator-0.evaluator.log', 'truncatedAtCap': False}])
        (logs / 'evaluator-0.evaluator.log').write_text('2026-12-01T23:52:00.158858673Z Internal listener\n' + ''.join(l + '\n' for l in lines))

    def gates(self):
        result = k_receipt.c5(self.files, self.load, self.signal, {})
        return result['verdict'], {name: gate['verdict'] for name, gate in result['gates'].items()}

    def test_offline_sources_measure_what_the_in_run_gate_left_unmeasured(self):
        self.assertEqual(self.gates(), ('PASS', {name: 'PASS' for name in k_receipt.GATES}))

    def test_output_scope_counts_only_writes_that_owe_an_output(self):
        doc = json.loads((self.load / 'result.json').read_text())
        doc['writeOutcomes']['documentCounts'] = {'durable': {'COVERED': 3135, 'UNMEASURED': 10}}
        put(self.load / 'result.json', doc)
        self.assertEqual(self.gates()[1]['clinicalOutputScope'], 'PASS')   # refused writes that stored nothing owe none
        doc['writeOutcomes'].update(verdict='UNMEASURED', unknowns=['durable-coverage-unmeasured'])
        put(self.load / 'result.json', doc)
        self.assertEqual(self.gates()[1]['clinicalOutputScope'], 'UNMEASURED')   # an accepted write left UNMEASURED still is

    def test_a_missing_source_stays_unmeasured(self):
        del self.signal['stageSplit']
        (self.load / 'drain.json').unlink()
        self.signal['isolation'] = k_receipt.unmeasured('no packet/access.json')
        verdict, gates = self.gates()
        self.assertEqual((verdict, gates['clinicalDeadline'], gates['isolation'], gates['failedCompletions']),
                         ('UNMEASURED', 'UNMEASURED', 'UNMEASURED', 'UNMEASURED'))

    def test_a_late_output_or_a_ledger_finding_fails_its_own_gate(self):
        self.signal['stageSplit']['stages']['acceptedToEvaluatorOutput']['window']['maxMs'] = 120000
        doc = json.loads((self.load / 'result.json').read_text())
        doc['writeOutcomes'].update(verdict='FAIL', failures=['acknowledged-document-absent'])
        put(self.load / 'result.json', doc)
        verdict, gates = self.gates()
        self.assertEqual((verdict, gates['acceptedStored'], gates['clinicalDeadline'], gates['clinicalOutputScope']),
                         ('FAIL', 'FAIL', 'FAIL', 'PASS'))

    def test_a_late_input_in_the_restart_segment_is_reported_and_one_in_the_steady_window_fails(self):
        # C5(2): the planned restart segment is T4. Red check: the same lateness in the steady window FAILs (test above).
        for stage in ('acceptedToEvaluatorOutput', 'acceptedToDeliveredFrame'):
            self.signal['stageSplit']['stages'][stage]['segment']['maxMs'] = 293900
        self.signal['catchupAlarms'] = {'verdict': 'FAIL', 'tenants': 20, 'handedOff': 20, 'late': 3, 'missing': 0}
        result = k_receipt.c5(self.files, self.load, self.signal, {})
        self.assertEqual(result['gates']['clinicalDeadline']['verdict'], 'PASS')
        paths = result['gates']['clinicalDeadline']['paths']
        self.assertTrue(paths['deliveredFrame']['t4SegmentLate'])
        self.assertEqual(paths['deliveredFrame']['segment']['maxMs'], 293900)
        self.assertEqual(paths['catchupAlarms']['late'], 3)
        # a catch-up alarm never handed off by drain end fails
        self.signal['catchupAlarms'] = {'verdict': 'FAIL', 'tenants': 20, 'handedOff': 19, 'late': 0, 'missing': 1}
        self.assertEqual(self.gates()[1]['clinicalDeadline'], 'FAIL')

    def test_an_input_never_matched_in_the_segment_stays_unmeasured(self):
        self.signal['stageSplit']['stages']['acceptedToDeliveredFrame']['segment']['unmatched'] = 1
        self.assertEqual(self.gates()[1]['clinicalDeadline'], 'UNMEASURED')

    def test_recovered_ms_is_the_later_of_the_restart_end_and_every_pod_primed(self):
        sig = {'realtimeCpuPerRead': {'priming': {'byPod': {'a': {'verdict': 'OBSERVED', 'processStart': 100, 'recoverySeconds': 50},
                                                              'b': {'verdict': 'OBSERVED', 'processStart': 200, 'recoverySeconds': 30}}}},
               'restartSegment': {'restartEndedAt': 220}}
        self.assertEqual(k_receipt.recovered_ms(sig), 230000)
        sig['restartSegment']['restartEndedAt'] = 300
        self.assertEqual(k_receipt.recovered_ms(sig), 300000)
        sig['realtimeCpuPerRead']['priming']['byPod']['b']['verdict'] = 'UNMEASURED'
        self.assertIsNone(k_receipt.recovered_ms(sig))

    def failure(self, code, at):
        return '%s evaluator tenant t entered failure: code=%s attempt=1 retry_ms=1' % (at, code)

    # The restart cut is 2026-12-02T00:10:00Z; the load window brackets it.
    CUT = 1796170200

    def with_restart(self):
        put(self.load / 'window.json', {'loadStartedAt': self.CUT - 600, 'loadEndedAt': self.CUT + 600})
        put(self.load / 'rolling-restart.json', {'restartStartedAt': self.CUT})

    def failed(self, *lines):
        self.with_restart()
        self.evaluator_log(*lines)
        return self.gates()[1]['failedCompletions'], k_receipt.c5(self.files, self.load, self.signal, {})['gates']['failedCompletions']

    STEADY, SEGMENT, TEARDOWN = '2026-12-02T00:05:00.1Z', '2026-12-02T00:12:00.1Z', '2026-12-02T00:28:59.8Z'

    def test_a_typed_code_in_the_steady_window_is_reported(self):
        # a warm tenant meeting its own import lock (R6-CANDIDATE-KIND-B): recovered, output on time
        verdict, gate = self.failed(self.failure('EVALUATOR_WINDOW_REFUSED', self.STEADY),
                                    self.failure('TENANT_WARMING', self.STEADY))
        self.assertEqual((verdict, gate['failing'], gate['byWindow']['steady']),
                         ('PASS', {}, {'EVALUATOR_WINDOW_REFUSED': 1, 'TENANT_WARMING': 1}))

    def test_an_authority_or_scope_code_in_the_steady_window_fails(self):
        verdict, gate = self.failed(self.failure('LIFECYCLE_WINDOW_TENANT_AUTHORITY_REFUSED', self.STEADY))
        self.assertEqual((verdict, gate['failing']), ('FAIL', {'LIFECYCLE_WINDOW_TENANT_AUTHORITY_REFUSED': 1}))

    def test_a_typed_code_in_a_restart_segment_is_reported(self):
        verdict, gate = self.failed(self.failure('EVALUATOR_WINDOW_REFUSED', self.SEGMENT),
                                    self.failure('EVALUATOR_ACTIVITY_RETRY', self.SEGMENT))
        self.assertEqual((verdict, gate['byWindow']['t4']), ('PASS', {'EVALUATOR_WINDOW_REFUSED': 1, 'EVALUATOR_ACTIVITY_RETRY': 1}))

    def test_an_authority_or_scope_code_in_a_segment_fails(self):
        verdict, gate = self.failed(self.failure('LIFECYCLE_WINDOW_SCOPE_INVALID', self.SEGMENT))
        self.assertEqual((verdict, gate['failing']), ('FAIL', {'LIFECYCLE_WINDOW_SCOPE_INVALID': 1}))

    def test_an_untyped_code_fails_in_either_window_and_one_after_the_drain_end_does_not(self):
        self.assertEqual(self.failed(self.failure('OTHER', self.STEADY))[0], 'FAIL')
        self.assertEqual(self.failed(self.failure('OTHER', self.SEGMENT))[0], 'FAIL')
        verdict, gate = self.failed(self.failure('OTHER', self.TEARDOWN))
        self.assertEqual((verdict, gate['afterDrainEnd']), ('PASS', 1))

    def test_a_line_before_load_start_follows_the_t4_rule_and_is_labelled(self):
        early = '2026-12-01T23:55:00.1Z'
        verdict, gate = self.failed(self.failure('EVALUATOR_WINDOW_REFUSED', early))
        self.assertEqual((verdict, gate['byWindow']['beforeLoad']), ('PASS', {'EVALUATOR_WINDOW_REFUSED': 1}))
        verdict, gate = self.failed(self.failure('LIFECYCLE_WINDOW_ROLE_UNSAFE', early))
        self.assertEqual((verdict, gate['failing']), ('FAIL', {'LIFECYCLE_WINDOW_ROLE_UNSAFE': 1}))

    def test_without_a_restart_every_line_is_steady(self):
        self.evaluator_log(self.failure('OTHER', self.SEGMENT))
        self.assertEqual(self.gates()[1]['failedCompletions'], 'FAIL')

    def test_collected_reports_a_failed_scheduled_job_as_a_signal_and_checks_the_seal(self):
        put(self.load / 'after.json', {'scheduledJobs': {'seal-1-x': {'job': 'devicestatus-seal-1', 'workload': 'CronJob/devicestatus-seal',
                                                                       'uid': 'u1', 'phase': 'Failed'}}})
        exits = self.files / 'observer/exits'
        put(exits / 'exits.json', [{'podUid': 'u1', 'logFile': 'seal.final.log', 'terminated': {'exitCode': 1, 'reason': 'Error'}}])
        (exits / 'seal.final.log').write_text('2026-12-02T00:17:02.925991485Z Device-status sealing failed 42501\n')
        listed = [p for p in self.files.rglob('*') if p.is_file()]
        put(self.attempt / 'SEAL.json', {'status': 'scored', 'files': {
            str(p.relative_to(self.files)): {'bytes': p.stat().st_size, 'sha256': k_receipt.sha256(p)} for p in listed}})
        receipt = k_receipt.collected(self.attempt, {'name': 'c'}, local=k_receipt.no_prometheus)
        (point,) = receipt['points']
        self.assertEqual(point['scheduledJobs']['failed'], [{'job': 'devicestatus-seal-1', 'workload': 'CronJob/devicestatus-seal',
                         'exitCode': 1, 'reason': 'Error', 'finishedAt': None, 'logTail': 'Device-status sealing failed 42501'}])
        self.assertNotIn('scheduledJob', point['c5']['gates'])
        self.assertTrue((self.attempt / 'k-receipt.json').is_file())
        self.assertIn('  signal scheduledJob FAILED devicestatus-seal-1 exit 1 Error: Device-status sealing failed 42501',
                      k_receipt.lines(receipt))
        (self.load / 'drain.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'SEAL_MISMATCH'):
            k_receipt.collected(self.attempt, {'name': 'c'}, local=k_receipt.no_prometheus)


class MissingFromSeal(unittest.TestCase):
    """SOAK s6 (maintainer, 2026-12-06): a file collect left out because it failed its seal is absent and named; the
    receipt is built from the rest, and every other sealed file is still checked."""
    def test_regression_a_file_named_missing_from_seal_is_skipped_and_reported(self):
        with tempfile.TemporaryDirectory() as d:
            attempt = Path(d) / 'one' / 'attempt-1'
            files = attempt / 'files'
            put(files / 'runtime/packet/load/kept.json', {'x': 1})
            put(files / 'runtime/packet/load/statements.jsonl', {'y': 2})
            listed = [p for p in files.rglob('*') if p.is_file()]
            put(attempt / 'SEAL.json', {'status': 'UNMEASURED', 'files': {
                str(p.relative_to(files)): {'bytes': p.stat().st_size, 'sha256': k_receipt.sha256(p)} for p in listed}})
            (files / 'runtime/packet/load/statements.jsonl').unlink()
            with self.assertRaisesRegex(ValueError, 'SEAL_MISMATCH:runtime/packet/load/statements.jsonl'):
                k_receipt.verify_seal(attempt)      # not named: still a mismatch
            put(Path(d) / 'one' / 'attempt-1.seal-check.json', {'verified': False, 'code': 'PACKET_FILE_ALTERED',
                                                                'missingFromSeal': ['runtime/packet/load/statements.jsonl']})
            seal = k_receipt.verify_seal(attempt)
            self.assertEqual(seal['missingFromSeal'], ['runtime/packet/load/statements.jsonl'])
            self.assertIn('  signal missingFromSeal runtime/packet/load/statements.jsonl: failed its seal at collect, not kept; '
                          'signals reading it are UNMEASURED', k_receipt.lines({'verdict': 'UNMEASURED', 'points': [], 'seal': seal}))
            (files / 'runtime/packet/load/kept.json').write_text('{"x": 2}')
            with self.assertRaisesRegex(ValueError, 'SEAL_MISMATCH:runtime/packet/load/kept.json'):
                k_receipt.verify_seal(attempt)      # every other file is still checked


class DeliveredFrameClockBound(unittest.TestCase):
    """LATE-FRAME (2026-12-04): the receipt re-joins the delivered rows with the run's measured clock bound."""
    def test_the_receipt_join_allows_the_measured_bound_and_without_one_reads_the_in_run_rows(self):
        import stage_split
        with tempfile.TemporaryDirectory() as d:
            load, podlogs = Path(d) / 'load', Path(d) / 'podlogs'
            podlogs.mkdir()
            tenant, at, request = 'tenant-a', 1000000000, 45
            msg = json.dumps({'event': 'm7-input-accepted', 'run': 'r1', 'tenant': tenant, 'domain': 'entries', 'key': 990000,
                              'requestToAcceptanceMs': request, 'acceptedAtMs': at})
            load.mkdir()
            (load / 'k6.log').write_text('level=info msg=%s source=console\n' % json.dumps(msg))
            (load / 'runid').write_text('r1\n')
            put(load / 'window.json', {'loadStartedAt': at / 1000 - 60, 'loadEndedAt': at / 1000 + 3600})
            frames = [(at - request - 16, True), (at + 1230820, False)]   # a delta 16 ms before the request start, then a full frame
            (load / 'viewer-frames.jsonl').write_text(''.join(json.dumps(
                {'event': 'viewer-frame', 'version': 2, 'run': 'r1', 'tenant': tenant, 'socket': 0, 'atMs': t, 'delta': delta,
                 'keys': {'entries': [990000], 'devicestatus': [], 'treatments': []}}) + '\n' for t, delta in frames))
            (load / 'm3-latency-rows.jsonl').write_text(json.dumps(
                {'tenant': tenant, 'domain': 'entries', 'keyMs': 990000, 'acceptedAtMs': at, 'frameAtMs': at + 1230820,
                 'lagMs': 1230820}) + '\n')
            today = stage_split.from_load(load, podlogs)['stages']['acceptedToDeliveredFrame']
            self.assertEqual(k_receipt.stage_gate(today)['verdict'], 'FAIL')
            bounded = stage_split.from_load(load, podlogs, clock_bound_ms=689)
            self.assertEqual(bounded['deliveredClockBoundMs'], 689)
            gate = k_receipt.stage_gate(bounded['stages']['acceptedToDeliveredFrame'])
            self.assertEqual((gate['verdict'], gate['window']['maxMs']), ('PASS', -61))


if __name__ == '__main__':
    unittest.main()
