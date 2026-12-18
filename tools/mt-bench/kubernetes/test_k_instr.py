"""X2-K5-instr: the round-5 K receipt signals, over synthetic retained files (signals only)."""
import json
import tempfile
import unittest
from pathlib import Path

import adapter as k
import k_instr
import statement_sampler


def stmt(at, calls, hit, read=0, reset='r0'):
    row = lambda q, role, c: {'queryid': q, 'role': role, 'db': 'd', 'toplevel': True, 'calls': c, 'hit': hit, 'read': read,
                              'execMs': c, 'query': {'u': 'UPDATE treatments SET x = $1', 'x': 'DELETE FROM entries WHERE id = $1',
                                                     's': 'SELECT 1'}[q]}
    return {'at': at, 'info': {'stats_reset': reset}, 'rows': [row('u', 'api', calls), row('x', 'api', calls // 2), row('s', 'rt', calls * 10)]}


class Instr(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.load = Path(self.tmp.name)

    def put(self, name, text):
        (self.load / name).write_text(text)

    def test_socket_edit_delete_counts_update_and_delete_only_and_needs_bracketing_samples(self):
        self.put('statements.jsonl', '\n'.join(json.dumps(r) for r in (stmt(90, 0, 0), stmt(210, 120, 600))))
        got = k_instr.socket_edit_delete(self.load, {'start': 100, 'end': 200})
        self.assertEqual(got['callsByRole'], {'api': {'UPDATE': 120, 'DELETE': 60}})
        self.assertEqual(got['perSecondByRole']['api']['UPDATE'], 1.0)
        self.put('statements.jsonl', json.dumps(stmt(150, 1, 1)))   # sampler started after the window began
        self.assertEqual(k_instr.socket_edit_delete(self.load, {'start': 100, 'end': 200})['verdict'], 'UNMEASURED')

    def test_restart_segment_reports_refusals_uncertain_writes_catchup_and_pages(self):
        self.put('rolling-restart.json', json.dumps({'restartStartedAt': 1000.0, 'restartEndedAt': 1060.0, 'segmentSeconds': 120,
                 'roles': [{'role': 'api', 'status': 'SETTLED', 'settledSeconds': 9.5, 'replacedPods': 2, 'podRestarts': 0}],
                 'segmentSignals': {'http': {'segment': {'unexpected': 3, 'statuses': {'503': 3}}}}}))
        rows = [['t', 'sgv', 990000, '', 'accepted'], ['t', 'sgv', 1010000, '', 'refused'], ['t', 'sgv', 1020000, '', 'uncertain'],
                ['t', 'sgv', 1030000, '', 'uncertain']]
        self.put('write-outcomes.jsonl', '\n'.join(json.dumps(r) for r in rows))
        backlog = [{'readAtMs': 1010000, 'pending': 5, 'overdue': 1, 'oldestPendingAgeMs': 4000},
                   {'readAtMs': 1070000, 'pending': 2, 'overdue': 0, 'oldestPendingAgeMs': 1000},
                   {'readAtMs': 1100000, 'pending': 0, 'overdue': 0, 'oldestPendingAgeMs': 0}]
        self.put('catchup-backlog.jsonl', '\n'.join(json.dumps(r) for r in backlog))
        self.put('statements.jsonl', '\n'.join(json.dumps(r) for r in (stmt(990, 0, 0), stmt(1070, 8, 1000))))
        got = k_instr.restart_segment(self.load)
        self.assertEqual((got['typedRefusals'], got['uncertainWrites'], got['unexpectedHttp']['count']), (1, 2, 3))
        self.assertEqual(got['roles']['api']['replacedPods'], 2)
        self.assertEqual(got['evaluatorCatchup']['verdict'], 'UNMEASURED')   # no evaluator restart in this record, so no anchor
        self.assertEqual(got['pages']['pagesTotal'], 3000)   # three statements, 1000 pages each in the segment sample pair
        self.assertEqual(got['roles']['api']['replacedPods'], 2)

    def backlog(self, rows, roles=({'role': 'api', 'settledSeconds': 10.0}, {'role': 'evaluator', 'settledSeconds': 100.0})):
        self.put('catchup-backlog.jsonl', '\n'.join(json.dumps(dict(zip(('readAtMs', 'pending', 'overdue', 'oldestPendingAgeMs'), r)))
                                                    for r in rows))
        return k_instr.backlog_clear(self.load / 'catchup-backlog.jsonl', {'restartStartedAt': 1000.0, 'roles': list(roles)})

    def test_catchup_clears_when_back_inside_the_runs_own_pre_restart_range_counted_from_the_evaluator_restart(self):
        # evaluator roll starts at 1010 (restart start + api settle); pre-restart maximum pending 2, oldest 500 ms
        got = self.backlog([(900000, 0, 0, 0), (960000, 2, 0, 500), (1020000, 30, 0, 6000), (1050000, 3, 0, 400),
                            (1080000, 2, 0, 500), (1110000, 0, 0, 0)])
        self.assertEqual((got['cleared'], got['clearAfterEvaluatorRestartSeconds']), (True, 70.0))
        self.assertEqual(got['steadyBeforeRestart'], {'samples': 2, 'maxPending': 2, 'maxOldestPendingAgeMs': 500})
        self.assertEqual((got['maxPending'], got['maxOldestPendingAgeMs']), (30, 6000))   # whole-segment maxima unchanged

    def test_a_sample_before_the_evaluator_restart_never_counts_and_an_exactly_zero_sample_is_not_required(self):
        got = self.backlog([(960000, 1, 0, 100), (1000000, 0, 0, 0), (1020000, 9, 0, 3000), (1070000, 1, 0, 100)])
        self.assertEqual(got['clearAfterEvaluatorRestartSeconds'], 60.0)

    def test_an_uncleared_backlog_is_reported_as_not_cleared_never_zero(self):
        got = self.backlog([(960000, 1, 0, 10), (1070000, 3, 0, 9)])
        self.assertEqual((got['cleared'], got['clearAfterEvaluatorRestartSeconds']), (False, None))

    def test_without_pre_restart_samples_or_an_evaluator_restart_the_signal_is_unmeasured(self):
        self.assertEqual(self.backlog([(1070000, 0, 0, 0)])['verdict'], 'UNMEASURED')
        self.assertEqual(self.backlog([(960000, 0, 0, 0), (1070000, 0, 0, 0)], roles=({'role': 'api', 'settledSeconds': 1},))['verdict'],
                         'UNMEASURED')
        self.assertEqual(self.backlog([(960000, 0, 0, 0), (1070000, 0, 0, 0)],
                                      roles=({'role': 'api', 'settledSeconds': None}, {'role': 'evaluator'}))['verdict'], 'UNMEASURED')

    def test_the_two_paid_3k_runs_drain_the_same_after_the_evaluator_restart(self):
        # reduced copies of the 2026-12-18 and 2026-12-14 runs; the old first-pending-zero-after-the-whole-restart signal read
        # 717.2 s and 147.1 s on these, a sampling artefact
        base = Path(__file__).parent / 'testdata-backlog-clear'
        got = {}
        for name in ('ssc3k', 'rqc3k'):
            doc = json.loads((base / name / 'rolling-restart.json').read_text())
            got[name] = k_instr.backlog_clear(base / name / 'catchup-backlog.jsonl', doc)['clearAfterEvaluatorRestartSeconds']
        self.assertEqual(got, {'ssc3k': 299.4, 'rqc3k': 295.2})

    def test_evaluator_p95_names_the_level_per_slice(self):
        band = lambda s: {'5s': {'within': 1, 'share': s}}
        split = {'stages': {'acceptedToEvaluatorOutput': {'windowPerEvaluatorPod': {
            'evaluator-0': {'n': 3, 'p95Ms': 4000, 'bands': band(1.0)}, 'evaluator-1': {'n': 3, 'p95Ms': 6000, 'bands': band(.5)}}}}}
        got = k_instr.evaluator_p95(split)['bySlice']
        self.assertEqual((got['evaluator-0']['aboveLevel'], got['evaluator-1']['aboveLevel']), (False, True))
        self.assertEqual(k_instr.evaluator_p95({'stages': {'acceptedToEvaluatorOutput': {'verdict': 'UNMEASURED', 'reason': 'x'}}})['verdict'],
                         'UNMEASURED')

    def test_sampler_writes_a_line_before_anything_else_and_a_failed_read_is_a_gap(self):
        reads = iter([json.dumps({'stats_reset': 's', 'rows': [{'queryid': '1'}], 'waits': {'Lock:transactionid': 2, 'Running': 1},
                                  'states': {'active': 3, 'idle': 9}}), 'not json'])
        sampler = statement_sampler.Sampler(lambda query: next(reads), self.load)
        sampler.sample()
        sampler.sample()
        first, second = [json.loads(l) for l in (self.load / 'statements.jsonl').read_text().splitlines()]
        self.assertEqual((first['info'], len(first['rows'])), ({'stats_reset': 's'}, 1))
        self.assertEqual((first['waits'], first['states']['active']), ({'Lock:transactionid': 2, 'Running': 1}, 3),
                         'one pg_stat_activity wait-event sample per line (F28)')
        self.assertNotIn('waits', second)
        self.assertEqual((second['error'], second['rows']), ('JSONDecodeError', []))


class StatementReadDatabase(unittest.TestCase):
    """The statement sampler reads as the local superuser in database postgres (the extension is not in the application database)."""
    def test_database_is_selectable_and_defaults_to_the_application_database(self):
        class Client:
            argv = None
            def call(self, argv, **options):
                self.argv = argv
                return b''
        for options, expected in (({}, 'nightscout_compose_test'), ({'database': 'postgres'}, 'postgres')):
            client = Client()
            k.postgres_read(client, 'pod', 'postgres', 'SELECT 1', **options)
            self.assertEqual(client.argv[client.argv.index('-d') + 1], expected)
            self.assertEqual(client.argv[client.argv.index('-U') + 1], 'postgres')


if __name__ == '__main__':
    unittest.main()
