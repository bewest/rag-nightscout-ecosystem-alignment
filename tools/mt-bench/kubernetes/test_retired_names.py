"""Retired harness names (C7(5)), the harness-side list: removed paths stay absent and removed words stay out of the
harness tree (tools/mt-bench, tools/join-gates). The core's list lives in core (tests/retired-names*.test.js); this one
holds only harness names. Each entry cites the contract clause or decision that retired it.

  path   the file or directory stays absent, and no harness file names it (outside this list)
  word   the word appears in the harness tree only in the listed files
"""
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
TREES = ('tools/mt-bench', 'tools/join-gates')
SELF = 'tools/mt-bench/kubernetes/test_retired_names.py'

RETIRED = [
    # Lane H4, round 4 (2026-11-29).
    {'path': 'tools/mt-bench/kubernetes/p95_matched', 'cite': 'p95-matched-cloud-dropped (the matched 1k p95 comparison)'},
    {'path': 'tools/join-gates/p95-matched.sh', 'cite': 'p95-matched-cloud-dropped'},
    {'path': 'tools/mt-bench/kubernetes/check_export.py', 'cite': 'C7(5): pre-round-3 binding-export join'},
    {'path': 'tools/mt-bench/kubernetes/commissioning_population.py', 'cite': 'C7(5): pre-round-3 commissioner patch'},
    {'path': 'tools/mt-bench/kubernetes/commissioning-accounting.patch', 'cite': 'C7(5): pre-round-3 commissioner patch'},
    {'path': 'tools/mt-bench/kubernetes/commissioning-population-ceiling.patch', 'cite': 'C7(5): pre-round-3 commissioner patch'},
    {'path': 'tools/mt-bench/kubernetes/population-ceiling-commissioning.md', 'cite': 'C7(5): pre-round-3 commissioner patch'},
    {'path': 'tools/mt-bench/kubernetes/fixture_archive.py', 'cite': 'fixture-files-per-catalogue (C5(5)): the four-part archive'},
    {'path': 'tools/mt-bench/m7-joined/materializer-row-control.cjs', 'cite': 'C7(5): the pgstream wal2json materializer'},
    {'path': 'tools/mt-bench/m7-joined/materializer-default-control.cjs', 'cite': 'C7(5): the pgstream wal2json materializer'},
    {'word': 'NS_EVALUATOR_WINDOW_LEVERS', 'cite': 'C8(2): the window levers are the only path', 'allowIn': []},
    {'word': 'NS_EVAL_RESIDENT_WORKING_SET', 'cite': 'C8(2): the resident working set is the only path', 'allowIn': []},
    {'word': 'NS_EVAL_ENCODE_DELTA', 'cite': 'C8(2): encode delta is the only path', 'allowIn': []},
    {'word': 'NS_EVAL_CANONICAL_PREPASS', 'cite': 'C8(2): the canonical prepass is the only path', 'allowIn': []},
    {'word': 'NS_CLOCK_LATE_STAMP', 'cite': 'C4(5)-(6), MT-R4-LATE-STAMP', 'allowIn': []},
    {'word': 'NS_EVAL_FEWER_ROUNDTRIPS', 'cite': 'read nowhere in core 624dc5852 or 37f3ddcb8', 'allowIn': []},
    {'word': 'SCENARIO_HTTP_FAILED', 'cite': 'C5(1): HTTP status counts are a signal (C5(2)), not a gate', 'allowIn': []},
    {'word': 'REQUEST_FIT_REFUSED', 'cite': 'H4/K4 brief rev 3 step 2: the fit reports and does not gate', 'allowIn': []},
]


def harness_files():
    for tree in TREES:
        for path in (REPO / tree).rglob('*'):
            rel = path.relative_to(REPO).as_posix()
            if path.is_file() and rel != SELF and '/node_modules/' not in rel and '__pycache__' not in rel:
                yield rel, path


class RetiredNames(unittest.TestCase):
    def setUp(self):
        self.text = {}
        for rel, path in harness_files():
            try:
                self.text[rel] = path.read_text(errors='replace')
            except OSError:
                continue

    def hits(self, word):
        return sorted(rel for rel, text in self.text.items() if word in text)

    def test_retired_paths_stay_absent_and_unnamed(self):
        for entry in (e for e in RETIRED if 'path' in e):
            with self.subTest(path=entry['path']):
                self.assertFalse((REPO / entry['path']).exists(), entry['path'] + ' exists again (' + entry['cite'] + ')')
                name = Path(entry['path']).name
                self.assertEqual(self.hits(name), [], name + ' is named again (' + entry['cite'] + ')')

    def test_retired_words_appear_only_in_their_allowed_files(self):
        for entry in (e for e in RETIRED if 'word' in e):
            with self.subTest(word=entry['word']):
                found = self.hits(entry['word'])
                self.assertEqual([f for f in found if f not in entry['allowIn']], [], entry['word'] + ' (' + entry['cite'] + ')')
                self.assertEqual([f for f in entry['allowIn'] if f not in found], [], 'shrink the allowIn list')


if __name__ == '__main__':
    unittest.main()
