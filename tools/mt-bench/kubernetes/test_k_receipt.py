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
        self.assertEqual({v['verdict'] for v in r['transitions'].values()}, {'UNMEASURED'})
        self.assertEqual(r['assessors'], k_receipt.UNMEASURED)
        self.assertEqual({v['verdict'] for v in r['signals'].values()}, {'NO-INSTRUMENT'})
        self.assertEqual(self.seen, [])

    def test_transitions_sets_identity_and_assessors_restricted_to_the_served_set(self):
        put(self.runtime / 'fresh-copy-receipt.json', {'status': 'LOADED', 'pendingAtMs': 5, 'loadSeconds': 700.5,
                                                       'fixture': {'keySha256': 'a' * 64, 'manifestSha256': 'b' * 64}})
        put(self.runtime / 'packet/catchup-gate.json', {'verdict': 'CAUGHT_UP', 'caughtUpAtMs': 9})
        put(self.runtime / 'packet/load/setup-window.json', {'setupUntilUnixMs': 11})
        put(self.runtime / 'packet/load/viewer-prime.json', {'x': 1})
        put(self.runtime / 'packet/load/window.json', {'loadStartedAt': 100.0, 'loadEndedAt': 700.0})
        put(self.runtime / 'packet/load/drain.json', {'startedAtMs': 700000, 'endAtMs': 850000})
        r = self.build()
        t = r['transitions']
        self.assertEqual((t['restored']['status'], t['caughtUp']['caughtUpAtMs'], t['window']['endSeconds'], t['drainEnd']['endAtMs']),
                         ('LOADED', 9, 700.0, 850000))
        self.assertEqual(len(t['ready']['viewerPrimeSha256']), 64)
        self.assertEqual((r['identity']['fixture']['manifestSha256'], r['identity']['catalogue']), ('b' * 64, kc.LEDGERS))
        self.assertEqual({k: v['count'] for k, v in r['sets'].items()}, {'served': 900, 'follower': 100})
        (folder, ids), = self.seen
        by_host = sorted(roster(1000), key=lambda row: row['host'])
        self.assertEqual((folder, ids), ('load', [row['id'] for row in by_host[:900]]), 'followers are not assessed')
        self.assertEqual((r['assessors']['verdict'], r['assessors']['servedTenants']), ('PASS', 900))

    def test_an_assessor_that_refuses_is_unmeasured_never_a_pass(self):
        (self.runtime / 'packet/load').mkdir(parents=True)
        r = k_receipt.build(self.case, self.runtime, roster(1000), evidence_id='ev-1', judge=lambda *a: 1 / 0)
        self.assertEqual(r['assessors'], {'verdict': 'UNMEASURED', 'code': 'ZeroDivisionError'})


if __name__ == '__main__':
    unittest.main()
