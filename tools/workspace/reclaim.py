#!/usr/bin/env python3
"""reclaim.py — classify worktrees and their node_modules for reclaim, then remove an approved list.

Contributor tooling for this workstation. Classes follow WORKSPACE-LAYOUT.txt (retention, 2026-11-30):

  ACTIVE          a process has a file or cwd inside, or git/file activity within --active-days. Never touched.
  MODULES         node_modules is a real directory in an idle tree and no other tree or queue gate lends it.
                  REBUILDABLE: removing it loses nothing (`npm ci`; gates use the shared cache).
  RETIRED         a linked worktree, idle, no tracked changes, no untracked files, HEAD kept by a branch,
                  tag or remote ref, and named by no open handoff or queue gate. `git worktree remove`
                  (never rm -rf); the branch and its commits stay.
  RETIRED-CITED   as RETIRED, but an open handoff (artifacts/handoffs/*.md, not archive/) names it.
                  Review the handoff before removing.
  KEEP            unique work: tracked changes, untracked files, a HEAD no ref keeps, a queue gate names it,
                  or ignored files outside the rebuildable list (possible evidence). Not removed.
  UNKNOWN         not a linked git worktree (plain directory or standalone clone). Not removed.

  list   [--out DIR]                 write candidates.tsv and print a summary (reads only)
  apply  TSV --class MODULES|RETIRED [--yes]
                                     re-check every row (open files, activity) and act; dry run without --yes
"""
import argparse, concurrent.futures as cf, csv, datetime as dt, os, re, shutil, subprocess, sys, time
from pathlib import Path

ALIGN = Path(__file__).resolve().parents[2]
WS = Path('/mnt/data/nightscout-workspace')
ROOTS = [p for p in (WS / 'worktrees').glob('*') if p.is_dir()]
LOOSE = [ALIGN / 'externals' / 'work']
HANDOFFS = WS / 'artifacts' / 'handoffs'
QUEUE_FILES = [ALIGN / 'queue' / 'work-queue.yaml', ALIGN / 'queue' / 'gate-controls.yaml']
FIELDS = ['class', 'path', 'modules_class', 'modules_mb', 'tree_mb', 'idle_days', 'branch', 'head',
          'tracked_changes', 'untracked', 'kept_by_ref', 'cited_by', 'reason']


def git(d, *args):
    # Only inside a tree with its own .git: a plain directory under externals/work would
    # otherwise resolve to the alignment repository around it. No optional locks, so a
    # status never refreshes (writes) another session's index.
    if not (Path(d) / '.git').exists():
        return None
    r = subprocess.run(['git', '--no-optional-locks', '-C', str(d), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def du_mb(p, exclude=None):
    """MB that deleting p frees: allocated blocks of files with no other hard link. du alone
    over-reports trees whose files are hard-linked from elsewhere (2026-12-16: /home freed
    about 5 GB of a listed 17 GB)."""
    cmd = ['find', str(p), '-xdev'] + (['-name', exclude, '-prune', '-o'] if exclude else []) + \
          ['-type', 'f', '-links', '1', '-printf', '%b\n']
    r = subprocess.run(cmd, capture_output=True, text=True)
    return sum(int(x) for x in r.stdout.split() if x.isdigit()) * 512 // (1024 * 1024)


def open_paths():
    """cwd and open files of every readable process, resolved."""
    seen = set()
    for pid in filter(str.isdigit, os.listdir('/proc')):
        if int(pid) == os.getpid():
            continue
        for link in [f'/proc/{pid}/cwd'] + [f'/proc/{pid}/fd/{fd}' for fd in _ls(f'/proc/{pid}/fd')]:
            try:
                t = os.readlink(link)
            except OSError:
                continue
            if t.startswith('/'):
                seen.add(t)
    return seen


def _ls(d):
    try:
        return os.listdir(d)
    except OSError:
        return []


def busy(d, opened):
    d = str(d) + '/'
    return any(p.startswith(d) or p + '/' == d for p in opened)


def last_activity(d):
    """Newest of: commit time, the HEAD file and HEAD reflog (checkout, commit, reset), and the mtime of
    top-level entries other than node_modules. Not the index: any `git status` may rewrite it."""
    times = []
    ct = git(d, 'log', '-1', '--format=%ct')
    if ct:
        times.append(int(ct))
    gd = git(d, 'rev-parse', '--absolute-git-dir')
    for f in ('HEAD', 'logs/HEAD'):
        if gd and os.path.exists(os.path.join(gd, f)):
            times.append(os.stat(os.path.join(gd, f)).st_mtime)
    for e in _ls(d):
        if e in ('node_modules', '.git'):
            continue
        try:
            times.append(os.lstat(os.path.join(d, e)).st_mtime)
        except OSError:
            pass
    return max(times) if times else 0


def candidates():
    for root in ROOTS + LOOSE:
        for d in sorted(root.iterdir()) if root.is_dir() else []:
            if d.is_dir() and not d.is_symlink():
                yield d


def citations():
    texts = {}
    for f in HANDOFFS.glob('*.md'):
        if f.is_symlink():  # a link left for records after its handoff moved to archive/
            continue
        try:
            texts['handoff:' + f.name] = f.read_text(errors='replace')
        except OSError:
            pass
    for f in QUEUE_FILES:
        texts['queue:' + f.name] = f.read_text(errors='replace')
    return texts


def classify(d, opened, texts, lent, active_days, now):
    row = dict.fromkeys(FIELDS, '')
    row['path'] = str(d)
    nm = d / 'node_modules'
    has_nm = nm.is_dir() and not nm.is_symlink()
    row['modules_mb'] = du_mb(nm) if has_nm else 0
    act = last_activity(d)
    idle = (now - act) / 86400 if act else 9999
    row['idle_days'] = f'{idle:.0f}'
    is_busy = busy(d, opened)
    name = d.name
    cited = sorted(k for k, t in texts.items() if re.search(r'(?<![\w.-])' + re.escape(name) + r'(?![\w-])', t))
    row['cited_by'] = ' '.join(cited)
    queue_cited = any(c.startswith('queue:') for c in cited)
    linked = (d / '.git').is_file()
    if linked:
        row['branch'] = git(d, 'symbolic-ref', '-q', '--short', 'HEAD') or '(detached)'
        row['head'] = (git(d, 'rev-parse', '--short', 'HEAD') or '')
        st = git(d, 'status', '--porcelain') or ''
        lines = [l for l in st.splitlines() if l]
        row['tracked_changes'] = sum(1 for l in lines if not l.startswith('??'))
        row['untracked'] = sum(1 for l in lines if l.startswith('??'))
        kept = git(d, 'for-each-ref', '--count=1', '--format=%(refname:short)', '--contains', 'HEAD',
                   'refs/heads', 'refs/tags', 'refs/remotes')
        row['kept_by_ref'] = kept or ''

    if is_busy or idle < active_days:
        row['class'] = 'ACTIVE'
        row['reason'] = 'open by a process' if is_busy else f'activity {idle:.1f} days ago'
        row['modules_class'] = 'ACTIVE' if has_nm else ''
        return row

    if has_nm:
        row['modules_class'] = 'LENT' if (str(nm.resolve()) in lent or queue_cited) else 'MODULES'

    if not linked:
        row['class'] = 'UNKNOWN'
        row['reason'] = 'standalone clone' if (d / '.git').is_dir() else 'not a git worktree'
    elif row['tracked_changes'] or row['untracked'] or not row['kept_by_ref']:
        row['class'] = 'KEEP'
        why = []
        if row['tracked_changes']:
            why.append(f"{row['tracked_changes']} tracked changes")
        if row['untracked']:
            why.append(f"{row['untracked']} untracked files")
        if not row['kept_by_ref']:
            why.append('HEAD kept by no ref')
        row['reason'] = ', '.join(why)
    elif queue_cited:
        row['class'] = 'KEEP'
        row['reason'] = 'named by a queue gate'
    elif cited:
        row['class'] = 'RETIRED-CITED'
        row['reason'] = 'clean and kept by a ref; named by an open handoff'
    else:
        row['class'] = 'RETIRED'
        row['reason'] = 'clean, idle, kept by ' + row['kept_by_ref']
    if row['class'].startswith('RETIRED'):
        risky = evidence_risk(d)
        if risky:
            row['class'] = 'KEEP'
            row['reason'] = 'ignored files that may be evidence: ' + ' '.join(risky[:4])
    if row['class'].startswith('RETIRED') or row['class'] == 'UNKNOWN':
        row['tree_mb'] = du_mb(d, exclude='node_modules')
    return row


REBUILDABLE_NAMES = {'node_modules', '.venv', '__pycache__', '.cache', '.pytest_cache', '.mypy_cache', 'build',
                     'my.test.env'}


def evidence_risk(d):
    """Ignored files `git worktree remove` would delete that are not known-rebuildable: possible
    evidence. externals/* passes when it is a symlink or a clone (bootstrap restores it)."""
    out = git(d, 'status', '--porcelain', '--ignored') or ''
    risky = []
    for line in out.splitlines():
        if not line.startswith('!!'):
            continue
        rel = line[3:].rstrip('/')
        parts = rel.split('/')
        if parts[-1] in REBUILDABLE_NAMES or rel.endswith('.pyc'):
            continue
        full = Path(d) / rel
        if parts[0] == 'externals' and len(parts) == 2 and (full.is_symlink() or (full / '.git').exists()):
            continue
        risky.append(rel)
    return risky


def cmd_list(a):
    now = time.time()
    opened = open_paths()
    texts = citations()
    dirs = list(candidates())
    lent = set()
    for d in dirs:
        nm = d / 'node_modules'
        if nm.is_symlink():
            lent.add(str(nm.resolve()))
    with cf.ThreadPoolExecutor(16) as ex:
        rows = list(ex.map(lambda d: classify(d, opened, texts, lent, a.active_days, now), dirs))
    out = Path(a.out or WS / 'artifacts' / 'reclaim' / dt.date.today().isoformat())
    out.mkdir(parents=True, exist_ok=True)
    tsv = out / 'candidates.tsv'
    with tsv.open('w', newline='') as f:
        w = csv.DictWriter(f, FIELDS, delimiter='\t')
        w.writeheader()
        w.writerows(rows)
    summary(rows)
    print(f'\nwrote {tsv}')


def summary(rows):
    print(f'{"worktree class":16} {"count":>6} {"tree MB":>9}   (excluding node_modules)')
    for c in ('ACTIVE', 'RETIRED', 'RETIRED-CITED', 'KEEP', 'UNKNOWN'):  # tree MB: RETIRED*, UNKNOWN only
        rs = [r for r in rows if r['class'] == c]
        print(f'{c:16} {len(rs):6d} {sum(int(r["tree_mb"] or 0) for r in rs):9d}')
    print(f'\n{"node_modules":16} {"count":>6} {"MB":>9}')
    for c in ('MODULES', 'LENT', 'ACTIVE'):
        rs = [r for r in rows if r['modules_class'] == c]
        print(f'{c:16} {len(rs):6d} {sum(int(r["modules_mb"] or 0) for r in rs):9d}')


def cmd_apply(a):
    rows = list(csv.DictReader(open(a.tsv), delimiter='\t'))
    col = 'modules_class' if a.cls == 'MODULES' else 'class'
    rows = [r for r in rows if r[col] == a.cls]
    opened = open_paths()
    now = time.time()
    done = freed = 0
    for r in rows:
        d = Path(r['path'])
        if not d.exists():
            continue
        idle = (now - last_activity(d)) / 86400
        if busy(d, opened) or idle < a.active_days:
            print(f'skip  {d}  (now active)')
            continue
        if a.cls == 'MODULES':
            nm = d / 'node_modules'
            if not nm.is_dir() or nm.is_symlink():
                continue
            print(f'{"rm   " if a.yes else "would"} {nm}  {r["modules_mb"]} MB')
            if a.yes:
                shutil.rmtree(nm)
            freed += int(r['modules_mb'] or 0)
        else:
            if git(d, 'status', '--porcelain'):
                print(f'skip  {d}  (changed since listing)')
                continue
            print(f'{"remove" if a.yes else "would "} worktree {d}  ({r["branch"]} {r["head"]} kept by {r["kept_by_ref"]})')
            if a.yes:
                common = git(d, 'rev-parse', '--path-format=absolute', '--git-common-dir')
                r2 = subprocess.run(['git', '--git-dir', common, 'worktree', 'remove', str(d)],
                                    capture_output=True, text=True)
                if r2.returncode:
                    print(f'      FAILED: {r2.stderr.strip()}')
                    continue
            freed += int(r['tree_mb'] or 0) + int(r['modules_mb'] or 0)
        done += 1
    print(f'\n{"removed" if a.yes else "would remove"} {done} ({a.cls}), about {freed} MB')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--active-days', type=float, default=7)
    s = p.add_subparsers(dest='cmd', required=True)
    l = s.add_parser('list')
    l.add_argument('--out')
    l.set_defaults(fn=cmd_list)
    ap = s.add_parser('apply')
    ap.add_argument('tsv')
    ap.add_argument('--class', dest='cls', required=True, choices=['MODULES', 'RETIRED'])
    ap.add_argument('--yes', action='store_true')
    ap.set_defaults(fn=cmd_apply)
    a = p.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
