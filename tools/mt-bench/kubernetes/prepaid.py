"""The prepaid target: store resources on named nodes, and the request sum of a rendered case against their allocatable.

No provider pool is created or retired. The fit reads (`kubectl get nodes`, `get pods -A`) and creates nothing; it is a
report and never refuses a run (brief H4/K4 rev 3, step 2).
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
import evidence_bucket

HOST = case_file.HOST_LABEL
STORE_LABEL = 'nightscout.org/campaign'


def store_resources(case):
    """The transient SeaweedFS evidence store in the case's store namespace, pinned to the store node. None for a case
    whose evidence goes to an external bucket (evidence_bucket.py)."""
    if evidence_bucket.of_case(case) is not None:
        return []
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


# Jobs that run through the load and so hold their requests beside the serving pods: the load driver (stage `k6`) and the
# campaign controller (controller-render.json). The fresh COPY restore (`bulk-fixture`) is counted too, on PostgreSQL's
# node: the serving roles are up while it runs (R6-SHAKEOUT attempt 1, 2026-12-01: its 800m request found 537m free on
# that node and stayed Pending). Every other Job (provision, primer, connector entry) has finished before the serving
# roles hold their requests together with the load, and the fit does not count it.
RUNNING_JOBS = frozenset({'k6'})
# The stated headroom: the share of allocatable the steady pods should leave unrequested on the target. Reported only.
HEADROOM_SHARE = 0.2


def _case_docs(out, case, m):
    out = Path(out)
    run = out/('%s-%s-a1' % (m['campaign'], case['caseName']))
    docs = [(False, json.loads(p.read_bytes())) for p in sorted((run/'stages').glob('*.json'))]
    docs.append((True, json.loads((out/'controller-render.json').read_bytes())))
    docs.append((False, {'items': store_resources(case)}))
    docs.append((False, {'items': connector_actors(run)}))
    return docs


def planned(out, case, m=None, nodes=None):
    """(name, millicpus, memoryBytes, allowed nodes or None) for every pod the case holds during its load, replicas
    expanded: every Deployment and StatefulSet of the rendered stages, the evidence store and the connector actors (upstream
    and scorer, which the controller applies at load with the inventory's shared placement), the load driver Job and the
    controller Job. Jobs that finish before the load (finished_jobs) are not counted. `nodes` are the node names to fit
    over: the case's two named nodes on a prepaid target, the cluster's nodes on a kind target."""
    m = m or json.loads((Path(out)/'campaign.json').read_bytes())
    nodes = set(nodes) if nodes is not None else {case['target']['nodes'][k] for k in ('big', 'small')}
    rows = []
    for controller, doc in _case_docs(out, case, m):
        for item in doc['items']:
            if item['kind'] not in ('Job', 'Deployment', 'StatefulSet'):
                continue
            if item['kind'] == 'Job' and not controller and item['metadata']['name'] not in RUNNING_JOBS:
                continue
            spec = item['spec']
            pod = spec['template']['spec']
            cpu, memory = pod_budget(pod)
            allowed = allowed_nodes(pod, nodes)
            rows += [(item['metadata']['name'] + ('-%d' % i if spec.get('replicas', 1) > 1 else ''), cpu, memory, allowed)
                     for i in range(spec.get('replicas', spec.get('parallelism', 1)))]
    fresh = (m.get('standard') or {}).get('freshCopy')
    if fresh:
        t = case['target']
        pinned = {t['nodes'][t['placement']['postgres']]} & nodes if t['kind'] == 'prepaid' else None
        rows.append(('fresh-copy(bulk-fixture)', int(fresh['millicpu']), int(fresh['memoryMiB']) * 2**20, pinned))
    return rows


def finished_jobs(out, case, m=None):
    """Names of the case's Jobs that finish before the serving roles and the load hold their requests: not counted."""
    m = m or json.loads((Path(out)/'campaign.json').read_bytes())
    names = [item['metadata']['name'] for controller, doc in _case_docs(out, case, m) if not controller
             for item in doc['items'] if item['kind'] == 'Job' and item['metadata']['name'] not in RUNNING_JOBS]
    return names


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


def fit(rows, detail, excluded=()):
    """Requests summed against allocatable, with the stated headroom. DETAIL is free_capacity's per-node record
    (allocatable, requested by pods already there). A report: `verdict` is always REPORTED; nothing here refuses a run."""
    alloc = [sum(d['allocatable'][k] for d in detail.values()) for k in ('millicpus', 'memoryBytes')]
    others = [sum(d['requestedByOthers'][k] for d in detail.values()) for k in ('millicpus', 'memoryBytes')]
    need = [sum(r[1] for r in rows), sum(r[2] for r in rows)]
    room = [a - o - n for a, o, n in zip(alloc, others, need)]
    share = [round(r / a, 4) if a else None for r, a in zip(room, alloc)]
    keys = ('millicpus', 'memoryBytes')
    return {'verdict': 'REPORTED', 'nodes': detail,
            'allocatable': dict(zip(keys, alloc)), 'requestedByOthers': dict(zip(keys, others)),
            'requested': {'millicpus': need[0], 'memoryBytes': need[1], 'pods': len(rows)},
            'headroom': dict(zip(keys, room)), 'headroomShare': dict(zip(keys, share)),
            'statedHeadroomShare': HEADROOM_SHARE,
            'withinStatedHeadroom': {k: v is not None and v >= HEADROOM_SHARE for k, v in zip(keys, share)},
            'notCounted': {'finishedJobs': sorted(excluded)},
            'largerThanEveryAllowedNode': [r[0] for r in rows if not any(
                (r[3] is None or n in r[3]) and d['allocatable']['millicpus'] >= r[1] and d['allocatable']['memoryBytes'] >= r[2]
                for n, d in detail.items())],
            'pinnedByNode': {n: {'millicpus': sum(r[1] for r in rows if r[3] == {n}),
                                 'memoryBytes': sum(r[2] for r in rows if r[3] == {n}),
                                 'free': d['free'],
                                 'leftAfterPinned': {'millicpus': d['free']['millicpus'] - sum(r[1] for r in rows if r[3] == {n}),
                                                     'memoryBytes': d['free']['memoryBytes'] - sum(r[2] for r in rows if r[3] == {n})}}
                             for n, d in detail.items()},
            'pods': [{'pod': r[0], 'millicpus': r[1], 'memoryBytes': r[2],
                      'allowed': sorted(r[3]) if r[3] is not None else 'unconstrained'} for r in rows]}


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
        self.store_ns = case['target'].get('storeNamespace')   # None: evidence goes to an external bucket
        self.external = evidence_bucket.of_case(case) is not None
        self.store_env = None   # set by run/stop: the workstation's store environment (external bucket: its admin key)

    def kube(self, *args, data=None):
        return self.sh(['kubectl', '--context', self.context, '--request-timeout=60s', *args], data=data)

    def campaign(self, action, *extra, env=None):
        return self.sh([sys.executable, '-B', str(HERE/'campaign.py'), action, str(self.manifest), *extra], env=env)

    def existing(self):
        """Objects of this run that exist now: the store namespace, the run namespace, the control objects."""
        found = []
        for ns in filter(None, (self.store_ns, 'ns-synth-' + self.run_id)):
            if self.kube('get', 'namespace', ns, '--ignore-not-found', '-o', 'name').strip():
                found.append('namespace/' + ns)
        return found

    def absence(self):
        """Verified absence: the run and store namespaces, their claims and volumes, and the campaign census."""
        left = self.existing()
        pv = json.loads(self.kube('get', 'pv', '-o', 'json') or '{"items":[]}')['items']
        names = {self.store_ns, 'ns-synth-' + self.run_id} - {None}
        left += ['pv/' + p['metadata']['name'] for p in pv if (p['spec'].get('claimRef') or {}).get('namespace') in names]
        # On a shared prepaid cluster only this run's namespaces count: other owners' Pods on the named nodes come and
        # go (R6-SHAKEOUT attempt 5: a DaemonSet Pod in `default` recreated mid-run was reported as ours and cut the
        # volume re-read short). A kind cluster is the lane's own, so any new Pod there still counts.
        shared = self.case['target']['kind'] == 'prepaid'
        left += ['pod/' + p for p in self.pods_on_nodes() if p not in self.baseline and (not shared or p.split('/', 1)[0] in names)]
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
        left = self.existing()
        if left:
            raise Absent('NOT_EMPTY_AT_START:' + ','.join(left))
        if self.m['nodePools']:
            raise Absent('PREPAID_CREATES_NO_PROVIDER_POOLS')


def verdict(case, out, collect=None):
    """The run's C5(1) verdict (k_receipt.collected) over the collected attempt, after retirement: it reads only the
    collected evidence. A run with nothing collected, or a receipt that cannot be built, is UNMEASURED."""
    import k_receipt
    attempt = Path(out) / 'collected' / case['caseName'] / 'attempt-1'
    if not (attempt / 'SEAL.json').is_file():
        return {'verdict': 'UNMEASURED', 'reason': 'no collected attempt'}
    try:
        receipt = (collect or k_receipt.collected)(attempt, case)
    except Exception as error:   # a receipt that cannot be built is a gap, never a pass
        return {'verdict': 'UNMEASURED', 'reason': type(error).__name__ + ': ' + str(error)[:200]}
    return {'verdict': receipt['verdict'], 'receipt': str(attempt / 'k-receipt.json'), 'lines': k_receipt.lines(receipt)}


def node_loss_actor(case, r, store_env, out, stop, store=None):
    """The node-loss run's pods mode on the shared cluster (node_loss.Actor): on the controller's armed marker, delete only
    this run's serving-role pods on one of the case's named nodes (normal delete), and record node-loss-event.json."""
    import threading
    import node_loss
    if store is None:
        from evidence_store import Store
        store = Store(store_env['NS_EVIDENCE_ENDPOINT'], store_env['NS_EVIDENCE_BUCKET'], store_env['NS_EVIDENCE_ACCESS_KEY'],
                      store_env['NS_EVIDENCE_SECRET_KEY'], timeout=10)
    key = node_loss.marker_key(case['campaign'], case['caseName'])

    def marker():
        try:
            return json.loads(store.get(key))
        except Exception:
            return None

    def save(doc):
        (Path(out) / node_loss.EVENT).write_text(json.dumps(doc, indent=1) + '\n')
    actor = node_loss.Actor({k: v for k, v in case['nodeLoss'].items() if k != 'snapshot'},
                            kube=lambda argv: r.kube(*argv), marker=marker, save=save, namespace='ns-synth-' + r.run_id,
                            store_namespace=r.store_ns, eligible=set(case['target']['nodes'].values()), stop=stop)
    thread = threading.Thread(target=actor.run, daemon=True)
    thread.start()
    return thread


def node_loss_verdict(case, out):
    """The node-loss receipt (node_loss.receipt) over the collected attempt and the run's own k-receipt.json."""
    import node_loss
    attempt = Path(out) / 'collected' / case['caseName'] / 'attempt-1'
    event_file = Path(out) / node_loss.EVENT
    try:
        event = json.loads(event_file.read_bytes()) if event_file.is_file() else None
        run_receipt = json.loads((attempt / 'k-receipt.json').read_bytes()) if (attempt / 'k-receipt.json').is_file() else None
        doc = node_loss.receipt(attempt, case, event, run_receipt)
    except Exception as error:   # a receipt that cannot be built is a gap, never a pass
        return {'verdict': 'UNMEASURED', 'reason': type(error).__name__ + ': ' + str(error)[:200]}
    return {'verdict': doc['verdict'], 'receipt': str(attempt / node_loss.RECEIPT), 'lines': node_loss.lines(doc)}


from evidence_store import BACKOFF   # the one back-off (evidence_store.py): status polling here, rehearse.Forward.hold, the controller's store


class LeftForResume(Absent):
    """The run is live and was left in place: a failure after the controller's apply is not a reason to retire it."""


def window(m):
    """The run's own deadline after its apply: the case deadline plus a collection margin."""
    return m['caseDeadlineSeconds'] + 900


def deadline_left(out, m, wall=None):
    """Seconds left of the run's deadline as recorded at its apply (resume-state.json `deadlineEpoch`); the whole window
    when nothing is recorded (an OUT written before the deadline was recorded)."""
    import time
    try:
        epoch = json.loads((Path(out)/'resume-state.json').read_text())['deadlineEpoch']
    except (OSError, ValueError, KeyError):
        return window(m)
    return max(0.0, epoch - (wall or time.time)())


def retire(r, record, out):
    """Delete the run and store namespaces and verify absence (absence.json). Returns what remains."""
    record['steps'].append('retire')
    try:
        r.kube('delete', 'namespace', 'ns-synth-' + r.run_id, '--ignore-not-found', '--wait=true', '--timeout=170s')
    finally:
        if r.store_ns:
            r.kube('delete', 'namespace', r.store_ns, '--ignore-not-found', '--wait=true', '--timeout=170s')
        if r.external and r.store_env:
            # The campaign's own bucket and key (ruling 2026-12-04): close removed both after a verified collect. On
            # any other path (deadline, stop, a failed collect) the key is revoked and the bucket kept with all its
            # evidence (Amendment 2): retainedForCollection, retired later by `campaign.py collect` + `close`.
            try:
                record['evidenceBucket'] = evidence_bucket.retain(r.m['store'], r.store_env)
            except Exception as error:   # absence below reports the key or bucket that remains
                record['evidenceBucket'] = {'error': str(error)[:300]}
    left = r.absence()
    if r.external and r.store_env:
        extra, kept = evidence_bucket.accounted(r.m['store'], r.store_env)
        left += extra
        record['retainedForCollection'] = kept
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
    return left


def sealed_in_store(r, out, context, store_env):
    """The resume of a run whose run namespace is gone (the campaign's supervisor deleted it after the controller was
    lost) but which was left for resume at `collect`, with its store namespace and a sealed attempt in the store (SOAK
    s6, 2026-12-06). Returns the case's final status as the store holds it; refuses RESUME_RUN_NOT_STARTED otherwise."""
    try:
        left = json.loads((Path(out)/'left-for-resume.json').read_text())['leftForResume']
    except (OSError, ValueError, KeyError, TypeError):
        left = None
    if not left or left.get('step') != 'collect' or r.external or not r.existing():
        raise Absent('RESUME_RUN_NOT_STARTED')
    status = (json.loads(r.campaign('status', '--context', context, env=store_env) or '{}')).get(r.case['caseName'])
    if not status or status.get('state') not in ('scored', 'failed', 'UNMEASURED') or \
            not any(a.get('sealed') for a in status.get('attempts') or ()):
        raise Absent('RESUME_RUN_NOT_STARTED: no sealed attempt in the store')
    return status


def run(case, out, context, sh, fit_report, *, store_env, poll_seconds=30, sleep=None, clock=None, wall=None,
        resume=False):
    """Create the store and controller on the two named nodes, wait for the case to seal, collect, close, and verify
    absence. Returns the absence record; raises Absent when anything of this run remains.

    Retirement runs on completion, on the run's deadline, on an explicit stop (an interrupt, or `rehearse.py stop`) and on
    a failed start (before the controller's apply returned). Once the run is live, a failure is never a reason to retire
    it (DEEP-COHORT 2026-12-03: one timed-out store read retired a live run): a failed status read is asked again with
    back-off until the deadline, and any other failure leaves the namespaces for `rehearse.py resume` (LeftForResume,
    left-for-resume.json)."""
    import time
    wall = wall or time.time
    r = Runner(case, out, context, sh, sleep=sleep, clock=clock)
    r.store_env = store_env
    state = Path(out)/'resume-state.json'
    collect_only = None
    if resume:
        # Re-attach after a killed or rebooted workstation process: the run's namespaces exist, nothing is created again.
        if not r.kube('get', 'namespace', 'ns-synth-' + r.run_id, '--ignore-not-found', '-o', 'name').strip():
            collect_only = sealed_in_store(r, out, context, store_env)
        r.baseline = tuple(json.loads(state.read_text())['baseline'])
    else:
        r.preflight(fit_report)
        r.baseline = tuple(r.pods_on_nodes())
        state.write_text(json.dumps({'baseline': list(r.baseline)}) + '\n')
    record = {'case': case['name'], 'runId': r.run_id, 'steps': []}
    loss = loss_stop = deadline = None
    step = lambda name: record['steps'].append(name)
    retiring = True
    try:
        if not resume and not r.external:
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
        if not resume:
            step('pull secret')
            source = case['target']['pullSecretSource']
            if not r.kube('get', 'namespace', 'bench-control', '--ignore-not-found', '-o', 'name').strip():
                r.kube('create', 'namespace', 'bench-control')
            secret = json.loads(r.kube('-n', source['namespace'], 'get', 'secret', source['name'], '-o', 'json'))
            secret['metadata'] = {'name': r.m['pullSecret'], 'namespace': 'bench-control', 'labels': {'nightscout.org/campaign': case['campaign']}}
            r.kube('apply', '-f', '-', data=json.dumps(secret))
        if collect_only is not None:
            step('collect from the store')
            deadline = r.clock() + deadline_left(out, r.m, wall)
        elif resume:
            deadline = r.clock() + deadline_left(out, r.m, wall)
        else:
            step('apply controller')
            # The in-cluster store's bucket is the campaign's and is created here; an external bucket exists already.
            r.campaign('apply', '--context', context, *(() if r.external else ('--create-bucket',)), env=store_env)
            # The run is live from here; its deadline is recorded so a resume keeps it rather than starting a new one.
            deadline = r.clock() + window(r.m)
            state.write_text(json.dumps({'baseline': list(r.baseline), 'deadlineEpoch': wall() + window(r.m)}) + '\n')
        if case.get('nodeLoss') and collect_only is None:
            import threading
            loss_stop = threading.Event()
            loss = node_loss_actor(case, r, store_env, out, loss_stop)
        status, pause, failed = collect_only, BACKOFF[0], 0
        if collect_only is None:
            step('wait for seal')
        while collect_only is None and r.clock() < deadline:
            try:
                status = (json.loads(r.campaign('status', '--context', context, env=store_env) or '{}')).get(case['caseName'])
            except Exception as error:   # noqa: BLE001 - a store read that fails is asked again until the deadline
                failed += 1
                with (Path(out)/'status-poll.log').open('a') as log:
                    log.write('%s status read failed (%d), next in %d s: %s: %s\n' % (
                        time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(wall())), failed, pause, type(error).__name__,
                        str(error)[-300:].replace('\n', ' | ')))
                r.sleep(max(0, min(pause, deadline - r.clock())))
                pause = min(BACKOFF[1], pause * 2)
                continue
            pause = BACKOFF[0]
            if status and status.get('state') in ('scored', 'failed', 'UNMEASURED'):
                break
            r.sleep(poll_seconds)
        record['finalStatus'] = status
        record['statusReadFailures'] = failed
        step('collect')
        collected = json.loads(r.campaign('collect', '--out', str(Path(out)/'collected'), env=store_env) or '{}')
        (Path(out)/'collect-report.json').write_text(json.dumps(collected, indent=1) + '\n')
        record['collectKept'] = collected.get('kept', [])
        step('close')
        census = json.loads(r.campaign('close', '--context', context, env=store_env) or '{}')
        record['census'] = census
        if census and not census.get('empty', False):
            record['censusRemaining'] = census.get('billable')
    except Exception as error:   # an interrupt (explicit stop) is not caught here and retires
        # A collect-only resume leaves the store in place on any failure, deadline or not: its sealed attempt is the
        # only copy of the evidence, and `rehearse.py stop` is the explicit retire.
        if deadline is not None and (collect_only is not None or r.clock() < deadline):
            retiring = False
            record['leftForResume'] = {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(wall())),
                                       'step': record['steps'][-1] if record['steps'] else None,
                                       'error': type(error).__name__ + ': ' + str(error)[-500:],
                                       'secondsToDeadline': round(deadline - r.clock())}
            (Path(out)/'left-for-resume.json').write_text(json.dumps(record, indent=1) + '\n')
            raise LeftForResume('LEFT_FOR_RESUME: the run is live; `rehearse.py resume` continues it, `rehearse.py stop` '
                                'retires it (%s)' % record['leftForResume']['error'][:200]) from error
        raise
    finally:
        if loss is not None:
            loss_stop.set()
            loss.join(timeout=30)
        if retiring:
            left = retire(r, record, out)
    record['c5'] = verdict(case, out)
    if case.get('nodeLoss'):
        record['c5NodeLoss'] = node_loss_verdict(case, out)
    (Path(out)/'absence.json').write_text(json.dumps(record, indent=1) + '\n')
    if left:
        raise Absent('NOT_ABSENT:' + ','.join(left))
    return record


def stop(case, out, context, sh, *, sleep=None, clock=None, store_env=None):
    """Explicit stop of a run left for resume (or whose runner was killed): retire its namespaces and verify absence,
    with the baseline recorded at its start. Collects nothing; `resume` is the way to finish a run with its evidence."""
    r = Runner(case, out, context, sh, sleep=sleep, clock=clock)
    r.store_env = store_env
    r.baseline = tuple(json.loads((Path(out)/'resume-state.json').read_text())['baseline'])
    record = {'case': case['name'], 'runId': r.run_id, 'steps': [], 'stopped': True}
    # The controller objects the campaign created in bench-control and the cluster; the run never reached `close`.
    import campaign
    record['steps'].append('remove controller')
    campaign.remove_controller(r.m, lambda argv: r.kube(*argv))
    left = retire(r, record, out)
    if left:
        raise Absent('NOT_ABSENT:' + ','.join(left))
    return record
