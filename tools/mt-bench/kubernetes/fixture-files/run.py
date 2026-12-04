"""Restore a built fixture (files baked into a fixture image) in an already commissioned disposable capacity namespace.

The Job runs restore.cjs from the fixture image: sha256sum -c, plain COPY from the files, indexed and serving-role
witnesses. It keeps the Job name `bulk-fixture` (the deploy binding's placementByWorkload key)."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import catchup_alarms
import catchup_gate
import evidence_store
import kube_retry

NAME = 'bulk-fixture'
COMPONENT = 'app.kubernetes.io/component'
OWNER = 'nightscout.org/run-id'
LABELS = {COMPONENT: NAME}
DIGEST = re.compile(r'[^\s@]+@sha256:[a-f0-9]{64}')
PIN = re.compile(r'[a-f0-9]{40}')


def request(inventory, roster, spec, source, consumer, uuid_handling, streams=1, anchor=None, manifest_sha256=None):
    ns = inventory['namespace']
    if (inventory['profile'] != 'existing-capacity' or not ns.startswith('ns-synth-')
            or inventory['postgresDataChecksums']['enabled'] is not True):
        raise ValueError('BULK_FIXTURE_DISPOSABLE_CAPACITY_BINDING_REQUIRED')
    # Exclude the API tokens before creating any Kubernetes objects.
    hosts = [r['host'] for r in roster]
    ids = [str(uuid.UUID(r['id'])) for r in sorted(roster, key=lambda row: row['host'])]
    if (len(ids) < 2 or len(set(ids)) != len(ids) or len(set(hosts)) != len(ids)
            or any(not host.endswith('.test') for host in hosts)
            or not all(PIN.fullmatch(source.get(key, '')) for key in ('core', 'deploy', 'harness'))
            or source['deploy'] != inventory['imageDeployCommit'] or source['core'] != inventory['sourceCommit']):
        raise ValueError('BULK_FIXTURE_ROSTER_OR_SOURCE')
    catchup_gate.query({'checkpoint': inventory['prefix'] + '_eval_checkpoint',
                        'writerDriven': {'lifecycle': inventory['prefix'] + '_control'},
                        'consumer': consumer}, 60)
    if not 1 <= streams <= 64:
        raise ValueError('BULK_FIXTURE_STREAMS')
    cfg = dict(namespace=ns, runId=inventory['runId'], prefix=inventory['prefix'], roster=ids,
               spec=spec, source={key: source[key] for key in ('core', 'deploy', 'harness')},
               consumer=consumer, uuidHandling=uuid_handling, streams=streams)
    if anchor is not None:
        cfg['anchorUnixMs'] = anchor
    if manifest_sha256 is not None:
        if not re.fullmatch('[0-9a-f]{64}', manifest_sha256):
            raise ValueError('BULK_FIXTURE_MANIFEST_PIN')
        cfg['manifestSha256'] = manifest_sha256
    keys = inventory.get('storageKeysNamespace')
    if keys is not None:
        if not isinstance(keys, str) or not catchup_gate.NAME.fullmatch(keys):
            raise ValueError('BULK_FIXTURE_LEAN_BINDING')
        cfg['storageKeysNamespace'] = keys
    return cfg


def manifests(cfg, image, seconds, cpu, memory, pull_secrets, placement):
    labels = {OWNER: cfg['runId'], **LABELS}
    meta = dict(namespace=cfg['namespace'], name=NAME, labels=labels)
    config = {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': meta,
              'data': {'request.json': json.dumps(cfg, separators=(',', ':'))}}
    if len(config['data']['request.json'].encode()) >= 1024 * 1024:
        raise ValueError('BULK_FIXTURE_ROSTER_TOO_LARGE')
    network = {'apiVersion': 'networking.k8s.io/v1', 'kind': 'NetworkPolicy', 'metadata': meta,
               'spec': {'podSelector': {'matchLabels': {COMPONENT: 'postgres', OWNER: cfg['runId']}},
                        'policyTypes': ['Ingress'], 'ingress': [{'from': [{'podSelector': {'matchLabels': labels}}],
                                                                'ports': [{'port': 5432, 'protocol': 'TCP'}]}]}}
    volumes = {'request': {'configMap': {'name': NAME}},
               'admin': {'secret': {'secretName': 'ns-postgres-password',
                                    'items': [{'key': 'postgres-password', 'path': 'postgres-password'}]}},
               'serving': {'secret': {'secretName': 'ns-config-api',
                                      'items': [{'key': 'ns_api_pg', 'path': 'ns_api_pg'}]}}}
    pod = {**placement, 'automountServiceAccountToken': False, 'enableServiceLinks': False, 'restartPolicy': 'Never',
           'imagePullSecrets': pull_secrets, 'securityContext': {'runAsNonRoot': True, 'runAsUser': 1000,
                                                               'seccompProfile': {'type': 'RuntimeDefault'}},
           'containers': [{'name': NAME, 'image': image, 'imagePullPolicy': 'IfNotPresent',
                           'securityContext': {'readOnlyRootFilesystem': True, 'allowPrivilegeEscalation': False,
                                               'capabilities': {'drop': ['ALL']}},
                           'resources': {'requests': {'cpu': cpu, 'memory': memory, 'ephemeral-storage': '16Mi'}},
                           'env': [{'name': 'FIXTURE_NAMESPACE',
                                    'valueFrom': {'fieldRef': {'fieldPath': 'metadata.namespace'}}}],
                           'volumeMounts': [{'name': key, 'mountPath': '/run/fixture' + ('' if key == 'request' else '-' + key),
                                             'readOnly': True} for key in volumes]}],
           'volumes': [{'name': key, **value} for key, value in volumes.items()]}
    job = {'apiVersion': 'batch/v1', 'kind': 'Job', 'metadata': meta,
           'spec': {'activeDeadlineSeconds': seconds, 'backoffLimit': 0,
                    'template': {'metadata': {'labels': labels}, 'spec': pod}}}
    return [config, network, job]


def invoke(kube, args, value=None, timeout=30):
    # A get, wait, logs or apply lost to one transient API-server error is asked again (kube_retry); create and the rest are not.
    return kube_retry.run([*kube, *args], text=True, check=True, timeout=timeout,
                          input=None if value is None else json.dumps(value), stdout=subprocess.PIPE).stdout


def save(path, value):
    with open(path, 'x', opener=lambda path, flags: os.open(path, flags, 0o600)) as file:
        json.dump(value, file, indent=2)
        file.write('\n')


def keep_exits(kube, a):
    """Record the builder Pod's `--previous` log, `lastState.terminated` and final exit before anything deletes the Job
    (a lean 1k build lost a Pod's exit reason). Evidence only: it never raises."""
    try:
        import exit_capture
        exit_capture.capture(kube, a.output.with_name(a.output.name + '.exits'), job=NAME)
    except Exception:  # noqa: BLE001
        pass


def complete(kube, end, job_uid):
    while time.monotonic() < end:
        details = json.loads(invoke(kube, ['get', 'job', NAME, '-o', 'json']))
        if details['metadata']['uid'] != job_uid:
            raise ValueError('BULK_FIXTURE_JOB_CHANGED')
        done = {x['type'] for x in details.get('status', {}).get('conditions', []) if x['status'] == 'True'}
        if 'Failed' in done or 'Complete' in done:
            return 'Complete' in done
        time.sleep(1)
    raise TimeoutError('BULK_FIXTURE_JOB_DEADLINE')


def retire(kube, call=None):
    """Remove the finished builder (Job and its Pod, the request ConfigMap, the NetworkPolicy) from the run namespace.

    A load-only build hands the database to the campaign, whose census admits only the rendered workloads: a
    completed Job Pod it did not render is refused as POD_CONTROLLER (kind rehearsal, 2026-11-26). The receipt and the
    Pod's image id are read before this runs."""
    call = call or invoke
    call(kube, ['delete', 'job', NAME, '--cascade=foreground', '--wait=true', '--timeout=120s'], timeout=150)
    for kind in ('configmap', 'networkpolicy'):
        call(kube, ['delete', kind, NAME, '--ignore-not-found=true', '--wait=true', '--timeout=60s'], timeout=90)
    left = json.loads(call(kube, ['get', 'pods', '-l', 'job-name=' + NAME, '-o', 'json']))['items']
    if left:
        raise ValueError('BULK_FIXTURE_JOB_NOT_RETIRED')
    return True


def catch_up(kube, cfg, loaded, timeout):
    prefix, consumer = cfg['prefix'], cfg['consumer']
    check = {'checkpoint': prefix + '_eval_checkpoint', 'writerDriven': {'lifecycle': prefix + '_control'},
             'consumer': consumer}
    settings = catchup_gate.settings({'windowSeconds': 30, 'pollSeconds': 5, 'deadlineSeconds': timeout})
    base = catchup_gate.query(check, settings['overdueGraceSeconds']).strip().removesuffix(';')
    stamped = int(loaded['pendingAtMs'])
    # The standard gate checks durable pending and due work. Also require a real
    # completion of the fixture's clock mark from every seeded tenant.
    ids = ','.join("'" + ident + "'::uuid" for ident in cfg['roster'][:loaded['seededTenants']])
    query = f"""WITH standard AS (SELECT ({base})::jsonb AS doc),
      still_due AS (SELECT count(*) AS n
        FROM "{prefix}_clock".tenant_write_clock c
        LEFT JOIN "{prefix}_eval_checkpoint".tenant_consumer_checkpoint p
          ON c.tenant_id=p.tenant_id AND p.consumer='{consumer}'
        WHERE c.tenant_id IN ({ids}) AND (p.work_completed[1] IS NULL
          OR p.work_completed[1]<c.last_stamp OR p.work_completed_at IS NULL
          OR p.work_completed_at<{stamped} OR p.output_revision<1))
      SELECT jsonb_set(doc, '{{pending}}', to_jsonb(greatest((doc->>'pending')::bigint,n)))::text
      FROM standard, still_due;"""
    return catchup_gate.wait(lambda: fetch(kube, query), settings)


def fetch(kube, sql, timeout=20):
    return subprocess.run([*kube, 'exec', '-i', 'postgres-0', '--', 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
                           '-U', 'postgres', '-d', 'nightscout_compose_test', '-Atq'],
                          input=sql, text=True, check=True, stdout=subprocess.PIPE, timeout=timeout).stdout


def run(a):
    read = lambda path: json.loads(Path(path).read_bytes())
    inventory, spec, source = read(a.inventory), read(a.spec), read(a.source)
    cfg = request(inventory, read(a.roster), spec, source, a.consumer, a.uuid_handling, a.streams, a.anchor, a.manifest_sha256)
    if not (DIGEST.fullmatch(a.image) or a.context.startswith('kind-') and a.image.startswith('kind.local/')):
        raise ValueError('BULK_FIXTURE_IMAGE_PIN')
    # Off kind an anchor is only the fresh one a case with catch-up alarms derives (catchup_alarms.restore_anchor_ms):
    # at most the largest warn window and one grid step before now.
    if a.anchor is not None and not a.context.startswith('kind-') and \
            not 0 <= time.time() * 1000 - a.anchor <= catchup_alarms.ANCHOR_AGE_MAX_MS:
        raise ValueError('BULK_FIXTURE_ANCHOR_MUST_BE_FRESH')
    if a.load_timeout < 1 or (a.catchup_timeout is not None and a.catchup_timeout <= 30):
        raise ValueError('BULK_FIXTURE_DEADLINE')
    kube = ['kubectl', '--context', a.context, '-n', cfg['namespace']]
    def namespace_metadata():
        return json.loads(invoke(kube, ['get', 'namespace', cfg['namespace'], '-o', 'json']))['metadata']

    namespace = namespace_metadata()
    if namespace['labels'].get(OWNER) != cfg['runId'] or namespace.get('deletionTimestamp'):
        raise ValueError('BULK_FIXTURE_NAMESPACE_OWNER')
    postgres = json.loads(invoke(kube, ['get', 'statefulset', 'postgres', '-o', 'json']))
    env = postgres['spec']['template']['spec']['containers'][0]['env']
    if (postgres['metadata']['labels'].get(OWNER) != cfg['runId']
            or {'name': 'POSTGRES_INITDB_ARGS', 'value': '--data-checksums'} not in env):
        raise ValueError('BULK_FIXTURE_POSTGRES_BINDING')
    service = json.loads(invoke(kube, ['get', 'service', 'postgres', '-o', 'json']))
    if (service['metadata']['labels'].get(OWNER) != cfg['runId']
            or not all(postgres['spec']['template']['metadata']['labels'].get(q) == v
                       for q, v in service['spec']['selector'].items())
            or service['spec']['type'] != 'ClusterIP' or service['spec']['ports'][0]['port'] != 5432):
        raise ValueError('BULK_FIXTURE_POSTGRES_SERVICE')
    def postgres_uid():
        return json.loads(invoke(kube, ['get', 'pod', 'postgres-0', '-o', 'json']))['metadata']['uid']

    database_pod = postgres_uid()
    started = time.monotonic()
    config, network, job = manifests(cfg, a.image, a.load_timeout, a.cpu, a.memory,
                                     inventory.get('imagePullSecrets', []),
                                     inventory.get('placementByWorkload', {}).get(NAME, inventory.get('placement', {})))
    for obj in (config, network):
        invoke(kube, ['create', '-f', '-'], obj)
    job_uid = json.loads(invoke(kube, ['create', '-f', '-', '-o', 'json'], job))['metadata']['uid']
    try:
        ok = complete(kube, started + a.load_timeout + 5, job_uid)
    except Exception:
        keep_exits(kube, a)
        raise
    if not ok:
        keep_exits(kube, a)
    raw = invoke(kube, ['logs', 'job/' + NAME])
    try:
        record = json.loads(raw.splitlines()[-1])
    except (ValueError, IndexError):
        record = {'status': 'UNMEASURED', 'code': 'BULK_FIXTURE_JOB_RECEIPT_MISSING'}
    if not isinstance(record, dict):
        record = {'status': 'UNMEASURED', 'code': 'BULK_FIXTURE_JOB_RECEIPT_MISSING'}
    if record.get('status') == 'LOADED' and (
            not ok or record.get('streams') != cfg['streams'] or record.get('source') != cfg['source']
            or record.get('tenants') != len(cfg['roster']) or record.get('dataChecksums') != 'on'
            or record.get('storageKeysNamespace') != cfg.get('storageKeysNamespace')
            or not re.fullmatch('[0-9a-f]{64}', str(record.get('fixture', {}).get('manifestSha256')))
            or cfg.get('manifestSha256', record['fixture']['manifestSha256']) != record['fixture']['manifestSha256']):
        record.update(status='UNMEASURED', code='BULK_FIXTURE_LOAD_RECEIPT')
    if not ok or record.get('status') != 'LOADED':
        save(a.output, record)
        raise RuntimeError(record.get('code', 'BULK_FIXTURE_JOB_FAILED'))
    pods = json.loads(invoke(kube, ['get', 'pods', '-l', 'job-name=' + NAME, '-o', 'json']))['items']
    pod, = pods
    actor, = pod['status']['containerStatuses']
    if (not any(ref['uid'] == job_uid and ref.get('controller') for ref in pod['metadata']['ownerReferences'])
            or pod['spec']['containers'][0]['image'] != a.image or not actor['imageID']
            or actor['state']['terminated']['exitCode'] != 0):
        raise ValueError('BULK_FIXTURE_BUILDER_POD_BINDING')
    if namespace_metadata()['uid'] != namespace['uid'] or postgres_uid() != database_pod:
        raise ValueError('BULK_FIXTURE_BINDING_CHANGED')
    record.update(image=a.image, observedImageId=actor['imageID'], namespace=cfg['namespace'], runId=cfg['runId'],
                  namespaceUid=namespace['uid'], postgresPodUid=database_pod, jobUid=job_uid,
                  builderPodUid=pod['metadata']['uid'], jobSeconds=round(time.monotonic() - started, 3))
    try:
        if a.catchup_timeout is not None:
            record['catchUp'] = catch_up(kube, cfg, record, a.catchup_timeout)
            if record['catchUp']['samples'][-1]['tenants'] != record['tenants']:
                raise ValueError('BULK_FIXTURE_CATCHUP_ROSTER')
        if postgres_uid() != database_pod:
            raise ValueError('BULK_FIXTURE_POSTGRES_POD_CHANGED')
        if a.catchup_timeout is not None:
            record.update(status='VERIFIED', readySeconds=round(time.monotonic() - started, 3))
        else:
            record['jobRetired'] = retire(kube)
    except Exception as error:
        record.update(status='UNMEASURED', catchUp=getattr(error, 'record', {'code': str(error)}))
        raise
    finally:
        save(a.output, record)
        if a.evidence_key:
            evidence_store.Store.from_env().put(a.evidence_key, a.output.read_bytes())
    return record


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for item in ('context', 'image', 'consumer'):
        cli.add_argument('--' + item, required=True)
    for item in ('inventory', 'source', 'spec', 'roster', 'output'):
        cli.add_argument('--' + item, required=True, type=Path)
    cli.add_argument('--uuid-handling', action=argparse.BooleanOptionalAction, default=True)
    cli.add_argument('--load-timeout', type=int, required=True)
    finish = cli.add_mutually_exclusive_group(required=True)
    finish.add_argument('--catchup-timeout', type=int)
    finish.add_argument('--load-only', action='store_true', help='Finish at LOADED for independent campaign catch-up')
    cli.add_argument('--cpu', default='500m')
    cli.add_argument('--memory', default='512Mi')
    cli.add_argument('--streams', type=int, default=4, help='Fixture files copied at once')
    cli.add_argument('--anchor', type=int, help='restore with the history ending at this 5-minute grid point (off kind: the fresh one catch-up alarms derive)')
    cli.add_argument('--manifest-sha256', help='The fixture MANIFEST.json digest the restore must find')
    cli.add_argument('--evidence-key')
    args = cli.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        cli.error('Supply a new output file in the run evidence directory')
    run(args)


if __name__ == '__main__':
    main()
