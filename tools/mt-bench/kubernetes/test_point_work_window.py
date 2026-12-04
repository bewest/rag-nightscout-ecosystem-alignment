"""Every point's work window covers its own load, and the offline render refuses a point the controller would refuse.
Found live: the paid ladder bm510k (2026-12-04) was refused in the controller 1 s after start with K8S_LOAD_WORK_WINDOW:
its 10k point carried the base's window (5,966 s) under a load of 6,030 s (600 s window + 5,430 s restart segment), and
the workstation render had validated only the first point. Offline."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import case_file
import rehearse
from workloads import profile as workload_profile

HERE = Path(__file__).resolve().parent
CASE = HERE / 'rehearsal-cases' / 'benchmark-5k-10k.json'


def inputs_present():
    if not CASE.is_file():
        return False
    case = json.loads(CASE.read_text())
    return Path(case['base']).is_file() and Path(case['pins']['builder']['receipt']).is_file()


def points(m):
    s = m['standard']
    return [s['profile'], *s['caseDefaults'].get('nextPoints', [])]


@unittest.skipUnless(inputs_present(), 'ladder case inputs absent')
class LadderCase(unittest.TestCase):
    def test_every_point_of_the_ladder_case_passes_the_controllers_profile_validation(self):
        m = case_file.build_manifest(case_file.load(CASE), check_git=False)
        rows = points(m)
        self.assertEqual([p['workload']['pointId'] for p in rows], ['active-4500', 'active-8990'])
        for p in rows:
            with self.subTest(point=p['workload']['pointId']):
                workload_profile.validate(p, require_pins=False)
        self.assertEqual(rows[-1]['workload']['loadSeconds'], 600 + 5430)

    def test_the_render_refuses_a_later_point_whose_window_does_not_cover_its_load(self):
        build = case_file.build_manifest

        def short(case, **kwargs):
            m = build(case, **kwargs)
            last = m['standard']['caseDefaults']['nextPoints'][-1]
            last['phases']['workSeconds'] = last['workload']['loadSeconds']   # shorter than setup + load + drain
            return m

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(case_file, 'build_manifest', short):
            with self.assertRaisesRegex(Exception, 'K8S_LOAD_WORK_WINDOW'):
                rehearse.render(case_file.load(CASE), Path(tmp) / 'render')


DAY2 = HERE / 'rehearsal-cases' / 'benchmark-10k-day2-restart.json'


@unittest.skipUnless(inputs_present() and DAY2.is_file(), 'day-2 case inputs absent')
class SinglePointRestart(unittest.TestCase):
    def test_a_single_point_with_a_restart_gets_a_window_that_covers_its_load(self):
        m = case_file.build_manifest(case_file.load(DAY2), check_git=False)
        p = m['standard']['profile']
        self.assertEqual(p['workload']['loadSeconds'], 600 + 5430)
        workload_profile.validate(p, require_pins=False)


if __name__ == '__main__':
    unittest.main()
