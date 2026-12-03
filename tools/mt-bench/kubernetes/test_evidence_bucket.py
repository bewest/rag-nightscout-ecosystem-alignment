"""Evidence to an external bucket (evidence_bucket.py): the case names a bucket instead of the in-cluster store. The
runner creates no store namespace, no store pod and no port-forward; the controller reads the bucket-scoped key from
the Secret only it mounts; the workstation collects from the bucket; close and census touch only the campaign's prefix
and never create or delete the operator's bucket. The in-cluster store stays the default and its runs are unchanged.
No cluster and no network: fakes stand in for kubectl and the store (the kind case is in the lane handoff)."""
import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import campaign
import case_file
import evidence_bucket
import evidence_store
import paid_launcher
import prepaid
import rehearse
from test_campaign import FakeKube, FakeStore, manifest as campaign_manifest
from test_case_file import case
from test_paid_launcher import A2, CTRL4, NEEDS, in_lane, labelled
from test_prepaid import Fake

SPACES = {'endpoint': 'https://sfo3.digitaloceanspaces.com', 'bucket': 'ns-evidence', 'region': 'sfo3', 'addressing': 'virtual'}
LOCAL = {'endpoint': 'http://172.18.0.1:19000', 'bucket': 'ns-evidence', 'region': 'us-east-1', 'addressing': 'path'}
KEYS = {'NS_EVIDENCE_ACCESS_KEY': 'bucket-scoped-id', 'NS_EVIDENCE_SECRET_KEY': 'bucket-scoped-secret'}


def external_case(tmp, kind='kind', spec=None):
    c = case(tmp, kind=kind)
    spec = copy.deepcopy(spec or (LOCAL if kind == 'kind' else SPACES))
    if kind == 'kind':
        c['target'] = {'kind': 'kind', 'pullSecretSource': {'namespace': 'default', 'name': 'reg'}}
    elif kind == 'prepaid':
        del c['target']['storeNamespace']
        del c['target']['placement']['store']
    else:
        del c['launch']['storeCapacityGiB']
    c['store'] = {'external': spec}
    return c


class CaseFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_the_manifest_names_the_external_bucket_and_no_store_volume(self):
        for kind in ('kind', 'prepaid', 'paid'):
            c = external_case(self.tmp.name, kind)
            m = case_file.build_manifest(c, check_git=False)
            spec = LOCAL if kind == 'kind' else SPACES
            self.assertEqual(m['store'], dict(spec, external=True), kind)
            campaign.validate(campaign_manifest(store=m['store']))   # the controller accepts the store block

    def test_red_campaign_refuses_an_external_store_without_its_signing_region(self):
        store = dict(LOCAL, external=True)
        del store['region']
        with self.assertRaisesRegex(campaign.Refused, 'STORE_EXTERNAL'):
            campaign.validate(campaign_manifest(store=store))

    def test_the_default_is_still_the_in_cluster_store(self):
        c = case(self.tmp.name, kind='prepaid')
        c['store'] = {'capacityGiB': 32}
        m = case_file.build_manifest(c, check_git=False)
        self.assertEqual(m['store'], {'bucket': 'b1', 'endpoint': 'http://s3.b1-store.svc:8333', 'capacityBytes': 32 * 2**30})
        self.assertIsNone(evidence_bucket.of_case(c))
        self.assertFalse(evidence_bucket.is_external(m))

    def test_red_refusals(self):
        def refused(code, change, kind='kind'):
            c = external_case(self.tmp.name, kind)
            change(c)
            with self.assertRaisesRegex(case_file.CaseError, code):
                case_file.validate(c)
        refused('CASE_EXTERNAL_STORE_NEEDS_HTTPS', lambda c: c['store']['external'].update(endpoint='http://10.0.0.5:9000'), 'prepaid')
        refused('CASE_EXTERNAL_STORE_NEEDS_HTTPS', lambda c: c['store']['external'].update(endpoint='http://10.0.0.5:9000'), 'paid')
        refused('CASE_EXTERNAL_STORE_HTTP_NOT_LOCAL', lambda c: c['store']['external'].update(endpoint='http://example.com:9000'))
        refused('CASE_EXTERNAL_STORE_HTTP_NOT_LOCAL', lambda c: c['store']['external'].update(endpoint='http://8.8.8.8:9000'))
        refused('CASE_EXTERNAL_STORE_ENDPOINT', lambda c: c['store']['external'].update(endpoint='https://id:secret@host'), 'prepaid')
        refused('CASE_EXTERNAL_STORE_FIELDS', lambda c: c['store']['external'].update(accessKey='x'))
        refused('CASE_EXTERNAL_STORE_BUCKET', lambda c: c['store']['external'].update(bucket='Not_A_Bucket'))
        refused('CASE_EXTERNAL_STORE_ADDRESSING', lambda c: c['store']['external'].update(addressing='dns'))
        refused('CASE_EXTERNAL_STORE_HAS_NO_CAPACITY', lambda c: c['store'].update(capacityGiB=32))
        refused('CASE_EXTERNAL_STORE_HAS_NO_STORE_NAMESPACE', lambda c: c['target'].update(storeNamespace='b1-store'))
        refused('CASE_PREPAID_PLACEMENT', lambda c: c['target']['placement'].update(store='small'), 'prepaid')
        refused('CASE_LAUNCH_FIELDS', lambda c: c['launch'].update(storeCapacityGiB=64), 'paid')
        refused('CASE_STORE_FIELDS', lambda c: c['store'].update(bucket='x'))


class Controller(unittest.TestCase):
    """The controller Job is the only object that mounts the key, and only through the campaign's Secret."""

    def test_the_controller_reads_the_key_from_its_secret_and_writes_to_the_external_endpoint(self):
        m = campaign_manifest(store=dict(SPACES, external=True))
        items = campaign.render(m)['items']
        self.assertNotIn('Secret', [i['kind'] for i in items])
        job = items[-1]
        env = {e['name']: e for e in job['spec']['template']['spec']['containers'][0]['env']}
        self.assertEqual(env['NS_EVIDENCE_ENDPOINT']['value'], SPACES['endpoint'])
        self.assertEqual(env['NS_EVIDENCE_BUCKET']['value'], 'ns-evidence')
        self.assertEqual((env['NS_EVIDENCE_REGION']['value'], env['NS_EVIDENCE_ADDRESSING']['value']), ('sfo3', 'virtual'))
        for key in evidence_bucket.KEY_ENV:
            self.assertEqual(env[key]['valueFrom'], {'secretKeyRef': {'name': 'campaign-store-c1', 'key': key}})
        # No other rendered object names the Secret.
        text = json.dumps([i for i in items if i is not job])
        self.assertNotIn('campaign-store-c1', text)
        self.assertNotIn('bucket-scoped', json.dumps(items))

    def test_apply_puts_the_key_in_the_controllers_secret_and_never_creates_the_bucket(self):
        m = campaign_manifest(store=dict(LOCAL, external=True))
        store, kube = FakeStore('ns-evidence'), FakeKube()
        applied = []
        call = lambda argv, data=None, check=True: applied.append(data) or kube(argv, data, check)
        with self.assertRaisesRegex(campaign.Refused, 'EXTERNAL_BUCKET_IS_NOT_CREATED'):
            campaign.apply(m, call, env=KEYS, create_bucket=True, store=store)
        store.exists = False
        with self.assertRaisesRegex(campaign.Refused, 'BUCKET_ABSENT'):   # the operator's bucket must exist
            campaign.apply(m, call, env=KEYS, store=store)
        store.exists = True
        store.put('other/cases/x/status.json', b'{}')   # another campaign's evidence in the shared bucket
        campaign.apply(m, call, env=KEYS, store=store)
        self.assertIn('c1/campaign.json', store.objects)
        secret = next(json.loads(d) for d in applied if d and json.loads(d).get('kind') == 'Secret')
        self.assertEqual(secret['metadata']['name'], 'campaign-store-c1')
        self.assertEqual(set(secret['data']), set(evidence_bucket.KEY_ENV))


class CloseCensus(unittest.TestCase):
    """A shared external bucket: close and census answer for `<campaign>/` only and never delete the bucket."""

    def test_close_needs_an_empty_prefix_leaves_other_campaigns_and_keeps_the_bucket(self):
        m = campaign_manifest(store=dict(LOCAL, external=True))
        store, kube = FakeStore('ns-evidence'), FakeKube()
        store.put('other/cases/x/status.json', b'{}')
        self.assertTrue(campaign.census(m, store, kube)['empty'])   # the operator's bucket does not bill to the campaign
        store.put('c1/cases/one/status.json', b'{}')
        got = campaign.census(m, store, kube)
        self.assertEqual(got['billable']['bucket'], [{'bucket': 'ns-evidence', 'objects': 1, 'bytes': 2, 'prefix': 'c1/'}])
        with self.assertRaisesRegex(campaign.Refused, 'BUCKET_NOT_EMPTY:1:c1/cases/one/status.json'):
            campaign.close(m, store, kube)
        store.delete('c1/cases/one/status.json')
        got = campaign.close(m, store, kube)
        self.assertTrue(got['empty'])
        self.assertTrue(store.exists)
        self.assertEqual(list(store.objects), ['other/cases/x/status.json'])

    def test_red_the_in_cluster_store_still_deletes_its_own_bucket(self):
        m = campaign_manifest()
        store, kube = FakeStore(), FakeKube()
        campaign.close(m, store, kube)
        self.assertFalse(store.exists)

    def test_the_workstation_reaches_the_bucket_directly_over_https(self):
        m = campaign_manifest(store=dict(SPACES, external=True))
        env = evidence_bucket.workstation_env(m['store'], KEYS)
        seen = []

        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"></ListBucketResult>'
        with patch.dict(os.environ, env, clear=False):
            store = campaign.store_for(m)
        store.opener = lambda req, timeout: seen.append(req.full_url) or Response()
        campaign.statuses(store, 'c1')
        self.assertEqual(seen, ['https://ns-evidence.sfo3.digitaloceanspaces.com/?list-type=2&prefix=c1%2Fcases%2F'])
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_STORE_KEY_ABSENT:NS_EVIDENCE_SECRET_KEY'):
            evidence_bucket.workstation_env(m['store'], {'NS_EVIDENCE_ACCESS_KEY': 'x'})


class PrepaidRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / 'out'
        self.out.mkdir()

    def go(self, kind, context):
        c = external_case(self.tmp.name, kind)
        (self.out / 'campaign.json').write_text(json.dumps(case_file.build_manifest(c, check_git=False)))
        fake = Fake()
        env = evidence_bucket.workstation_env(evidence_bucket.manifest_store(c['store']['external']), KEYS)
        report = {'verdict': 'NOT-APPLICABLE'} if kind == 'kind' else {'verdict': 'REPORTED'}
        record = prepaid.run(c, self.out, context, fake, report, store_env=env, sleep=lambda s: None)
        return c, fake, record

    def test_no_store_namespace_no_store_and_no_bucket_creation(self):
        for kind, context in (('kind', 'kind-evb'), ('prepaid', 'do-x')):
            c, fake, record = self.go(kind, context)
            self.assertEqual(record['steps'], ['pull secret', 'apply controller', 'wait for seal', 'collect', 'close', 'retire'])
            self.assertTrue(record['absence']['verified'])
            self.assertEqual([x for x in fake.calls if 'namespace' in x and 'bench-control' not in x and 'ns-synth-' not in x], [])
            self.assertFalse(any('s3conf' in x or 'deployment/s3' in x for x in fake.calls))
            apply, = [x for x in fake.calls if x.startswith('apply ') and 'campaign.json' not in x and '--context' in x]
            self.assertNotIn('--create-bucket', apply)
            self.assertEqual([x for x in fake.calls if x.startswith('delete namespace')], ['delete namespace ns-synth-b1-ladder-a1 --ignore-not-found --wait=true --timeout=170s'])
            self.assertEqual(prepaid.store_resources(c), [])
            shutil.rmtree(self.out)
            self.out.mkdir()

    def test_red_the_in_cluster_store_still_gets_its_namespace_store_and_bucket(self):
        c = case(self.tmp.name, kind='kind')
        c['target'] = {'kind': 'kind', 'storeNamespace': 'b1-store', 'pullSecretSource': {'namespace': 'default', 'name': 'reg'}}
        (self.out / 'campaign.json').write_text(json.dumps(case_file.build_manifest(c, check_git=False)))
        fake = Fake()
        record = prepaid.run(c, self.out, 'kind-evb', fake, {'verdict': 'NOT-APPLICABLE'}, store_env=KEYS, sleep=lambda s: None)
        self.assertEqual(record['steps'][:2], ['store namespace', 'store'])
        self.assertIn('create namespace b1-store', fake.calls)
        self.assertTrue(any('--create-bucket' in x for x in fake.calls))

    def test_rehearse_opens_no_forward_and_keeps_the_key_out_of_the_output(self):
        c = external_case(self.tmp.name, 'kind')
        seen = []
        with patch.object(prepaid, 'run', side_effect=lambda case, out, ctx, sh, report, store_env, forward, resume=False:
                          seen.append((sh, store_env, forward, resume)) or {}), patch.dict(os.environ, KEYS):
            rehearse.run_prepaid(c, self.out, 'kind-evb')
            rehearse.run_prepaid(c, self.out, 'kind-evb', resume=True)
        for sh, env, forward, _ in seen:
            self.assertIs(sh, rehearse.shell)
            self.assertIsNone(forward)
            self.assertEqual(env['NS_EVIDENCE_ENDPOINT'], LOCAL['endpoint'])
            self.assertEqual(env['NS_EVIDENCE_ACCESS_KEY'], 'bucket-scoped-id')
        self.assertEqual([s[3] for s in seen], [False, True])
        self.assertEqual(list(self.out.iterdir()), [])   # no store-env.private.json, no forward.log / forward.pid.json
        with patch.dict(os.environ, {k: '' for k in KEYS}), self.assertRaisesRegex(case_file.CaseError, 'RUN_EXTERNAL_STORE_KEY_ABSENT'):
            rehearse.run_prepaid(c, self.out, 'kind-evb')


@unittest.skipUnless(all(p.is_file() for p in NEEDS), 'the 10k base manifest and builder receipt are not on this machine')
class PaidLauncher(unittest.TestCase):
    """The paid launcher in external mode: admission names the bucket and no store namespace; the lane's scripts create
    no store, open no tunnel, read the bucket with the launcher's own key, and copy nothing before the pools retire."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        doc = json.loads(A2.read_text())
        del doc['launch']['storeCapacityGiB']
        doc['store'] = {'external': SPACES}
        cls.case_path = cls.tmp / 'external.json'
        cls.case_path.write_text(json.dumps(doc))
        cls.lane = cls.tmp / 'lane'
        cls.report = paid_launcher.dry(cls.case_path, cls.lane, CTRL4, labels=labelled(case_file.load(A2)))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_admission_names_the_bucket_and_no_store_namespace(self):
        self.assertEqual(self.report['verdict'], 'ACCEPT')
        adm = json.loads((self.lane / 'admission.json').read_text())
        self.assertEqual((adm['storeNamespace'], adm['storeEndpoint'], adm['storeBucket'], adm['storeCapacityGiB']),
                         (None, SPACES['endpoint'], 'ns-evidence', None))
        self.assertEqual(adm['storeExternal'], {'region': 'sfo3', 'addressing': 'virtual'})
        self.assertNotIn('bucket-scoped', json.dumps(adm))

    def test_red_the_in_cluster_admission_is_unchanged(self):
        lane = self.tmp / 'in-cluster'
        paid_launcher.dry(A2, lane, CTRL4, labels=labelled(case_file.load(A2)))
        adm = json.loads((lane / 'admission.json').read_text())
        self.assertEqual((adm['storeNamespace'], adm['storeCapacityGiB'], adm['storeExternal']), ('b10nov26-store', 64, None))

    def test_the_lane_creates_no_store_opens_no_tunnel_and_reads_the_bucket_directly(self):
        code = '''
import launch_case, run, evidence_bucket
calls = []
launch_case.pull_secret = lambda ns: calls.append('pull-secret ' + ns)
launch_case.apply_object = lambda obj, create=True: calls.append('apply ' + obj['kind'])
launch_case.namespace = lambda name, labels: calls.append('namespace ' + name)
(launch_case.D / 'armed.json').write_text('{}')
launch_case.store()
tunnel = run.port_forward()
store = run.evidence_store()
print(json.dumps({'external': launch_case.external(), 'resources': launch_case.store_resources(), 'calls': calls,
                  'direct': isinstance(tunnel, evidence_bucket.Direct), 'ready': run.port_ready(),
                  'store': store.describe(), 'region': store.region, 'env': launch_case.store_env()['NS_EVIDENCE_ENDPOINT']}))
'''
        done = in_lane(self.lane, code, check=False)
        self.assertNotEqual(done.returncode, 0)   # without the key in the environment the launcher refuses
        self.assertIn('EXTERNAL_STORE_KEY_ABSENT', done.stderr)
        env = dict(os.environ, **KEYS)
        import subprocess
        done = subprocess.run(['/usr/bin/python3', '-B', '-c', 'import sys, json; sys.path.insert(0, %r)\n%s' % (str(self.lane), code)],
                              capture_output=True, text=True, timeout=120, cwd=str(self.lane), env=env)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        got = json.loads(done.stdout)
        self.assertEqual(got['calls'], ['pull-secret bench-control'])
        self.assertEqual((got['external'], got['resources'], got['direct'], got['ready']), (True, [], True, True))
        self.assertEqual(got['store'], {'endpoint': SPACES['endpoint'], 'bucket': 'ns-evidence', 'addressing': 'virtual'})
        self.assertEqual((got['region'], got['env']), ('sfo3', SPACES['endpoint']))
        (self.lane / 'armed.json').unlink()

    def test_nothing_is_rescued_before_retirement_and_close_skips_the_store_namespace(self):
        code = '''
import run, close_resources, fleet
run.port_forward = lambda: (_ for _ in ()).throw(AssertionError('no tunnel in external mode'))
run.rescue_before_retire('out', None)
print(json.dumps({'rescue': fleet.read('evidence-rescue.json')['result'], 'lost': (fleet.D / 'evidence-lost.json').exists()}))
'''
        got = json.loads(in_lane(self.lane, code).stdout)
        self.assertEqual(got, {'rescue': 'not-needed', 'lost': False})


if __name__ == '__main__':
    unittest.main()
