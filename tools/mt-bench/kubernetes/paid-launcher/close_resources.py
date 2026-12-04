"""Retire only objects belonging to the 10k run when its billing window closes."""
import json
import sys
from fleet import C, D, K, RUN, cmd, read, save, stamp

RID = RUN + '-ladder-a1'
NS = C['namespacePrefix'] + RID
RUN_LABEL = 'nightscout.org/run-id'
CAMPAIGN_LABEL = 'nightscout.org/campaign'


def get(*args):
    raw = cmd(K + ['get', *args, '-o', 'json'])
    return json.loads(raw) if raw.strip() else None


def delete_namespace(name, label, value):
    ns = get('namespace', name, '--ignore-not-found=true')
    if ns is not None:
        assert ns['metadata'].get('labels', {}).get(label) == value
        cmd(K + ['delete', 'namespace', name, '--wait=false'])


def observe():
    pv = get('pv')['items']
    namespaces = {NS, C['storeNamespace']} - {None}   # None: evidence in an external bucket, no store namespace
    volumes = {x['spec']['csi']['volumeHandle'] for x in pv if 'csi' in x['spec']
               and x['spec'].get('claimRef', {}).get('namespace') in namespaces}
    prior = read('storage-custody.json') if (D / 'storage-custody.json').exists() else {}
    volumes.update(prior.get('volumes', []))
    claims = set(prior.get('claims', []))
    for namespace, label, value in ((NS, RUN_LABEL, RID), (C['storeNamespace'], 'lane', C['ownerLabel'])):
        if namespace is None:
            continue
        owner = get('namespace', namespace, '--ignore-not-found=true')
        if owner is None:
            continue
        assert owner['metadata']['labels'][label] == value
        items = get('pvc', '-n', namespace)['items']
        claims.update('pvc-' + item['metadata']['uid'] for item in items)
    assert not volumes.intersection(read('opening.json')['volumeIds'])
    assert not prior.get('children'), 'Unexpected snapshot custody on fresh COPY'
    save('storage-custody.json', {'at': stamp(), 'volumes': sorted(volumes),
                                  'claims': sorted(claims), 'children': {}})


def controls():
    for label, value, resources, namespace in [
        (CAMPAIGN_LABEL, RUN, 'job,configmap,secret,serviceaccount,role,rolebinding', 'bench-control'),
        (CAMPAIGN_LABEL, RUN, 'clusterrole,clusterrolebinding,validatingadmissionpolicy,validatingadmissionpolicybinding', ''),
        ('nightscout.org/case-supervisor', RID, 'job,role,rolebinding,serviceaccount', 'bench-control'),
        ('nightscout.org/case-supervisor', RID, 'clusterrole,clusterrolebinding', ''),
        (RUN_LABEL, RID, 'clusterrole,clusterrolebinding', ''),
        ('app.kubernetes.io/name', 'prepull-' + RUN, 'daemonset', 'bench-control')
    ]:
        args = ['-n', namespace] if namespace else []
        cmd(K + args + ['delete', resources, '-l', label + '=' + value, '--ignore-not-found=true', '--wait=false'])
    for item in get('volumesnapshotcontents', '-l', RUN_LABEL + '=' + RID)['items']:
        assert item['spec']['deletionPolicy'] == 'Retain' and 'snapshotHandle' in item['spec']['source']
        cmd(K + ['delete', 'volumesnapshotcontent', item['metadata']['name'], '--wait=false'])
    label = 'case-cleanup-' + RID
    result = get('configmap', label, '-n', 'bench-control', '--ignore-not-found=true')
    if result:
        assert json.loads(result['data']['result'])['runId'] == RID
        cmd(K + ['-n', 'bench-control', 'delete', 'configmap', label])


if __name__ == '__main__':
    if not (D / 'armed.json').exists():
        sys.exit(0)
    if sys.argv[1:] == ['observe']:
        observe()
        sys.exit(0)
    if sys.argv[1:]:
        raise SystemExit('expected observe or no arguments')
    steps = [
        ('observe', observe), ('controls', controls),
        ('case', lambda: delete_namespace(NS, RUN_LABEL, RID)),
    ] + ([('store', lambda: delete_namespace(C['storeNamespace'], 'lane', C['ownerLabel']))] if C['storeNamespace'] else [])
    result = {}
    for name, operation in steps:
        try:
            operation()
            result[name] = 'done'
        except Exception as err:
            result[name] = str(err)[:400]
        save('close-resources.json', {'at': stamp(), 'steps': result})
    sys.exit(any(v != 'done' for v in result.values()))
