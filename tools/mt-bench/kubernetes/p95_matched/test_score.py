"""Offline controls for the matched scorer: synthetic arm results only."""
import copy
import json
from pathlib import Path
import random
import tempfile
import unittest

import score

OPS = ('v1_entries_48h', 'v1_treatments_48h', 'v1_treatments_untyped_field', 'v3_entries_history_p1')
TENANTS = [f'00000000-0000-4000-8000-{i:012d}' for i in range(20)]


def arm_results(scale, seed=1):
    rng = random.Random(seed)
    times = {op: [[rng.uniform(5, 15) * scale for _ in TENANTS] for _ in range(3)] for op in OPS}
    content = {op: {t: {'rows': 3, 'content': f'{op}:{t}', 'order': f'o:{op}:{t}'} for t in TENANTS} for op in OPS}
    http = {'times': times, 'statuses': {op: {'200': 60} for op in OPS}, 'returnedRows': {op: 60 for op in OPS}, 'content': content}
    window = {'times': [[rng.uniform(20, 40) * scale for _ in TENANTS] for _ in range(3)], 'tenants': len(TENANTS),
              'returnedRows': 600, 'content': {t: {'rows': 30, 'content': 'w:' + t} for t in TENANTS}}
    sample = lambda cpu, cyc, t: {'t': t, 'slices': {'0': {'cpuSeconds': cpu, 'acquisitionCount': 0, 'timeCount': cyc,
                                                            'pendingTenants': 0, 'residents': 96}}}
    cpu = {'first': sample(10, 100, 0), 'last': sample(10 + 6 * scale, 100 + 600, 600), 'anchorOffsetMs': 1}
    lock = [{'mode': m, 'client': {'status': 200, 'ms': 300 * scale}, 'holdsMs': [80 * scale], 'open': False, 'pollerExit': 0}
            for m in ('write', 'resend') for _ in range(10)]
    seed_ = {'logicalSha256': 'abc', 'rows': 100, 'collections': {'entries': {'rows': 100, 'storedDocBytes': int(900 * scale)}}}
    return http, window, cpu, lock, seed_


def materialise(root, arm, parts):
    http, window, cpu, lock, seed_ = parts
    folder = root / arm / 'results'
    folder.mkdir(parents=True)
    (root / arm / 'seed.json').write_text(json.dumps(seed_))
    for name, value in (('http.json', http), ('window.json', window), ('evaluator-cpu.json', cpu), ('lock-hold.json', lock),
                        ('settle.json', {'settled': not seed_.get('unsettled')})):
        (folder / name).write_text(json.dumps(value))


class Score(unittest.TestCase):
    def run_pair(self, mutate=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = arm_results(1.0, 1), arm_results(0.5, 2)
            if mutate:
                mutate(a, b)
            materialise(root, 'arm-a', a)
            materialise(root, 'arm-b', b)
            return score.score(root)

    def test_matched_pair_is_measured(self):
        r = self.run_pair()
        self.assertEqual(r['corpus'], 'SAME')
        for op, row in r['reads'].items():
            self.assertEqual(row['verdict'], 'MEASURED', op)
            self.assertLess(row['p95Ratio'], 0.75, op)
            self.assertEqual(row['arm-a']['n'], 60 if op != 'evaluator_window' else 60)
        self.assertEqual(r['evaluator']['verdict'], 'MEASURED')
        self.assertAlmostEqual(r['evaluator']['arm-a']['cpuMsPerCycle'], 10.0)
        self.assertAlmostEqual(r['evaluator']['cpuPerCycleRatio'], 0.5)
        self.assertEqual(r['lockHold']['resendVerdict'], 'MEASURED')
        self.assertEqual(r['lockHold']['writeHoldP95Ratio'], 0.5)

    def test_red_content_difference(self):
        def change(a, b):
            b[0]['content']['v1_entries_48h'][TENANTS[3]]['content'] = 'different'
            b[1]['content'][TENANTS[4]]['content'] = 'different'
        r = self.run_pair(change)
        self.assertEqual(r['reads']['v1_entries_48h']['verdict'], 'CONTENT_DIFFERS')
        self.assertEqual(r['reads']['v1_entries_48h']['contentMismatches'], 1)
        self.assertEqual(r['reads']['evaluator_window']['verdict'], 'CONTENT_DIFFERS')
        self.assertEqual(r['reads']['v1_treatments_48h']['verdict'], 'MEASURED')

    def test_red_non_200_is_unmeasured(self):
        r = self.run_pair(lambda a, b: b[0]['statuses']['v3_entries_history_p1'].update({'401': 1}))
        self.assertEqual(r['reads']['v3_entries_history_p1']['verdict'], 'UNMEASURED')

    def test_red_corpus_mismatch_unmeasures_everything(self):
        r = self.run_pair(lambda a, b: b[4]['collections']['entries'].update(rows=99))
        self.assertEqual(r['corpus'], 'CORPUS_MISMATCH')
        self.assertTrue(all(row['verdict'] == 'UNMEASURED' for row in r['reads'].values()))
        self.assertEqual(r['evaluator']['verdict'], 'UNMEASURED')

    def test_stored_bytes_may_differ(self):
        r = self.run_pair()
        self.assertEqual(r['corpus'], 'SAME')

    def test_red_missing_arm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            materialise(root, 'arm-a', arm_results(1.0))
            r = score.score(root)
            self.assertEqual(r['corpus'], 'UNMEASURED')
            self.assertTrue(all(row['verdict'] == 'UNMEASURED' for row in r['reads'].values()))

    def test_unsettled_arm_qualifies_every_read(self):
        r = self.run_pair(lambda a, b: b[4].update(unsettled=True))
        self.assertTrue(all(row['verdict'] == 'MEASURED_UNSETTLED' for row in r['reads'].values()))
        self.assertEqual(r['evaluator']['verdict'], 'MEASURED_UNSETTLED')

    def test_red_open_lock_span(self):
        def change(a, b):
            b[3][0]['open'] = True
        r = self.run_pair(change)
        self.assertEqual(r['lockHold']['writeVerdict'], 'UNMEASURED')
        self.assertEqual(r['lockHold']['resendVerdict'], 'MEASURED')


if __name__ == '__main__':
    unittest.main()
