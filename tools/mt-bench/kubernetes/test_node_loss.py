"""The standalone node-loss run (node_loss.py) and its paid and prepaid plumbing: a fake cluster, a mocked provider and a
mocked kubectl. No provider call, no cluster, no container."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest

import case_file
import node_loss as nl
import plannable
import test_k_case as kc

HERE = Path(__file__).resolve().parent
NS, STORE = 'ns-synth-r6nl3k-ladder-a1', 'r6nl3k-store'
SPEC = {'mode': 'droplet', 'eventAtSeconds': 600, 'armSeconds': 120, 'observeSeconds': 900}


def pod(name, node, component=None, namespace=NS, owner='StatefulSet', uid=None, ready=True, containers=('main',)):
    return {'metadata': {'name': name, 'namespace': namespace, 'uid': uid or name + '-uid',
                         'labels': {nl.LABEL: component} if component else {},
                         'ownerReferences': [{'kind': owner}] if owner else [], 'creationTimestamp': '2026-12-02T00:00:00Z'},
            'spec': {'nodeName': node, 'containers': [{'name': c} for c in containers]},
            'status': {'phase': 'Running', 'conditions': [{'type': 'Ready', 'status': 'True' if ready else 'False',
                                                           'lastTransitionTime': '2026-12-02T00:00:00Z'},
                                                          {'type': 'PodScheduled', 'status': 'True',
                                                           'lastTransitionTime': '2026-12-02T00:00:00Z'}]}}


def node(name, ready=True):
    return {'metadata': {'name': name, 'uid': name + '-uid'}, 'spec': {'providerID': 'digitalocean://1'},
            'status': {'conditions': [{'type': 'Ready', 'status': 'True' if ready else 'Unknown',
                                       'lastTransitionTime': '2026-12-02T00:00:00Z'}]}}


def placement():
    """Three app nodes and a PostgreSQL node, the slices spread: a has PostgreSQL... no: pg is alone on its node; a carries
    the k6 Job; b carries realtime-1, evaluator-1 and the edge; c carries realtime-2, evaluator-2 and the evidence store
    is elsewhere. b and c are candidates; c has no single-replica collateral, so c wins."""
    pods = [pod('postgres-0', 'pg', 'postgres', containers=('postgres',)),
            pod('realtime-0', 'a', 'realtime'), pod('evaluator-0', 'a', 'evaluator'), pod('k6-x', 'a', 'k6', owner='Job'),
            pod('api-1', 'a', 'api', owner='ReplicaSet'),
            pod('realtime-1', 'b', 'realtime'), pod('evaluator-1', 'b', 'evaluator'), pod('edge-1', 'b', 'edge', owner='ReplicaSet'),
            pod('realtime-2', 'c', 'realtime'), pod('evaluator-2', 'c', 'evaluator'), pod('api-2', 'c', 'api', owner='ReplicaSet'),
            pod('s3-1', 'd', namespace=STORE, owner='ReplicaSet'), pod('controller', 'd', namespace='bench-control', owner='Job'),
            pod('realtime-3', 'd', 'realtime'), pod('evaluator-3', 'd', 'evaluator'),
            pod('prepull-c', 'c', namespace='bench-control', owner='DaemonSet'), pod('cilium-c', 'c', namespace='kube-system', owner='DaemonSet')]
    return pods, [node(n) for n in ('a', 'b', 'c', 'd', 'pg')]


class Selection(unittest.TestCase):
    def test_droplet_mode_refuses_postgres_jobs_store_and_controller_and_prefers_no_collateral(self):
        pods, nodes = placement()
        got = nl.select(pods, nodes, namespace=NS, mode='droplet', store_namespace=STORE, eligible={'a', 'b', 'c', 'd'})
        self.assertEqual((got['status'], got['node'], got['candidates']), ('SELECTED', 'c', ['c', 'b']))
        self.assertEqual(got['collateral'], [])
        self.assertIn('carries a run Job pod', ' '.join(got['refused']['a']))
        self.assertTrue({'carries the evidence store', 'carries the controller or supervisor'} <= set(got['refused']['d']))
        self.assertIn('carries PostgreSQL', got['refused']['pg'])
        # every pod on the chosen node is recorded, the DaemonSet pods of other namespaces too
        self.assertEqual({p['name'] for p in got['podsOnNode']}, {'realtime-2', 'evaluator-2', 'api-2', 'prepull-c', 'cilium-c'})

    def test_no_eligible_node_is_refused(self):
        pods, nodes = placement()
        pods = [p for p in pods if p['spec']['nodeName'] != 'c' and p['spec']['nodeName'] != 'b']
        got = nl.select(pods, nodes, namespace=NS, mode='droplet', store_namespace=STORE, eligible={'a', 'b', 'c', 'd'})
        self.assertEqual(got['status'], 'REFUSED')

    def test_a_harness_instrument_refuses_its_node(self):
        pods, nodes = placement()
        pods.append(pod('prometheus-abc', 'c', owner='ReplicaSet'))
        got = nl.select(pods, nodes, namespace=NS, mode='droplet', store_namespace=STORE, eligible={'a', 'b', 'c', 'd'})
        self.assertEqual(got['node'], 'b')

    def test_a_single_replica_vault_socket_edge_or_api_refuses_its_node_and_singletons_are_recorded(self):
        pods, nodes = placement()
        pods.append(pod('vault-0', 'c', 'vault'))
        got = nl.select(pods, nodes, namespace=NS, mode='droplet', store_namespace=STORE, eligible={'a', 'b', 'c', 'd'})
        self.assertEqual(got['node'], 'b')
        self.assertIn('carries a single-replica vault pod: vault-0', got['refused']['c'])
        self.assertEqual({r['name']: r['node'] for r in got['singletons'] if r['component'] in ('vault', 'edge', 'api')},
                         {'vault-0': 'c', 'edge-1': 'b'})   # api has two replicas: not a singleton
        self.assertEqual(got['singletonsLost'], ['edge-1'])
        # a singleton socket-edge or api refuses its node too; admin and ui may share it (reported in singletonsLost)
        for extra, refused in ((pod('socket-edge-0', 'b', 'socket-edge'), True),
                               (pod('admin-0', 'b', 'admin'), False), (pod('ui-0', 'b', 'ui'), False)):
            got = nl.select(pods + [extra], nodes, namespace=NS, mode='droplet', store_namespace=STORE, eligible={'a', 'b', 'c', 'd'})
            if refused:
                self.assertEqual(got['status'], 'REFUSED')
                self.assertIn('carries a single-replica socket-edge pod: socket-edge-0', got['refused']['b'])
            else:
                self.assertEqual(got['node'], 'b')
                self.assertIn(extra['metadata']['name'], got['singletonsLost'])
        lone_api = [p for p in placement()[0] if p['metadata']['name'] != 'api-1']
        got = nl.select(lone_api, nodes, namespace=NS, mode='droplet', store_namespace=STORE, eligible={'a', 'b', 'c', 'd'})
        self.assertIn('carries a single-replica api pod: api-2', got['refused']['c'])
        self.assertEqual(got['node'], 'b')
        got = nl.select(lone_api, nodes, namespace=NS, mode='pods', eligible={'c'})
        self.assertEqual(got['status'], 'REFUSED')   # pods mode would delete the only api

    def test_pods_mode_has_no_exclusions_and_records_only_own_pods(self):
        pods, nodes = placement()
        got = nl.select(pods, nodes, namespace=NS, mode='pods', store_namespace=STORE, eligible={'d'})
        self.assertEqual(got['node'], 'd')
        self.assertEqual({p['namespace'] for p in got['podsOnNode']}, {NS})


class Recorder:
    def __init__(self, items):
        self.items, self.calls = items, []

    def __call__(self, argv):
        self.calls.append(list(argv))
        if argv[:2] == ['get', 'nodes']:
            return json.dumps({'items': self.items['nodes']()})
        if argv[:2] == ['get', 'pods']:
            return json.dumps({'items': self.items['pods'](argv)})
        return ''


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def forbidden(calls):
    """No force, no Node delete, no cordon or drain, no toleration change."""
    flat = [' '.join(c) for c in calls]
    return [c for c in flat if '--force' in c or 'grace-period' in c or 'delete node' in c or 'cordon' in c or 'drain' in c
            or 'taint' in c or 'toleration' in c]


class ActorDroplet(unittest.TestCase):
    def setUp(self):
        self.pods, self.nodes = placement()
        self.clock = Clock()
        self.deleted = []
        self.saved = []
        self.state = {'gone': False}

        def nodes():
            return [n for n in self.nodes if not (self.state['gone'] and n['metadata']['name'] == 'c')]

        def pods(argv):
            items = self.pods
            if self.state['gone']:
                items = [p for p in items if p['spec']['nodeName'] != 'c'] + [
                    pod('realtime-2', 'a', 'realtime', uid='rt2-new'), pod('evaluator-2', 'b', 'evaluator', uid='ev2-new'),
                    pod('api-3', 'a', 'api', owner='ReplicaSet')]
            if '-n' in argv:
                items = [p for p in items if p['metadata']['namespace'] == NS]
            return items
        self.kube = Recorder({'nodes': nodes, 'pods': pods})

        def delete(name):
            self.deleted.append(name)
            self.state['gone'] = True
            return {'dropletId': 42, 'node': name}
        self.delete = delete

    def actor(self, marker):
        return nl.Actor(SPEC, kube=self.kube, marker=lambda: marker, save=lambda d: self.saved.append(json.loads(json.dumps(d))),
                        namespace=NS, store_namespace=STORE, eligible={'a', 'b', 'c', 'd'}, delete_droplet=self.delete,
                        clock=self.clock, sleep=self.clock.sleep)

    def test_armed_actor_deletes_the_chosen_droplet_through_the_provider_only(self):
        a = self.actor({'status': 'ARMED', 'armedAt': 990.0, 'expiresAt': 1110.0})
        a.run()
        self.assertEqual(self.deleted, ['c'])
        doc = self.saved[-1]
        self.assertEqual((doc['status'], doc['selection']['node'], doc['action']['kind'], doc['action']['dropletId']),
                         ('ACTED', 'c', 'provider-droplet-delete', 42))
        self.assertIsNotNone(doc['nodeEvents']['deletedAt'])
        self.assertIsNotNone(doc['settledAt'])
        self.assertEqual(forbidden(self.kube.calls), [])
        self.assertFalse(any(c[0] == 'delete' for c in self.kube.calls))
        line = nl.timeline(doc, None)
        self.assertEqual({p['name']: p['replacementUid'] for p in line['pods']},
                         {'api-2': None, 'evaluator-2': 'ev2-new', 'realtime-2': 'rt2-new'})

    def test_expired_arming_is_refused_without_a_delete(self):
        self.clock.t = 2000.0
        a = self.actor({'status': 'ARMED', 'armedAt': 990.0, 'expiresAt': 1110.0})
        a.run()
        self.assertEqual((self.deleted, self.saved[-1]['status']), ([], 'REFUSED'))

    def test_no_marker_ends_not_armed(self):
        a = self.actor(None)
        a.stop.set()
        a.run()
        self.assertEqual((self.deleted, self.saved[-1]['status']), ([], 'NOT_ARMED'))

    def test_droplet_mode_needs_the_provider_delete(self):
        with self.assertRaisesRegex(ValueError, 'PROVIDER_DELETE_REQUIRED'):
            nl.Actor(SPEC, kube=self.kube, marker=lambda: None, save=print, namespace=NS)


class ActorPods(unittest.TestCase):
    def test_pods_mode_deletes_only_own_serving_pods_with_a_normal_delete(self):
        pods, nodes = placement()
        pods.append(pod('vault-0', 'd', 'vault'))   # a run pod outside the serving roles stays
        clock = Clock()
        kube = Recorder({'nodes': lambda: nodes, 'pods': lambda argv: pods if '-A' in argv else [p for p in pods if p['metadata']['namespace'] == NS]})
        saved = []
        a = nl.Actor(dict(SPEC, mode='pods'), kube=kube, marker=lambda: {'status': 'ARMED', 'armedAt': 999.0, 'expiresAt': 1100.0},
                     save=saved.append, namespace=NS, store_namespace=STORE, eligible={'d'}, clock=clock, sleep=clock.sleep)
        a.run()
        deletes = [c for c in kube.calls if 'delete' in c]
        self.assertEqual(deletes, [['-n', NS, 'delete', 'pod', 'evaluator-3', 'realtime-3', '--wait=false']])
        self.assertEqual(forbidden(kube.calls), [])
        self.assertEqual(saved[-1]['status'], 'ACTED')


class ControllerSide(unittest.TestCase):
    def test_arms_at_the_event_time_records_pods_and_refreshes_the_baseline_on_a_changed_roster(self):
        clock = Clock(0.0)
        state = {'phase': 0}
        refreshed = []

        def get(kind):
            if clock.t < 700:
                return {'items': [pod('api-a', 'c', 'api', owner='ReplicaSet'), pod('realtime-0', 'c', 'realtime')]}
            return {'items': [pod('api-b', 'a', 'api', owner='ReplicaSet'), pod('realtime-0', 'a', 'realtime', uid='rt-new')]}
        cancel = threading.Event()

        def sleep(s):
            clock.sleep(s)
            if clock.t > 800:
                cancel.set()
        with tempfile.TemporaryDirectory() as tmp:
            nl.run(SPEC, get, tmp, clock=clock, sleep=sleep, cancel=cancel, begin=0.0, settle=lambda: refreshed.append(clock.t))
            marker = json.loads((Path(tmp) / nl.MARKER).read_text())
            pods_doc = json.loads((Path(tmp) / nl.PODS).read_text())
        self.assertEqual((marker['status'], marker['armedAt'], marker['expiresAt']), ('ARMED', 600.0, 720.0))
        self.assertEqual(len(refreshed), 1)
        self.assertGreaterEqual(refreshed[0], 700 + nl.STABLE_SECONDS)
        self.assertEqual(pods_doc['baselineRefreshes'][0]['added'], ['api-b'])
        gone = {p['uid']: p['goneAt'] for p in pods_doc['pods']}
        self.assertIsNotNone(gone['realtime-0-uid'])

    def test_marker_key_is_the_load_directory_upload(self):
        self.assertEqual(nl.marker_key('r6nl3k', 'ladder'),
                         'r6nl3k/cases/ladder/attempt-1/files/runtime/packet/load/node-loss-armed.json')


def tenants_in(bucket, k, n=400):
    out = []
    for i in range(n):
        t = '%08x-1111-4111-8111-%012x' % (i, i)
        if plannable.bucket(t, k) == bucket:
            out.append(t)
    return out


class Scoring(unittest.TestCase):
    T0 = 2_000_000.0

    def evidence(self, frame_lag):
        rt = tenants_in(2, 6)[:2]
        ev = tenants_in(2, 3)[:2]
        other = tenants_in(0, 6)[0]
        at = int(self.T0 * 1000) + 10_000
        writes = [(t, 'entries', 0, at) for t in ev]
        complete = {t: [(at + 5_000, 'evaluator-0', {})] for t in ev}
        delivered = [{'tenant': rt[0], 'acceptedAtMs': at, 'frameAtMs': at + frame_lag, 'lagMs': frame_lag},
                     {'tenant': rt[1], 'acceptedAtMs': at, 'frameAtMs': at + 900, 'lagMs': 900},
                     # a late frame of a tenant on a surviving slice is the run's verdict, not this one
                     {'tenant': other, 'acceptedAtMs': at, 'frameAtMs': at + 500_000, 'lagMs': 500_000}]
        owners = {t: plannable.bucket(t, 6) for t in rt + [other]}
        return writes, complete, delivered, owners

    def receipt(self, frame_lag, event=None):
        writes, complete, delivered, owners = self.evidence(frame_lag)
        with tempfile.TemporaryDirectory() as tmp:
            attempt = Path(tmp)
            load = attempt / 'files' / 'runtime' / 'packet' / 'load'
            load.mkdir(parents=True)
            (load / 'viewer-owners.json').write_text(json.dumps({'members': 6, 'byTenant': owners}))
            (load / 'drain.json').write_text(json.dumps({'endAtMs': int(self.T0 * 1000) + 900_000}))
            event = event or {'status': 'ACTED', 'action': {'requestedAt': self.T0}, 'selection': {'node': 'c'},
                              'nodeEvents': {'notReadyAt': self.T0 + 30, 'deletedAt': self.T0 + 50},
                              'lostPods': [{'name': 'realtime-2', 'component': 'realtime', 'uid': 'r'},
                                           {'name': 'evaluator-2', 'component': 'evaluator', 'uid': 'e'}]}
            run = {'verdict': 'PASS', 'points': [{'c5': {'gates': {'acceptedStored': {'verdict': 'PASS'}}}}]}
            doc = nl.receipt(attempt, {'name': 'x', 'slices': {'evaluator': 3, 'realtime': 6}, 'nodeLoss': SPEC}, event, run,
                             evidence=(writes, complete, delivered))
            self.assertTrue((attempt / nl.RECEIPT).is_file())
            return doc

    def test_red_control_a_lost_slice_frame_at_120001_ms_fails(self):
        doc = self.receipt(120_001)
        self.assertEqual(doc['gates']['lostSliceDeadline']['deliveredFrame']['verdict'], 'FAIL')
        self.assertEqual(doc['verdict'], 'FAIL')

    def test_within_the_deadline_passes_and_reports_the_lost_slice_tenants(self):
        doc = self.receipt(119_999)
        g = doc['gates']['lostSliceDeadline']
        self.assertEqual((g['deliveredFrame']['verdict'], g['deliveredFrame']['n'], g['deliveredFrame']['maxMs']), ('PASS', 2, 119_999))
        self.assertEqual((g['evaluatorOutput']['verdict'], g['evaluatorOutput']['n']), ('PASS', 2))
        self.assertEqual((doc['lostSlices'], doc['verdict']), ({'realtime': [2], 'evaluator': [2]}, 'PASS'))
        self.assertEqual(doc['firstCurrent']['evaluatorOutputSecondsFromDelete'], 15.0)
        self.assertEqual(doc['outage']['uploadsAcceptedLostSliceTenants'], 0)   # no replacement Ready: no outage end
        self.assertTrue(nl.lines(doc)[0].startswith('C5(1) node loss PASS'))

    def test_an_output_missing_past_its_deadline_fails(self):
        writes, complete, delivered, _ = self.evidence(900)
        ev = {w[0] for w in writes}
        g = nl.slice_gate(writes, {}, delivered, t0=self.T0, end_ms=int(self.T0 * 1000) + 900_000,
                          realtime_tenants=set(), evaluator_tenants=ev)
        self.assertEqual((g['evaluatorOutput']['verdict'], g['evaluatorOutput']['missingPastDeadline']), ('FAIL', 2))

    def test_no_event_is_unmeasured_never_green(self):
        for event in ({'status': 'REFUSED', 'reason': 'no node'}, {'status': 'NOT_ARMED'}, None):
            with tempfile.TemporaryDirectory() as tmp:
                doc = nl.receipt(Path(tmp), {'name': 'x'}, event, None)
            self.assertEqual(doc['verdict'], 'UNMEASURED')


class CaseField(unittest.TestCase):
    def build(self, **changes):
        with tempfile.TemporaryDirectory() as tmp:
            c = kc.k_case(tmp)
            c['workload'] = dict(c['workload'], loadSeconds=1500)
            c.update(changes)
            return case_file.build_manifest(c, check_git=False)['standard']['profile']['workload'], c

    def test_the_spec_reaches_the_workload_without_the_snapshot_and_is_off_by_default(self):
        target = kc.k_case('/tmp')['target']['kind']
        mode = 'droplet' if target == 'paid' else 'pods'
        w, _ = self.build(nodeLoss=dict(SPEC, mode=mode, snapshot=None))
        self.assertEqual(w['nodeLoss'], dict(SPEC, mode=mode))
        w, _ = self.build()
        self.assertNotIn('nodeLoss', w)

    def test_bad_specs_and_combinations_are_refused(self):
        target = kc.k_case('/tmp')['target']['kind']
        good = 'droplet' if target == 'paid' else 'pods'
        bad = 'pods' if good == 'droplet' else 'droplet'
        for spec, code in ((dict(SPEC, mode=good, eventAtSeconds=30, snapshot=None), 'CASE_NODE_LOSS'),
                           (dict(SPEC, mode=good, armSeconds=900, snapshot=None), 'CASE_NODE_LOSS'),
                           (dict(SPEC, mode=bad, snapshot=None), 'CASE_NODE_LOSS_MODE_FOR_TARGET'),
                           (dict(SPEC, mode=good, snapshot='Bad Name'), 'CASE_NODE_LOSS_SNAPSHOT')):
            with self.assertRaisesRegex(case_file.CaseError, code):
                self.build(nodeLoss=spec)
        with self.assertRaisesRegex(case_file.CaseError, 'CASE_NODE_LOSS_RUNS_ALONE'):
            self.build(nodeLoss=dict(SPEC, mode=good, snapshot=None),
                       rollingRestart={'segmentSeconds': 300, 'roles': ['api'], 'perRoleSeconds': 75})

    def test_the_committed_cases(self):
        for name, mode in (('nodeloss-paid-round6', 'droplet'), ('r6-nodeloss-200-prepaid', 'pods')):
            c = case_file.load(HERE / 'rehearsal-cases' / (name + '.json'))
            self.assertEqual((c['nodeLoss']['mode'], c['nodeLoss']['snapshot']), (mode, None))
        for name in ('3k-paid-round6', 'r6-shakeout-200-prepaid'):
            self.assertNotIn('nodeLoss', case_file.load(HERE / 'rehearsal-cases' / (name + '.json')))


ADMISSION = {'campaign': 'r6nl3k', 'caseName': 'ladder', 'namespacePrefix': 'ns-synth-', 'ownerLabel': 'nl-owner',
             'context': 'ctx', 'appPool': 'r6nl3k-app', 'pgPool': 'r6nl3k-pg', 'pgTaint': 't=1:NoSchedule',
             'storeNamespace': STORE, 'appShape': 'g-8vcpu-32gb', 'pgShape': 'g-8vcpu-32gb', 'appCount': 3, 'pgCount': 1,
             'appHourlyUsd': 0.375, 'pgHourlyUsd': 0.375, 'ceilingUsd': 10}


def in_lane(lane, code):
    done = subprocess.run(['/usr/bin/python3', '-B', '-c', 'import sys, json; sys.path.insert(0, %r)\n%s' % (str(lane), code)],
                          capture_output=True, text=True, timeout=60, cwd=str(lane))
    if done.returncode:
        raise AssertionError(done.stderr[-2000:])
    return json.loads(done.stdout.strip().splitlines()[-1])


class PaidTeardown(unittest.TestCase):
    """fleet.delete_droplet and verify-close.py with a mocked provider (fleet.cmd): a droplet that vanished mid-run or was
    replaced neither stays behind unseen nor fails the absence check falsely."""

    def lane(self, tmp):
        lane = Path(tmp) / 'lane'
        lane.mkdir()
        for name in ('fleet.py', 'verify-close.py'):
            shutil.copyfile(HERE / 'paid-launcher' / name, lane / name)
        (lane / 'admission.json').write_text(json.dumps(ADMISSION))
        (lane / 'opening.json').write_text(json.dumps({'utc': '2026-12-02T00:00:00+00:00', 'pools': {}, 'volumeIds': [],
                                                       'snapshotIds': [], 'rates': {'r6nl3k-app': 0.375, 'r6nl3k-pg': 0.375}}))
        (lane / 'armed.json').write_text(json.dumps({'utc': '2026-12-02T00:00:00+00:00', 'retireAt': '2026-12-02T05:00:00+00:00',
                                                     'storageReserveUsd': 1.5}))
        workers = {'n%d' % i: {'pool': 'r6nl3k-app', 'nodeUid': 'u%d' % i, 'dropletId': 100 + i, 'ready': True} for i in range(3)}
        workers['pg0'] = {'pool': 'r6nl3k-pg', 'nodeUid': 'p', 'dropletId': 200, 'ready': True}
        (lane / 'worker-ids.json').write_text(json.dumps(workers))
        return lane

    def test_delete_checks_the_droplet_records_custody_first_and_refuses_a_stranger(self):
        with tempfile.TemporaryDirectory() as tmp:
            lane = self.lane(tmp)
            got = in_lane(lane, '''
import fleet
calls = []
def cmd(args, timeout=90):
    calls.append(args)
    if args[:3] == ['/snap/bin/doctl', 'compute', 'droplet'] and args[3] == 'get':
        return json.dumps([{'id': int(args[4]), 'name': 'n1' if args[4] == '101' else 'someone-else', 'tags': ['nl-owner']}])
    if args[3] == 'delete':
        assert fleet.read(fleet.NODE_LOSS)['deleted'][-1]['dropletId'] == int(args[4])   # custody before the request
    return ''
fleet.cmd = cmd
out = {'result': fleet.delete_droplet('n1')}
for name in ('pg0', 'n2', 'nope'):
    try:
        fleet.delete_droplet(name)
        out[name] = 'DELETED'
    except ValueError as error:
        out[name] = str(error).split(':')[0]
out['deletes'] = [c for c in calls if c[3] == 'delete']
print(json.dumps(out))
''')
        self.assertEqual(got['result']['dropletId'], 101)
        self.assertEqual((got['pg0'], got['n2'], got['nope']),
                         ('NODE_LOSS_NOT_AN_APP_NODE', 'NODE_LOSS_DROPLET_OWNERSHIP', 'NODE_LOSS_NOT_AN_APP_NODE'))
        self.assertEqual(got['deletes'], [['/snap/bin/doctl', 'compute', 'droplet', 'delete', '101', '--force']])

    def verify(self, live, replacement=None):
        with tempfile.TemporaryDirectory() as tmp:
            lane = self.lane(tmp)
            (lane / 'node-loss-droplets.json').write_text(json.dumps({'deleted': [{'node': 'n1', 'dropletId': 101}]}))
            if replacement:
                workers = json.loads((lane / 'worker-ids.json').read_text())
                workers['n3'] = {'pool': 'r6nl3k-app', 'nodeUid': 'u3', 'dropletId': replacement, 'ready': True}
                (lane / 'worker-ids.json').write_text(json.dumps(workers))
            return in_lane(lane, '''
import fleet, runpy
def cmd(args, timeout=90):
    if 'droplet' in args and 'list' in args:
        return json.dumps([{'id': i, 'tags': []} for i in %r])
    if 'node-pool' in args or ('volume' in args) or ('snapshot' in args):
        return '[]'
    return ''
fleet.cmd = cmd
try:
    runpy.run_path('verify-close.py', run_name='__main__')
except SystemExit as stop:
    code = stop.code
print(json.dumps(dict(fleet.read('provider-close.json'), exit=bool(code))))
''' % (live,))

    def test_a_vanished_droplet_does_not_fail_the_absence_check_and_its_replacement_hour_is_charged(self):
        got = self.verify([])
        self.assertEqual((got['empty'], got['exit'], got['nodeLossDroplets'], got['nodeLossReplacementUsd']),
                         (True, False, [101], 0.375))

    def test_a_replacement_or_a_lingering_deleted_droplet_is_still_remaining(self):
        self.assertEqual(self.verify([555], replacement=555)['remaining']['droplets'], [555])
        self.assertEqual(self.verify([101])['remaining']['droplets'], [101])
        self.assertFalse(self.verify([101])['empty'])


if __name__ == '__main__':
    unittest.main()
