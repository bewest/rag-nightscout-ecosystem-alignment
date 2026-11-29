"""Render the two matched 1k read-latency arms for the two prepaid workers. Offline only.

Arm A is the current layout (core ea2ea0a52, deploy 2467d3a, the published 5k app image). Arm B is the lean
layout (core 22642341a by default) with deploy 071ac025d, which adds the explicit storage-key namespace to the
bootstrap, api and evaluator. Both arms use the same placement, requests, PostgreSQL settings, evaluator slices,
role set and the same tenant count; only the image, source commits and storageKeysNamespace differ.

    python3 -B prepare.py --out /mnt/data/nightscout-workspace/artifacts/p95-1k-matched-20261126 \
        [--arm-b-image registry...@sha256:...]

Writes <out>/arm-a and <out>/arm-b (inputs, manifest, inventory, fit) and <out>/offline-fit.json. Without
--arm-b-image the arm-B render carries a placeholder image and `ready: false`; execute.py refuses it.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

os.umask(0o077)
HERE = Path(__file__).resolve().parent
KUBE = HERE.parent
sys.path[:0] = [str(KUBE)]
import kube_adapter  # noqa: E402
import resource_budget  # noqa: E402

WORK = Path('/mnt/data/nightscout-workspace')
ART = WORK / 'artifacts'
JSONNET = ART / 'staging-k8s-environment-20261117/tools/jsonnet-0.21.0/jsonnet'
DEPLOY_REPO = Path(os.environ.get('P95_DEPLOY_REPO', WORK / 'worktrees/deploy/p95-1k-matched-20261126'))
BIG = 'bigger-tenant-runners-3jmrn8'
SMALL = 'additional-apps-3jmx4l'
PULL = 'k1-private-registry'
# Prepaid node allocatable as read from `kubectl get nodes -o json` (2026-11-26): 3890m / 6,568,224 Ki and
# 1900m / 3,074,892 Ki. Kubernetes writes memory in Ki, so the larger node is 6.26 GiB, not 6.4 GiB (an earlier
# version of this table read the figures as GiB and overstated it by about 146 MB). The constants are the exact
# quantities; `--nodes-json FILE` replaces them with a fresh read, parsed with the same exact parser the fit uses.
_SCALE = float(os.environ.get('P95_ALLOCATABLE_SCALE', '1'))  # control only: scale below 1 must turn the fit red


def allocatable_from(quantities):
    """{node: {'cpu': '3890m', 'memory': '6568224Ki'}} -> {node: millicpus, memoryBytes}, scaled by the control."""
    return {node: dict(millicpus=int(resource_budget.quantity(q['cpu'], True, kube_adapter.need) * _SCALE),
                       memoryBytes=int(resource_budget.quantity(q['memory'], False, kube_adapter.need) * _SCALE))
            for node, q in quantities.items()}


def allocatable_from_nodes(doc, names):
    """The named nodes' allocatable from a `kubectl get nodes -o json` document; refuses a missing node."""
    rows = {item['metadata']['name']: item['status']['allocatable'] for item in doc['items']}
    missing = [n for n in names if n not in rows]
    if missing:
        raise SystemExit('NODE_NOT_IN_READ ' + ' '.join(missing))
    return allocatable_from({n: rows[n] for n in names})


ALLOCATABLE = allocatable_from({BIG: dict(cpu='3890m', memory='6568224Ki'), SMALL: dict(cpu='1900m', memory='3074892Ki')})
LAST_LIVE_FIT = ART / 'bulk-fixture-20261125/prepaid/four1k/live-fit.json'
POSTGRES_IMAGE = ('registry.digitalocean.com/staget1pal0/multienv@sha256:'
                  '99bf5f7dead9dabe90c139e6260e69f41ecaf63985af8c2b088a236ce90cdd15')
ARM_A_IMAGE = ('registry.digitalocean.com/staget1pal0/nightscout-mt-qualification@sha256:'
               '255a97ac92338a752b477219bf4e3d03e46bcdedcfa25ad44feb3d2fd9da15eb')
PLACEHOLDER = 'registry.digitalocean.com/staget1pal0/nightscout-mt-qualification@sha256:' + '0' * 64
ARMS = {
    'arm-a': dict(core='ea2ea0a52e46e53fcf1beadf30c37680a4548f2e', deploy='2467d3a986385eda8634f4a5e8486e9226c42816',
                  storageKeysNamespace=None, layout='document-backed (current)'),
    'arm-b': dict(core='22642341ac632a1ed17f7b341e93bff6893937c7', deploy='071ac025d57e89e4087db2f3fe4fca1754fd95ca',
                  storageKeysNamespace='nsdemo_storagekeys', layout='lean entries and treatments'),
}
# The prepaid fixture lane's workload set: no realtime, UI or socket edge. Reads, writes and evaluator cycles
# need api, edge, admin (provisioning), tenant-admin (roster), evaluator, PostgreSQL and Vault.
ROLES = {'admin', 'api', 'edge', 'tenant-admin', 'evaluator', 'postgres', 'vault', 'provision', 'primer'}
# The in-namespace probe Pod (execute.py) on the larger worker, beside PostgreSQL. Counted in the measure phase.
PROBE = dict(cpu='100m', memory='192Mi', ephemeral='64Mi')


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def resources(cpu, memory, ephemeral='16Mi'):
    return {'requests': {'cpu': cpu, 'memory': memory, 'ephemeral-storage': ephemeral}}


def deploy_tree(commit, scratch):
    """git archive of the deploy commit; never a checkout in another session's worktree."""
    target = Path(scratch) / commit
    if not target.exists():
        target.mkdir(parents=True)
        archive = subprocess.run(['git', '-C', DEPLOY_REPO, 'archive', commit, 'bindings/kubernetes'],
                                 check=True, stdout=subprocess.PIPE).stdout
        subprocess.run(['tar', '-x', '-C', target], input=archive, check=True)
    return target


def inputs_for(arm, image):
    spec = ARMS[arm]
    select = lambda node: {'nodeSelector': {'kubernetes.io/hostname': node}}
    run_id = f'p95m-{arm}'
    inputs = {
        'namespace': f'ns-synth-{run_id}', 'runId': run_id, 'tenantCount': 1000, 'primerConcurrency': 16,
        'profile': 'existing-capacity', 'storage': {'mode': 'disposable', 'postgres': '24Gi'},
        'sourceCommit': spec['core'], 'imageDeployCommit': spec['deploy'],
        'images': {'app': image, 'postgres': POSTGRES_IMAGE}, 'provisionDeadlineSeconds': 2700,
        'placement': select(SMALL), 'placementByWorkload': {'postgres': select(BIG)},
        'imagePullSecrets': [{'name': PULL}], 'labMetrics': {'enabled': False},
        'bindingIdentity': 'alignment-p95-1k-matched-20261126',
        'slices': {'evaluator': 2, 'realtime': 1}, 'pools': {'api': 4},
        'evaluatorMemory': {'baseMiB': 512, 'perResidentMiB': 0, 'heapHeadroom': 1.5},
        # NS_METRICS on api and evaluator: per-phase evaluator histograms and process CPU for CPU per cycle.
        'roleEnv': {'evaluator': [{'name': 'NS_EVALUATOR_RESIDENT_MAX', 'value': '96'},
                                  {'name': 'NS_METRICS', 'value': 'true'}],
                    'api': [{'name': 'NS_METRICS', 'value': 'true'}]},
        'postgresSettings': {'shared_buffers': '768MB', 'maintenance_work_mem': '192MB',
                             'max_parallel_maintenance_workers': '2', 'max_wal_size': '12GB',
                             'checkpoint_timeout': '15min'},
        'resources': {'admin': resources('120m', '144Mi'), 'api': resources('125m', '240Mi'),
                      'evaluator': resources('250m', '640Mi'), 'tenant-admin': resources('75m', '96Mi'),
                      'provision': resources('100m', '128Mi'), 'primer': resources('45m', '80Mi'),
                      'postgres': resources('2100m', '3500Mi', '24Gi')},
    }
    if spec['storageKeysNamespace'] is not None:
        inputs['storageKeysNamespace'] = spec['storageKeysNamespace']
    return inputs


def render(inputs, tree):
    with tempfile.NamedTemporaryFile('w', suffix='.json') as handle:
        json.dump(inputs, handle)
        handle.flush()
        out = subprocess.check_output(
            [JSONNET, '-J', tree / 'bindings/kubernetes/lib', '--ext-code-file', f'inputs={handle.name}', '-e',
             'local b=import "ns/nightscout.libsonnet"; local x=b.new(std.extVar("inputs")); '
             'local f(v)=if std.isArray(v) then std.flattenArrays([f(y) for y in v]) '
             'else if !std.isObject(v) then [] else if std.objectHas(v,"apiVersion") && std.objectHas(v,"kind") '
             'then [v] else std.flattenArrays([f(v[k]) for k in std.objectFields(v)]); '
             '{inventory:x.inventory,items:f(x)}'])
    return json.loads(out)


def select(binding):
    objects, phases = [], {phase: {node: dict(millicpus=0, memoryBytes=0, ephemeralBytes=0) for node in (BIG, SMALL)}
                           for phase in ('bootstrap', 'serve', 'measure')}
    for obj in binding['items']:
        kind, name = obj['kind'], obj['metadata']['name']
        spec = obj.get('spec', {})
        assert kind not in ('PersistentVolumeClaim', 'PersistentVolume', 'VolumeSnapshot')
        assert spec.get('type') != 'LoadBalancer' and not spec.get('volumeClaimTemplates')
        if kind in ('Deployment', 'StatefulSet', 'Job'):
            if name not in ROLES:
                continue
            pod = spec['template']['spec']
            node = pod['nodeSelector']['kubernetes.io/hostname']
            need = resource_budget.pod_budget(pod, 'requests-v1', kube_adapter.need)
            stages = {'postgres': ('bootstrap', 'serve', 'measure'), 'vault': ('bootstrap', 'serve', 'measure'),
                      'provision': ('bootstrap',), 'primer': ('serve',)}.get(name, ('serve', 'measure'))
            for phase in stages:
                for key, amount in need.items():
                    phases[phase][node][key] += amount * spec.get('replicas', 1)
        objects.append(obj)
    q = lambda value, cpu: resource_budget.quantity(value, cpu, kube_adapter.need)
    probe = {'millicpus': q(PROBE['cpu'], True), 'memoryBytes': q(PROBE['memory'], False),
             'ephemeralBytes': q(PROBE['ephemeral'], False)}
    for key, amount in probe.items():
        phases['measure'][BIG][key] += amount
    total = {node: {key: max(phase[node][key] for phase in phases.values()) for key in phases['serve'][node]}
             for node in (BIG, SMALL)}
    return objects, phases, total


def env_of(objects, kind, name, container, init=False):
    obj, = (o for o in objects if o['kind'] == kind and o['metadata']['name'] == name)
    pod = obj['spec']['template']['spec']
    rows = [c for c in pod.get('initContainers' if init else 'containers', []) if c['name'] == container]
    return {row['name']: row.get('value') for row in rows[0]['env']} if rows else None


def digest(items):
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--arm-b-image', default=None)
    cli.add_argument('--arm-b-core', default=ARMS['arm-b']['core'],
                     help='lean core commit baked into the arm-B image (default the briefed freeze 22642341a; '
                          'the join head for the one qualification)')
    cli.add_argument('--arm-b-deploy', default=ARMS['arm-b']['deploy'],
                     help='deploy commit for arm B; it must carry the storage-key namespace (071ac025d or a '
                          'descendant such as the J6 pin aea80557)')
    cli.add_argument('--nodes-json', type=Path, default=None,
                     help='a fresh read-only `kubectl get nodes -o json`; allocatable of the two prepaid nodes is taken from it')
    args = cli.parse_args()
    if args.nodes_json:
        ALLOCATABLE.update(allocatable_from_nodes(json.loads(args.nodes_json.read_bytes()), (BIG, SMALL)))
    ARMS['arm-b']['core'] = args.arm_b_core
    ARMS['arm-b']['deploy'] = args.arm_b_deploy
    images = {'arm-a': ARM_A_IMAGE, 'arm-b': args.arm_b_image or PLACEHOLDER}
    live = json.loads(LAST_LIVE_FIT.read_bytes())
    report = {'allocatable': ALLOCATABLE, 'allocatableSource': str(args.nodes_json) if args.nodes_json else 'constants (2026-11-26 read)',
              'basis': 'requests only; available = the fixture lane four1k preflight read of both workers '
                       '(2026-11-25, before that arm applied). execute.py re-reads the workers live before applying.',
              'lastLiveRead': str(LAST_LIVE_FIT), 'arms': {}}
    with tempfile.TemporaryDirectory() as scratch:
        renders = {}
        for arm in ARMS:
            inputs = inputs_for(arm, images[arm])
            tree = deploy_tree(ARMS[arm]['deploy'], scratch)
            binding = render(inputs, tree)
            objects, phases, total = select(binding)
            renders[arm] = objects
            folder = args.out / arm
            folder.mkdir(parents=True, exist_ok=True)
            write(folder / 'inputs.json', inputs)
            write(folder / 'manifest.json', dict(apiVersion='v1', kind='List', items=objects))
            write(folder / 'inventory.json', binding['inventory'])
            # The four1k preflight read the workers before that arm applied anything (execute.live_fit precedes run).
            fit = {}
            for node in (BIG, SMALL):
                available = {k: live[node]['available'][k] for k in total[node]}
                fit[node] = {'availableAtLastRead': available, 'requests': total[node],
                             'slack': {k: available[k] - total[node][k] for k in total[node]}}
            allocatable_slack = {node: {k: ALLOCATABLE[node][k] - total[node][k] for k in ALLOCATABLE[node]} for node in (BIG, SMALL)}
            ready = images[arm] != PLACEHOLDER
            write(folder / 'fit.json', dict(requested=total, phases=phases, tenants=1000, fit=fit, ready=ready,
                                            image=images[arm], source=ARMS[arm],
                                            basis='Peak of bootstrap, serve and measure (probe Pod on the larger worker).'))
            env = {'bootstrap': env_of(objects, 'Job', 'provision', 'bootstrap', init=True),
                   'api': env_of(objects, 'Deployment', 'api', 'api'),
                   'evaluator': env_of(objects, 'StatefulSet', 'evaluator', 'evaluator')}
            keys = {role: (rows or {}).get('NS_STORAGE_KEYS_NAMESPACE') for role, rows in env.items()}
            report['arms'][arm] = {'ready': ready, 'image': images[arm], 'source': ARMS[arm], 'objects': len(objects),
                                   'manifestSha256': digest(objects), 'storageKeysEnv': keys,
                                   'fits': all(v >= 0 for n in fit.values() for v in n['slack'].values()),
                                   'fit': fit, 'allocatableSlack': allocatable_slack,
                                   'fitsAllocatable': all(v >= 0 for n in allocatable_slack.values() for v in n.values())}
            print(arm, 'objects', len(objects), 'ready', ready, 'keys', keys, 'fits(last live read)', report['arms'][arm]['fits'], 'fits(allocatable)', report['arms'][arm]['fitsAllocatable'], json.dumps(allocatable_slack))
        # Control: the arm-A inputs rendered with the arm-B deploy tree are byte-identical (the patch is inert when
        # storageKeysNamespace is null), and arm B rendered with the pinned deploy tree carries no namespace.
        a_on_b = select(render(inputs_for('arm-a', images['arm-a']), deploy_tree(ARMS['arm-b']['deploy'], scratch)))[0]
        b_inputs = inputs_for('arm-b', images['arm-b'])
        b_on_a = select(render(b_inputs, deploy_tree(ARMS['arm-a']['deploy'], scratch)))[0]
        report['controls'] = {
            'armAInputsOnArmBDeployIdentical': digest(a_on_b) == digest(renders['arm-a']),
            'armBInputsOnPinnedDeployBootstrapKeys': (env_of(b_on_a, 'Job', 'provision', 'bootstrap', init=True) or {})
            .get('NS_STORAGE_KEYS_NAMESPACE'),
            'armBInputsOnPinnedDeployApiKeys': (env_of(b_on_a, 'Deployment', 'api', 'api') or {}).get('NS_STORAGE_KEYS_NAMESPACE'),
            'differingObjects': sorted({o['kind'] + '/' + o['metadata']['name'] for o in renders['arm-a']} ^
                                       {o['kind'] + '/' + o['metadata']['name'] for o in renders['arm-b']}),
        }
        both = {node: {k: sum(report['arms'][a]['fit'][node]['requests'][k] for a in ARMS) for k in ALLOCATABLE[node]} for node in (BIG, SMALL)}
        report['bothArmsAtOnce'] = {'requests': both, 'fitsAllocatable': all(ALLOCATABLE[n][k] >= both[n][k] for n in both for k in both[n])}
        print('controls', json.dumps(report['controls']))
        print('both arms at once fit allocatable:', report['bothArmsAtOnce']['fitsAllocatable'])
    write(args.out / 'offline-fit.json', report)


if __name__ == '__main__':
    main()
