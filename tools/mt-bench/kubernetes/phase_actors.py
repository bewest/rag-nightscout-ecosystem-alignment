"""Bind consecutive workload packets to the same claims and to distinct native writers."""
import json
import time

import kube_adapter as k


def owned_uid(run, kind, name, run_id):
    # Restrict the readback to metadata, including for the private input Secret.
    result = run(['get', kind, name, '-o',
                  r'jsonpath={.metadata.uid}{" "}{.metadata.labels.nightscout\.org/run-id}'])
    uid, _, owner = result.stdout.decode().partition(' ')
    k.need(bool(uid) and owner == run_id, 'POINT_RESOURCE_OWNERSHIP:' + kind)
    return uid


def storage_identity(run, namespace, namespace_uid, run_id, claim):
    k.need(owned_uid(run, 'namespace', namespace, run_id) == namespace_uid, 'POINT_NAMESPACE_CHANGED')
    return {'namespaceUid': namespace_uid, 'postgresClaim': claim,
            'postgresClaimUid': owned_uid(run, 'pvc', claim, run_id)}


SCORED = ('FAIL', 'UNMEASURED')


def scored_point(packet):
    """A completed, scored point (FAIL or UNMEASURED), as against an interrupted collection.

    load/result.json is written only by execute()'s scoring, after every stage measure (execute.py, the
    `k.write(out/'result.json', summary)` before its refusal); experiment/result.json is written in experiment.run()'s
    finally block whether or not scoring ran. Both present with a scored verdict: the point is recorded as it scored and
    the attempt moves on (C5(1) unchanged: UNMEASURED is never PASS; the receipt takes the worst point). An interrupted
    collection has no load/result.json and stops the attempt; attach.py then still requires the point's native capture
    to be CAPTURED and complete before the next point (POINT_NATIVE_CAPTURE_CHANGED)."""
    stage = packet/'load/result.json'
    experiment = packet/'experiment/result.json'
    return (stage.is_file() and experiment.is_file() and k.document(stage).get('verdict') in SCORED
            and k.document(experiment).get('verdict') in SCORED)


def new_job(run, namespace, run_id, storage, prior, job, cutoff):
    """Retire one terminal point with UID preconditions; keep its scored artifacts on disk."""
    k.need(all(prior.get(key) == value for key, value in storage.items()), 'POINT_RESTORE_CHANGED')
    k.need(job['kind'] == 'Job' and job['metadata']['name'] == 'k6' and
           job['metadata']['namespace'] == namespace and job['metadata']['labels']['nightscout.org/run-id'] == run_id
           and job['spec']['suspend'] is True, 'POINT_JOB_DECLARATION')
    resources = [('job', 'k6', prior['jobUid'], 'apis/batch/v1', 'jobs'),
                 ('secret', 'ns-k6-inputs', prior['inputSecretUid'], 'api/v1', 'secrets')]
    for kind, name, uid, _, _ in resources:
        k.need(owned_uid(run, kind, name, run_id) == uid, 'POINT_ACTOR_CHANGED:' + kind)
    for kind, name, uid, api, plural in resources:
        # kubectl's raw DELETE sends the resource UID and cascading policy in a DeleteOptions body.
        path = f'/{api}/namespaces/{namespace}/{plural}/{name}'
        options = {'apiVersion': 'v1', 'kind': 'DeleteOptions', 'preconditions': {'uid': uid},
                   'propagationPolicy': 'Foreground'}
        run(['delete', '--raw', path, '-f', '-'], input=json.dumps(options).encode())
        while run(['get', kind, name, '--ignore-not-found', '-o', 'name']).stdout.strip():
            k.need(time.time() < cutoff, 'POINT_ACTOR_RETIRE_DEADLINE')
            time.sleep(.5)
    storage_identity_now = storage_identity(run, namespace, storage['namespaceUid'], run_id, storage['postgresClaim'])
    k.need(storage_identity_now == storage, 'POINT_RESTORE_CHANGED')
    uid = run(['create', '-f', '-', '-o', 'jsonpath={.metadata.uid}'],
              input=json.dumps(job).encode()).stdout.decode()
    k.need(bool(uid) and uid != prior['jobUid'], 'POINT_JOB_REUSED')
    return uid
