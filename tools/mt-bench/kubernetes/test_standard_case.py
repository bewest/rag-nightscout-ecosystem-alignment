"""Public offline preparation against an operator-selected binding and frozen package."""

import hashlib
import shutil
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import kube_adapter as k


class StandardFixture(unittest.TestCase):
    def test_private_service_primer_runs_in_disposable_pod_and_restored_claim_only_reads(self):
        from fixture import reader_pod
        primer = {'name': 'primer', 'image': 'synthetic', 'imagePullPolicy': 'IfNotPresent',
                  'command': ['node', 'shipping-primer.js'], 'resources': {}, 'securityContext': {},
                  'volumeMounts': [{'name': 'secret-primer', 'mountPath': '/run/ns-primer'}]}
        template = {'metadata': {'labels': {'app.kubernetes.io/component': 'operator'}},
                    'spec': {'containers': [primer], 'automountServiceAccountToken': False,
                             'volumes': [{'name': 'client-state', 'emptyDir': {}},
                                         {'name': 'secret-primer', 'secret': {'secretName': 'synthetic'}}]}}
        job = {'spec': {'template': template}}
        inventory = {'namespace': 'synthetic', 'results': {'primer': {'claim': None, 'file': 'tenants.json'}}}
        pod = reader_pod(job, inventory, 'pod', 60)
        self.assertEqual(pod['spec']['initContainers'], [primer])
        self.assertEqual(pod['metadata']['labels'], template['metadata']['labels'])
        self.assertFalse(pod['spec']['automountServiceAccountToken'])
        self.assertEqual(pod['spec']['containers'][0]['volumeMounts'],
                         [{'name': 'client-state', 'mountPath': '/results', 'readOnly': True}])
        with self.assertRaisesRegex(RuntimeError, 'CLAIM_REQUIRED'):
            reader_pod(job, inventory, 'claim', 60)
        inventory['results']['primer']['claim'] = 'restored'
        template['spec']['volumes'][0] = {'name': 'client-state', 'persistentVolumeClaim': {'claimName': 'restored'}}
        restored = reader_pod(job, inventory, 'claim', 60)
        self.assertNotIn('initContainers', restored['spec'])
        self.assertEqual(restored['spec']['volumes'], [{'name': 'client-state', 'persistentVolumeClaim':
                                                       {'claimName': 'restored', 'readOnly': True}}])
        with self.assertRaisesRegex(RuntimeError, 'STORAGE_MISMATCH'):
            reader_pod(job, inventory, 'pod', 60)


class CandidateParameters(unittest.TestCase):
    def test_candidate_is_resolved_from_image_parameters_not_receipts(self):
        import standard_case
        digest = 'registry.test/app@sha256:' + '1'*64
        spec = {'Id': 'sha256:' + '2'*64, 'Config': {'Labels': {'org.opencontainers.image.revision': 'a'*40,
                                                               'org.nightscout.deploy.revision': 'b'*40}}}
        value = standard_case.resolve_image(digest, lambda ref: spec)
        self.assertEqual(value, {'reference': digest, 'imageId': 'sha256:'+'2'*64, 'env': [], 'core': 'a'*40, 'deploy': 'b'*40})
        with self.assertRaisesRegex(k.Refused, 'STANDARD_IMAGE_DIGEST_REQUIRED'):
            standard_case.resolve_image('registry.test/app:latest', lambda ref: spec)

    def test_frozen_source_reads_the_candidate(self):
        import frozen
        candidate = {'app': 'r/app@sha256:'+'1'*64, 'appImageId': 'sha256:'+'2'*64,
                     'postgres': 'r/pg@sha256:'+'3'*64, 'postgresImageId': 'sha256:'+'4'*64,
                     'coreCommit': 'a'*40, 'deployCommit': 'b'*40}
        manifest = {'version': 1, 'kind': 'k8s-frozen-experiment', 'bindingCommit': 'b'*40, 'candidate': candidate}
        self.assertEqual(frozen.source(manifest), {'coreCommit': 'a'*40, 'deployCommit': 'b'*40,
                                                   'localImageId': 'sha256:'+'2'*64, 'sourceAcceptance': 'PENDING'})
        with self.assertRaisesRegex(frozen.Refused, 'CANDIDATE'):
            frozen.source({**manifest, 'candidate': {**candidate, 'app': 'r/app:tag'}})


class StandardCase(unittest.TestCase):
    @unittest.skipUnless(all(os.environ.get('K8S_STANDARD_' + key) for key in
                             ('TEMPLATE', 'BINDING', 'PROFILE', 'APP_IMAGE')), 'needs a template case, a deploy checkout and a local candidate image')
    def test_public_cli_prepares_two_points_without_source_writes_or_historical_capacity(self):
        paths = {key:Path(os.environ['K8S_STANDARD_' + key]).resolve()
                 for key in ('TEMPLATE', 'BINDING', 'PROFILE')}
        app_image = os.environ['K8S_STANDARD_APP_IMAGE']
        template = paths['TEMPLATE']
        inputs = [template/name for name in ('intent.json','environment.json','lifecycle-input.json',
                                             'binding-inputs.json','native-run-template.json')]
        inputs += list((template/'stages').glob('*.json'))
        inputs += [paths['PROFILE']]
        inputs += [p for p in (paths['BINDING']/'bindings/kubernetes').rglob('*') if p.is_file()]
        def checksums():
            return {p:hashlib.sha256(p.read_bytes()).digest() for p in inputs}
        initial = checksums()
        cli = [sys.executable, '-B', k.HERE/'experiment.py']
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            profile = k.document(paths['PROFILE'])
            profile['proposedEnvelope'] = {'clusterLimits':{'invalid':0}, 'nativeLimits':{'millicpus':1,'memoryBytes':1}}
            profile["workload"].update(loadSeconds=600)
            selected = root/'profile.json'
            for i, (tenants, scale) in enumerate(((1000, 1), (3000, 1/3))):
                output = root/('standard-test-'+str(i))
                profile['population'].update(provisionedTenants=tenants, ordinaryRosterTenants=tenants)
                profile['workload']['workloadScale'] = scale
                k.write(selected, profile)
                cmd = cli + ['standard', template, paths['BINDING'], selected, output, '--app-image', app_image,
                             '--namespace-prefix', 'smoke-']
                if i == 0:
                    refused = subprocess.run(cmd+['--reserved-worker-taint','bad'],capture_output=True,text=True)
                    self.assertEqual(json.loads(refused.stderr)['code'],'K8S_STANDARD_RESERVED_WORKER_TAINT')
                    self.assertFalse(output.exists())
                    failed, = root.glob(output.name+'.failed-*')
                    self.assertEqual(k.document(failed/'prepare-error.json')['liveActors'],0)
                taint = ['--reserved-worker-taint','worker=reserved'] if i == 0 else []
                # The second point is a multi-node layout: the pool selector, no hostname pin.
                pool = ['--node-pool','plancurve-c16'] if i == 1 else []
                if i == 1:
                    both = subprocess.run(cmd+pool+['--node-name','n1'],capture_output=True,text=True)
                    self.assertEqual(json.loads(both.stderr)['code'],'K8S_STANDARD_NODE_NAME_OR_POOL')
                    for failed in root.glob(output.name+'.failed-*'):
                        shutil.rmtree(failed)
                overrides = {}
                if i == 1:
                    overrides = {'k6': {'requests': {'cpu': '200m', 'memory': '576Mi'}},
                                 'artifact-exporter': {'requests': {'memory': '20Mi'}, 'limits': {'memory': '48Mi'}},
                                 'wait-for-jobs': {'requests': {'cpu': '20m'}}}
                    writer_budget = root/'resources.json'
                    k.write(writer_budget, overrides)
                    cmd += ['--resources', writer_budget]
                result = json.loads(subprocess.check_output(cmd + taint + pool))
                self.assertFalse(result['runtimeStarted'])
                self.assertEqual(result['identity']['fixture']['history'], profile['history'])
                final = k.document(output/'intent.json')
                fixed = k.document(output/'lifecycle-bound.json')
                self.assertNotIn('snapshotDirectory', fixed)
                self.assertEqual(final['profile']['population']['provisionedTenants'], tenants)
                self.assertEqual(final['profile']['workload']['workloadScale'], scale)
                self.assertNotIn('proposedEnvelope', final['profile'])
                self.assertEqual(fixed['nativeLimits'],
                                 k.document(template/'lifecycle-input.json')['nativeLimits'])
                objs = k.manifests(k.document(output/'render.json'))
                quota, = [obj for obj in objs if obj['kind']=='ResourceQuota']
                limits, = [obj for obj in objs if obj['kind']=='LimitRange']
                floor, = limits['spec']['limits']
                self.assertTrue(floor['defaultRequest'])
                self.assertNotIn('default', floor)
                totals = dict.fromkeys(('millicpus','memoryBytes','ephemeralBytes'), 0)
                replicas = 0
                for obj in objs:
                    if obj['kind'] in k.WORKLOADS:
                        count = obj['spec'].get('replicas',obj['spec'].get('parallelism',1))
                        replicas += count
                        budget = k.resource_budget.pod_budget(k.template(obj)['spec'],'requests-v1',k.need)
                        for key in totals:
                            totals[key] += count*budget[key]
                hard = quota['spec']['hard']
                self.assertGreaterEqual(int(hard['pods']), 2*replicas)
                for key, field in [('millicpus','cpu'),('memoryBytes','memory'),('ephemeralBytes','ephemeral-storage')]:
                    self.assertGreaterEqual(k.resource_budget.quantity(hard['requests.'+field],field=='cpu',k.need),
                                            2*totals[key])
                for obj in objs:
                    if obj['kind'] in k.WORKLOADS:
                        pod = k.template(obj)['spec']
                        self.assertFalse(any(pod.get(key) for key in ('nodeName','affinity')))
                        self.assertEqual(pod.get('nodeSelector'), {'doks.digitalocean.com/node-pool':'plancurve-c16'} if pool else None)
                        self.assertEqual(pod.get('tolerations',[]), [{'key':'worker','value':'reserved',
                                         'operator':'Equal','effect':'NoSchedule'}] if taint else [])
                job, = [o for o in objs if o['kind']=='Job' and o['metadata']['name']=='k6']
                load_actor, = [a for a in job['spec']['template']['spec']['containers'] if a['name']=='k6']
                target, = [x['value'] for x in load_actor['env'] if x['name']=='BASE_URL']
                edge, = [o for o in objs if o['kind']=='Service' and o['metadata']['name']=='edge']
                self.assertIn(target, ['http://edge:'+str(port['port']) for port in edge['spec']['ports']])
                for obj in objs:
                    if obj['kind'] in ('Deployment','StatefulSet'):
                        pod = k.template(obj)['spec']
                        self.assertNotIn('wait-for-jobs',[actor['name'] for actor in pod.get('initContainers',[])])
                        for actor in pod['containers']:
                            if actor['name'] in ('api','evaluator','realtime','tenant-admin'):
                                startup = '/healthz/ready' if actor['name']=='tenant-admin' else '/healthz/isolation'
                                for probe, endpoint in [('startupProbe',startup), ('readinessProbe','/healthz/ready'),
                                                        ('livenessProbe','/healthz/live')]:
                                    self.assertEqual(actor[probe]['httpGet'], {'path':endpoint, 'port':'int-role'})
                declared = k.document(paths['BINDING']/'bindings/kubernetes/lib/ns/typical-requests.json')
                for actor in job['spec']['template']['spec']['containers']+job['spec']['template']['spec']['initContainers']:
                    override = overrides.get(actor['name'], {})
                    expected = {'requests': {**declared[actor['name']], **override.get('requests', {})}}
                    if 'limits' in override:
                        expected['limits'] = override['limits']
                    self.assertEqual(actor['resources'], expected)
                checked = json.loads(subprocess.check_output(cli+['launch', result['configuration'], '--prepare-only']))
                self.assertFalse(checked['runtimeStarted'])
                summary = json.loads(subprocess.check_output(cli+['describe',output/'intent.json']))
                rate = summary['shapeRequestsPerSecond']
                if i == 0:
                    starting_rate = rate
                else:
                    for shape in rate:
                        self.assertAlmostEqual(rate[shape], starting_rate[shape], places=6)
        self.assertEqual(checksums(), initial)


class FinishControl(unittest.TestCase):
    """The tail of a prepared case. The preflight's fresh-copy mode must be set whenever a fresh COPY is selected, with or
    without diagnostic stage bounds (a mis-nested block once set it only with them; lifecycle_config then refused)."""

    def run_finish(self, fresh_copy, stage_bounds):
        import standard_case
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out/'preflight.json').write_text(json.dumps({'identity': {'fixture': {'mode': 'seed'}}}))
            control = {'version': 1}
            standard_case.finish_control(out, control, fresh_copy, stage_bounds)
            return (json.loads((out/'preflight.json').read_text())['identity']['fixture']['mode'],
                    json.loads((out/'lifecycle-input.json').read_text()))

    def test_fresh_copy_sets_the_preflight_mode_with_and_without_stage_bounds(self):
        for bounds in (None, {'restore': 797}):
            mode, control = self.run_finish({'image': 'x'}, bounds)
            self.assertEqual(mode, 'fresh-copy')
            self.assertEqual(control.get('stageBounds'), bounds)
            self.assertEqual(control['freshCopy'], {'image': 'x'})

    def test_no_fresh_copy_leaves_the_preflight_alone(self):
        mode, control = self.run_finish(None, {'catchup': 5})
        self.assertEqual((mode, 'freshCopy' in control, control['stageBounds']), ('seed', False, {'catchup': 5}))
