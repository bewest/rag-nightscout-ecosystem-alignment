"""Prepaid target: request fit on named nodes (reads only), and the run's retirement and absence checks. No cluster."""
import json
from pathlib import Path
import tempfile
import unittest

import case_file
import prepaid
import rehearse
from test_case_file import case

GI = 2**30


def node(name, cpu, mem_gi, taints=()):
    return {'metadata': {'name': name}, 'spec': {'taints': list(taints)},
            'status': {'allocatable': {'cpu': cpu, 'memory': '%dGi' % mem_gi},
                       'conditions': [{'type': 'Ready', 'status': 'True'}]}}


def pod(name, nodename, cpu, mem, phase='Running', ns='kube-system'):
    return {'metadata': {'name': name, 'namespace': ns}, 'status': {'phase': phase},
            'spec': {'nodeName': nodename, 'containers': [{'name': 'c', 'resources': {'requests': {'cpu': cpu, 'memory': mem}}}]}}


NODES = {'items': [node('big-1', '4', 8), node('small-1', '2', 4)]}
PODS = {'items': [pod('sys', 'big-1', '500m', '1Gi'), pod('done', 'big-1', '3', '6Gi', phase='Succeeded'),
                  pod('elsewhere', 'other', '3', '6Gi')]}
BOTH = {'big-1', 'small-1'}


class Fit(unittest.TestCase):
    def test_free_capacity_counts_only_live_pods_on_the_named_nodes(self):
        free, detail = prepaid.free_capacity(NODES, PODS, BOTH)
        self.assertEqual(free['big-1'], (3500, 7 * GI))
        self.assertEqual(free['small-1'], (2000, 4 * GI))
        self.assertTrue(detail['big-1']['schedulable'])
        with self.assertRaisesRegex(ValueError, 'NODE_ABSENT'):
            prepaid.free_capacity(NODES, PODS, BOTH | {'gone'})

    def test_pinned_pods_use_their_node_and_oversize_is_a_deficit(self):
        free, detail = prepaid.free_capacity(NODES, PODS, BOTH)
        fits = [('a', 1000, 2 * GI, {'big-1'}), ('b', 1500, 3 * GI, BOTH), ('c', 1800, 3 * GI, {'small-1'})]
        report = prepaid.fit(fits, free, detail)
        self.assertEqual(report['verdict'], 'FIT')
        self.assertEqual(dict(report['placement'])['c'], 'small-1')
        # Red control: a pod pinned to a node that cannot hold it is not placed on the other one.
        over = fits + [('pinned-big', 3600, GI, {'big-1'})]
        report = prepaid.fit(over, free, detail)
        self.assertEqual(report['verdict'], 'NO-FIT')
        self.assertEqual(report['cannotFitAlone'], ['pinned-big'])
        self.assertGreater(report['deficit']['millicpus'], 0)

    def test_allowed_nodes_reads_selector_affinity_and_node_name(self):
        self.assertEqual(prepaid.allowed_nodes({'nodeSelector': {case_file.HOST_LABEL: 'big-1'}}, BOTH), {'big-1'})
        affinity = {'nodeAffinity': {'requiredDuringSchedulingIgnoredDuringExecution': {'nodeSelectorTerms': [
            {'matchExpressions': [{'key': case_file.HOST_LABEL, 'operator': 'In', 'values': ['big-1', 'x']}]}]}}}
        self.assertEqual(prepaid.allowed_nodes({'affinity': affinity}, BOTH), {'big-1'})
        self.assertEqual(prepaid.allowed_nodes({'nodeName': 'small-1'}, BOTH), {'small-1'})
        self.assertIsNone(prepaid.allowed_nodes({}, BOTH))

    def test_store_is_pinned_to_the_store_node(self):
        c = case('/tmp', kind='prepaid')
        deployment, = [o for o in prepaid.store_resources(c) if o['kind'] == 'Deployment']
        self.assertEqual(deployment['spec']['template']['spec']['nodeSelector'], {case_file.HOST_LABEL: 'small-1'})
        self.assertEqual({o['metadata']['namespace'] for o in prepaid.store_resources(c)}, {'b1-store'})


def render(out, kind='prepaid', connectors=True, placement=None):
    """A minimal rendered case: one stage Deployment, the controller Job, and (with connectors) the run template and
    inventory the controller reads when it applies the connector upstream and scorer."""
    out = Path(out); run = out/'b1-ladder-a1'; (run/'stages').mkdir(parents=True)
    container = lambda cpu, mem: {'containers': [{'name': 'c', 'resources': {'requests': {'cpu': cpu, 'memory': mem}}}]}
    (out/'campaign.json').write_text(json.dumps({'campaign': 'b1', 'standard': {'freshCopy': {'millicpu': 100, 'memoryMiB': 256}}}))
    (run/'stages'/'serving.json').write_text(json.dumps({'items': [
        {'kind': 'Deployment', 'metadata': {'name': 'vcpool'}, 'spec': {'replicas': 1, 'template': {'spec': container('50m', '128Mi')}}}]}))
    (out/'controller-render.json').write_text(json.dumps({'items': [
        {'kind': 'Job', 'metadata': {'name': 'campaign-b1'}, 'spec': {'template': {'spec': container('250m', '512Mi')}}}]}))
    if connectors:
        (run/'native-run-template.json').write_text(json.dumps({'namespace': 'ns-x', 'connectors': {'image': 'a@' + 'sha256:' + '1' * 64}}))
        (run/'inventory.json').write_text(json.dumps({'placement': placement or {}, 'imagePullSecrets': [{'name': 'reg'}]}))


class FitCountsEveryDeployment(unittest.TestCase):
    """KP2 defect 5: the fit omitted the connector upstream and scorer Deployments the controller applies at load, so it
    said FIT where the pods could not all be placed. KL: the fit refused a kind target."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)/'out'

    def test_the_connector_upstream_and_scorer_are_counted_with_the_inventory_placement(self):
        affinity = {'nodeAffinity': {'requiredDuringSchedulingIgnoredDuringExecution': {'nodeSelectorTerms': [
            {'matchExpressions': [{'key': case_file.HOST_LABEL, 'operator': 'In', 'values': ['small-1']}]}]}}}
        render(self.out, placement={'affinity': affinity, 'nodeSelector': {}})
        c = case(self.tmp.name, kind='prepaid')
        rows = {r[0]: r for r in prepaid.planned(self.out, c)}
        self.assertEqual(set(rows), {'vcpool', 'campaign-b1', 's3', 'nightscout-upstream', 'connector-score',
                                     'fresh-copy(bulk-fixture)'})
        self.assertEqual(rows['nightscout-upstream'][1:], (20, 64 * 2**20, {'small-1'}))
        self.assertEqual(rows['connector-score'][1:], (20, 64 * 2**20, {'small-1'}))
        # The 128 Mi of the two actors is what tips the small node over: it holds the store (512 Mi, pinned) beside 700 Mi
        # of other pods with 100 Mi to spare; the floating vcpool and controller fit the big node.
        nodes = {'items': [node('big-1', '4', 8), node('small-1', '2', 1)]}
        nodes['items'][1]['status']['allocatable']['memory'] = '%dMi' % (700 + 512 + 100)
        filled = {'items': [pod('other', 'small-1', '0', '700Mi'), pod('busy', 'big-1', '0', '7Gi')]}
        reads = {('get', 'nodes'): nodes, ('get', 'pods', '-A'): filled}
        report = rehearse.fit(c, self.out, lambda *a: reads[a])
        self.assertEqual(report['verdict'], 'NO-FIT')
        self.assertEqual(report['requested']['pods'], 6)
        # Red control: the same render without the connector actors (as before the fix) packs.
        from unittest.mock import patch
        with patch.object(prepaid, 'connector_actors', return_value=[]):
            self.assertEqual(rehearse.fit(c, self.out, lambda *a: reads[a])['verdict'], 'FIT')

    def test_a_run_without_connector_tenants_adds_no_actor(self):
        render(self.out, connectors=False)
        names = [r[0] for r in prepaid.planned(self.out, case(self.tmp.name, kind='prepaid'))]
        self.assertNotIn('nightscout-upstream', names)

    def test_a_kind_target_fits_over_the_schedulable_nodes_of_the_cluster(self):
        render(self.out, kind='kind')
        c = case(self.tmp.name, kind='kind')
        c['target'] = {'kind': 'kind', 'storeNamespace': 'b1-store', 'storeStorageClass': 'standard',
                       'pullSecretSource': {'namespace': 'default', 'name': 'reg'}}
        nodes = {'items': [node('hm-control-plane', '16', 64, taints=[{'key': 'x', 'effect': 'NoSchedule'}]),
                           node('hm-worker', '8', 2)]}
        reads = {('get', 'nodes'): nodes, ('get', 'pods', '-A'): {'items': []}}
        report = rehearse.fit(c, self.out, lambda *a: reads[a])
        self.assertEqual((report['target'], report['verdict']), ('kind', 'FIT'))
        self.assertEqual(set(report['nodes']), {'hm-worker'})   # the tainted node is not counted
        self.assertEqual({row['allowed'] for row in report['pods']}, {'unconstrained'})
        # Red control: the same pods do not fit a worker without room; the tainted node's room is not borrowed.
        nodes['items'][1] = node('hm-worker', '8', 1)
        reads[('get', 'pods', '-A')] = {'items': [pod('busy', 'hm-worker', '0', '512Mi')]}
        self.assertEqual(rehearse.fit(c, self.out, lambda *a: reads[a])['verdict'], 'NO-FIT')


class StorePort(unittest.TestCase):
    """KL: the store port-forward was fixed at 18426, so concurrent lanes collided."""

    def test_run_takes_the_store_port_and_defaults_to_18426(self):
        from unittest.mock import patch
        seen = []
        with patch.object(prepaid, 'run', side_effect=lambda case, out, ctx, sh, report, store_env, forward:
                          seen.append((store_env['NS_EVIDENCE_ENDPOINT'], forward.argv[-2:])) or {'finalStatus': {'state': 'scored'}}), \
                patch.object(case_file, 'load', side_effect=lambda path: self.case):
            with tempfile.TemporaryDirectory() as tmp:
                self.case = case(tmp, kind='kind')
                self.case['target'] = {'kind': 'kind', 'storeNamespace': 'b1-store', 'pullSecretSource': {}}
                self.assertEqual(rehearse.main(['run', 'c.json', tmp, '--context', 'kind-hm', '--store-port', '18460']), 0)
                self.assertEqual(rehearse.main(['run', 'c.json', tmp, '--context', 'kind-hm']), 0)
        self.assertEqual(seen[0][0], 'http://127.0.0.1:18460')
        self.assertIn('18460:8333', ' '.join(seen[0][1]))
        self.assertEqual(seen[1][0], 'http://127.0.0.1:18426')
        with self.assertRaisesRegex(case_file.CaseError, 'RUN_STORE_PORT'):
            rehearse.run_prepaid(self.case, '/nonexistent', 'kind-hm', port=80)


class Fake:
    """Records every call. `present` namespaces exist at the start; a `leave` namespace survives its delete."""

    def __init__(self, fail_on=None, leave=(), present=()):
        self.calls, self.fail_on, self.leave = [], fail_on, set(leave)
        self.present, self.pods = set(present), ['kube-system/sys']
        self.control = []

    def __call__(self, argv, data=None, env=None):
        if 'campaign.py' in ' '.join(argv):
            args = argv[argv.index('-B') + 2:]
            line = ' '.join([args[0], *args[2:]])
        else:
            args, line = argv[4:], ' '.join(argv[4:])
        self.calls.append(line)
        if self.fail_on and self.fail_on in line:
            raise RuntimeError('boom ' + line)
        if line.startswith('delete namespace'):
            name = args[2]
            if name not in self.leave:
                self.present.discard(name)
            return ''
        if line.startswith('get namespace') and '--ignore-not-found' in line:
            return 'namespace/%s\n' % args[2] if args[2] in self.present else ''
        if 'get secret' in line:
            return json.dumps({'metadata': {'name': 'reg', 'namespace': 'default', 'uid': 'u'}, 'data': {'.dockerconfigjson': 'e30='}})
        if 'get pv' in line:
            return json.dumps({'items': []})
        if 'get pods -A' in line:
            return json.dumps({'items': [{'metadata': {'name': p.split('/')[1], 'namespace': p.split('/')[0]},
                                          'spec': {'nodeName': 'big-1'}, 'status': {'phase': 'Running'}} for p in self.pods]})
        if line.startswith('status'):
            return json.dumps({'ladder': {'state': 'scored'}})
        if line.startswith('close'):
            return json.dumps({'empty': True, 'billable': {}})
        if line.startswith('collect'):
            return json.dumps({'kept': []})
        if '-l nightscout.org/campaign=' in line and '-o name' in line:
            return ''.join(o + '\n' for o in self.control) if 'jobs,' in line else ''
        if line.startswith('create namespace'):
            self.present.add(args[2])
        return ''


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.case = case(self.tmp.name, kind='prepaid')
        self.out = Path(self.tmp.name)/'out'
        self.out.mkdir()
        m = case_file.build_manifest(self.case, check_git=False)
        (self.out/'campaign.json').write_text(json.dumps(m))
        self.env = {'NS_EVIDENCE_ACCESS_KEY': 'k', 'NS_EVIDENCE_SECRET_KEY': 's'}
        self.fit = {'verdict': 'FIT'}

    def go(self, fake, fit=None):
        return prepaid.run(self.case, self.out, 'ctx', fake, fit or self.fit, store_env=self.env, sleep=lambda s: None)

    def test_stages_run_in_order_and_retire_both_namespaces(self):
        fake = Fake()
        record = self.go(fake)
        self.assertEqual(record['steps'], ['store namespace', 'store', 'pull secret', 'apply controller', 'wait for seal',
                                           'collect', 'close', 'retire'])
        self.assertTrue(record['absence']['verified'])
        deletes = [c for c in fake.calls if c.startswith('delete namespace')]
        self.assertEqual(len(deletes), 2)
        self.assertTrue(deletes[0].split()[2].startswith('ns-synth-b1-ladder-a1') and deletes[1].split()[2] == 'b1-store')
        self.assertTrue((self.out/'absence.json').is_file())
        self.assertEqual(prepaid.json.loads(self.out.joinpath('campaign.json').read_text())['nodePools'], [])

    def test_retirement_runs_when_a_stage_fails(self):
        fake = Fake(fail_on='create-bucket')
        with self.assertRaisesRegex(RuntimeError, 'boom'):
            self.go(fake)
        self.assertEqual(len([c for c in fake.calls if c.startswith('delete namespace')]), 2)
        self.assertTrue((self.out/'absence.json').is_file())

    def test_red_remaining_object_fails_absence(self):
        fake = Fake(leave={'b1-store'})
        with self.assertRaisesRegex(prepaid.Absent, 'NOT_ABSENT:namespace/b1-store'):
            self.go(fake)
        record = json.loads((self.out/'absence.json').read_text())
        self.assertFalse(record['absence']['verified'])

    def test_volume_released_late_is_re_read_until_gone(self):
        fake = Fake()
        original, reads = fake.__call__, []
        def lagging(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('get pv'):
                reads.append(1)
                if len(reads) <= 4:
                    return json.dumps({'items': [{'metadata': {'name': 'pvc-1'}, 'spec': {'claimRef': {'namespace': 'b1-store'}}}]})
            return out
        record = prepaid.run(self.case, self.out, 'ctx', lagging, self.fit, store_env=self.env, sleep=lambda s: None)
        self.assertTrue(record['absence']['verified'])
        self.assertEqual(len(reads), 5)

    def test_red_volume_that_stays_fails_absence_after_the_bound(self):
        fake = Fake()
        original, reads = fake.__call__, []
        def stuck(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('get pv'):
                reads.append(1)
                return json.dumps({'items': [{'metadata': {'name': 'pvc-1'}, 'spec': {'claimRef': {'namespace': 'b1-store'}}}]})
            return out
        with self.assertRaisesRegex(prepaid.Absent, 'NOT_ABSENT:pv/pvc-1'):
            prepaid.run(self.case, self.out, 'ctx', stuck, self.fit, store_env=self.env, sleep=lambda s: None)
        self.assertEqual(len(reads), 1 + prepaid.PV_RELEASE_SECONDS // prepaid.PV_POLL_SECONDS)

    def test_red_namespace_left_with_a_volume_is_not_re_read(self):
        fake = Fake(leave={'b1-store'})
        original, reads = fake.__call__, []
        def both(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('get pv'):
                reads.append(1)
                return json.dumps({'items': [{'metadata': {'name': 'pvc-1'}, 'spec': {'claimRef': {'namespace': 'b1-store'}}}]})
            return out
        with self.assertRaisesRegex(prepaid.Absent, 'namespace/b1-store'):
            prepaid.run(self.case, self.out, 'ctx', both, self.fit, store_env=self.env, sleep=lambda s: None)
        self.assertEqual(len(reads), 1)

    def test_red_pod_left_on_the_nodes_fails_absence(self):
        fake = Fake()
        original = fake.__call__
        def leaving(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('delete namespace b1-store'):
                fake.pods.append('ns-synth-x/left-behind')
            return out
        with self.assertRaisesRegex(prepaid.Absent, 'pod/ns-synth-x/left-behind'):
            prepaid.run(self.case, self.out, 'ctx', leaving, self.fit, store_env=self.env, sleep=lambda s: None)

    def test_refuses_without_a_fit_and_a_dirty_start_and_provider_pools(self):
        with self.assertRaisesRegex(prepaid.Absent, 'REQUEST_FIT_REFUSED:NO-FIT'):
            self.go(Fake(), {'verdict': 'NO-FIT'})
        with self.assertRaisesRegex(prepaid.Absent, 'NOT_EMPTY_AT_START'):
            self.go(Fake(present={'b1-store'}))
        m = json.loads((self.out/'campaign.json').read_text())
        m['nodePools'] = ['x']
        (self.out/'campaign.json').write_text(json.dumps(m))
        with self.assertRaisesRegex(prepaid.Absent, 'NO_PROVIDER_POOLS'):
            self.go(Fake())


class KindRun(unittest.TestCase):
    """The same sequence on a kind target: no fit, the store unpinned on the case's class, a kind context only."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.case = case(self.tmp.name, kind='kind')
        self.case['target'] = {'kind': 'kind', 'storeNamespace': 'b1-store', 'storeStorageClass': 'standard',
                               'pullSecretSource': {'namespace': 'default', 'name': 'reg'}}
        case_file.validate(self.case)
        self.out = Path(self.tmp.name)/'out'
        self.out.mkdir()
        (self.out/'campaign.json').write_text(json.dumps(case_file.build_manifest(self.case, check_git=False)))
        self.env = {'NS_EVIDENCE_ACCESS_KEY': 'k', 'NS_EVIDENCE_SECRET_KEY': 's'}
        self.na = {'verdict': 'NOT-APPLICABLE'}

    def test_store_is_unpinned_on_the_case_class(self):
        objs = prepaid.store_resources(self.case)
        deployment, = [o for o in objs if o['kind'] == 'Deployment']
        claim, = [o for o in objs if o['kind'] == 'PersistentVolumeClaim']
        self.assertNotIn('nodeSelector', deployment['spec']['template']['spec'])
        self.assertEqual(claim['spec']['storageClassName'], 'standard')

    def test_runs_every_step_creates_the_control_namespace_and_verifies_absence(self):
        fake = Fake()
        record = prepaid.run(self.case, self.out, 'kind-x', fake, self.na, store_env=self.env, sleep=lambda s: None)
        self.assertEqual(record['steps'], ['store namespace', 'store', 'pull secret', 'apply controller', 'wait for seal',
                                           'collect', 'close', 'retire'])
        self.assertIn('create namespace bench-control', fake.calls)
        self.assertTrue(record['absence']['verified'])
        # Red control: any pod left anywhere in the kind cluster fails absence (no node filter on kind).
        fake = Fake()
        original = fake.__call__
        def leaving(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('delete namespace b1-store'):
                fake.pods.append('ns-synth-x/left-behind')
            return out
        with self.assertRaisesRegex(prepaid.Absent, 'pod/ns-synth-x/left-behind'):
            prepaid.run(self.case, self.out, 'kind-x', leaving, self.na, store_env=self.env, sleep=lambda s: None)

    def test_red_control_objects_left_by_a_refused_close_fail_absence(self):
        fake = Fake(fail_on='close')
        fake.control = ['job.batch/campaign-b1']
        with self.assertRaisesRegex(RuntimeError, 'boom close'):
            prepaid.run(self.case, self.out, 'kind-x', fake, self.na, store_env=self.env, sleep=lambda s: None)
        record = json.loads((self.out/'absence.json').read_text())
        self.assertEqual(record['absence']['remaining'], ['job.batch/campaign-b1'])
        self.assertFalse(record['absence']['verified'])

    def test_red_kind_target_refuses_a_non_kind_context_and_a_fit_verdict(self):
        with self.assertRaisesRegex(prepaid.Absent, 'KIND_TARGET_NEEDS_KIND_CONTEXT'):
            prepaid.run(self.case, self.out, 'do-sfo2-x', Fake(), self.na, store_env=self.env, sleep=lambda s: None)
        with self.assertRaisesRegex(prepaid.Absent, 'KIND_TARGET_NEEDS_KIND_CONTEXT'):
            prepaid.run(self.case, self.out, 'kind-x', Fake(), {'verdict': 'FIT'}, store_env=self.env, sleep=lambda s: None)
        with self.assertRaisesRegex(case_file.CaseError, 'RUN_KIND_TARGET'):
            rehearse.run_prepaid(self.case, self.out, 'do-sfo2-x')

    def test_red_kind_target_fields_are_closed(self):
        self.case['target']['nodes'] = {'big': 'a', 'small': 'b'}
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_KIND_TARGET_FIELDS'):
            case_file.validate(self.case)


class ForwardReadiness(unittest.TestCase):
    """The tunnel is ready only when the store answers through it; a tunnel that exits is restarted."""

    class Proc:
        def __init__(self, alive):
            self.alive = alive

        def poll(self):
            return None if self.alive else 1

    def test_waits_for_an_answer_and_restarts_a_dead_tunnel(self):
        answers = iter([False, False, True])
        procs = iter([self.Proc(False), self.Proc(True)])
        f = rehearse.Forward('kind-x', 'ns', 1, spawn=lambda argv, out: next(procs), probe=lambda: next(answers),
                             sleep=lambda s: None)
        f.ensure()
        self.assertEqual(f.starts, 2)

    def test_red_a_local_accept_without_an_answer_is_not_ready(self):
        import socket
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        self.addCleanup(listener.close)
        f = rehearse.Forward('kind-x', 'ns', listener.getsockname()[1], spawn=lambda argv, out: self.Proc(True),
                             sleep=lambda s: None, seconds=4)
        with self.assertRaisesRegex(RuntimeError, 'STORE_FORWARD_NOT_READY'):
            f.ensure()


class Diff(unittest.TestCase):
    def test_normalized_diff_ignores_clock_and_names_the_changed_paths(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t)/'a', Path(t)/'b'
            for d in (a, b):
                d.mkdir()
            (a/'x.json').write_text(json.dumps({'startsAt': 1, 'image': 'x@1', 'p': str(a)}))
            (b/'x.json').write_text(json.dumps({'startsAt': 2, 'image': 'x@2', 'p': str(b)}))
            self.assertEqual(rehearse.diff(a, b, True), {'onlyA': [], 'onlyB': [], 'differ': [{'file': 'x.json', 'paths': ['/image']}]})
            self.assertEqual(rehearse.diff(a, b, True, [('x@1', 'x@2')])['differ'], [])


if __name__ == '__main__':
    unittest.main()
