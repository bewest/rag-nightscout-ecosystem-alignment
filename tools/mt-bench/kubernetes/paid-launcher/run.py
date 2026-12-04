"""One fresh-build campaign with both retirement timers and retained native evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

import fleet
import launch_case
from fleet import C, D, K, RUN

PY = [sys.executable, '-B']
from case_checks import check_timers
import close_resources
import paid_launcher
import rehearse
import rerun_snapshot

# The controller image inside prepull-template.json, replaced by this case's controller.
PREPULL_TEMPLATE_CONTROLLER = 'registry.digitalocean.com/staget1pal0/nightscout-mt-qualification@sha256:74f297291dd67a08370d239da5d8a9246cc809a6db857d6754fad22429958cb1'
PICKUP_SECONDS = 1200
RESCUE_SECONDS = 120


def do(log, argv, timeout=90, fresh=False):
    """Run argv with its output in D/log. `fresh`: the log holds this attempt only (an earlier attempt's log is kept as
    log.N), for the JSON reports read back from it (collect, collect-final), which are asked again after a dropped tunnel
    or a resume."""
    if fresh and (D/log).exists():
        n = 1
        while (D/(log + '.%d' % n)).exists():
            n += 1
        (D/log).rename(D/(log + '.%d' % n))
    with (D/log).open('ab') as stream:
        subprocess.run(argv, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout, check=True)


def preflight(out):
    """Admission, controller and pins are the case file's (paid_launcher.check_case). The fixture binding (builder receipt
    <-> manifest, catalogue, encoder, history spec, tenants, layout) was checked when the case rendered
    (case_file.build_manifest); the restore itself refuses the same mismatches again. No local restore is required."""
    m = launch_case.read(out/'campaign.json')
    if not C.get('smoke'):   # a smoke lane's case is prepaid; paid_launcher.smoke checked it against its render
        paid_launcher.check_admission(C, launch_case.read(D/'case.json'), m, Path(C['harness']))
        paid_launcher.check_case(out, m, C)
    host = launch_case.read(out/'campaign-preflight.json')['host']
    mount = Path(fleet.cmd(['findmnt','-T',str(D),'-n','-o','TARGET']).strip()).resolve()
    workspace = D.parents[1]
    if mount not in (workspace, workspace.parent) or shutil.disk_usage(D).free <= host['storeNeededBytes']:
        raise ValueError('WORKSPACE_MOUNT_OR_EVIDENCE_SPACE')
    return m


def rerun_reference(m):
    """A rerun names the first run's retained snapshot (case rerunSnapshot.from, rerun_snapshot.py): found in the
    in-cluster catalogue for this candidate and inside its 24 h window over the run about to be bought, before any spend.
    Not asked again on resume (the controller asked it at its start). fleet.cmd has no transport retry (kube_retry):
    acceptable here, since a lost read fails this check before any spend and the launch is simply asked again."""
    record = rerun_snapshot.prespend(m, lambda argv: json.loads(fleet.cmd(K + argv + ['-o', 'json'])), time.time(),
                                     PICKUP_SECONDS + m['caseDeadlineSeconds'])
    if record:
        fleet.save('rerun-snapshot.json', dict(record, utc=fleet.stamp()))
    return record


def wait_until(check, seconds, message):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(max(0, min(10, end - time.monotonic())))
    raise TimeoutError(message)


def port_ready():
    """The store answers through the tunnel. A TCP accept is not enough: kubectl listens before the store does, and
    that check failed the kind rehearsal (run 2, 2026-11-26). An external bucket has no tunnel: always ready."""
    return launch_case.external() or rehearse.store_answers(C['port'])


def port_in_use():
    try:
        with socket.create_connection(('127.0.0.1', C['port']), timeout=1):
            return True
    except OSError:
        return False


def prewarm(out, m):
    want = m['standard']['freshCopy']['image']
    prepull = json.loads((D / 'prepull-template.json').read_text().replace('b5nov25', RUN))
    pod = prepull['spec']['template']['spec']
    for row in pod['initContainers']:
        if row['image'] == PREPULL_TEMPLATE_CONTROLLER:
            row['image'] = m['controllerImage']
    builder = dict(pod['initContainers'][-1], name='fresh-builder', image=want)
    pod['initContainers'].append(builder)
    fleet.save('prepull.json', prepull)
    launch_case.apply_object(prepull)
    def ready():
        return launch_case.read(fleet.D/'worker-ids.json') and json.loads(fleet.cmd(
            K+['-n','bench-control','get','daemonset','prepull-'+RUN,'-o','json']))['status'].get('numberReady') == C['appCount'] + C['pgCount']
    wait_until(ready, 900, 'DEDICATED_IMAGES_NOT_READY')


def evidence_store():
    from evidence_store import Store
    env = launch_case.store_env()
    return Store(env['NS_EVIDENCE_ENDPOINT'], env['NS_EVIDENCE_BUCKET'] if launch_case.external() else RUN, env['NS_EVIDENCE_ACCESS_KEY'],
                 env['NS_EVIDENCE_SECRET_KEY'], env['NS_EVIDENCE_REGION'], env['NS_EVIDENCE_ADDRESSING'], timeout=10)


def retain_and_clear_staging(report, stop):
    """Keep any unsealed file as an attachment before deleting its remote copy."""
    store = evidence_store()
    prefix = RUN + '/cases/' + C['caseName'] + '/attempt-1/files/'
    staging = D / 'unsealed'
    staging.mkdir(exist_ok=True)
    retained = {}
    for name in report['kept']:
        pickup_timeout(stop, RESCUE_SECONDS, 60)
        assert name.startswith(prefix)
        rel = Path(name.removeprefix(prefix))
        assert rel.parts and '..' not in rel.parts and not rel.is_absolute()
        data = store.get(name)
        target = staging / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
        retained[name] = {'bytes':len(data), 'sha256':digest}
        store.delete(name)
    fleet.save('unsealed-custody.json', retained)


def rescue():
    """Retain a bounded copy of remaining owned S3 objects before teardown."""
    store = evidence_store()
    if not store.bucket_exists():
        return
    prefix = RUN + '/'
    records = store.list(prefix)
    root = D/'emergency-pickup'
    root.mkdir(exist_ok=True)
    fleet.save('emergency-inventory.json', records)
    def priority(item):
        important = item['key'].rsplit('/', 1)[-1] in ('status.json', 'SEAL.json', 'fresh-copy-receipt.json')
        return not important, item['bytes'], item['key']
    remaining = 3 * 2**30
    with (root/'custody.jsonl').open('a', buffering=1) as custody:
        for item in sorted(records, key=priority):
            name, size = item['key'], item['bytes']
            rel = Path(name.removeprefix(prefix))
            assert name.startswith(prefix) and rel.parts and '..' not in rel.parts and not rel.is_absolute()
            if size > min(512 * 2**20, remaining):
                print(json.dumps({'key':name,'bytes':size,'result':'skipped-size'}), file=custody)
                continue
            data = store.get(name)
            if len(data) != size:
                print(json.dumps({'key':name,'bytes':size,'result':'changed-size'}), file=custody)
                continue
            target = root/rel
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = target.with_name(target.name+'.partial')
            temp.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            with temp.open('rb') as saved:
                assert hashlib.file_digest(saved, 'sha256').hexdigest() == digest
            temp.replace(target)
            remaining -= size
            print(json.dumps({'key':name,'bytes':size,'sha256':digest,'result':'retained'}), file=custody)


def pickup_timeout(stop, reserve, limit):
    available = int((stop - fleet.now()).total_seconds()) - reserve
    if available < 1:
        raise TimeoutError('EVIDENCE_PICKUP_WINDOW_EXHAUSTED')
    return min(available, limit)


RESUMING = False   # set by `resume`: the first forward start of the process is logged as `resume`


def port_forward():
    """The store tunnel, started once. `collect` calls `.keep()`: a forward that ended (one API-server error ended two
    paid runs, 2026-12-02) is started again on the same port within 60 s, and the run fails only if it cannot return."""
    global RESUMING
    if launch_case.external():   # evidence in an external bucket: no store, no tunnel (evidence_bucket.Direct)
        import evidence_bucket
        return evidence_bucket.Direct()
    tunnel = rehearse.Forward(K[2], C['storeNamespace'], C['port'], log=D/'forward.log', seconds=60, kubectl=K[0],
                              pidfile=D/'forward.pid.json', resume=RESUMING)
    RESUMING = False
    tunnel.launch()
    return tunnel


def stop_tunnel(tunnel):
    tunnel.stop()


def keep_tunnel(tunnel, give_up, sleep=time.sleep, now=None):
    """Bring the store tunnel back if it ended, as often as it takes until `give_up` (the run's own deadline, a datetime).
    A dropped tunnel is never a reason to retire the pools (maintainer ruling 4435af51e8): the run ends on completion,
    on its deadline or on an explicit stop."""
    now = now or fleet.now
    pause = 10
    while True:
        try:
            return tunnel.keep()
        except RuntimeError as error:
            if str(error) != 'STORE_FORWARD_NOT_READY' or now() >= give_up:
                raise
            sleep(pause)
            pause = min(60, pause * 2)   # back-off 10, 20, 40, 60 s: an outage of minutes costs a few attempts


def through_tunnel(tunnel, give_up, step, sleep=time.sleep, now=None):
    """Run `step` with the tunnel up. A step that fails while the tunnel is down is asked again once it is back; a step
    that fails with the tunnel up is a real failure and is raised."""
    now = now or fleet.now
    while True:
        keep_tunnel(tunnel, give_up, sleep, now)
        try:
            return step()
        except Exception:
            if (tunnel.alive() and port_ready()) or now() >= give_up:
                raise
            sleep(5)


def report(tunnel, until, log, argv, timeout, sleep=time.sleep, now=None, wrap=lambda step: step):
    """A JSON report step (collect, collect-final) through the tunnel; the report read back is the last attempt's.
    `timeout` is a number or a callable asked at each attempt (the pickup window shrinks between attempts)."""
    through_tunnel(tunnel, until, wrap(lambda: do(log, argv, timeout() if callable(timeout) else timeout, fresh=True)),
                   sleep, now)
    return fleet.read(log)


def rescue_before_retire(out, tunnel):
    """Copy the evidence still in the in-cluster store before the pools retire. It opens its own fresh forward (the
    launcher's is stopped first), bounded by RESCUE_SECONDS and the retire time. If the copy does not finish, the pools
    retire anyway (spend wins) and `evidence-lost.json` records that the store's evidence was not copied. Evidence in an
    external bucket outlives the pools: nothing is copied, and `campaign.py collect` reads it after retirement."""
    if launch_case.external():
        fleet.save('evidence-rescue.json', {'utc': fleet.stamp(), 'result': 'not-needed',
                                            'note': 'evidence is in the external bucket, which outlives the pools'})
        return
    stop = datetime.fromisoformat(fleet.read('armed.json')['retireAt'])
    fresh = None
    try:
        window = pickup_timeout(stop, 10, RESCUE_SECONDS)
        stop_tunnel(tunnel)
        fresh = port_forward()
        keep_tunnel(fresh, fleet.now() + timedelta(seconds=min(30, max(1, window // 4))))
        do('emergency-pickup.log', PY+[D/'run.py','--output',out,'--rescue'], pickup_timeout(stop, 10, RESCUE_SECONDS))
        fleet.save('evidence-rescue.json', {'utc':fleet.stamp(), 'result':'copied'})
    except Exception as error:
        fleet.save('emergency-pickup-error.json', {'utc':fleet.stamp(),'errorType':type(error).__name__})
        fleet.save('evidence-lost.json', {'utc':fleet.stamp(), 'reason':type(error).__name__,
                                          'note':'the in-cluster store was not copied before retirement; pools retired anyway'})
    finally:
        if fresh is not None:
            stop_tunnel(fresh)


def retry_visible_pools(report, cutoff):
    remaining = report['remaining']
    for name in remaining['pools']:
        if name not in fleet.SHAPES or name in remaining['poolIssues']:
            continue
        row, = report['poolObservations'][name]
        if (row.get('status') or {}).get('state') == 'deleting':
            continue
        seconds = int((cutoff - fleet.now()).total_seconds())
        if seconds < 20:
            return
        try:
            do('late-retirement.log', PY+[D/'fleet.py','retire-one','--pool',name], min(75, seconds-5))
        except subprocess.SubprocessError as error:
            with (D/'late-retirement.log').open('a') as log:
                print(name, type(error).__name__, file=log)


def run(out, cutoff):
    assert not C.get('smoke'), 'SMOKE_LANE_IS_NOT_A_LAUNCH'
    m = preflight(out)
    manifest = out/'campaign.json'
    assert not (port_in_use() and not launch_case.external()) and not (D/'armed.json').exists(), 'CAMPAIGN_ALREADY_STARTED'
    rerun_reference(m)
    deadline = m['caseDeadlineSeconds']
    do('projected-fit.log', PY+[D/'fit.py', out], 90)
    do('preallocation-dry-run.log', K+['apply','--dry-run=server','-f',out/'controller-render.json'], 60)
    classes = {m['standard']['freshCopy']['storageClass']}
    classes.update(obj['spec']['storageClassName'] for obj in launch_case.store_resources()
                   if obj['kind'] == 'PersistentVolumeClaim' and obj['spec'].get('storageClassName'))
    for name in sorted(classes):
        storage = json.loads(fleet.cmd(K+['get','storageclass',name,'-o','json']))
        assert storage['provisioner']=='dobs.csi.digitalocean.com' and storage['reclaimPolicy']=='Delete'
    fleet.baseline()
    rates = fleet.read('opening.json')['rates']
    hourly = C['appCount']*rates[C['appPool']] + C['pgCount']*rates[C['pgPool']]
    forecast_seconds = 1200 + deadline + 1800
    estimate = forecast_seconds * hourly / 3600 + 1.50
    if C.get('nodeLoss'):
        # The node-loss run reads its database from the capacity run's snapshot (C5(5)); without one it does not launch.
        assert C['nodeLoss'].get('snapshot'), 'NODE_LOSS_SNAPSHOT_UNSET'
        # Worst case: the pool replaces the lost droplet and the replacement bills one more full app-node hour.
        estimate += rates[C['appPool']]
    assert estimate <= C['ceilingUsd']
    cutoff = datetime.fromisoformat(cutoff)
    assert fleet.now() + timedelta(seconds=forecast_seconds+PICKUP_SECONDS) < cutoff
    fleet.save('live-forecast.json', {'utc':fleet.stamp(), 'hourlyUsd':hourly, 'estimateUsd':estimate,
                                     'seconds':forecast_seconds, 'cutoffUtc':cutoff.isoformat()})
    try:
        fleet.arm(cutoff.isoformat())
        for pool in (C['pgPool'], C['appPool']):
            check_timers(fleet.active_timer, fleet.read('armed.json'), fleet.now(), deadline+PICKUP_SECONDS-300)
            fleet.create(pool)
        def ready():
            fleet.nodes()
            return sum(node['ready'] for node in fleet.read('worker-ids.json').values()) == C['appCount'] + C['pgCount']
        wait_until(ready, 1200, 'DEDICATED_NODES_NOT_READY')
        launch_case.pull_secret('bench-control')
        fleet.save('storage-start-intent.json', {'utc':fleet.stamp()})
        with ThreadPoolExecutor(max_workers=2) as threads:
            w = [threads.submit(launch_case.store)]
            w.append(threads.submit(prewarm, out, m))
            for step in w:
                step.result()
        close_resources.observe()
        do('live-fit.log', PY+[D/'fit.py', out, '--live'], 90)
        do('dry-run.log', K+['apply','--dry-run=server','-f',out/'controller-render.json'], 60)
        return attend(out, manifest, deadline, apply=True)
    finally:
        conclude(cutoff, out/'campaign.json')


def smoke(out, cutoff):
    """Test entry, no spend (paid_launcher.py smoke): `run` without its provider steps, on a prepaid target. Arming, the
    timers, attend (forward, apply, collect, collect-final, close, rescue on failure), conclude (teardown, absence) and
    `resume` are the launcher's own. Replaced: the provider is the admission's doctl stub (lists empty, create and delete
    refused), no pool is created or awaited and nothing is prewarmed, the store Deployment is pinned to the prepaid store
    node without the paid toleration, and the pull secret is copied from the cluster rather than minted by the provider."""
    s = C['smoke']
    m = preflight(out)
    assert not port_in_use() and not (D/'armed.json').exists(), 'CAMPAIGN_ALREADY_STARTED'
    rerun_reference(m)
    cutoff = datetime.fromisoformat(cutoff)
    fleet.save('live-forecast.json', {'utc':fleet.stamp(), 'hourlyUsd':0, 'estimateUsd':0, 'seconds':0,
                                     'cutoffUtc':cutoff.isoformat(), 'smoke':True})
    on_pools = launch_case.store_resources
    def on_store_node():
        objects = on_pools()
        for obj in objects:
            if obj['kind'] == 'Deployment':
                pod = obj['spec']['template']['spec']
                pod['nodeSelector'] = {'kubernetes.io/hostname': s['storeNode']}
                pod.pop('tolerations', None)
        return objects
    def copied_pull_secret(ns):
        source = json.loads(fleet.cmd(K+['-n', s['pullSecretSource']['namespace'], 'get', 'secret',
                                          s['pullSecretSource']['name'], '-o', 'json']))
        launch_case.apply_object({'apiVersion':'v1', 'kind':'Secret', 'type':source['type'], 'data':source['data'],
                                  'metadata':{'name':C['pullSecret'], 'namespace':ns,
                                              'labels':{launch_case.CAMPAIGN_LABEL:RUN}}})
    launch_case.store_resources, launch_case.pull_secret = on_store_node, copied_pull_secret
    try:
        fleet.arm(cutoff.isoformat())
        launch_case.store()
        close_resources.observe()
        return attend(out, out/'campaign.json', m['caseDeadlineSeconds'], apply=True)
    finally:
        conclude(cutoff, out/'campaign.json')


EVIDENCE_RETRY_SECONDS = 60


def evidence_after_pools(manifest, now=None, sleep=time.sleep, run=None):
    """External bucket only (ruling 2026-12-04, Amendment 2): the run's own bucket outlives the pools until its evidence
    is collected. Normally `collect` then `close` in attend already revoked the key and deleted the bucket, and this
    returns at once. Otherwise collect and close are asked again every minute until the hard stop (armed.json backupAt).
    At the hard stop the key is revoked and the bucket is kept with all its evidence (nothing is deleted):
    evidence-retired.json records it as retainedForCollection, and a later `launch_case.py collect` + `close` with the
    workstation's account key retires it. Pools are retired by then regardless (fleet.teardown, the hard-stop timer)."""
    if not launch_case.external():
        return None
    import evidence_bucket
    now = now or fleet.now
    run = run or (lambda action, timeout: do('after-pools-%s.log' % action, PY+[D/'launch_case.py', action, manifest], timeout))
    store, env = launch_case.bucket_store(), launch_case.store_env()
    hard = datetime.fromisoformat(fleet.read('armed.json')['backupAt'])
    record = {'utc': fleet.stamp(), 'attempts': 0}
    while evidence_bucket.remaining(store, env):
        if now() >= hard:
            record.update(evidence_bucket.retain(store, env), result='retained-at-hard-stop')
            break
        record['attempts'] += 1
        for action in ('collect', 'close'):
            try:
                run(action, max(1, min(300, int((hard - now()).total_seconds()))))
            except Exception:   # noqa: BLE001 - asked again until the hard stop
                break
        else:
            record['result'] = 'collected-and-removed'
            continue
        sleep(EVIDENCE_RETRY_SECONDS)
    else:
        record.setdefault('result', 'already-removed')
    fleet.save('evidence-retired.json', record)
    return record


def conclude(cutoff, manifest=None):
    """Retirement: the timers' work done now, then the provider's absence verified by the cutoff. The run's own external
    bucket outlives the pools until collection or the hard stop (evidence_after_pools)."""
    (D/'observation-ended').touch()
    if (D/'armed.json').exists():
        try:
            fleet.teardown()
        finally:
            if manifest is not None:
                try:
                    evidence_after_pools(manifest)
                except Exception as error:   # absence below reports the bucket or key that remains
                    fleet.save('evidence-retired-error.json', {'utc': fleet.stamp(), 'error': str(error)[:300]})
            next_retry = 0
            def check_absence():
                nonlocal next_retry
                seconds = int((cutoff - fleet.now()).total_seconds())
                if seconds < 1:
                    return False
                with (D/'provider-close.log').open('ab') as log:
                    try:
                        result=subprocess.run(PY+[D/'verify-close.py'],stdout=log,stderr=subprocess.STDOUT,
                                              timeout=min(150, seconds))
                    except subprocess.TimeoutExpired:
                        return False
                if result.returncode == 0:
                    return True
                if time.monotonic() >= next_retry and (D/'provider-close.json').is_file():
                    retry_visible_pools(fleet.read('provider-close.json'), cutoff)
                    next_retry = time.monotonic() + 60
                return False
            left=(cutoff-fleet.now()).total_seconds()
            wait_until(check_absence,max(1,left),'PROVIDER_CLEANUP_NOT_VERIFIED_BY_CUTOFF')


STORE_FIRST_ANSWER_SECONDS = 600   # the store's first answer before apply; it took seconds in every run so far


def attend(out, manifest, deadline, apply):
    """The run proper: the store tunnel, the controller's apply (not on resume), then collection. A failure copies what
    the store holds before the pools retire; a dropped tunnel is reconnected, never a reason to retire."""
    tunnel = port_forward()
    try:
        # Before apply nothing runs yet: a store that never answers is a failed start, not an outage to ride through, so the
        # first wait is bounded (spend wins); once the case is applied, a dropped tunnel is reconnected until retirement.
        retire_at = datetime.fromisoformat(fleet.read('armed.json')['retireAt'])
        keep_tunnel(tunnel, min(retire_at, fleet.now() + timedelta(seconds=STORE_FIRST_ANSWER_SECONDS)) if apply else retire_at)
        # Before apply the whole case must fit before retirement. A resume joins a case already running, whose own deadline
        # governs: the timers must be armed and retirement not yet due (the full-window check retired a resumed run).
        check_timers(fleet.active_timer, fleet.read('armed.json'), fleet.now(), deadline+PICKUP_SECONDS-300 if apply else -300)
        if apply:
            do('apply.log', PY+[D/'launch_case.py', 'apply', manifest], 120)
        return collect(manifest, tunnel)
    except (Exception, KeyboardInterrupt):
        rescue_before_retire(out, tunnel)
        raise
    finally:
        stop_tunnel(tunnel)


def resume(out, cutoff=None):
    """Re-attach to an armed run after the launcher was killed or the workstation rebooted: reopen the store forward and
    continue collecting from where it stopped. Idempotent: it never creates pools or applies the controller again, and
    refuses a run that was never applied (its timers retire the pools). The cutoff is the original run's."""
    m = preflight(out)
    assert (D/'armed.json').exists() and (D/'apply.log').exists(), 'RESUME_RUN_NOT_APPLIED'
    global RESUMING
    try:   # a forward left by the killed launcher is stopped (the one recorded in forward.pid.json); any other holder refuses
        if not launch_case.external():
            rehearse.reclaim(D/'forward.pid.json', C['port'])
    except RuntimeError as error:
        raise AssertionError('RESUME_PORT_HELD_BY_OTHER: %s' % error)
    RESUMING = True
    cutoff = datetime.fromisoformat(cutoff or fleet.read('live-forecast.json')['cutoffUtc'])
    (D/'observation-ended').unlink(missing_ok=True)
    try:
        return attend(out, out/'campaign.json', m['caseDeadlineSeconds'], apply=False)
    finally:
        conclude(cutoff, out/'campaign.json')


def node_loss_actor(stop):
    """The standalone node-loss run's workstation side (node_loss.Actor, droplet mode): waits for the controller's armed
    marker in the evidence store, deletes one app node's droplet through the provider (fleet.delete_droplet), and records
    the timeline in node-loss-event.json. A replacement droplet is recorded by fleet.nodes (worker-ids.json) for custody."""
    import threading
    import node_loss
    spec = {k: v for k, v in C['nodeLoss'].items() if k != 'snapshot'}
    store = evidence_store()
    key = node_loss.marker_key(RUN, C['caseName'])

    def marker():
        try:
            return json.loads(store.get(key))
        except Exception:
            return None
    last = [0.0]

    def record_nodes():
        if time.monotonic() - last[0] >= 30:
            last[0] = time.monotonic()
            with (D/'node-loss-nodes.log').open('a') as log:
                print(fleet.stamp(), fleet.cmd([sys.executable, '-B', str(D/'fleet.py'), 'nodes'], timeout=60).strip(), file=log)
    eligible = {name for name, row in fleet.read('worker-ids.json').items() if row['pool'] == C['appPool']}
    actor = node_loss.Actor(spec, kube=lambda argv: fleet.cmd(K + argv, timeout=60), marker=marker,
                            save=lambda doc: fleet.save(node_loss.EVENT, doc), namespace=close_resources.NS,
                            store_namespace=C['storeNamespace'], eligible=eligible, delete_droplet=fleet.delete_droplet,
                            record_nodes=record_nodes, stop=stop)
    thread = threading.Thread(target=actor.run, daemon=True)
    thread.start()
    return thread


def start_observer():
    """The workstation observer; it dies with the launcher (a killed launcher's observer would run beside a resume's)."""
    with (D/'observer-process.log').open('ab') as log:
        return subprocess.Popen(PY+[D/'observe-case.py'], stdout=log, stderr=subprocess.STDOUT,
                                preexec_fn=rehearse.die_with_parent)


def observe_custody():
    """One storage-custody observation in the collection loop. A kubectl call that fails or times out (an API-server
    blip) is recorded and asked again on the next pass, like the status read below it: it never ends a paid run. A
    custody mismatch (an AssertionError) still ends it."""
    try:
        close_resources.observe()
        return True
    except subprocess.SubprocessError as error:
        with (D/'api-blips.jsonl').open('a') as log:
            print(json.dumps({'utc': fleet.stamp(), 'step': 'storage-custody', 'error': type(error).__name__}), file=log)
        return False


def collect(manifest, tunnel):
    monitor = start_observer()
    launch = PY+[D/'launch_case.py']
    import threading
    loss_stop = threading.Event()
    loss = node_loss_actor(loss_stop) if C.get('nodeLoss') else None
    try:
        stop = datetime.fromisoformat(fleet.read('armed.json')['retireAt'])
        while fleet.now() < stop - timedelta(seconds=PICKUP_SECONDS):
            keep_tunnel(tunnel, stop - timedelta(seconds=PICKUP_SECONDS))
            assert monitor.poll() is None, 'WORKSTATION_OBSERVER_EXITED'
            observe_custody()
            with (D/'disk-free.jsonl').open('a') as free:
                print(json.dumps({'utc':fleet.stamp(),'workspaceBytes':shutil.disk_usage(D).free,
                                  'rootBytes':shutil.disk_usage('/').free}),file=free)
            try:
                status = json.loads(fleet.cmd(launch+['status', str(manifest)], timeout=40)).get(C['caseName'])
            except (subprocess.SubprocessError, ValueError):
                time.sleep(10)
                continue
            if status:
                fleet.save('native-status.json', status)
            if status and status['state'] in ('scored','failed','UNMEASURED'):
                break
            time.sleep(25)
        else:
            raise TimeoutError('CASE_NOT_SEALED_IN_PICKUP_WINDOW')
        until = stop - timedelta(seconds=RESCUE_SECONDS)
        result = report(tunnel, until, 'collect.log', launch+['collect', manifest],
                        lambda: pickup_timeout(stop, RESCUE_SECONDS, PICKUP_SECONDS))
        if result['kept'] and not result['failures']:
            retain_and_clear_staging(result, stop)
            result = report(tunnel, until, 'collect-final.log', launch+['collect', manifest],
                        lambda: pickup_timeout(stop, RESCUE_SECONDS, PICKUP_SECONDS))
        assert not result['failures'] and not result['kept'] and not result['pending']
        through_tunnel(tunnel, until, lambda: do('native-close.log', launch+['close', manifest], pickup_timeout(stop, RESCUE_SECONDS, 120)))
        return result['collected'][C['caseName']]
    finally:
        (D/'observation-ended').touch()
        loss_stop.set()
        if loss is not None:
            loss.join(timeout=30)
        monitor.terminate()
        monitor.wait(timeout=15)


def score(out):
    """The run's C5(1) verdict (k_receipt.collected): the collected attempt's seal checked, then the gate lines from the
    offline sources, written to the pickup as k-receipt.json and to scores/c5-verdict.txt. Exit 0 only on PASS."""
    import k_receipt
    import latency_oracle
    pickup = D/'collected'/C['caseName']/'attempt-1'
    # The observer's measured clock bound (observe-case.py clocks()); the delivered-frame join allows it (None: not measured).
    receipt = k_receipt.collected(pickup, json.loads((D/'case.json').read_text()),
                                  clock_bound_ms=latency_oracle.measured_clock_bound(D/'clock-samples.jsonl'))
    (D/'scores').mkdir(exist_ok=True)
    (D/'scores'/'c5-verdict.txt').write_text('\n'.join(k_receipt.lines(receipt)) + '\n')
    print('\n'.join(k_receipt.lines(receipt)))
    ok = receipt['verdict'] == 'PASS' and receipt['seal']['status'] == 'scored'
    if C.get('nodeLoss'):
        # The node-loss verdict, scored on its own over the lost slices' tenants (node_loss.receipt), after the run's.
        import node_loss
        event = json.loads((D/node_loss.EVENT).read_text()) if (D/node_loss.EVENT).is_file() else None
        doc = node_loss.receipt(pickup, json.loads((D/'case.json').read_text()), event, receipt)
        (D/'scores'/'c5-nodeloss-verdict.txt').write_text('\n'.join(node_loss.lines(doc)) + '\n')
        print('\n'.join(node_loss.lines(doc)))
        ok = ok and doc['verdict'] == 'PASS'
    return 0 if ok else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cutoff')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--score', action='store_true')
    mode.add_argument('--rescue', action='store_true', help=argparse.SUPPRESS)
    mode.add_argument('--resume', action='store_true', help='re-attach to an armed, applied run after a kill or reboot (idempotent)')
    mode.add_argument('--smoke', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.rescue:
        rescue()
    elif args.score:
        return score(args.output)
    else:
        if not args.cutoff and not args.resume:
            parser.error('Live runs require --cutoff')
        outcome = (resume(args.output, args.cutoff) if args.resume else smoke(args.output, args.cutoff) if args.smoke
                   else run(args.output, args.cutoff))
        print(json.dumps({'nativeOutcome': outcome, 'providerRetired': True}))
        # The verdict is computed after the provider is retired: it reads only the collected evidence.
        return score(args.output) if outcome == 'scored' else 1


if __name__ == '__main__':
    raise SystemExit(main())

