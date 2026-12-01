"""The namespace census admits the vcpool connector lab actors by label and controller name; any other
unrendered controller is still refused (POD_CONTROLLER)."""
import copy
import unittest

import kube_adapter as k
from test_application_topology import separate_fixture


def add_deployment(client, c, name, labels):
    meta = {'name': name, 'namespace': c['namespace'], 'uid': 'uid-' + name, 'resourceVersion': '10',
            'labels': {c['ownerLabel']: c['runId'], **labels}}
    client.objects['Deployment/' + name] = {'apiVersion': 'apps/v1', 'kind': 'Deployment', 'metadata': meta, 'spec': {}}
    rs = {'apiVersion': 'apps/v1', 'kind': 'ReplicaSet', 'metadata': {**copy.deepcopy(meta), 'name': name + '-rs', 'uid': name + '-rs',
          'ownerReferences': [{'kind': 'Deployment', 'name': name, 'uid': meta['uid'], 'controller': True}]}}
    client.replicas.append(rs)
    client.pods.append({'kind': 'Pod', 'apiVersion': 'v1', 'metadata': {**copy.deepcopy(meta), 'name': name + '-pod', 'uid': name + '-pod',
                        'ownerReferences': [{'kind': 'ReplicaSet', 'name': name + '-rs', 'uid': name + '-rs', 'controller': True}]},
                        'spec': {'nodeName': 'synthetic-worker', 'containers': [{'name': 'x', 'resources': {}}]},
                        'status': {'phase': 'Running'}})


class LabActors(unittest.TestCase):
    def setUp(self):
        self.c, self.inventory, self.rendered, self.client = separate_fixture()
        self.objects = k.validate(self.c, self.inventory, self.rendered)

    def test_connector_lab_actors_are_admitted_by_label_and_name(self):
        self.c['connectors'] = {'share': 0.25}
        for name in ('nightscout-upstream', 'connector-score'):
            add_deployment(self.client, self.c, name, {k.LAB_ACTOR_LABEL: 'vcpool-connector'})
        seen = k.observe(self.c, self.objects, self.client)
        self.assertEqual(sorted(r['workload'] for r in seen['labActors'].values()),
                         ['Deployment/connector-score', 'Deployment/nightscout-upstream'])
        self.assertFalse(any(name.startswith(('nightscout-upstream', 'connector-score')) for name in seen['pods']))

    def test_an_unlabelled_extra_deployment_is_still_refused(self):
        self.c['connectors'] = {'share': 0.25}
        add_deployment(self.client, self.c, 'nightscout-upstream', {})
        with self.assertRaisesRegex(Exception, 'POD_CONTROLLER'):
            k.observe(self.c, self.objects, self.client)

    def test_a_labelled_deployment_with_another_name_is_refused(self):
        self.c['connectors'] = {'share': 0.25}
        add_deployment(self.client, self.c, 'extra', {k.LAB_ACTOR_LABEL: 'vcpool-connector'})
        with self.assertRaisesRegex(Exception, 'POD_CONTROLLER'):
            k.observe(self.c, self.objects, self.client)

    def test_connector_lab_actors_are_refused_in_a_run_without_connectors(self):
        add_deployment(self.client, self.c, 'connector-score', {k.LAB_ACTOR_LABEL: 'vcpool-connector'})
        with self.assertRaisesRegex(Exception, 'POD_CONTROLLER'):
            k.observe(self.c, self.objects, self.client)


def add_cronjob(test, name='devicestatus-seal', rendered=True, owner_uid=None):
    """A rendered CronJob and one Job it started: the Job carries no run label (the CronJob controller copies only
    jobTemplate.metadata), its pod does (the pod template's labels)."""
    c, client = test.c, test.client
    meta = {'name': name, 'namespace': c['namespace'], 'labels': {c['ownerLabel']: c['runId']}}
    cron = {'apiVersion': 'batch/v1', 'kind': 'CronJob', 'metadata': meta,
            'spec': {'schedule': '17 * * * *', 'jobTemplate': {'spec': {'template': {'metadata': {'labels': dict(meta['labels'])},
                                                                               'spec': {'containers': [{'name': name}]}}}}}}
    if rendered:
        test.rendered.append(cron)
        test.objects = k.validate(c, test.inventory, test.rendered)
        client.objects['CronJob/' + name] = dict(copy.deepcopy(cron), metadata=dict(meta, uid='uid-' + name, resourceVersion='10'))
    job = name + '-29000017'
    client.objects['Job/' + job] = {'apiVersion': 'batch/v1', 'kind': 'Job', 'metadata': {
        'name': job, 'namespace': c['namespace'], 'uid': 'uid-' + job, 'resourceVersion': '11',
        'ownerReferences': [{'kind': 'CronJob', 'name': name, 'uid': owner_uid or 'uid-' + name, 'controller': True}]}}
    client.pods.append({'kind': 'Pod', 'apiVersion': 'v1', 'metadata': {
        'name': job + '-x', 'namespace': c['namespace'], 'uid': job + '-pod', 'resourceVersion': '12', 'labels': dict(meta['labels']),
        'ownerReferences': [{'kind': 'Job', 'name': job, 'uid': 'uid-' + job, 'controller': True}]},
        'spec': {'nodeName': 'synthetic-worker', 'containers': [{'name': name}]}, 'status': {'phase': 'Succeeded'}})


class ScheduledJobs(unittest.TestCase):
    """Deploy round 6 renders the device-status seal as an hourly CronJob; the census records its Jobs' pods apart
    from the role pods and still refuses a Job of any CronJob the render does not hold."""
    def setUp(self):
        self.c, self.inventory, self.rendered, self.client = separate_fixture()
        self.objects = k.validate(self.c, self.inventory, self.rendered)

    def test_a_pod_of_the_rendered_cronjob_is_recorded_not_refused(self):
        add_cronjob(self)
        seen = k.observe(self.c, self.objects, self.client)
        self.assertEqual([(r['workload'], r['job']) for r in seen['scheduledJobs'].values()],
                         [('CronJob/devicestatus-seal', 'devicestatus-seal-29000017')])
        self.assertIn('CronJob/devicestatus-seal', seen['objects'])
        self.assertFalse(any(name.startswith('devicestatus-seal') for name in seen['pods']))

    def test_a_job_of_an_unrendered_or_replaced_cronjob_is_refused(self):
        add_cronjob(self, rendered=False)
        with self.assertRaisesRegex(Exception, 'POD_CONTROLLER'):
            k.observe(self.c, self.objects, self.client)
        self.setUp()
        add_cronjob(self, owner_uid='uid-another')
        with self.assertRaisesRegex(Exception, 'POD_CONTROLLER'):
            k.observe(self.c, self.objects, self.client)


if __name__ == '__main__':
    unittest.main()
