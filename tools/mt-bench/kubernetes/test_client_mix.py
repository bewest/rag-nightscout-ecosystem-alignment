"""Client mix (client-mix-v1): schema, runtime environment, deep targets, offered rates, roster plumbing and the receipt reduction.
Synthetic data only; no cluster."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import kube_adapter  # noqa: F401  (puts m7-joined on the path)
import k_instr
import looping_driver
import looping_history_v2 as V
import native_input as codec
import native_load as load
import workload_runtime as runtime
from test_native_input import NativeInput
from test_native_load import SCRIPT
from workloads import client_mix as CM

ANCHOR = 1_763_683_200_000


def need(ok, code):
    if not ok:
        raise ValueError(code)


def preset():
    return copy.deepcopy(CM.load('client-mix-v1'))


class Schema(unittest.TestCase):
    def test_the_preset_loads_by_name_and_inline_and_labels_every_class(self):
        mix = CM.load('client-mix-v1')
        self.assertEqual(set(mix['classes']), set(CM.CLASSES))
        self.assertTrue(all(c['label'] in CM.LABELS and c['sources'] for c in mix['classes'].values()))
        self.assertEqual(CM.load(mix), mix)
        self.assertEqual(mix['documentation']['editDelete']['field'], 'editDeletePercent')   # R5-X's field, documentation only

    def test_the_environment_is_compact_json_that_keeps_zero_rate_ops(self):
        mix = preset()
        for spec in mix['classes']['range_read']['ops'].values():
            spec['perTenantPerDay'] = 0
        text = CM.environment(mix)
        out = json.loads(text)
        self.assertNotIn(' ', text)
        self.assertEqual([r['perDay'] for r in out['range']], [0] * 7)
        self.assertEqual(out['v3']['share'], 0.5)
        self.assertEqual(out['v3']['sinceMs'], 300000)
        self.assertEqual([op for op, _ in out['v3']['history']], ['v3_entries_history', 'v3_treatments_history', 'v3_devicestatus_history'])
        self.assertEqual(out['backlog']['gapCycles'], 900)

    def refuses(self, change, code=None):
        mix = preset()
        change(mix)
        with self.assertRaisesRegex(CM.MixError, code or 'CLIENT_MIX_'):
            CM.validate(mix)

    def test_schema_refusals(self):
        ranges = lambda m: m['classes']['range_read']['ops']
        cases = [
            (lambda m: m.update(extra=1), 'FIELDS'),
            (lambda m: m['classes'].update(unknown={}), 'CLASS_NAMES'),
            (lambda m: m['classes']['backlog'].update(extra=1), 'CLASS_FIELDS'),
            (lambda m: ranges(m)['lf14_entries'].update(extra=1), 'OP_FIELDS'),
            (lambda m: m['classes']['v3_history']['ops'].update({'Bad-Op': copy.deepcopy(m['classes']['v3_history']['ops']['v3_entries_history'])}), 'OP_NAME'),
            (lambda m: ranges(m).update({'x' * 41: copy.deepcopy(ranges(m)['lf14_entries'])}), 'OP_NAME'),
            (lambda m: ranges(m).update({'Upper': copy.deepcopy(ranges(m)['lf14_entries'])}), 'OP_NAME'),
            (lambda m: ranges(m)['lf14_entries'].update(perTenantPerDay=-1), 'RATE'),
            (lambda m: ranges(m)['lf14_entries'].update(perTenantPerDay=float('nan')), 'RATE'),
            (lambda m: ranges(m)['lf14_entries'].update(perTenantPerDay=float('inf')), 'RATE'),
            (lambda m: ranges(m)['lf14_entries'].update(perTenantPerDay='1'), 'RATE'),
            (lambda m: ranges(m)['lf14_entries'].update(perTenantPerDay=True), 'RATE'),
            (lambda m: ranges(m)['lf14_entries'].update(path='/api/v1/entries.json?x={nope}'), 'OP_PLACEHOLDER'),
            (lambda m: ranges(m)['lf14_entries'].update(auth='cookie'), 'OP_VALUE'),
            (lambda m: m['classes']['v3_last_modified'].update(pollingShare=1.5), 'POLLING_SHARE'),
            (lambda m: m['classes']['v3_last_modified'].update(label='measured'), 'CLASS_LABEL'),
            (lambda m: m['classes']['v3_history'].update(chainWith='range_read'), 'CHAIN'),
            (lambda m: m['classes']['backlog'].update(everySeconds=0), 'BACKLOG'),
            (lambda m: m['classes']['backlog']['ops'].pop('bl_entries'), 'BACKLOG_OPS'),
            (lambda m: m['documentation'].update(rates=1), 'DOCUMENTATION_FIELDS'),
        ]
        for change, code in cases:
            with self.subTest(code=code):
                self.refuses(change, code)
        with self.assertRaisesRegex(CM.MixError, 'PRESET_UNKNOWN'):
            CM.load('client-mix-v9')
        with self.assertRaisesRegex(CM.MixError, 'PRESET_NAME'):
            CM.load('../workloads/small')


class Runtime(unittest.TestCase):
    W = {'workloadMix': 'realistic-v1', 'driverShape': 'looping-v2', 'loadSeconds': 1800, 'logicalPollingClients': 0, 'probeEveryMs': 300000}

    def test_validate_and_environment(self):
        w = dict(self.W, clientMix='client-mix-v1')
        runtime.validate(w, need)
        self.assertEqual(json.loads(runtime.environment(w, {}, need)['M7_CLIENT_MIX'])['name'], 'client-mix-v1')
        runtime.validate(dict(self.W, clientMix=preset()), need)

    def test_absent_clientmix_leaves_the_environment_unchanged(self):
        env = runtime.environment(dict(self.W), {}, need)
        self.assertNotIn('M7_CLIENT_MIX', env)
        self.assertNotIn('M7_CLIENT_MIX_TARGETS', env)
        self.assertEqual(env, runtime.environment(dict(self.W), {}, need))

    def test_refusals(self):
        for w, code in ((dict(self.W, driverShape='looping-v1', clientMix='client-mix-v1'), 'WORKLOAD_CLIENT_MIX_DRIVER_SHAPE'),
                        ({k: v for k, v in dict(self.W, clientMix='client-mix-v1').items() if k != 'driverShape'}, 'WORKLOAD_DRIVER_SHAPE|WORKLOAD_CLIENT_MIX_DRIVER_SHAPE'),
                        (dict(self.W, clientMix=7), 'WORKLOAD_CLIENT_MIX_DRIVER_SHAPE'),
                        (dict(self.W, clientMix='client-mix-v9'), 'WORKLOAD_CLIENT_MIX'),
                        (dict(self.W, clientMix=dict(preset(), extra=1)), 'WORKLOAD_CLIENT_MIX')):
            with self.assertRaisesRegex(ValueError, code):
                runtime.validate(w, need)


class Targets(unittest.TestCase):
    SPEC = dict(V.default_spec(ANCHOR), deepHistoryTenants=10)

    def rows(self, n):
        return [{'host': 'h%05d.test' % i} for i in range(n)]

    def test_targets_are_the_deep_role_tenants_in_roster_order(self):
        rows = self.rows(100)
        shuffled = rows[::-1]
        got = CM.targets(self.SPEC, [r['host'] for r in shuffled], shuffled)
        roles = V.roles(self.SPEC, 100)
        deep_hosts = {rows[i]['host'] for i in range(100) if roles[i] == 'deep'}
        self.assertEqual(len(got), 10)
        self.assertEqual({shuffled[i]['host'] for i in got}, deep_hosts)
        self.assertEqual(got, sorted(got))

    def test_a_partial_prefix_with_the_provisioned_count_matches_the_full_roster(self):
        rows = self.rows(100)
        full = CM.targets(self.SPEC, [r['host'] for r in rows], rows)
        prefix = rows[:60]
        self.assertEqual(CM.targets(self.SPEC, [r['host'] for r in prefix], prefix, provisioned_count=100), [i for i in full if i < 60])

    def test_no_deep_tenants_gives_no_targets(self):
        rows = self.rows(50)
        self.assertEqual(CM.targets(V.default_spec(ANCHOR), [r['host'] for r in rows], rows), [])


class Offered(unittest.TestCase):
    def test_nominal_rates_at_490_served_match_the_design_figures(self):
        counts = looping_driver.kind_counts(V.default_spec(ANCHOR), 490)
        got = CM.offered(CM.load('client-mix-v1'), counts, 490)
        self.assertAlmostEqual(got['v3_last_modified']['requestsPerSecond'] + got['v3_history']['requestsPerSecond'],
                               counts['aaps'] * 0.5 * 5 / 300, places=9)
        self.assertAlmostEqual(got['range_read']['requestsPerSecond'], 490 * (2 + 2 / 7 + 6) / 86400, places=3)
        self.assertAlmostEqual(got['backlog']['eventsPerSecond'], 1 / 1800)
        self.assertEqual(round(got['range_read']['byOp']['lf14_entries'] * 86400 / 490), 1)

    def test_a_zero_rate_mix_offers_nothing(self):
        mix = preset()
        mix['classes']['v3_last_modified']['pollingShare'] = 0
        for spec in mix['classes']['range_read']['ops'].values():
            spec['perTenantPerDay'] = 0
        got = CM.offered(mix, {'loop': 3, 'aaps': 3, 'trio': 3, 'cgm': 3}, 12)
        self.assertEqual(got['v3_last_modified']['requestsPerSecond'], 0)
        self.assertEqual(got['range_read']['requestsPerSecond'], 0)


class Roster(NativeInput):
    """native_load.package sets M7_CLIENT_MIX_TARGETS from the roster only when clientMix is present."""
    test_new_input_uses_no_api_roster_and_binds_selected_data_to_fixture_seed = None
    test_looping_roles_survive_private_delivery_and_bind_the_roster_digest = None
    test_raw_compatibility_and_exact_10k_gzip_roundtrip = None

    def env_of(self, mix, count=100, partial=None):
        c, job, options, rows = self.package(count)
        c['history'] = dict(V.default_spec(1_763_683_200_000), deepHistoryTenants=10)
        del c['workload']['offeredRps']
        c['workload'].update(workloadMix='realistic-v1', driverShape='looping-v2')
        if mix:
            c['workload']['clientMix'] = mix
        provisioned = looping_driver.annotate(c['history'], rows, rows)
        selected = sorted(provisioned, key=lambda r: r['host'])[:partial] if partial else provisioned
        if partial:
            c['ordinaryRosterTenants'] = partial
        rendered, _, _ = load.package(c, job, SCRIPT, selected, input_codec=codec.PRIVATE, **options)
        env = {e['name']: e['value'] for e in rendered['spec']['template']['spec']['containers'][0]['env']}
        return env, selected, c

    def test_targets_come_from_the_roster_and_absent_mix_adds_nothing(self):
        env, rows, c = self.env_of('client-mix-v1')
        targets = json.loads(env['M7_CLIENT_MIX_TARGETS'])
        self.assertEqual(len(targets), 10)
        self.assertEqual(targets, CM.targets(c['history'], [r['host'] for r in rows], rows))
        self.assertEqual(json.loads(env['M7_CLIENT_MIX'])['name'], 'client-mix-v1')
        bare, _, _ = self.env_of(None)
        self.assertNotIn('M7_CLIENT_MIX', bare)
        self.assertNotIn('M7_CLIENT_MIX_TARGETS', bare)

    def test_a_partial_roster_targets_only_its_own_deep_tenants(self):
        env, rows, c = self.env_of('client-mix-v1', partial=60)
        targets = json.loads(env['M7_CLIENT_MIX_TARGETS'])
        full = CM.targets(c['history'], sorted(r['host'] for r in self.package(100)[3]), sorted(self.package(100)[3], key=lambda r: r['host']))
        self.assertTrue(set(targets) <= set(range(60)))
        self.assertEqual(targets, [i for i in full if i < 60])


class WorkloadClasses(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.load = Path(self.tmp.name)

    def summary(self, metrics):
        (self.load / 'k6-summary.json').write_text(json.dumps({'metrics': {k: {'count': v} for k, v in metrics.items()}}))

    def statements(self, text):
        def row(q, calls, query):
            return {'queryid': q, 'role': 'api', 'db': 'd', 'toplevel': True, 'calls': calls, 'hit': calls, 'read': 0, 'execMs': calls, 'query': query}
        rows = [(0, 0), (120, 1)]
        (self.load / 'statements.jsonl').write_text('\n'.join(json.dumps(
            {'at': at, 'info': {'stats_reset': 'r'}, 'rows': [row('a', n, text), row('u', n, 'UPDATE t SET x = $1')]}) for at, n in
            ((90, 0), (210, 120))))

    def test_counts_rates_and_statements_per_class(self):
        self.summary({'m7_mix_requests{mix_class:range_read,op:lf14_entries,status_class:2xx}': 6,
                      'm7_mix_requests{mix_class:range_read,op:lf14_entries,status_class:5xx}': 2,
                      'm7_mix_requests{mix_class:backlog,op:bl_entries,status_class:2xx}': 3,
                      'm7_mix_requests{mix_class:v3_history,op:v3_entries_history,status_class:2xx}': 0,
                      'm7_mix_events{mix_class:range_read}': 8, 'm7_mix_events{mix_class:backlog}': 3,
                      'm7_mix_documents{mix_class:backlog}': 2700, 'm7_mix_http_requests': 11,
                      'm7_http_attempts{http_shape:w_sgv}': 40,
                      'm7_edit_delete{op:v3_tx_create,status_class:2xx}': 4})
        self.statements('SELECT d FROM devicestatus_days WHERE x = $1')
        got = k_instr.workload_classes(self.load, {'start': 100, 'end': 200})
        self.assertEqual(got['verdict'], 'OBSERVED')
        self.assertEqual(got['classes']['range_read'], {'requests': 8, 'requestsPerSecond': 0.08, 'events': 8, 'eventsPerSecond': 0.08,
                                                        'documents': 0, 'documentsPerSecond': 0.0, 'byOp': {'lf14_entries': 8},
                                                        'statusClasses': {'2xx': 6, '5xx': 2}})
        self.assertEqual(got['classes']['backlog']['documents'], 2700)
        self.assertIn('v3_history', got['classes'])   # configured with zero requests stays visible
        self.assertNotIn('v3_last_modified', got['classes'])
        self.assertEqual(got['httpMixRequests'], 11)
        self.assertEqual(got['uploadAttemptsByShape']['w_sgv'], 40)
        self.assertEqual(got['uploadAttemptsByShape']['w_devicestatus'], 'UNMEASURED')
        self.assertEqual(got['editDeleteByOp'], {'v3_tx_create': 4})
        self.assertEqual(got['socketEditDelete']['callsByRole'], {'api': {'UPDATE': 120, 'DELETE': 0}})
        self.assertEqual(got['devicestatusDays']['callsByRole'], {'api': 120})
        self.assertEqual(got['timeCycleVariance']['verdict'], 'UNMEASURED')

    def test_devicestatus_days_not_found_is_unmeasured_never_zero(self):
        self.summary({'m7_mix_requests{mix_class:backlog,op:bl_entries,status_class:2xx}': 1})
        self.statements('SELECT 1')
        got = k_instr.workload_classes(self.load, {'start': 100, 'end': 200})
        self.assertEqual(got['devicestatusDays']['verdict'], 'UNMEASURED')
        self.assertEqual(k_instr.devicestatus_days(self.load, {'start': 100, 'end': 200}, self.load / 'none.jsonl')['verdict'], 'UNMEASURED')

    def test_no_mix_counters_is_unmeasured(self):
        self.assertEqual(k_instr.workload_classes(self.load, {'start': 0, 'end': 10})['verdict'], 'UNMEASURED')
        self.summary({'m7_http_attempts{http_shape:w_sgv}': 3})
        self.assertIn('clientMix off', k_instr.workload_classes(self.load, {'start': 0, 'end': 10})['reason'])

    def test_time_cycle_variance_reduces_the_bins(self):
        class Tsdb:
            def query_range(self, expr, start, end, step):
                assert 'phase="time"' in expr and step == 30
                return [{'labels': {}, 'values': [(0, '164'), (30, '574'), (60, '164'), (90, '574')]}]
        got = k_instr.time_cycle_variance(Tsdb(), {'start': 0, 'end': 120})
        self.assertEqual((got['bins'], got['mean'], got['min'], got['max']), (4, 369.0, 164.0, 574.0))
        self.assertAlmostEqual(got['sd'], 236.71, places=2)

        class Empty:
            def query_range(self, *a):
                return []
        self.assertEqual(k_instr.time_cycle_variance(Empty(), {'start': 0, 'end': 120})['verdict'], 'UNMEASURED')


class Publication(unittest.TestCase):
    """native-publication.cjs retains the mix counters with bounded labels (its metric filter, evaluated in node)."""
    CODE = r"""const fs=require('fs'),src=fs.readFileSync(process.argv[1],'utf8');
    const code=src.slice(src.indexOf('const shapes = '),src.indexOf('function writeSummary'))+';({retainMetric})';
    const {retainMetric}=require('vm').runInNewContext(code,{counters:{test:()=>false}});
    console.log(JSON.stringify(JSON.parse(process.argv[2]).map(n=>retainMetric(n))));"""

    def retained(self, names):
        out = subprocess.run(['node', '-e', self.CODE, str(Path(__file__).with_name('native-publication.cjs')), json.dumps(names)],
                             capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_mix_counters_are_kept_and_unbounded_labels_are_dropped(self):
        keep = ['m7_mix_requests{mix_class:range_read,op:lf14_entries,status_class:2xx}', 'm7_mix_http_requests',
                'm7_mix_events{mix_class:backlog}', 'm7_mix_documents{mix_class:v3_history}']
        drop = ['m7_mix_requests{mix_class:other,op:x,status_class:2xx}', 'm7_mix_requests{mix_class:backlog,op:Bad-Op,status_class:2xx}',
                'm7_mix_requests{mix_class:backlog,op:bl_entries,status_class:900}', 'm7_mix_unknown']
        self.assertEqual(self.retained(keep), [True] * 4)
        self.assertEqual(self.retained(drop), [False] * 4)
        self.assertEqual(self.retained(['m7_edit_delete{op:v3_tx_patch,status_class:2xx}']), [True])   # existing names unchanged


if __name__ == '__main__':
    unittest.main()
