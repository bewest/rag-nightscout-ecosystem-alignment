"""The node-removal timeline probe against a fake provider and cluster (mocked doctl, kubectl, systemd). No real call."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

import node_removal_probe as nrp


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat().replace('+00:00', 'Z')


class Fake:
    """One probe node (droplet 7001). After the droplet delete: NotReady at +NOT_READY s, Node gone at +GONE s, the Pod
    deleted then, recreated on a shared node and Ready READY s after the request. REPLACE adds a pool replacement droplet."""

    def __init__(self, *, not_ready=40, gone=55, ready=70, replace=True, pod_node='nlprobe-x-node', droplet_name=None):
        self.t = 1_000_000.0
        self.calls = []
        self.not_ready, self.gone, self.ready, self.replace = not_ready, gone, ready, replace
        self.pod_node, self.droplet_name = pod_node, droplet_name
        self.pool = None
        self.deleted_at = None
        self.pool_deleted = False
        self.ns = False
        self.sts = False

    def clock(self):
        return self.t

    def sleep(self, s):
        self.t += s

    def since(self):
        return None if self.deleted_at is None else self.t - self.deleted_at

    def __call__(self, argv, data=None):
        argv = [str(a) for a in argv]
        self.calls.append(argv)
        a = ' '.join(argv)
        owner = 'nlprobe-x'
        if 'compute size list' in a:
            return json.dumps([{'slug': 's-1vcpu-2gb', 'price_hourly': 0.01786}])
        if 'node-pool list' in a:
            if self.pool is None or self.pool_deleted:
                return '[]'
            nodes = [] if self.deleted_at is not None and not self.replace else [{'droplet_id': '7001' if self.deleted_at is None else '7002'}]
            return json.dumps([dict(self.pool, nodes=nodes)])
        if 'node-pool create' in a:
            self.pool = {'id': 'pool-1', 'name': owner, 'tags': [owner], 'labels': {'lane': owner}}
            return json.dumps([self.pool])
        if 'node-pool delete' in a:
            self.pool_deleted = True
            return ''
        if 'droplet get' in a:
            return json.dumps([{'id': 7001, 'name': self.droplet_name or 'nlprobe-x-node'}])
        if 'droplet delete' in a:
            self.deleted_at = self.t
            return ''
        if 'droplet list' in a:
            live = [] if self.pool_deleted else ([{'id': 7002, 'tags': [owner]}] if self.deleted_at and self.replace else [])
            if self.deleted_at is None and not self.pool_deleted:
                live.append({'id': 7001, 'tags': [owner]})
            return json.dumps(live)
        if argv[0] in ('systemd-run', 'systemctl'):
            return ''
        if 'create namespace' in a:
            self.ns = True
            return ''
        if 'delete namespace' in a:
            self.ns = False
            return ''
        if 'get namespace' in a:
            return 'namespace/' + owner if self.ns else ''
        if 'apply -f -' in a:
            self.sts = True
            return ''
        if 'label namespace' in a:
            return ''
        if 'get nodes' in a:
            s = self.since()
            if s is not None and s >= self.gone:
                return json.dumps({'items': []})
            ready = 'True' if s is None or s < self.not_ready else 'Unknown'
            return json.dumps({'items': [{'metadata': {'name': 'nlprobe-x-node', 'uid': 'n1'},
                                          'spec': {'providerID': 'digitalocean://7001'},
                                          'status': {'conditions': [{'type': 'Ready', 'status': ready, 'lastTransitionTime': iso(self.t)}]}}]})
        if 'get pods' in a:
            if not self.sts:
                return json.dumps({'items': []})
            s = self.since()
            if s is None or s < self.gone:
                return json.dumps({'items': [{'metadata': {'name': 'probe-0', 'uid': 'old', 'creationTimestamp': iso(self.t)},
                                              'spec': {'nodeName': self.pod_node},
                                              'status': {'conditions': [{'type': 'Ready', 'status': 'True'}, {'type': 'PodScheduled', 'status': 'True'}]}}]})
            ready = 'True' if s >= self.ready else 'False'
            return json.dumps({'items': [{'metadata': {'name': 'probe-0', 'uid': 'new', 'creationTimestamp': iso(self.t)},
                                          'spec': {'nodeName': 'shared-1'},
                                          'status': {'conditions': [{'type': 'PodScheduled', 'status': 'True'},
                                                                    {'type': 'Ready', 'status': ready, 'lastTransitionTime': iso(self.t)}]}}]})
        raise AssertionError('unexpected call: ' + a)


def probe(fake, tmp):
    (Path(tmp) / 'probe-plan.json').write_text(json.dumps({'stamp': 'x'}))
    return nrp.Probe(tmp, fake, clock=fake.clock, sleep=fake.sleep)


def cutoff(fake, hours=1.5):
    return datetime.fromtimestamp(fake.t + hours * 3600, timezone.utc).isoformat()


def forbidden(calls):
    flat = [' '.join(c) for c in calls]
    return [c for c in flat if ('delete' in c and ('pod' in c.split() or 'node ' in c + ' ')) or '--grace-period' in c
            or 'cordon' in c or 'drain' in c or 'tolerationSeconds' in c or ('--force' in c and 'doctl' not in c)]


class Timeline(unittest.TestCase):
    def test_a_slow_removal_is_measured_and_says_stop_before_spend(self):
        fake = Fake(not_ready=40, gone=55, ready=70)
        with tempfile.TemporaryDirectory() as tmp:
            result = probe(fake, tmp).run(cutoff(fake))
            close = json.loads((Path(tmp) / 'probe-close.json').read_text())
            intent = json.loads((Path(tmp) / 'droplet.delete-intent.json').read_text())
        rel = result['secondsFromDeleteRequest']
        self.assertEqual((result['timeline'], result['stopRule']), ('MEASURED', 'STOP_BEFORE_SPEND'))
        self.assertTrue(70 <= result['removalSeconds'] <= 72)
        self.assertTrue(40 <= rel['nodeNotReadyAt'] <= 41 and 55 <= rel['nodeDeletedAt'] <= 56)
        self.assertTrue(55 <= rel['podDeletedAt'] <= 56 and 55 <= rel['podRecreatedAt'] <= 56 and 55 <= rel['podScheduledAt'] <= 56)
        self.assertEqual((result['replacementNode'], result['replacementDroplets'], intent['id']), ('shared-1', [7002], 7001))
        self.assertTrue(close['empty'])
        self.assertEqual(close['costUpperEstimateUsd'], round(2 * 0.01786, 4))
        self.assertEqual([c for c in fake.calls if 'droplet' in c and 'delete' in c],
                         [[nrp.DOCTL, 'compute', 'droplet', 'delete', '7001', '--force']])
        self.assertEqual(forbidden(fake.calls), [])

    def test_a_fast_removal_is_within_the_rule(self):
        fake = Fake(not_ready=10, gone=20, ready=30, replace=False)
        with tempfile.TemporaryDirectory() as tmp:
            result = probe(fake, tmp).run(cutoff(fake))
        self.assertEqual(result['stopRule'], 'WITHIN_60_S')

    def test_no_recreation_within_the_bound_stops(self):
        fake = Fake(ready=10_000)
        with tempfile.TemporaryDirectory() as tmp:
            result = probe(fake, tmp).run(cutoff(fake))
        self.assertEqual((result['timeline'], result['stopRule']), ('NOT_RECREATED_WITHIN_BOUND', 'STOP_BEFORE_SPEND'))


class Refusals(unittest.TestCase):
    def test_a_pod_not_on_the_probe_node_is_refused_before_any_delete_and_torn_down(self):
        fake = Fake(pod_node='shared-9')
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(nrp.Refused, 'PROBE_POD_NOT_ON_PROBE_NODE'):
                probe(fake, tmp).run(cutoff(fake))
            self.assertTrue(json.loads((Path(tmp) / 'probe-close.json').read_text())['empty'])
        self.assertIsNone(fake.deleted_at)
        self.assertTrue(fake.pool_deleted)

    def test_a_droplet_that_is_not_the_nodes_is_refused(self):
        fake = Fake(droplet_name='someone-else')
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(nrp.Refused, 'PROBE_DROPLET_OWNERSHIP'):
                probe(fake, tmp).run(cutoff(fake))
        self.assertIsNone(fake.deleted_at)

    def test_cutoff_and_ceiling(self):
        fake = Fake()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(nrp.Refused, 'PROBE_CUTOFF'):
                probe(fake, tmp).run(cutoff(fake, hours=0.2))
        self.assertIsNone(fake.pool)
        with tempfile.TemporaryDirectory() as tmp:
            p = probe(fake, tmp)
            p.ceiling = 0.01
            with self.assertRaisesRegex(nrp.Refused, 'PROBE_FORECAST_OVER_CEILING'):
                p.run(cutoff(fake))

    def test_the_forecast_and_the_pod_template(self):
        plan = nrp.forecast(0.01786)
        self.assertEqual((plan['seconds'], plan['upperUsd']), (2700, 0.0357))
        n = {'owner': 'nlprobe-x', 'namespace': 'nlprobe-x', 'taint': 'nightscout.org/probe=nlprobe-x:NoSchedule'}
        spec = nrp.statefulset(n)['spec']['template']['spec']
        self.assertEqual(spec['tolerations'], [{'key': 'nightscout.org/probe', 'operator': 'Equal', 'value': 'nlprobe-x',
                                                'effect': 'NoSchedule'}])
        self.assertNotIn('tolerationSeconds', json.dumps(spec))


if __name__ == '__main__':
    unittest.main()
