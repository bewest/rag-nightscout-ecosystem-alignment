"""Score the matched 1k read-latency comparison from the two arms' local results.

    python3 -B score.py --out <artifact dir>          # writes <out>/score.json and prints the table

Verdicts are measurement states, not adoption decisions: MEASURED (both arms, every response 200, same content),
CONTENT_DIFFERS (both measured, at least one tenant's rows differ between arms; latency still reported),
UNMEASURED (an arm, a status or a series is missing). A corpus mismatch between the arms makes every row
UNMEASURED. Quantiles are nearest-rank, as artifacts/storage-lean-20261125/matched-clinical-reads.cjs.
"""
import argparse
import json
import math
from pathlib import Path

ARMS = ('arm-a', 'arm-b')


def quantile(values, p):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * p) - 1)] if ordered else None


def summary(series):
    """series: one list of milliseconds per repeat."""
    flat = [v for repeat in series for v in repeat]
    per = [quantile(r, 0.95) for r in series if r]
    return {'n': len(flat), 'p50ms': quantile(flat, 0.5), 'p95ms': quantile(flat, 0.95),
            'repeatP95ms': per, 'repeatP95SpreadMs': (max(per) - min(per)) if per else None}


def load(path):
    try:
        return json.loads(path.read_bytes())
    except (FileNotFoundError, ValueError):
        return None


def compare_content(a, b):
    """Per-tenant digests keyed by tenant id; returns (tenants compared, content mismatches, order mismatches)."""
    if not a or not b:
        return 0, None, None
    common = sorted(set(a) & set(b))
    missing = len(set(a) ^ set(b))
    content = sum(a[t]['content'] != b[t]['content'] for t in common) + missing
    order = sum((a[t].get('order') or '') != (b[t].get('order') or '') for t in common)
    return len(common), content, order


def ratio(b, a):
    return round(b / a, 3) if a and b is not None else None


def score(out):
    res = {arm: out / arm / 'results' for arm in ARMS}
    seeds = {arm: load(out / arm / 'seed.json') for arm in ARMS}
    corpus = 'UNMEASURED'
    if all(seeds.values()):
        # storedDocBytes legitimately differs between layouts; compare rows only.
        rows = lambda s: {k: v['rows'] for k, v in (s.get('collections') or {}).items()}
        same = seeds['arm-a'].get('logicalSha256') == seeds['arm-b'].get('logicalSha256') and rows(seeds['arm-a']) == rows(seeds['arm-b'])
        corpus = 'SAME' if same else 'CORPUS_MISMATCH'
    report = {'corpus': corpus, 'seeds': {arm: s and {k: s.get(k) for k in ('logicalSha256', 'rows', 'wallSeconds', 'anchorAgeMs')}
                                          for arm, s in seeds.items()}, 'reads': {}, 'evaluator': {}, 'lockHold': {}, 'sizes': {}}

    settled = {arm: (load(res[arm] / 'settle.json') or {}).get('settled') for arm in ARMS}
    report['settled'] = settled
    qualify = (lambda verdict: verdict if verdict == 'UNMEASURED' or all(settled.values()) else verdict + '_UNSETTLED')
    http = {arm: load(res[arm] / 'http.json') for arm in ARMS}
    window = {arm: load(res[arm] / 'window.json') for arm in ARMS}
    ops = sorted(set().union(*[(h or {}).get('times', {}).keys() for h in http.values()]))
    rows = {}
    for op in ops:
        per = {}
        for arm in ARMS:
            h = http[arm]
            if not h or op not in h['times']:
                per[arm] = None
                continue
            statuses = h['statuses'].get(op, {})
            per[arm] = dict(summary(h['times'][op]), statuses=statuses, allOk=set(statuses) == {'200'},
                            returnedRows=h['returnedRows'].get(op))
        rows[op] = per
    if all(window.values()):
        rows['evaluator_window'] = {arm: dict(summary(window[arm]['times']), statuses={'ok': window[arm]['tenants']}, allOk=True,
                                              returnedRows=window[arm]['returnedRows']) for arm in ARMS}
    else:
        rows['evaluator_window'] = {arm: None for arm in ARMS}
    for op, per in rows.items():
        if op == 'evaluator_window':
            a, b = (window[arm] and window[arm]['content'] for arm in ARMS)
        else:
            a, b = ((http[arm] or {}).get('content', {}).get(op) for arm in ARMS)
        compared, content, order = compare_content(a, b)
        measured = corpus == 'SAME' and all(per.get(arm) and per[arm]['allOk'] for arm in ARMS)
        verdict = qualify('UNMEASURED' if not measured else ('CONTENT_DIFFERS' if content or order else 'MEASURED'))
        report['reads'][op] = dict(verdict=verdict, tenantsCompared=compared, contentMismatches=content, orderMismatches=order,
                                   **{arm: per.get(arm) for arm in ARMS},
                                   p50Ratio=ratio(*(per[arm] and per[arm]['p50ms'] for arm in ('arm-b', 'arm-a'))),
                                   p95Ratio=ratio(*(per[arm] and per[arm]['p95ms'] for arm in ('arm-b', 'arm-a'))))

    for arm in ARMS:
        cpu = load(res[arm] / 'evaluator-cpu.json')
        if not cpu:
            report['evaluator'][arm] = None
            continue
        slices = {}
        for i, first in cpu['first']['slices'].items():
            last = cpu['last']['slices'][i]
            cycles = sum(last[f'{p}Count'] - first[f'{p}Count'] for p in ('acquisition', 'time'))
            seconds = last['cpuSeconds'] - first['cpuSeconds']
            slices[i] = dict(cycles=cycles, cpuSeconds=round(seconds, 3),
                             cpuMsPerCycle=round(seconds * 1000 / cycles, 3) if cycles else None,
                             residents=last['residents'], pendingAtEnd=last['pendingTenants'])
        cycles = sum(s['cycles'] for s in slices.values())
        seconds = sum(s['cpuSeconds'] for s in slices.values())
        window_s = cpu['last']['t'] - cpu['first']['t']
        report['evaluator'][arm] = dict(windowSeconds=round(window_s, 1), cycles=cycles,
                                        cyclesPerSecond=round(cycles / window_s, 3) if window_s else None,
                                        cpuMsPerCycle=round(seconds * 1000 / cycles, 3) if cycles else None,
                                        anchorOffsetMs=cpu.get('anchorOffsetMs'), slices=slices)
    a, b = (report['evaluator'][arm] for arm in ARMS)
    report['evaluator']['cpuPerCycleRatio'] = ratio(b and b['cpuMsPerCycle'], a and a['cpuMsPerCycle'])
    report['evaluator']['verdict'] = qualify('MEASURED' if corpus == 'SAME' and a and b and a['cycles'] and b['cycles'] else 'UNMEASURED')

    for arm in ARMS:
        trials = load(res[arm] / 'lock-hold.json')
        if not trials:
            report['lockHold'][arm] = None
            continue
        out_arm = {}
        for mode in ('write', 'resend'):
            rows_ = [t for t in trials if t['mode'] == mode]
            ok = all(t['client']['status'] == 200 and t['holdsMs'] and not t['open'] and t['pollerExit'] == 0 for t in rows_)
            holds = [max(t['holdsMs']) for t in rows_ if t['holdsMs']]
            client = [t['client']['ms'] for t in rows_]
            out_arm[mode] = dict(n=len(rows_), allOk=ok, holdP50ms=quantile(holds, 0.5), holdP95ms=quantile(holds, 0.95),
                                 clientP50ms=quantile(client, 0.5), clientP95ms=quantile(client, 0.95))
        report['lockHold'][arm] = out_arm
    for mode in ('write', 'resend'):
        a, b = ((report['lockHold'][arm] or {}).get(mode) for arm in ARMS)
        report['lockHold'][mode + 'Verdict'] = 'MEASURED' if corpus == 'SAME' and a and b and a['allOk'] and b['allOk'] else 'UNMEASURED'
        report['lockHold'][mode + 'HoldP95Ratio'] = ratio(b and b['holdP95ms'], a and a['holdP95ms'])

    for arm in ARMS:
        sizes = load(res[arm] / 'relation-sizes.json')
        if sizes:
            by = {}
            for row in sizes:
                domain = row['schema'].removeprefix('nsdemo_')
                by[domain] = by.get(domain, 0) + int(row['totalBytes'])
            report['sizes'][arm] = {k: by[k] for k in sorted(by) if k in ('entries', 'treatments', 'devicestatus', 'profile', 'storagekeys')}
    return report


def table(report):
    lines = [f"corpus: {report['corpus']}", '',
             '| read | verdict | A p50 | A p95 | B p50 | B p95 | B/A p95 | A spread | B spread | content diffs |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    f = lambda v: '' if v is None else f'{v:.1f}'
    for op, r in report['reads'].items():
        a, b = r['arm-a'] or {}, r['arm-b'] or {}
        lines.append(f"| {op} | {r['verdict']} | {f(a.get('p50ms'))} | {f(a.get('p95ms'))} | {f(b.get('p50ms'))} | "
                     f"{f(b.get('p95ms'))} | {r['p95Ratio'] or ''} | {f(a.get('repeatP95SpreadMs'))} | "
                     f"{f(b.get('repeatP95SpreadMs'))} | {r['contentMismatches'] if r['contentMismatches'] is not None else ''} |")
    e = report['evaluator']
    lines += ['', f"evaluator CPU per cycle ({e['verdict']}): A {(e['arm-a'] or {}).get('cpuMsPerCycle')} ms, "
                  f"B {(e['arm-b'] or {}).get('cpuMsPerCycle')} ms, ratio {e['cpuPerCycleRatio']}"]
    for mode in ('write', 'resend'):
        a, b = ((report['lockHold'][arm] or {}).get(mode) or {} for arm in ARMS)
        lines.append(f"288-treatment {mode} clock hold ({report['lockHold'][mode + 'Verdict']}): "
                     f"A p50 {a.get('holdP50ms')} p95 {a.get('holdP95ms')} ms; B p50 {b.get('holdP50ms')} p95 {b.get('holdP95ms')} ms")
    return '\n'.join(lines)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--out', type=Path, required=True)
    args = cli.parse_args()
    result = score(args.out)
    (args.out / 'score.json').write_text(json.dumps(result, indent=2) + '\n')
    print(table(result))
