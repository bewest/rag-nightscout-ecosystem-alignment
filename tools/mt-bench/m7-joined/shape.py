"""The shape compiler: one declarative document describes a fixture, for a test and for a 3k capacity fixture alike.

A shape is groups of sites. Times are relative to the load ("now" is 0; the build anchor stands for it and the restore
moves the history to the real now). It compiles to the fixture builder's inputs: the looping_history_v2 spec, the roster
size and the optional tenant sets. The named presets in shapes/ are today's fixtures and compile to their exact specs.

    {"shape": 1, "seed": 20261121, "tenants": 20, "phaseSpread": "299s", "sets": {...},
     "groups": [{"name": "current", "count": "70%", "kind": "mix", "history": "2d"},
                {"name": "gappy",   "count": 1, "kind": "trio", "history": "7d", "gaps": [["-30h", "-24h"]]},
                {"name": "stopped", "count": 1, "kind": "aaps", "history": "14d", "lastReading": "-68h"},
                {"name": "new",     "count": 1, "kind": "loop", "history": "0d"},
                {"name": "bare",    "count": "10%", "kind": "cgm", "history": "2d", "profile": false}]}

shape     1. seed (default the generator's), tenants (the roster; needed for shares, else the sum of the counts),
          phaseSpread ("299s": each site's grid is shifted by up to this), sets (served/follower/import ordinal ranges,
          passed to the builder as they are).
group     count: a number or a share ("70%": round half up of tenants * share); every count must add to tenants.
          kind: loop, trio, aaps, cgm (a CGM-only site) or mix (the generator's hash roles and controllers, with `cgm`
          and `bare` shares in percent, default 20 and 50, and `deep`: {count, history, clone}).
          history: depth, "2d" to "60d" ("365d" in deep); "0d" is an empty site. Empty groups are placed last: the builder
          leaves its trailing ordinals unseeded, for connector catch-up.
          gaps: [[from, to], ...] holes in recent data; lastReading: trailing silence ("-68h"); gapDomains: which of
          entries, devicestatus, treatments they drop (default all). Times are "-30h", "-90m", "-2d" (<= 0).
          profile: false for a CGM-only site with no profile (cgm groups only).
A shape of one mix group (plus empty groups) compiles to the flat spec, and its role hashes rank the whole roster, empty
sites included; any other shape compiles to a `groups` spec (looping_history_v2.GROUP_KEYS), each group ranking its own sites.

    python3 shape.py <preset name | shape file> --anchor <unix ms on the 5 min grid>
prints {"spec", "tenants", "sets"}: the builder request's fields of those names (build.cjs, build-local.sh).
"""
import argparse
import json
import os
import re
import sys

import looping_history_v2 as g

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS = os.path.join(HERE, 'shapes')
TOP_KEYS = {'shape', 'name', 'seed', 'tenants', 'phaseSpread', 'sets', 'groups'}
GROUP_FIELDS = {'name', 'count', 'kind', 'history', 'gaps', 'lastReading', 'gapDomains', 'profile', 'cgm', 'bare', 'deep'}
DEEP_FIELDS = {'count', 'history', 'clone'}
UNITS = dict(d=86_400_000, h=3_600_000, m=60_000, s=1000)


class ShapeError(ValueError):
    pass


def need(condition, why):
    if not condition:
        raise ShapeError(why)


def ms(text, *, signed=False):
    """'-30h' -> -108000000; unsigned ('2d') for depths."""
    m = re.fullmatch(r'(-?)(\d+)([dhms])', text) if isinstance(text, str) else None
    need(m and (signed or not m.group(1)), 'time %r is not like %s' % (text, '-30h' if signed else '2d'))
    value = int(m.group(2)) * UNITS[m.group(3)]
    return -value if m.group(1) else value


def days(text, top=g.MAX_HISTORY_DAYS):
    value = ms(text)
    need(value % UNITS['d'] == 0, 'history %r is not whole days' % text)
    need(value // UNITS['d'] <= top, 'history %r is deeper than %dd' % (text, top))
    return value // UNITS['d']


def percent(value, what):
    need(type(value) is int and 0 <= value <= 100, '%s is not 0..100' % what)
    return value


def counts(groups, tenants):
    out = []
    for x in groups:
        c = x.get('count')
        m = re.fullmatch(r'(\d+)%', c) if isinstance(c, str) else None
        need(type(c) is int and c >= 1 or m, 'group %s: count %r' % (x.get('name'), c))
        need(type(c) is int or tenants is not None, 'a share needs "tenants"')
        out.append(c if type(c) is int else (tenants * int(m.group(1)) + 50) // 100)
    need(tenants is None or sum(out) == tenants, 'counts add up to %d, not tenants %d' % (sum(out), tenants))
    return out, sum(out)


def silence(x):
    out = {}
    if 'gaps' in x:
        need(isinstance(x['gaps'], list) and all(isinstance(p, list) and len(p) == 2 for p in x['gaps']), 'gaps are [[from, to], ...]')
        out['gaps'] = [[ms(a, signed=True), ms(b, signed=True)] for a, b in x['gaps']]
    if 'lastReading' in x:
        out['lastReading'] = ms(x['lastReading'], signed=True)
    if 'gapDomains' in x:
        out['gapDomains'] = x['gapDomains']
    return out


def compile(shape, anchor=None):
    """Shape (a dict, a file path or a preset name) -> {"spec", "tenants", "sets"?}."""
    if not isinstance(shape, dict):
        shape = load(shape)
    need(shape.get('shape') == 1 and set(shape) <= TOP_KEYS and isinstance(shape.get('groups'), list) and shape['groups'],
         'not a shape 1 document')
    groups = shape['groups']
    for x in groups:
        need(isinstance(x, dict) and set(x) <= GROUP_FIELDS, 'group fields are %s' % sorted(GROUP_FIELDS))
        need(x.get('kind') in ('mix', 'cgm', *g.KINDS), 'group %s: kind %r' % (x.get('name'), x.get('kind')))
        need('profile' not in x or (x['kind'] == 'cgm' and type(x['profile']) is bool), 'profile applies to cgm groups only')
        need(x['kind'] == 'mix' or not {'cgm', 'bare', 'deep'} & set(x), 'cgm, bare and deep apply to mix groups only')
    n, total = counts(groups, shape.get('tenants'))
    tenants = shape.get('tenants', total)
    sized = [(x, c) for x, c in zip(groups, n)]
    seeded = [(x, c) for x, c in sized if x.get('history', '2d') != '0d']
    empty = [(x, c) for x, c in sized if x.get('history', '2d') == '0d']
    need(seeded, 'a shape with no site that has history')
    tail = sum(c for _, c in empty)
    need(all(not ({'gaps', 'lastReading'} & set(x)) for x, _ in empty), 'an empty group has nothing to silence')
    base = dict(seed=shape.get('seed', g.DEFAULTS['seed']))
    spread = ms(shape['phaseSpread']) if 'phaseSpread' in shape else None
    flat = len(seeded) == 1 and seeded[0][0]['kind'] == 'mix'
    if not flat:
        need(not any('deep' in x for x, _ in seeded), 'deep belongs to a shape of one mix group')
    spec = dict(mode=g.MODE)
    if anchor is not None:
        spec['anchorUnixMs'] = anchor
    spec.update(base)
    parts = []
    for x, c in seeded:
        depth = days(x.get('history', '2d'))
        need(depth >= 2, 'history %r: at least 2d' % x.get('history'))
        part = dict(n=c)
        if x['kind'] == 'mix':
            deep = x.get('deep', {})
            need(set(deep) <= DEEP_FIELDS, 'deep fields are %s' % sorted(DEEP_FIELDS))
            part.update(cgmOnlyPercent=percent(x.get('cgm', 20), 'cgm'), cgmOnlyWithoutProfilePercent=percent(x.get('bare', 50), 'bare'),
                        deepHistoryTenants=deep.get('count', 0),
                        deepHistoryDays=days(deep['history'], g.MAX_DEEP_DAYS) if 'history' in deep else g.DEFAULTS['deepHistoryDays'])
        elif x['kind'] == 'cgm':
            part.update(cgmOnlyPercent=100, cgmOnlyWithoutProfilePercent=0 if x.get('profile', True) else 100)
        else:
            part.update(kind=x['kind'], cgmOnlyPercent=0)
        if depth > g.DAYS:
            part['historyDays'] = depth
        if x['kind'] == 'mix' and deep.get('clone'):
            part['deepTemplateClone'] = 1
        part.update(silence(x))
        parts.append(part)
    if flat:
        part = parts[0]
        part.pop('n')
        for k in ('cgmOnlyPercent', 'cgmOnlyWithoutProfilePercent', 'deepHistoryTenants', 'deepHistoryDays'):
            spec[k] = part.pop(k)
        if spread:
            spec['phaseSpreadMs'] = spread
        if 'historyDays' in part:
            spec['historyDays'] = part.pop('historyDays')
        if tail:
            spec['unseededTailTenants'] = tail
        spec.update(part)
    else:
        spec.update(cgmOnlyPercent=g.DEFAULTS['cgmOnlyPercent'], cgmOnlyWithoutProfilePercent=g.DEFAULTS['cgmOnlyWithoutProfilePercent'],
                    deepHistoryTenants=0, deepHistoryDays=g.DEFAULTS['deepHistoryDays'])
        if spread:
            spec['phaseSpreadMs'] = spread
        if tail:
            spec['unseededTailTenants'] = tail
        spec['groups'] = parts
    if anchor is not None:
        g.validate(spec)
        g.tenant_factory(spec, tenants)
    out = dict(spec=spec, tenants=tenants)
    if 'sets' in shape:
        out['sets'] = shape['sets']
    return out


def load(name_or_path):
    path = name_or_path if os.path.exists(name_or_path) else os.path.join(PRESETS, name_or_path + '.shape.json')
    need(os.path.exists(path), 'no shape file or preset %r (presets: %s)' % (name_or_path, ', '.join(presets())))
    with open(path) as f:
        return json.load(f)


def presets():
    return sorted(f[:-len('.shape.json')] for f in os.listdir(PRESETS) if f.endswith('.shape.json'))


def main(argv):
    cli = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    cli.add_argument('shape', help='a preset name (%s) or a shape file' % ', '.join(presets()))
    cli.add_argument('--anchor', type=int, required=True, help='build anchor, unix ms on the 5 minute grid')
    args = cli.parse_args(argv)
    try:
        print(json.dumps(compile(args.shape, anchor=args.anchor)))
    except ShapeError as error:
        sys.exit('SHAPE: %s' % error)


if __name__ == '__main__':
    main(sys.argv[1:])
