"""The prepaid target: store resources on named nodes, and the request fit of a rendered case against them.

No provider pool is created or retired. The fit reads (`kubectl get nodes`, `get pods -A`) and creates nothing.
The same run sequence serves a kind target (a local kind context): the store is not pinned, its class comes from the
case file, there is no request fit, and absence counts pods on every node of the cluster.
"""
from collections import defaultdict
import copy
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'm7-joined')]

import case_file

HOST = case_file.HOST_LABEL
STORE_LABEL = 'nightscout.org/campaign'


def store_resources(case):
    """The transient SeaweedFS evidence store in the case's store namespace, pinned to the store node."""
    t = case['target']
    ns = t['storeNamespace']
    pinned = {'nodeSelector': {HOST: t['nodes'][t['placement']['store']]}} if t['kind'] == 'prepaid' else {}
    labels = {STORE_LABEL: case['campaign']}
    capacity = (case.get('store') or {}).get('capacityGiB', 32)
    return [
        {'apiVersion': 'v1', 'kind': 'PersistentVolumeClaim', 'metadata': {'name': 's3-data', 'namespace': ns, 'labels': labels},
         'spec': {'accessModes': ['ReadWriteOnce'], 'storageClassName': t.get('storeStorageClass', 'do-block-storage'),
                  'resources': {'requests': {'storage': '%dGi' % capacity}}}},
        {'apiVersion': 'apps/v1', 'kind': 'Deployment', 'metadata': {'name': 's3', 'namespace': ns, 'labels': labels},
         'spec': {'replicas': 1, 'strategy': {'type': 'Recreate'}, 'selector': {'matchLabels': {'app': 's3'}},
                  'template': {'metadata': {'labels': {'app': 's3'}}, 'spec': {
                      **pinned,
                      'containers': [{'name': 'weed', 'image': 'chrislusf/seaweedfs:3.97',
                                      'args': ['server', '-dir=/data', '-s3', '-s3.port=8333', '-s3.config=/etc/s3/s3.json'],
                                      'ports': [{'containerPort': 8333}],
                                      'resources': {'requests': {'cpu': '200m', 'memory': '512Mi'}},
                                      'volumeMounts': [{'name': 'conf', 'mountPath': '/etc/s3'}, {'name': 'data', 'mountPath': '/data'}]}],
                      'volumes': [{'name': 'conf', 'secret': {'secretName': 's3conf'}},
                                  {'name': 'data', 'persistentVolumeClaim': {'claimName': 's3-data'}}]}}}},
        {'apiVersion': 'v1', 'kind': 'Service', 'metadata': {'name': 's3', 'namespace': ns, 'labels': labels},
         'spec': {'selector': {'app': 's3'}, 'ports': [{'port': 8333, 'targetPort': 8333}]}},
    ]


def pod_budget(pod):
    import kube_adapter as k
    pod = copy.deepcopy(pod)
    for c in [*pod.get('initContainers', ()), *pod['containers']]:
        requests = c.setdefault('resources', {}).setdefault('requests', {})
        for name in ('cpu', 'memory', 'ephemeral-storage'):
            requests.setdefault(name, '0')
    result = k.resource_budget.pod_budget(pod, 'requests-v1', k.need)
    return result['millicpus'], result['memoryBytes']


def allowed_nodes(pod, nodes):
    """The named nodes a pod may land on: nodeName, hostname selector, or hostname In-affinity; None when unconstrained."""
    if pod.get('nodeName'):
        return {pod['nodeName']} & set(nodes)
    allowed = None
    selector = (pod.get('nodeSelector') or {}).get(HOST)
    if selector:
        allowed = {selector}
    terms = (((pod.get('affinity') or {}).get('nodeAffinity') or {}).get('requiredDuringSchedulingIgnoredDuringExecution') or {}).get('nodeSelectorTerms') or []
    for term in terms:
        for expr in term.get('matchExpressions', ()):
            if expr['key'] == HOST and expr['operator'] == 'In':
                allowed = set(expr['values']) if allowed is None else allowed & set(expr['values'])
    return None if allowed is None else allowed & set(nodes)


def planned(out, case, m=None, nodes=None):
    """(name, millicpus, memoryBytes, allowed nodes or None) for every pod the case would run, replicas expanded: the
    rendered stages, the controller Job, the evidence store, the fresh COPY Job and the connector actors (upstream and
    scorer Deployments, which the controller applies at load with the inventory's shared placement). `nodes` are the
    node names to fit over: the case's two named nodes on a prepaid target, the cluster's nodes on a kind target."""
    out = Path(out)
    m = m or json.loads((out/'campaign.json').read_bytes())
    prepaid = case['target']['kind'] == 'prepaid'
    nodes = set(nodes) if nodes is not None else {case['target']['nodes'][k] for k in ('big', 'small')}
    run = out/('%s-%s-a1' % (m['campaign'], case['caseName']))
    docs = [json.loads(p.read_bytes()) for p in sorted((run/'stages').glob('*.json'))]
    docs.append(json.loads((out/'controller-render.json').read_bytes()))
    docs.append({'items': store_resources(case)})
    docs.append({'items': connector_actors(run)})
    rows = []
    for doc in docs:
        for item in doc['items']:
            if item['kind'] not in ('Job', 'Deployment', 'StatefulSet'):
                continue
            spec = item['spec']
            pod = spec['template']['spec']
            cpu, memory = pod_budget(pod)
            allowed = allowed_nodes(pod, nodes)
            rows += [(item['metadata']['name'] + ('-%d' % i if spec.get('replicas', 1) > 1 else ''), cpu, memory, allowed)
                     for i in range(spec.get('replicas', spec.get('parallelism', 1)))]
    fc = m['standard']['freshCopy']
    big = {case['target']['nodes'][case['target']['placement']['postgres']]} if prepaid else None
    rows.append(('fresh-copy(bulk-fixture)', fc['millicpu'], fc['memoryMiB'] * 2**20, big))
    return rows


def connector_actors(run):
    """The upstream and scorer objects the controller applies at load (execute.py -> connectors/stage.py), placed as
    stage.place_with places them from the rendered inventory; [] when the run has no connector tenants."""
    template = run/'native-run-template.json'
    c = json.loads(template.read_bytes()) if template.is_file() else {}
    if not c.get('connectors'):
        return []
    sys.path.insert(0, str(HERE/'connectors'))
    import connectors
    import stage
    inventory = json.loads((run/'inventory.json').read_bytes())
    objects = connectors.manifests(c.get('namespace', 'fit'), c['connectors']['image'], 0, {}, connectors.timing_of(c))
    stage.place_with(dict(inventory.get('placement') or {}, imagePullSecrets=inventory.get('imagePullSecrets') or []), objects)
    return [o for o in objects if o['kind'] == 'Deployment']


def schedulable_nodes(nodes_json):
    """Names of the Ready nodes a pod without tolerations may land on (a kind target's fit set)."""
    names = set()
    for row in nodes_json['items']:
        conditions = {c['type']: c['status'] for c in row['status']['conditions']}
        if conditions.get('Ready') == 'True' and not row['spec'].get('unschedulable') and not any(
                t['effect'] in ('NoSchedule', 'NoExecute') for t in row['spec'].get('taints') or ()):
            names.add(row['metadata']['name'])
    return names


def free_capacity(nodes_json, pods_json, names):
    """Allocatable minus the requests of every non-terminal pod already on each named node (millicpus, bytes)."""
    from resource_budget import quantity
    import kube_adapter as k
    used = defaultdict(lambda: (0, 0))
    for entry in pods_json['items']:
        if entry.get('status', {}).get('phase') in ('Failed', 'Succeeded'):
            continue
        node = entry['spec'].get('nodeName')
        if node in names:
            cpu, memory = pod_budget(entry['spec'])
            used[node] = (used[node][0] + cpu, used[node][1] + memory)
    free, detail = {}, {}
    for row in nodes_json['items']:
        name = row['metadata']['name']
        if name not in names:
            continue
        conditions = {c['type']: c['status'] for c in row['status']['conditions']}
        ready = conditions.get('Ready') == 'True' and not row['spec'].get('unschedulable') and not any(
            t['effect'] in ('NoSchedule', 'NoExecute') for t in row['spec'].get('taints', ()))
        cap = row['status']['allocatable']
        size = (quantity(cap['cpu'], True, k.need), quantity(cap['memory'], False, k.need))
        free[name] = (size[0] - used[name][0], size[1] - used[name][1])
        detail[name] = {'allocatable': {'millicpus': size[0], 'memoryBytes': size[1]},
                        'requestedByOthers': {'millicpus': used[name][0], 'memoryBytes': used[name][1]},
                        'free': {'millicpus': free[name][0], 'memoryBytes': free[name][1]}, 'schedulable': ready}
    missing = set(names) - set(free)
    if missing:
        raise ValueError('NODE_ABSENT:' + ','.join(sorted(missing)))
    return free, detail


def pack(rows, free):
    """An assignment of every pod to an allowed node within free capacity, or the pods left over by the best greedy order.
    Exact (backtracking) for the pod counts of a case."""
    order = sorted(rows, key=lambda r: -max(r[1] / max(1, max(v[0] for v in free.values())),
                                            r[2] / max(1, max(v[1] for v in free.values()))))
    best = {'placed': -1}

    def go(i, remaining, placed):
        if len(placed) > best['placed']:
            best.update(placed=len(placed), assignment=list(placed), remaining=dict(remaining))
        if i == len(order):
            return True
        name, cpu, memory, allowed = order[i]
        for node in sorted(remaining, key=lambda n: -remaining[n][0]):
            if allowed is not None and node not in allowed:
                continue
            if remaining[node][0] >= cpu and remaining[node][1] >= memory:
                remaining[node] = (remaining[node][0] - cpu, remaining[node][1] - memory)
                placed.append((name, node))
                if go(i + 1, remaining, placed):
                    return True
                placed.pop()
                remaining[node] = (remaining[node][0] + cpu, remaining[node][1] + memory)
        return False

    ok = go(0, dict(free), [])
    return ok, best


def fit(rows, free, detail):
    ok, best = pack(rows, free)
    need_cpu, need_mem = sum(r[1] for r in rows), sum(r[2] for r in rows)
    free_cpu, free_mem = sum(v[0] for v in free.values()), sum(v[1] for v in free.values())
    report = {'verdict': 'FIT' if ok else 'NO-FIT', 'nodes': detail,
              'requested': {'millicpus': need_cpu, 'memoryBytes': need_mem, 'pods': len(rows)},
              'free': {'millicpus': free_cpu, 'memoryBytes': free_mem},
              'deficit': {'millicpus': max(0, need_cpu - free_cpu), 'memoryBytes': max(0, need_mem - free_mem)},
              'pods': [{'pod': r[0], 'millicpus': r[1], 'memoryBytes': r[2],
                        'allowed': sorted(r[3]) if r[3] is not None else 'unconstrained'} for r in rows]}
    if ok:
        report['placement'] = best['assignment']
    else:
        report['cannotFitAlone'] = [r[0] for r in rows if not any(
            (r[3] is None or n in r[3]) and free[n][0] >= r[1] and free[n][1] >= r[2] for n in free)]
        report['unconstrained'] = [r[0] for r in rows if r[3] is None]
    return report


# ---------------------------------------------------------------- the live run (prepaid only)

PV_RELEASE_SECONDS, PV_POLL_SECONDS = 300, 10
CONTROL_KINDS = 'jobs,pods,configmaps,secrets,serviceaccounts,roles,rolebindings'
CLUSTER_KINDS = 'clusterroles,clusterrolebindings,validatingadmissionpolicies,validatingadmissionpolicybindings'


class Absent(RuntimeError):
    pass


class Runner:
    """kubectl and campaign.py calls of one prepaid run; `sh(argv, data=None, env=None)` returns stdout and raises on failure."""

    def __init__(self, case, out, context, sh, *, sleep=None, clock=None):
        import time
        self.case, self.out, self.context = case, Path(out), context
        self.sh, self.sleep, self.clock = sh, sleep or time.sleep, clock or time.monotonic
        self.manifest = self.out/'campaign.json'
        self.m = json.loads(self.manifest.read_bytes())
        self.run_id = '%s-%s-a1' % (case['campaign'], case['caseName'])
        self.store_ns = case['target']['storeNamespace']

    def kube(self, *args, data=None):
        return self.sh(['kubectl', '--context', self.context, '--request-timeout=60s', *args], data=data)

    def campaign(self, action, *extra, env=None):
        return self.sh([sys.executable, '-B', str(HERE/'campaign.py'), action, str(self.manifest), *extra], env=env)

    def existing(self):
        """Objects of this run that exist now: the store namespace, the run namespace, the control objects."""
        found = []
        for ns in (self.store_ns, 'ns-synth-' + self.run_id):
            if self.kube('get', 'namespace', ns, '--ignore-not-found', '-o', 'name').strip():
                found.append('namespace/' + ns)
        return found

    def absence(self):
        """Verified absence: the run and store namespaces, their claims and volumes, and the campaign census."""
        left = self.existing()
        pv = json.loads(self.kube('get', 'pv', '-o', 'json') or '{"items":[]}')['items']
        names = {self.store_ns, 'ns-synth-' + self.run_id}
        left += ['pv/' + p['metadata']['name'] for p in pv if (p['spec'].get('claimRef') or {}).get('namespace') in names]
        left += ['pod/' + p for p in self.pods_on_nodes() if p not in self.baseline]
        # The campaign's control objects: a refused close leaves them (kind rehearsal, 2026-11-26).
        label = 'nightscout.org/campaign=' + self.case['campaign']
        for kinds, scope in ((CONTROL_KINDS, ('-n', 'bench-control')), (CLUSTER_KINDS, ())):
            raw = self.kube(*scope, 'get', kinds, '-l', label, '-o', 'name') or ''
            left += [line.strip() for line in raw.splitlines() if line.strip()]
        return left

    baseline = ()

    def pods_on_nodes(self):
        t = self.case['target']
        names = {t['nodes'][k] for k in ('big', 'small')} if t['kind'] == 'prepaid' else None
        items = json.loads(self.kube('get', 'pods', '-A', '-o', 'json'))['items']
        return sorted('%s/%s' % (p['metadata']['namespace'], p['metadata']['name']) for p in items
                      if (names is None or p['spec'].get('nodeName') in names) and p.get('status', {}).get('phase') not in ('Succeeded', 'Failed'))

    def preflight(self, fit_report):
        kind = self.case['target']['kind']
        if kind == 'kind':
            if not self.context.startswith('kind-') or fit_report['verdict'] != 'NOT-APPLICABLE':
                raise Absent('KIND_TARGET_NEEDS_KIND_CONTEXT')
        elif fit_report['verdict'] != 'FIT':
            raise Absent('REQUEST_FIT_REFUSED:' + fit_report['verdict'])
        left = self.existing()
        if left:
            raise Absent('NOT_EMPTY_AT_START:' + ','.join(left))
        if self.m['nodePools']:
            raise Absent('PREPAID_CREATES_NO_PROVIDER_POOLS')


def run(case, out, context, sh, fit_report, *, store_env, forward=None, poll_seconds=30, sleep=None, clock=None):
    """Create the store and controller on the two named nodes, wait for the case to seal, collect, close, and verify
    absence. Retirement always runs. Returns the absence record; raises Absent when anything of this run remains."""
    r = Runner(case, out, context, sh, sleep=sleep, clock=clock)
    r.preflight(fit_report)
    r.baseline = tuple(r.pods_on_nodes())
    record = {'case': case['name'], 'runId': r.run_id, 'steps': []}
    step = lambda name: record['steps'].append(name)
    try:
        step('store namespace')
        r.kube('create', 'namespace', r.store_ns)
        r.kube('label', 'namespace', r.store_ns, 'lane=%s' % case['campaign'], '--overwrite')
        step('store')
        conf = {'identities': [{'name': case['campaign'], 'credentials': [{'accessKey': store_env['NS_EVIDENCE_ACCESS_KEY'],
                'secretKey': store_env['NS_EVIDENCE_SECRET_KEY']}], 'actions': ['Admin', 'Read', 'List', 'Tagging', 'Write']}]}
        r.kube('apply', '-f', '-', data=json.dumps({'apiVersion': 'v1', 'kind': 'Secret', 'type': 'Opaque',
               'metadata': {'name': 's3conf', 'namespace': r.store_ns, 'labels': {'nightscout.org/campaign': case['campaign']}},
               'data': {'s3.json': __import__('base64').b64encode(json.dumps(conf).encode()).decode()}}))
        for obj in store_resources(case):
            r.kube('apply', '-f', '-', data=json.dumps(obj))
        r.kube('-n', r.store_ns, 'rollout', 'status', 'deployment/s3', '--timeout=240s')
        step('pull secret')
        source = case['target']['pullSecretSource']
        if not r.kube('get', 'namespace', 'bench-control', '--ignore-not-found', '-o', 'name').strip():
            r.kube('create', 'namespace', 'bench-control')
        secret = json.loads(r.kube('-n', source['namespace'], 'get', 'secret', source['name'], '-o', 'json'))
        secret['metadata'] = {'name': r.m['pullSecret'], 'namespace': 'bench-control', 'labels': {'nightscout.org/campaign': case['campaign']}}
        r.kube('apply', '-f', '-', data=json.dumps(secret))
        if forward:
            forward.start()
        step('apply controller')
        r.campaign('apply', '--context', context, '--create-bucket', env=store_env)
        step('wait for seal')
        deadline = r.clock() + r.m['caseDeadlineSeconds'] + 900
        status = None
        while r.clock() < deadline:
            status = (json.loads(r.campaign('status', '--context', context, env=store_env) or '{}')).get(case['caseName'])
            if status and status.get('state') in ('scored', 'failed', 'UNMEASURED'):
                break
            r.sleep(poll_seconds)
        record['finalStatus'] = status
        step('collect')
        collected = json.loads(r.campaign('collect', '--out', str(Path(out)/'collected'), env=store_env) or '{}')
        (Path(out)/'collect-report.json').write_text(json.dumps(collected, indent=1) + '\n')
        record['collectKept'] = collected.get('kept', [])
        step('close')
        census = json.loads(r.campaign('close', '--context', context, env=store_env) or '{}')
        record['census'] = census
        if census and not census.get('empty', False):
            record['censusRemaining'] = census.get('billable')
    finally:
        if forward:
            forward.stop()
        step('retire')
        try:
            r.kube('delete', 'namespace', 'ns-synth-' + r.run_id, '--ignore-not-found', '--wait=true', '--timeout=170s')
        finally:
            r.kube('delete', 'namespace', r.store_ns, '--ignore-not-found', '--wait=true', '--timeout=170s')
        left = r.absence()
        # DigitalOcean deletes a released claim's volume after the namespace is gone; the PV can outlive the delete by
        # about a minute (KP prepaid runs, 2026-11-29). Only volumes get a bounded re-read; anything else fails now.
        for _ in range(PV_RELEASE_SECONDS // PV_POLL_SECONDS):
            if not left or not all(x.startswith('pv/') for x in left):
                break
            r.sleep(PV_POLL_SECONDS)
            left = r.absence()
        left += ['census:' + k for k in record.get('censusRemaining', {})]
        record['absence'] = {'remaining': left, 'verified': not left}
        (Path(out)/'absence.json').write_text(json.dumps(record, indent=1) + '\n')
    if left:
        raise Absent('NOT_ABSENT:' + ','.join(left))
    return record
