"""Case file: every pin, count and target is an input; the evaluator settings are the campaign case defaults."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

import case_file

ENV = {'api': [],
       'evaluator': [{'name': 'NS_CONSUMER_PASS_PREREAD', 'value': 'true'}, {'name': 'NS_CONSUMER_ONE_SELECT', 'value': 'true'}],
       'realtime': []}
SHA = lambda c: c * 40
DIG = lambda c: 'sha256:' + c * 64


def base():
    return {'version': 1, 'campaign': 'b0', 'caseDeadlineSeconds': 1000, 'maxAttempts': 1, 'runner': 'standard',
            'cases': [{'name': 'ladder'}], 'controllerImage': 'x@' + DIG('0'), 'nodePools': ['b0-app', 'b0-pg'],
            'controllerNodeSelector': {case_file.POOL_LABEL: 'b0-app'}, 'pullSecret': 'registry-b0',
            'store': {'bucket': 'b0', 'endpoint': 'http://s3.b0-store.svc:8333', 'capacityBytes': 1},
            'standard': {'core': '/c', 'binding': '/d', 'template': '/t', 'images': {},
                         'caseDefaults': {'nodePool': 'b0-app', 'binding': {
                             'apiReplicas': 6, 'pools': {'api': 8}, 'slices': {'evaluator': 32, 'realtime': 8},
                             'postgresSizing': '10k', 'roleEnv': copy.deepcopy(ENV),
                             'postgresNode': {'nodeSelector': {case_file.POOL_LABEL: 'b0-pg'}, 'taint': {'key': 'k', 'value': 'v'}}}},
                         'profile': {'population': {'provisionedTenants': 10000, 'ordinaryRosterTenants': 10000},
                                     'workload': {'logicalPollingClients': 26000}, 'referencePins': {}},
                         'freshCopy': None}}


def case(tmp, kind='paid', layout='document', builder_layout=None, fixture_tenants=None):
    tmp = Path(tmp)
    (tmp/'base.json').write_text(json.dumps(base()))
    receipt = {'reference': 'b@' + DIG('b'), 'imageId': DIG('c'), 'source': {'core': SHA('a'), 'deploy': SHA('d'), 'harness': SHA('e')}}
    if builder_layout:
        receipt['storageLayout'] = builder_layout
    if fixture_tenants is not None:
        receipt['tenants'] = fixture_tenants
    (tmp/'builder.json').write_text(json.dumps(receipt))
    c = {'version': 1, 'name': 'n', 'campaign': 'b1', 'caseName': 'ladder', 'base': str(tmp/'base.json'),
         'pins': {'core': {'commit': SHA('a')}, 'deploy': {'commit': SHA('d')},
                  'harness': SHA('f'), 'builder': {'receipt': str(tmp/'builder.json')},
                  'appImage': {'reference': 'a@' + DIG('1'), 'imageId': DIG('2')},
                  'postgresImage': {'reference': 'p@' + DIG('3'), 'imageId': DIG('4')}, 'controllerImage': 'c@' + DIG('5')},
         'storageLayout': layout, 'tenants': 1000, 'slices': {'evaluator': 3, 'realtime': 1}, 'apiReplicas': 2,
         'evaluator': {'roleEnv': 'campaign-defaults'},
         'freshCopy': {'streams': 4, 'loadSeconds': 100, 'millicpu': 1, 'memoryMiB': 1, 'postgresGiB': 1, 'storageClass': 's'},
         'target': {'kind': kind}}
    if layout == 'lean':
        c['storageKeysNamespace'] = 'nsdemo_storagekeys'
    if kind == 'paid':
        c['launch'] = {'context': 'ctx', 'ownerLabel': 'owner-1', 'appHourlyUsd': 0.75, 'pgHourlyUsd': 1.0, 'appCount': 3,
                       'pgCount': 1, 'appShape': 'g-16vcpu-64gb', 'pgShape': 'm-16vcpu-128gb', 'ceilingUsd': 20, 'port': 18426, 'storeCapacityGiB': 64, 'pgTaint': 'k=v:NoSchedule'}
    if kind == 'prepaid':
        c['target'] = {'kind': 'prepaid', 'nodes': {'big': 'big-1', 'small': 'small-1'},
                       'placement': {'controller': 'big', 'store': 'small', 'postgres': 'big', 'loadJob': 'small'},
                       'storeNamespace': 'b1-store', 'pullSecretSource': {'namespace': 'default', 'name': 'reg'}}
    return c


class CaseFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def manifest(self, **kw):
        return case_file.build_manifest(case(self.tmp.name, **kw), check_git=False)

    def test_a_per_slice_target_leaves_evaluator_k_to_the_binding(self):
        # Deploy e7582ab derives K = ceil(tenantCount / evaluatorTenantsPerSlice); an authored slices.evaluator would override it.
        c = case(self.tmp.name)
        c['slices'] = {'realtime': 1}
        c['evaluatorTenantsPerSlice'] = 333
        self.assertEqual(case_file.evaluator_k(case_file.validate(c)), 4)
        binding = case_file.build_manifest(c, check_git=False)['standard']['caseDefaults']['binding']
        self.assertEqual((binding['slices'], binding['evaluatorTenantsPerSlice']), ({'realtime': 1}, 333))
        for slices, target, code in (({'evaluator': 3, 'realtime': 1}, 333, 'CASE_SLICES'), ({'realtime': 1}, 0, 'CASE_EVALUATOR_TENANTS_PER_SLICE'),
                                     ({'realtime': 1}, 0.5, 'CASE_EVALUATOR_TENANTS_PER_SLICE')):
            bad = dict(c, slices=slices, evaluatorTenantsPerSlice=target)
            with self.assertRaisesRegex(case_file.CaseError, code):
                case_file.validate(bad)

    def test_evaluator_k_follows_the_roster_above_the_old_bound(self):
        # C5(6), 2026-12-04: slice counts follow the inputs; only core's slice limit (1024) bounds K.
        c = case(self.tmp.name)
        c['slices'] = {'realtime': 64}
        c['evaluatorTenantsPerSlice'] = 10
        self.assertEqual(case_file.evaluator_k(case_file.validate(c)), 100)
        authored = dict(c, slices={'evaluator': 64, 'realtime': 64})
        authored.pop('evaluatorTenantsPerSlice')
        self.assertEqual(case_file.evaluator_k(case_file.validate(authored)), 64)
        over = dict(authored, slices={'evaluator': 1025, 'realtime': 1})
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_EVALUATOR_K_ABOVE_1024'):
            case_file.validate(over)

    def test_an_input_with_one_api_replica_is_refused_before_render(self):
        for count in (1, 0, 17, True, '2'):
            c = case(self.tmp.name)
            c['apiReplicas'] = count
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_API_REPLICAS'):
                case_file.validate(c)
        import plannable
        with self.assertRaisesRegex(ValueError, 'API_REPLICAS'):
            plannable.point(2, api_replicas=1)

    def test_pins_counts_and_campaign_come_from_the_case_file(self):
        m = self.manifest()
        s = m['standard']
        self.assertEqual((m['campaign'], m['controllerImage']), ('b1', 'c@' + DIG('5')))
        self.assertEqual((s['core'], s['binding']), (str(case_file.pin_checkout('core', SHA('a'))), str(case_file.pin_checkout('deploy', SHA('d')))))
        self.assertEqual(s['core'], '/mnt/data/nightscout-workspace/worktrees/pins/cgm-remote-monitor/' + SHA('a'))
        self.assertEqual(s['images']['app']['deploy'], SHA('d'))
        self.assertEqual(s['profile']['population'], {'provisionedTenants': 1000, 'ordinaryRosterTenants': 1000})
        b = s['caseDefaults']['binding']
        self.assertEqual((b['slices'], b['apiReplicas'], b['postgresSizing']), ({'evaluator': 3, 'realtime': 1}, 2, '10k'))
        self.assertEqual(m['nodePools'], ['b1-app', 'b1-pg'], 'the paid target keeps provider pools, renamed to the campaign')
        self.assertEqual(s['caseDefaults']['nodePool'], 'b1-app')
        self.assertEqual(m['caseDeadlineSeconds'], 1000 + 100 + case_file_overhead())
        self.assertAlmostEqual(case_file.tenants_per_slice(case(self.tmp.name)), 333.33, 1)

    def test_evaluator_env_is_the_campaign_case_defaults(self):
        self.assertEqual(self.manifest()['standard']['caseDefaults']['binding']['roleEnv'], ENV)
        red = case(self.tmp.name)
        red['evaluator'] = {'roleEnv': [{'name': 'NS_EVALUATOR_RESIDENT_MAX', 'value': '96'}]}
        with self.assertRaisesRegex(case_file.CaseError, 'CAMPAIGN_DEFAULTS'):
            case_file.validate(red)
        poisoned = base()
        poisoned['standard']['caseDefaults']['binding']['roleEnv']['evaluator'].append({'name': 'NS_EVALUATOR_RESIDENT_MAX', 'value': '9'})
        c = case(self.tmp.name)
        Path(self.tmp.name, 'base.json').write_text(json.dumps(poisoned))
        with self.assertRaisesRegex(Exception, 'RESIDENT_MAX'):
            case_file.build_manifest(c, check_git=False)

    def test_resident_max_lands_last_on_the_evaluator_and_other_names_stay_refused(self):
        # C5(8): the one case-level evaluator row, after the campaign rows (the binding drops its rendered row).
        c = case(self.tmp.name)
        c['evaluator'] = {'roleEnv': 'campaign-defaults', 'residentMax': 600}
        env = case_file.build_manifest(c, check_git=False)['standard']['caseDefaults']['binding']['roleEnv']
        self.assertEqual(env['evaluator'], ENV['evaluator'] + [{'name': 'NS_EVALUATOR_RESIDENT_MAX', 'value': '600'}])
        self.assertEqual((env['api'], env['realtime']), ([], []))
        for bad in ({'roleEnv': 'campaign-defaults', 'residentMax': 0}, {'roleEnv': 'campaign-defaults', 'residentMax': '600'},
                    {'roleEnv': 'campaign-defaults', 'residentMax': 600, 'NODE_OPTIONS': '--max-old-space-size=1'},
                    {'roleEnv': [{'name': 'NS_CONSUMER_ONE_SELECT', 'value': 'false'}]}, {'residentMax': 600}):
            red = case(self.tmp.name)
            red['evaluator'] = bad
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_EVALUATOR_'):
                case_file.validate(red)
        # The campaign roleEnv still may not set it, with or without the case field.
        poisoned = base()
        poisoned['standard']['caseDefaults']['binding']['roleEnv']['evaluator'].append({'name': 'NS_EVALUATOR_RESIDENT_MAX', 'value': '9'})
        c = case(self.tmp.name)
        Path(self.tmp.name, 'base.json').write_text(json.dumps(poisoned))
        c['evaluator'] = {'roleEnv': 'campaign-defaults', 'residentMax': 600}
        with self.assertRaisesRegex(Exception, 'RESIDENT_MAX'):
            case_file.build_manifest(c, check_git=False)

    def test_a_receipt_generator_must_equal_the_history_spec(self):
        c = case(self.tmp.name)
        b = base()
        b['standard']['profile']['history'] = {'anchorUnixMs': 1, 'mode': 'm', 'deepHistoryTenants': 100}
        Path(self.tmp.name, 'base.json').write_text(json.dumps(b))
        receipt = json.loads(Path(self.tmp.name, 'builder.json').read_text())
        receipt['generator'] = {'mode': 'm', 'deepHistoryTenants': 100}
        Path(self.tmp.name, 'builder.json').write_text(json.dumps(receipt))
        case_file.build_manifest(c, check_git=False)
        receipt['generator']['deepHistoryTenants'] = 5
        Path(self.tmp.name, 'builder.json').write_text(json.dumps(receipt))
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_FIXTURE_HISTORY_SPEC'):
            case_file.build_manifest(c, check_git=False)

    def test_a_pinned_checkout_is_derived_from_its_commit_and_must_stand_at_it(self):
        # Brief HARNESS-PINS item 1: a case names core.commit and deploy.commit only; the checkout is
        # <workspace>/worktrees/pins/<repository>/<commit40>, a detached worktree made once per commit.
        import subprocess
        tmp = Path(self.tmp.name)
        git = lambda *a: subprocess.run(['git', '-C', str(tmp/'repo'), *a], capture_output=True, text=True, check=True).stdout.strip()
        (tmp/'repo').mkdir()
        git('init', '-q')
        commits = []
        for n in (1, 2):
            git('-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', str(n))
            commits.append(git('rev-parse', 'HEAD'))
        old = case_file.WORKSPACE
        case_file.WORKSPACE = tmp/'ws'
        self.addCleanup(setattr, case_file, 'WORKSPACE', old)
        for part in ('core', 'deploy'):
            git('worktree', 'add', '-q', '--detach', str(case_file.pin_checkout(part, commits[0])), commits[0])
        c = case(self.tmp.name)
        c['pins'].update(core={'commit': commits[0]}, deploy={'commit': commits[0]})
        m = case_file.build_manifest(c)
        self.assertEqual((m['standard']['core'], m['standard']['binding']),
                         (str(tmp/'ws/worktrees/pins/cgm-remote-monitor'/commits[0]), str(tmp/'ws/worktrees/pins/nightscout-deploy'/commits[0])))
        # No derived worktree for the commit: refused, naming the one command that makes it.
        missing = copy.deepcopy(c)
        missing['pins']['deploy']['commit'] = commits[1]
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_PIN_CHECKOUT_DEPLOY: .* worktree add --detach'):
            case_file.build_manifest(missing)
        # The derived worktree moved to another commit: still refused.
        subprocess.run(['git', '-C', str(case_file.pin_checkout('core', commits[0])), 'checkout', '-q', '--detach', commits[1]], check=True)
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_PIN_CHECKOUT_CORE'):
            case_file.build_manifest(c)
        # A hand-named checkout path is refused: the path is derived, never authored.
        named = copy.deepcopy(c)
        named['pins']['core']['checkout'] = '/elsewhere'
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_PIN_CHECKOUT_IS_DERIVED:core'):
            case_file.validate(named)

    def test_prepaid_pins_named_nodes_and_creates_no_provider_pool(self):
        m = self.manifest(kind='prepaid')
        d = m['standard']['caseDefaults']
        b = d['binding']
        self.assertEqual(m['nodePools'], [])
        self.assertEqual(m['controllerNodeSelector'], {case_file.HOST_LABEL: 'big-1'})
        self.assertEqual(d['nodeName'], 'small-1')
        self.assertNotIn('nodePool', d)
        self.assertNotIn('postgresNode', b)
        self.assertEqual(b['placementByWorkload']['postgres'], {'nodeSelector': {case_file.HOST_LABEL: 'big-1'}})
        self.assertEqual(b['placementByWorkload']['bulk-fixture'], b['placementByWorkload']['postgres'])
        spread = b['placementByWorkload']['evaluator']['topologySpreadConstraints'][0]
        self.assertEqual(spread['labelSelector']['matchLabels']['nightscout.org/run-id'], 'b1-ladder-a1')
        self.assertEqual(spread['labelSelector']['matchLabels']['nightscout.org/slices'], '3')  # its own set: evaluator K 3
        values = b['placement']['affinity']['nodeAffinity']['requiredDuringSchedulingIgnoredDuringExecution']['nodeSelectorTerms'][0]['matchExpressions'][0]['values']
        self.assertEqual(values, ['big-1', 'small-1'])
        self.assertNotIn(case_file.POOL_LABEL, json.dumps(m['standard']['caseDefaults']))
        self.assertEqual(b['roleEnv'], ENV)

    def test_storage_layout_must_match_the_builder_receipt(self):
        with self.assertRaisesRegex(case_file.CaseError, 'STORAGE_LAYOUT_BUILDER'):
            self.manifest(layout='lean')
        self.assertTrue(self.manifest(layout='lean', builder_layout='lean'))
        with self.assertRaisesRegex(case_file.CaseError, 'STORAGE_LAYOUT_BUILDER'):
            self.manifest(layout='document', builder_layout='lean')

    def test_the_fixture_image_must_hold_the_case_roster_size(self):
        self.assertTrue(self.manifest(fixture_tenants=1000))
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_FIXTURE_TENANTS'):
            self.manifest(fixture_tenants=200)

    def test_lean_layout_binds_the_storage_keys_namespace_with_any_stream_count(self):
        m = self.manifest(layout='lean', builder_layout='lean')
        self.assertEqual(m['standard']['caseDefaults']['binding']['storageKeysNamespace'], 'nsdemo_storagekeys')
        self.assertNotIn('storageKeysNamespace', self.manifest()['standard']['caseDefaults']['binding'])
        c = case(self.tmp.name, layout='lean')
        c.pop('storageKeysNamespace')
        with self.assertRaisesRegex(case_file.CaseError, 'LEAN_STORAGE_KEYS'):
            case_file.validate(c)
        # Restored fixture files load lean heaps with several COPY streams (no COPY FREEZE single transaction).
        c = case(self.tmp.name, layout='lean')
        self.assertEqual(c['freshCopy']['streams'], 4)
        case_file.validate(c)
        c = case(self.tmp.name)
        c['storageKeysNamespace'] = 'nsdemo_storagekeys'
        with self.assertRaisesRegex(case_file.CaseError, 'DOCUMENT_HAS_STORAGE_KEYS'):
            case_file.validate(c)

    def test_the_fixture_is_not_keyed_by_the_commits_it_was_built_at(self):
        # brittle-check-removal: a fixture built at other core and deploy commits serves the case when what it depends on
        # (catalogue, encoder, generator spec, layout) matches.
        c = case(self.tmp.name)
        c['pins']['core']['commit'] = SHA('9')
        c['pins']['deploy']['commit'] = SHA('8')
        case_file.build_manifest(c, check_git=False)

    def test_refusals(self):
        for label, change in (('unknown', lambda c: c.update(hosted=True)), ('slices', lambda c: c['slices'].pop('realtime')),
                              ('kind', lambda c: c['target'].update(kind='cloud')),
                              ('layout', lambda c: c.update(storageLayout='both'))):
            c = case(self.tmp.name)
            change(c)
            with self.assertRaises(case_file.CaseError, msg=label):
                case_file.validate(c)
        c = case(self.tmp.name, kind='prepaid')
        c['target']['nodes']['small'] = c['target']['nodes']['big']
        with self.assertRaisesRegex(case_file.CaseError, 'PREPAID_NODE_NAMES'):
            case_file.validate(c)

    def test_request_overrides_are_recorded_inputs(self):
        c = case(self.tmp.name)
        c['resources'] = {'postgres': {'requests': {'cpu': '1', 'memory': '2Gi'}}}
        c['controllerResources'] = {'requests': {'cpu': '1', 'memory': '1Gi'}}
        m = case_file.build_manifest(c, check_git=False)
        self.assertEqual(m['standard']['caseDefaults']['binding']['resources']['postgres']['requests']['memory'], '2Gi')
        self.assertEqual(m['controllerResources']['requests']['cpu'], '1')

    def test_paid_launch_inputs_are_required_and_only_for_paid(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = case(tmp)
            case_file.validate(c)
            for edit, code in ((lambda x: x.pop('launch'), 'CASE_LAUNCH_FIELDS'),
                               (lambda x: x['launch'].pop('port'), 'CASE_LAUNCH_FIELDS'),
                               (lambda x: x['launch'].update(ceilingUsd=0), 'CASE_LAUNCH_NUMBERS'),
                               (lambda x: x['launch'].update(appShape='g-1vcpu-1gb'), 'CASE_LAUNCH_SHAPE'),
                               (lambda x: x['launch'].update(pgShape=None), 'CASE_LAUNCH_SHAPE'),
                               (lambda x: x['launch'].update(context=''), 'CASE_LAUNCH_TEXT')):
                bad = copy.deepcopy(c)
                edit(bad)
                with self.assertRaisesRegex(case_file.CaseError, code):
                    case_file.validate(bad)
            kind = case(tmp, 'kind')
            kind['launch'] = c['launch']
            with self.assertRaisesRegex(case_file.CaseError, 'CASE_LAUNCH_ONLY_FOR_PAID'):
                case_file.validate(kind)


def case_file_overhead():
    import fresh_copy
    return fresh_copy.OVERHEAD_SECONDS


if __name__ == '__main__':
    unittest.main()
