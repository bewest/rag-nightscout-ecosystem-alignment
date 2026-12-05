"""Retire one rerun snapshot (rerun_snapshot.py) at the end of its window, as a Kubernetes Job in bench-control.

The controller creates the Job when it registers the capture in the in-cluster catalogue (campaign.publish_capture). The
Job's Pod waits until the window ends (the catalogue record's eligibleThroughUnixMs), then deletes the snapshot's own
VolumeSnapshotContents (Delete policy first, so the CSI driver deletes the provider snapshots), then the catalogue
ConfigMap and Secret. Kubernetes retries a failed Pod (backoffLimit; a node drain is not counted), and every step is
idempotent: a content or catalogue object already gone is skipped, so a retry finishes what an earlier Pod started.
Deletion is scoped to the snapshot's own handles: only the contents the manifest names, each checked against the
manifest's provider handle and fixture label before it is touched.

The Pod runs this file with the standard library only (no harness, no kubectl): its source is the container's command,
its identity the standing `fixture-retire` ServiceAccount (fixture-retire.yaml, applied once to bench-control).

The workstation keeps a fallback and check (rerun_snapshot.arm_retire_timer, armed by verify-close): a user timer an hour
after the window's end runs the same function through kubectl. It reports `already-retired` when the Job did its job,
and otherwise retires the snapshot itself.

  python3 snapshot_retire.py retire DIGEST             in the Pod (the Job's command)
  python3 snapshot_retire.py retire DIGEST CONTEXT     the workstation fallback timer (kubectl --context CONTEXT)
"""
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

CONTROL_NS = 'bench-control'
FIXTURE_LABEL = 'nightscout.org/fixture'
ACCOUNT = 'fixture-retire'
# The controller image's own base (controller-image/Dockerfile FROM): public, pinned, Python only.
IMAGE = 'python:3.12-slim@sha256:f77ac9e44ae96ef2c90b8053ea08c31f8be030f824196b0ae4db6d462c84e51f'
BACKOFF_LIMIT = 12   # Kubernetes' own back-off (10 s doubling to 6 min): about three hours of retries
TTL_SECONDS = 7 * 86400   # the finished Job stays readable for a week, then Kubernetes removes it
CONTENTS = '/apis/snapshot.storage.k8s.io/v1/volumesnapshotcontents/'
GONE_SECONDS = 300


def job(digest, fixture_id):
    """The retirement Job for catalogue entry `fixture-<digest>`. No campaign label: a campaign's close keeps it."""
    labels = {FIXTURE_LABEL: fixture_id, 'app.kubernetes.io/name': 'fixture-retire'}
    return {'apiVersion': 'batch/v1', 'kind': 'Job',
            'metadata': {'name': 'fixture-retire-' + digest, 'namespace': CONTROL_NS, 'labels': labels},
            'spec': {'backoffLimit': BACKOFF_LIMIT, 'ttlSecondsAfterFinished': TTL_SECONDS,
                     'podFailurePolicy': {'rules': [{'action': 'Ignore', 'onPodConditions': [{'type': 'DisruptionTarget'}]}]},
                     'template': {'metadata': {'labels': labels}, 'spec': {
                         'serviceAccountName': ACCOUNT, 'restartPolicy': 'Never',
                         'containers': [{'name': 'retire', 'image': IMAGE, 'imagePullPolicy': 'IfNotPresent',
                                         'command': ['python3', '-B', '-c', Path(__file__).read_text(), 'retire', digest],
                                         'resources': {'requests': {'cpu': '10m', 'memory': '32Mi'},
                                                       'limits': {'memory': '64Mi'}}}]}}}}


class Api:
    """The API server through the Pod's ServiceAccount. `request` returns the decoded body, or None on 404."""

    def __init__(self, base=None, token=None, context=None):
        sa = Path('/var/run/secrets/kubernetes.io/serviceaccount')
        self.base = base or 'https://%s:%s' % (os.environ['KUBERNETES_SERVICE_HOST'], os.environ['KUBERNETES_SERVICE_PORT'])
        self.token = token if token is not None else (sa / 'token').read_text()
        self.context = context or ssl.create_default_context(cafile=str(sa / 'ca.crt'))

    def request(self, method, path, body=None, content_type='application/json'):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={'Authorization': 'Bearer ' + self.token, 'Content-Type': content_type})
        try:
            with urllib.request.urlopen(req, timeout=30, context=self.context) as response:
                return json.loads(response.read() or b'{}')
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise


class Kubectl:
    """The same requests through the workstation's kubectl (the fallback timer): `get --raw`, `delete --raw`, and
    `patch` for the one PATCH retire makes (a content's deletion policy)."""

    def __init__(self, context, kubectl='kubectl'):
        self.base = [kubectl, '--context', context, '--request-timeout=60s']

    def request(self, method, path, body=None, content_type=None):
        import subprocess
        if method == 'PATCH':
            assert path.startswith(CONTENTS)
            argv = ['patch', 'volumesnapshotcontent', path[len(CONTENTS):], '--type=merge', '-p', json.dumps(body)]
        else:
            argv = [{'GET': 'get', 'DELETE': 'delete'}[method], '--raw', path]
        done = subprocess.run(self.base + argv, capture_output=True, text=True, timeout=120)
        if done.returncode:
            if 'NotFound' in done.stderr or '(NotFound)' in done.stderr:
                return None
            raise RuntimeError('KUBECTL_%s_FAILED: %s' % (method, done.stderr[-300:]))
        return json.loads(done.stdout) if done.stdout.strip().startswith('{') else {}


def retire(api, digest, now=time.time, sleep=time.sleep):
    """Wait for the window's end, then remove the snapshot's contents and its catalogue entry. Raises on any failure
    (the Job retries); returns the record of what was done."""
    name = 'fixture-' + digest
    cm = api.request('GET', '/api/v1/namespaces/%s/configmaps/%s' % (CONTROL_NS, name))
    if cm is None:   # the catalogue entry goes last: absent means an earlier Pod finished
        return {'catalogObject': name, 'result': 'already-retired'}
    manifest = json.loads(cm['data']['fixture.json'])
    if not manifest.get('rerun'):
        raise ValueError('NOT_A_RERUN_SNAPSHOT')
    until = json.loads(cm['data']['record.json'])['identity']['eligibleThroughUnixMs'] / 1000
    print(json.dumps({'catalogObject': name, 'retireAtUnix': until}), flush=True)
    while now() < until:
        sleep(min(600, until - now()))
    fixture = manifest['fixtureId']
    contents = {}
    for part, content in sorted(manifest['seedContents'].items()):
        path = CONTENTS + content
        found = api.request('GET', path)
        if found is None:
            continue
        handle = (found.get('status') or {}).get('snapshotHandle')
        if handle != manifest['handles'][part] or (found['metadata'].get('labels') or {}).get(FIXTURE_LABEL) != fixture:
            raise ValueError('CONTENT_NOT_THIS_SNAPSHOT: ' + content)
        api.request('PATCH', path, {'spec': {'deletionPolicy': 'Delete'}}, 'application/merge-patch+json')
        api.request('DELETE', path)
        contents[content] = handle
    end = now() + GONE_SECONDS
    while any(api.request('GET', CONTENTS + c) is not None for c in manifest['seedContents'].values()):
        if now() >= end:
            raise TimeoutError('CONTENTS_REMAIN')
        sleep(5)
    for kind in ('secrets', 'configmaps'):
        api.request('DELETE', '/api/v1/namespaces/%s/%s/%s' % (CONTROL_NS, kind, name))
    return {'catalogObject': name, 'fixtureId': fixture, 'contentsDeleted': contents, 'result': 'retired'}


if __name__ == '__main__':
    if not (len(sys.argv) in (3, 4) and sys.argv[1] == 'retire' and len(sys.argv[2]) == 16
            and set(sys.argv[2]) <= set('0123456789abcdef')):
        raise SystemExit('retire CATALOG_DIGEST [KUBE_CONTEXT]')
    api = Kubectl(sys.argv[3]) if len(sys.argv) == 4 else Api()
    print(json.dumps(dict(retire(api, sys.argv[2]), by='workstation fallback' if len(sys.argv) == 4 else 'cluster job'),
                     indent=1), flush=True)
