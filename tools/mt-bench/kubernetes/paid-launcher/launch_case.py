"""Prepare the owned evidence store and native controller for the fresh COPY case."""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import yaml
import fleet
from fleet import C, D, DO, K, RUN, cmd, read, save

# The harness this lane was prepared from (paid_launcher.prepare writes it into admission.json).
HARNESS = Path(C['harness'])
POOL_LABEL = 'doks.digitalocean.com/node-pool'
IMPORT = RUN + '-import'
RUN_LABEL = 'nightscout.org/run-id'
CAMPAIGN_LABEL = 'nightscout.org/campaign'
sys.path[:0] = [str(HARNESS), str(HARNESS.parent / 'm7-joined')]


def apply_object(obj, *, create=True):
    args = K + ['create' if create else 'apply', '-f', '-']
    completed = subprocess.run(args, input=json.dumps(obj), text=True, capture_output=True, timeout=60)
    if completed.returncode:
        kind = obj['kind']
        # Secret values are never printed or written to output receipts.
        if kind == 'Secret':
            raise RuntimeError('Kubernetes rejected Secret ' + obj['metadata']['name'])
        raise RuntimeError(completed.stderr[:600])


def namespace(name, labels):
    raw = cmd(K + ['get', 'namespace', name, '--ignore-not-found=true', '-o', 'json'])
    if raw.strip():
        assert all(json.loads(raw)['metadata']['labels'].get(k) == v for k, v in labels.items())
    else:
        apply_object({'apiVersion': 'v1', 'kind': 'Namespace', 'metadata': {'name': name, 'labels': labels}})


def pull_secret(ns):
    name = C['pullSecret']
    current = cmd(K + ['-n', ns, 'get', 'secret', name, '--ignore-not-found=true', '-o',
                       'jsonpath={.metadata.labels.nightscout\\.org/campaign}'])
    if current:
        assert current == RUN
        return
    # Read-only and valid for the longest armed window (fleet.MAX_ARMED): a pull late in a soak needs it.
    cred = cmd(DO + ['registry', 'docker-config', '--read-write=false', '--expiry-seconds', str(int(fleet.MAX_ARMED.total_seconds()))])
    assert 'registry.digitalocean.com' in json.loads(cred)['auths']
    apply_object({'apiVersion': 'v1', 'kind': 'Secret', 'type': 'kubernetes.io/dockerconfigjson',
                  'metadata': {'name': name, 'namespace': ns, 'labels': {CAMPAIGN_LABEL: RUN}},
                  'data': {'.dockerconfigjson': base64.b64encode(cred.encode()).decode()}})


def external():
    """The run's evidence goes to an external bucket (evidence_bucket.py): no store namespace, pod or tunnel."""
    return C.get('storeExternal') is not None


def bucket_store():
    """The manifest's store block of the run's own external bucket (evidence_bucket.manifest_store)."""
    return {'endpoint': C['storeEndpoint'], 'bucket': C['storeBucket'], **C['storeExternal'], 'external': True}


def store_env():
    """NS_EVIDENCE_* for the workstation's calls: the in-cluster store through the local tunnel with the run's minted key,
    or the run's own external bucket directly with the workstation's account-level key from the launcher's environment
    (`campaign.py apply` creates the bucket and its controller key, `close` revokes the key and deletes the bucket)."""
    if external():
        import evidence_bucket
        return evidence_bucket.workstation_env(bucket_store())
    key = read('store.private.json')['identities'][0]['credentials'][0]
    return {'NS_EVIDENCE_ENDPOINT': f"http://127.0.0.1:{C['port']}", 'NS_EVIDENCE_BUCKET': C['storeBucket'],
            'NS_EVIDENCE_ACCESS_KEY': key['accessKey'], 'NS_EVIDENCE_SECRET_KEY': key['secretKey'],
            'NS_EVIDENCE_REGION': 'us-east-1', 'NS_EVIDENCE_ADDRESSING': 'path'}


def store_resources():
    if external():
        return []
    templates = list(yaml.safe_load_all((D / 'store.yaml').read_text()))
    for obj in templates:
        meta = obj['metadata']
        assert meta['namespace'] == 'c5nom-store'
        meta.update(namespace=C['storeNamespace'], labels={'lane': C['ownerLabel']})
        if obj['kind'] == 'PersistentVolumeClaim':
            obj['spec']['resources']['requests']['storage'] = str(C['storeCapacityGiB']) + 'Gi'
        if obj['kind'] == 'Deployment':
            pod = obj['spec']['template']['spec']
            pod['nodeSelector'] = {POOL_LABEL: C['appPool']}
            key, _, rest = C['paidTaint'].partition('=')
            pod['tolerations'] = [{'key': key, 'operator': 'Equal', 'value': rest.rsplit(':', 1)[0], 'effect': 'NoSchedule'}]
    return templates


def store():
    assert (D / 'armed.json').exists()
    if external():   # nothing to create in the cluster for the evidence; the controller still needs the pull secret
        pull_secret('bench-control')
        return
    namespace(C['storeNamespace'], {'lane': C['ownerLabel']})
    conf = D / 'store.private.json'
    if not conf.exists():
        with conf.open('x') as f:
            json.dump({'identities': [{'name': RUN, 'credentials': [
                {'accessKey': secrets.token_hex(15), 'secretKey': secrets.token_hex(32)}],
                'actions': ['Admin', 'Read', 'List', 'Tagging', 'Write']}]}, f)
    apply_object({'apiVersion': 'v1', 'kind': 'Secret', 'type': 'Opaque',
                  'metadata': {'name': 's3conf', 'namespace': C['storeNamespace'], 'labels': {'lane': C['ownerLabel']}},
                  'data': {'s3.json': base64.b64encode(conf.read_bytes()).decode()}}, create=False)
    for obj in store_resources():
        apply_object(obj, create=False)
    cmd(K + ['-n', C['storeNamespace'], 'rollout', 'status', 'deployment/s3', '--timeout=240s'], timeout=270)
    pull_secret('bench-control')


def operate(action, manifest):
    meta = json.loads(Path(manifest).read_text())
    pools = [] if C.get('smoke') else [C['appPool'], C['pgPool']]   # a smoke runs on prepaid nodes: no provider pools
    assert meta['campaign'] == RUN and meta['nodePools'] == pools
    assert meta['store']['endpoint'] == C['storeEndpoint'] and meta['store']['bucket'] == C['storeBucket']
    env = dict(os.environ, **store_env())
    args = [sys.executable, '-B', str(HARNESS / 'campaign.py'), action, str(manifest)]
    if action in ('apply', 'close', 'census'):
        args += ['--context', C['context']]
    if action == 'apply' and not external():   # an external bucket is the operator's and exists already
        args.append('--create-bucket')
    if action == 'collect':
        args += ['--out', str(D / 'collected')]
    subprocess.run(args, env=env, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('render-store')
    sub.add_parser('store')
    for mode in ('apply', 'close', 'status', 'collect', 'census'):
        sub.add_parser(mode).add_argument('manifest')
    args = parser.parse_args()
    if args.action == 'render-store':
        save('store-render.json', {'apiVersion': 'v1', 'kind': 'List', 'items': store_resources()})
    elif args.action == 'store':
        store()
    else:
        operate(args.action, args.manifest)
