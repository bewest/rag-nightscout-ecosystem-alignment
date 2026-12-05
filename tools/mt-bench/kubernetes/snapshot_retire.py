"""Retire one rerun snapshot (rerun_snapshot.py) from the workstation, at the end of its window, retrying until done.

`rerun_snapshot.arm_retire_timer` arms a user timer for the window's end whose service runs this file with kubectl. A
failed attempt exits non-zero and systemd restarts it after a bounded pause (Restart=on-failure), so a transient API
error never ends it; an error no retry can cure (exit 2) stops it and stays visible in `rerun_snapshot.py status`. Every
step is idempotent: a content or catalogue object already gone is skipped, so a retry finishes what an earlier attempt
started. Deletion is scoped to the snapshot's own handles: only the contents the manifest names, each checked against the
manifest's provider handle and fixture label before it is touched, then the catalogue entry (so its absence means done).

Each attempt records itself in the snapshot's small local state file (`state_path`), which `status` reads.

  python3 snapshot_retire.py retire DIGEST CONTEXT
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

CONTROL_NS = 'bench-control'
FIXTURE_LABEL = 'nightscout.org/fixture'
CONTENTS = '/apis/snapshot.storage.k8s.io/v1/volumesnapshotcontents/'
GONE_SECONDS = 300
PERMANENT = 2   # exit status systemd is told not to restart on (RestartPreventExitStatus)


def state_dir():
    return Path(os.environ.get('NIGHTSCOUT_RETIRE_STATE') or Path.home() / '.local/state/nightscout-rerun-retire')


def state_path(digest):
    return state_dir() / (digest + '.json')


def read_state(digest):
    path = state_path(digest)
    return json.loads(path.read_text()) if path.is_file() else {}


def write_state(digest, **fields):
    path = state_path(digest)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(read_state(digest), digest=digest, **fields), indent=1))
    tmp.replace(path)


class Kubectl:
    """The API server through the workstation's kubectl: `get --raw`, `delete --raw`, and `patch` for the one PATCH
    retire makes (a content's deletion policy). `request` returns the decoded body, or None on NotFound."""

    def __init__(self, context, kubectl='kubectl'):
        self.base = [kubectl, '--context', context, '--request-timeout=60s']

    def request(self, method, path, body=None, content_type=None):
        if method == 'PATCH':
            assert path.startswith(CONTENTS)
            argv = ['patch', 'volumesnapshotcontent', path[len(CONTENTS):], '--type=merge', '-p', json.dumps(body)]
        else:
            argv = [{'GET': 'get', 'DELETE': 'delete'}[method], '--raw', path]
        done = subprocess.run(self.base + argv, capture_output=True, text=True, timeout=120)
        if done.returncode:
            if 'NotFound' in done.stderr:
                return None
            raise RuntimeError('KUBECTL_%s_FAILED: %s' % (method, done.stderr[-300:]))
        return json.loads(done.stdout) if done.stdout.strip().startswith('{') else {}


def retire_at_ms(identity):
    """The snapshot's retire time: `retireAtUnixMs`. Records published before RETIRE-HOLD (2026-12-05) carry only
    `eligibleThroughUnixMs`, the same instant under its old name; the fallback can go once the retained snapshots
    r6c3k-ladder-a1 and bm510k-ladder-a1 are retired."""
    return identity['retireAtUnixMs'] if 'retireAtUnixMs' in identity else identity['eligibleThroughUnixMs']


def retire(api, digest, now=time.time, sleep=time.sleep):
    """Remove the snapshot's contents and its catalogue entry once the window has ended. Raises on any failure (the
    timer's service retries); returns the record of what was done."""
    name = 'fixture-' + digest
    cm = api.request('GET', '/api/v1/namespaces/%s/configmaps/%s' % (CONTROL_NS, name))
    if cm is None:   # the catalogue entry goes last: absent means an earlier attempt finished
        return {'catalogObject': name, 'result': 'already-retired'}
    manifest = json.loads(cm['data']['fixture.json'])
    if not manifest.get('rerun'):
        raise ValueError('NOT_A_RERUN_SNAPSHOT')
    until = retire_at_ms(json.loads(cm['data']['record.json'])['identity']) / 1000
    if now() < until:   # run by hand before the window's end: nothing to do yet
        return {'catalogObject': name, 'result': 'not-due', 'retireAtUnix': until}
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


def attempt(api, digest, now=time.time, sleep=time.sleep):
    """One timer attempt: record it, retire, record the outcome. Returns the exit status (0 done, 1 retry, 2 stop)."""
    write_state(digest, state='retiring', attempt=read_state(digest).get('attempt', 0) + 1, lastAtUnix=int(now()))
    try:
        result = retire(api, digest, now, sleep)
    except ValueError as error:   # the manifest or a content is not what retire may touch: no retry cures it
        write_state(digest, state='failed-permanent', lastError=str(error)[:300], lastAtUnix=int(now()))
        print(json.dumps({'digest': digest, 'result': 'failed-permanent', 'error': str(error)[:300]}), flush=True)
        return PERMANENT
    except Exception as error:   # an API error, a timeout: the service is restarted after its pause
        write_state(digest, state='retrying', lastError=str(error)[:300], lastAtUnix=int(now()))
        print(json.dumps({'digest': digest, 'result': 'retrying', 'error': str(error)[:300]}), flush=True)
        return 1
    if result['result'] == 'not-due':
        write_state(digest, state='retained', lastAtUnix=int(now()))
    else:
        write_state(digest, state='retired', lastError=None, lastAtUnix=int(now()))
    print(json.dumps(result, indent=1), flush=True)
    return 0


if __name__ == '__main__':
    import re
    if not (len(sys.argv) == 4 and sys.argv[1] == 'retire' and re.fullmatch(r'[0-9a-f]{16}', sys.argv[2])):
        raise SystemExit('retire CATALOG_DIGEST KUBE_CONTEXT')
    raise SystemExit(attempt(Kubectl(sys.argv[3]), sys.argv[2]))
