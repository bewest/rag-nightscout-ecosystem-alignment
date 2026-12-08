"""Every point's work window covers its own load, and the offline render refuses a point the controller would refuse.
Found live: the paid ladder bm510k (2026-12-04) was refused in the controller 1 s after start with K8S_LOAD_WORK_WINDOW:
its 10k point carried the base's window (5,966 s) under a load of 6,030 s (600 s window + 5,430 s restart segment), and
the workstation render had validated only the first point. Offline.

The ladder cases left with the cut (contract C7(12): one requalification, kind shake-out then the 3k confirm); the kept
3k case is one point with a restart segment, so the multi-point tests left with them."""
import json
from pathlib import Path
import unittest

import case_file
from workloads import profile as workload_profile

HERE = Path(__file__).resolve().parent
CASE = HERE / 'rehearsal-cases' / 'requal-3k-20261206.json'


def inputs_present():
    if not CASE.is_file():
        return False
    case = json.loads(CASE.read_text())
    return Path(case['base']).is_file() and Path(case['pins']['builder']['receipt']).is_file()


def points(m):
    s = m['standard']
    return [s['profile'], *s['caseDefaults'].get('nextPoints', [])]


@unittest.skipUnless(inputs_present(), 'kept paid case inputs absent')
class SinglePointRestart(unittest.TestCase):
    def test_a_single_point_with_a_restart_gets_a_window_that_covers_its_load(self):
        m = case_file.build_manifest(case_file.load(CASE), check_git=False)
        p = m['standard']['profile']
        self.assertEqual(p['workload']['loadSeconds'], 600 + 2370)
        workload_profile.validate(p, require_pins=False)


if __name__ == '__main__':
    unittest.main()
