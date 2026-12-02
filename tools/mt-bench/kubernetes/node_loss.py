"""The standalone node-loss run (C5(4)(3), C5(6) "Node loss"; maintainer 2026-12-02, "Ruling, restore and node loss leave
the capacity run"): a short case of its own, a nominal window, then one app node lost, scored on its own.

The case's `nodeLoss` field (case_file.py) adds no stage: the one load point runs `eventAtSeconds` of nominal load, the
node is lost, and the load runs on to `loadSeconds`. The case has no rolling restart and no cohort.

Who does what:
  controller (execute.py, in the controller image)
      `start`: at eventAtSeconds into the load, writes node-loss-armed.json into the load directory (the campaign's
      progressive upload carries it to the evidence store within its sync interval), then samples the run namespace's
      pods every POLL_SECONDS until the load ends: node-loss-pods.json (each pod's node, creation, scheduled, Ready
      transitions, deletion, first and last seen). It refreshes the observation baseline once a changed roster is Ready
      again (a replaced Deployment pod has a new name). It never deletes anything.
  workstation (paid-launcher/run.py, prepaid.py)
      `Actor`: polls the store for the marker; picks the node from live pod placement (`select`); acts once:
        mode `droplet` (paid): deletes the node's droplet through the provider (doctl, the launcher's own credentials
          path), after checking the droplet is one of the run's own pool nodes. No cordon, drain, pod or Node delete,
          no force, no toleration change.
        mode `pods` (prepaid, shared cluster): deletes only the run's own serving-role pods on that node with a normal
          delete (grace period kept; never --force, never a Node or droplet).
      then samples nodes and the run's pods every POLL_SECONDS for observeSeconds: node-loss-event.json in the lane.
  scoring (workstation, after the provider is retired): `receipt` -> k-receipt-nodeloss.json beside k-receipt.json.

Selection (droplet mode): among nodes carrying both a realtime and an evaluator pod of the run, refuse any node that
carries PostgreSQL, the evidence store, the controller or its supervisor, a Job pod of the run (k6 driver, cohort,
connector entry, seal) or a harness instrument (HARNESS_PREFIXES); DaemonSet pods do not count. Among the rest, the node
with the fewest other single-replica run pods (edge, vault, admin, ui, ...: 'collateral', recorded) wins, then the most
realtime + evaluator pods, then the name. No such node: REFUSED, recorded, and the segment is UNMEASURED. Pods mode picks
the same way without the exclusions, because only serving-role pods are deleted.

Gate (C5(1) over the lost slices' tenants, scored on its own): for tenants of a lost realtime slice (socket-edge routes by
ordinal: realtime-N owns bucket N, plannable.bucket) every delivered frame, and for tenants of a lost evaluator slice
(bucket of the evaluator K) every evaluator output, of writes accepted from GRACE_BEFORE_SECONDS before the delete
request to the end of the load, is within 120 s and matched; and the run's accepted writes are all stored. Reported, not
gated: the timeline, time to replacement Ready, time to current frame and output, the alarms and uploads due during the
outage.
"""
import datetime as dt
import json
import threading
import time
from pathlib import Path

MARKER = 'node-loss-armed.json'
PODS = 'node-loss-pods.json'
EVENT = 'node-loss-event.json'
RECEIPT = 'k-receipt-nodeloss.json'
MODES = ('droplet', 'pods')
LABEL = 'app.kubernetes.io/component'
SERVING = ('realtime', 'evaluator', 'api', 'vcpool')
SLICED = ('realtime', 'evaluator')
# Run pods that are the harness's own instruments, read from the shake-out's pod names (attempt 5, read-derived): the lab
# metrics, the followers' synthetic upstream and the connector scorer. A node carrying one is refused in droplet mode.
HARNESS_PREFIXES = ('prometheus-', 'nightscout-upstream-', 'connector-score-')
# Single-replica workloads whose loss would cut the clinical path for every tenant: refused on the lost node.
PROTECTED_SINGLETONS = ('vault', 'socket-edge', 'api')
POLL_SECONDS = 2.0
SAVE_SECONDS = 30
STABLE_SECONDS = 20
# After the event the load must run long enough for eviction, rescheduling, priming and the 120 s deadline of a write
# accepted at the end of that: the 300 s default not-ready toleration, about 100 s of priming, then the deadline.
MIN_AFTER_EVENT_SECONDS = 540
FIELDS = {'mode', 'eventAtSeconds', 'armSeconds', 'observeSeconds'}
GRACE_BEFORE_SECONDS = 120


def validate(spec, load_seconds=None):
    """The workload's nodeLoss: the load (LOAD_SECONDS) must outlast the arming and MIN_AFTER_EVENT_SECONDS."""
    if not (isinstance(spec, dict) and set(spec) == FIELDS and spec['mode'] in MODES
            and all(type(spec[k]) is int and spec[k] > 0 for k in FIELDS - {'mode'})
            and spec['eventAtSeconds'] >= 60 and spec['observeSeconds'] >= MIN_AFTER_EVENT_SECONDS
            and (load_seconds is None or load_seconds >= spec['eventAtSeconds'] + spec['armSeconds'] + MIN_AFTER_EVENT_SECONDS)):
        raise ValueError('K8S_NODE_LOSS')
    return spec


def epoch(text):
    return dt.datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp() if text else None


def condition(obj, kind):
    return next((c for c in (obj.get('status') or {}).get('conditions') or () if c.get('type') == kind), {})


def component(pod):
    return ((pod.get('metadata') or {}).get('labels') or {}).get(LABEL)


def owner_key(pod):
    owners = (pod.get('metadata') or {}).get('ownerReferences') or ()
    if owners and owners[0].get('name'):
        return owners[0].get('kind'), owners[0]['name']
    return owner_kind(pod), pod['metadata']['name'].rsplit('-', 1)[0]


def singletons(pods, namespace):
    """The run's long-running pods whose workload has one replica (Jobs and DaemonSets left out), with their nodes."""
    groups = {}
    for p in pods:
        if p['metadata'].get('namespace') == namespace and owner_kind(p) not in ('Job', 'DaemonSet'):
            groups.setdefault(owner_key(p), []).append(p)
    return sorted(({'name': p['metadata']['name'], 'workload': '%s/%s' % key, 'component': component(p),
                    'node': (p.get('spec') or {}).get('nodeName')}
                   for key, rows in groups.items() if len(rows) == 1 for p in rows), key=lambda r: r['name'])


def protected(row, mode):
    """A singleton the lost node may not carry (coordinator ruling 2026-12-02, until the maintainer decides): Vault,
    socket-edge and api on the clinical path; admin and ui may share the node and their loss is reported. Pods mode
    deletes only serving pods, so there only a singleton api counts."""
    names = ('api',) if mode == 'pods' else PROTECTED_SINGLETONS
    return row['component'] in names or row['name'].startswith(tuple(n + '-' for n in names))


def owner_kind(pod):
    owners = (pod.get('metadata') or {}).get('ownerReferences') or ()
    return owners[0].get('kind') if owners else None


# ---------------------------------------------------------------- controller side

def pod_state(pod):
    meta, spec = pod['metadata'], pod.get('spec') or {}
    ready, scheduled = condition(pod, 'Ready'), condition(pod, 'PodScheduled')
    return {'name': meta['name'], 'uid': meta['uid'], 'component': component(pod), 'node': spec.get('nodeName'),
            'phase': (pod.get('status') or {}).get('phase'), 'ready': ready.get('status') == 'True',
            'createdAt': epoch(meta.get('creationTimestamp')),
            'scheduledAt': epoch(scheduled.get('lastTransitionTime')) if scheduled.get('status') == 'True' else None,
            'readySince': epoch(ready.get('lastTransitionTime')) if ready.get('status') == 'True' else None,
            'deletionTimestamp': epoch(meta.get('deletionTimestamp'))}


class PodTimeline:
    """Every pod of the run namespace seen after the arming: first/last seen, node, Ready transitions, deletion."""

    def __init__(self):
        self.pods = {}

    def sample(self, items, now):
        live = set()
        for pod in items:
            row = pod_state(pod)
            live.add(row['uid'])
            seen = self.pods.get(row['uid'])
            if seen is None:
                seen = self.pods[row['uid']] = dict(row, firstSeen=now, lastSeen=now, readyTransitions=[[now, row['ready']]],
                                                    goneAt=None)
            else:
                if seen['readyTransitions'][-1][1] != row['ready']:
                    seen['readyTransitions'].append([now, row['ready']])
                for key in ('node', 'phase', 'ready', 'scheduledAt', 'readySince', 'deletionTimestamp'):
                    if row[key] is not None or key == 'ready':
                        seen[key] = row[key]
                seen['lastSeen'] = now
        for uid, seen in self.pods.items():
            if uid not in live and seen['goneAt'] is None:
                seen['goneAt'] = now
        return self

    def document(self):
        return {'version': 1, 'pollSeconds': POLL_SECONDS, 'pods': sorted(self.pods.values(), key=lambda r: (r['name'], r['firstSeen']))}


def settled_roster(items):
    """(names, ready): the run's long-running pods (Jobs left out) and whether every one is Ready and none terminating."""
    rows = [pod_state(p) for p in items if owner_kind(p) != 'Job']
    return frozenset(r['name'] for r in rows), all(r['ready'] and r['deletionTimestamp'] is None for r in rows)


def run(spec, get, out, *, clock=time.time, sleep=time.sleep, cancel=None, begin=None, settle=None):
    """Arm at eventAtSeconds after BEGIN, then follow the namespace's pods until CANCEL. Writes MARKER and PODS in OUT.
    SETTLE (execute.py, the rolling restart's) refreshes the run's observation baseline once the pod roster has changed and
    every long-running pod is Ready again for STABLE_SECONDS: a replaced Deployment pod has a new name, and the point's
    later observations would otherwise refuse K8S_POD_ROSTER_CHANGED. Each refresh is recorded."""
    cancel = cancel or threading.Event()
    begin = clock() if begin is None else begin
    out = Path(out)
    while clock() - begin < spec['eventAtSeconds']:
        if cancel.is_set():
            (out / MARKER).write_text(json.dumps({'version': 1, 'status': 'CANCELLED_BEFORE_ARMING'}) + '\n')
            return None
        sleep(1)
    timeline = PodTimeline()
    refreshes, errors = [], []

    def save():
        doc = dict(timeline.document(), baselineRefreshes=refreshes, sampleErrors=errors[-20:], sampleErrorCount=len(errors))
        (out / PODS).write_text(json.dumps(doc, indent=1) + '\n')

    roster = None
    try:
        items = get('pods')['items']
        timeline.sample(items, clock())
        roster = settled_roster(items)[0]
    except Exception as error:   # arming still happens; the gap is recorded
        errors.append([clock(), type(error).__name__])
    armed = clock()
    save()
    (out / MARKER).write_text(json.dumps({'version': 1, 'status': 'ARMED', 'mode': spec['mode'],
                                          'armedAt': armed, 'expiresAt': armed + spec['armSeconds'],
                                          'loadBegan': begin, 'observeSeconds': spec['observeSeconds']}) + '\n')
    saved, stable_since = armed, None
    while not cancel.is_set():
        now = clock()
        try:
            items = get('pods')['items']
            timeline.sample(items, now)
            names, ready = settled_roster(items)
            if roster is None:
                roster = names
            if names != roster and ready:
                stable_since = stable_since or now
                if now - stable_since >= STABLE_SECONDS and settle is not None:
                    try:
                        settle()
                        refreshes.append({'at': now, 'status': 'REFRESHED', 'added': sorted(names - roster), 'removed': sorted(roster - names)})
                    except Exception as error:
                        refreshes.append({'at': now, 'status': 'UNMEASURED', 'code': str(error)[:120] or type(error).__name__})
                    roster, stable_since = names, None
            else:
                stable_since = None
        except Exception as error:
            errors.append([now, type(error).__name__])   # a missed sample widens the interval
        if clock() - saved >= SAVE_SECONDS:
            save()
            saved = clock()
        sleep(POLL_SECONDS)
    save()
    return timeline


def start(spec, client, out, cancel, begin=None, settle=None):
    """Beside the driver (execute.py); the caller joins the thread after the load."""
    thread = threading.Thread(target=run, args=(spec, lambda kind: client.get(kind), out),
                              kwargs={'cancel': cancel, 'begin': begin, 'settle': settle}, daemon=True)
    thread.start()
    return thread


# ---------------------------------------------------------------- workstation side

def marker_key(campaign, case, attempt=1):
    return '%s/cases/%s/attempt-%d/files/runtime/packet/load/%s' % (campaign, case, attempt, MARKER)


def select(pods, nodes, *, namespace, mode, store_namespace=None, control_namespace='bench-control', eligible=None):
    """The node to lose, from live placement. PODS: every pod of the cluster (kubectl get pods -A); NODES: the Node
    objects. ELIGIBLE: node names allowed at all (the run's app pool, or the prepaid case's named nodes)."""
    ready = {n['metadata']['name'] for n in nodes if condition(n, 'Ready').get('status') == 'True'}
    by_node = {}
    for pod in pods:
        node = (pod.get('spec') or {}).get('nodeName')
        if node and (pod.get('status') or {}).get('phase') not in ('Succeeded', 'Failed'):
            by_node.setdefault(node, []).append(pod)
    candidates, refused = [], {}
    single = singletons([p for rows in by_node.values() for p in rows], namespace)
    for node in sorted(by_node):
        here = by_node[node]
        mine = [p for p in here if p['metadata'].get('namespace') == namespace]
        sliced = {name: sum(1 for p in mine if component(p) == name) for name in SLICED}
        reasons = []
        if eligible is not None and node not in eligible:
            reasons.append('not an eligible node')
        if node not in ready:
            reasons.append('node not Ready')
        if not all(sliced.values()):
            reasons.append('does not carry both realtime and evaluator')
        collateral = sorted(p['metadata']['name'] for p in mine
                            if component(p) not in SLICED + ('api',) and owner_kind(p) not in ('Job', 'DaemonSet'))
        reasons += ['carries a single-replica %s pod: %s' % (row['component'] or 'run', row['name'])
                    for row in single if row['node'] == node and protected(row, mode)]
        if mode == 'droplet':
            for p in here:
                ns, kind, name = p['metadata'].get('namespace'), owner_kind(p), p['metadata']['name']
                if kind == 'DaemonSet':
                    continue
                if ns == namespace and (component(p) == 'postgres' or name.startswith('postgres-')
                                        or any(c.get('name') == 'postgres' for c in p['spec'].get('containers', ()))):
                    reasons.append('carries PostgreSQL')
                elif ns == namespace and kind == 'Job':
                    reasons.append('carries a run Job pod (driver, cohort, entry or seal): ' + name)
                elif ns == namespace and name.startswith(HARNESS_PREFIXES):
                    reasons.append('carries a harness pod (metrics, synthetic upstream or connector scorer): ' + name)
                elif ns == store_namespace:
                    reasons.append('carries the evidence store')
                elif ns == control_namespace:
                    reasons.append('carries the controller or supervisor')
        if reasons:
            refused[node] = sorted(set(reasons))
        else:
            candidates.append((len(collateral), -(sliced['realtime'] + sliced['evaluator']), node, sliced, collateral))
    if not candidates:
        return {'status': 'REFUSED', 'reason': 'no node carries realtime and evaluator without an excluded pod',
                'refused': refused, 'singletons': single}
    candidates.sort()
    _, _, node, sliced, collateral = candidates[0]
    return {'status': 'SELECTED', 'node': node, 'slicedPods': sliced,
            'why': 'carries %d realtime and %d evaluator pods of the run and no excluded pod; fewest other single-replica run '
                   'pods (%d), then most sliced pods, then name' % (sliced['realtime'], sliced['evaluator'], len(collateral)),
            'collateral': collateral, 'singletons': single,
            'singletonsLost': [row['name'] for row in single if row['node'] == node],
            'candidates': [row[2] for row in candidates], 'refused': refused,
            'podsOnNode': sorted([{'namespace': p['metadata'].get('namespace'), 'name': p['metadata']['name'],
                                   'component': component(p), 'owner': owner_kind(p), 'uid': p['metadata']['uid']}
                                  for p in by_node[node] if mode == 'droplet' or p['metadata'].get('namespace') == namespace],
                                 key=lambda r: (r['namespace'] or '', r['name']))}


def node_state(node):
    ready = condition(node, 'Ready')
    return {'name': node['metadata']['name'], 'uid': node['metadata']['uid'], 'ready': ready.get('status'),
            'readyTransition': epoch(ready.get('lastTransitionTime')), 'providerID': (node.get('spec') or {}).get('providerID')}


class Actor:
    """One node loss, driven from the workstation. KUBE(argv) -> stdout (a kubectl with the run's context); MARKER() ->
    the armed marker dict or None; DELETE_DROPLET(node_name) -> provider record (droplet mode only); SAVE(doc) keeps the
    record; RECORD_NODES() records the run's node ids (paid: fleet.nodes, so a replacement droplet is in custody)."""

    def __init__(self, spec, *, kube, marker, save, namespace, store_namespace=None, eligible=None,
                 delete_droplet=None, record_nodes=None, clock=time.time, sleep=time.sleep, stop=None, poll=POLL_SECONDS):
        validate(spec)
        if spec['mode'] == 'droplet' and delete_droplet is None:
            raise ValueError('K8S_NODE_LOSS_PROVIDER_DELETE_REQUIRED')
        self.spec, self.kube, self.marker, self.save_doc = spec, kube, marker, save
        self.namespace, self.store_namespace, self.eligible = namespace, store_namespace, eligible
        self.delete_droplet, self.record_nodes = delete_droplet, record_nodes
        self.clock, self.sleep, self.stop, self.poll = clock, sleep, stop or threading.Event(), poll
        self.doc = {'version': 1, 'mode': spec['mode'], 'status': 'WAITING_FOR_ARMING', 'namespace': namespace}

    def save(self):
        self.save_doc(self.doc)

    def get(self, *args):
        return json.loads(self.kube(['get', *args, '-o', 'json']))

    def run(self):
        self.save()
        armed = None
        while not self.stop.is_set():
            try:
                armed = self.marker()
            except Exception:
                armed = None
            if armed:
                break
            self.sleep(self.poll * 5)
        if not armed:
            self.doc['status'] = 'NOT_ARMED'
            return self.save()
        self.doc['armed'] = armed
        now = self.clock()
        if armed.get('status') != 'ARMED' or now > armed['expiresAt']:
            self.doc.update(status='REFUSED', reason='arming expired or not armed (seen %.0f s after arming)'
                            % (now - armed.get('armedAt', now)))
            return self.save()
        nodes = self.get('nodes')['items']
        pods = self.get('pods', '-A')['items']
        choice = select(pods, nodes, namespace=self.namespace, mode=self.spec['mode'],
                        store_namespace=self.store_namespace, eligible=self.eligible)
        self.doc['selection'] = dict(choice, at=self.clock())
        if choice['status'] != 'SELECTED':
            self.doc.update(status='REFUSED', reason=choice['reason'])
            return self.save()
        node = choice['node']
        self.doc['nodeBefore'] = next(node_state(n) for n in nodes if n['metadata']['name'] == node)
        try:
            if self.spec['mode'] == 'droplet':
                self.doc['action'] = {'kind': 'provider-droplet-delete', 'requestedAt': self.clock()}
                self.save()
                self.doc['action'].update(self.delete_droplet(node), returnedAt=self.clock())
            else:
                names = [p['name'] for p in choice['podsOnNode']
                         if p['namespace'] == self.namespace and p['component'] in SERVING and p['owner'] != 'DaemonSet']
                self.doc['action'] = {'kind': 'pod-delete', 'pods': names, 'requestedAt': self.clock()}
                self.save()
                # A normal delete: the grace period is kept; never --force, never a Node or a droplet.
                self.kube(['-n', self.namespace, 'delete', 'pod', *names, '--wait=false'])
                self.doc['action']['returnedAt'] = self.clock()
        except Exception as error:
            self.doc.update(status='ACTION_FAILED', reason=type(error).__name__ + ': ' + str(error)[:300])
            return self.save()
        self.doc['status'] = 'ACTED'
        self.save()
        wanted = {}
        for p in pods:
            if p['metadata'].get('namespace') == self.namespace and component(p) in SERVING:
                wanted[component(p)] = wanted.get(component(p), 0) + 1
        self.observe(node, choice, wanted)
        return self.save()

    def observe(self, node, choice, wanted=None):
        """Nodes and the run's pods every poll until observeSeconds after the action, or until every lost serving pod
        has a Ready replacement and the node is gone or Ready again (then one more minute)."""
        began = self.doc['action']['requestedAt']
        lost = {p['uid']: p for p in choice['podsOnNode'] if p['namespace'] == self.namespace and p['component'] in SERVING}
        timeline = PodTimeline()
        nodes_seen = {}
        events = self.doc['nodeEvents'] = {'notReadyAt': None, 'deletedAt': None, 'readyAgainAt': None}
        settled_at = None
        last_save = 0
        while self.clock() - began < self.spec['observeSeconds']:
            now = self.clock()
            try:
                items = self.get('nodes')['items']
                present = {n['metadata']['name']: node_state(n) for n in items}
                for name, row in present.items():
                    nodes_seen.setdefault(name, dict(row, firstSeen=now))
                if node in present:
                    if present[node]['ready'] != 'True' and events['notReadyAt'] is None:
                        events['notReadyAt'] = now
                        events['notReadyTransition'] = present[node]['readyTransition']
                    if present[node]['ready'] == 'True' and events['notReadyAt'] is not None and events['readyAgainAt'] is None:
                        events['readyAgainAt'] = now
                elif events['deletedAt'] is None:
                    events['deletedAt'] = now
                timeline.sample(self.get('pods', '-n', self.namespace)['items'], now)
            except Exception:
                pass
            if self.record_nodes is not None and self.spec['mode'] == 'droplet':
                try:
                    self.record_nodes()
                except Exception:
                    pass
            gone = all(timeline.pods.get(uid, {}).get('goneAt') or uid not in timeline.pods for uid in lost)
            live = [r for r in timeline.pods.values() if not r['goneAt'] and r['ready'] and r['deletionTimestamp'] is None]
            # A StatefulSet pod comes back under its own name; a Deployment's under a new one, so its role's Ready count.
            replaced = all(any(r['name'] == p['name'] and r['uid'] != uid for r in live) if p['owner'] == 'StatefulSet'
                           else sum(1 for r in live if r['component'] == p['component']) >= (wanted or {}).get(p['component'], 0)
                           for uid, p in lost.items())
            node_done = self.spec['mode'] == 'pods' or events['deletedAt'] or events['readyAgainAt']
            if gone and replaced and node_done and settled_at is None:
                settled_at = now
            if settled_at is not None and now - settled_at >= 60:
                break
            if now - last_save >= SAVE_SECONDS:
                self.doc.update(pods=timeline.document(), nodesSeen=nodes_seen)
                self.save()
                last_save = now
            self.sleep(self.poll)
        self.doc.update(pods=timeline.document(), nodesSeen=nodes_seen, lostPods=sorted(lost.values(), key=lambda r: r['name']),
                        settledAt=settled_at, observedUntil=self.clock())


# ---------------------------------------------------------------- scoring

def ordinal(name):
    tail = name.rsplit('-', 1)[-1]
    return int(tail) if tail.isdigit() else None


def timeline(event, pods_doc):
    """The timestamps the ruling names, from the workstation record (provider and Node) and the controller's pod record
    (or the workstation's own pod samples when the controller's is absent). Seconds since the epoch; `...Seconds`
    figures are from the delete request."""
    action = event.get('action') or {}
    t0 = action.get('requestedAt')
    rows = (pods_doc or {}).get('pods') or ((event.get('pods') or {}).get('pods')) or []
    rows = [r for r in rows if isinstance(r, dict) and 'uid' in r]
    nodes = event.get('nodeEvents') or {}
    out = {'deleteRequestedAt': t0, 'deleteReturnedAt': action.get('returnedAt'),
           'nodeNotReadyAt': nodes.get('notReadyAt'), 'nodeDeletedAt': nodes.get('deletedAt'),
           'nodeReadyAgainAt': nodes.get('readyAgainAt'), 'pods': []}
    for p in event.get('lostPods') or []:
        old = next((r for r in rows if r['uid'] == p['uid']), {})
        new = sorted((r for r in rows if r['name'] == p['name'] and r['uid'] != p['uid']),
                     key=lambda r: r.get('createdAt') or r.get('firstSeen') or 0)
        rep = new[0] if new else {}
        ready_at = rep.get('readySince') or next((t for t, ok in rep.get('readyTransitions', ()) if ok), None)
        out['pods'].append({'name': p['name'], 'component': p['component'], 'lostUid': p['uid'],
                            'deletionTimestamp': old.get('deletionTimestamp'), 'goneAt': old.get('goneAt'),
                            'replacementUid': rep.get('uid'), 'replacementNode': rep.get('node'),
                            'replacementCreatedAt': rep.get('createdAt'), 'replacementScheduledAt': rep.get('scheduledAt'),
                            'replacementReadyAt': ready_at,
                            'readySecondsFromDelete': round(ready_at - t0, 3) if ready_at and t0 else None})
    ready = [r['replacementReadyAt'] for r in out['pods'] if r['component'] in SLICED]
    start = out['nodeNotReadyAt'] or t0
    out['notReadyToRescheduledReadySeconds'] = round(max(ready) - start, 3) if ready and all(ready) and start else None
    out['outageEndAt'] = max(ready) if ready and all(ready) else None
    return out


def lost_slices(event):
    """{component: {ordinal}} of the realtime and evaluator pods on the lost node (StatefulSet ordinal = slice)."""
    out = {name: set() for name in SLICED}
    for p in event.get('lostPods') or []:
        if p['component'] in SLICED and ordinal(p['name']) is not None:
            out[p['component']].add(ordinal(p['name']))
    return out


def tenant_slices(tenants, k):
    import plannable
    return {t: plannable.bucket(t, k) for t in tenants}


def slice_gate(writes, complete, delivered, *, t0, end_ms, realtime_tenants, evaluator_tenants):
    """C5(1) 120 s for the lost slices' tenants. WRITES [(tenant, domain, keyMs, acceptedAtMs, ...)] (the driver's accepted
    writes), COMPLETE {tenant: [(atMs, pod, record)]} (evaluator.complete), DELIVERED the M3 rows. Writes accepted from
    GRACE_BEFORE_SECONDS before the delete request (T0, seconds) to END_MS count. A frame or output at or over 120 s, or an
    output missing when the deadline had passed by END_MS, fails; an output missing before its deadline is censored
    (UNMEASURED); no counted input is UNMEASURED."""
    import stage_split
    since = (t0 - GRACE_BEFORE_SECONDS) * 1000
    deadline = stage_split.DEADLINE_MS
    frames = [r['lagMs'] for r in delivered if r.get('tenant') in realtime_tenants and since <= r['acceptedAtMs'] <= end_ms]
    outputs, late, censored = [], 0, 0
    for tenant, _domain, _key, at, *_ in writes:
        if tenant not in evaluator_tenants or not since <= at <= end_ms:
            continue
        hit = stage_split.first_at_or_after(complete.get(tenant, ()), at)
        if hit:
            outputs.append(hit[0] - at)
        elif end_ms - at >= deadline:
            late += 1
        else:
            censored += 1

    def path(lags, missing_late=0, missing_censored=0, tenants=0):
        if missing_late or any(v >= deadline for v in lags):
            verdict = 'FAIL'
        elif not lags or missing_censored:
            verdict = 'UNMEASURED'
        else:
            verdict = 'PASS'
        return {'verdict': verdict, 'n': len(lags), 'maxMs': max(lags) if lags else None,
                'p95Ms': stage_split.pct(lags, 95), 'missingPastDeadline': missing_late, 'censored': missing_censored,
                'tenants': tenants}
    return {'sinceMs': since, 'endMs': end_ms, 'deadlineMs': deadline,
            'deliveredFrame': path(frames, tenants=len(realtime_tenants)),
            'evaluatorOutput': path(outputs, late, censored, tenants=len(evaluator_tenants))}


def first_current(writes, complete, delivered, *, t0, realtime_tenants, evaluator_tenants):
    """Seconds from the delete request to the first frame (and evaluator output) for a lost slice's tenant of a write
    accepted at or after the request: the slice serving current data again."""
    frames = [r['frameAtMs'] for r in delivered if r.get('tenant') in realtime_tenants and r['acceptedAtMs'] >= t0 * 1000
              and isinstance(r.get('frameAtMs'), (int, float))]
    outputs = []
    import stage_split
    for tenant, _domain, _key, at, *_ in writes:
        if tenant in evaluator_tenants and at >= t0 * 1000:
            hit = stage_split.first_at_or_after(complete.get(tenant, ()), at)
            if hit:
                outputs.append(hit[0])
    first = lambda values: round(min(values) / 1000 - t0, 3) if values else None
    return {'frameSecondsFromDelete': first(frames), 'evaluatorOutputSecondsFromDelete': first(outputs)}


def outage_signals(writes, load, *, t0, outage_end, realtime_tenants, evaluator_tenants):
    """Reported, not gated: uploads (driver writes) accepted while a lost slice was down, and whether the alarm subset
    (catchup_alarms.py) was due inside the outage."""
    end = outage_end or t0
    inside = [w for w in writes if t0 * 1000 <= w[3] <= end * 1000]
    lost = realtime_tenants | evaluator_tenants
    alarms = {}
    try:
        record = json.loads((Path(load) / 'catchup-alarms.json').read_bytes())
        start = record.get('clockStartMs')
        alarms = {'verdict': record.get('verdict'), 'clockStartMs': start,
                  'dueInsideOutage': isinstance(start, (int, float)) and t0 * 1000 <= start <= end * 1000,
                  'note': 'the alarm subset is due at catch-up; alarms due later are not instrumented'}
    except (OSError, ValueError):
        alarms = {'verdict': 'UNMEASURED', 'reason': 'no catchup-alarms.json'}
    return {'outageSeconds': round(end - t0, 3) if outage_end else None,
            'uploadsAccepted': len(inside), 'uploadsAcceptedLostSliceTenants': sum(1 for w in inside if w[0] in lost),
            'alarms': alarms}


def inputs(load, podlogs):
    """The driver's accepted writes, the evaluator.complete records and the M3 rows of one load directory."""
    import stage_split
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'm7-joined'))
    import latency_oracle
    run = (Path(load) / 'runid').read_text().strip()
    paths = [p for p in (sorted(Path(load).glob('k6-shard-*.log')) or [Path(load) / 'k6.log']) if p.is_file()]
    writes, _ = latency_oracle.accepted(paths, run)
    rows = Path(load) / 'm3-latency-rows.jsonl'
    delivered = [json.loads(l) for l in rows.read_text().splitlines() if l.strip()] if rows.is_file() else []
    complete = stage_split.records(podlogs).get('evaluator.complete', {}) if Path(podlogs).is_dir() else {}
    return writes, complete, delivered


def receipt(attempt, case, event, run_receipt, out=None, *, evidence=None):
    """The node-loss verdict, written to OUT (default <attempt>/k-receipt-nodeloss.json) beside the run's k-receipt.json
    (RUN_RECEIPT, k_receipt.collected). Gates: `slice_gate` and the run's acceptedStored. An event that did not happen
    (not armed, refused, failed) is UNMEASURED with its reason. EVIDENCE (writes, complete, delivered) replaces the reads
    of the collected load directory (tests)."""
    import k_receipt
    attempt = Path(attempt)
    files = attempt / 'files'
    load = k_receipt.load_dirs(files / 'runtime')[0][1]
    doc = {'version': 1, 'kind': 'k-nodeloss-receipt', 'case': case.get('name'), 'mode': (case.get('nodeLoss') or {}).get('mode'),
           'event': {k: v for k, v in (event or {}).items() if k != 'pods'}}
    if not event or event.get('status') != 'ACTED':
        doc.update(verdict='UNMEASURED', reason='node loss did not happen: %s' % ((event or {}).get('status') or 'no event record'),
                   eventReason=(event or {}).get('reason'))
    else:
        line = timeline(event, k_receipt.read(load / PODS))
        t0 = line['deleteRequestedAt']
        writes, complete, delivered = evidence or inputs(load, files / 'observer' / 'podlogs')
        owners = k_receipt.read(load / 'viewer-owners.json') or {}
        slices = lost_slices(event)
        realtime = {t for t, b in (owners.get('byTenant') or {}).items() if b in slices['realtime']}
        tenants = {w[0] for w in writes} | set(complete) | set(owners.get('byTenant') or {})
        evaluator = {t for t, b in tenant_slices(tenants, case['slices']['evaluator']).items() if b in slices['evaluator']}
        window = k_receipt.read(load / 'window.json') or {}
        drain = (k_receipt.read(load / 'drain.json') or {}).get('endAtMs')
        end_ms = drain if isinstance(drain, (int, float)) else (window.get('loadEndedAt') or t0) * 1000
        gate = slice_gate(writes, complete, delivered, t0=t0, end_ms=end_ms, realtime_tenants=realtime, evaluator_tenants=evaluator)
        stored = ((run_receipt or {}).get('points') or [{}])[0].get('c5', {}).get('gates', {}).get('acceptedStored') \
            or {'verdict': 'UNMEASURED', 'reason': 'no run receipt'}
        doc.update(lostSlices={k: sorted(v) for k, v in slices.items()},
                   lostSliceTenants={'realtime': len(realtime), 'evaluator': len(evaluator)},
                   gates={'lostSliceDeadline': dict(gate, verdict=k_receipt.worst(gate['deliveredFrame']['verdict'],
                                                                                  gate['evaluatorOutput']['verdict'])),
                          'acceptedStored': {k: stored.get(k) for k in ('verdict', 'reason', 'sources', 'uncertainReported')}},
                   runVerdict=(run_receipt or {}).get('verdict'), timeline=line,
                   firstCurrent=first_current(writes, complete, delivered, t0=t0, realtime_tenants=realtime, evaluator_tenants=evaluator),
                   outage=outage_signals(writes, load, t0=t0, outage_end=line['outageEndAt'],
                                         realtime_tenants=realtime, evaluator_tenants=evaluator))
        doc['verdict'] = k_receipt.worst(*(g['verdict'] for g in doc['gates'].values()))
    Path(out or attempt / RECEIPT).write_text(json.dumps(doc, indent=1, default=str) + '\n')
    return doc


def lines(doc):
    out = ['C5(1) node loss %s (%s, mode %s)' % (doc['verdict'], doc.get('case'), doc.get('mode'))]
    if 'gates' not in doc:
        out.append('  reason %s %s' % (doc.get('reason'), doc.get('eventReason') or ''))
        return out
    g = doc['gates']['lostSliceDeadline']
    for name in ('deliveredFrame', 'evaluatorOutput'):
        p = g[name]
        out.append('  gate lostSlice %-15s %-10s n %s max %s ms' % (name, p['verdict'], p['n'], p['maxMs']))
    out.append('  gate acceptedStored          %s' % doc['gates']['acceptedStored']['verdict'])
    t = doc['timeline']
    out.append('  node %s: NotReady -> rescheduled Ready %s s; first current frame %s s, output %s s after delete' % (
        (doc['event'].get('selection') or {}).get('node'), t['notReadyToRescheduledReadySeconds'],
        doc['firstCurrent']['frameSecondsFromDelete'], doc['firstCurrent']['evaluatorOutputSecondsFromDelete']))
    for p in t['pods']:
        out.append('  pod %-14s %-10s replacement Ready %s s after delete' % (p['name'], p['component'], p['readySecondsFromDelete']))
    return out
