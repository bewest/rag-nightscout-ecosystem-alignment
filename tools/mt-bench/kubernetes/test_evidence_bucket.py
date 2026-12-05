"""Evidence to the campaign's own external bucket (evidence_bucket.py; ruling 2026-12-04, per-campaign buckets).

The workstation creates the bucket and a key limited to it at apply (an existing bucket or key is refused), the key goes
only into the controller's Secret, the workstation collects with its own account-level key, and close revokes the key
and deletes the bucket; census and absence report either while it exists. The runner creates no store namespace, no
store pod and no port-forward. The in-cluster store stays the default and its runs are unchanged. No cluster and no
network: fakes stand in for kubectl, the store and the key provider (the kind case is in the lane handoff)."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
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

SPACES = {'provider': 'spaces', 'endpoint': 'https://sfo3.digitaloceanspaces.com', 'region': 'sfo3', 'addressing': 'virtual',
          'bucketPrefix': 'nsev'}
LOCAL = {'provider': 'minio', 'endpoint': 'http://172.18.0.1:19000', 'region': 'us-east-1', 'addressing': 'path',
         'bucketPrefix': 'nsev'}
ADMIN = {'NS_EVIDENCE_ADMIN_ACCESS_KEY': 'account-id', 'NS_EVIDENCE_ADMIN_SECRET_KEY': 'account-secret',
         'NS_EVIDENCE_MC': 'mc --config-dir /cfg', 'NS_EVIDENCE_MC_ALIAS': 'evbroot'}
CAMPAIGN_KEY = {'NS_EVIDENCE_ACCESS_KEY': 'campaign-key-id', 'NS_EVIDENCE_SECRET_KEY': 'campaign-key-secret'}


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


class FakeKeys:
    def __init__(self):
        self.keys, self.calls = {}, []

    def create(self, bucket):
        self.calls.append('create ' + bucket)
        self.keys[bucket] = dict(CAMPAIGN_KEY)
        return dict(CAMPAIGN_KEY)

    def exists(self, bucket):
        return bucket in self.keys

    def revoke(self, bucket):
        self.calls.append('revoke ' + bucket)
        self.keys.pop(bucket, None)


def external_manifest(**extra):
    return campaign_manifest(store=dict(evidence_bucket.manifest_store(LOCAL, 'c1')), **extra)


class CaseFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_the_manifest_names_the_campaigns_own_bucket_and_no_store_volume(self):
        for kind in ('kind', 'prepaid', 'paid'):
            c = external_case(self.tmp.name, kind)
            m = case_file.build_manifest(c, check_git=False)
            spec = LOCAL if kind == 'kind' else SPACES
            want = {k: v for k, v in spec.items() if k != 'bucketPrefix'}
            self.assertEqual(m['store'], dict(want, bucket='nsev-b1', external=True), kind)
            campaign.validate(campaign_manifest(store=m['store']))   # the controller accepts the store block

    def test_the_default_is_still_the_in_cluster_store(self):
        c = case(self.tmp.name, kind='prepaid')
        c['store'] = {'capacityGiB': 32}
        m = case_file.build_manifest(c, check_git=False)
        self.assertEqual(m['store'], {'bucket': 'b1', 'endpoint': 'http://s3.b1-store.svc:8333', 'capacityBytes': 32 * 2**30})
        self.assertFalse(evidence_bucket.is_external(m))

    def test_red_refusals(self):
        def refused(code, change, kind='kind'):
            c = external_case(self.tmp.name, kind)
            change(c)
            with self.assertRaisesRegex(case_file.CaseError, code):
                case_file.validate(c)
        ext = lambda **kw: (lambda c: c['store']['external'].update(**kw))
        refused('CASE_EXTERNAL_STORE_NEEDS_HTTPS', ext(endpoint='http://10.0.0.5:9000'), 'prepaid')
        refused('CASE_EXTERNAL_STORE_MINIO_ONLY_ON_KIND', ext(provider='minio'), 'paid')
        refused('CASE_EXTERNAL_STORE_HTTP_NOT_LOCAL', ext(endpoint='http://example.com:9000'))
        refused('CASE_EXTERNAL_STORE_ENDPOINT', ext(endpoint='https://id:secret@host'), 'prepaid')
        refused('CASE_EXTERNAL_STORE_FIELDS', ext(bucket='a-shared-bucket'))   # no named (shared) bucket: it is derived
        refused('CASE_EXTERNAL_STORE_FIELDS', ext(accessKey='x'))
        refused('CASE_EXTERNAL_STORE_BUCKET_PREFIX', ext(bucketPrefix='Not_A_Prefix'))
        refused('CASE_EXTERNAL_STORE_PROVIDER', ext(provider='s3'))
        refused('CASE_EXTERNAL_STORE_HAS_NO_CAPACITY', lambda c: c['store'].update(capacityGiB=32))
        refused('CASE_EXTERNAL_STORE_HAS_NO_STORE_NAMESPACE', lambda c: c['target'].update(storeNamespace='b1-store'))
        refused('CASE_PREPAID_PLACEMENT', lambda c: c['target']['placement'].update(store='small'), 'prepaid')
        refused('CASE_LAUNCH_FIELDS', lambda c: c['launch'].update(storeCapacityGiB=64), 'paid')

    def test_red_campaign_refuses_an_external_store_without_its_provider(self):
        store = dict(evidence_bucket.manifest_store(LOCAL, 'c1'))
        del store['provider']
        with self.assertRaisesRegex(campaign.Refused, 'STORE_EXTERNAL'):
            campaign.validate(campaign_manifest(store=store))


class Lifecycle(unittest.TestCase):
    """provision / remove / remaining over a fake store and key provider."""

    def setUp(self):
        self.store = evidence_bucket.manifest_store(LOCAL, 'c1')
        self.s3, self.keys = FakeStore('nsev-c1'), FakeKeys()
        self.s3.exists = False

    def test_provision_creates_the_bucket_then_its_key(self):
        key = evidence_bucket.provision(self.store, ADMIN, self.keys, self.s3)
        self.assertEqual(key, CAMPAIGN_KEY)
        self.assertTrue(self.s3.exists)
        self.assertEqual(self.keys.calls, ['create nsev-c1'])
        self.assertEqual(evidence_bucket.remaining(self.store, ADMIN, self.keys, self.s3), ['bucket/nsev-c1', 'key/nsev-c1'])

    def test_red_an_existing_bucket_or_key_is_refused(self):
        self.s3.exists = True
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_BUCKET_EXISTS'):
            evidence_bucket.provision(self.store, ADMIN, self.keys, self.s3)
        self.s3.exists = False
        self.keys.keys['nsev-c1'] = {}
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_KEY_EXISTS'):
            evidence_bucket.provision(self.store, ADMIN, self.keys, self.s3)
        self.assertFalse(self.s3.exists)

    def test_remove_revokes_the_key_and_deletes_only_an_empty_bucket_and_never_an_object(self):
        evidence_bucket.provision(self.store, ADMIN, self.keys, self.s3)
        self.s3.put('c1/cases/x/status.json', b'{}')
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_BUCKET_NOT_EMPTY:1'):
            evidence_bucket.remove(self.store, ADMIN, self.keys, self.s3)
        self.assertEqual(evidence_bucket.remaining(self.store, ADMIN, self.keys, self.s3), ['bucket/nsev-c1'])   # key gone
        self.assertEqual((self.s3.deleted, list(self.s3.objects)), ([], ['c1/cases/x/status.json']))
        self.s3.delete('c1/cases/x/status.json')   # collected
        self.assertEqual(evidence_bucket.remove(self.store, ADMIN, self.keys, self.s3), {'keyRevoked': False, 'bucketDeleted': True})
        self.assertEqual(evidence_bucket.remaining(self.store, ADMIN, self.keys, self.s3), [])

    def test_retain_revokes_the_key_and_keeps_the_bucket_with_every_object(self):
        evidence_bucket.provision(self.store, ADMIN, self.keys, self.s3)
        self.s3.put('c1/cases/x/status.json', b'{}')
        self.s3.put('c1/cases/x/attempt-1/files/a', b'abc')
        got = evidence_bucket.retain(self.store, ADMIN, self.keys, self.s3)
        self.assertEqual((got['keyRevoked'], got['bucketDeleted']), (True, False))
        self.assertEqual({k: got['retainedForCollection'][k] for k in ('bucket', 'objects', 'bytes')},
                         {'bucket': 'nsev-c1', 'objects': 2, 'bytes': 5})
        self.assertEqual((self.s3.exists, self.s3.deleted, self.keys.keys), (True, [], {}))
        left, kept = evidence_bucket.accounted(self.store, ADMIN, self.keys, self.s3)
        self.assertEqual((left, kept['objects']), ([], 2))   # retained, outside remaining
        # A later collect + close with the account key retires it.
        for key in list(self.s3.objects):
            self.s3.delete(key)
        evidence_bucket.remove(self.store, ADMIN, self.keys, self.s3)
        self.assertEqual(evidence_bucket.accounted(self.store, ADMIN, self.keys, self.s3), ([], None))

    def test_red_accounted_a_key_that_remains_is_never_retained(self):
        evidence_bucket.provision(self.store, ADMIN, self.keys, self.s3)
        self.s3.put('c1/x', b'1')
        self.assertEqual(evidence_bucket.accounted(self.store, ADMIN, self.keys, self.s3), (['bucket/nsev-c1', 'key/nsev-c1'], None))
        self.s3.delete('c1/x')
        self.keys.revoke('nsev-c1')
        self.assertEqual(evidence_bucket.accounted(self.store, ADMIN, self.keys, self.s3), (['bucket/nsev-c1'], None))   # empty

    def test_red_retain_fails_when_the_key_survives_revocation(self):
        evidence_bucket.provision(self.store, ADMIN, self.keys, self.s3)
        self.keys.revoke = lambda bucket: None
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_KEY_REVOKE_FAILED'):
            evidence_bucket.retain(self.store, ADMIN, self.keys, self.s3)

    def test_minio_key_is_one_user_with_a_one_bucket_policy(self):
        calls, state = [], set()

        def run(argv, data=None):
            calls.append((argv[3:], data))
            verb = argv[4:6]
            if verb in (['policy', 'create'], ['user', 'add']):
                state.add(verb[0])
            if verb in (['policy', 'remove'], ['user', 'remove']):
                state.discard(verb[0])
            if verb in (['user', 'info'], ['policy', 'info']):
                return (0 if verb[0] in state else 1), '', ''
            return 0, '', ''
        keys = evidence_bucket.MinioKeys(ADMIN, run)
        key = keys.create('nsev-c1')
        self.assertEqual(key['NS_EVIDENCE_ACCESS_KEY'], 'nsev-c1')
        self.assertEqual(len(key['NS_EVIDENCE_SECRET_KEY']), 48)
        doc = json.loads(calls[0][1])
        self.assertEqual({r for s in doc['Statement'] for r in s['Resource']}, {'arn:aws:s3:::nsev-c1', 'arn:aws:s3:::nsev-c1/*'})
        self.assertTrue(keys.exists('nsev-c1'))
        keys.revoke('nsev-c1')
        self.assertFalse(keys.exists('nsev-c1'))

    def test_spaces_key_is_created_for_one_bucket_and_revoked_by_name(self):
        listed = []

        def run(argv, data=None):
            if argv[3] == 'create':
                self.assertEqual(argv[4:7], ['nsev-c1', '--grants', 'bucket=nsev-c1;permission=readwrite'])
                row = {'name': 'nsev-c1', 'access_key': 'AK1', 'secret_key': 'SK1',
                       'grants': [{'bucket': 'nsev-c1', 'permission': 'readwrite'}]}
                listed.append(row)
                return 0, json.dumps([row]), ''
            if argv[3] == 'list':
                return 0, json.dumps(listed + [{'name': 'other', 'access_key': 'AK9'}]), ''
            if argv[3] == 'delete':
                self.assertEqual(argv[4], 'AK1')
                listed.clear()
                return 0, '', ''
        keys = evidence_bucket.SpacesKeys({}, run)
        self.assertEqual(keys.create('nsev-c1'), {'NS_EVIDENCE_ACCESS_KEY': 'AK1', 'NS_EVIDENCE_SECRET_KEY': 'SK1'})
        self.assertTrue(keys.exists('nsev-c1'))
        keys.revoke('nsev-c1')
        self.assertFalse(keys.exists('nsev-c1'))

    def test_red_a_spaces_key_with_wider_grants_is_refused(self):
        run = lambda argv, data=None: (0, json.dumps({'access_key': 'A', 'secret_key': 'S', 'grants': [
            {'bucket': '', 'permission': 'fullaccess'}]}), '')
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_KEY_NOT_ONE_BUCKET'):
            evidence_bucket.SpacesKeys({}, run).create('nsev-c1')


class ApplyCloseCensus(unittest.TestCase):
    def setUp(self):
        self.m = external_manifest()
        self.s3, self.keys, self.kube = FakeStore('nsev-c1'), FakeKeys(), FakeKube()
        self.s3.exists = False
        self.env = dict(evidence_bucket.workstation_env(self.m['store'], ADMIN))
        self.provision = lambda store, env: evidence_bucket.provision(store, env, self.keys, self.s3)
        self.remove = lambda store, env: evidence_bucket.remove(store, env, self.keys, self.s3)

    def test_the_controller_reads_the_key_from_its_secret_and_writes_to_its_bucket(self):
        items = campaign.render(self.m)['items']
        self.assertNotIn('Secret', [i['kind'] for i in items])
        job = items[-1]
        env = {e['name']: e for e in job['spec']['template']['spec']['containers'][0]['env']}
        self.assertEqual((env['NS_EVIDENCE_ENDPOINT']['value'], env['NS_EVIDENCE_BUCKET']['value']), (LOCAL['endpoint'], 'nsev-c1'))
        for key in evidence_bucket.KEY_ENV:
            self.assertEqual(env[key]['valueFrom'], {'secretKeyRef': {'name': 'campaign-store-c1', 'key': key}})
        self.assertNotIn('campaign-store-c1', json.dumps([i for i in items if i is not job]))

    def test_apply_creates_bucket_and_key_and_puts_only_the_campaign_key_in_the_secret(self):
        applied = []
        call = lambda argv, data=None, check=True: applied.append(data) or self.kube(argv, data, check)
        with self.assertRaisesRegex(campaign.Refused, 'EXTERNAL_BUCKET_IS_CREATED_BY_APPLY'):
            campaign.apply(self.m, call, env=self.env, create_bucket=True, store=self.s3, provision=self.provision)
        campaign.apply(self.m, call, env=self.env, store=self.s3, provision=self.provision)
        self.assertTrue(self.s3.exists)
        self.assertIn('c1/campaign.json', self.s3.objects)
        secret = next(json.loads(d) for d in applied if d and json.loads(d).get('kind') == 'Secret')
        self.assertEqual(secret['metadata']['name'], 'campaign-store-c1')
        import base64
        self.assertEqual({k: base64.b64decode(v).decode() for k, v in secret['data'].items()}, CAMPAIGN_KEY)
        self.assertNotIn('account-secret', json.dumps(applied))   # the workstation's own key never enters the cluster
        self.assertNotIn('campaign-key-secret', json.dumps(self.m))
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_BUCKET_EXISTS'):   # a campaign is applied once
            campaign.apply(self.m, call, env=self.env, store=self.s3, provision=self.provision)

    def test_close_needs_an_empty_bucket_then_deletes_it_and_revokes_the_key_and_census_reports_both(self):
        campaign.apply(self.m, self.kube, env=self.env, store=self.s3, provision=self.provision)
        got = campaign.census(self.m, self.s3, self.kube, env=self.env, keys=self.keys)
        self.assertEqual(got['billable']['bucket'][0]['objects'], 1)
        self.assertEqual(got['billable']['bucketKey'], ['nsev-c1'])
        with self.assertRaisesRegex(campaign.Refused, 'BUCKET_NOT_EMPTY:1'):
            campaign.close(self.m, self.s3, self.kube, env=self.env, remove=self.remove)
        self.assertTrue(self.keys.exists('nsev-c1'))
        self.s3.delete('c1/campaign.json')   # collected
        with patch.object(evidence_bucket, 'keys_for', return_value=self.keys):
            got = campaign.close(self.m, self.s3, self.kube, env=self.env, remove=self.remove)
        self.assertTrue(got['empty'], got)
        self.assertEqual((self.s3.exists, self.keys.keys), (False, {}))

    def test_red_a_key_left_behind_is_not_empty_in_census(self):
        self.keys.keys['nsev-c1'] = {}
        got = campaign.census(self.m, self.s3, self.kube, env=self.env, keys=self.keys)
        self.assertEqual((got['empty'], got['billable']), (False, {'bucketKey': ['nsev-c1']}))

    def test_red_the_in_cluster_store_still_deletes_its_own_bucket(self):
        store = FakeStore()
        campaign.close(campaign_manifest(), store, FakeKube())
        self.assertFalse(store.exists)

    def test_the_workstation_reaches_the_bucket_directly_over_https_with_its_own_key(self):
        m = campaign_manifest(store=evidence_bucket.manifest_store(SPACES, 'c1'))
        env = evidence_bucket.workstation_env(m['store'], ADMIN)
        self.assertEqual(env['NS_EVIDENCE_ACCESS_KEY'], 'account-id')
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
        self.assertEqual(seen, ['https://nsev-c1.sfo3.digitaloceanspaces.com/?list-type=2&prefix=c1%2Fcases%2F'])
        with self.assertRaisesRegex(evidence_bucket.Refused, 'EXTERNAL_STORE_ADMIN_KEY_ABSENT:NS_EVIDENCE_ADMIN_SECRET_KEY'):
            evidence_bucket.workstation_env(m['store'], {'NS_EVIDENCE_ADMIN_ACCESS_KEY': 'x'})


class PrepaidRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / 'out'
        self.out.mkdir()
        self.left = []

    def go(self, kind, context, left=()):
        c = external_case(self.tmp.name, kind)
        m = case_file.build_manifest(c, check_git=False)
        (self.out / 'campaign.json').write_text(json.dumps(m))
        fake = Fake()
        env = evidence_bucket.workstation_env(m['store'], ADMIN)
        report = {'verdict': 'NOT-APPLICABLE'} if kind == 'kind' else {'verdict': 'REPORTED'}
        removed = []
        kept = {'bucket': 'nsev-b1', 'objects': 3} if 'retained' in left else None
        left = [x for x in left if x != 'retained']
        with patch.object(evidence_bucket, 'retain', side_effect=lambda store, e: removed.append(store['bucket']) or {}), \
                patch.object(evidence_bucket, 'accounted', side_effect=lambda store, e: (list(left), kept)):
            record = prepaid.run(c, self.out, context, fake, report, store_env=env, sleep=lambda s: None)
        return c, fake, record, removed

    def test_no_store_namespace_no_store_and_the_bucket_is_removed_at_retire(self):
        for kind, context in (('kind', 'kind-evb'), ('prepaid', 'do-x')):
            c, fake, record, removed = self.go(kind, context)
            self.assertEqual(record['steps'], ['pull secret', 'apply controller', 'wait for seal', 'collect', 'close', 'retire'])
            self.assertTrue(record['absence']['verified'])
            self.assertEqual(removed, ['nsev-b1'])
            self.assertFalse(any('s3conf' in x or 'deployment/s3' in x for x in fake.calls))
            apply, = [x for x in fake.calls if x.startswith('apply ') and '--context' in x]
            self.assertNotIn('--create-bucket', apply)
            self.assertEqual([x for x in fake.calls if x.startswith('delete namespace')],
                             ['delete namespace ns-synth-b1-ladder-a1 --ignore-not-found --wait=true --timeout=170s'])
            self.assertEqual(prepaid.store_resources(c), [])
            shutil.rmtree(self.out)
            self.out.mkdir()

    def test_a_bucket_kept_with_evidence_and_no_key_is_retained_for_collection_not_remaining(self):
        c, fake, record, removed = self.go('kind', 'kind-evb', ['retained'])
        self.assertTrue(record['absence']['verified'])
        self.assertEqual(record['retainedForCollection'], {'bucket': 'nsev-b1', 'objects': 3})
        self.assertEqual(json.loads((self.out / 'absence.json').read_text())['retainedForCollection']['bucket'], 'nsev-b1')

    def test_red_a_bucket_or_key_left_behind_fails_absence(self):
        for left in (['bucket/nsev-b1'], ['key/nsev-b1']):
            with self.assertRaisesRegex(prepaid.Absent, 'NOT_ABSENT:' + left[0]):
                self.go('kind', 'kind-evb', left)
            shutil.rmtree(self.out)
            self.out.mkdir()

    def test_red_the_in_cluster_store_still_gets_its_namespace_store_and_bucket(self):
        c = case(self.tmp.name, kind='kind')
        c['target'] = {'kind': 'kind', 'storeNamespace': 'b1-store', 'pullSecretSource': {'namespace': 'default', 'name': 'reg'}}
        (self.out / 'campaign.json').write_text(json.dumps(case_file.build_manifest(c, check_git=False)))
        fake = Fake()
        record = prepaid.run(c, self.out, 'kind-evb', fake, {'verdict': 'NOT-APPLICABLE'}, store_env=CAMPAIGN_KEY,
                             sleep=lambda s: None)
        self.assertEqual(record['steps'][:2], ['store namespace', 'store'])
        self.assertTrue(any('--create-bucket' in x for x in fake.calls))

    def test_rehearse_opens_no_forward_and_keeps_every_key_out_of_the_output(self):
        c = external_case(self.tmp.name, 'kind')
        seen = []
        with patch.object(prepaid, 'run', side_effect=lambda case, out, ctx, sh, report, store_env, resume=False:
                          seen.append((sh, store_env, resume)) or {}), patch.dict(os.environ, ADMIN):
            rehearse.run_prepaid(c, self.out, 'kind-evb')
            rehearse.run_prepaid(c, self.out, 'kind-evb', resume=True)
        for sh, env, _ in seen:
            self.assertIs(sh, rehearse.shell)   # no forward around the campaign.py calls
            self.assertEqual((env['NS_EVIDENCE_ENDPOINT'], env['NS_EVIDENCE_BUCKET']), (LOCAL['endpoint'], 'nsev-b1'))
            self.assertEqual(env['NS_EVIDENCE_ACCESS_KEY'], 'account-id')
        self.assertEqual(list(self.out.iterdir()), [])
        with patch.dict(os.environ, {k: '' for k in ADMIN}), \
                self.assertRaisesRegex(case_file.CaseError, 'RUN_EXTERNAL_STORE_ADMIN_KEY_ABSENT'):
            rehearse.run_prepaid(c, self.out, 'kind-evb')


@unittest.skipUnless(all(p.is_file() for p in NEEDS), 'the 10k base manifest and builder receipt are not on this machine')
class PaidLauncher(unittest.TestCase):
    """The paid launcher: admission names the run's own bucket; the lane creates no store and opens no tunnel; the
    bucket outlives the pools until collection, and at the hard stop is removed after a bounded rescue copy."""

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

    def lane_run(self, code):
        done = subprocess.run(['/usr/bin/python3', '-B', '-c', 'import sys, json; sys.path.insert(0, %r)\n%s' % (str(self.lane), code)],
                              capture_output=True, text=True, timeout=120, cwd=str(self.lane), env=dict(os.environ, **ADMIN))
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_admission_names_the_runs_own_bucket_and_no_store_namespace(self):
        self.assertEqual(self.report['verdict'], 'ACCEPT')
        adm = json.loads((self.lane / 'admission.json').read_text())
        self.assertEqual((adm['storeNamespace'], adm['storeEndpoint'], adm['storeBucket'], adm['storeCapacityGiB']),
                         (None, SPACES['endpoint'], 'nsev-b10nov26', None))
        self.assertEqual(adm['storeExternal'], {'region': 'sfo3', 'addressing': 'virtual', 'provider': 'spaces'})

    def test_red_the_in_cluster_admission_is_unchanged(self):
        lane = self.tmp / 'in-cluster'
        paid_launcher.dry(A2, lane, CTRL4, labels=labelled(case_file.load(A2)))
        adm = json.loads((lane / 'admission.json').read_text())
        self.assertEqual((adm['storeNamespace'], adm['storeCapacityGiB'], adm['storeExternal']), ('b10nov26-store', 64, None))

    def test_the_lane_creates_no_store_opens_no_tunnel_and_reads_with_the_workstation_key(self):
        done = in_lane(self.lane, 'import launch_case; launch_case.store_env()', check=False)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('EXTERNAL_STORE_ADMIN_KEY_ABSENT', done.stderr)
        got = self.lane_run('''
import launch_case, run, evidence_bucket
calls = []
launch_case.pull_secret = lambda ns: calls.append('pull-secret ' + ns)
launch_case.apply_object = lambda obj, create=True: calls.append('apply ' + obj['kind'])
launch_case.namespace = lambda name, labels: calls.append('namespace ' + name)
(launch_case.D / 'armed.json').write_text('{}')
launch_case.store()
(launch_case.D / 'armed.json').unlink()
store = run.evidence_store()
def no_forward():
    raise AssertionError('a forward was opened')
print(json.dumps({'resources': launch_case.store_resources(), 'calls': calls,
                  'direct': run.with_store(lambda: 'stepped', None, opener=no_forward), 'store': store.describe(),
                  'key': store.access_key}))
''')
        self.assertEqual(got['calls'], ['pull-secret bench-control'])
        self.assertEqual((got['resources'], got['direct']), ([], 'stepped'))
        self.assertEqual(got['store'], {'endpoint': SPACES['endpoint'], 'bucket': 'nsev-b10nov26', 'addressing': 'virtual'})
        self.assertEqual(got['key'], 'account-id')

    def lifecycle(self, collects):
        return self.lane_run('''
import run, fleet, evidence_bucket
from datetime import datetime, timedelta, timezone
t0 = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
clock = [t0]
fleet.save('armed.json', {'backupAt': (t0 + timedelta(minutes=5)).isoformat(), 'retireAt': t0.isoformat()})
state = {'objects': {'b10nov26/cases/ladder/status.json': 2, 'b10nov26/cases/ladder/attempt-1/INDEX.json': 9},
         'bucket': True, 'key': True, 'calls': [], 'deleted': []}
class Keys:
    def exists(self, b): return state['key']
    def revoke(self, b): state['calls'].append('revoke'); state['key'] = False
class S3:
    def bucket_exists(self): return state['bucket']
    def list(self, prefix=''): return [{'key': k, 'bytes': v} for k, v in state['objects'].items()]
    def delete(self, k): state['deleted'].append(k); state['objects'].pop(k)
    def delete_bucket(self): assert not state['objects']; state['bucket'] = False
evidence_bucket.keys_for = lambda store, env, run=None: Keys()
evidence_bucket.admin_store = lambda store, env, opener=None: S3()
run.rescue = lambda: state['calls'].append('rescue')
def step(action, timeout):
    state['calls'].append(action)
    if action == 'collect':
        if not COLLECTS:
            raise RuntimeError('case not final')
        state['objects'].clear()
    if action == 'close':
        state['key'] = False; state['bucket'] = False
def sleep(s): clock[0] += timedelta(seconds=s)
record = run.evidence_after_pools('m.json', now=lambda: clock[0], sleep=sleep, run=step)
print(json.dumps({'record': record, 'calls': state['calls'], 'lost': (fleet.D / 'evidence-lost.json').exists(),
                  'objects': len(state['objects']), 'deleted': state['deleted'], 'bucket': state['bucket'], 'key': state['key']}))
(fleet.D / 'armed.json').unlink(); (fleet.D / 'evidence-retired.json').unlink(missing_ok=True)
'''.replace('COLLECTS', repr(collects)))

    def test_the_bucket_outlives_the_pools_until_collection_then_close_removes_it(self):
        got = self.lifecycle(True)
        self.assertEqual(got['calls'], ['collect', 'close'])
        self.assertEqual((got['record']['result'], got['bucket'], got['key']), ('collected-and-removed', False, False))

    def test_red_at_the_hard_stop_the_key_is_revoked_and_the_bucket_kept_with_every_object(self):
        got = self.lifecycle(False)
        self.assertEqual(got['calls'].count('collect'), 5)   # asked every minute until the hard stop (5 min)
        self.assertEqual(got['calls'][-1], 'revoke')
        self.assertNotIn('rescue', got['calls'])
        # Red on a hard stop that deletes evidence or leaves the key.
        self.assertEqual((got['objects'], got['deleted'], got['bucket'], got['key'], got['lost']), (2, [], True, False, False))
        self.assertEqual(got['record']['result'], 'retained-at-hard-stop')
        self.assertEqual({k: got['record']['retainedForCollection'][k] for k in ('bucket', 'objects', 'bytes')},
                         {'bucket': 'nsev-b10nov26', 'objects': 2, 'bytes': 11})

    def test_the_timers_revoke_the_key_by_name_with_doctl_alone(self):
        got = self.lane_run('''
import fleet
sys.path.insert(0, fleet.C['harness'])
import evidence_bucket
seen = {}
class Keys:
    def __init__(self): self.key = True
    def exists(self, b): seen['bucket'] = b; return self.key
    def revoke(self, b): self.key = False
keys = Keys()
def keys_for(store, env, run=None):
    seen['store'] = store; seen['admin'] = any(k.startswith('NS_EVIDENCE_ADMIN') for k in env)
    return keys
evidence_bucket.keys_for = keys_for
import os
for k in list(os.environ):
    if k.startswith('NS_EVIDENCE_ADMIN'): del os.environ[k]
print(json.dumps({'gone': fleet.revoke_evidence_key(), **seen}))
''')
        self.assertEqual(got, {'gone': True, 'bucket': 'nsev-b10nov26', 'store': {'provider': 'spaces'}, 'admin': False})


if __name__ == '__main__':
    unittest.main()
