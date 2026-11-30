"""WM's client mix through a key map: `python3 mixmap.py [SERVED] > mix-addition.yaml` (default 2,690 served).

The mix file (client-mix-v1.json: classes, ops, cadences, rates, sourced/assumed labels) stays WM's; inputs/mixes/wm-key-map.yaml
says which model operation class each WM class or op feeds and how its rate turns into per-tenant requests per hour.
"""
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
MAP = HERE / 'inputs/mixes/wm-key-map.yaml'


def build(served, mix_path=None, map_path=MAP):
    km = yaml.safe_load(open(map_path))
    mix = json.loads(Path(mix_path or HERE.parent / km['mixFile']).read_text())
    share = km['population']['aapsShare']['value']
    rates = {}

    def add(fam, op, per_hour, label, source):
        r = rates.setdefault(fam, {}).setdefault(op, {'perHour': 0.0, 'label': label, 'source': source})
        r['perHour'] += per_hour
    for name, spec in km['map'].items():
        cls = mix['classes'][name]
        label = cls['label']
        src = 'client-mix-v1 %s: %s' % (name, '; '.join(cls.get('sources', []))[:120])
        if spec['shape'] == 'chain':
            chain = mix['classes'].get(cls.get('chainWith'), cls)    # the share and cadence live in the chain's head class
            per_chain_h = share * chain['pollingShare'] * 3600 / 300.0   # AAPS devicestatus cycle, 300 s (the class cadence is prose in the mix file)
            add(spec['family'], spec['op'], per_chain_h * len(cls['ops']), label, src)
        elif spec['shape'] == 'perTenantPerDay':
            for op, target in spec['byOp'].items():
                add(spec['family'], target, cls['ops'][op]['perTenantPerDay'] / 24.0, label, src)
        elif spec['shape'] == 'fleetEvery':
            add(spec['family'], spec['op'], 3600.0 / cls['everySeconds'] / served, label, src)
        else:
            raise ValueError('MIXMAP_SHAPE_' + spec['shape'])
    return {'mix': {'name': 'client-mix-v1 via wm-key-map', 'families': {f: {'rates': r} for f, r in rates.items()}}}


if __name__ == '__main__':
    print(yaml.safe_dump(build(int(sys.argv[1]) if len(sys.argv) > 1 else 2690), sort_keys=False))
