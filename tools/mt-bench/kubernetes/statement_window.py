"""Per-statement figures over the load window only, from WV's pg_stat_statements sampler (statements.jsonl).

Each sampler line is a cumulative snapshot ({"at": unix s, "rows": [{queryid, role, calls, hit, read, execMs, ...}]}).
The window is the point's window.json [loadStartedAt, loadEndedAt]: the delta is taken between the last sample at or
before the window start and the first sample at or after its end, so the collection phase (and any long snapshot it may
hold) is outside the figures. Pages per call = (hit + read) / calls. A reported signal, never a gate.

    python3 statement_window.py STATEMENTS.jsonl WINDOW.json [--top 20]
"""
import argparse
import json
import sys


def samples(path):
    with open(path) as stream:
        return sorted((json.loads(line) for line in stream if line.strip()), key=lambda s: s['at'])


def window(series, start, end):
    before = [s for s in series if s['at'] <= start]
    after = [s for s in series if s['at'] >= end]
    if not before or not after:
        return {'verdict': 'UNMEASURED', 'code': 'STATEMENT_WINDOW_NOT_BRACKETED'}
    a, b = before[-1], after[0]
    if a.get('info', {}).get('stats_reset') != b.get('info', {}).get('stats_reset'):
        return {'verdict': 'UNMEASURED', 'code': 'STATEMENT_STATS_RESET_IN_WINDOW'}
    key = lambda r: (r['queryid'], r['role'], r.get('db'), r.get('toplevel'))
    first = {key(r): r for r in a['rows']}
    rows = []
    for r in b['rows']:
        p = first.get(key(r), {})
        calls = r['calls'] - p.get('calls', 0)
        if calls <= 0:
            continue
        pages = (r['hit'] - p.get('hit', 0)) + (r['read'] - p.get('read', 0))
        row = {'queryid': r['queryid'], 'role': r['role'], 'query': r['query'][:160], 'calls': calls,
               'callsPerSecond': round(calls / (b['at'] - a['at']), 3), 'pagesPerCall': round(pages / calls, 1),
               'pagesPerSecond': round(pages / (b['at'] - a['at']), 1),
               'msPerCall': round((r['execMs'] - p.get('execMs', 0)) / calls, 3)}
        for field, name in (('walBytes', 'walBytesPerSecond'), ('walFpi', 'walFpiPerSecond'), ('rows', 'rowsPerSecond')):
            if field in r:   # samplers before the capacity model do not carry these
                row[name] = round((r[field] - p.get(field, 0)) / (b['at'] - a['at']), 3)
        rows.append(row)
    rows.sort(key=lambda r: -r['pagesPerSecond'])
    return {'verdict': 'MEASURED', 'from': a['at'], 'to': b['at'], 'seconds': round(b['at'] - a['at'], 1),
            'window': [start, end], 'statements': rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('statements')
    p.add_argument('window')
    p.add_argument('--top', type=int, default=20)
    a = p.parse_args(argv)
    w = json.loads(open(a.window).read())
    value = window(samples(a.statements), w['loadStartedAt'], w['loadEndedAt'])
    if 'statements' in value:
        value['statements'] = value['statements'][:a.top]
    json.dump(value, sys.stdout, indent=1)
    sys.stdout.write('\n')


if __name__ == '__main__':
    main()
