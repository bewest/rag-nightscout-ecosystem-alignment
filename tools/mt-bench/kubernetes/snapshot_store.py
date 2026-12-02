"""The candidate's materialization: the restore qualification's four-claim capture and its custody (C5(4)(1)-(3), C5(5)).

A restore-only run (case field restoreOnly, restore_only.py) ends with fixture_copy.capture: CHECKPOINT, quiesce, one
VolumeSnapshot per claim (fixture-postgres, -vault, -provision-state, -primer-results), each bound content patched to
Retain and labelled nightscout.org/fixture=<run id>, and the seed run's Secrets (the restored PostgreSQL is bound to them:
deploy scripts/secrets.sh, SIGNING_KEY_MISMATCH). The Retain contents are cluster-scoped and outlive the run's namespace;
nothing else keeps them.

Custody of the Secrets (synthetic credentials): the controller publishes the capture as a ConfigMap (fixture.json) and a
Secret (secrets.private.json) named snapshot-<run id> in bench-control, labelled with the campaign so the campaign's close
deletes both. Before that close the workstation exports them (`export`) into keepDirectory/<run id>/ (0700, files 0600) and
nowhere else: not Git, not the evidence store. A run from the snapshot (case field fromSnapshot) imports that directory
(`import_`) into bench-control under its own campaign label before the controller starts; the controller syncs it to its
work directory (`sync`) and the fixture_copy restore path binds the handles statically and clones the claims.

The snapshot retires with `fixture_copy.py delete <dir> <context>` (Retain -> Delete on the four contents, delete them; the
CSI driver deletes the provider snapshots), then the workstation directory is removed.

Age: starting from the snapshot is a restore from backup of its age (C5(4)(2)). It must stay inside the premade partition
window (C1(3)): the restore premakes device-status day partitions with core scripts/seal-devicestatus.js ensurePartitions,
AHEAD_DAYS days ahead (read from the pinned core checkout, `premade_window`); the run must end before that horizon.
"""
import base64
import calendar
import json
import os
from pathlib import Path
import re
import time

import fixture_copy

CONTROL_NS = 'bench-control'
CAMPAIGN_LABEL = 'nightscout.org/campaign'
FIXTURE_LABEL = fixture_copy.FIXTURE_LABEL
PREFIX = 'snapshot-'
SEAL_SCRIPT = 'scripts/seal-devicestatus.js'
AHEAD = re.compile(r'^const AHEAD_DAYS = (\d+);', re.M)
DAY_MS = 86_400_000


class Refused(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise Refused('K8S_SNAPSHOT_' + code)


def premade_window(core_checkout, required=True):
    """{premadeDays, premadeSource}: core's AHEAD_DAYS, the days of device-status partitions the restore premakes."""
    path = Path(core_checkout) / SEAL_SCRIPT
    if not path.is_file():
        need(not required, 'PREMADE_WINDOW_SOURCE')
        return {}
    text = path.read_text()
    match = AHEAD.search(text)
    need(match is not None, 'PREMADE_WINDOW_SOURCE')
    line = text[:match.start()].count('\n') + 1
    return {'premadeDays': int(match[1]), 'premadeSource': '%s:%d' % (SEAL_SCRIPT, line)}


def captured_ms(manifest):
    return calendar.timegm(time.strptime(manifest['capturedAt'], '%Y-%m-%dT%H:%M:%SZ')) * 1000


def age(manifest, window, run_seconds, now_ms):
    """The snapshot's age at launch and whether the run ends inside the premade window. The restore premade partitions
    through the UTC day of (restore anchor + premadeDays); the run must end before that day ends.

    Reported beside it, not decided here: the harness's existing clinical-window bound (m7-joined populated_history
    eligible_through_ms, MAX_STALE_4W_MS 24 h after the anchor for the looping fixtures), which fresh_copy.loaded applies
    in the controller (OUTSIDE_CLINICAL_WINDOW). For the round-6 fixtures it is the tighter of the two."""
    import populated_history
    need(type(window.get('premadeDays')) is int and window['premadeDays'] > 0, 'PREMADE_WINDOW_UNKNOWN')
    history = manifest['restore']['history']
    anchor = history['anchorUnixMs']
    horizon = (anchor // DAY_MS + window['premadeDays'] + 1) * DAY_MS
    ends = now_ms + run_seconds * 1000
    clinical = populated_history.eligible_through_ms(history)
    return {'fixtureId': manifest['fixtureId'], 'capturedAt': manifest['capturedAt'],
            'ageSecondsAtLaunch': round((now_ms - captured_ms(manifest)) / 1000, 1),
            'restoreAnchorUnixMs': anchor, 'premadeDays': window['premadeDays'], 'premadeSource': window.get('premadeSource'),
            'premadeHorizonUnixMs': horizon, 'runEndsByUnixMs': ends, 'insideWindow': ends <= horizon,
            'clinicalWindowThroughUnixMs': clinical, 'insideClinicalWindow': ends <= clinical}


def require_inside(record):
    need(record['insideWindow'], 'OUTSIDE_PREMADE_WINDOW')
    return record


def objects(fixture_id, campaign, directory):
    """The ConfigMap (fixture.json) and Secret (secrets.private.json) that carry one capture into or out of a controller."""
    directory = Path(directory)
    labels = {CAMPAIGN_LABEL: campaign, FIXTURE_LABEL: fixture_id}
    name = PREFIX + fixture_id
    cm = {'apiVersion': 'v1', 'kind': 'ConfigMap', 'metadata': {'name': name, 'namespace': CONTROL_NS, 'labels': labels},
          'data': {fixture_copy.MANIFEST: (directory / fixture_copy.MANIFEST).read_text()}}
    secret = {'apiVersion': 'v1', 'kind': 'Secret', 'type': 'Opaque',
              'metadata': {'name': name, 'namespace': CONTROL_NS, 'labels': labels},
              'data': {fixture_copy.SECRETS: base64.b64encode((directory / fixture_copy.SECRETS).read_bytes()).decode()}}
    return cm, secret


def write_private(directory, manifest_text, secrets_bytes):
    """A capture directory as fixture_copy.read_manifest expects it: 0700, both files 0600, never overwritten."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    os.chmod(directory, 0o700)
    for name, body in ((fixture_copy.MANIFEST, manifest_text.encode()), (fixture_copy.SECRETS, secrets_bytes)):
        fd = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as out:
            out.write(body)
    manifest = fixture_copy.read_manifest(directory)
    need(manifest['fixtureId'] == directory.name, 'FIXTURE_ID')
    return manifest


def publish(k, fixture_id, campaign, directory):
    """Controller: after the capture, hand it to the workstation through bench-control. `k(args, body)` is kubectl."""
    for obj in objects(fixture_id, campaign, directory):
        k(['apply', '-f', '-', '-o', 'name'], obj)
    return {'configMap': PREFIX + fixture_id, 'secret': PREFIX + fixture_id, 'namespace': CONTROL_NS}


def _get(call, kind, name):
    return json.loads(call(['-n', CONTROL_NS, 'get', kind, name, '-o', 'json']))


def export(call, fixture_id, keep_directory):
    """Workstation, before the campaign close: bench-control -> keepDirectory/<fixture id>. `call(argv)` returns stdout."""
    cm, secret = _get(call, 'configmap', PREFIX + fixture_id), _get(call, 'secret', PREFIX + fixture_id)
    for obj in (cm, secret):
        need((obj['metadata'].get('labels') or {}).get(FIXTURE_LABEL) == fixture_id, 'OBJECT_LABEL')
    root = Path(keep_directory)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = write_private(root / fixture_id, cm['data'][fixture_copy.MANIFEST],
                             base64.b64decode(secret['data'][fixture_copy.SECRETS]))
    return summary(manifest, root / fixture_id)


def import_(call, fixture_id, directory, campaign):
    """Workstation, before the controller starts: directory/<fixture id> -> bench-control under this campaign's label."""
    source = Path(directory) / fixture_id
    manifest = fixture_copy.read_manifest(source)
    need(manifest['fixtureId'] == fixture_id, 'FIXTURE_ID')
    for obj in objects(fixture_id, campaign, source):
        call(['apply', '-f', '-'], json.dumps(obj))
    return summary(manifest, source)


def sync(call, fixture_id, root):
    """Controller: bench-control -> a private directory fixture_copy.selection('restore', ...) reads."""
    cm, secret = _get(call, 'configmap', PREFIX + fixture_id), _get(call, 'secret', PREFIX + fixture_id)
    root = Path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_private(root / fixture_id, cm['data'][fixture_copy.MANIFEST], base64.b64decode(secret['data'][fixture_copy.SECRETS]))
    return root / fixture_id


def summary(manifest, directory):
    return {'fixtureId': manifest['fixtureId'], 'directory': str(directory), 'capturedAt': manifest['capturedAt'],
            'driver': manifest['driver'], 'snapshotClass': manifest['snapshotClass'], 'sizes': manifest['sizes'],
            'providerSnapshots': manifest['handles'], 'contents': manifest['seedContents']}


def kept(contents, fixture_ids):
    """The Retain contents kept on purpose: exactly those labelled with one of the named fixture ids. Everything else is
    judged as before; nothing hides behind this list."""
    ids = set(fixture_ids)
    return sorted(x['metadata']['name'] for x in contents if (x['metadata'].get('labels') or {}).get(FIXTURE_LABEL) in ids)


def expected_ids(standard):
    """The fixture ids a campaign keeps: its own restore-only capture, or the snapshot it runs from."""
    ids = []
    if standard.get('restoreOnly'):
        ids.append(standard['restoreOnly']['campaign'] + '-ladder-a1')
    if standard.get('fromSnapshot'):
        ids.append(standard['fromSnapshot']['fixtureId'])
    return ids
