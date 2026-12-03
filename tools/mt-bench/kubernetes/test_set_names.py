"""The harness names the evaluator and realtime sets from the render (deploy A1 names them per K), never a literal."""
import json
import os
from pathlib import Path
import tempfile
import unittest

import case_file
import k_instr
import node_loss
import plannable
import set_names as sn

HERE = Path(__file__).resolve().parent


def sts(role, name, k=None, kind='StatefulSet'):
    labels = {sn.COMPONENT: role, **({sn.SLICES: str(k)} if k is not None else {})}
    return {'apiVersion': 'apps/v1', 'kind': kind, 'metadata': {'name': name, 'labels': dict(labels)},
            'spec': {'selector': {'matchLabels': dict(labels)}, 'template': {'metadata': {'labels': dict(labels)},
                                                                            'spec': {'containers': [{'name': role}]}}}}


def render(*objs):
    return {'apiVersion': 'v1', 'kind': 'List', 'items': list(objs)}


class Resolve(unittest.TestCase):
    def test_a1_sets_are_found_by_component_and_their_k_checked(self):
        r = render(sts('evaluator', 'evaluator-k6', 6), sts('realtime', 'realtime-k3', 3), sts('api', 'api', kind='Deployment'))
        self.assertEqual(sn.role_workload(r, 'evaluator', 6), 'StatefulSet/evaluator-k6')
        self.assertEqual(sn.role_workload(r, 'realtime', 3), 'StatefulSet/realtime-k3')
        self.assertEqual(sn.role_workload(r, 'api'), 'Deployment/api')
        with self.assertRaisesRegex(sn.Mismatch, 'ROLE_SET_SLICES:realtime'):
            sn.role_workload(r, 'realtime', 9)

    def test_a_pre_a1_render_resolves_the_same_way(self):
        self.assertEqual(sn.role_workload(render(sts('evaluator', 'evaluator')), 'evaluator', 1), 'StatefulSet/evaluator')

    def test_two_sets_of_a_role_or_none_refuse(self):
        both = render(sts('realtime', 'realtime-k3', 3), sts('realtime', 'realtime-k6', 6))   # between apply and prune
        with self.assertRaisesRegex(sn.Mismatch, 'ROLE_SET_AMBIGUOUS:realtime:2'):
            sn.role_workload(both, 'realtime', 3)
        with self.assertRaisesRegex(sn.Mismatch, 'ROLE_SET_ABSENT:evaluator:0'):
            sn.role_workload(both, 'evaluator')

    def test_inventory_pod_names_and_ordinals(self):
        inv = {'workloads': {'evaluator-k6': {'kind': 'StatefulSet', 'component': 'evaluator'},
                             'primer': {'kind': 'Job', 'component': 'operator'}}}
        self.assertEqual(sn.inventory_workload(inv, 'evaluator'), 'StatefulSet/evaluator-k6')
        self.assertEqual(sn.pod_name('StatefulSet/evaluator-k6', 4), 'evaluator-k6-4')
        self.assertEqual((sn.ordinal('evaluator-k6-4'), sn.ordinal('evaluator-k6-4', 'StatefulSet/evaluator-k6'),
                          sn.ordinal('evaluator-k6-4', 'StatefulSet/evaluator-k3'), sn.ordinal('api-5d-x')), (4, 4, None, None))


class FakeTsdb:
    """Counters of three restarted realtime Pods named per K (realtime-k3-<i>), 5 s samples; each new process reads
    READS full reads at RATE per second, then one per 30 s; CPU MS per full read while priming, 0.1 core after."""

    def __init__(self, began, plan):
        self.began, self.plan = began, plan

    def query(self, expr, at):
        assert 'process_start_time_seconds' in expr, expr
        return [{'labels': {'pod': pod}, 'value': start} for pod, (start, *_rest) in self.plan.items()]

    def query_range(self, expr, start, end, step):
        out = []
        for pod, (begin, reads, rate, ms) in self.plan.items():
            values, t = [], begin + 2
            while t <= end:
                busy, tail = min(t - begin, reads / rate), max(0, t - begin - reads / rate)
                value = int(rate * busy + tail / 30) if 'full_reads' in expr else rate * busy * ms / 1000 + 0.1 * tail
                values.append((t, str(value)))
                t += step
            out.append({'labels': {'pod': pod}, 'values': values})
        return out


class RestartAttribution(unittest.TestCase):
    """A restart segment and a lost slice are still attributed to the right slice with the per-K names."""

    def test_priming_cpu_per_full_read_is_per_pod_and_per_node_with_the_new_names(self):
        began = 1000.0
        plan = {'realtime-k3-2': (began + 10, 1000, 4.0, 300), 'realtime-k3-1': (began + 290, 1000, 4.0, 300),
                'realtime-k3-0': (began + 560, 1000, 6.0, 190)}
        with tempfile.TemporaryDirectory() as tmp:
            load, case = Path(tmp) / 'load', Path(tmp) / 'case'
            (case / 'observer').mkdir(parents=True)
            load.mkdir()
            (load / 'rolling-restart.json').write_text(json.dumps({'restartStartedAt': began, 'restartEndedAt': began + 830,
                                                                   'roles': [{'role': 'realtime', 'status': 'SETTLED'}]}))
            (load / 'after.json').write_text(json.dumps({'pods': {'realtime-k3-0': {'nodeName': 'n-8358'},
                                                                  'realtime-k3-1': {'nodeName': 'n-8168'},
                                                                  'realtime-k3-2': {'nodeName': 'n-8168'}}}))
            (case / 'observer' / 'nodes.json').write_text(json.dumps({'n-8358': {'cpuModel': 'Xeon 8358'},
                                                                      'n-8168': {'cpuModel': 'Xeon 8168'}}))
            got = k_instr.priming_cpu_per_full_read(load, FakeTsdb(began, plan), case)
        self.assertEqual(got['verdict'], 'OBSERVED')
        self.assertEqual(sorted(got['byPod']), ['realtime-k3-0', 'realtime-k3-1', 'realtime-k3-2'])
        slow, fast = got['byPod']['realtime-k3-1'], got['byPod']['realtime-k3-0']
        self.assertEqual((slow['node'], slow['cpuModel'], fast['node'], fast['cpuModel']), ('n-8168', 'Xeon 8168', 'n-8358', 'Xeon 8358'))
        self.assertAlmostEqual(slow['cpuMsPerFullRead'], 300, delta=15)
        self.assertAlmostEqual(fast['cpuMsPerFullRead'], 190, delta=15)
        self.assertEqual(got['byNode']['n-8168']['pods'], ['realtime-k3-1', 'realtime-k3-2'])
        self.assertTrue(slow['recoverySeconds'] < 300 and not slow['overSoftTarget'])

    def test_a_lost_or_restarted_pod_maps_to_its_slice(self):
        event = {'lostPods': [{'name': 'realtime-k3-2', 'component': 'realtime'}, {'name': 'evaluator-k6-5', 'component': 'evaluator'},
                              {'name': 'api-5d-x', 'component': 'api'}]}
        self.assertEqual(node_loss.lost_slices(event), {'realtime': {2}, 'evaluator': {5}})
        seq = {'old-a': [(0.1, True), (3.0, False)], 'new-c': [(4.0, False), (120.0, True)], 'new-b': [(125.0, False), (390.0, True)]}
        row = k_instr.per_slice({'role': 'realtime', 'readinessTransitions': seq})
        self.assertEqual((row['perSliceSeconds'], row['overSoftTarget'], row['notReadyWithinBound']), ([120.0, 270.0], 0, 0))

    def test_warmup_owners_are_keyed_by_the_rendered_pod_names(self):
        inv = {'slices': {'evaluator': 2, 'realtime': 1},
               'workloads': {'evaluator-k2': {'kind': 'StatefulSet', 'component': 'evaluator', 'replicas': 2},
                             'realtime-k1': {'kind': 'StatefulSet', 'component': 'realtime', 'replicas': 1}}}
        import uuid
        own = plannable.ownership([str(uuid.UUID(int=i * 7919 + 1, version=4)) for i in range(40)], inv)
        self.assertEqual(sum(own['evaluator']['perOrdinal']), 40)
        self.assertEqual(sn.pod_name(sn.inventory_workload(inv, 'evaluator'), 1), 'evaluator-k2-1')


CASE = os.environ.get('NS_SETNAMES_CASE', str(HERE / 'rehearsal-cases' / 'r6-shakeout-200-prepaid.json'))


class RenderedCase(unittest.TestCase):
    """The 200 prepaid case rendered offline against its pinned deploy (A1 and later) finds both sets."""

    def test_the_200_prepaid_case_renders_and_names_both_sets(self):
        case = case_file.load(Path(CASE))
        checkout = case_file.pin_checkout('deploy', case['pins']['deploy']['commit'])
        if not Path(checkout).is_dir():
            raise unittest.SkipTest('the case pins are not checked out on this host: ' + str(checkout))
        import rehearse
        with tempfile.TemporaryDirectory() as tmp:
            rehearse.render(case, Path(tmp) / 'out')
            directory, = [d for d in (Path(tmp) / 'out').iterdir() if d.is_dir()]
            rendered = json.loads((directory / 'render.json').read_bytes())
            inventory = json.loads((directory / 'inventory.json').read_bytes())
            roles = json.loads((directory / 'native-run-template.json').read_bytes())['roles']
        k = inventory['slices']
        for role in ('evaluator', 'realtime'):
            workload = sn.role_workload(rendered, role, k[role])
            self.assertEqual(workload, 'StatefulSet/%s-k%d' % (role, k[role]))
            self.assertEqual(roles[role]['workload'], workload)
            self.assertEqual(sn.inventory_workload(inventory, role), workload)
        self.assertEqual(inventory['imageDeployCommit'], case['pins']['deploy']['commit'])


if __name__ == '__main__':
    unittest.main()
