#!/usr/bin/env python3
"""Render one single-site shape (tests/fixtures/shapes/<name>.shape.json in core) from looping_history_v2.

  render_shape.py NAME [--days N] [--gap START_H END_H] [--last-reading H] [--domains entries,...] > NAME.shape.json

Tenant ordinal 0 of one, CGM-only with a profile (tiny documents). Times in the output are real ms/ISO values at the
fixed render anchor; the core loader shifts them to the moment of load. --days 0 renders an empty site.
Gap and last-reading hours are negative (before the anchor)."""
import argparse, json, sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import looping_history_v2 as g

STEP = 300_000
ANCHOR = 1_700_000_000_000 // STEP * STEP   # 2023-11-14, deliberately years before any run
H = 3_600_000

p = argparse.ArgumentParser()
p.add_argument('name'); p.add_argument('--days', type=int, default=0)
p.add_argument('--gap', nargs=2, type=float, action='append', default=[])
p.add_argument('--last-reading', type=float); p.add_argument('--domains')
a = p.parse_args()

cmd = 'render_shape.py ' + ' '.join(sys.argv[1:])
out = {'shape': 1, 'name': a.name, 'anchorMs': ANCHOR, 'render': cmd,
       'generator': 'tools/mt-bench/m7-joined/looping_history_v2.py (synthetic, seeded)', 'collections': {}}
if a.days:
    opts = dict(cgmOnlyPercent=100, cgmOnlyWithoutProfilePercent=0, historyDays=a.days)
    if a.gap: opts['gaps'] = [[int(s * H), int(e * H)] for s, e in a.gap]
    if a.last_reading is not None: opts['lastReading'] = int(a.last_reading * H)
    if a.domains: opts['gapDomains'] = a.domains.split(',')
    spec = g.default_spec(ANCHOR, **opts); g.validate(spec)
    t = g.tenant_factory(spec, 1)(0)
    out['spec'] = spec
    out['collections'] = {'entries': g.entries(t), 'treatments': g.treatments(t),
                          'devicestatus': g.devicestatus(t), 'profile': g.profiles(t)}
else:
    out['collections'] = {k: [] for k in ('entries', 'treatments', 'devicestatus', 'profile')}
out['counts'] = {k: len(v) for k, v in out['collections'].items()}
json.dump(out, sys.stdout, separators=(',', ':'), sort_keys=True); print()
