"""Disjoint tenant sets of one K case (round 3, decision follower-share-assumed).

`sets` names tenants by ordinal: half-open ranges [start, end) over the roster in host order (the order the seed's roles
and the looping driver's ordinary prefix use). `served` is the ordinary uploader group and must be the prefix [0, n) the
driver takes; `follower` is the connector group; `import` (optional) is the migration cohort, commissioned and empty: one
range, the roster's tail, which the fixture leaves unseeded (history `unseededTailTenants`) and track 1 leaves idle. The sets never overlap and every range lies inside the roster. The
check runs at validation, before any workload entry, so an overlapping or out-of-range set never reaches a run.
"""
import hashlib
import json

NAMES = ('served', 'follower', 'import')


def need(ok, code):
    if not ok:
        raise ValueError('K8S_SETS_' + code)


def ranges(value, name):
    need(isinstance(value, list) and value, 'EMPTY_' + name.upper())
    out = []
    for item in value:
        need(isinstance(item, list) and len(item) == 2 and all(type(x) is int for x in item) and item[0] < item[1], 'RANGE_' + name.upper())
        out.append((item[0], item[1]))
    return out


def validate(sets, tenants):
    """The (served, follower) ranges of a `sets` value over a roster of `tenants`; refuses anything else."""
    need(isinstance(sets, dict) and set(sets) <= set(NAMES) and 'served' in sets, 'FIELDS')
    taken = []
    parsed = {}
    for name in NAMES:
        if name not in sets:
            parsed[name] = []
            continue
        parsed[name] = ranges(sets[name], name)
        for start, end in parsed[name]:
            need(0 <= start and end <= tenants, 'OUT_OF_RANGE_' + name.upper())
        taken += [(start, end, name) for start, end in parsed[name]]
    taken.sort()
    for (a_start, a_end, a_name), (b_start, b_end, b_name) in zip(taken, taken[1:]):
        need(a_end <= b_start, 'OVERLAP')
    served = parsed['served']
    need(len(served) == 1 and served[0][0] == 0, 'SERVED_NOT_PREFIX')
    need(not parsed['import'] or (len(parsed['import']) == 1 and parsed['import'][0][1] == tenants), 'IMPORT_NOT_TAIL')
    return parsed


def size(parsed):
    return sum(end - start for start, end in parsed)


def ordinals(parsed):
    return [i for start, end in parsed for i in range(start, end)]


def digest(sets):
    """The hash the receipt carries for one set."""
    return hashlib.sha256(json.dumps(sets, separators=(',', ':')).encode()).hexdigest()
