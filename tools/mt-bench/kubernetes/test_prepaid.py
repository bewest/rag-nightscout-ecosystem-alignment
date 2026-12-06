"""Prepaid target: request fit on named nodes (reads only), and the run's retirement and absence checks. No cluster."""
import json
import os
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

    def test_requests_are_summed_against_allocatable_with_the_stated_headroom(self):
        _, detail = prepaid.free_capacity(NODES, PODS, BOTH)
        rows = [('a', 1000, 2 * GI, {'big-1'}), ('b', 1500, 3 * GI, BOTH), ('pinned-big', 5000, GI, {'big-1'})]
        report = prepaid.fit(rows, detail, ['primer'])
        self.assertEqual(report['verdict'], 'REPORTED')   # a report: never FIT/NO-FIT, never a refusal
        self.assertEqual(report['allocatable'], {'millicpus': 6000, 'memoryBytes': 12 * GI})
        self.assertEqual(report['requestedByOthers'], {'millicpus': 500, 'memoryBytes': GI})
        self.assertEqual(report['requested'], {'millicpus': 7500, 'memoryBytes': 6 * GI, 'pods': 3})
        self.assertEqual(report['headroom'], {'millicpus': -2000, 'memoryBytes': 5 * GI})
        self.assertEqual(report['headroomShare'], {'millicpus': round(-2000 / 6000, 4), 'memoryBytes': round(5 / 12, 4)})
        self.assertEqual(report['withinStatedHeadroom'], {'millicpus': False, 'memoryBytes': True})
        self.assertEqual(report['statedHeadroomShare'], prepaid.HEADROOM_SHARE)
        self.assertEqual(report['largerThanEveryAllowedNode'], ['pinned-big'])
        self.assertEqual(report['notCounted'], {'finishedJobs': ['primer']})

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
    said FIT where the pods could not all be placed. KL: the fit refused a kind target. Round 4 (H4): the fit is
    requests summed against allocatable, a report that counts no Job finished before the load."""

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
        self.assertEqual(set(rows), {'vcpool', 'campaign-b1', 's3', 'nightscout-upstream', 'connector-score', 'fresh-copy(bulk-fixture)'})
        self.assertEqual(rows['nightscout-upstream'][1:], (20, 64 * 2**20, {'small-1'}))
        self.assertEqual(rows['connector-score'][1:], (20, 64 * 2**20, {'small-1'}))
        nodes = {'items': [node('big-1', '4', 8), node('small-1', '2', 2)]}
        reads = {('get', 'nodes'): nodes, ('get', 'pods', '-A'): {'items': [pod('other', 'small-1', '0', '700Mi')]}}
        report = rehearse.fit(c, self.out, lambda *a: reads[a])
        self.assertEqual(report['verdict'], 'REPORTED')
        self.assertEqual(report['requested']['pods'], 6)
        self.assertEqual(report['requested']['memoryBytes'], (128 + 512 + 512 + 64 + 64 + 256) * 2**20)
        self.assertEqual(report['notCounted']['finishedJobs'], [])

    def test_jobs_that_finish_before_the_load_are_not_counted(self):
        render(self.out, connectors=False)
        run = self.out/'b1-ladder-a1'/'stages'
        job = lambda name: {'kind': 'Job', 'metadata': {'name': name}, 'spec': {'template': {'spec': {
            'containers': [{'name': 'c', 'resources': {'requests': {'cpu': '1', 'memory': '1Gi'}}}]}}}}
        (run/'primer.json').write_text(json.dumps({'items': [job('primer'), job('connector-entry')]}))
        (run/'foundation.json').write_text(json.dumps({'items': [job('k6')]}))
        c = case(self.tmp.name, kind='prepaid')
        self.assertEqual(sorted(r[0] for r in prepaid.planned(self.out, c)), ['campaign-b1', 'fresh-copy(bulk-fixture)', 'k6', 's3', 'vcpool'])
        self.assertEqual(prepaid.finished_jobs(self.out, c), ['primer', 'connector-entry'])

    def test_the_fresh_copy_restore_is_counted_on_the_postgres_node(self):
        """R6-SHAKEOUT attempt 1: the restore runs while the serving roles hold their requests; pinned to PostgreSQL's
        node, it found 537m free for an 800m request and stayed Pending. The fit counts it there and reports each
        node's pinned requests against its free capacity."""
        render(self.out, connectors=False)
        c = case(self.tmp.name, kind='prepaid')
        rows = {r[0]: r for r in prepaid.planned(self.out, c)}
        postgres_node = c['target']['nodes'][c['target']['placement']['postgres']]
        self.assertEqual(rows['fresh-copy(bulk-fixture)'][1:], (100, 256 * 2**20, {postgres_node}))
        nodes = {'items': [node('big-1', '4', 8), node('small-1', '2', 2)]}
        reads = {('get', 'nodes'): nodes, ('get', 'pods', '-A'): {'items': []}}
        report = rehearse.fit(c, self.out, lambda *a: reads[a])
        pinned = report['pinnedByNode'][postgres_node]
        self.assertGreaterEqual(pinned['millicpus'], 100)
        self.assertEqual(pinned['leftAfterPinned']['millicpus'], pinned['free']['millicpus'] - pinned['millicpus'])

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
        self.assertEqual((report['target'], report['verdict']), ('kind', 'REPORTED'))
        self.assertEqual(set(report['nodes']), {'hm-worker'})   # the tainted node is not counted
        self.assertEqual(report['allocatable'], {'millicpus': 8000, 'memoryBytes': 2 * GI})
        self.assertEqual({row['allowed'] for row in report['pods']}, {'unconstrained'})


class StorePort(unittest.TestCase):
    """KL: the store port-forward was fixed at 18426, so concurrent lanes collided."""

    def test_run_takes_the_store_port_and_defaults_to_18426(self):
        from unittest.mock import patch
        seen = []
        made = []
        real = rehearse.Forward
        with patch.object(prepaid, 'run', side_effect=lambda case, out, ctx, sh, report, store_env, resume=False:
                          seen.append((store_env['NS_EVIDENCE_ENDPOINT'], made[-1].argv[-2:])) or {'finalStatus': {'state': 'scored'}}), \
                patch.object(rehearse, 'Forward', side_effect=lambda *a, **k: made.append(real(*a, **k)) or made[-1]), \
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
        self.sticky = False   # a refused delete: the control objects stay
        self.status = {'state': 'scored'}

    def __call__(self, argv, data=None, env=None):
        if 'campaign.py' in ' '.join(argv):
            args = argv[argv.index('-B') + 2:]
            line = ' '.join([args[0], *args[2:]])
        else:
            args, line = argv[4:], ' '.join(argv[4:])
        self.calls.append(line)
        if self.fail_on and self.fail_on in line:
            raise RuntimeError('boom ' + line)
        if 'delete' in args and '-l' in args and not self.sticky:
            self.control = []   # the campaign's controller objects, by label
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
            return json.dumps({'ladder': self.status} if self.status else {})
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

    def test_resume_creates_and_applies_nothing_and_still_collects_and_retires(self):
        first = Fake(fail_on='create-bucket')
        with self.assertRaisesRegex(RuntimeError, 'boom'):
            self.go(first)           # the runner "dies" after state is written; the namespace is then present again
        self.assertTrue((self.out/'resume-state.json').is_file())
        run_id = 'ns-synth-b1-ladder-a1'
        fake = Fake(present={run_id})
        record = prepaid.run(self.case, self.out, 'ctx', fake, {}, store_env=self.env, sleep=lambda s: None, resume=True)
        self.assertEqual(record['steps'], ['wait for seal', 'collect', 'close', 'retire'])
        self.assertFalse([c for c in fake.calls if c.startswith(('create namespace', 'apply'))])
        self.assertTrue(record['absence']['verified'])

    def test_resume_refuses_a_run_that_never_started(self):
        with self.assertRaisesRegex(prepaid.Absent, 'RESUME_RUN_NOT_STARTED'):
            prepaid.run(self.case, self.out, 'ctx', Fake(), {}, store_env=self.env, sleep=lambda s: None, resume=True)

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
                fake.pods.append('ns-synth-b1-ladder-a1/left-behind')
            return out
        with self.assertRaisesRegex(prepaid.Absent, 'pod/ns-synth-b1-ladder-a1/left-behind'):
            prepaid.run(self.case, self.out, 'ctx', leaving, self.fit, store_env=self.env, sleep=lambda s: None)

    def test_another_owners_pod_on_the_nodes_is_not_ours_and_does_not_cut_the_volume_re_read(self):
        """R6-SHAKEOUT attempt 5: a DaemonSet Pod in `default` recreated on a named node mid-run was reported as left
        behind, and, not being a volume, ended the re-read of a volume DigitalOcean was still releasing."""
        fake = Fake()
        original, reads = fake.__call__, []
        def churn(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('delete namespace b1-store'):
                fake.pods.append('default/hashicorp-consul-new')
            if fake.calls[-1].startswith('get pv'):
                reads.append(1)
                if len(reads) <= 3:
                    return json.dumps({'items': [{'metadata': {'name': 'pvc-1'}, 'spec': {'claimRef': {'namespace': 'b1-store'}}}]})
            return out
        record = prepaid.run(self.case, self.out, 'ctx', churn, self.fit, store_env=self.env, sleep=lambda s: None)
        self.assertTrue(record['absence']['verified'])
        self.assertEqual(len(reads), 4)

    def store_timeout_on(self, fake, failures):
        """`failures` status reads raise as DEEP-COHORT's did (campaign.py status -> evidence_store.list timed out through a
        live forward, surfaced by rehearse.shell as STEP_FAILED); the clock moves only when the runner sleeps."""
        original, now, pauses = fake.__call__, [0.0], []
        def flaky(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('status') and failures:
                failures.pop()
                raise RuntimeError('STEP_FAILED exit=1 argv=[campaign.py status] stderr=TimeoutError: timed out')
            return out
        def sleep(seconds):
            pauses.append(seconds)
            now[0] += seconds
        return flaky, (lambda: now[0]), sleep, pauses

    def test_regression_a_timed_out_store_read_is_asked_again_and_the_run_completes(self):
        """DEEP-COHORT 2026-12-03 (reproduced): one timed-out status read left the poll and the runner's `finally` retired
        both namespaces mid-run. Now it is asked again with back-off and retirement comes once, after close."""
        fake = Fake()
        flaky, clock, sleep, pauses = self.store_timeout_on(fake, [1, 1, 1])
        record = prepaid.run(self.case, self.out, 'ctx', flaky, self.fit, store_env=self.env, sleep=sleep, clock=clock)
        self.assertEqual(record['finalStatus'], {'state': 'scored'})
        self.assertEqual(record['statusReadFailures'], 3)
        self.assertEqual(pauses[:3], [10, 20, 40])
        self.assertEqual(record['steps'][-4:], ['wait for seal', 'collect', 'close', 'retire'])
        self.assertTrue(record['absence']['verified'])
        calls = fake.calls
        self.assertGreater(calls.index('collect --out %s' % (self.out/'collected')), max(i for i, c in enumerate(calls) if c.startswith('status')))
        self.assertGreater(min(i for i, c in enumerate(calls) if c.startswith('delete namespace')), calls.index(next(c for c in calls if c.startswith('close'))))
        log = (self.out/'status-poll.log').read_text().splitlines()
        self.assertEqual(len(log), 3)
        self.assertIn('TimeoutError: timed out', log[0])

    def test_status_reads_that_keep_failing_end_at_the_deadline_and_retire(self):
        fake = Fake()
        flaky, clock, sleep, pauses = self.store_timeout_on(fake, [1] * 10**4)
        with self.assertRaises(RuntimeError):   # collect at the deadline fails too: the deadline retires the run
            fake.fail_on = 'collect'
            prepaid.run(self.case, self.out, 'ctx', flaky, self.fit, store_env=self.env, sleep=sleep, clock=clock)
        m = json.loads((self.out/'campaign.json').read_text())
        self.assertGreaterEqual(clock(), prepaid.window(m))
        self.assertEqual(max(pauses[:-1]), 60)
        self.assertEqual(len([c for c in fake.calls if c.startswith('delete namespace')]), 2)
        self.assertFalse((self.out/'left-for-resume.json').exists())

    def test_a_failure_after_apply_leaves_the_run_for_resume_and_resume_finishes_it(self):
        fake = Fake(fail_on='collect')
        with self.assertRaisesRegex(prepaid.LeftForResume, 'LEFT_FOR_RESUME'):
            self.go(fake)
        self.assertFalse([c for c in fake.calls if c.startswith('delete namespace')])
        left = json.loads((self.out/'left-for-resume.json').read_text())
        self.assertEqual(left['leftForResume']['step'], 'collect')
        self.assertIn('boom collect', left['leftForResume']['error'])
        resumed = Fake(present={'ns-synth-b1-ladder-a1', 'b1-store'})
        record = prepaid.run(self.case, self.out, 'ctx', resumed, {}, store_env=self.env, sleep=lambda s: None, resume=True)
        self.assertEqual(record['steps'], ['wait for seal', 'collect', 'close', 'retire'])
        self.assertTrue(record['absence']['verified'])

    SEALED = {'state': 'UNMEASURED', 'reason': 'controller-interrupted; attempts exhausted',
              'attempts': [{'attempt': 1, 'state': 'UNMEASURED', 'sealed': True}]}

    def left_at_collect(self, deadline_passed=False):
        with self.assertRaises(prepaid.LeftForResume):
            self.go(Fake(fail_on='collect'))
        if deadline_passed:
            state = json.loads((self.out/'resume-state.json').read_text())
            state['deadlineEpoch'] -= prepaid.window(json.loads((self.out/'campaign.json').read_text())) + 1
            (self.out/'resume-state.json').write_text(json.dumps(state))

    def test_regression_resume_collects_from_the_store_when_the_run_namespace_is_gone(self):
        # SOAK s6 2026-12-06: the controller was evicted, the supervisor deleted the run namespace, the collect broke
        # off; the store namespace and its sealed attempt remained, and resume refused RESUME_RUN_NOT_STARTED.
        self.left_at_collect(deadline_passed=True)
        fake = Fake(present={'b1-store'})
        fake.status = self.SEALED
        record = prepaid.run(self.case, self.out, 'ctx', fake, {}, store_env=self.env, sleep=lambda s: None, resume=True)
        self.assertEqual(record['steps'], ['collect from the store', 'collect', 'close', 'retire'])
        self.assertEqual(record['finalStatus'], self.SEALED)
        self.assertEqual(len([c for c in fake.calls if c.startswith('status')]), 1)
        self.assertFalse([c for c in fake.calls if c.startswith(('create', 'apply', 'label'))])
        self.assertTrue(record['absence']['verified'])
        self.assertFalse(fake.present)

    def test_a_collect_only_resume_that_fails_keeps_the_store_even_past_the_deadline(self):
        self.left_at_collect(deadline_passed=True)
        fake = Fake(fail_on='collect', present={'b1-store'})
        fake.status = self.SEALED
        with self.assertRaisesRegex(prepaid.LeftForResume, 'LEFT_FOR_RESUME'):
            prepaid.run(self.case, self.out, 'ctx', fake, {}, store_env=self.env, sleep=lambda s: None, resume=True)
        self.assertFalse([c for c in fake.calls if c.startswith('delete')])
        self.assertEqual(fake.present, {'b1-store'})
        self.assertEqual(json.loads((self.out/'left-for-resume.json').read_text())['leftForResume']['step'], 'collect')

    def test_red_resume_without_the_run_namespace_refuses_unless_the_store_holds_a_sealed_attempt(self):
        def resume(fake):
            with self.assertRaisesRegex(prepaid.Absent, 'RESUME_RUN_NOT_STARTED'):
                prepaid.run(self.case, self.out, 'ctx', fake, {}, store_env=self.env, sleep=lambda s: None, resume=True)
            self.assertFalse([c for c in fake.calls if c.startswith(('delete', 'collect', 'close', 'create', 'apply'))])
        self.left_at_collect()
        resume(Fake())                                     # no store namespace either
        unsealed = Fake(present={'b1-store'})
        unsealed.status = {'state': 'UNMEASURED', 'attempts': [{'attempt': 1, 'sealed': False}]}
        resume(unsealed)                                   # the store holds no sealed attempt
        running = Fake(present={'b1-store'})
        running.status = {'state': 'running', 'attempts': [{'attempt': 1, 'sealed': True}]}
        resume(running)                                    # not final
        empty = Fake(present={'b1-store'})
        empty.status = None
        resume(empty)                                      # no status for the case
        left = json.loads((self.out/'left-for-resume.json').read_text())
        left['leftForResume']['step'] = 'wait for seal'
        (self.out/'left-for-resume.json').write_text(json.dumps(left))
        sealed = Fake(present={'b1-store'})
        sealed.status = self.SEALED
        resume(sealed)                                     # left at another step: the run namespace is required

    def test_an_interrupt_after_apply_is_an_explicit_stop_and_retires(self):
        fake = Fake()
        original = fake.__call__
        def interrupted(argv, data=None, env=None):
            out = original(argv, data, env)
            if fake.calls[-1].startswith('status'):
                raise KeyboardInterrupt
            return out
        with self.assertRaises(KeyboardInterrupt):
            prepaid.run(self.case, self.out, 'ctx', interrupted, self.fit, store_env=self.env, sleep=lambda s: None)
        self.assertEqual(len([c for c in fake.calls if c.startswith('delete namespace')]), 2)

    def test_resume_keeps_the_deadline_recorded_at_apply(self):
        with self.assertRaises(prepaid.LeftForResume):
            self.go(Fake(fail_on='collect'))
        state = json.loads((self.out/'resume-state.json').read_text())
        m = json.loads((self.out/'campaign.json').read_text())
        self.assertAlmostEqual(prepaid.deadline_left(self.out, m), prepaid.window(m), delta=5)
        state['deadlineEpoch'] -= prepaid.window(m) + 1   # the deadline has passed: no status read, collect and retire
        (self.out/'resume-state.json').write_text(json.dumps(state))
        fake = Fake(present={'ns-synth-b1-ladder-a1', 'b1-store'})
        record = prepaid.run(self.case, self.out, 'ctx', fake, {}, store_env=self.env, sleep=lambda s: None, resume=True)
        self.assertFalse([c for c in fake.calls if c.startswith('status')])
        self.assertEqual(record['steps'], ['wait for seal', 'collect', 'close', 'retire'])

    def test_stop_retires_a_left_run_and_verifies_absence(self):
        with self.assertRaises(prepaid.LeftForResume):
            self.go(Fake(fail_on='collect'))
        fake = Fake(present={'ns-synth-b1-ladder-a1', 'b1-store'})
        record = prepaid.stop(self.case, self.out, 'ctx', fake, sleep=lambda s: None)
        self.assertEqual(record['steps'], ['remove controller', 'retire'])
        self.assertTrue(record['absence']['verified'])
        self.assertFalse(fake.present)
        self.assertFalse([c for c in fake.calls if c.startswith(('create', 'apply', 'label', 'status', 'collect', 'close'))])

    def test_refuses_a_dirty_start_and_provider_pools(self):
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
        fake.control, fake.sticky = ['job.batch/campaign-b1'], True
        with self.assertRaisesRegex(prepaid.LeftForResume, 'boom close'):   # live: left for resume, not retired
            prepaid.run(self.case, self.out, 'kind-x', fake, self.na, store_env=self.env, sleep=lambda s: None)
        with self.assertRaisesRegex(prepaid.Absent, 'NOT_ABSENT:job.batch/campaign-b1'):
            prepaid.stop(self.case, self.out, 'kind-x', fake, sleep=lambda s: None)
        record = json.loads((self.out/'absence.json').read_text())
        self.assertEqual(record['absence']['remaining'], ['job.batch/campaign-b1'])
        self.assertFalse(record['absence']['verified'])

    def test_stop_removes_the_controller_objects_the_campaign_created(self):
        # Before the fix `stop` deleted only the namespaces and reported NOT_ABSENT:job.batch/campaign-b1 on kind.
        fake = Fake(fail_on='close')
        fake.control = ['job.batch/campaign-b1']
        with self.assertRaises(prepaid.LeftForResume):
            prepaid.run(self.case, self.out, 'kind-x', fake, self.na, store_env=self.env, sleep=lambda s: None)
        record = prepaid.stop(self.case, self.out, 'kind-x', fake, sleep=lambda s: None)
        self.assertEqual(record['steps'], ['remove controller', 'retire'])
        self.assertEqual((record['absence']['remaining'], record['absence']['verified']), ([], True))
        self.assertEqual(fake.control, [])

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

    def test_ensure_waits_for_an_answer_from_a_live_but_not_yet_listening_forward(self):
        answers = iter([False, False, True])
        f = rehearse.Forward('kind-x', 'ns', 1, spawn=lambda argv, out: self.Proc(True), probe=lambda: next(answers),
                             sleep=lambda s: None)
        f.launch()
        f.ensure()
        self.assertEqual(f.starts, 1)
        with self.assertRaises(StopIteration):
            next(answers)

    def test_red_a_local_accept_without_an_answer_is_not_ready(self):
        import socket
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        self.addCleanup(listener.close)
        f = rehearse.Forward('kind-x', 'ns', listener.getsockname()[1], spawn=lambda argv, out: self.Proc(True),
                             sleep=lambda s: None, seconds=4)
        f.stop = lambda: None   # the fake process has no signals
        with self.assertRaisesRegex(RuntimeError, 'STORE_FORWARD_NOT_READY'):
            f.ensure()

    def test_regression_a_live_forward_that_never_answers_is_stopped_by_pid_and_replaced(self):
        """DEEP-COHORT attempt 2 (2026-12-03): the forward stayed alive while every stream failed, `hold` spun with the
        same process to the deadline. Here the first forward is a real process frozen with SIGSTOP (alive, no answer);
        only a fresh one answers. `hold` must stop it and start another, within the one back-off."""
        import os
        import signal
        import subprocess
        spawned = []

        def spawn(argv, out):
            p = subprocess.Popen(['sleep', '600'])
            self.addCleanup(lambda: p.poll() is None and (p.kill(), p.wait()))
            spawned.append(p)
            return p
        now = [0.0]

        def sleep(seconds):
            now[0] += seconds
        with tempfile.TemporaryDirectory() as t:
            log = Path(t)/'forward.log'
            f = rehearse.Forward('kind-x', 'ns', 1, log=log, spawn=spawn, probe=lambda: len(spawned) >= 2, sleep=sleep,
                                 seconds=20)
            f.launch()
            os.kill(spawned[0].pid, signal.SIGSTOP)
            f.hold(give_up=3600, clock=lambda: now[0], sleep=sleep)
            self.assertEqual(len(spawned), 2)
            self.assertIsNotNone(spawned[0].poll())   # the frozen one is gone (TERM waits while stopped; KILL ends it)
            self.assertIsNone(spawned[1].poll())
            lines = log.read_text().splitlines()
            self.assertIn('forward stop: no answer in 10 probes (20 s window), pid %d' % spawned[0].pid, lines[1])
            self.assertTrue(lines[2].endswith('forward start: restart after no answer (pid %d stopped)' % spawned[0].pid))
            self.assertLess(now[0], 3600)


class ForwardReasons(unittest.TestCase):
    """forward.log gets a reason and a UTC stamp per start."""

    class Proc:
        pid = 4242

        def __init__(self, code=None):
            self.code = code

        def poll(self):
            return self.code

    def test_start_lines_carry_reason_and_stamp(self):
        with tempfile.TemporaryDirectory() as t:
            log = Path(t)/'forward.log'
            procs = iter([self.Proc(3), self.Proc(None)])
            f = rehearse.Forward('c', 'ns', 1, log=log, spawn=lambda argv, out: next(procs),
                                 probe=lambda: True, sleep=lambda s: None)
            f.ensure()
            f.ensure()   # the first process exited 3
            lines = log.read_text().splitlines()
            self.assertEqual([l.split(' forward start: ')[1] for l in lines], ['initial', 'restart after exit 3'])
            self.assertRegex(lines[0], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ forward start: ')

    def test_the_default_spawn_makes_the_forward_die_with_its_runner(self):
        import inspect
        self.assertIn('preexec_fn=die_with_parent', inspect.getsource(rehearse.Forward.__init__))
        # the child really receives SIGTERM when the parent is killed
        import subprocess
        import sys
        import time
        code = ('import subprocess, sys, rehearse\n'
                'p = subprocess.Popen(["sleep", "60"], preexec_fn=rehearse.die_with_parent)\n'
                'print(p.pid, flush=True)\nimport time; time.sleep(60)\n')
        parent = subprocess.Popen([sys.executable, '-B', '-c', code], stdout=subprocess.PIPE, text=True,
                                  cwd=str(Path(rehearse.__file__).parent))
        child = int(parent.stdout.readline())
        parent.kill()
        parent.wait()
        state = 'running'
        for _ in range(50):
            try:
                state = Path('/proc/%d/stat' % child).read_text().rsplit(')', 1)[1].split()[0]
            except OSError:
                state = 'gone'
            if state in ('gone', 'Z'):
                break
            time.sleep(0.1)
        self.assertIn(state, ('gone', 'Z'))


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


class Verdict(unittest.TestCase):
    """prepaid.verdict: the C5(1) verdict of the collected attempt, after retirement; a gap is UNMEASURED."""
    def test_nothing_collected_or_a_receipt_that_cannot_be_built_is_unmeasured(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(prepaid.verdict({'caseName': 'ladder'}, tmp)['verdict'], 'UNMEASURED')
            attempt = Path(tmp) / 'collected/ladder/attempt-1'
            attempt.mkdir(parents=True)
            (attempt / 'SEAL.json').write_text('{}')
            def broken(attempt, case):
                raise ValueError('SEAL_MISMATCH:x')
            self.assertEqual(prepaid.verdict({'caseName': 'ladder'}, tmp, collect=broken),
                             {'verdict': 'UNMEASURED', 'reason': 'ValueError: SEAL_MISMATCH:x'})
            receipt = {'verdict': 'PASS', 'case': 'c', 'points': []}
            got = prepaid.verdict({'caseName': 'ladder'}, tmp, collect=lambda a, c: receipt)
            self.assertEqual((got['verdict'], got['lines']), ('PASS', ['C5(1) verdict PASS (c)']))


KIND = os.environ.get('PREPAID_KIND_CONTEXT', '')


@unittest.skipUnless(KIND.startswith('kind-'), 'set PREPAID_KIND_CONTEXT=kind-<name> (an empty kind cluster, its own)')
class KindStop(unittest.TestCase):
    """`rehearse.py stop` on a real kind cluster: the controller objects the campaign created in bench-control and the
    cluster are gone and absence is verified (it reported NOT_ABSENT for them before)."""

    def test_stop_leaves_no_controller_objects(self):
        import subprocess
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        c = case(tmp.name, kind='kind')
        c['target'] = {'kind': 'kind', 'storeNamespace': 'b1-store', 'storeStorageClass': 'standard',
                       'pullSecretSource': {'namespace': 'default', 'name': 'reg'}}
        case_file.validate(c)
        out = Path(tmp.name)/'out'
        out.mkdir()
        m = case_file.build_manifest(c, check_git=False)
        (out/'campaign.json').write_text(json.dumps(m))
        label = 'nightscout.org/campaign=' + c['campaign']
        k = lambda *a, data=None: subprocess.run(['kubectl', '--context', KIND, *a], input=data, text=True, capture_output=True, check=True, timeout=120).stdout
        if not k('get', 'namespace', 'bench-control', '--ignore-not-found', '-o', 'name').strip():
            k('create', 'namespace', 'bench-control')
        k('-n', 'bench-control', 'create', 'configmap', 'campaign-status-' + c['campaign'])
        k('-n', 'bench-control', 'create', 'serviceaccount', 'campaign-' + c['campaign'])
        k('create', 'clusterrole', 'campaign-' + c['campaign'], '--verb=get', '--resource=configmaps')
        k('-n', 'bench-control', 'label', 'configmap/campaign-status-' + c['campaign'], 'serviceaccount/campaign-' + c['campaign'], label)
        k('label', 'clusterrole', 'campaign-' + c['campaign'], label)
        base = [p for p in json.loads(k('get', 'pods', '-A', '-o', 'json'))['items']]
        (out/'resume-state.json').write_text(json.dumps({'baseline': sorted('%s/%s' % (p['metadata']['namespace'], p['metadata']['name']) for p in base)}))
        self.addCleanup(lambda: subprocess.run(['kubectl', '--context', KIND, 'delete', 'clusterrole', 'campaign-' + c['campaign'], '--ignore-not-found'], capture_output=True))
        record = prepaid.stop(c, out, KIND, rehearse.shell, sleep=lambda s: None)
        self.assertTrue(record['absence']['verified'])
        self.assertEqual(k('-n', 'bench-control', 'get', 'configmaps,serviceaccounts', '-l', label, '-o', 'name').strip(), '')
        self.assertEqual(k('get', 'clusterroles', '-l', label, '-o', 'name').strip(), '')


if __name__ == '__main__':
    unittest.main()
