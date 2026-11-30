"""A case's pre-registered capacity prediction and its score (the `capacityModel` case field). A convergence signal
(C7(6)), never a gate: a failed or missing score is UNMEASURED and nothing here fails a run.

  predict(spec)            render time: the scenario (plus overlays) evaluated, one quantity table per sweep point, with the
                           sha256 of every input file, so the prediction is fixed before the run
  score(prediction, doc)   after the run: doc is receipt_drivers.py's drivers.json; the prediction error per quantity and the
                           median and maximum absolute error per role (the grouping backtest.py reports)

`spec` is {"scenario": PATH, "overlays": [PATH, ...]}, paths relative to this directory (or absolute).
"""
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backtest
import capmodel

KIND = 'capacity-prediction'


def _path(p):
    p = Path(p)
    return p if p.is_absolute() else HERE / p


def _sha(p):
    return hashlib.sha256(_path(p).read_bytes()).hexdigest()


def _clean(x):
    if isinstance(x, float) and math.isinf(x):
        return 'saturated'
    return x


def inputs(spec):
    sc = capmodel.load_file(spec['scenario'])
    names = list(sc.get('include', [])) + list(spec.get('overlays', [])) + [spec['scenario']]
    return {n: _sha(n) for n in names}


def predict(spec):
    if not isinstance(spec, dict) or set(spec) - {'scenario', 'overlays'} or not isinstance(spec.get('scenario'), str):
        raise ValueError('CAPACITY_MODEL_SPEC')
    results = capmodel.run(_path(spec['scenario']), as_json=True, overlays=[_path(o) for o in spec.get('overlays', [])])
    points = []
    for r in results:
        if r['kind'] not in ('predict', 'sweep'):
            raise ValueError('CAPACITY_MODEL_QUESTION_NOT_PREDICT:' + r['kind'])
        points.append({'name': r['name'], 'topology': {k: r['topology'].get(k) for k in ('activeTenants', 'kEvaluator', 'kRealtime', 'apiReplicas')},
                       'quantities': {k: _clean(v) for k, v in backtest.predicted(r['result'], 'B').items()}})
    return {'version': 1, 'kind': KIND, 'label': 'read-derived', 'preRegistered': True, 'signal': 'convergence, never a gate',
            'spec': spec, 'inputSha256': inputs(spec), 'points': points}


def _error(measured, predicted, key, saturated_obs):
    if isinstance(measured, bool):
        return 'ok' if predicted == measured else 'MISS'
    if predicted == 'saturated':
        return 'sat'
    if saturated_obs and key.startswith('realtime.frameP95'):
        return 'MISS(pred %.1f s)' % predicted
    return predicted / measured - 1 if measured else None


def score(prediction, doc):
    pts = doc['points']
    if len(pts) != len(prediction['points']):
        return {'verdict': 'UNMEASURED', 'reason': 'PREDICTION_POINTS_%d_RECEIPT_POINTS_%d' % (len(prediction['points']), len(pts))}
    out, roles = [], {}
    for pred, p in zip(prediction['points'], pts):
        obs = backtest.observed(p)
        rows = {}
        for k, v in obs.items():
            e = _error(v, pred['quantities'][k], k, obs['realtime.saturated'])
            rows[k] = {'measured': v, 'predicted': pred['quantities'][k], 'error': e}
            if isinstance(e, float):
                roles.setdefault(k.split('.')[0] + ('-latency' if 'p95' in k.lower() else '-resources'), []).append(abs(e))
        out.append({'point': p['point'], 'prediction': pred['name'], 'rows': rows})
    per_role = {}
    for role, v in sorted(roles.items()):
        v.sort()
        per_role[role] = {'median': v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2, 'max': max(v), 'n': len(v)}
    return {'verdict': 'SCORED', 'signal': 'convergence, never a gate', 'predictionInputSha256': prediction['inputSha256'],
            'points': out, 'perRole': per_role}
