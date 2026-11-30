"""Per-statement figures cover the load window only."""
import unittest

import statement_window as sw


def sample(at, calls, hit, reset='r'):
    return {'at': at, 'info': {'stats_reset': reset},
            'rows': [{'queryid': '1', 'role': 'ev', 'db': 'd', 'toplevel': True, 'query': 'SELECT min(work_due_at)',
                      'calls': calls, 'hit': hit, 'read': 0, 'execMs': calls * 0.1}]}


class StatementWindow(unittest.TestCase):
    def test_the_collection_phase_is_outside_the_window(self):
        series = [sample(0, 0, 0), sample(100, 1000, 25000), sample(200, 1100, 1025000)]   # 200: a held snapshot
        r = sw.window(series, 0, 100)
        self.assertEqual((r['verdict'], r['statements'][0]['pagesPerCall']), ('MEASURED', 25.0))
        self.assertEqual(sw.window(series, 10, 300)['verdict'], 'UNMEASURED')
        self.assertEqual(sw.window([sample(0, 0, 0), sample(100, 5, 5, reset='s')], 0, 100)['code'],
                         'STATEMENT_STATS_RESET_IN_WINDOW')


if __name__ == '__main__':
    unittest.main()
