"""Client mix (M7_CLIENT_MIX) in workload.js: the real script evaluated in node with only k6 imports mocked.

Each class issues its ops at its modulus; the red control (v3 share 0, range rates 0, editDeletePercent 0) issues none of them; an
absent mix leaves the script's behaviour identical to the baseline commit; mix requests never touch scenario_* or m7_http_*.
Synthetic data only."""
import collections
import copy
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import adapter
import looping_driver as D
import looping_history_v2 as V

sys.path.insert(0, str(Path(adapter.ROOT) / 'tools/mt-bench/kubernetes'))
from workloads import client_mix as CM

BASELINE = '824ec1d37e'
ANCHOR = 1_763_683_200_000
SPEC = V.default_spec(ANCHOR)
SCRIPT = Path(adapter.ROOT) / 'tools/mt-bench/capacity/k6/workload.js'

INSPECT = r"""
const fs = require('fs'), vm = require('vm');
const [script, tenantsFile, envJson, calls] = process.argv.slice(1);
const env = Object.assign({ACCEL: '1', HOT_FACTOR: '1', DURATION: '1800', RUN_ID: 'run-x', RUN_START: '1763683200000',
  BASE_URL: 'http://api.test', M7_WORKLOAD_MIX: 'realistic-v1',
  SHAPES: 'w_sgv,w_devicestatus,w_treatments_v3,r_sgv,r_devicestatus,r_treatments,r_status'}, JSON.parse(envJson));
const requests = [], samples = [];
const scenario = {name: '', iterationInTest: 0};
class Counter { constructor (name) { this.name = name; } add (value, tags) { samples.push({name: this.name, value, tags: tags || {}}); } }
function record (method, url, body, params) {
  const u = new URL(url), docs = body ? [].concat(JSON.parse(body)) : [];
  requests.push({method, path: u.pathname, query: u.search, token: u.searchParams.get('token'), host: params && params.headers && params.headers.Host,
    bearer: Boolean(params && params.headers && params.headers.Authorization), name: params && params.tags && params.tags.name,
    docs: docs.length, device: docs.length ? (docs[0].device || docs[0].enteredBy || null) : null, types: docs.map(d => d.type || d.eventType || 'status'),
    scenario: scenario.name, iteration: scenario.iterationInTest});
  return {status: 200};
}
const http = {post: (url, body, params) => record('POST', url, body, params), get: (url, params) => record('GET', url, null, params),
  expectedStatuses: () => null, request: (m, url, body, params) => record(m, url, body, params),
  batch: reqs => reqs.map(r => record(r.method, r.url, r.body, r.params))};
const context = {__ENV: env, SharedArray: function (_, fn) { return fn(); }, open: () => fs.readFileSync(tenantsFile, 'utf8'),
  Counter, http, exec: {scenario, vu: {idInTest: 1}}, sleep: () => {}, console: {log () {}}, URL};
let source = fs.readFileSync(script, 'utf8').replace(/^import .*;$/gm, '').replace(/^export /gm, '');
const names = ['options', 'w_sgv', 'w_devicestatus', 'w_treatments_v3', 'r_status'];
const run = vm.runInNewContext(source + '\n({' + names.join(',') + '});', context);
for (const [name, n] of JSON.parse(calls)) for (let i = 0; i < n; i++) { scenario.name = name; scenario.iterationInTest = i; run[name](); }
console.log(JSON.stringify({scenarios: run.options.scenarios, thresholds: Object.keys(run.options.thresholds), requests, samples}));
"""


def roster(n, seed=7):
    rows = [{'id': '%08d-0000-4000-8000-000000000000' % i, 'host': 't%05d.test' % i, 'token': 'tok%05d' % i, 'jwt': 'jwt%05d' % i}
            for i in range(n)]
    random.Random(seed).shuffle(rows)
    return rows


def evaluate(rows, env, calls, script=SCRIPT):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'tenants.json'
        path.write_text(json.dumps(rows))
        done = subprocess.run(['node', '-e', INSPECT, str(script), str(path), json.dumps(env), json.dumps(list(calls))],
                              capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr[-1500:])
    return json.loads(done.stdout)


def mix_env(mix, targets=None, **extra):
    env = dict(D.environment(D.SHAPE_V2), M7_CLIENT_MIX=CM.environment(mix), **extra)
    if targets is not None:
        env['M7_CLIENT_MIX_TARGETS'] = json.dumps(targets)
    return env


def preset(**change):
    """client-mix-v1 with some rates replaced: share, range={op: perDay}, every (backlog everySeconds)."""
    mix = copy.deepcopy(CM.load('client-mix-v1'))
    c = mix['classes']
    if 'share' in change:
        c['v3_last_modified']['pollingShare'] = change['share']
    for op, rate in change.get('range', {}).items():
        c['range_read']['ops'][op]['perTenantPerDay'] = rate
    if 'every' in change:
        c['backlog']['everySeconds'] = change['every']
    if 'gap' in change:
        c['backlog']['gapCycles'] = change['gap']
    if 'all_range' in change:
        for spec in c['range_read']['ops'].values():
            spec['perTenantPerDay'] = change['all_range']
    return CM.validate(mix)


def mixed(requests):
    return [r for r in requests if (r['name'] or '').startswith('MIX ')]


def total(samples, name, **tags):
    return sum(s['value'] for s in samples if s['name'] == name and all(s['tags'].get(k) == v for k, v in tags.items()))


def polls(i, share):
    return ((i * 2654435761) & 0xffffffff) % 1000 < share * 1000


class Mix(unittest.TestCase):
    N = 300

    @classmethod
    def setUpClass(cls):
        base = roster(cls.N)
        cls.rows = D.annotate(SPEC, base, base)
        cls.index = {r['token']: i for i, r in enumerate(cls.rows)}
        cls.kind = {i: r['loopKind'] for i, r in enumerate(cls.rows)}
        cls.counts = D.kind_counts(SPEC, cls.N)

    def devicestatus(self, mix, **extra):
        slots = D.wheel_slots(self.counts)  # one whole 20-cycle wheel
        return evaluate(self.rows, mix_env(mix, **extra), [('w_devicestatus', slots)])

    # ---- absent mix
    def test_absent_mix_changes_nothing_against_the_baseline_script(self):
        env = D.environment(D.SHAPE_V2)
        calls = [('w_devicestatus', 400), ('w_treatments_v3', 300), ('w_sgv', 100), ('r_status', 200)]
        now = evaluate(self.rows, env, calls)
        self.assertFalse(mixed(now['requests']))
        self.assertFalse([s for s in now['samples'] if s['name'].startswith('m7_mix_')])
        self.assertFalse([t for t in now['thresholds'] if 'm7_mix' in t])
        with tempfile.TemporaryDirectory() as d:
            old = Path(d) / 'baseline.js'
            shown = subprocess.run(['git', '-C', str(adapter.ROOT), 'show', BASELINE + ':tools/mt-bench/capacity/k6/workload.js'],
                                   capture_output=True, text=True)
            if shown.returncode:
                self.skipTest('baseline commit not available')
            old.write_text(shown.stdout)
            before = evaluate(self.rows, env, calls, script=old)
        # The JWT renewal counters (TOKEN-RENEW) are not part of the mix; the synthetic roster never renews.
        now['thresholds'] = [t for t in now['thresholds'] if not t.startswith('m7_jwt_renewal')]
        for key in ('scenarios', 'thresholds', 'requests', 'samples'):
            self.assertEqual(now[key], before[key], key)

    def test_the_mix_leaves_the_seven_scenarios_unchanged(self):
        env = D.environment(D.SHAPE_V2)
        plain = evaluate(self.rows, env, [])
        with_mix = evaluate(self.rows, mix_env(preset()), [])
        self.assertEqual(plain['scenarios'], with_mix['scenarios'])
        self.assertEqual(len(plain['scenarios']), 7)

    def test_zero_thresholds_exist_for_every_configured_tag_combination(self):
        out = evaluate(self.rows, mix_env(preset()), [])
        keys = set(out['thresholds'])
        ops = {'v3_last_modified': ['v3_status', 'v3_last_modified'], 'v3_history': ['v3_entries_history', 'v3_treatments_history', 'v3_devicestatus_history'],
               'range_read': list(CM.load('client-mix-v1')['classes']['range_read']['ops']), 'backlog': ['bl_entries', 'bl_treatments', 'bl_devicestatus']}
        self.assertIn('m7_mix_http_requests', keys)
        for cls, names in ops.items():
            self.assertIn('m7_mix_events{mix_class:%s}' % cls, keys)
            self.assertIn('m7_mix_documents{mix_class:%s}' % cls, keys)
            for op in names:
                for status in ('2xx', '4xx', '5xx', 'transport'):
                    self.assertIn('m7_mix_requests{mix_class:%s,op:%s,status_class:%s}' % (cls, op, status), keys)

    # ---- v3 chain
    def test_v3_chain_follows_aaps_post_0_for_the_polling_share(self):
        out = self.devicestatus(preset(share=0.5))
        aaps = [i for i, k in self.kind.items() if k == 'aaps']
        chosen = [i for i in aaps if polls(i, 0.5)]
        self.assertTrue(0 < len(chosen) < len(aaps), (len(chosen), len(aaps)))
        reqs = mixed(out['requests'])
        chains = collections.Counter(self.index[r['token']] if r['token'] else None for r in reqs)
        by_host = collections.Counter(r['host'] for r in reqs)
        self.assertEqual(sum(by_host.values()), 5 * 20 * len(chosen))
        self.assertEqual(set(by_host), {self.rows[i]['host'] for i in chosen})
        self.assertTrue(all(r['method'] == 'GET' and r['bearer'] for r in reqs))
        paths = collections.Counter(r['path'].split('/history/')[0] for r in reqs)
        self.assertEqual(paths, collections.Counter({'/api/v3/status': 20 * len(chosen), '/api/v3/lastModified': 20 * len(chosen),
                                                       '/api/v3/entries': 20 * len(chosen), '/api/v3/treatments': 20 * len(chosen),
                                                       '/api/v3/devicestatus': 20 * len(chosen)}))
        history = [r for r in reqs if '/history/' in r['path']]
        self.assertTrue(all(r['query'] == '?limit=500' for r in history))
        s = out['samples']
        self.assertEqual(total(s, 'm7_mix_http_requests'), len(reqs))
        self.assertEqual(total(s, 'm7_mix_events', mix_class='v3_last_modified'), 20 * len(chosen))
        self.assertEqual(total(s, 'm7_mix_requests', mix_class='v3_history', op='v3_entries_history', status_class='2xx'), 20 * len(chosen))
        # mix requests never count as scenario or m7_http requests: those match the devicestatus POSTs only
        posts = [r for r in out['requests'] if r['method'] == 'POST']
        self.assertEqual(total(s, 'm7_http_attempts'), len(posts))
        self.assertEqual(total(s, 'scenario_request_attempts'), len(posts))
        self.assertEqual(total(s, 'scenario_http_responses'), len(posts))

    def test_share_one_polls_every_aaps_tenant_and_only_aaps(self):
        out = self.devicestatus(preset(share=1))
        aaps = {self.rows[i]['host'] for i, k in self.kind.items() if k == 'aaps'}
        self.assertEqual({r['host'] for r in mixed(out['requests'])}, aaps)

    def test_red_control_v3_share_zero_issues_no_chain(self):
        out = self.devicestatus(preset(share=0))
        self.assertFalse(mixed(out['requests']))
        self.assertEqual(total(out['samples'], 'm7_mix_http_requests'), 0)
        self.assertEqual(total(out['samples'], 'm7_mix_events'), 0)
        self.assertTrue(out['requests'])  # the uploads still run

    # ---- range reads
    def range_run(self, mix, n, targets=None):
        return evaluate(self.rows, mix_env(mix, targets), [('r_status', n)])

    def due(self, n, every, k):
        return sum(1 for it in range(n) if (it + 7 * k) % every == every - 1)

    def test_range_reads_are_issued_at_their_modulus_and_aimed_at_the_targets(self):
        n, targets = 2000, [3, 17, 42, 99]
        out = self.range_run(preset(), n, targets)
        ops = list(CM.load('client-mix-v1')['classes']['range_read']['ops'].items())
        reqs = mixed(out['requests'])
        by = collections.Counter(r['name'] for r in reqs)
        host = 96  # r_status iterations per tenant-day at the 900 s cadence
        for k, (op, spec) in enumerate(ops):
            every = round(host / spec['perTenantPerDay'])
            self.assertEqual(by['MIX ' + op], self.due(n, every, k), op)
        self.assertTrue(all(r['method'] == 'GET' and not r['bearer'] for r in reqs))
        self.assertEqual({self.index[r['token']] for r in reqs}, set(targets))
        self.assertEqual(total(out['samples'], 'm7_mix_http_requests'), len(reqs))
        self.assertEqual(total(out['samples'], 'm7_mix_events', mix_class='range_read'), len(reqs))
        # the status reads themselves are untouched (one per iteration) and the only scenario traffic
        self.assertEqual(total(out['samples'], 'm7_http_attempts', http_shape='r_status'), n)
        self.assertEqual(total(out['samples'], 'scenario_request_attempts'), n)

    def test_range_read_windows_and_counts_follow_the_corpus_shapes(self):
        out = self.range_run(preset(all_range=96), 40, [5])
        reqs = mixed(out['requests'])
        by = {r['name']: r for r in reqs}
        self.assertIn('count=16128', by['MIX lf14_entries']['query'])
        self.assertIn('find[type][$ne]=cal', by['MIX lf14_entries']['query'].replace('%5B', '[').replace('%5D', ']').replace('%24', '$'))
        self.assertIn('count=103680', by['MIX lf90_entries']['query'])
        self.assertIn('count=9000', by['MIX lf90_treatments']['query'])
        self.assertNotIn('count', by['MIX report_devicestatus']['query'])
        # a report op walks 14-day chunks back from the iteration's nominal time
        from urllib.parse import urlparse, parse_qs
        chunks = []
        for r in reqs:
            if r['name'] == 'MIX report_entries':
                q = parse_qs(urlparse('http://x' + r['path'] + r['query']).query)
                chunks.append((int(q['find[date][$lt]'][0]) - int(q['find[date][$gte]'][0])))
        self.assertTrue(chunks and set(chunks) == {14 * 86400000})

    def test_without_targets_the_iterations_own_tenant_is_read(self):
        out = self.range_run(preset(all_range=96), 20)
        tokens = [r['token'] for r in mixed(out['requests'])]
        self.assertTrue(len(set(tokens)) > 5)

    def test_red_control_range_rates_zero_issue_no_range_read(self):
        out = self.range_run(preset(all_range=0), 2000, [1, 2])
        self.assertFalse(mixed(out['requests']))
        self.assertEqual(total(out['samples'], 'm7_mix_http_requests'), 0)
        self.assertEqual(total(out['samples'], 'm7_http_attempts', http_shape='r_status'), 2000)

    def test_a_range_rate_above_the_host_cadence_is_refused(self):
        with self.assertRaisesRegex(RuntimeError, 'M7_CLIENT_MIX_RATE'):
            self.range_run(preset(range={'lf14_entries': 97}), 1)
        self.range_run(preset(range={'lf14_entries': 96}), 1)   # exactly the host cadence is allowed

    def test_targets_outside_the_roster_are_refused(self):
        with self.assertRaisesRegex(RuntimeError, 'M7_CLIENT_MIX_TARGETS'):
            self.range_run(preset(), 1, [self.N])

    # ---- backlog
    def test_backlog_replays_the_loop_burst_on_treatment_iterations(self):
        loopers = sum(1 for k in self.kind.values() if k is not None)
        every = round(60 * 1000 * loopers / D.V2_TREATMENT_CYCLE_MS)
        events = 6
        out = evaluate(self.rows, mix_env(preset(every=60)), [('w_treatments_v3', every * events)])
        reqs = [r for r in out['requests'] if (r['name'] or '').startswith('MIX bl_')]
        by = collections.Counter(r['name'] for r in reqs)
        self.assertEqual(by['MIX bl_entries'], events)
        self.assertEqual(by['MIX bl_treatments'], events)
        statuses = [r for r in reqs if r['name'] == 'MIX bl_devicestatus']
        per_event = len(statuses) // events
        self.assertTrue(40 <= per_event <= 52, per_event)   # about 49 POSTs of 25 for 1.35 statuses per cycle over 900 cycles
        self.assertTrue(all(r['docs'] <= 25 for r in statuses))
        entries = [r for r in reqs if r['name'] == 'MIX bl_entries']
        self.assertEqual({r['docs'] for r in entries}, {900})
        self.assertTrue(all(r['device'] == 'run-x-bl' for r in reqs))
        self.assertTrue(all(r['path'].startswith('/api/v1/') and r['token'] for r in reqs))
        loops = {self.rows[i]['token'] for i, k in self.kind.items() if k == 'loop'}
        order = []
        for r in entries:
            order.append(r['token'])
        self.assertTrue(set(order) <= loops)
        self.assertEqual(len(set(order)), events)   # round robin: distinct Loop tenants
        s = out['samples']
        self.assertEqual(total(s, 'm7_mix_events', mix_class='backlog'), events)
        docs = sum(r['docs'] for r in reqs)
        self.assertEqual(total(s, 'm7_mix_documents', mix_class='backlog'), docs)
        self.assertEqual(total(s, 'm7_mix_http_requests'), len(reqs))
        # the regular treatment uploads are untouched and the only m7_http traffic
        uploads = [r for r in out['requests'] if not (r['name'] or '').startswith('MIX ')]
        self.assertEqual(total(s, 'm7_http_attempts'), len(uploads))

    def test_backlog_with_no_loop_tenant_or_a_far_interval_issues_nothing(self):
        out = evaluate(self.rows, mix_env(preset(every=10 ** 6)), [('w_treatments_v3', 500)])
        self.assertFalse(mixed(out['requests']))

    # ---- edit/delete control (R5-X's field, the third red-control knob)
    def test_edit_delete_percent_zero_issues_no_edit_or_delete(self):
        on = evaluate(self.rows, dict(D.environment(D.SHAPE_V2), M7_EDIT_DELETE_PERCENT='10'), [('w_sgv', 100), ('w_treatments_v3', 100)])
        off = evaluate(self.rows, dict(D.environment(D.SHAPE_V2), M7_EDIT_DELETE_PERCENT='0'), [('w_sgv', 100), ('w_treatments_v3', 100)])
        ed = lambda out: [r for r in out['requests'] if (r['name'] or '').startswith('ED ')]
        self.assertTrue(ed(on))
        self.assertFalse(ed(off))
        self.assertEqual(total(off['samples'], 'm7_edit_delete_requests'), 0)

    def test_a_mix_requires_looping_v2(self):
        env = dict(M7_CLIENT_MIX=CM.environment(preset()))
        with self.assertRaisesRegex(RuntimeError, 'M7_CLIENT_MIX_CONFIGURATION|M7_DRIVER_SHAPE|JSON|undefined|Cannot'):
            evaluate(self.rows, env, [])


if __name__ == '__main__':
    unittest.main()
