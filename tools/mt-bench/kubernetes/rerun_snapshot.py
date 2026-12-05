"""Same-day snapshot reruns (execution log, "Ruling, setup cost: same-day snapshot reruns and copy streams", 2026-12-02).

The first run of a candidate restores its fixture fresh (fresh COPY, scored as the restore stage, C5(4)). When the case
names `rerunSnapshot: {snapshotClass}`, that run also keeps its database: at LOADED, before the connectors are entered,
`cut` creates one VolumeSnapshot per fixture claim (the four claims of fixture_copy.py; the CSI driver takes each at that
moment while the roles keep running, a crash-consistent copy, as after a power loss). At the end of the run, before the
namespace is deleted, lifecycle.py finishes it with the unchanged `fixture_copy.capture` (readyToUse, Retain, the fixture
label, the original Secrets, the manifest), and the controller registers it in the in-cluster fixture catalogue
(campaign.py catalog_objects in bench-control; no campaign label, so a campaign's close keeps it).

A rerun of the same candidate names the first run's id, `rerunSnapshot: {snapshotClass, from}`. Its lookup (`choose`) finds
the catalogue entry, refuses another candidate or another fixture image, and refuses a run that would end after the
restored history's clinical window (populated_history.eligible_through_ms: 24 h after the first run's restore anchor,
MAX_STALE_4W_MS). The run then restores the four claims from the snapshot through fixture_copy's ordinary restore path
instead of the COPY Job, and its restore receipt (`receipt`) is the first run's, bound to this run's namespace, PostgreSQL
Pod and harness commit, with the catch-up starting when this run's evaluators start and the restore stage reported as
`from-snapshot` with its own time (T4, C5(2)).

The catalogue entry's key is the data spec (fixture_catalog.key) with a per-candidate seed name (`seed`), so a snapshot
never serves another candidate and never collides with a seeded fixture. A first run refuses when its candidate already
has an entry (name it with `from`, or retire it first). A capture ends in the cluster: the controller registers it with a
retirement Job (snapshot_retire.py) that deletes its contents (the CSI driver deletes the provider snapshots) and the two
catalogue objects when the window ends. The workstation keeps a fallback and check (`arm_retire_timer`).

Not here, on purpose (lane D, alignment 3c6f5dc846): no restore-only qualification case, no export or import of the
capture to the workstation, no premade-partition window (inside the 24 h clinical window for any premadeDays >= 1), no
volume warm-up, no claim resizing (the capture is of the fresh COPY volume, already sized by postgresGiB).
"""
import hashlib
import json
from pathlib import Path
import re

import fixture_copy

FIELDS = {'snapshotClass', 'from'}
NAME = re.compile(r'[a-z0-9]([a-z0-9.-]{0,61}[a-z0-9])?')
SEED_PREFIX = 'rerun-'
CUT, FINISHED, PUBLISHED = 'rerun-snapshot-cut.json', 'rerun-snapshot.json', 'rerun-snapshot-published.json'
EVALUATOR = 'app.kubernetes.io/component=evaluator'


class Refused(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise Refused('K8S_RERUN_SNAPSHOT_' + code)


def validate(spec):
    need(isinstance(spec, dict) and set(spec) <= FIELDS and 'snapshotClass' in spec
         and isinstance(spec['snapshotClass'], str) and NAME.fullmatch(spec['snapshotClass'])
         and ('from' not in spec or (isinstance(spec['from'], str) and NAME.fullmatch(spec['from']))), 'CONFIGURATION')
    return spec


def candidate_of(candidate):
    """What one candidate is (standard_case's candidate block): the images by id and the two commits."""
    return {key: candidate[key] for key in ('appImageId', 'postgresImageId', 'coreCommit', 'deployCommit')}


def seed(candidate):
    """The catalogue seed name for this candidate's snapshot (fixture_catalog.SEED: lower-case, at most 40)."""
    digest = hashlib.sha256(json.dumps(candidate_of(candidate), sort_keys=True).encode()).hexdigest()
    return SEED_PREFIX + digest[:16]


def key(data_key, candidate):
    """The catalogue key: the data spec (anchor left out: the restore shifts history onto the current grid; no PostgreSQL
    major: the seed names the PostgreSQL image by id) under this candidate's seed name."""
    history = data_key.get('history')
    if isinstance(history, dict):
        history = {k: v for k, v in history.items() if k != 'anchorUnixMs'}
    value = {k: v for k, v in data_key.items() if k != 'postgresMajor'}
    return dict(value, history=history, seed=seed(candidate))


def window(history, now_ms, run_seconds):
    """The run must end inside the restored history's clinical window (24 h after the first run's restore anchor)."""
    import populated_history
    through = populated_history.eligible_through_ms(history)
    ends = int(now_ms + run_seconds * 1000)
    record = {'restoreAnchorUnixMs': history['anchorUnixMs'], 'eligibleThroughUnixMs': through, 'runEndsByUnixMs': ends,
              'ageSecondsAtLaunch': round((now_ms - history['anchorUnixMs']) / 1000, 1)}
    need(ends <= through, 'OUTSIDE_WINDOW')
    return record


def choose(spec, record, candidate, fixture_image, now_ms, run_seconds):
    """('capture', None) for a first run, ('restore', {manifest, window}) for a rerun. `record` is the catalogue
    lookup for `key(...)` (None on a miss)."""
    validate(spec)
    if 'from' not in spec:
        need(record is None, 'EXISTS')
        return 'capture', None
    need(record is not None, 'MISSING')
    manifest = fixture_copy.read_manifest(record['directory'])
    rerun = manifest.get('rerun') or {}
    need(manifest['fixtureId'] == spec['from'], 'REFERENCE')
    need(rerun.get('candidate') == candidate_of(candidate), 'CANDIDATE')
    restore = rerun.get('restore') or {}
    need(restore.get('status') == 'LOADED' and restore.get('image') == fixture_image, 'FIXTURE_IMAGE')
    return 'restore', {'manifest': manifest, 'window': window(restore['history'], now_ms, run_seconds)}


def capture_target(directory, fresh_copy, snapshot_class):
    """The fixture_copy seed selection the first run captures into (a new private directory)."""
    import fresh_copy as copy_fixture
    claims = copy_fixture.claims(fresh_copy, fixture_copy.SEED_SIZES)
    return dict(fixture_copy.selection('seed', directory, claims['storageClass'], snapshot_class), sizes=claims['sizes'])


# Live steps. `k(args, body=None)` runs kubectl and returns stdout bytes (fixture_copy's convention).

def cut(k, namespace, snapshots, clock):
    """At LOADED: create the four VolumeSnapshots. Readiness, Retain and the manifest come at the end (`finish`)."""
    at = int(clock() * 1000)
    made = fixture_copy.create(k, namespace, snapshots['items'])
    return {'status': 'CUT', 'cutAtMs': at, 'objects': made}


def provenance(environment, control, inventory, receipt, catchup_alarms):
    """The manifest fields of a rerun capture: what fixture_copy.check_restore reads, plus the candidate, the first
    run's LOADED receipt and its catch-up alarm record."""
    return {'tenants': environment['tenantCount'], 'appImage': environment['images']['app'],
            'postgresImage': environment['images']['postgres'], 'coreCommit': control['candidate']['coreCommit'],
            'deployCommit': control['candidate']['deployCommit'], 'alignmentCommit': control['alignmentCommit'],
            'key': control['rerunCapture']['key'], 'dataChecksums': receipt.get('dataChecksums'),
            'rerun': {'candidate': candidate_of(control['candidate']), 'restore': receipt, 'catchupAlarms': catchup_alarms},
            **fixture_copy.slices_record(inventory)}


def finish(k, namespace, run_id, target, fields, until):
    """Before the namespace is deleted: the unchanged fixture_copy capture over the snapshots `cut` created."""
    return fixture_copy.capture(k, namespace, run_id, target, {'items': []}, fields, until)


def catalog_record(directory, run_id):
    import populated_history
    manifest = fixture_copy.read_manifest(directory)
    through = populated_history.eligible_through_ms(manifest['rerun']['restore']['history'])
    return {'status': 'ready', 'directory': str(directory), 'builtAt': manifest['capturedAt'],
            'identity': {'fixtureId': manifest['fixtureId'], 'volumeSnapshotContents': manifest['seedContents'],
                         'providerSnapshots': manifest['handles'], 'capturedBy': run_id, 'eligibleThroughUnixMs': through}}


def stage_seconds(stages, first, last):
    """Seconds between two lifecycle steps (runtime/stages.json), or None when either is absent."""
    times = {row['stage']: row['monoMs'] for row in stages}
    if first not in times or last not in times:
        return None
    return round((times[last] - times[first]) / 1000, 1)


def receipt(manifest, uids, source, evaluator_start_ms, timings):
    """The first run's LOADED receipt as this run's: this run's namespace, PostgreSQL Pod and source (the same
    candidate: core and deploy must match), the catch-up from this run's latest evaluator start (the evaluators start on
    the restored pending marks), and the restore stage marked from-snapshot with this run's own times."""
    rerun = manifest['rerun']
    first = rerun['restore']
    need(all(first['source'].get(part) == source[part] for part in ('core', 'deploy')), 'CANDIDATE')
    need(type(evaluator_start_ms) is int and evaluator_start_ms >= first['pendingAtMs'], 'EVALUATOR_START')
    return dict(first, source=dict(source), namespaceUid=uids[0], postgresPodUid=uids[1], pendingAtMs=evaluator_start_ms,
                restoreMode='from-snapshot',
                snapshot={'fixtureId': manifest['fixtureId'], 'capturedAt': manifest['capturedAt'],
                          'sourceLoadSeconds': first['loadSeconds'], 'sourceJobSeconds': first['jobSeconds'],
                          'sourcePendingAtMs': first['pendingAtMs'], 'sourceNamespaceUid': first['namespaceUid'],
                          'catchupStartMs': evaluator_start_ms,
                          'catchupStartBasis': 'latest evaluator container start of this run', **timings})


def prespend(m, get_json, now_s, run_seconds, control_ns='bench-control'):
    """Before a paid launcher spends: a campaign that names a snapshot (`from`) finds it in the in-cluster catalogue,
    for this candidate and fixture image, inside the window over the run it is about to buy (the controller asks the same
    again at its start). Reads the catalogue ConfigMaps only, never the Secrets. None when the campaign names no snapshot."""
    s = m['standard']
    spec = s.get('rerunSnapshot') or {}
    if 'from' not in spec:
        return None
    validate(spec)
    images = s['images']
    candidate = {'appImageId': images['app']['imageId'], 'postgresImageId': images['postgres']['imageId'],
                 'coreCommit': images['app'].get('core'), 'deployCommit': images['app'].get('deploy')}
    found = [cm for cm in get_json(['-n', control_ns, 'get', 'configmap', '-l', 'app.kubernetes.io/name=fixture-catalog'])['items']
             if json.loads(cm['data'][fixture_copy.MANIFEST]).get('fixtureId') == spec['from']]
    need(len(found) == 1, 'MISSING')
    manifest = json.loads(found[0]['data'][fixture_copy.MANIFEST])
    rerun = manifest.get('rerun') or {}
    need(rerun.get('candidate') == candidate_of(candidate), 'CANDIDATE')
    restore = rerun.get('restore') or {}
    need(restore.get('status') == 'LOADED' and restore.get('image') == s['freshCopy']['image'], 'FIXTURE_IMAGE')
    return {'fixtureId': spec['from'], 'catalogObject': found[0]['metadata']['name'],
            'providerSnapshots': manifest['handles'], 'window': window(restore['history'], now_s * 1000, run_seconds)}


TIMER_PREFIX = 'nightscout-rerun-retire-'
TIMER_FLOOR_SECONDS = 300
FALLBACK_SECONDS = 3600   # after the window's end: the cluster's Job has had its turn and its retries


def arm_retire_timer(published, context, harness, kubectl, cmd, now_s):
    """The workstation's fallback and check for the cluster's retirement Job (snapshot_retire.py): a Persistent user
    timer an hour after the window's end runs the same idempotent retire through kubectl, and its journal reports what
    it found (`already-retired` when the Job did its job). At least TIMER_FLOOR_SECONDS from now, since a calendar time
    already past never fires. An already active timer for the same catalogue digest is kept (verify-close may run
    again). `cmd(argv)` returns stdout text; `kubectl` is the absolute path the timer's PATH needs."""
    import datetime as dt
    digest = published['catalogDigest']
    need(re.fullmatch(r'[0-9a-f]{16}', digest) and NAME.fullmatch(context or ''), 'TIMER_INPUT')
    unit = TIMER_PREFIX + digest
    at = max(published['eligibleThroughUnixMs'] / 1000 + FALLBACK_SECONDS, now_s + TIMER_FLOOR_SECONDS)
    when = dt.datetime.fromtimestamp(at, dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    record = {'unit': unit + '.timer', 'onCalendar': when, 'action': ['retire', digest, context]}

    def active():
        try:
            return cmd(['systemctl', '--user', 'is-active', unit + '.timer']).strip() == 'active'
        except Exception:   # is-active exits non-zero when inactive or unknown
            return False
    if active():
        return dict(record, status='ALREADY_ARMED')
    cmd(['systemd-run', '--user', '--unit=' + unit, '--on-calendar=' + when, '--timer-property=AccuracySec=1s',
         '--timer-property=Persistent=true', '--setenv=PATH=' + str(Path(kubectl).parent) + ':/usr/bin:/bin',
         '/usr/bin/python3', '-B', str(Path(harness) / 'snapshot_retire.py'), 'retire', digest, context])
    need(active(), 'TIMER_NOT_ACTIVE')
    return dict(record, status='ARMED')
