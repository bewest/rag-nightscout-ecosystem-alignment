#!/usr/bin/env python3
"""Digest of a dependencies tree, the method the template's driver.nodeModules records (the former
dependency_reuse.tree(): every file's mode bit, size and sha256, every internal link, every directory).

  tree_digest.py NODE_MODULES_DIR         print {sha256, entries, files} of that tree
  tree_digest.py DEPENDENCIES_DIR REC.json  exit 1 unless DEPENDENCIES_DIR/node_modules matches the record; REC.json holds the
                                          {sha256, entries, files} object or a native-run-template.json
"""
import hashlib, json, os, stat, sys
from pathlib import Path


def _sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def tree(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError('TREE_ROOT: %s is not a directory' % root)
    root = root.resolve()
    rows = []
    for parent, dirs, files in os.walk(root, followlinks=False):
        for name in sorted(dirs + files):
            p = Path(parent) / name
            mode = p.lstat().st_mode
            rel = p.relative_to(root).as_posix()
            if stat.S_ISLNK(mode):
                target = os.readlink(p)
                if os.path.isabs(target) or not p.exists() or not p.resolve().is_relative_to(root):
                    raise ValueError('LINK_ESCAPE: %s' % rel)
                rows.append([rel, 'link', target])
            elif stat.S_ISREG(mode):
                rows.append([rel, 'file', mode & 0o111, p.stat().st_size, _sha_file(p)])
            elif stat.S_ISDIR(mode):
                rows.append([rel, 'directory'])
            else:
                raise ValueError('SPECIAL_FILE: %s' % rel)
    rows.sort()
    return {'sha256': hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest(),
            'entries': len(rows), 'files': sum(r[1] == 'file' for r in rows)}


def check(dependencies, recorded):
    """Return None when the tree under dependencies/node_modules equals recorded, else a message."""
    nm = Path(dependencies) / 'node_modules'
    if not nm.is_dir():
        return ('%s is missing: rebuild the recorded tree (controller-image/README in kubernetes/README.md, '
                '"Rebuilding the recorded dependencies tree")' % nm)
    got = tree(nm)
    if got != {k: recorded[k] for k in ('sha256', 'entries', 'files')}:
        return 'dependencies digest %s (%d entries) differs from the recorded %s (%d entries)' % (
            got['sha256'][:12], got['entries'], recorded['sha256'][:12], recorded['entries'])
    return None


if __name__ == '__main__':
    if len(sys.argv) == 2:
        print(json.dumps(tree(sys.argv[1])))
    elif len(sys.argv) == 3:
        doc = json.loads(Path(sys.argv[2]).read_bytes())
        msg = check(sys.argv[1], doc.get('driver', doc).get('nodeModules', doc))
        if msg:
            print(msg, file=sys.stderr)
            sys.exit(1)
    else:
        sys.exit(2)
