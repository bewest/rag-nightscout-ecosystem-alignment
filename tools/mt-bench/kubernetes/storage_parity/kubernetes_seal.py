"""Run the product's sealing command under the case's restricted operator login."""
from hashlib import sha256
import json
import re
import time
from pathlib import Path

# The binding mints this exact role and the `operator` key in its per-case Secret.
# Kubernetes passes it directly to the owning operator Job. Only row counts are exported.
NODE = r'''
const fs = require('node:fs');
const { createHash } = require('node:crypto');
const [sourceHash, namespace, lifecycleNamespace, ...tenants] = process.argv.slice(1);
const file = './scripts/seal-devicestatus.js';
if (sourceHash !== createHash('sha256').update(fs.readFileSync(file)).digest('hex')) process.exit(3);
const { setTenancyMode } = require('./lib/storage/tenant-scope');
const { sealTenant } = require(file);
setTenancyMode('multi');
const password = process.env.NS_STORAGE_OPERATOR_PASSWORD.trim();
if (!/^[a-f0-9]{64}$/.test(password)) process.exit(2);
const uri = new URL('postgres://postgres:5432/nightscout_compose_test');
uri.username = 'nsdemo_operator';
uri.password = password;
(async () => {
  const bySlot = [];
  for (const tenant of tenants) {
    const started = performance.now();
    const sealed = await sealTenant({ connectionString: uri.toString(), namespace, lifecycleNamespace, tenant });
    bySlot.push({sealed, elapsedMs: Math.round(performance.now() - started)});
  }
  console.log(JSON.stringify({bySlot}));
})().catch(error => {
  const code = String(error.code || 'SEAL_FAILED');
  console.error(/^[A-Z0-9_]{1,64}$/.test(code) ? code : 'SEAL_FAILED');
  process.exitCode = 1;
});
'''


def seal(client, config, plan, label, tenants, until):
    if not (plan['namespace'].startswith('ns-synth-sp-cand-') and label in ('loop', 'trio', 'aaps', 'cgm')):
        raise ValueError('Sealing needs an owned candidate corpus')
    if not tenants or not all(re.fullmatch('[0-9a-f-]{36}', tenant) for tenant in tenants):
        raise ValueError('Sealing needs a synthetic tenant cohort')
    if plan['namespace'] != config['namespace'] or plan['appImage'] != config['pins']['appImage']:
        raise ValueError('Operator task case identity changed')
    name = f'sp-seal-{label}'
    source = Path(plan['sealerFile']).read_bytes()
    digest = sha256(source).hexdigest()
    if digest != plan['sealerSha256']:
        raise ValueError('Pinned operator command changed')
    identity = {'nightscout.org/run-id': plan['runId'], 'app.kubernetes.io/component': 'provision'}
    workload = config['workload']
    import workload_runtime
    traffic_reserve = workload['loadSeconds'] + workload_runtime.drain_bound_seconds() + 120
    deadline = int(until - time.time() - traffic_reserve)
    if deadline < 20:
        raise TimeoutError('Insufficient work grant for sealing and live observation')
    source_map = name + '-source'
    config_map = {'apiVersion': 'v1', 'kind': 'ConfigMap',
                  'metadata': {'name': source_map, 'namespace': config['namespace'], 'labels': identity},
                  'immutable': True, 'data': {'seal-devicestatus.js': source.decode()}}
    client.call(['create', '-f', '-'], data=json.dumps(config_map).encode(), read=False)
    spec = {
        'apiVersion': 'batch/v1', 'kind': 'Job',
        'metadata': {'name': name, 'namespace': config['namespace'], 'labels': identity},
        'spec': {'backoffLimit': 0, 'activeDeadlineSeconds': deadline, 'template': {
            'metadata': {'labels': identity},
            'spec': {'automountServiceAccountToken': False, 'restartPolicy': 'Never',
                     'nodeSelector': {'kubernetes.io/hostname': plan['appNode']},
                     'imagePullSecrets': [{'name': 'k1-private-registry'}],
                     'volumes': [{'name': 'source', 'configMap': {'name': source_map}}],
                     'containers': [{'name': 'sealer', 'image': plan['appImage'], 'imagePullPolicy': 'IfNotPresent',
                                     'workingDir': '/opt/app', 'command': ['node', '-e', NODE, digest, 'nsdemo_devicestatus',
                                                                          'nsdemo_control', *tenants],
                                     'volumeMounts': [{'name': 'source', 'mountPath': '/opt/app/scripts/seal-devicestatus.js',
                                                       'subPath': 'seal-devicestatus.js', 'readOnly': True}],
                                     'env': [{'name': 'NS_STORAGE_OPERATOR_PASSWORD', 'valueFrom': {'secretKeyRef': {
                                         'name': 'ns-credentials-postgres', 'key': 'operator'}}}],
                                     'resources': {'requests': {'cpu': '100m', 'memory': '96Mi'},
                                                   'limits': {'cpu': '500m', 'memory': '256Mi'}}}]}}}}
    started = time.time()
    created = json.loads(client.call(['create', '-f', '-', '-o', 'json'],
                                     data=json.dumps(spec).encode(), read=False))
    uid = created['metadata']['uid']
    while time.time() < started + deadline:
        result = json.loads(client.call(['get', 'job', name, '-o', 'json']))
        if (result['metadata']['uid'], result['metadata']['labels']['nightscout.org/run-id']) != (uid, plan['runId']):
            raise ValueError('Operator task custody changed')
        states = {item['type'] for item in result.get('status', {}).get('conditions', []) if item['status'] == 'True'}
        if states & {'Failed', 'FailureTarget'}:
            raise RuntimeError(f'Product framing of cohort sealing failed: {label}')
        if 'Complete' in states:
            logs = client.call(['logs', f'job/{name}', '-c', 'sealer', '--tail=1'], output_limit=4096)
            counts = json.loads(logs)['bySlot']
            if len(counts) != len(tenants) or not all(type(row['sealed']) is int and row['sealed'] >= 0 for row in counts):
                raise ValueError('Incomplete operator sealing receipt')
            receipt = {'actorUid': uid, 'cohort': label, 'bySlot': counts, 'elapsedMs': round((time.time() - started) * 1000)}
            api = f'/apis/batch/v1/namespaces/{config["namespace"]}/jobs/{name}'
            removal = {'apiVersion': 'v1', 'kind': 'DeleteOptions', 'preconditions': {'uid': uid},
                       'propagationPolicy': 'Foreground'}
            client.call(['delete', '--raw', api, '-f', '-'], data=json.dumps(removal).encode(), read=False)
            return receipt
        time.sleep(1.0)
    raise TimeoutError(f'Product sealing exceeded the case grant: {label}')
