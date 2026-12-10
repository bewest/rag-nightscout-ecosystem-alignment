"""Evaluator K>1 (binding slices.evaluator): census, progress per ordinal, readiness, seed K and
fixture K, and the reader's detach wait. Synthetic replies only; no cluster."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from test_adapter import fixture, iso, A
from test_progress_capture import Clock, R, S
import kube_adapter as k
import execute
import fixture as reader
import fixture_copy
import producer_startup

# At K=2 under sha256-range-v1 the tenant A is ordinal 1's and Z is ordinal 0's (both in the vectors file).
Z = 'ffffffff-ffff-4fff-bfff-ffffffffffff'


def sliced(count):
    """test_adapter's fixture with the evaluator as its own StatefulSet of `count` Pods."""
    c, inv, rendered, client = fixture()
    labels = {c['ownerLabel']: c['runId']}
    cohort = rendered[1]
    container = next(x for x in cohort['spec']['template']['spec']['containers'] if x['name'] == 'evaluator')
    sts = {'apiVersion': 'apps/v1', 'kind': 'StatefulSet',
           'metadata': {'name': 'evaluator', 'namespace': c['namespace'], 'labels': dict(labels)},
           'spec': {'replicas': count, 'template': {'metadata': {'labels': dict(labels)},
                                                   'spec': {'containers': [copy.deepcopy(container)]}}}}
    rendered.append(sts)
    c['roles']['evaluator'] = {'workload': 'StatefulSet/evaluator', 'container': 'evaluator'}
    actual = copy.deepcopy(sts)
    actual['metadata'].update(uid='uid-evaluator', resourceVersion='10')
    client.objects['StatefulSet/evaluator'] = actual
    template = next(p for p in client.pods if p['metadata']['name'] == 'cohort-0')
    for i in range(count):
        pod = copy.deepcopy(template)
        pod['metadata'].update(name='evaluator-%d' % i, uid='uid-evaluator-%d' % i,
                               ownerReferences=[{'kind': 'StatefulSet', 'name': 'evaluator', 'uid': 'uid-evaluator', 'controller': True}])
        pod['spec'] = copy.deepcopy(sts['spec']['template']['spec'])
        pod['spec']['nodeName'] = 'synthetic-node'
        pod['status']['containerStatuses'] = [dict(template['status']['containerStatuses'][0], name='evaluator',
                                                   containerID='containerd://evaluator-%d' % i)]
        client.pods.append(pod)
    return c, inv, rendered, client


class Census(unittest.TestCase):
    def test_every_evaluator_pod_is_counted_and_placed(self):
        c, inv, rendered, client = sliced(2)
        objects = k.validate(c, inv, rendered)
        observed = k.observe(c, objects, client)
        self.assertEqual([n for n, _ in k.role_pods(c, observed, 'evaluator')], ['evaluator-0', 'evaluator-1'])
        self.assertEqual({observed['pods'][n]['nodeName'] for n in ('evaluator-0', 'evaluator-1')}, {'synthetic-node'})
        # One ordinal missing: the census refuses instead of measuring half the role.
        client.pods = [p for p in client.pods if p['metadata']['name'] != 'evaluator-1']
        with self.assertRaisesRegex(k.Refused, 'ROLE_POD_UNMEASURED:evaluator'):
            k.observe(c, objects, client)
        # A single-Pod role selector still refuses K>1, and other workloads keep one Pod.
        with self.assertRaisesRegex(k.Refused, 'ROLE_NOT_READY'):
            k.selected_pod(c, observed, 'evaluator')
        rendered[-1]['spec']['replicas'] = 0
        with self.assertRaisesRegex(k.Refused, 'WORKLOAD_REPLICAS_INVALID:StatefulSet/evaluator'):
            k.validate(c, inv, rendered)

    def test_every_workload_counts_one_pod_per_replica(self):
        # api as a Deployment of 2 and realtime as a StatefulSet of 2: each Pod is counted and placed.
        # Red before: any workload but the evaluator refused replicas>1 (WORKLOAD_REPLICA_CENSUS_UNSUPPORTED).
        c, inv, rendered, client = sliced(1)
        labels = {c['ownerLabel']: c['runId']}
        cohort = rendered[1]
        template = next(p for p in client.pods if p['metadata']['name'] == 'cohort-0')
        def add(kind, name, count, controller):
            container = next(x for x in cohort['spec']['template']['spec']['containers'] if x['name'] == name)
            obj = {'apiVersion': 'apps/v1', 'kind': kind, 'metadata': {'name': name, 'namespace': c['namespace'], 'labels': dict(labels)},
                   'spec': {'replicas': count, 'template': {'metadata': {'labels': dict(labels)},
                                                           'spec': {'containers': [copy.deepcopy(container)]}}}}
            rendered.append(obj)
            c['roles'][name] = {'workload': kind + '/' + name, 'container': name}
            actual = copy.deepcopy(obj); actual['metadata'].update(uid='uid-' + name, resourceVersion='10')
            client.objects[kind + '/' + name] = actual
            for i in range(count):
                pod = copy.deepcopy(template)
                pod['metadata'].update(name='%s-%s' % (name, i if kind == 'StatefulSet' else 'h%d' % i), uid='uid-%s-%d' % (name, i),
                                       ownerReferences=[controller(i)])
                pod['spec'] = copy.deepcopy(obj['spec']['template']['spec']); pod['spec']['nodeName'] = 'synthetic-node'
                pod['status']['containerStatuses'] = [dict(template['status']['containerStatuses'][0], name=name,
                                                           containerID='containerd://%s-%d' % (name, i))]
                client.pods.append(pod)
        add('StatefulSet', 'realtime', 2, lambda i: {'kind': 'StatefulSet', 'name': 'realtime', 'uid': 'uid-realtime', 'controller': True})
        rs = {'apiVersion': 'apps/v1', 'kind': 'ReplicaSet', 'metadata': {'name': 'api-h', 'uid': 'uid-rs-api', 'labels': dict(labels), 'namespace': c['namespace'],
              'ownerReferences': [{'kind': 'Deployment', 'name': 'api', 'uid': 'uid-api', 'controller': True}]}}
        original_get = client.get
        def get(kind, name=None, cleanup=False):
            if kind == 'replicasets' and name is None:
                return {'items': [rs]}
            return original_get(kind, name, cleanup) if name is not None else original_get(kind, cleanup=cleanup)
        client.get = get
        add('Deployment', 'api', 2, lambda i: {'kind': 'ReplicaSet', 'name': 'api-h', 'uid': 'uid-rs-api', 'controller': True})
        objects = k.validate(c, inv, rendered)
        observed = k.observe(c, objects, client)
        for role, count in (('api', 2), ('realtime', 2), ('evaluator', 1)):
            self.assertEqual(len(k.role_pods(c, observed, role)), count, role)
        client.pods = [p for p in client.pods if p['metadata']['name'] != 'api-h1']
        with self.assertRaisesRegex(k.Refused, 'ROLE_POD_UNMEASURED:api'):
            k.observe(c, objects, client)

    def test_k1_census_unchanged(self):
        c, inv, rendered, client = sliced(1)
        observed = k.observe(c, k.validate(c, inv, rendered), client)
        self.assertEqual(k.selected_pod(c, observed, 'evaluator'), ('evaluator-0', 'evaluator'))
        self.assertEqual(k.evaluator_services(1), ['evaluator'])

    def test_readiness_waits_for_every_replica(self):
        one, two = ('uid-0', (('evaluator', 0),)), ('uid-1', (('evaluator', 0),))
        self.assertIsNone(producer_startup.replica_identity([one], 2))
        self.assertEqual(producer_startup.replica_identity([two, one], 2), (one, two))


# Core lib/pool-membership/slice.js (rule sha256-range-v1) at 951c4b1ca, run by node over a git archive; K = 1..32,
# and the range endpoints lo(i) = ceil(i*2^64/K) with the prefixes either side of them. Core holds its own table
# (tests/tenant-slice-ownership.test.js), so a change of rule on either side is red.
VECTORS = json.loads((Path(__file__).parent / 'slice-vectors-sha256-range-v1.json').read_text())
CORE_BUCKETS = VECTORS['buckets']
LARGE_KS = (9, 16, 20, 32)


def static_page(ordinal, count, runtime, selected, completed=1):
    """One slice's inspection page, as core answers it: only for tenants it owns."""
    rows = [{'tenant': tenant, 'admitted': True, 'ready': True, 'code': None, 'evaluation': {'alert': None},
             'cycles': completed, 'progress': {'generation': 1, 'completedAcquisitions': completed, 'completedTimeCycles': 0,
                                               'failedCompletions': 0, 'lastCompletedAgeMs': 1},
             'jobs': dict.fromkeys(k.evaluator_progress.JOB_FLAGS, False), 'dueAt': None, 'dueReason': None}
            for tenant in selected]
    configured = {'ordinal': ordinal, 'mode': 'static', 'count': count, 'rule': 'sha256-range-v1', 'leaseMs': None}
    return {'selected': list(selected), 'selfOrdinal': ordinal, 'selfMode': 'static', 'selfCount': count,
            'view': {'kind': 'evaluator', 'runtimeId': runtime, 'configured': configured, 'observed': None,
                     'gate': {'eligible': True, 'reason': None, 'members': count}, 'tenants': rows}}


def slice_pod(count, runtimes, targets, completed=lambda: 1):
    """kubectl exec into evaluator-<i>: core refuses a selector naming a tenant the slice does not own
    (evaluator-inspection.js:22-25), which the transport answers as 503 and the helper as exit 1."""
    def call(args, data=b'', **kwargs):
        pod = args[2]; ordinal = int(pod.rsplit('-', 1)[1])
        targets.append(pod)
        prefix = data.decode().split(';', 1)[0]
        selected = json.loads(prefix.removeprefix('const M7_PROGRESS_IDS='))
        if any(k.evaluator_progress.bucket(t, count) != ordinal for t in selected):
            raise k.Refused('K8S_EXEC_FAILED')
        raw = json.dumps(static_page(ordinal, count, runtimes[ordinal], selected, completed())).encode() + b'\n'
        sink = kwargs.get('response_sink')
        if sink: sink(raw, 0)
        return raw
    return call


class SliceRule(unittest.TestCase):
    def rules(self):
        import coverage_verdict
        import plannable
        return {'evaluator_progress.bucket': k.evaluator_progress.bucket, 'plannable.bucket': plannable.bucket,
                'coverage_verdict.slice_of': coverage_verdict.slice_of}

    def test_bucket_matches_core(self):
        for tenant, expected in CORE_BUCKETS.items():
            self.assertEqual([k.evaluator_progress.bucket(tenant, n) for n in range(1, 33)], expected, tenant)

    def test_every_harness_copy_of_the_rule_matches_core_at_k_1_to_32(self):
        for name, rule in self.rules().items():
            for tenant, expected in CORE_BUCKETS.items():
                self.assertEqual([rule(tenant, n) for n in range(1, 33)], expected, name + ' ' + tenant)

    def test_every_harness_copy_puts_the_range_endpoints_where_core_does(self):
        # The tenant id is hashed, so the prefix is placed by standing in for sha256: the copy sees exactly the
        # prefix core was asked about (lo(i)-1 belongs to ordinal i-1, lo(i) to ordinal i; no prefix can be negative).
        import hashlib
        real = hashlib.sha256
        class Fixed:
            def __init__(self, prefix): self.prefix = prefix
            def digest(self): return self.prefix.to_bytes(8, 'big') + bytes(24)
        tenant = '11111111-1111-4111-8111-111111111111'
        checked = 0
        for name, rule in self.rules().items():
            module = {'evaluator_progress.bucket': k.evaluator_progress, 'plannable.bucket': sys.modules['plannable'],
                      'coverage_verdict.slice_of': sys.modules['coverage_verdict']}[name]
            for count, ordinal, lo, below, at in VECTORS['edges']['rows']:
                for prefix, expected in ((int(lo) - 1, below), (int(lo), at)):
                    with patch.object(module.hashlib, 'sha256', lambda *_a, prefix=prefix: Fixed(prefix)):
                        self.assertEqual(rule(tenant, count), expected, (name, count, ordinal, prefix))
                    checked += 1
            top = int(VECTORS['top']['maxPrefix'])
            for count, expected in VECTORS['top']['ordinalAtMax']:
                with patch.object(module.hashlib, 'sha256', lambda *_a: Fixed(top)):
                    self.assertEqual(rule(tenant, count), expected, (name, count, 'max'))
            for count, expected in VECTORS['top']['ordinalAtZero']:
                with patch.object(module.hashlib, 'sha256', lambda *_a: Fixed(0)):
                    self.assertEqual(rule(tenant, count), expected, (name, count, 'zero'))
        self.assertEqual(checked, 3 * 2 * len(VECTORS['edges']['rows']))
        self.assertIs(hashlib.sha256, real)

    def test_partition_covers_each_id_once_at_9_16_20_32(self):
        ids = ['%08x-0000-4000-8000-%012x' % (i * 2654435761 % 2**32, i) for i in range(4000)]
        for count in LARGE_KS:
            services = k.evaluator_services(count)
            self.assertEqual([k.evaluator_progress.service_ordinal(s) for s in services], list(range(count)))
            shares = k.evaluator_progress.partition(services, ids)
            self.assertEqual(sorted(t for v in shares.values() for t in v), sorted(ids), count)
            self.assertEqual(sum(len(v) for v in shares.values()), len(ids), count)
            for ordinal, service in enumerate(services):
                self.assertEqual(shares[service], [t for t in ids if k.evaluator_progress.bucket(t, count) == ordinal], (count, service))
        # One service more than core's slice limit is not a roster the reader accepts.
        with self.assertRaises(k.evaluator_progress.Refused):
            k.evaluator_progress.partition(k.evaluator_services(1025), ids)

    def test_partition_covers_each_id_once_and_k1_asks_everyone(self):
        ids = sorted(CORE_BUCKETS)
        shares = k.evaluator_progress.partition(['evaluator', 'evaluator-2'], ids)
        self.assertEqual(sorted(t for v in shares.values() for t in v), ids)
        self.assertEqual(shares['evaluator-2'], [t for t in ids if CORE_BUCKETS[t][1] == 1])
        with self.assertRaisesRegex(k.evaluator_progress.Refused, 'SLICE_EMPTY'):
            k.evaluator_progress.partition(['evaluator', 'evaluator-2'], ['11111111-1111-4111-8111-111111111111'])
        seen = {}
        def fetch(service, chosen, queries, budget):
            seen[service] = chosen
            return json.dumps(static_page(0, 1, R, chosen)).encode()
        k.evaluator_progress.round_view(['evaluator'], ids, fetch, demand_driven=True, sliced=True)
        self.assertEqual(seen, {'evaluator': ids})


class Progress(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name); self.out = self.d/'load'; self.out.mkdir()
        self.c, inv, rendered, self.client = sliced(2)
        self.clock = Clock()
        self.c.update(tenants=2, tier='discovery')
        self.c['deadlines'] = {'workUntil': iso(self.clock.now+7200), 'cleanupUntil': iso(self.clock.now+7800)}
        self.objects = k.validate(self.c, inv, rendered)
        self.baseline = k.observe(self.c, self.objects, self.client)
        self.targets = []; self.done = [0]
        self.client.call = Mock(side_effect=slice_pod(2, (R, S), self.targets, lambda: self.done[0]))
        self.roster = [{'id': t, 'token': 'synthetic', 'host': 'synthetic.test'} for t in (Z, A)]

    def read(self, name):
        with patch.object(k.time, 'time', self.clock.time), patch.object(k, 'active_baseline', return_value=self.baseline), \
             patch.object(execute, 'roster', return_value=self.roster):
            return execute.retained_progress(self.d, self.out, self.c, self.objects, self.client, name)

    def test_each_ordinal_is_asked_only_for_its_share(self):
        # Red before the sliced read: every ordinal was asked for every id, each refused, UNMEASURED.
        value = self.read('progress-before')
        self.assertIsNotNone(value, (self.out/'progress-before-failure.json').read_text() if (self.out/'progress-before-failure.json').exists() else '')
        self.assertEqual(sorted(self.targets), ['evaluator-0', 'evaluator-1'])
        self.assertEqual({s: v['ordinal'] for s, v in value['instances'].items()}, {'evaluator': 0, 'evaluator-2': 1})
        self.assertEqual({t: v['service'] for t, v in value['owners'].items()}, {Z: 'evaluator', A: 'evaluator-2'})
        self.assertEqual(value['slices'], {'rule': 'sha256-range-v1', 'count': 2})
        first = k.document(self.out/'progress-before-response.json')
        second = k.document(self.out/'progress-before-evaluator-2-response.json')
        self.assertEqual((first['podUid'], second['podUid']), ('uid-evaluator-0', 'uid-evaluator-1'))
        self.assertTrue((self.out/'progress-before.private.jsonl').is_file() and (self.out/'progress-before-evaluator-2.private.jsonl').is_file())

    def test_three_rounds_assess_with_shares_covering_every_id_once(self):
        for name in ('progress-before', 'progress-midpoint', 'progress-after'):
            self.assertIsNotNone(self.read(name), name)
            self.done[0] += 1
        result = execute.assess_progress(self.out, self.c, [Z, A])
        self.assertEqual((result['verdict'], result['tenants'], result['completedWorkDelta']), ('PASS', 2, 4))
        # A round whose shares overlap or miss an id is a coverage failure, not a pass.
        rounds = [k.document(self.out/(n+'.json')) for n in ('progress-before', 'progress-midpoint', 'progress-after')]
        broken = copy.deepcopy(rounds)
        broken[2]['allRows']['evaluator'][A] = broken[2]['allRows']['evaluator-2'].pop(A)
        with self.assertRaisesRegex(k.evaluator_progress.Refused, 'COVERAGE'):
            k.evaluator_progress.assess(broken, [Z, A], 'load', demand_driven=True)


class Bound(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('NS_TEST_CORE'), 'NS_TEST_CORE unset: the core tree holds the bound')
    def test_progress_reader_bound_equals_core_slice_limit(self):
        # K follows the inputs (C5(6), 2026-12-04): the one bound is core's slice limit, lib/pool-membership/slice.js MAX_MEMBERS.
        module = Path(os.environ['NS_TEST_CORE'])/'lib/pool-membership/slice.js'
        value = subprocess.run(['node', '-e', 'process.stdout.write(String(require(process.argv[1]).MAX_MEMBERS))', str(module)],
                               check=True, capture_output=True, text=True).stdout
        self.assertEqual(int(value), k.evaluator_progress.POLICY['maxInstances'])


class ProgressRoster(unittest.TestCase):
    def test_compose_names_cover_1_to_the_slice_limit_and_refuse_beyond(self):
        ordinal = k.evaluator_progress.service_ordinal
        self.assertEqual([ordinal(s) for s in ('evaluator', 'evaluator-2', 'evaluator-20', 'evaluator-32', 'evaluator-64', 'evaluator-1024')],
                         [0, 1, 19, 31, 63, 1023])
        for bad in ('evaluator-1', 'evaluator-1025', 'evaluator-02', 'evaluator-0'):
            with self.assertRaises(k.evaluator_progress.Refused):
                ordinal(bad)
        self.assertEqual(k.evaluator_progress.POLICY['maxInstances'], 1024)


class SeedAndFixtureK(unittest.TestCase):
    def test_seed_environment_follows_the_binding(self):
        writer = {'NS_INPUT_TRANSPORT': 'writer-driven'}
        k1 = {'inputTransport': 'writer-driven', 'seed': {'environment': writer}}
        self.assertEqual(fixture_copy.seed_environment(k1), writer)
        k2 = {'inputTransport': 'writer-driven', 'slices': {'evaluator': 2},
              'seed': {'environment': {'NS_EVALUATOR_WORKERS': '2', **writer}}}
        self.assertEqual(fixture_copy.seed_environment(k2), {'NS_EVALUATOR_WORKERS': '2', **writer})
        with self.assertRaisesRegex(fixture_copy.Refused, 'SEED_EVALUATOR_SLICES'):
            fixture_copy.seed_environment({'inputTransport': 'writer-driven', 'slices': {'evaluator': 2}, 'seed': {'environment': writer}})
        with self.assertRaisesRegex(fixture_copy.Refused, 'SEED_INPUT_TRANSPORT'):
            fixture_copy.seed_environment({'seed': {'environment': {}}})
        self.assertEqual(fixture_copy.slices_record(k1), {'inputTransport': 'writer-driven'})
        self.assertEqual(fixture_copy.slices_record(k2), {'evaluatorSlices': 2, 'inputTransport': 'writer-driven'})

    def test_a_writer_driven_fixture_restores_at_any_k(self):
        # K-free (decision statefulset-ordinal-scaling, amended): the seed's K is not a restore refusal.
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)/'fixture'; directory.mkdir(mode=0o700)
        parts = fixture_copy.PARTS
        manifest = {'version': 1, 'handles': dict.fromkeys(parts, 'h'), 'sizes': dict.fromkeys(parts, '1Gi'),
                    'driver': 'dobs.csi.digitalocean.com', 'tenants': 1000, 'postgresImage': 'pg',
                    'snapshotClass': 's', 'storageClass': 'c', 'inputTransport': 'writer-driven'}
        for name, value in ((fixture_copy.MANIFEST, manifest), (fixture_copy.SECRETS, [])):
            (directory/name).write_text(json.dumps(value)); (directory/name).chmod(0o600)
        chosen = {'mode': 'restore', 'directory': str(directory)}
        never = '/nonexistent/jsonnet'  # passing the checks proceeds to the renderer
        for seeded, restored in ((1, 2), (2, 1), (2, 2)):
            manifest['evaluatorSlices'] = seeded
            (directory/fixture_copy.MANIFEST).write_text(json.dumps(manifest))
            with self.assertRaises(FileNotFoundError):
                fixture_copy.render(never, '/nonexistent', 'ns', 'run', chosen, 1000, 'pg', restored)
        with self.assertRaisesRegex(fixture_copy.Refused, 'TENANTS_CHANGED'):
            fixture_copy.render(never, '/nonexistent', 'ns', 'run', chosen, 999, 'pg', 1)


class ReaderDetach(unittest.TestCase):
    def run_wait(self, attachments_per_read, seconds=90):
        clock = Clock()
        reads = iter(attachments_per_read)
        calls = []
        def run(args, **kwargs):
            calls.append(args[:2])
            if args[1] == 'pvc':
                return subprocess.CompletedProcess(args, 0, b'pvc-123')
            names = next(reads)
            items = [{'metadata': {'name': n}, 'spec': {'source': {'persistentVolumeName': v}}} for n, v in names]
            return subprocess.CompletedProcess(args, 0, json.dumps({'items': items}).encode())
        return reader.wait_detached(run, 'fixture-primer-results', clock.now + 3600, seconds, clock), calls

    def test_reader_waits_until_the_primer_volume_is_detached(self):
        held = [('csi-a', 'pvc-123'), ('csi-other', 'pvc-999')]
        value, calls = self.run_wait([held, held, [('csi-other', 'pvc-999')]])
        self.assertEqual(value['attachedAtCreate'], [])
        self.assertEqual(value['waitedSeconds'], 4)
        self.assertEqual(calls.count(['get', 'volumeattachments']), 3)

    def test_wait_is_bounded_and_recorded(self):
        held = [('csi-a', 'pvc-123')]
        value, _ = self.run_wait([held] * 100, seconds=10)
        self.assertEqual((value['attachedAtCreate'], value['waitedSeconds']), (['csi-a'], 10))


class ReaderHeld(unittest.TestCase):
    """Fault 2: the reader is bound to the primer Pod's node before the primer exits, so the RWO
    volume is never detached and re-attached between them."""
    job = {'metadata': {'name': 'primer'}, 'spec': {'activeDeadlineSeconds': 600, 'template': {
        'metadata': {'labels': {'nightscout.org/run-id': 'r'}},
        'spec': {'containers': [{'name': 'primer', 'image': 'app', 'imagePullPolicy': 'IfNotPresent',
                                 'securityContext': {}, 'resources': {}}],
                 'nodeSelector': {'kubernetes.io/hostname': 'n1'},
                 'volumes': [{'name': 'client-state', 'persistentVolumeClaim': {'claimName': 'fixture-primer-results'}}]}}}}
    inventory = {'namespace': 'ns', 'results': {'primer': {'claim': 'fixture-primer-results', 'file': 'tenants.json'}}}

    def test_reader_is_created_on_the_scheduled_primer_node(self):
        clock, calls, polls = Clock(), [], iter([[], [{'spec': {}}], [{'spec': {'nodeName': 'n1'}}]])
        def run(args, input=None, **kwargs):
            calls.append(args[:2])
            if args[:2] == ['get', 'pods']:
                return subprocess.CompletedProcess(args, 0, json.dumps({'items': next(polls)}).encode())
            body = json.loads(input)
            calls.append(body)
            return subprocess.CompletedProcess(args, 0, json.dumps({'metadata': {'name': 'fixture-reader-x', 'uid': 'u'}}).encode())
        held = reader.hold_reader(run, self.job, self.inventory, clock.now + 3600, clock)
        pod = calls[-1]
        self.assertEqual((held['name'], held['node']), ('fixture-reader-x', 'n1'))
        self.assertEqual(pod['spec']['nodeName'], 'n1')
        self.assertEqual(pod['spec']['volumes'], [{'name': 'client-state', 'persistentVolumeClaim':
                         {'claimName': 'fixture-primer-results', 'readOnly': True}}])
        self.assertNotIn(['get', 'volumeattachments'], calls)
        with self.assertRaisesRegex(RuntimeError, 'PRIMER_UNSCHEDULED'):
            reader.hold_reader(lambda args, **kw: subprocess.CompletedProcess(args, 0, b'{"items": []}'),
                               self.job, self.inventory, clock.now + 5, clock)

    def test_a_held_reader_is_read_without_a_new_pod_or_attachment_wait(self):
        calls = []
        def fake(argv, **kwargs):
            args = argv[3:]
            calls.append(args[:2])
            if args[:2] == ['get', 'pod']:
                body = {'metadata': {'uid': 'u'}, 'status': {'conditions': [{'type': 'Ready', 'status': 'True'}]}}
            elif args[0] == 'exec':
                body = {'version': 1, 'tenants': []}
            else:
                body = {'items': []}
            return subprocess.CompletedProcess(argv, 0, json.dumps(body).encode())
        directory = Path(tempfile.mkdtemp())/'fixture'
        inventory = {**self.inventory, 'storage': {'claims': {}}}
        with patch.object(reader.subprocess, 'run', side_effect=fake), \
             patch('contract.tenant_projection', return_value=[]):
            reader.read_roster(['kubectl', '-n', 'ns'], self.job, inventory, directory, 0, 1e12, 'claim',
                               {'name': 'fixture-reader-x', 'uid': 'u', 'node': 'n1'})
        self.assertNotIn(['create', '-f'], calls)
        self.assertNotIn(['get', 'volumeattachments'], calls)
        self.assertTrue((directory/'reader-held.json').is_file())

    def held_roster(self, exec_results):
        """read_roster over a held reader whose exec answers come from EXEC_RESULTS ((code, stderr) or None for success)."""
        import kube_retry
        execs = []
        def fake(argv, **kwargs):
            args = argv[3:]
            if args[0] == 'exec':
                execs.append(args)
                step = exec_results.pop(0)
                if step:
                    return subprocess.CompletedProcess(argv, step[0], b'', step[1])
                body = {'version': 1, 'tenants': []}
            elif args[:2] == ['get', 'pod']:
                body = {'metadata': {'uid': 'u'}, 'status': {'conditions': [{'type': 'Ready', 'status': 'True'}]}}
            else:
                body = {'items': []}
            return subprocess.CompletedProcess(argv, 0, json.dumps(body).encode(), b'')
        directory = Path(tempfile.mkdtemp())/'fixture'
        inventory = {**self.inventory, 'storage': {'claims': {}}}
        with patch.object(reader.subprocess, 'run', side_effect=fake), \
             patch.dict(kube_retry.run.__kwdefaults__, {'sleep': lambda seconds: None}), \
             patch('contract.tenant_projection', return_value=[]):
            try:
                reader.read_roster(['kubectl', '-n', 'ns'], self.job, inventory, directory, 0, 1e12, 'claim',
                                   {'name': 'fixture-reader-x', 'uid': 'u', 'node': 'n1'})
                error = None
            except subprocess.CalledProcessError as caught:
                error = caught
        return directory, execs, error

    def test_a_roster_exec_lost_to_a_tunnel_interruption_is_asked_again(self):
        # Phase C of REQUAL-CUT: one exec lost to a control-plane-to-node interruption ended the attach.
        lost = (1, b'Error from server: error dialing backend: EOF\n')
        directory, execs, error = self.held_roster([lost, lost, None])
        self.assertIsNone(error)
        self.assertEqual(len(execs), 3)
        self.assertFalse(list(directory.glob('kubectl-failure*.json')))

    def test_a_roster_exec_that_keeps_failing_leaves_its_argv_and_stderr_in_the_runtime_directory(self):
        lost = (1, b'Error from server: error dialing backend: dial tcp 10.0.0.9:10250: i/o timeout\n')
        directory, execs, error = self.held_roster([lost] * 5)
        self.assertIsNotNone(error)
        record = json.loads((directory/'kubectl-failure.json').read_text())
        self.assertEqual(record['argv'][:5], ['kubectl', '-n', 'ns', 'exec', 'fixture-reader-x'])
        self.assertIn('error dialing backend', record['stderrTail'])
        self.assertEqual(record['returncode'], 1)

    def test_a_credential_flag_is_not_recorded(self):
        self.assertEqual(reader._argv_record(['kubectl', '--token', 'abc', '--password=zz', 'get']),
                         ['kubectl', '--token', 'REDACTED', '--password=REDACTED', 'get'])


if __name__ == '__main__':
    unittest.main()
