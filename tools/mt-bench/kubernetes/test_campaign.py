"""Cluster-resident campaigns: seal verification, collect-before-delete, controller resume, census, close, the in-cluster
fixture catalog, and offline rescore of a fetched packet. Fakes stand in for the store and kubectl; the live S3 controls
run when EVIDENCE_STORE_TEST_ENDPOINT is set (a local S3-compatible store), the kind controls in test_campaign_kind.py."""
import base64
import json
import os
import shutil
import sys
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import campaign
import evidence_store
import packet_seal


class FakeStore:
    def __init__(self, bucket='lane9-test'):
        self.bucket, self.objects, self.exists, self.deleted = bucket, {}, True, []

    def put(self, key, body, content_type=None):
        self.objects[key] = bytes(body)

    def get(self, key):
        if key not in self.objects:
            raise evidence_store.StoreError(404, 'NoSuchKey')
        return self.objects[key]

    def delete(self, key):
        self.deleted.append(key)
        self.objects.pop(key, None)

    def list(self, prefix=''):
        return [{'key': k, 'bytes': len(v), 'etag': ''} for k, v in sorted(self.objects.items()) if k.startswith(prefix)]

    def bucket_exists(self):
        return self.exists

    def create_bucket(self):
        self.exists = True

    def delete_bucket(self):
        assert not self.objects
        self.exists = False

    def describe(self):
        return {'bucket': self.bucket}


def manifest(**extra):
    m = {'version': 1, 'campaign': 'c1', 'runner': 'synthetic', 'controllerImage': 'kind.local/controller:test',
         'caseDeadlineSeconds': 600, 'maxAttempts': 2, 'synthetic': {'image': 'kind.local/controller:test'},
         'store': {'endpoint': 'http://s3.local:9000', 'bucket': 'lane9-test', 'addressing': 'path'},
         'cases': [{'name': 'one'}, {'name': 'two'}]}
    m.update(extra)
    return m


class FakeKube:
    """Namespaces, supervisor Jobs and cleanup ConfigMaps; a supervisor 'runs' when its case is released or its
    heartbeat is stale, by writing its result ConfigMap."""

    def __init__(self):
        self.namespaces, self.jobs, self.configmaps, self.calls = {}, set(), {}, []
        self.cluster = {k: [] for k in ('pvc', 'pv', 'services', 'volumesnapshotcontents', 'clusterroles')}

    def __call__(self, argv, data=None, check=True):
        self.calls.append(list(argv))
        a = [x for x in argv if not x.startswith('--')]
        if a[:1] == ['-n']:
            ns, a = a[1], a[2:]
        else:
            ns = None
        if a[:2] == ['get', 'namespace']:
            got = self.namespaces.get(a[2])
            if 'name' in argv:
                return 'namespace/' + a[2] if got else ''
            if any(x.startswith('jsonpath=') for x in argv):
                return got['labels'].get('nightscout.org/run-id', '') if got else ''
            return json.dumps({'metadata': {'name': a[2], 'labels': got['labels'], 'annotations': got['annotations']}}) if got else ''
        if a[:2] == ['get', 'namespaces']:
            return json.dumps({'items': [{'metadata': {'name': n, 'labels': v['labels']}} for n, v in self.namespaces.items()]})
        if a[:2] == ['get', 'configmaps'] and '-l' not in argv:
            return json.dumps({'items': [{'metadata': {'name': n}} for n in self.configmaps]})
        if a[0] == 'get' and a[1] in ('pvc', 'pv', 'services', 'volumesnapshotcontents', 'clusterroles', 'clusterrolebindings',
                                      'validatingadmissionpolicies', 'validatingadmissionpolicybindings', 'jobs', 'pods',
                                      'configmaps', 'secrets', 'serviceaccounts', 'roles', 'rolebindings'):
            return json.dumps({'items': self.cluster.get(a[1], [])})
        if a[:2] == ['get', 'job']:
            return json.dumps({'metadata': {'name': a[2]}}) if a[2] in self.jobs else ''
        if a[:2] == ['get', 'configmap']:
            got = self.configmaps.get(a[2])
            return json.dumps({'data': {'result': got}}) if got else ''
        if a[0] == 'annotate':
            if a[2] not in self.namespaces:
                raise subprocess.CalledProcessError(1, argv)
            key, value = a[3].split('=', 1)
            self.namespaces[a[2]]['annotations'][key] = value
            if key == 'nightscout.org/case-released':
                self.finish(a[2], 'released')
            return ''
        if a[0] == 'apply':
            doc = json.loads(data)
            for item in doc.get('items', [doc]):
                if item['kind'] == 'Namespace':
                    self.namespaces[item['metadata']['name']] = {'labels': item['metadata']['labels'], 'annotations': {}}
                if item['kind'] == 'Job':
                    self.jobs.add(item['metadata']['name'])
            return ''
        if a[:2] == ['delete', 'namespace']:
            self.namespaces.pop(a[2], None)
            return ''
        if a[0] == 'delete':
            if a[1] == 'job':
                self.jobs.discard(a[2])
            if a[1] == 'configmap':
                self.configmaps.pop(a[2], None)
            return ''
        return ''

    def finish(self, ns, reason):
        rid = self.namespaces[ns]['labels']['nightscout.org/run-id']
        if 'case-supervisor-' + rid in self.jobs:
            self.namespaces.pop(ns)
            self.configmaps['case-cleanup-' + rid] = json.dumps({'verdict': 'CLEANED', 'reason': reason, 'runId': rid})


class Runner:
    calls = []
    outcome = {'state': 'scored', 'verdict': 'PASS'}
    hook = None   # called as the case starts (a store outage, for example)

    def __init__(self, m, call):
        self.call = call

    def namespace(self, rid):
        return 'ns-' + rid

    def cluster_scoped(self, rid):
        return ()

    def run(self, case, rid, ns, directory, deadline):
        Runner.calls.append(rid)
        if Runner.hook:
            Runner.hook()
        self.call(['apply', '-f', '-'], json.dumps({'kind': 'Namespace', 'metadata': {'name': ns, 'labels': {'nightscout.org/run-id': rid}}}))
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'k6-summary.json').write_text('{"metrics": {}}')
        (directory.parent / (rid + '.inputs')).mkdir(exist_ok=True)
        (directory.parent / (rid + '.inputs/profile.json')).write_text('{}')   # the existing path's sibling directory
        import time
        time.sleep(0.3)   # long enough for the watcher to see the namespace and apply the supervisor
        if isinstance(Runner.outcome, Exception):
            raise Runner.outcome
        return dict(Runner.outcome)

    validate = staticmethod(lambda m: None)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        campaign.RUNNERS['fake'] = Runner
        self.addCleanup(campaign.RUNNERS.pop, 'fake')
        Runner.calls, Runner.outcome, Runner.hook = [], {'state': 'scored', 'verdict': 'PASS'}, None
        self.store, self.kube = FakeStore(), FakeKube()

    def controller(self, m=None):
        return campaign.Controller(m or manifest(runner='fake'), self.store, self.kube, workdir=self.tmp / 'work',
                                   sleep=lambda s: None, heartbeat_seconds=0.05, sync_seconds=0, supervisor_wait=5, pod='pod-1')


class Manifest(unittest.TestCase):
    def test_refusals(self):
        campaign.validate(manifest())
        for bad, code in [(dict(campaign='Bad_Name'), 'NAME'), (dict(runner='other'), 'RUNNER'),
                          (dict(controllerImage='registry/x:latest'), 'CONTROLLER_IMAGE_DIGEST'),
                          (dict(cases=[{'name': 'a'}, {'name': 'a'}]), 'CASE_DUPLICATE'),
                          (dict(store={'endpoint': 'x', 'bucket': 'b', 'secretKey': 's'}), 'STORE_CREDENTIALS_IN_MANIFEST')]:
            with self.assertRaisesRegex(campaign.Refused, code):
                campaign.validate(manifest(**bad))

    def test_controller_can_reserve_ports_for_the_viewer_ramp(self):
        def spec(**options):
            return campaign.render(campaign.validate(manifest(**options)))['items'][-1]['spec']['template']['spec']
        self.assertNotIn('securityContext', spec())
        self.assertEqual(spec(controllerPortRange=[32768, 65535])['securityContext']['sysctls'],
                         [{'name': 'net.ipv4.ip_local_port_range', 'value': '32768 65535'}])
        for invalid in ([32768, 65536], [32768, 32768], [0, 65535], [32768], '32768 65535'):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(campaign.Refused, 'CONTROLLER_PORT_RANGE'):
                spec(controllerPortRange=invalid)

    @staticmethod
    def allowed(items, verb, group, resource, namespace=None, name=None):
        """Kubernetes RBAC for the controller's ServiceAccount from the rendered objects alone: ClusterRoleBindings apply
        everywhere, RoleBindings only in their own namespace."""
        roles = {i['metadata']['name']: i['rules'] for i in items if i['kind'] == 'ClusterRole'}
        bound = [b['roleRef']['name'] for b in items if b['kind'] == 'ClusterRoleBinding']
        if namespace:
            bound += [b['roleRef']['name'] for b in items if b['kind'] == 'RoleBinding' and b['metadata'].get('namespace') == namespace]
        return any((group in r['apiGroups'] or '*' in r['apiGroups']) and ('*' in r['verbs'] or verb in r['verbs'])
                   and (resource in r['resources'] or '*' in r['resources'])
                   and (not r.get('resourceNames') or name in r['resourceNames'])
                   for n in bound for r in roles[n])

    def test_controller_reads_secrets_only_in_bench_control_and_its_own_runs(self):
        items = campaign.render(manifest())['items']
        can = lambda *a, **k: self.allowed(items, *a, **k)
        for verb in ('get', 'list', 'watch', 'create'):
            self.assertFalse(can(verb, '', 'secrets', 'ns-other-run'), verb)       # a namespace outside its runs
            self.assertFalse(can(verb, '', 'secrets', 'ns-vault-unseal-ns'), verb)
            self.assertFalse(can(verb, '', 'secrets'), verb)                       # cluster-wide
            self.assertTrue(can(verb, '', 'secrets', 'bench-control'), verb)
        self.assertFalse(can('get', '', 'secrets', 'kube-system'))
        # nothing else was lost: what lifecycle.py, the census and the supervisors call
        for group, resource in [('', 'namespaces'), ('', 'pods'), ('', 'pods/log'), ('', 'configmaps'), ('', 'persistentvolumes'),
                                ('', 'nodes'), ('batch', 'jobs'), ('apps', 'statefulsets'), ('networking.k8s.io', 'networkpolicies'),
                                ('snapshot.storage.k8s.io', 'volumesnapshotcontents'), ('storage.k8s.io', 'volumeattachments'),
                                ('admissionregistration.k8s.io', 'validatingadmissionpolicies'), ('metrics.k8s.io', 'pods'),
                                ('rbac.authorization.k8s.io', 'clusterrolebindings'), ('rbac.authorization.k8s.io', 'roles')]:
            for verb in ('get', 'create', 'delete'):
                self.assertTrue(can(verb, group, resource, 'ns-run'), (group, resource, verb))
        # no way to bind or escalate to a wider role than its own secrets role and the Vault delegator
        self.assertFalse(can('escalate', 'rbac.authorization.k8s.io', 'clusterroles', name='cluster-admin'))
        self.assertFalse(can('bind', 'rbac.authorization.k8s.io', 'clusterroles', name='cluster-admin'))
        self.assertTrue(can('bind', 'rbac.authorization.k8s.io', 'clusterroles', name='campaign-c1-secrets'))
        self.assertTrue(can('bind', 'rbac.authorization.k8s.io', 'clusterroles', name='system:auth-delegator'))
        env = {e['name']: e.get('value') for e in items[-1]['spec']['template']['spec']['containers'][0]['env']}
        self.assertEqual(env['NS_CAMPAIGN_SECRETS_ROLE'], 'campaign-c1-secrets')
        self.assertEqual(env['NS_CAMPAIGN_SERVICE_ACCOUNT'], 'bench-control/campaign-c1')
        # a run namespace is bound by lifecycle.py when it creates the namespace
        life = (Path(__file__).parent / 'lifecycle.py').read_text()
        self.assertLess(life.index("os.environ.get('NS_CAMPAIGN_SECRETS_ROLE')"), life.index("install('foundation')"))

    def test_render_confines_writes_and_carries_no_credentials(self):
        items = campaign.render(manifest())['items']
        kinds = [i['kind'] for i in items]
        self.assertEqual(kinds[-1], 'Job')   # applied after the policy
        policy = next(i for i in items if i['kind'] == 'ValidatingAdmissionPolicy')
        self.assertIn("startsWith('c1-')", policy['spec']['validations'][0]['expression'])
        self.assertIn('system:serviceaccount:bench-control:campaign-c1', policy['spec']['matchConditions'][0]['expression'])
        job = items[-1]
        self.assertEqual(job['spec']['podReplacementPolicy'], 'Failed')
        env = job['spec']['template']['spec']['containers'][0]['env']
        self.assertTrue(all('value' not in e for e in env if 'KEY' in e['name']))
        self.assertNotIn('Secret', kinds)
        self.assertNotIn('imagePullSecrets', job['spec']['template']['spec'])
        pulled = campaign.render(manifest(pullSecret='campaign-pull'))['items'][-1]['spec']['template']['spec']
        self.assertEqual(pulled['imagePullSecrets'], [{'name': 'campaign-pull'}])
        self.assertIn({'name': 'pull', 'secret': {'secretName': 'campaign-pull'}}, pulled['volumes'])


class Seal(Base):
    def packet(self):
        d = self.tmp / 'case'
        (d / 'load').mkdir(parents=True)
        (d / 'load/k6.log').write_text('a\n')
        (d / 'load/window.json').write_text('{}')
        (d / 'runtime').mkdir()
        (d / 'runtime/data-roster.private.json').write_text('[]')   # private: never uploaded
        return d

    def test_verify_and_its_three_failure_controls(self):
        d = self.packet()
        up = packet_seal.Uploader(self.store, 'c1/cases/x/attempt-1')
        seal = up.seal(d, 'scored')
        self.assertEqual(sorted(seal['files']), ['load/k6.log', 'load/window.json'])
        self.assertNotIn('c1/cases/x/attempt-1/files/runtime/data-roster.private.json', self.store.objects)
        self.assertTrue(packet_seal.verify(d, seal)['verified'])
        (d / 'load/k6.log').write_text('b\n')
        with self.assertRaisesRegex(packet_seal.SealError, 'ALTERED'):
            packet_seal.verify(d, seal)
        (d / 'load/k6.log').unlink()
        with self.assertRaisesRegex(packet_seal.SealError, 'MISSING'):
            packet_seal.verify(d, seal)
        (d / 'load/k6.log').write_text('a\n')
        (d / 'load/extra').write_text('x')
        with self.assertRaisesRegex(packet_seal.SealError, 'UNSEALED'):
            packet_seal.verify(d, seal)

    def test_progressive_upload_sends_only_new_or_changed_files(self):
        d = self.packet()
        up = packet_seal.Uploader(self.store, 'p')
        self.assertEqual(up.sync(d), 2)
        self.assertEqual(up.sync(d), 0)
        (d / 'load/k6.log').write_text('a\nb\n')
        self.assertEqual(up.sync(d), 1)

    def test_seal_withdraws_an_uploaded_file_that_was_renamed_away(self):
        d = self.packet()
        up = packet_seal.Uploader(self.store, 'p')
        (d / 'load/exits.json.partial').write_text('[]')
        self.assertEqual(up.sync(d), 3)
        (d / 'load/exits.json.partial').rename(d / 'load/exits.json')
        seal = up.seal(d, 'scored')
        self.assertEqual(seal['withdrawn'], ['load/exits.json.partial'])
        self.assertEqual(sorted(k for k in self.store.objects if k.startswith('p/files/')),
                         ['p/files/' + rel for rel in sorted(seal['files'])])
        self.assertTrue(packet_seal.verify(d, seal)['verified'])


class Collect(Base):
    def finished(self, case='one', state='scored', tamper=False, extra=False):
        d = self.tmp / ('p-' + case)
        d.mkdir()
        (d / 'result.json').write_text('{"verdict": "PASS"}')
        pfx = campaign.attempt_prefix('c1', case, 1)
        packet_seal.Uploader(self.store, pfx).seal(d, state)
        if tamper:
            self.store.objects[pfx + 'files/result.json'] = b'{"verdict": "FAIL"}'
        if extra:
            self.store.objects[pfx + 'files/late.json'] = b'{}'
        self.store.put(campaign.case_prefix('c1', case) + 'status.json',
                       json.dumps({'case': case, 'state': state, 'attempts': [{'attempt': 1}]}).encode())

    def test_collect_verifies_then_deletes_and_the_bucket_reads_empty(self):
        self.store.put('c1/campaign.json', b'{}')
        self.finished('one')
        self.finished('two', state='UNMEASURED')
        report = campaign.collect(self.store, 'c1', self.tmp / 'out')
        self.assertEqual(report['collected'], {'one': 'scored', 'two': 'UNMEASURED'})
        self.assertEqual(self.store.objects, {})
        self.assertEqual(json.loads((self.tmp / 'out/one/attempt-1/files/result.json').read_text())['verdict'], 'PASS')
        self.assertTrue((self.tmp / 'out/campaign.json').is_file())

    # Ruling 2026-12-07: an altered object is kept and recorded; the old left-out rule (SOAK s6 2026-12-06) is retired.
    def test_regression_an_object_that_fails_its_seal_is_kept_named_and_the_rest_is_collected(self):
        self.finished('one', tamper=True)
        report = campaign.collect(self.store, 'c1', self.tmp / 'out')
        self.assertEqual((report['collected'], report['failures']), ({'one': 'scored'}, {}))
        self.assertEqual(report['sealMismatch'], {'one': {1: ['result.json']}})
        self.assertEqual(json.loads((self.tmp / 'out/one/attempt-1/files/result.json').read_text())['verdict'], 'FAIL')
        self.assertTrue((self.tmp / 'out/one/attempt-1/SEAL.json').is_file())
        check = json.loads((self.tmp / 'out/one/attempt-1.seal-check.json').read_text())
        self.assertEqual((check['verified'], check['code'], check['sealMismatch']), (False, 'PACKET_FILE_ALTERED', ['result.json']))
        self.assertIn('sha256', check['check'])
        self.assertEqual(self.store.objects, {})

    def test_regression_a_file_read_with_the_wrong_bytes_is_read_again_before_it_is_kept(self):
        self.finished('one')
        key = campaign.attempt_prefix('c1', 'one', 1) + 'files/result.json'
        right, reads, get = self.store.objects[key], [], self.store.get

        def once_altered(k):   # the first read of the packet file arrives altered (the 12-17 soak), the next right
            if k == key:
                reads.append(k)
                return right[:-3] + b'XYZ' if len(reads) == 1 else right
            return get(k)
        self.store.get = once_altered
        report = campaign.collect(self.store, 'c1', self.tmp / 'out')
        self.assertEqual(len(reads), 2)
        self.assertEqual(report['refetched'], {'one': {1: [{'file': 'result.json', 'code': 'PACKET_FILE_ALTERED'}]}})
        self.assertNotIn('sealMismatch', report)
        self.assertTrue(json.loads((self.tmp / 'out/one/attempt-1.seal-check.json').read_text())['verified'])

    def test_a_verified_attempt_records_its_seal_check(self):
        self.finished('one')
        campaign.collect(self.store, 'c1', self.tmp / 'out')
        check = json.loads((self.tmp / 'out/one/attempt-1.seal-check.json').read_text())
        self.assertEqual((check['verified'], check['files']), (True, 1))

    def test_a_missing_object_fails_verification(self):
        self.finished('one')
        del self.store.objects[campaign.attempt_prefix('c1', 'one', 1) + 'files/result.json']
        report = campaign.collect(self.store, 'c1', self.tmp / 'out')
        self.assertEqual(report['failures']['one'][0]['code'], 'PACKET_FILE_MISSING')
        self.assertEqual(self.store.deleted, [])

    def test_an_unsealed_object_is_never_deleted(self):
        self.finished('one', extra=True)
        report = campaign.collect(self.store, 'c1', self.tmp / 'out')
        self.assertEqual(report['kept'], [campaign.attempt_prefix('c1', 'one', 1) + 'files/late.json'])
        self.assertIn(campaign.case_prefix('c1', 'one') + 'status.json', self.store.objects)

    def test_a_running_case_is_pending_and_one_case_can_be_fetched_on_demand(self):
        self.store.put('c1/campaign.json', b'{}')
        self.finished('one')
        self.store.put(campaign.case_prefix('c1', 'two') + 'status.json', b'{"state": "running", "attempts": []}')
        report = campaign.collect(self.store, 'c1', self.tmp / 'out', case='one')
        self.assertEqual((report['collected'], report['pending']), ({'one': 'scored'}, []))
        self.assertIn('c1/campaign.json', self.store.objects)
        self.assertEqual(campaign.collect(self.store, 'c1', self.tmp / 'out')['pending'], ['two'])


class ControllerRuns(Base):
    def test_cases_run_in_order_sealed_and_cleaned_by_their_supervisor(self):
        done = self.controller().run()
        self.assertEqual({k: v['state'] for k, v in done.items()}, {'one': 'scored', 'two': 'scored'})
        self.assertEqual(Runner.calls, ['c1-one-a1', 'c1-two-a1'])
        for case in ('one', 'two'):
            seal = json.loads(self.store.objects[campaign.attempt_prefix('c1', case, 1) + 'SEAL.json'])
            self.assertIn('k6-summary.json', seal['files'])
            self.assertIn('campaign-siblings/c1-%s-a1.inputs/profile.json' % case, seal['files'])
            cleanup = json.loads(self.store.objects[campaign.attempt_prefix('c1', case, 1) + 'files/campaign-cleanup.json'])
            self.assertEqual((cleanup['verdict'], cleanup['by'], cleanup['reason']), ('CLEANED', 'supervisor', 'released'))
        self.assertEqual(self.kube.namespaces, {})
        self.assertEqual(self.kube.jobs, set())   # supervisors retired after their result is read

    def test_the_injected_error_log_is_collected_when_present_and_absent_otherwise(self):
        path = self.tmp / 'inject-transport-error'
        with patch.dict(os.environ, {'NS_KUBE_RETRY_INJECT': str(path)}):
            self.controller(manifest(runner='fake', cases=[{'name': 'one'}])).run()
            files = campaign.attempt_prefix('c1', 'one', 1) + 'files/'
            self.assertNotIn(files + 'inject-transport-error.log', self.store.objects)
            self.store, self.kube = FakeStore(), FakeKube()
            Runner.calls = []
            Path(str(path) + '.log').write_text('2026-12-02T00:00:00Z get 2 left\n')
            self.controller(manifest(runner='fake', cases=[{'name': 'one'}])).run()
            self.assertEqual(self.store.objects[files + 'inject-transport-error.log'], b'2026-12-02T00:00:00Z get 2 left\n')

    def test_a_restarted_controller_skips_finished_cases_and_reruns_the_interrupted_one_fresh(self):
        self.controller(manifest(runner='fake', cases=[{'name': 'one'}])).run()
        # Attempt 1 of case two was running when its controller Pod died: its namespace, its supervisor, one uploaded file.
        self.kube.namespaces['ns-c1-two-a1'] = {'labels': {'nightscout.org/run-id': 'c1-two-a1'}, 'annotations': {}}
        self.kube.jobs.add('case-supervisor-c1-two-a1')
        self.kube.configmaps['case-cleanup-c1-two-a1'] = json.dumps({'verdict': 'CLEANED', 'reason': 'heartbeat-stale'})
        pfx = campaign.attempt_prefix('c1', 'two', 1)
        self.store.put(pfx + 'files/k6.log', b'partial\n')
        self.store.put(campaign.case_prefix('c1', 'two') + 'status.json', json.dumps(
            {'case': 'two', 'state': 'running', 'attempts': [{'attempt': 1, 'runId': 'c1-two-a1', 'namespace': 'ns-c1-two-a1',
                                                             'state': 'running', 'controllerPod': 'pod-0'}]}).encode())
        Runner.calls = []
        done = self.controller().run()
        self.assertEqual(Runner.calls, ['c1-two-a2'])   # one is not rerun; two runs again in a fresh namespace
        two = done['two']
        self.assertEqual(two['state'], 'scored')
        self.assertEqual([(a['attempt'], a['state'], a.get('reason')) for a in two['attempts']],
                         [(1, 'UNMEASURED', 'controller-interrupted'), (2, 'scored', None)])
        seal = json.loads(self.store.objects[pfx + 'SEAL.json'])
        self.assertEqual(sorted(seal['files']), ['controller-interrupted.json', 'k6.log'])
        note = json.loads(self.store.objects[pfx + 'files/controller-interrupted.json'])
        self.assertEqual((note['cleanup']['reason'], note['interruptedPod']), ('heartbeat-stale', 'pod-0'))
        report = campaign.collect(self.store, 'c1', self.tmp / 'out')   # the interrupted attempt's seal verifies
        self.assertEqual(report['failures'], {})

    def test_interrupted_before_a_supervisor_existed_the_controller_cleans_up_itself(self):
        self.kube.namespaces['ns-c1-one-a1'] = {'labels': {'nightscout.org/run-id': 'c1-one-a1'}, 'annotations': {}}
        self.store.put(campaign.case_prefix('c1', 'one') + 'status.json', json.dumps(
            {'case': 'one', 'state': 'running', 'attempts': [{'attempt': 1, 'runId': 'c1-one-a1', 'namespace': 'ns-c1-one-a1'}]}).encode())
        done = self.controller(manifest(runner='fake', cases=[{'name': 'one'}])).run()
        self.assertNotIn('ns-c1-one-a1', self.kube.namespaces)
        self.assertEqual(done['one']['attempts'][0]['cleanup'], 'CLEANED')

    def test_a_stage_that_stopped_at_its_bound_keeps_its_namespace_for_the_supervisor(self):
        """H3: stage-stop.json with hold means the case is not released, so the supervisor (stale heartbeat or deadline)
        decides; the namespace is still present when the controller stops waiting."""
        class Stopped(Runner):
            def run(self, case, rid, ns, directory, deadline):
                outcome = Runner.run(self, case, rid, ns, directory, deadline)
                (directory / 'runtime').mkdir(parents=True, exist_ok=True)
                (directory / 'runtime/stage-stop.json').write_text(json.dumps({'stage': 'catchup', 'hold': True}))
                return dict(outcome, state='failed')
        campaign.RUNNERS['fake'] = Stopped
        m = manifest(runner='fake', cases=[{'name': 'one'}], heartbeatGraceSeconds=0)
        done = campaign.Controller(m, self.store, self.kube, workdir=self.tmp / 'work', sleep=lambda s: None,
                                   heartbeat_seconds=0.05, sync_seconds=0, supervisor_wait=1, pod='pod-1').run()
        self.assertFalse([c for c in self.kube.calls if c[:1] == ['annotate'] and 'nightscout.org/case-released=true' in c])
        self.assertIn('ns-c1-one-a1', self.kube.namespaces)
        self.assertEqual(done['one']['attempts'][0]['cleanup'], 'UNCONFIRMED')

    def test_attempts_are_bounded(self):
        self.store.put(campaign.case_prefix('c1', 'one') + 'status.json', json.dumps(
            {'case': 'one', 'state': 'running', 'attempts': [
                {'attempt': 1, 'runId': 'c1-one-a1', 'namespace': 'ns-c1-one-a1', 'state': 'UNMEASURED'},
                {'attempt': 2, 'runId': 'c1-one-a2', 'namespace': 'ns-c1-one-a2'}]}).encode())
        done = self.controller(manifest(runner='fake', cases=[{'name': 'one'}])).run()
        self.assertEqual(done['one']['state'], 'UNMEASURED')
        self.assertEqual(Runner.calls, [])

    def test_a_runner_crash_is_failed_never_scored_and_still_sealed(self):
        Runner.outcome = RuntimeError('boom')
        done = self.controller(manifest(runner='fake', cases=[{'name': 'one'}])).run()
        self.assertEqual((done['one']['state'], done['one']['reason']), ('failed', 'RuntimeError'))
        self.assertIn(campaign.attempt_prefix('c1', 'one', 1) + 'SEAL.json', self.store.objects)

    def test_unconfirmed_cleanup_never_scores(self):
        self.kube.finish = lambda ns, reason: None   # the supervisor never reports
        done = self.controller(manifest(runner='fake', cases=[{'name': 'one'}])).run()
        self.assertEqual(done['one']['state'], 'UNMEASURED')
        self.assertEqual(done['one']['attempts'][0]['cleanup'], 'UNCONFIRMED')


class DownStore(FakeStore):
    """Refuses every operation (connection refused, as a store Pod scaled to 0 or a node that lost the control plane
    answers) while `down`."""

    def __init__(self):
        super().__init__()
        self.down, self.refused = False, 0

    def gate(self):
        if self.down:
            self.refused += 1
            import urllib.error
            raise urllib.error.URLError(ConnectionRefusedError(111, 'Connection refused'))

    def put(self, key, body, content_type=None):
        self.gate()
        super().put(key, body, content_type)

    def get(self, key):
        self.gate()
        return super().get(key)

    def delete(self, key):
        self.gate()
        super().delete(key)

    def list(self, prefix=''):
        self.gate()
        return super().list(prefix)


def time_now():
    import time
    return time.time()


class StoreOutage(Base):
    """STORE-OUTAGE-RIDE (DEEP-COHORT attempt 2, 2026-12-03): a store outage during and after the load costs time, never
    the case. Evidence written while the store is down stays in the case directory and is sent once it answers; the
    outage is a reported signal (start, end, operations retried) in the status row and the packet."""

    def setUp(self):
        super().setUp()
        self.store, self.pauses, self.now = DownStore(), [], 1000.0

    def controller(self, m=None, up_after=3, clock=None):
        def sleep(seconds):
            self.now += seconds
            if seconds >= evidence_store.BACKOFF[0]:   # a store back-off pause (await_cleanup polls every 5 s)
                self.pauses.append(seconds)
                if up_after is not None and len(self.pauses) >= up_after:
                    self.store.down = False
        return campaign.Controller(m or manifest(runner='fake', cases=[{'name': 'one'}]), self.store, self.kube,
                                   workdir=self.tmp / 'work', sleep=sleep, clock=clock or time_now, heartbeat_seconds=0.05,
                                   sync_seconds=0, supervisor_wait=5, pod='pod-1')

    def test_regression_an_outage_from_the_load_through_the_seal_is_ridden_out_and_the_case_scores(self):
        Runner.hook = lambda: setattr(self.store, 'down', True)   # down before the case writes anything
        done = self.controller().run()
        self.assertEqual((done['one']['state'], done['one']['verdict']), ('scored', 'PASS'))
        self.assertEqual(self.pauses[:3], [10, 20, 40])   # the one back-off (evidence_store.BACKOFF), doubling
        pfx = campaign.attempt_prefix('c1', 'one', 1)
        seal = json.loads(self.store.objects[pfx + 'SEAL.json'])
        # written while the store was down, sent once it answered
        for rel in ('k6-summary.json', 'campaign-outcome.json', campaign.STORE_OUTAGE):
            self.assertIn(rel, seal['files'])
            self.assertIn(pfx + 'files/' + rel, self.store.objects)
        row = done['one']['attempts'][0]['storeOutage']
        self.assertEqual((row['use'], len(row['windows'])), ('signal', 1))
        window = row['windows'][0]
        self.assertIsNotNone(window['endedAt'])
        self.assertGreaterEqual(window['endedAt'], window['startedAt'])
        self.assertGreaterEqual(window['operations'].get('put', 0), 3)
        self.assertEqual(window['operationsRetried'], self.store.refused)
        report = campaign.collect(self.store, 'c1', self.tmp / 'out')
        self.assertEqual((report['failures'], report['kept']), ({}, []))   # the sealed packet verifies

    def test_an_outage_that_outlasts_the_case_deadline_ends_the_controller_as_before(self):
        Runner.hook = lambda: setattr(self.store, 'down', True)
        import urllib.error
        with self.assertRaises(urllib.error.URLError):
            self.controller(up_after=None, clock=lambda: self.now).run()
        self.assertLessEqual(max(self.pauses), evidence_store.BACKOFF[1])
        self.assertEqual(sum(self.pauses), 600)   # caseDeadlineSeconds: retried until the deadline, not past it

    def test_an_answer_is_never_retried_and_a_5xx_is(self):
        pauses = []
        riding = evidence_store.Riding(FakeStore(), 10**12, sleep=pauses.append)
        with self.assertRaises(evidence_store.StoreError):
            riding.get('absent')   # 404: an answer
        self.assertEqual(pauses, [])
        flaky, errors = FakeStore(), [evidence_store.StoreError(503, 'SlowDown'), evidence_store.StoreError(500, 'InternalError')]
        original = flaky.put

        def put(key, body, content_type=None):
            if errors:
                raise errors.pop(0)
            original(key, body, content_type)
        flaky.put = put
        riding = evidence_store.Riding(flaky, 10**12, sleep=pauses.append)
        riding.put('k', b'v')
        self.assertEqual((pauses, flaky.objects), ([10, 20], {'k': b'v'}))
        self.assertEqual(riding.outage.report()['operationsRetried'], 2)

    def test_no_outage_writes_no_outage_record(self):
        done = self.controller().run()
        self.assertNotIn('storeOutage', done['one']['attempts'][0])
        self.assertNotIn(campaign.attempt_prefix('c1', 'one', 1) + 'files/' + campaign.STORE_OUTAGE, self.store.objects)


class StreamedBodies(unittest.TestCase):
    """CONTROLLER-POSTDRAIN-MEMORY (2026-12-18): the controller (6 GiB cgroup) was OOMKilled after a 24 h soak's drain.
    A packet file is uploaded from disk in blocks, and the resume seal hashes each stored object in blocks; neither
    holds a file whole."""
    PAYLOAD = b'frame\n' * 50000   # 300,000 bytes: several 8 KiB send blocks

    def opener(self, seen, body=None, cut=0):
        import hashlib

        class Answer:
            status, headers = 200, {}

            def __init__(self, data):
                self.data, self.length = data, len(data) + cut

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n=None):
                n = len(self.data) if n is None else n
                chunk, self.data = self.data[:n], self.data[n:]
                self.length -= len(chunk)
                return chunk

        def opener(req, timeout=None):
            seen.append(req)
            if req.get_method() == 'PUT':
                sent = b''.join(iter(lambda: req.data.read(8192), b''))
                seen.append(sent)
                self.assertEqual(req.get_header('X-amz-content-sha256'), hashlib.sha256(sent).hexdigest())
                return Answer(b'')
            return Answer(body)
        return opener

    def test_an_upload_is_sent_from_disk_with_the_digest_of_the_bytes_sent(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / 'viewer-frames.jsonl').write_bytes(self.PAYLOAD)
            seen = []
            store = evidence_store.Store('http://127.0.0.1:1', 'b', 'k', 's', opener=self.opener(seen))
            up = packet_seal.Uploader(store, 'p')
            self.assertEqual(up.sync(d), 1)
            request, sent = seen
            self.assertFalse(isinstance(request.data, (bytes, bytearray)))   # a reader, not the file's bytes
            self.assertEqual((sent, request.get_header('Content-length')), (self.PAYLOAD, str(len(self.PAYLOAD))))
            self.assertEqual(up.sent, {'viewer-frames.jsonl': hashlib.sha256(self.PAYLOAD).hexdigest()})

    def test_a_growing_file_is_sent_as_it_was_when_hashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'k6.log'
            path.write_bytes(b'a' * 10)
            with open(path, 'rb') as stream:
                body = packet_seal.file_body(stream)
                path.write_bytes(b'a' * 10 + b'b' * 5)   # appended after the digest
                self.assertEqual((bytes(body), len(body)), (b'a' * 10, 10))

    def test_the_resume_seal_hashes_a_stored_object_in_blocks(self):
        import hashlib
        import http.client
        seen = []
        store = evidence_store.Store('http://127.0.0.1:1', 'b', 'k', 's', opener=self.opener(seen, self.PAYLOAD))
        self.assertEqual(store.digest('big'), (hashlib.sha256(self.PAYLOAD).hexdigest(), len(self.PAYLOAD)))
        cut = evidence_store.Store('http://127.0.0.1:1', 'b', 'k', 's', opener=self.opener([], self.PAYLOAD, cut=7))
        with self.assertRaises(http.client.IncompleteRead):
            cut.digest('big')
        riding = evidence_store.Riding(FakeStore(), 10**12)
        riding.put('small', b'xyz')
        self.assertEqual(riding.digest('small'), (hashlib.sha256(b'xyz').hexdigest(), 3))


class BrokenRead(unittest.TestCase):
    """The workstation's collect reads large objects through a port-forward from the transient SeaweedFS store, which
    cuts a GET body that streams longer than about ten seconds and writes its error text into the body it started,
    followed by its buffered right bytes (COLLECT-PATH-INTEGRITY 2026-12-18, reproduced on kind with
    collect_integrity_lab.py; the 12-17 soak's PACKET_FILE_ALTERED). Bytes of a broken answer are never kept: the rest
    is asked in ranges, each kept only when it arrived whole."""
    OBJECT = bytes(range(256)) * 2 + b'tail' * 22   # 600 bytes
    ERROR = b'read chunk: context canceled\n'

    class Answer:
        """An http.client response: `cap` bytes of `body` arrive, then the stream ends short of its Content-Length.
        `garble`: the store's shape, its error text then up to 32 bytes of the right ones (its write buffer)."""
        def __init__(self, status, body, headers, cap, garble=False):
            import io
            self.status, self.length = status, len(body)
            self.headers = dict(headers, **{'Content-Length': str(len(body))})
            sent = body if cap is None or cap >= len(body) else body[:cap]
            if garble and len(sent) < len(body):
                cut = max(0, len(sent) - 32 - len(BrokenRead.ERROR))
                sent = (body[:cut] + BrokenRead.ERROR + body[cut:])[:len(sent)]
            self.stream = io.BytesIO(sent)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, amt=None):
            import http.client
            data = self.stream.read(self.length if amt is None else min(amt, self.length))
            self.length -= len(data)
            if amt is None and self.length:
                raise http.client.IncompleteRead(data, self.length)
            return data

    def setUp(self):
        patcher = patch.object(evidence_store, 'MIN_PART', 1)   # ranges as small as this 600-byte object needs
        patcher.start()
        self.addCleanup(patcher.stop)

    def store(self, failures=(), tries=None, cap=None, etag=None, ranges=True, garble=False):
        """A store serving OBJECT. `cap`: every answer's body breaks off after that many bytes, or a list, one per
        answer (None or exhausted: whole); `failures`: per request, 'reset' or 'refused' before any answer; `ranges`
        False: Range is ignored; `garble`: a broken answer carries the store's error text (the SeaweedFS shape)."""
        import hashlib
        import urllib.error
        self.asked, self.pauses = [], []
        failures, caps = list(failures), list(cap) if isinstance(cap, list) else None
        tag = etag or hashlib.md5(self.OBJECT).hexdigest()

        def opener(req, timeout=None):
            wanted = req.get_header('Range')
            self.asked.append((req.get_method(), wanted))
            kind = failures.pop(0) if failures else None
            if kind == 'reset':
                raise urllib.error.URLError(ConnectionResetError(104, 'Connection reset by peer'))
            if kind == 'refused':
                raise urllib.error.URLError(ConnectionRefusedError(111, 'Connection refused'))
            headers, body, status = {'ETag': '"%s"' % tag}, self.OBJECT, 200
            if wanted and ranges:
                start, _, end = wanted.split('=')[1].partition('-')
                start, end = int(start), int(end) if end else len(self.OBJECT) - 1
                body, status = self.OBJECT[start:end + 1], 206
                headers['Content-Range'] = 'bytes %d-%d/%d' % (start, end, len(self.OBJECT))
            limit = (caps.pop(0) if caps else None) if caps is not None else cap
            return self.Answer(status, body, headers, limit, garble)
        store = evidence_store.Store('http://127.0.0.1:1', 'b', 'k', 's', opener=opener)
        if tries is not None:   # as `campaign.py collect` sets it on the store it builds
            store.read_tries, store.sleep = tries, self.pauses.append
        return store

    def test_regression_the_store_error_text_in_a_broken_answer_is_never_kept(self):
        # main (Range continuation from the received length): the error text kept, as many bytes skipped, same length
        store = self.store(cap=[100], garble=True, tries=campaign.COLLECT_READ_TRIES)
        body = store.get('big')
        self.assertNotIn(self.ERROR, body)
        self.assertEqual(body, self.OBJECT)

    def test_after_a_break_the_object_is_asked_in_ranges_of_half_what_arrived(self):
        store = self.store(cap=100, garble=True, tries=campaign.COLLECT_READ_TRIES)
        self.assertEqual(store.get('big'), self.OBJECT)
        self.assertEqual(self.asked, [('GET', None)] + [('GET', 'bytes=%d-%d' % (n, n + 49)) for n in range(0, 600, 50)])
        self.assertEqual(self.pauses, [])   # a break is not a refused read: no back-off

    def test_a_broken_range_is_asked_again_at_half_its_size(self):
        store = self.store(cap=[100, 20], garble=True, tries=campaign.COLLECT_READ_TRIES)
        self.assertEqual(store.get('big'), self.OBJECT)
        self.assertEqual(self.asked[:4], [('GET', None), ('GET', 'bytes=0-49'), ('GET', 'bytes=0-9'), ('GET', 'bytes=10-19')])

    def test_fetch_streams_to_a_file_with_the_digest_of_what_it_kept(self):
        import hashlib
        import io
        out = io.BytesIO()
        self.assertEqual(self.store(cap=[250, 30], garble=True).fetch('big', out),
                         (hashlib.sha256(self.OBJECT).hexdigest(), len(self.OBJECT)))
        self.assertEqual(out.getvalue(), self.OBJECT)

    def test_a_reset_is_asked_again_with_the_one_back_off(self):
        store = self.store(['reset', 'reset'], tries=campaign.COLLECT_READ_TRIES)
        self.assertEqual(store.get('big'), self.OBJECT)
        self.assertEqual(self.pauses, [10, 20])

    def test_breaks_are_bounded_and_no_partial_object_is_returned(self):
        store = self.store(cap=0, tries=campaign.COLLECT_READ_TRIES)
        with self.assertRaisesRegex(evidence_store.StoreError, 'OBJECT_CUT'):
            store.get('big')
        self.assertEqual(len(self.asked), evidence_store.CONTINUATIONS + 1)

    def test_a_range_not_honoured_is_refused_and_the_etag_is_not_compared(self):
        with self.assertRaisesRegex(evidence_store.StoreError, 'RANGE_NOT_CONTINUED'):
            self.store(cap=[100], tries=5, ranges=False).get('big')
        # A chunked object's ETag need not be its MD5 (s6); the seal's sha256 in collect is the content check.
        self.assertEqual(self.store(cap=100, tries=5, etag='0' * 32).get('big'), self.OBJECT)

    def test_a_write_a_refused_connection_and_the_default_store_are_never_retried(self):
        import http.client
        import urllib.error
        store = self.store(['reset'], tries=5)
        with self.assertRaises(urllib.error.URLError):
            store.put('k', b'v')   # a write is never repeated here
        store = self.store(['refused'], tries=5)
        with self.assertRaises(urllib.error.URLError):
            store.get('k')         # no answer at all: the caller's forward restart, not a broken read
        store = self.store(cap=100)
        with self.assertRaises(http.client.IncompleteRead):
            store.get('k')         # the controller's store (Riding retries it) and every other caller: one plain try
        self.assertEqual(self.pauses, [])
        self.assertEqual(self.asked, [('GET', None)])

    def test_collect_command_reads_with_the_collect_tries(self):
        seen = {}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        manifest = Path(tmp.name) / 'campaign.json'
        manifest.write_text('{"campaign": "c1"}')
        store = evidence_store.Store('http://127.0.0.1:1', 'b', 'k', 's')
        with patch.object(campaign, 'validate', side_effect=lambda m: m), patch.object(campaign, 'store_for', return_value=store), \
                patch.object(campaign, 'collect', side_effect=lambda st, c, out, case: seen.update(tries=st.read_tries) or {'failures': {}}):
            campaign.main(['collect', str(manifest), '--out', tmp.name])
        self.assertEqual(seen, {'tries': campaign.COLLECT_READ_TRIES})


class CensusClose(Base):
    def test_census_is_non_empty_while_anything_remains_and_close_needs_an_empty_bucket(self):
        m = manifest()
        self.assertTrue(campaign.census(m, self.store, self.kube)['empty'] is False)   # the bucket itself bills
        self.store.put('c1/x', b'1')
        self.kube.namespaces['ns-c1-one-a1'] = {'labels': {'nightscout.org/run-id': 'c1-one-a1'}, 'annotations': {}}
        self.kube.namespaces['ns-other'] = {'labels': {'nightscout.org/run-id': 'c2-one-a1'}, 'annotations': {}}
        self.kube.cluster['pv'] = [{'metadata': {'name': 'pvc-1'}, 'spec': {'claimRef': {'namespace': 'ns-c1-one-a1'}}}]
        self.kube.cluster['services'] = [{'metadata': {'namespace': 'ns-c1-one-a1', 'name': 'edge'}, 'spec': {'type': 'LoadBalancer'}}]
        self.kube.cluster['volumesnapshotcontents'] = [
            {'metadata': {'name': 'run-snap', 'labels': {'nightscout.org/run-id': 'c1-one-a1'}}},
            {'metadata': {'name': 'seed-snap', 'labels': {'nightscout.org/run-id': 'c1-one-a1', 'nightscout.org/fixture': 'c1-seed'}}}]
        got = campaign.census(m, self.store, self.kube)
        self.assertEqual(got['billable']['namespaces'], ['ns-c1-one-a1'])
        self.assertEqual(got['billable']['persistentVolumes'], ['pvc-1'])
        self.assertEqual(got['billable']['loadBalancers'], ['ns-c1-one-a1/edge'])
        self.assertEqual(got['billable']['volumeSnapshotContents'], ['run-snap'])
        self.assertEqual(got['retainedByFixture'], ['seed-snap'])
        self.kube.namespaces['bench-control'] = {'labels': {}, 'annotations': {}}
        self.kube.configmaps['case-cleanup-c1-one-a1'] = '{}'   # a supervisor result left by an orphaned case
        self.kube.configmaps['case-cleanup-c2-one-a1'] = '{}'   # another campaign's
        self.assertIn('configmaps/case-cleanup-c1-one-a1', campaign.census(m, self.store, self.kube)['billable']['controlObjects'])
        with self.assertRaisesRegex(campaign.Refused, 'BUCKET_NOT_EMPTY'):
            campaign.close(m, self.store, self.kube)
        self.assertTrue(self.store.exists)
        del self.store.objects['c1/x']
        self.kube.namespaces.pop('ns-c1-one-a1')
        self.kube.cluster.update(pv=[], services=[], volumesnapshotcontents=[])
        got = campaign.close(m, self.store, self.kube)
        self.assertEqual((got['empty'], self.store.exists), (True, False))
        self.assertEqual(sorted(self.kube.configmaps), ['case-cleanup-c2-one-a1'])

    def test_doctl_rows_are_read_only_lists(self):
        seen = []

        def doctl(argv):
            seen.append(argv)
            return json.dumps({'node-pool': [{'name': 'bench-1k'}, {'name': 'default'}],
                               'volume': [{'name': 'pvc-9', 'droplet_ids': []}, {'name': 'pvc-8', 'droplet_ids': [1]}],
                               'load-balancer': []}[argv[1] if argv[0] == 'compute' else 'node-pool'])
        self.store.exists = False
        got = campaign.census(manifest(nodePools=['bench-1k']), self.store, self.kube, doctl, 'bench')
        self.assertEqual(got['billable'], {'nodePools': ['bench-1k'], 'unattachedVolumes': ['pvc-9']})
        self.assertTrue(all(a[-3] == 'list' or a[2] == 'list' or 'list' in a for a in seen))


class Catalog(Base):
    def test_a_workstation_fixture_restores_from_bench_control_objects(self):
        import fixture_catalog
        import fixture_copy
        key = fixture_catalog.key(tenants=1000, postgres_major=16, transport='writer-driven')
        catalog = fixture_catalog.Catalog(self.tmp / 'ws/catalog.json')
        directory = catalog.reserve(key, 'kubernetes')
        directory.mkdir(mode=0o700)
        parts = fixture_copy.PARTS
        (directory / fixture_copy.MANIFEST).write_text(json.dumps({'version': 1, 'fixtureId': 'seed-run', 'driver': 'dobs.csi',
            'handles': dict.fromkeys(parts, 'h'), 'sizes': dict.fromkeys(parts, '1Gi'), 'seedContents': dict.fromkeys(parts, 'c'),
            'storageClass': 's', 'snapshotClass': 'v'}))
        (directory / fixture_copy.SECRETS).write_text(json.dumps([{'name': 'ns-ca', 'type': 'Opaque', 'data': {'k': 'dg=='}}]))
        for f in (fixture_copy.MANIFEST, fixture_copy.SECRETS):
            (directory / f).chmod(0o600)
        catalog.register(key, 'kubernetes', {'fixtureId': 'seed-run', 'volumeSnapshotContents': {}, 'providerSnapshots': {}, 'seedCase': 'x'})
        applied = []
        campaign.catalog_import(fixture_catalog.digest(key), self.tmp / 'ws/catalog.json',
                                lambda argv, data=None: applied.append(json.loads(data)) or '')
        cm, secret = applied
        self.assertNotIn('dg==', json.dumps(cm))   # credentials only in the Secret
        self.assertNotIn('directory', cm['data']['record.json'])

        def call(argv, data=None):
            if 'configmap' in argv:
                return json.dumps({'items': [cm]})
            return json.dumps(secret)
        path = campaign.sync_catalog(call, self.tmp / 'pod/catalog')
        hit = fixture_catalog.Catalog(path).lookup(key, 'kubernetes')
        self.assertEqual(hit['status'], 'ready')
        self.assertEqual(fixture_copy.selection('restore', hit['directory'])['storageClass'], 's')
        self.assertEqual(json.loads((Path(hit['directory']) / fixture_copy.SECRETS).read_text())[0]['name'], 'ns-ca')
        cm['data']['key.json'] = json.dumps(dict(key, tenants=2000))   # control: a key that does not match its name
        with self.assertRaisesRegex(campaign.Refused, 'DIGEST_MISMATCH'):
            campaign.sync_catalog(call, self.tmp / 'pod/catalog')


class StandardPhases(Base):
    def test_the_supervisor_can_delete_the_trust_binding_of_a_held_case(self):
        settings = {'template': '/template', 'core': '/core', 'binding': '/binding',
                    'images': {'app': {'reference': 'app'}, 'postgres': {'reference': 'pg'}}, 'profile': {'workload': {'pointId': 'one'}}}
        runner = campaign.StandardRunner(manifest(standard=settings), self.kube)
        self.assertEqual(runner.cluster_scoped('c1-one-a1'), ('clusterrolebinding/ns-synth-c1-one-a1-vault-tokenreview',))

    def test_standalone_native_observation_preserves_the_launcher_outcome(self):
        import standard_case
        import time
        settings = {'template': '/template', 'core': '/core', 'binding': '/binding',
                    'images': {'app': {'reference': 'app'}, 'postgres': {'reference': 'pg'}},
                    'profile': {'workload': {'pointId': 'one'}}}
        runner = campaign.StandardRunner(manifest(standard=settings), self.kube)
        for verdict, code, expected in [('OBSERVED', 0, 'OBSERVED'), ('OBSERVED', 1, 'UNMEASURED'),
                                        ('FAIL', 1, 'FAIL'), ('PASS', 1, 'UNMEASURED')]:
            with self.subTest(verdict=verdict, code=code):
                directory = self.tmp / (verdict + str(code))
                def launch(path, remaining):
                    packet = path / 'runtime/packet/experiment'
                    packet.mkdir(parents=True)
                    (packet / 'result.json').write_bytes(campaign.jdump({'verdict': verdict}))
                    return subprocess.CompletedProcess([], code)
                with patch.object(standard_case, 'prepare', return_value={}), \
                     patch.object(runner, 'launch_observed', side_effect=launch):
                    result = runner.run({'name': 'one'}, directory.name, 'ns-one', directory, time.time() + 60)
                self.assertEqual(result['verdict'], expected)
                self.assertEqual(result['state'], 'UNMEASURED' if expected == 'UNMEASURED' else 'scored')

    def test_one_restored_case_launch_keeps_both_point_results(self):
        import time
        import standard_case
        first = {'workload': {'pointId': 'half'}}
        second = {'workload': {'pointId': 'full'}}
        settings = {'template': '/template', 'core': '/core', 'binding': '/binding',
                    'images': {'app': {'reference': 'app'}, 'postgres': {'reference': 'pg'}},
                    'profile': first, 'fixture': {'action': 'reuse'}}
        runner = campaign.StandardRunner(manifest(standard=settings), self.kube)
        case = {'name': 'ladder', 'options': {'nextPoints': [second]}}

        def prepared(action, template, binding, profile, output, **options):
            self.assertEqual(json.loads(profile.read_bytes()), first)
            self.assertEqual(options['controller_job'], (campaign.CONTROL_NS, campaign.controller_name(runner.m)))
            self.assertEqual([json.loads(p.read_bytes()) for p in options['next_points']], [second])
            self.assertEqual(action, 'reuse')
            output.mkdir()
            return {}

        points = [{'pointId': 'half', 'stageVerdict': 'PASS'}, {'pointId': 'full', 'stageVerdict': 'FAIL'}]
        for name, verdict, completed, exit_code, expected in (
                ('complete', 'FAIL', points, 0, 'FAIL'),
                ('observed', 'OBSERVED', [dict(p, stageVerdict='OBSERVED') for p in points], 0, 'OBSERVED'),
                ('interrupted', 'OBSERVED', points[:1], 1, 'UNMEASURED'),
                ('incomplete', 'PASS', points[:1], 0, 'UNMEASURED'),
                ('crashed', 'PASS', points, 1, 'UNMEASURED')):
            with self.subTest(name=name):
                directory = self.tmp / name

                def run_case(case_directory, remaining):
                    # The launch and its in-controller observer (StandardRunner.launch_observed).
                    self.assertEqual(case_directory, directory)
                    (directory / 'result.json').write_bytes(campaign.jdump({'stageVerdict': verdict, 'points': completed}))
                    return subprocess.CompletedProcess(['experiment.py', 'launch'], exit_code)

                with patch.object(campaign, 'sync_catalog', return_value=self.tmp / 'catalog'), \
                     patch.object(standard_case, 'keyed', side_effect=prepared) as prepare, \
                     patch.object(runner, 'launch_observed', side_effect=run_case) as launch:
                    result = runner.run(case, name, 'ns-' + name, directory, time.time() + 60)
                self.assertEqual(result['verdict'], expected)
                self.assertEqual(result['state'], 'scored' if expected in ('FAIL', 'OBSERVED') else 'UNMEASURED')
                self.assertEqual(result['points'], completed)
                prepare.assert_called_once()
                launch.assert_called_once()


    @unittest.skipUnless(shutil.which('tini') or shutil.which('docker-init'), 'needs the controller init (tini)')
    def test_cancelled_attach_with_grandchild_leaves_no_process_group(self):
        # Outside a PID namespace, -s gives tini the same orphan-reaping duty it has as Pod PID 1.
        init = shutil.which('tini') or shutil.which('docker-init')
        child = """import subprocess, sys
from pathlib import Path
grandchild = subprocess.Popen(['sleep', '30'])
Path(sys.argv[1]).write_text(str(grandchild.pid))
grandchild.wait()
"""
        lifecycle = """import json, os, subprocess, sys
from controller_attach import run
try:
    run([sys.executable, '-c', sys.argv[1], sys.argv[2]], os.environ, 1, lambda row: print(json.dumps(row)))
except subprocess.TimeoutExpired:
    pass
else:
    raise AssertionError('attach should time out')
"""
        pid_file = self.tmp / 'grandchild'
        output = subprocess.check_output([init, '-s', '--', sys.executable, '-B', '-c', lifecycle, child, str(pid_file)],
                                         cwd=Path(__file__).parent, timeout=12)
        self.assertTrue(json.loads(output)['absent'])
        self.assertFalse((Path('/proc') / pid_file.read_text()).exists())


    def test_standard_pod_is_bounded_by_the_two_actors_real_allocation(self):
        run = {'driver': {'resources': {'millicpus': 1000, 'memoryBytes': 1024**3}},
               'observer': {'resources': {'millicpus': 200, 'memoryBytes': 256 * 1024**2}}}
        (self.tmp / 'native-run-template.json').write_bytes(campaign.jdump(run))
        m = manifest(runner='standard', standard={'template': str(self.tmp)})
        container = campaign.render(m)['items'][-1]['spec']['template']['spec']['containers'][0]
        budget = {'cpu': '1200m', 'memory': str(1280 * 1024**2)}
        self.assertEqual(container['resources'], {'requests': budget, 'limits': budget})
        self.assertIn({'name': 'NS_CAMPAIGN_ATTACH_SCOPE', 'value': 'pod'}, container['env'])
        self.assertEqual(container['command'][:3], ['/usr/bin/tini', '--', 'python3'])
        prepare_only = dict(m, standard=dict(m['standard'], prepareOnly=True))
        prepared_job = campaign.render(prepare_only)['items'][-1]
        self.assertEqual(prepared_job['spec']['template']['spec']['containers'][0]['command'][0], 'python3')
        m['controllerResources'] = {'limits': {'cpu': '600m', 'memory': '1Gi'}}
        self.assertEqual(campaign.controller_resources(m)['limits'], m['controllerResources']['limits'])
        m['controllerResources'] = {'limits': {'cpu': '2'}}
        with self.assertRaisesRegex(campaign.Refused, 'CONTROLLER_LIMIT_MISMATCH_CPU'):
            campaign.render(m)


class Rescore(Base):
    def test_a_fetched_packet_rescores_offline_like_the_original(self):
        import capacity_results
        from test_capacity_results import CapacityPublication
        source = CapacityPublication('test_roundtrip_after_source_removal_and_corruption_control')
        source.setUp()
        self.addCleanup(source.doCleanups)
        case = source.load.parent.parent / 'case'
        root = case / 'runtime/packet/experiment/capacity-results'
        roots = [root, *(case / 'runtime/points' / point / 'packet/experiment/capacity-results'
                         for point in ('half', 'full'))]
        for target in roots:
            capacity_results.publish(source.load, target)
        expected = capacity_results.rescore(root)
        pfx = campaign.attempt_prefix('c1', 'one', 1)
        packet_seal.Uploader(self.store, pfx).seal(case, 'scored')
        self.store.put(campaign.case_prefix('c1', 'one') + 'status.json', b'{"state": "scored", "attempts": [{"attempt": 1}]}')
        campaign.collect(self.store, 'c1', self.tmp / 'out')
        got = campaign.rescore(self.tmp / 'out')
        self.assertEqual(got, {'one/attempt-1/files/' + str(target.relative_to(case)): expected for target in roots})


@unittest.skipUnless(os.environ.get('EVIDENCE_STORE_TEST_ENDPOINT'), 'set EVIDENCE_STORE_TEST_ENDPOINT (+_ACCESS_KEY/_SECRET_KEY) to a local S3-compatible store')
class LiveStore(unittest.TestCase):
    def store(self, bucket, secret=None):
        e = os.environ
        return evidence_store.Store(e['EVIDENCE_STORE_TEST_ENDPOINT'], bucket, e['EVIDENCE_STORE_TEST_ACCESS_KEY'],
                                    secret or e['EVIDENCE_STORE_TEST_SECRET_KEY'], addressing='path')

    def test_objects_listing_pages_and_a_bad_signature(self):
        s = self.store('lane9-live-%d' % os.getpid())
        s.create_bucket()
        try:
            for i in range(1003):   # one more page than the 1,000-key default
                s.put('c/%04d' % i, b'x')
            self.assertEqual(len(s.list('c/')), 1003)
            s.put('c/a b+c.json', b'{"x": 1}')
            self.assertEqual(s.get('c/a b+c.json'), b'{"x": 1}')
            with self.assertRaises(evidence_store.StoreError) as bad:
                self.store(s.bucket, secret='wrong').list('c/')
            self.assertEqual(bad.exception.status, 403)
            with self.assertRaises(evidence_store.StoreError) as missing:
                s.get('c/absent')
            self.assertEqual(missing.exception.status, 404)
        finally:
            for o in s.list(''):
                s.delete(o['key'])
            s.delete_bucket()
        self.assertFalse(s.bucket_exists())


if __name__ == '__main__':
    unittest.main()
