"""One fresh-build campaign with both retirement timers and retained native evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import runpy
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

# The controller image inside prepull-template.json, replaced by this case's controller.
PREPULL_TEMPLATE_CONTROLLER = 'registry.digitalocean.com/staget1pal0/nightscout-mt-qualification@sha256:74f297291dd67a08370d239da5d8a9246cc809a6db857d6754fad22429958cb1'
PICKUP_SECONDS = 1200
RESCUE_SECONDS = 120


def do(log, argv, timeout=90):
    with (D/log).open('ab') as stream:
        subprocess.run(argv, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout, check=True)


def preflight(out, proof):
    m = launch_case.read(out/'campaign.json')
    options = m['standard']['freshCopy']
    # The admission, controller digest and pins are the case file's (paid_launcher.check_case); nothing of attempt 1.
    paid_launcher.check_admission(C, launch_case.read(D/'case.json'), m, Path(C['harness']))
    case = paid_launcher.check_case(out, m, C)
    evidence = launch_case.read(proof)
    proof_checks = runpy.run_path(str(D / 'qualify-proof.py'))
    admitted, receipt, cleanup = proof_checks['validate'](Path(evidence['receipt']).parent)
    if receipt['tenants'] != m['standard']['profile']['population']['provisionedTenants']:
        raise ValueError('PREPAID_FIXTURE_TENANT_COUNT_MISMATCH')
    if evidence != admitted or admitted['case'] == case['case']:
        raise ValueError('PREPAID_FIXTURE_EVIDENCE_MISMATCH')
    case_file = launch_case.read(D/'case.json')
    if admitted['storageLayout'] != case_file['storageLayout']:
        raise ValueError('PREPAID_FIXTURE_LAYOUT_MISMATCH')
    expected = m['standard']['profile']['referencePins']
    if admitted.get('kind') == 'fixture-files':
        # The fixture-files restore of the pinned fixture at the case's tenants and streams (qualify-proof.py).
        proof_checks['bind_files'](admitted, receipt, launch_case.read(case_file['pins']['builder']['receipt']),
                                   options, m['standard']['profile']['history'])
        assert options['image'] == launch_case.read(out/'verify.json')['builder']
        return finish_preflight(out, m, cleanup)
    observed_image = receipt['observedImageId'].split('@')[-1].removeprefix('containerd://').removeprefix('docker://')
    observed_history = {key: value for key, value in receipt['history'].items() if key != 'anchorUnixMs'}
    planned_history = {key: value for key, value in m['standard']['profile']['history'].items() if key != 'anchorUnixMs'}
    if not (receipt['image'] == options['image'] and receipt['streams'] == options['streams']
            and observed_image in (options['imageId'], options['image'].rsplit('@', 1)[1])
            and all(receipt['source'][key] == expected[key] for key in ('core', 'deploy'))
            and observed_history == planned_history):
        raise ValueError('PREPAID_FIXTURE_CANDIDATE_MISMATCH')
    assert options['image'] == launch_case.read(out/'verify.json')['builder']
    return finish_preflight(out, m, cleanup)


def finish_preflight(out, m, cleanup):
    host = launch_case.read(out/'campaign-preflight.json')['host']
    mount = Path(fleet.cmd(['findmnt','-T',str(D),'-n','-o','TARGET']).strip()).resolve()
    workspace = D.parents[1]
    if mount not in (workspace, workspace.parent) or shutil.disk_usage(D).free <= host['storeNeededBytes']:
        raise ValueError('WORKSPACE_MOUNT_OR_EVIDENCE_SPACE')
    return m, cleanup


def wait_until(check, seconds, message):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(max(0, min(10, end - time.monotonic())))
    raise TimeoutError(message)


def port_ready():
    """The store answers through the tunnel. A TCP accept is not enough: kubectl listens before the store does, and
    that check failed the kind rehearsal (run 2, 2026-11-26)."""
    return rehearse.store_answers(C['port'])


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
    key = fleet.read('store.private.json')['identities'][0]['credentials'][0]
    return Store(f"http://127.0.0.1:{C['port']}", RUN, key['accessKey'], key['secretKey'], timeout=10)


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


def port_forward():
    with (D/'forward.log').open('ab') as log:
        return subprocess.Popen(K[:3] + ['-n',C['storeNamespace'],'port-forward','service/s3',
                                        f"{C['port']}:8333",'--address=127.0.0.1'], stdout=log, stderr=log)


def stop_tunnel(tunnel):
    if tunnel.poll() is None:
        tunnel.terminate()
        try:
            tunnel.wait(timeout=5)
        except subprocess.TimeoutExpired:
            tunnel.kill()
            tunnel.wait(timeout=5)


def rescue_before_retire(out, tunnel):
    stop = datetime.fromisoformat(fleet.read('armed.json')['retireAt'])
    retry = None
    try:
        pickup_timeout(stop, 10, RESCUE_SECONDS)
        if not port_ready():
            stop_tunnel(tunnel)
            retry = port_forward()
            retry_ready = time.monotonic() + pickup_timeout(stop, 10, 8)
            while time.monotonic() < retry_ready and not port_ready():
                time.sleep(1)
        if not port_ready():
            raise RuntimeError('EVIDENCE_STORE_FORWARD_UNAVAILABLE')
        do('emergency-pickup.log', PY+[D/'run.py','--output',out,'--rescue'],
           pickup_timeout(stop, 10, RESCUE_SECONDS))
    except Exception as error:
        fleet.save('emergency-pickup-error.json', {'utc':fleet.stamp(),'errorType':type(error).__name__})
    finally:
        if retry is not None:
            stop_tunnel(retry)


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


def run(out, proof, cutoff):
    m, cleaned = preflight(out, proof)
    manifest = out/'campaign.json'
    assert not port_in_use() and not (D/'armed.json').exists(), 'CAMPAIGN_ALREADY_STARTED'
    deadline = m['caseDeadlineSeconds']
    # A local fixture-files proof has no namespace; a Kubernetes one must be gone from this cluster.
    assert not cleaned['namespace'] or not fleet.cmd(K+['get','namespace',cleaned['namespace'],'--ignore-not-found','-o','name']).strip()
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
    snapshot_age(m, forecast_seconds)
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
        tunnel = port_forward()
        try:
            wait_until(port_ready, 60, 'STORE_FORWARD_NOT_READY')
            check_timers(fleet.active_timer, fleet.read('armed.json'), fleet.now(), deadline+PICKUP_SECONDS-300)
            if m['standard'].get('fromSnapshot'):
                # The capture's Secrets and manifest, from the workstation's private directory into bench-control under
                # this campaign's label (deleted by its close); never the evidence store.
                do('snapshot-import.log', PY+[D/'launch_case.py', 'snapshot-import', manifest], 60)
            do('apply.log', PY+[D/'launch_case.py', 'apply', manifest], 120)
            return collect(manifest, tunnel)
        except (Exception, KeyboardInterrupt):
            rescue_before_retire(out, tunnel)
            raise
        finally:
            stop_tunnel(tunnel)
    finally:
        (D/'observation-ended').touch()
        if (D/'armed.json').exists():
            try:
                fleet.teardown()
            finally:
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


def snapshot_age(m, run_seconds):
    """A run from a snapshot: its age at launch, refused before any spend when the run would end outside the premade
    partition window (C1(3), C5(5)) or the fixture's clinical window (fresh_copy.loaded refuses that in the controller)."""
    spec = m['standard'].get('fromSnapshot')
    if not spec:
        return None
    import fixture_copy
    import snapshot_store
    record = snapshot_store.age(fixture_copy.read_manifest(Path(spec['directory']) / spec['fixtureId']), spec, run_seconds,
                                int(time.time() * 1000))
    fleet.save('snapshot-age.json', record)
    snapshot_store.require_inside(record)
    assert record['insideClinicalWindow'], 'SNAPSHOT_OUTSIDE_CLINICAL_WINDOW'
    return record


def score_restore_only(pickup):
    """The restore qualification's report (restore_only.summarize). Exit 0 when the snapshot was captured."""
    import restore_only
    case = json.loads((D/'case.json').read_text())
    report = restore_only.summarize(pickup, case['pins']['builder']['receipt'])
    (D/'scores').mkdir(exist_ok=True)
    (D/'scores'/'restore-qualification.json').write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report, indent=1))
    return 0 if report['captured'] else 1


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


def collect(manifest, tunnel):
    with (D/'observer-process.log').open('ab') as log:
        monitor = subprocess.Popen(PY+[D/'observe-case.py'], stdout=log, stderr=subprocess.STDOUT)
    launch = PY+[D/'launch_case.py']
    import threading
    loss_stop = threading.Event()
    loss = node_loss_actor(loss_stop) if C.get('nodeLoss') else None
    try:
        stop = datetime.fromisoformat(fleet.read('armed.json')['retireAt'])
        while fleet.now() < stop - timedelta(seconds=PICKUP_SECONDS):
            assert tunnel.poll() is None
            assert monitor.poll() is None, 'WORKSTATION_OBSERVER_EXITED'
            close_resources.observe()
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
        do('collect.log', launch+['collect', manifest], pickup_timeout(stop, RESCUE_SECONDS, PICKUP_SECONDS))
        report = fleet.read('collect.log')
        if report['kept'] and not report['failures']:
            retain_and_clear_staging(report, stop)
            do('collect-final.log', launch+['collect', manifest], pickup_timeout(stop, RESCUE_SECONDS, PICKUP_SECONDS))
            report = fleet.read('collect-final.log')
        assert not report['failures'] and not report['kept'] and not report['pending']
        if json.loads(manifest.read_bytes())['standard'].get('restoreOnly'):
            # Before the close deletes them: the capture's manifest and Secrets to restoreOnly.keepDirectory, only there.
            do('snapshot-export.log', PY+[D/'launch_case.py', 'snapshot-export', manifest], pickup_timeout(stop, RESCUE_SECONDS, 120))
        do('native-close.log', launch+['close', manifest], pickup_timeout(stop, RESCUE_SECONDS, 120))
        return report['collected'][C['caseName']]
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
    pickup = D/'collected'/C['caseName']/'attempt-1'
    if json.loads((D/'case.json').read_text()).get('restoreOnly'):
        return score_restore_only(pickup)
    receipt = k_receipt.collected(pickup, json.loads((D/'case.json').read_text()))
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
    parser.add_argument('--proof', type=Path)
    parser.add_argument('--cutoff')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--score', action='store_true')
    mode.add_argument('--rescue', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.rescue:
        rescue()
    elif args.score:
        return score(args.output)
    else:
        if not args.proof or not args.cutoff:
            parser.error('Live runs require --proof and --cutoff')
        outcome = run(args.output, args.proof, args.cutoff)
        print(json.dumps({'nativeOutcome': outcome, 'providerRetired': True}))
        # The verdict is computed after the provider is retired: it reads only the collected evidence.
        return score(args.output) if outcome == 'scored' else 1


if __name__ == '__main__':
    raise SystemExit(main())

