"""The paid launcher's fit takes node counts, shapes and the PostgreSQL taint from the case's admission, not from an
earlier campaign, and counts a CronJob's pod (the round-6 device-status seal).

Run: /usr/bin/python3 -B -m unittest test_paid_fit
"""
import importlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class PaidFit(unittest.TestCase):
    def lane(self, **admission):
        """A lane directory holding the launcher scripts and an admission, with fit imported from it."""
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        for name in ('fit.py', 'fleet.py', 'launch_case.py', 'store.yaml'):
            shutil.copyfile(HERE / 'paid-launcher' / name, d / name)
        value = {'campaign': 'syn', 'context': 'synthetic', 'harness': str(HERE), 'ownerLabel': 'syn-owner',
                 'appPool': 'syn-app', 'pgPool': 'syn-pg', 'appShape': 'g-8vcpu-32gb', 'pgShape': 'g-8vcpu-32gb',
                 'appCount': 3, 'pgCount': 1, 'pgTaint': 'nominal-pg=only:NoSchedule',
                 'paidTaint': 'nightscout.org/paid-run=syn:NoSchedule', **admission}
        (d / 'admission.json').write_text(json.dumps(value))
        saved = {name: sys.modules.pop(name) for name in ('fit', 'fleet', 'launch_case') if name in sys.modules}
        sys.path.insert(0, str(d))
        try:
            fit = importlib.import_module('fit')
        finally:
            sys.path.remove(str(d))
            for name in ('fit', 'fleet', 'launch_case'):
                sys.modules.pop(name, None)
            sys.modules.update(saved)
        return fit

    def test_projected_capacity_follows_the_admission_shapes_and_counts(self):
        fit = self.lane(appCount=2, appShape='g-16vcpu-64gb', pgShape='m-16vcpu-128gb')
        free = fit.projected({'nodePools': ['syn-app', 'syn-pg']})
        self.assertEqual([len(free['syn-app']), len(free['syn-pg'])], [2, 1])
        self.assertEqual(free['syn-app'][0], (15860 - 727, 61873381376 - 931135488))
        self.assertEqual(free['syn-pg'][0], (15860 - 617, 125396086784 - 792723456))

    def test_a_shape_without_an_allocatable_figure_is_refused(self):
        fit = self.lane(appShape='c-48')
        with self.assertRaisesRegex(ValueError, 'FIT_SHAPE_UNKNOWN:c-48'):
            fit.projected({'nodePools': ['syn-app', 'syn-pg']})

    def test_the_live_fit_reads_the_case_taint_and_counts(self):
        fit = self.lane(appCount=2, pgTaint='db=only:NoSchedule')
        def node(name, pool, taints=()):
            return {'metadata': {'name': name, 'labels': {fit.POOL: pool}}, 'spec': {'taints': list(taints)},
                    'status': {'allocatable': {'cpu': '7880m', 'memory': '28Gi'},
                               'conditions': [{'type': 'Ready', 'status': 'True'}] +
                               [{'type': t, 'status': 'False'} for t in ('MemoryPressure', 'DiskPressure', 'PIDPressure')]}}
        paid = {'key': 'nightscout.org/paid-run', 'value': 'syn', 'effect': 'NoSchedule'}
        nodes = [node('a1', 'syn-app', [paid]), node('a2', 'syn-app', [paid]),
                 node('p1', 'syn-pg', [paid, {'key': 'db', 'value': 'only', 'effect': 'NoSchedule'}])]
        def cmd(argv, timeout=90):
            return json.dumps({'items': nodes if 'nodes' in argv else []})
        fit.fleet.cmd = cmd
        free = fit.live({'nodePools': ['syn-app', 'syn-pg']})
        self.assertEqual([len(free['syn-app']), len(free['syn-pg'])], [2, 1])
        nodes[2]['spec']['taints'][1]['key'] = 'nominal-pg'
        with self.assertRaises(AssertionError):
            fit.live({'nodePools': ['syn-app', 'syn-pg']})
        nodes[2]['spec']['taints'][1]['key'] = 'db'
        nodes[0]['spec']['taints'] = []   # a paid node without the paid-run taint is refused
        with self.assertRaises(AssertionError):
            fit.live({'nodePools': ['syn-app', 'syn-pg']})

    def test_a_cronjob_pod_is_counted_in_the_planned_requests(self):
        fit = self.lane()
        out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out)
        stages = out / 'syn-ladder-a1' / 'stages'
        stages.mkdir(parents=True)
        pod = {'nodeSelector': {fit.POOL: 'syn-app'},
               'containers': [{'name': 'x', 'resources': {'requests': {'cpu': '100m', 'memory': '128Mi'}}}]}
        cron = {'kind': 'CronJob', 'metadata': {'name': 'devicestatus-seal'},
                'spec': {'jobTemplate': {'spec': {'template': {'spec': pod}}}}}
        (stages / 'foundation.json').write_text(json.dumps({'items': [cron]}))
        (out / 'controller-render.json').write_text(json.dumps({'items': []}))
        (out / 'campaign.json').write_text(json.dumps({'campaign': 'syn', 'nodePools': ['syn-app', 'syn-pg'],
                                                       'standard': {'freshCopy': {'millicpu': 1, 'memoryMiB': 1}}}))
        fit.launch_case.store_resources = lambda: []
        _, pods = fit.planned(out)
        self.assertIn(('devicestatus-seal', (100, 128 * 2**20)), pods['syn-app'])


if __name__ == '__main__':
    unittest.main()
