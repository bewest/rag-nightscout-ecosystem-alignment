"""Offline checks of prepare.py's node allocatable (no cluster): Kubernetes quantities are parsed exactly."""
import unittest

import prepare

NODES = {'items': [
    {'metadata': {'name': prepare.BIG}, 'status': {'allocatable': {'cpu': '3890m', 'memory': '6568224Ki'}}},
    {'metadata': {'name': prepare.SMALL}, 'status': {'allocatable': {'cpu': '1900m', 'memory': '3074892Ki'}}},
    {'metadata': {'name': 'other'}, 'status': {'allocatable': {'cpu': '1', 'memory': '1Gi'}}}]}


class Allocatable(unittest.TestCase):
    def test_constants_are_the_exact_ki_quantities(self):
        self.assertEqual(prepare.ALLOCATABLE[prepare.BIG], dict(millicpus=3890, memoryBytes=6568224 * 1024))
        self.assertEqual(prepare.ALLOCATABLE[prepare.SMALL], dict(millicpus=1900, memoryBytes=3074892 * 1024))

    def test_larger_node_is_not_six_point_four_gib(self):
        gib = prepare.ALLOCATABLE[prepare.BIG]['memoryBytes'] / 2**30
        self.assertAlmostEqual(gib, 6.26, places=2)
        self.assertLess(prepare.ALLOCATABLE[prepare.BIG]['memoryBytes'], 6.4 * 2**30 - 140e6)

    def test_read_of_nodes_matches_the_constants(self):
        self.assertEqual(prepare.allocatable_from_nodes(NODES, (prepare.BIG, prepare.SMALL)), prepare.ALLOCATABLE)

    def test_other_suffixes_are_exact(self):
        got = prepare.allocatable_from({'n': dict(cpu='2', memory='3Gi')})
        self.assertEqual(got['n'], dict(millicpus=2000, memoryBytes=3 * 2**30))
        self.assertEqual(prepare.allocatable_from({'n': dict(cpu='500m', memory='1500M')})['n']['memoryBytes'], 1_500_000_000)

    def test_a_node_missing_from_the_read_stops(self):
        with self.assertRaises(SystemExit):
            prepare.allocatable_from_nodes({'items': NODES['items'][:1]}, (prepare.BIG, prepare.SMALL))


if __name__ == '__main__':
    unittest.main()
