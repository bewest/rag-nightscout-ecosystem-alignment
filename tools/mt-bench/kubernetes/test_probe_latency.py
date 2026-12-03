"""Probe-clock delivered latency: marks seen by followers, and a mark never written is never green."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import probe_latency

RUN = 'probe-run'
A, B = '11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222'


def write(d, writes, frames):
    (d / 'runid').write_text(RUN)
    rows = []
    for tenant, key, started, accepted in writes:
        rows.append(dict(run=RUN, tenant=tenant, domain='probe', key=str(key), startedAtMs=started, outcome='pending'))
        rows.append(dict(run=RUN, tenant=tenant, domain='probe', key=str(key), startedAtMs=started, outcome='accepted',
                         status=200, responseAtMs=accepted))
    (d / 'probe-writes.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    (d / 'viewer-frames.jsonl').write_text(''.join(json.dumps(dict(
        event='viewer-frame', version=2, run=RUN, tenant=t, socket=0, atMs=at, keys={},
        **({'documents': {'probe': [[k, '']]}} if k is not None else {}))) + '\n' for t, k, at in frames))


class ProbeLatency(unittest.TestCase):
    def score(self, writes, frames):
        with TemporaryDirectory() as tmp:
            write(Path(tmp), writes, frames)
            return probe_latency.score(tmp)

    def test_latency_is_first_sighting_minus_acceptance_with_bands(self):
        r = self.score([(A, 1, 1000, 1020), (B, 2, 2000, 2010)],
                       [(A, None, 500), (A, 1, 1900), (A, 1, 1800), (B, 2, 18010), (A, None, 200000)])
        self.assertEqual((r['verdict'], r['counts']['DELIVERED'], r['p95Ms']), ('PASS', 2, 16000))
        self.assertEqual({k: v['within'] for k, v in r['bands'].items()}, {'500ms': 0, '1s': 1, '2s': 1, '5s': 1, '15s': 1, '30s': 2})
        # p50 and p99 beside p95, and the sample size behind them (F29)
        self.assertEqual((r['n'], r['p50Ms'], r['p99Ms']), (2, 780, 16000))

    def test_tags_split_the_marks_and_a_tag_without_a_delivered_mark_is_unmeasured(self):
        with TemporaryDirectory() as tmp:
            write(Path(tmp), [(A, 1, 1000, 1020), (B, 2, 2000, 2010)], [(A, 1, 1500), (B, 2, 2300)])
            r = probe_latency.score(tmp, tags={A: 'deep', B: 'shallow', 'ffffffff-0000-4000-8000-000000000000': 'deep'})
        by_tag = r['transports']['sockets']['byTag']
        self.assertEqual((by_tag['deep']['n'], by_tag['shallow']['n']), (1, 1))
        self.assertEqual(by_tag['deep']['bands']['500ms']['within'], 1)
        with TemporaryDirectory() as tmp:
            write(Path(tmp), [(B, 2, 2000, 2010)], [(B, 2, 2300)])
            r = probe_latency.score(tmp, tags={A: 'deep', B: 'shallow'})
        self.assertEqual(r['transports']['sockets']['byTag']['deep']['verdict'], 'UNMEASURED')

    def test_late_mark_in_the_restart_segment_is_t4_and_one_in_the_steady_window_fails(self):
        # Segment [100 s, 1000 s); window.json times are seconds. C5(2): T4 never fails; a miss outside the segment does.
        def run(accepted_ms, recovered=None):
            with TemporaryDirectory() as tmp:
                d = Path(tmp)
                write(d, [(A, 1, accepted_ms, accepted_ms + 20)], [(A, 1, accepted_ms + 130000), (A, None, 2_000_000)])
                (d / 'rolling-restart.json').write_text(json.dumps({'restartStartedAt': 100, 'segmentSeconds': 900}))
                (d / 'window.json').write_text(json.dumps({'loadEndedAt': 1000}))
                return probe_latency.score(d, recovered_ms=recovered)
        inside = run(300_000, recovered=200_000)
        self.assertEqual((inside['verdict'], inside['counts']['T4_LATE'], inside['counts']['LATE']), ('PASS', 1, 0))
        self.assertEqual((inside['t4']['late'], inside['t4']['afterRecovery']['late'], inside['t4']['duringRecovery']['late']), (1, 1, 0))
        self.assertEqual(run(150_000, recovered=200_000)['t4']['duringRecovery']['late'], 1)
        self.assertEqual(run(300_000)['t4']['recovery'], 'UNMEASURED')
        # red check: before the segment and after it the same lateness fails
        for at in (50_000, 1_000_000):
            self.assertEqual((run(at)['verdict'], run(at)['counts']['LATE']), ('FAIL', 1))

    def test_red_control_a_mark_never_written_is_never_green(self):
        # The probe recorded an acceptance for a mark no follower ever receives (never written).
        missing = self.score([(A, 1, 1000, 1020), (A, 99, 1000, 1020)], [(A, 1, 1500), (A, None, 200000)])
        self.assertEqual((missing['verdict'], missing['counts']['MISSING']), ('FAIL', 1))
        censored = self.score([(A, 1, 1000, 1020), (A, 99, 1000, 1020)], [(A, 1, 1500)])
        self.assertEqual((censored['verdict'], censored['counts']['CENSORED']), ('UNMEASURED', 1))
        self.assertEqual(self.score([], [(A, None, 1)])['verdict'], 'UNMEASURED')
        late = self.score([(A, 1, 1000, 1020)], [(A, 1, 130000)])
        self.assertEqual(late['verdict'], 'FAIL')

    def test_the_probe_drain_end_extends_observation(self):
        with TemporaryDirectory() as tmp:
            write(Path(tmp), [(A, 1, 1000, 1020), (A, 99, 1000, 1020)], [(A, 1, 1500)])
            (Path(tmp) / 'probe.json').write_text(json.dumps({'viewerDrainEndMs': 200000}))
            r = probe_latency.score(tmp)
        self.assertEqual((r['verdict'], r['counts']['MISSING']), ('FAIL', 1))

    def test_the_http_follower_is_judged_on_its_own(self):
        def run(http_rows):
            with TemporaryDirectory() as tmp:
                d = Path(tmp)
                write(d, [(A, 1, 1000, 1020), (B, 2, 2000, 2010)], [(A, 1, 1500), (B, 2, 2600)])
                (d / 'probe.json').write_text(json.dumps({'viewerDrainEndMs': 200000, 'args': {'httpFollowerEveryMs': 1000}}))
                if http_rows is not None:
                    (d / 'http-reads.jsonl').write_text(''.join(json.dumps(dict(
                        event='http-read', version=1, run=RUN, tenant=t, atMs=at, documents={'probe': [[k, '']]})) + '\n'
                        for t, k, at in http_rows))
                return probe_latency.score(tmp)
        both = run([(A, 1, 2100), (B, 2, 3010)])
        self.assertEqual((both['verdict'], both['transports']['http']['p95Ms'], both['transports']['sockets']['p95Ms']),
                         ('PASS', 1080, 590))
        # Red: the HTTP reader never saw mark 2 (sockets did).
        one = run([(A, 1, 2100)])
        self.assertEqual((one['verdict'], one['transports']['http']['counts']['MISSING']), ('FAIL', 1))
        self.assertEqual(run(None)['transports']['http']['counts']['MISSING'], 2)

    def test_realtime_slices_are_reported_and_an_unobserved_slice_is_unmeasured(self):
        def run(owner_of_b):
            with TemporaryDirectory() as tmp:
                d = Path(tmp)
                write(d, [(A, 1, 1000, 1020), (B, 2, 2000, 2010)], [(A, 1, 1500), (B, 2, 2600), (A, None, 200000), (B, None, 200000)])
                (d / 'viewer-owners.json').write_text(json.dumps({'rule': 'sha256-range-v1', 'members': 2,
                                                                  'byTenant': {A: 0, B: owner_of_b}}))
                return probe_latency.score(tmp)
        two = run(1)
        self.assertEqual(two['verdict'], 'PASS')
        self.assertEqual({o: r['DELIVERED'] for o, r in two['transports']['sockets']['byRealtimeSlice'].items()}, {0: 1, 1: 1})
        # Red: both marked tenants live on slice 0; slice 1 has no follower of any mark.
        self.assertEqual(run(0)['verdict'], 'UNMEASURED')

    def test_a_frame_before_the_request_cannot_carry_the_write(self):
        r = self.score([(A, 1, 1000, 1020)], [(A, 1, 900), (A, None, 200000)])
        self.assertEqual(r['counts']['MISSING'], 1)


if __name__ == '__main__':
    unittest.main()
