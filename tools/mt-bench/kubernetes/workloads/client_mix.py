"""Client mix (client-mix-v1): load, validate and project a workload mix for capacity/k6/workload.js.

A mix is configuration only. Each class rides on an existing k6 scenario's iterations (workload.js, `M7_CLIENT_MIX`),
so the seven scenarios, the driver plan and the roster codec are unchanged. Labels are `sourced` (a corpus id or an
AID-model line) or `assumed`; no rate here is measured. Nothing in this module gates a run.
"""
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLASSES = ('v3_last_modified', 'v3_history', 'range_read', 'backlog')
LABELS = ('sourced', 'assumed')
OP = re.compile(r'^[a-z0-9_]{1,40}$')
PLACEHOLDERS = {'fromIso', 'fromMs', 'toIso', 'toMs', 'sinceMs', 'count', 'limit'}
AUTH = ('v1-token', 'v3-jwt')
PRESET = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')

TOP = {'version', 'kind', 'name', 'basis', 'documentation', 'classes'}
DOCUMENTATION = {'uploads', 'editDelete', 'notDriven'}
COMMON = {'family', 'label', 'shapeLabel', 'sources', 'note', 'cadence', 'ops'}
EXTRA = {'v3_last_modified': {'pollingShare'},
         'v3_history': {'chainWith', 'sinceSeconds', 'limit'},
         'range_read': set(),
         'backlog': {'everySeconds', 'gapCycles', 'statusChunk'}}
OP_KEYS = {'method', 'path', 'auth'}
RANGE_OP_KEYS = OP_KEYS | {'spanDays', 'chunks', 'count', 'perTenantPerDay'}


class MixError(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise MixError('CLIENT_MIX_' + code)


def number(value, low=0, high=math.inf):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def strings(value):
    return isinstance(value, list) and value and all(isinstance(s, str) and s for s in value)


def validate(mix):
    """Strict: an unknown key refuses. Returns the mix."""
    need(isinstance(mix, dict) and set(mix) <= TOP and {'version', 'kind', 'name', 'classes'} <= set(mix), 'FIELDS')
    need(mix['version'] == 1 and mix['kind'] == 'm7-client-mix', 'VERSION')
    need(isinstance(mix['name'], str) and PRESET.fullmatch(mix['name']), 'NAME')
    need(isinstance(mix.get('basis', ''), str), 'BASIS')
    doc = mix.get('documentation', {})
    need(isinstance(doc, dict) and set(doc) <= DOCUMENTATION, 'DOCUMENTATION_FIELDS')
    classes = mix['classes']
    need(isinstance(classes, dict) and classes and set(classes) <= set(CLASSES), 'CLASS_NAMES')
    seen = set()
    for name, row in classes.items():
        need(isinstance(row, dict) and set(row) <= COMMON | EXTRA[name] and {'family', 'label', 'sources', 'ops'} <= set(row),
             'CLASS_FIELDS:' + name)
        need(isinstance(row['family'], str) and row['label'] in LABELS and row.get('shapeLabel', 'sourced') in LABELS
             and strings(row['sources']), 'CLASS_LABEL:' + name)
        ops = row['ops']
        need(isinstance(ops, dict) and ops, 'OPS:' + name)
        for op, spec in ops.items():
            need(isinstance(op, str) and OP.fullmatch(op) and op not in seen, 'OP_NAME')
            seen.add(op)
            allowed = RANGE_OP_KEYS if name == 'range_read' else OP_KEYS
            need(isinstance(spec, dict) and set(spec) <= allowed and OP_KEYS <= set(spec), 'OP_FIELDS:' + op)
            need(spec['method'] in ('GET', 'POST') and spec['auth'] in AUTH and isinstance(spec['path'], str)
                 and spec['path'].startswith('/api/v'), 'OP_VALUE:' + op)
            need(set(re.findall(r'\{([A-Za-z]+)\}', spec['path'])) <= PLACEHOLDERS, 'OP_PLACEHOLDER:' + op)
            if name == 'range_read':
                need(set(spec) == RANGE_OP_KEYS and integer(spec['spanDays'], 1, 3660) and integer(spec['chunks'], 1, 400)
                     and integer(spec['count'], 0, 1_000_000) and number(spec['perTenantPerDay'], 0, 1e6), 'RATE:' + op)
        if name == 'v3_last_modified':
            need(number(row.get('pollingShare'), 0, 1), 'POLLING_SHARE')
        if name == 'v3_history':
            need(row.get('chainWith') == 'v3_last_modified' and 'v3_last_modified' in classes, 'CHAIN')
            need(integer(row.get('sinceSeconds'), 1, 86400) and integer(row.get('limit'), 1, 1000), 'HISTORY_WINDOW')
        if name == 'backlog':
            need(number(row.get('everySeconds'), 1, 10 ** 7) and integer(row.get('gapCycles'), 1, 5000)
                 and integer(row.get('statusChunk'), 1, 500), 'BACKLOG')
            need(set(ops) == {'bl_entries', 'bl_treatments', 'bl_devicestatus'}, 'BACKLOG_OPS')
    return mix


def load(selection):
    """A preset name read from this directory, or an inline object (the red control). Validated either way."""
    if isinstance(selection, str):
        need(PRESET.fullmatch(selection), 'PRESET_NAME')
        path = HERE / (selection + '.json')
        need(path.is_file(), 'PRESET_UNKNOWN')
        selection = json.loads(path.read_text())
    return validate(selection)


def environment(mix):
    """The compact runtime JSON for M7_CLIENT_MIX (read by workload.js). Zero-rate ops stay listed so their counters publish."""
    mix = validate(mix)
    c = mix['classes']
    out = {'v': 1, 'name': mix['name']}
    row = c.get('v3_last_modified')
    if row:
        hist = c.get('v3_history')
        out['v3'] = {'share': row['pollingShare'],
                     'status': [[op, s['path']] for op, s in row['ops'].items()],
                     'history': [[op, s['path']] for op, s in hist['ops'].items()] if hist else [],
                     'sinceMs': hist['sinceSeconds'] * 1000 if hist else 0, 'limit': hist['limit'] if hist else 0}
    row = c.get('range_read')
    if row:
        out['range'] = [{'op': op, 'path': s['path'], 'perDay': s['perTenantPerDay'], 'spanDays': s['spanDays'],
                         'chunks': s['chunks'], 'count': s['count']} for op, s in row['ops'].items()]
    row = c.get('backlog')
    if row:
        out['backlog'] = {'everySeconds': row['everySeconds'], 'gapCycles': row['gapCycles'], 'statusChunk': row['statusChunk'],
                          'entries': row['ops']['bl_entries']['path'], 'treatments': row['ops']['bl_treatments']['path'],
                          'devicestatus': row['ops']['bl_devicestatus']['path']}
    return json.dumps(out, separators=(',', ':'), sort_keys=True)


def targets(spec, provisioned_hosts, roster_rows, provisioned_count=None):
    """Roster indices of `deep`-role tenants: the history generator's roles over the host-sorted provisioned tenants, as
    looping_driver.annotate assigns kinds. `provisioned_hosts` may be the sorted prefix that is the ordinary roster when
    `provisioned_count` gives the full provisioned size (ordinals are positions in sorted host order either way)."""
    import looping_driver
    hm = looping_driver.history_module(spec)
    hm.validate(spec)
    hosts = sorted(provisioned_hosts)
    count = len(hosts) if provisioned_count is None else provisioned_count
    need(count >= len(hosts) and len(set(hosts)) == len(hosts), 'PROVISIONED_HOSTS')
    roles = hm.roles(spec, count)
    deep = {hosts[i] for i in range(len(hosts)) if roles[i] == 'deep'}
    return [i for i, row in enumerate(roster_rows) if row['host'] in deep]


def offered(mix, kind_counts, served, host_cycle_seconds=900):
    """Read-derived nominal rates per class for the receipt and describe (requests per second; documents for the backlog).
    `kind_counts` is looping_driver.kind_counts; `served` the served tenant count."""
    mix = validate(mix)
    c = mix['classes']
    out = {}
    aaps = kind_counts.get('aaps', 0)
    row = c.get('v3_last_modified')
    if row:
        share = row['pollingShare']
        # one chain per AAPS devicestatus post; AAPS posts once per 300 s cycle
        chains = aaps * share / 300
        out['v3_last_modified'] = {'chainsPerSecond': chains, 'requestsPerSecond': chains * len(row['ops']),
                                   'label': row['label']}
        hist = c.get('v3_history')
        if hist:
            out['v3_history'] = {'chainsPerSecond': chains, 'requestsPerSecond': chains * len(hist['ops']), 'label': hist['label']}
    row = c.get('range_read')
    if row:
        per_op = {op: served * s['perTenantPerDay'] / 86400 for op, s in row['ops'].items()}
        out['range_read'] = {'requestsPerSecond': sum(per_op.values()), 'byOp': per_op, 'label': row['label']}
    row = c.get('backlog')
    if row:
        loops = kind_counts.get('loop', 0)
        events = 1 / row['everySeconds'] if loops else 0
        # 1 SGV array + 1 dose array + statuses (1.35 per cycle) in POSTs of statusChunk; documents: sgv + doses (226 of 288 cycles, as looping-backlog.js) + statuses
        statuses = row['gapCycles'] * 1.35
        requests = 2 + math.ceil(statuses / row['statusChunk'])
        documents = row["gapCycles"] * (1 + 226 / 288) + statuses
        out['backlog'] = {'eventsPerSecond': events, 'requestsPerSecond': events * requests, 'documentsPerSecond': events * documents,
                          'label': row['label']}
    return out
