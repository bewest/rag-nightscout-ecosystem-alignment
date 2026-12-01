"""build.sh's dependencies check: an emptied or different tree is refused, the recorded tree passes."""
import json, os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'controller-image'))
import tree_digest


def make_tree(root, extra=False):
    nm = Path(root) / 'node_modules'
    (nm / 'a').mkdir(parents=True)
    (nm / 'a' / 'index.js').write_text('x=1\n')
    (nm / 'a' / 'link.js').symlink_to('index.js')
    if extra:
        (nm / 'b.js').write_text('y\n')
    return nm


class DepsCheck(unittest.TestCase):
    def test_missing_empty_different_and_matching(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, empty = Path(d, 'good'), Path(d, 'bad'), Path(d, 'empty')
            for p in (good, bad, empty):
                p.mkdir()
            recorded = tree_digest.tree(make_tree(good))
            make_tree(bad, extra=True)
            (empty / 'node_modules').mkdir()
            self.assertIn('missing', tree_digest.check(Path(d, 'none'), recorded))
            self.assertIn('differs', tree_digest.check(empty, recorded))
            self.assertIn('differs', tree_digest.check(bad, recorded))
            self.assertIsNone(tree_digest.check(good, recorded))


if __name__ == '__main__':
    unittest.main()
