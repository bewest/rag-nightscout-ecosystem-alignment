"""The L3 weak-scaling point (round 5, lane HS, register F27): a case shape, not a mechanism.

L3 is half of L2's topology (realtime K, evaluator K each halved) at half the served load, on the same fixture, so each
slice serves the same number of tenants as at L2 while each evaluator slice now holds twice the resident tenants. It is a
separate case (a redeploy from a fresh copy), not a K-change restart. The result is the L3/L2 ratio of per-slice
throughput, reported beside its prediction error (C7(6)); nothing here fails a run (C5(1)).

  l3_case(l2)     the L3 case file from the L2 case file: slices halved (at least 1), the served prefix halved, no
                  rolling restart, no earlier points, the fixture, pins and workload otherwise unchanged. The viewer count
                  follows the served set (case_file refuses a workload that disagrees), so an authored
                  workload.logicalPollingClients is dropped.
  ratio(l2, l3)   per role, over the two points' sliceRows (k_signals.slice_rows): the per-slice rate (completions per
                  second for the evaluator, frames per second for realtime) summed over slices and divided by K, L3 over
                  L2. 1.0 is linear; below 1.0 a slice does less work per second when K halves. With `predicted`
                  ({role: ratio}) the error is measured against it: (measured - predicted) / predicted.
"""
import copy

import case_file
import tenant_sets

RATE = {'evaluator': 'completionsPerSecond', 'realtime': 'framesPerSecond'}


def l3_case(l2, name=None, case_name=None):
    case_file.need(case_file.k_case(l2), 'L3_NEEDS_A_K_CASE')
    case = copy.deepcopy(l2)
    k_evaluator, k_realtime = case_file.evaluator_k(l2), l2['slices']['realtime']
    case_file.need(k_evaluator >= 2 or k_realtime >= 2, 'L3_L2_TOPOLOGY_CANNOT_BE_HALVED')
    case['slices'] = {'evaluator': max(1, k_evaluator // 2), 'realtime': max(1, k_realtime // 2)}
    case.pop('evaluatorTenantsPerSlice', None)
    served = tenant_sets.size(tenant_sets.validate(l2['sets'], l2['tenants'])['served'])
    case['sets'] = {**case['sets'], 'served': [[0, served // 2]]}
    for field in ('points', 'rollingRestart'):
        case.pop(field, None)
    workload = case.get('workload', {})
    workload.pop('logicalPollingClients', None)
    case['name'] = name or l2['name'] + '-l3'
    case['caseName'] = case_name or l2['caseName'] + '-l3'
    case['notes'] = 'L3 weak-scaling point derived from %s: half the topology at half the served load, same fixture.' % l2['name']
    case_file.validate(case)
    return case


def per_slice(rows, role):
    cell = (rows or {}).get('roles', {}).get(role) if isinstance(rows, dict) and rows.get('verdict') == 'OBSERVED' else None
    if not cell or not cell['K']:
        return None
    rates = [r.get(RATE[role]) for r in cell['bySlice'].values()]
    return None if any(v is None for v in rates) else {'K': cell['K'], 'perSlice': sum(rates) / cell['K']}


def ratio(l2_rows, l3_rows, predicted=None):
    out = {'verdict': 'OBSERVED', 'basis': 'per-slice completions per second (evaluator) and frames per second (realtime), L3 over L2',
           'roles': {}}
    for role in RATE:
        a, b = per_slice(l2_rows, role), per_slice(l3_rows, role)
        if a is None or b is None or not a['perSlice']:
            out['roles'][role] = {'verdict': 'UNMEASURED', 'reason': 'no per-slice %s at L2 or L3' % RATE[role]}
            continue
        cell = {'verdict': 'OBSERVED', 'kL2': a['K'], 'kL3': b['K'], 'perSliceL2': round(a['perSlice'], 4),
                'perSliceL3': round(b['perSlice'], 4), 'ratio': round(b['perSlice'] / a['perSlice'], 4)}
        if predicted and role in predicted:
            cell.update(predicted=predicted[role], error=round((cell['ratio'] - predicted[role]) / predicted[role], 4))
        out['roles'][role] = cell
    if all(c['verdict'] != 'OBSERVED' for c in out['roles'].values()):
        return {'verdict': 'UNMEASURED', 'reason': 'no role measured at both points'}
    return out
