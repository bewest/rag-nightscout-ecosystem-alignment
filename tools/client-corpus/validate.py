#!/usr/bin/env python3
"""validate.py -- check conformance/client-corpus/corpus.yaml.

    python3 tools/client-corpus/validate.py                 # schema + README summary current
    python3 tools/client-corpus/validate.py --verify        # also read every cited line from the pinned commit
    python3 tools/client-corpus/validate.py --update-readme # regenerate the summary block in README.md
    python3 tools/client-corpus/validate.py --summary       # print the summary

Schema: every use has a known client, collection, transport and operations, and at least one
evidence item with repo, 40-hex commit (or WORKTREE for this repository), path, lines and the
text expected on those lines. --verify needs the client checkouts (externals/<repo>, or
--externals DIR) and fails when a cited line no longer holds its text at the pinned commit.
Exit 1 on any problem.
"""
import argparse, os, re, subprocess, sys
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CORPUS = os.path.join(ROOT, 'conformance/client-corpus/corpus.yaml')
README = os.path.join(ROOT, 'conformance/client-corpus/README.md')
COLLECTIONS = {'entries', 'treatments', 'devicestatus', 'profile', 'food', 'activity', 'settings', 'unspecified'}
TRANSPORTS = {'v1', 'v3', 'socket', 'internal'}
OPERATIONS = {'read', 'filter', 'sort', 'write', 'edit', 'delete', 'history'}
BASIS = {'read-derived', 'reproduced'}
BEGIN, END = '<!-- BEGIN GENERATED SUMMARY -->', '<!-- END GENERATED SUMMARY -->'


def load():
    with open(CORPUS) as f:
        return yaml.safe_load(f)


def check_schema(doc):
    errs = []
    if doc.get('schema_version') != 1:
        errs.append('schema_version must be 1')
    clients = {}
    for c in doc.get('clients', []):
        if c.get('id') in clients:
            errs.append(f"duplicate client {c.get('id')}")
        for k in ('id', 'name', 'role', 'repo', 'pins'):
            if k not in c:
                errs.append(f"client {c.get('id')}: missing {k}")
        if not c.get('census_only') and not c.get('pins'):
            errs.append(f"client {c.get('id')}: no pinned commit")
        for name, sha in (c.get('pins') or {}).items():
            if not re.fullmatch(r'[0-9a-f]{40}', str(sha)):
                errs.append(f"client {c.get('id')}: pin {name} is not a 40-hex commit")
        clients[c.get('id')] = c
    seen, used = set(), set()
    for u in doc.get('uses', []):
        i = u.get('id', '?')
        if i in seen:
            errs.append(f'duplicate use id {i}')
        seen.add(i)
        if u.get('client') not in clients:
            errs.append(f'{i}: unknown client {u.get("client")}')
        used.add(u.get('client'))
        if u.get('collection') not in COLLECTIONS:
            errs.append(f'{i}: bad collection {u.get("collection")}')
        if u.get('transport') not in TRANSPORTS:
            errs.append(f'{i}: bad transport {u.get("transport")}')
        ops = u.get('operations')
        if not ops or not set(ops) <= OPERATIONS:
            errs.append(f'{i}: bad operations {ops}')
        if u.get('basis') not in BASIS:
            errs.append(f'{i}: basis must be one of {sorted(BASIS)}')
        for fl in u.get('filter', []):
            if not all(fl.get(k) for k in ('field', 'op', 'value_type')):
                errs.append(f'{i}: filter entry needs field, op, value_type: {fl}')
        for s in u.get('sort', []):
            if not all(s.get(k) for k in ('field', 'dir')):
                errs.append(f'{i}: sort entry needs field, dir')
        if 'filter' in (ops or []) and not u.get('filter'):
            errs.append(f'{i}: operation filter without a filter list')
        if 'sort' in (ops or []) and not u.get('sort'):
            errs.append(f'{i}: operation sort without a sort list')
        if 'write' in (ops or []) and not (u.get('write_fields') or u.get('notes')):
            errs.append(f'{i}: write without write_fields or an explaining note')
        wf = u.get('write_fields') or {}
        for n in u.get('nonscalar_writes', []):
            if n not in wf and not n.startswith('('):
                errs.append(f'{i}: nonscalar_writes {n} not in write_fields')
        ev = u.get('evidence')
        if not ev:
            errs.append(f'{i}: no evidence (every record needs a source file:line)')
        for e in ev or []:
            for k in ('repo', 'commit', 'path', 'lines', 'match'):
                if not e.get(k):
                    errs.append(f'{i}: evidence missing {k}')
            if e.get('commit') and not (re.fullmatch(r'[0-9a-f]{40}', e['commit']) or e['commit'] == 'WORKTREE'):
                errs.append(f'{i}: evidence commit must be 40-hex or WORKTREE: {e["commit"]}')
            if e.get('lines') and not re.fullmatch(r'\d+(-\d+)?', str(e['lines'])):
                errs.append(f'{i}: bad lines {e["lines"]}')
    for cid in clients:
        if cid not in used:
            errs.append(f'client {cid} has no uses')
    return errs


def norm(s):
    return re.sub(r'\s+', ' ', s.strip())


def verify(doc, externals):
    errs = []
    for u in doc['uses']:
        for e in u['evidence']:
            a, _, b = str(e['lines']).partition('-')
            a, b = int(a), int(b or a)
            try:
                if e['commit'] == 'WORKTREE':
                    text = open(os.path.join(ROOT, e['path'])).read()
                else:
                    text = subprocess.check_output(
                        ['git', '-C', os.path.join(externals, e['repo']), 'show', f"{e['commit']}:{e['path']}"],
                        stderr=subprocess.PIPE).decode(errors='replace')
            except (subprocess.CalledProcessError, OSError) as x:
                errs.append(f"{u['id']}: cannot read {e['repo']}@{e['commit'][:10]}:{e['path']} ({x.__class__.__name__})")
                continue
            lines = text.split('\n')[a - 1:b]
            if norm(e['match']) not in norm(' '.join(lines)):
                errs.append(f"{u['id']}: {e['repo']}:{e['path']}:{e['lines']} does not contain {e['match']!r}")
    return errs


def ops_of(op):
    op = re.sub(r'\(.*?\)', '', op).strip()
    out = []
    for p in re.split(r'[/ ]+', op):
        if p.startswith('$'):
            out.append(p)
        elif p in ('eq', 'bare'):
            out.append('equality')
    return out or [op]


def summary(doc):
    flt, srt, nonscalar = {}, {}, {}
    for u in doc['uses']:
        for f in u.get('filter', []):
            for o in ops_of(f['op']):
                flt.setdefault(u['collection'], {}).setdefault(f['field'], {}).setdefault(o, set()).add(u['client'])
        for s in u.get('sort', []):
            srt.setdefault(u['collection'], {}).setdefault(s['field'], set()).add(u['client'])
        if u.get('nonscalar_writes'):
            nonscalar.setdefault(u['collection'], {}).setdefault(u['client'], set()).update(u['nonscalar_writes'])
    L = []
    n_census = sum(1 for c in doc['clients'] if c.get('census_only'))
    L.append(f"{len(doc['clients'])} clients ({n_census} census-only), {len(doc['uses'])} use records.\n")
    L.append('### Filtered fields and operators, by collection\n')
    for coll in sorted(flt):
        L.append(f'**{coll}**\n')
        L.append('| field | operators | clients |\n|---|---|---|')
        for fld in sorted(flt[coll]):
            ops = flt[coll][fld]
            cl = sorted(set().union(*ops.values()))
            L.append(f"| `{fld}` | {', '.join('`'+o+'`' for o in sorted(ops))} | {', '.join(cl)} |")
        L.append('')
    L.append('### Sorted fields, by collection\n')
    L.append('| collection | field | clients |\n|---|---|---|')
    for coll in sorted(srt):
        for fld in sorted(srt[coll]):
            L.append(f"| {coll} | `{fld}` | {', '.join(sorted(srt[coll][fld]))} |")
    L.append('')
    L.append('### Fields a client writes as non-scalar (object or array)\n')
    L.append('| collection | client | fields |\n|---|---|---|')
    for coll in sorted(nonscalar):
        for cl in sorted(nonscalar[coll]):
            L.append(f"| {coll} | {cl} | {', '.join('`'+x+'`' for x in sorted(nonscalar[coll][cl]))} |")
    return '\n'.join(L) + '\n'


def readme_block(doc):
    return f'{BEGIN}\n\n{summary(doc)}\n{END}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    ap.add_argument('--externals', default=os.path.join(ROOT, 'externals'))
    ap.add_argument('--update-readme', action='store_true')
    ap.add_argument('--summary', action='store_true')
    a = ap.parse_args()
    doc = load()
    if a.summary:
        print(summary(doc)); return 0
    errs = check_schema(doc)
    text = open(README).read()
    if BEGIN not in text or END not in text:
        errs.append('README.md has no generated-summary markers')
    elif a.update_readme:
        new = re.sub(re.escape(BEGIN) + '.*?' + re.escape(END), lambda m: readme_block(doc), text, flags=re.S)
        open(README, 'w').write(new)
    elif readme_block(doc) not in text:
        errs.append('README.md summary is stale: run with --update-readme')
    if a.verify and not errs:
        errs += verify(doc, a.externals)
    for e in errs:
        print('FAIL', e)
    print(f"{'FAIL' if errs else 'OK'}: {len(doc['clients'])} clients, {len(doc['uses'])} uses, "
          f"{sum(len(u['evidence']) for u in doc['uses'])} evidence items"
          + (' (verified against pinned commits)' if a.verify and not errs else ''))
    return 1 if errs else 0


if __name__ == '__main__':
    sys.exit(main())
