"""The K receipt: one `k-receipt.json` per sealed K case (round 3, lane H8).

It binds what ran (identity, the fixture and catalogue it restored, the tenant sets) to the condition transitions the
run recorded and the verdicts of the existing assessors. It reads retained evidence files only and invents nothing: a
field whose source file is absent is `UNMEASURED`, and a signal with no producer wired here is `NO-INSTRUMENT`; neither
is green. It is a receipt, not a gate: the three decided gates stay with the assessors.

  runtime/                     the case directory's runtime folder
    fresh-copy-receipt.json      restored (LOADED receipt of fixture-files/restore.cjs, via run.py)
    packet/catchup-gate.json     caught up (catch-up gate record)
    packet/load/setup-window.json, viewer-prime.json   ready (first frames, driver JWT setup)
    packet/load/window.json      window start and end
    packet/load/drain.json       drain end (the condition drain)
"""
import hashlib
import json
from pathlib import Path

import case_file
import tenant_sets

UNMEASURED = {'verdict': 'UNMEASURED'}
NO_INSTRUMENT = {'verdict': 'NO-INSTRUMENT'}
SIGNALS = ('wal', 'blockReads', 'connections', 'importThroughput', 'followerLag')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    try:
        value = json.loads(Path(path).read_bytes())
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def member_ids(roster, ranges):
    """Tenant ids of the ordinals in `ranges` over the roster in host order."""
    by_host = sorted(roster, key=lambda row: row['host'])
    return [by_host[i]['id'] for i in tenant_sets.ordinals(ranges)]


def sets_section(case, roster):
    parsed = tenant_sets.validate(case['sets'], case['tenants'])
    out = {}
    for name in tenant_sets.NAMES:
        ids = member_ids(roster, parsed[name]) if parsed[name] else []
        out[name] = {'ranges': case['sets'].get(name, []), 'count': len(ids),
                     'rangesSha256': tenant_sets.digest(case['sets'].get(name, [])),
                     'idsSha256': hashlib.sha256('\n'.join(ids).encode()).hexdigest()}
    return out


def transitions(runtime):
    runtime = Path(runtime)
    restored = read(runtime / 'fresh-copy-receipt.json')
    gate = read(runtime / 'packet/catchup-gate.json')
    setup = read(runtime / 'packet/load/setup-window.json')
    window = read(runtime / 'packet/load/window.json')
    drain = read(runtime / 'packet/load/drain.json')
    prime = runtime / 'packet/load/viewer-prime.json'

    def at(value, *path):
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        return value if value is not None else None

    return {
        'restored': {'status': at(restored, 'status'), 'pendingAtMs': at(restored, 'pendingAtMs'),
                     'loadSeconds': at(restored, 'loadSeconds')} if restored else UNMEASURED,
        'caughtUp': {'verdict': gate['verdict'], 'caughtUpAtMs': gate.get('caughtUpAtMs')} if gate and 'verdict' in gate else UNMEASURED,
        'ready': {'setupUntilUnixMs': at(setup, 'setupUntilUnixMs'),
                  'viewerPrimeSha256': sha256(prime) if prime.is_file() else None} if setup else UNMEASURED,
        'window': {'startSeconds': window['loadStartedAt'], 'endSeconds': window.get('loadEndedAt')}
                  if window and 'loadStartedAt' in window else UNMEASURED,
        'drainEnd': {'startedAtMs': drain['startedAtMs'], 'endAtMs': drain['endAtMs']}
                    if drain and 'startedAtMs' in drain and 'endAtMs' in drain else UNMEASURED,
    }


def assessors(runtime, served_ids, judge):
    """The existing assessor (m7-joined/assessor.py), restricted to the served set while the follower group runs."""
    load = Path(runtime) / 'packet/load'
    if not load.is_dir():
        return UNMEASURED
    try:
        product = judge(load, list(served_ids))
    except Exception as error:   # the assessor's own refusal is a measurement gap, never a pass
        return {'verdict': 'UNMEASURED', 'code': type(error).__name__}
    return {'verdict': product['verdict'], 'servedTenants': len(served_ids),
            'components': {name: {'verdict': c['verdict'], 'codes': c.get('codes')}
                           for name, c in product.get('components', {}).items()}}


def build(case, runtime, roster, *, evidence_id, judge, heads=None):
    """The receipt of one sealed K case. `roster` is the commissioned roster rows (id, host)."""
    case_file.need(case_file.k_case(case), 'CASE_RECEIPT_ONLY_FOR_K')
    pins = case['pins']
    builder = case_file.read(pins['builder']['receipt'])
    manifest = read(Path(runtime) / 'fresh-copy-receipt.json') or {}
    fixture = manifest.get('fixture') or {}
    parsed = tenant_sets.validate(case['sets'], case['tenants'])
    return {
        'version': 1, 'kind': 'k-receipt', 'case': case['name'], 'evidenceId': evidence_id,
        'identity': {
            'heads': {'core': pins['core']['commit'], 'deploy': pins['deploy']['commit'], 'harness': pins['harness'],
                      **(heads or {})},
            'images': {'app': pins['appImage']['reference'], 'postgres': pins['postgresImage']['reference'],
                       'fixture': builder.get('reference'), 'controller': pins['controllerImage']},
            'catalogue': case['catalogue'],
            'fixture': {'keySha256': fixture.get('keySha256'), 'manifestSha256': fixture.get('manifestSha256')},
            'base': {'path': case['base'], 'sha256': sha256(case['base'])},
            'stageBounds': case.get('stageBounds'),
        },
        'sets': sets_section(case, roster),
        'transitions': transitions(runtime),
        'assessors': assessors(runtime, member_ids(roster, parsed['served']), judge),
        # No producer is wired here: K reads WAL, block reads, connections and lag from the run's own observer files.
        'signals': {name: NO_INSTRUMENT for name in SIGNALS},
    }
