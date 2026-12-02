"""Paid pools carry a NoSchedule taint that only the run's own pods tolerate (maintainer ruling 4435af51e8, 2026-12-02).
The rendered pods of the paid 3k case all tolerate it; a pod without the toleration is not admitted. Offline."""
import copy
import glob
import json
from pathlib import Path
import tempfile
import unittest

import case_file
import rehearse

HERE = Path(__file__).resolve().parent
CASE = HERE / 'rehearsal-cases' / '3k-paid-round6.json'
PAID = [(case_file.PAID_TAINT_KEY, 'r6p3k', 'NoSchedule')]
PG = [('nominal-pg', 'only', 'NoSchedule')]


def pods(value, found=None):
    found = [] if found is None else found
    if isinstance(value, dict):
        if isinstance(value.get('containers'), list):
            found.append(value)
        for v in value.values():
            pods(v, found)
    elif isinstance(value, list):
        for v in value:
            pods(v, found)
    return found


class Semantics(unittest.TestCase):
    def test_a_pod_without_the_toleration_is_not_admitted(self):
        self.assertFalse(case_file.tolerates({'containers': []}, PAID))
        self.assertFalse(case_file.tolerates({'tolerations': [{'key': 'other', 'operator': 'Exists'}]}, PAID))
        self.assertFalse(case_file.tolerates({'tolerations': [
            {'key': case_file.PAID_TAINT_KEY, 'operator': 'Equal', 'value': 'another-run', 'effect': 'NoSchedule'}]}, PAID))
        self.assertTrue(case_file.tolerates({'tolerations': [
            {'key': case_file.PAID_TAINT_KEY, 'operator': 'Equal', 'value': 'r6p3k', 'effect': 'NoSchedule'}]}, PAID))
        self.assertEqual(case_file.paid_taint('r6p3k'), 'nightscout.org/paid-run=r6p3k:NoSchedule')


@unittest.skipUnless(CASE.is_file() and Path(json.loads(CASE.read_text())['base']).is_file(), 'paid case inputs absent')
class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / 'render'
        rehearse.render(case_file.load(CASE), cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_rendered_pod_tolerates_the_paid_taint_and_a_stripped_pod_does_not(self):
        found = []
        for path in glob.glob(str(self.out / '*' / 'stages' / '*.json')) + [str(self.out / 'controller-render.json')]:
            found += pods(json.loads(Path(path).read_text()))
        self.assertGreater(len(found), 10)
        self.assertEqual([p.get('hostname') or p['containers'][0]['name'] for p in found if not case_file.tolerates(p, PAID)], [])
        stripped = copy.deepcopy(found[0])
        stripped.pop('tolerations', None)
        self.assertFalse(case_file.tolerates(stripped, PAID))

    def test_only_postgres_tolerates_its_own_taint(self):
        found = []
        for path in glob.glob(str(self.out / '*' / 'stages' / '*.json')):
            found += pods(json.loads(Path(path).read_text()))
        names = sorted({p['containers'][0]['name'] for p in found if case_file.tolerates(p, PG)})
        self.assertEqual(names, ['postgres'])


if __name__ == '__main__':
    unittest.main()
