"""Same-day snapshot reruns (execution log, "Ruling, setup cost: same-day snapshot reruns and copy streams", 2026-12-02).

The first run of a candidate restores its fixture fresh (fresh COPY, scored as the restore stage, C5(4)). When the case
names `rerunSnapshot: {snapshotClass}`, that run also keeps its database: at LOADED, before the connectors are entered,
`cut` creates one VolumeSnapshot per fixture claim (the four claims of fixture_copy.py; the CSI driver takes each at that
moment while the roles keep running, a crash-consistent copy, as after a power loss). At the end of the run, before the
namespace is deleted, lifecycle.py finishes it with the unchanged `fixture_copy.capture` (readyToUse, Retain, the fixture
label, the original Secrets, the manifest), and the controller registers it in the in-cluster fixture catalogue
(campaign.py catalog_objects in bench-control; no campaign label, so a campaign's close keeps it).

A later run names the first run's id, `rerunSnapshot: {snapshotClass, from}`, and may run any candidate: the snapshot is
restored as it was taken and the candidate's own bootstrap (the provision Job, which runs after the claims are restored)
applies whatever migrations the snapshot's database lacks; a migration that cannot apply fails there, loudly (forward
fixtures, 2026-12-05). The lookup (`named`) finds the catalogue entry by that id; `choose` reports the history's age at
launch and refuses nothing for it (maintainer ruling 2026-12-05). The run then restores the four claims from the snapshot through fixture_copy's ordinary restore
path instead of the COPY Job, and its restore receipt (`receipt`) is the first run's, bound to this run's namespace,
PostgreSQL Pod and source, with the catch-up starting when this run's evaluators start and the restore stage reported as
`from-snapshot` with its own time (T4, C5(2)). The receipt names the snapshot's candidate as a fact (`snapshot.capturedSource`,
and `snapshot.upgradeFrom` when its core or deploy differ from this run's); nothing is refused for it.

The catalogue entry's key is the data spec (fixture_catalog.key) with a per-candidate seed name (`seed`), so captures of
different candidates never collide with each other or with a seeded fixture. A first run refuses when its candidate
already has an entry (name it with `from`, or retire it first). A capture is retired from the workstation:
`arm_retire_timer` arms a user timer for the window's end that deletes its contents (the CSI driver deletes the provider
snapshots) and the two catalogue objects, retrying until done; `status` lists each snapshot's state.

Not here, on purpose (lane D, alignment 3c6f5dc846): no restore-only qualification case, no export or import of the
capture to the workstation, no premade-partition window (inside the 24 h clinical window for any premadeDays >= 1), no
volume warm-up, no claim resizing (the capture is of the fresh COPY volume, already sized by postgresGiB).
"""
import hashlib
import json
import os
from pathlib import Path
import re
import time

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


def window(history, now_ms):
    """The restored history's age at launch, reported and never refused (maintainer ruling 2026-12-05; an older start
    is a catch-up). The snapshot's retire time is a separate matter (RETIRE_HOLD_SECONDS, catalog_record)."""
    return {'restoreAnchorUnixMs': history['anchorUnixMs'],
            'ageSecondsAtLaunch': round((now_ms - history['anchorUnixMs']) / 1000, 1)}


def named(entries, fixture_id):
    """The ready Kubernetes catalogue record captured by run `fixture_id` (fixture_catalog.Catalog.entries()), with its
    digest and key, or None. A rerun finds its snapshot by the id it names, whichever candidate captured it."""
    for digest, entry in entries.items():
        record = (entry.get('platforms') or {}).get('kubernetes') or {}
        if record.get('status') == 'ready' and (record.get('identity') or {}).get('fixtureId') == fixture_id:
            return dict(record, digest=digest, key=entry['key'])
    return None


def choose(spec, record, now_ms):
    """('capture', None) for a first run, ('restore', {manifest, window}) for a rerun. For a first run `record` is the
    catalogue lookup for this candidate's `key(...)`; for a rerun, `named(...)` (None on a miss)."""
    validate(spec)
    if 'from' not in spec:
        need(record is None, 'EXISTS')
        return 'capture', None
    need(record is not None, 'MISSING')
    manifest = fixture_copy.read_manifest(record['directory'])
    rerun = manifest.get('rerun') or {}
    need(manifest['fixtureId'] == spec['from'], 'REFERENCE')
    restore = rerun.get('restore') or {}
    need(restore.get('status') == 'LOADED', 'NOT_LOADED')
    return 'restore', {'manifest': manifest, 'window': window(restore['history'], now_ms)}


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


# A retained snapshot costs storage; it is retired this long after capture. A cost hold on a workstation timer, not a
# clinical rule.
RETIRE_HOLD_SECONDS = 24 * 3600


def catalog_record(directory, run_id):
    import calendar
    manifest = fixture_copy.read_manifest(directory)
    retire_at = (calendar.timegm(time.strptime(manifest['capturedAt'], '%Y-%m-%dT%H:%M:%SZ')) + RETIRE_HOLD_SECONDS) * 1000
    return {'status': 'ready', 'directory': str(directory), 'builtAt': manifest['capturedAt'],
            'identity': {'fixtureId': manifest['fixtureId'], 'volumeSnapshotContents': manifest['seedContents'],
                         'providerSnapshots': manifest['handles'], 'capturedBy': run_id, 'retireAtUnixMs': retire_at}}


def stage_seconds(stages, first, last):
    """Seconds between two lifecycle steps (runtime/stages.json), or None when either is absent."""
    times = {row['stage']: row['monoMs'] for row in stages}
    if first not in times or last not in times:
        return None
    return round((times[last] - times[first]) / 1000, 1)


def receipt(manifest, uids, source, evaluator_start_ms, timings):
    """The first run's LOADED receipt as this run's: this run's namespace, PostgreSQL Pod and source, the catch-up from
    this run's latest evaluator start (the evaluators start on the restored pending marks), and the restore stage marked
    from-snapshot with this run's own times. The snapshot's own source is reported, and `upgradeFrom` names its core and
    deploy when this run's candidate differs (the run is an upgrade from the snapshot's candidate)."""
    rerun = manifest['rerun']
    first = rerun['restore']
    need(type(evaluator_start_ms) is int and evaluator_start_ms >= first['pendingAtMs'], 'EVALUATOR_START')
    upgrade = ({part: first['source'].get(part) for part in ('core', 'deploy')}
               if any(first['source'].get(part) != source[part] for part in ('core', 'deploy')) else None)
    return dict(first, source=dict(source), namespaceUid=uids[0], postgresPodUid=uids[1], pendingAtMs=evaluator_start_ms,
                restoreMode='from-snapshot',
                snapshot={'fixtureId': manifest['fixtureId'], 'capturedAt': manifest['capturedAt'],
                          'sourceLoadSeconds': first['loadSeconds'], 'sourceJobSeconds': first['jobSeconds'],
                          'sourcePendingAtMs': first['pendingAtMs'], 'sourceNamespaceUid': first['namespaceUid'],
                          'capturedSource': first['source'], 'upgradeFrom': upgrade,
                          'catchupStartMs': evaluator_start_ms,
                          'catchupStartBasis': 'latest evaluator container start of this run', **timings})


def prespend(m, get_json, now_s, control_ns='bench-control'):
    """Before a paid launcher spends: a campaign that names a snapshot (`from`) finds it in the in-cluster catalogue
    and reports its age (the controller asks the same again at its start). Reads the
    catalogue ConfigMaps only, never the Secrets. None when the campaign names no snapshot."""
    s = m['standard']
    spec = s.get('rerunSnapshot') or {}
    if 'from' not in spec:
        return None
    validate(spec)
    found = [cm for cm in get_json(['-n', control_ns, 'get', 'configmap', '-l', 'app.kubernetes.io/name=fixture-catalog'])['items']
             if json.loads(cm['data'][fixture_copy.MANIFEST]).get('fixtureId') == spec['from']]
    need(len(found) == 1, 'MISSING')
    manifest = json.loads(found[0]['data'][fixture_copy.MANIFEST])
    restore = (manifest.get('rerun') or {}).get('restore') or {}
    need(restore.get('status') == 'LOADED', 'NOT_LOADED')
    return {'fixtureId': spec['from'], 'catalogObject': found[0]['metadata']['name'],
            'providerSnapshots': manifest['handles'], 'window': window(restore['history'], now_s * 1000)}


TIMER_PREFIX = 'nightscout-rerun-retire-'
TIMER_FLOOR_SECONDS = 300
RETRY_SECONDS = 300   # the pause before systemd restarts a failed attempt


def arm_retire_timer(published, context, harness, kubectl, cmd, now_s, retry_seconds=RETRY_SECONDS):
    """A Persistent user timer at the snapshot's retire time runs snapshot_retire.py through kubectl. Its service is restarted on
    failure after `retry_seconds` (exit 2, an error no retry cures, stops it), and each attempt records itself in the
    snapshot's state file for `status`. At least TIMER_FLOOR_SECONDS from now, since a calendar time already past never
    fires. A timer or service already running for the same catalogue digest is kept (verify-close may run again).
    `cmd(argv)` returns stdout text; `kubectl` is the absolute path the timer's PATH needs."""
    import datetime as dt
    import snapshot_retire
    digest = published['catalogDigest']
    need(re.fullmatch(r'[0-9a-f]{16}', digest) and NAME.fullmatch(context or ''), 'TIMER_INPUT')
    unit = TIMER_PREFIX + digest
    at = max(snapshot_retire.retire_at_ms(published) / 1000, now_s + TIMER_FLOOR_SECONDS)
    when = dt.datetime.fromtimestamp(at, dt.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    record = {'unit': unit + '.timer', 'onCalendar': when, 'action': ['retire', digest, context]}

    def active():
        for suffix in ('.timer', '.service'):
            try:
                if cmd(['systemctl', '--user', 'is-active', unit + suffix]).strip() in ('active', 'activating'):
                    return True
            except Exception:   # is-active exits non-zero when inactive or unknown
                pass
        return False
    if active():
        return dict(record, status='ALREADY_ARMED')
    state = snapshot_retire.read_state(digest)
    snapshot_retire.write_state(digest, fixtureId=published['fixtureId'], context=context, retireAtUnix=at,
                                providerSnapshots=published['providerSnapshots'], state='retained',
                                attempt=0 if state.get('state') in (None, 'retired', 'failed-permanent') else state.get('attempt', 0),
                                lastError=None)
    cmd(['systemd-run', '--user', '--unit=' + unit, '--on-calendar=' + when, '--timer-property=AccuracySec=1s',
         '--timer-property=Persistent=true', '--property=Restart=on-failure', '--property=RestartSec=%d' % retry_seconds,
         '--property=RestartPreventExitStatus=%d' % snapshot_retire.PERMANENT,
         # The workstation's PATH, so the kubeconfig's credential plugin (doctl) resolves as it does when armed.
         '--setenv=PATH=' + str(Path(kubectl).parent) + ':' + os.environ.get('PATH', '/usr/bin:/bin'),
         '--setenv=NIGHTSCOUT_RETIRE_STATE=' + str(snapshot_retire.state_dir()),
         '/usr/bin/python3', '-B', str(Path(harness) / 'snapshot_retire.py'), 'retire', digest, context])
    need(active(), 'TIMER_NOT_ACTIVE')
    return dict(record, status='ARMED')


def status(digest=None, listed=None, now_s=None):
    """Each retained snapshot's state from the state files the timer writes: `retained` (until T), `retrying` / `retiring`
    (attempt N, last error), `retired`, `failed-permanent`. `listed` is the set of provider snapshot ids the provider
    lists now (None: not measured). A retired snapshot whose handles the provider still lists is `PROVIDER_STILL_LISTS`."""
    import snapshot_retire
    now_s = time.time() if now_s is None else now_s
    paths = [snapshot_retire.state_path(digest)] if digest else sorted(snapshot_retire.state_dir().glob('*.json'))
    rows = []
    for path in paths:
        row = json.loads(path.read_text()) if path.is_file() else {'digest': digest, 'state': 'no-state'}
        handles = {str(h) for h in (row.get('providerSnapshots') or {}).values()}
        if listed is not None:
            row['providerListed'] = sorted(handles & {str(h) for h in listed})
            if row['state'] == 'retired' and row['providerListed']:
                row['state'] = 'PROVIDER_STILL_LISTS'
        else:
            row['providerListed'] = 'UNMEASURED'
        if row['state'] == 'retained' and row.get('retireAtUnix') and row['retireAtUnix'] <= now_s:
            row['due'] = True
        rows.append(row)
    return rows


def provider_listing():
    """The provider snapshot ids now (DigitalOcean volume snapshots, through doctl's configured account)."""
    import subprocess
    out = subprocess.check_output(['doctl', 'compute', 'snapshot', 'list', '--resource', 'volume', '-o', 'json'], text=True, timeout=90)
    return {str(row['id']) for row in json.loads(out)}


if __name__ == '__main__':
    import shutil
    import subprocess
    import sys
    usage = 'status [DIGEST]   |   arm PUBLISHED_JSON KUBE_CONTEXT'
    if sys.argv[1:2] == ['status'] and len(sys.argv) in (2, 3):
        try:
            listed = provider_listing()
        except Exception as error:
            print('provider check UNMEASURED: %s' % str(error)[:150], file=sys.stderr)
            listed = None
        print(json.dumps(status(sys.argv[2] if len(sys.argv) == 3 else None, listed), indent=1))
    elif sys.argv[1:2] == ['arm'] and len(sys.argv) == 4:
        run = lambda argv, timeout=90: subprocess.check_output(argv, text=True, timeout=timeout)
        print(json.dumps(arm_retire_timer(json.loads(Path(sys.argv[2]).read_text()), sys.argv[3], Path(__file__).resolve().parent,
                                          shutil.which('kubectl'), run, time.time()), indent=1))
    else:
        raise SystemExit(usage)
