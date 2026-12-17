"""Custody and bounded billing for the November 25 fresh COPY 10k point."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess

D = Path(__file__).resolve().parent
C = json.loads((D / 'admission.json').read_text())
RUN = C['campaign']
K = ['/home/bewest/.local/bin/kubectl', '--context', C['context'], '--request-timeout=20s']
# The provider. A smoke admission (paid_launcher.py smoke, no spend) names the doctl stub instead: it lists nothing and
# refuses every create and delete, so the post-arming path runs against a prepaid target with no provider call.
DO = C['smoke']['doctl'] if C.get('smoke') else ['/snap/bin/doctl']
CLUSTER = 'do-helloworld'
POOL = DO + ['kubernetes', 'cluster', 'node-pool']
SHAPES = {C['appPool']: (C['appShape'], C['appCount']), C['pgPool']: (C['pgShape'], C['pgCount'])}
UNIT = 'nightscout-' + RUN
CREATE_TIMEOUT_SECONDS = 240
CREATE_VISIBILITY_SECONDS = 60
os.umask(0o077)


def now():
    return datetime.now(timezone.utc)


def read(name):
    return json.loads((D / name).read_text())


def save(name, value):
    target = D / name
    temp = target.with_suffix(target.suffix + '.' + str(os.getpid()))
    temp.write_text(json.dumps(value, indent=2) + '\n')
    temp.replace(target)


def cmd(args, timeout=90):
    return subprocess.check_output(args, text=True, timeout=timeout)


def pools():
    return json.loads(cmd(POOL + ['list', CLUSTER, '-o', 'json']))


def stamp():
    return now().isoformat()


def provider_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def intent_identity(name, opening, armed):
    shape, count = SHAPES[name]
    return {'name': name, 'shape': shape, 'count': count, 'owner': C['ownerLabel'],
            'baselineUtc': opening['utc'], 'armedUtc': armed['utc']}


def request_time(name, opening, armed):
    filename = name + '.create-intent.json'
    if not (D / filename).exists():
        return None
    record = read(filename)
    requested = provider_time(record.pop('requestedUtc'))
    if record != intent_identity(name, opening, armed) or not (
            provider_time(opening['utc']) <= provider_time(armed['utc']) <= requested
            <= now() and requested < provider_time(armed['retireAt'])):
        raise ValueError('POOL_CREATE_INTENT_MISMATCH: ' + name)
    return requested


def pool_receipt(name):
    filename = name + '.json'
    return read(filename) if (D / filename).exists() else None


def pool_rows(name, live, receipt):
    return [row for row in live if row['name'] == name or receipt and row['id'] == receipt['id']]


def create_pending(requested):
    return requested is not None and now() < requested + timedelta(
        seconds=CREATE_TIMEOUT_SECONDS + CREATE_VISIBILITY_SECONDS)


def check_pool(name, row, opening, receipt=None):
    if not (row['id'] and row['id'] not in opening['pools'].values() and name not in opening['pools']
            and row['name'] == name and row['size'] == SHAPES[name][0]
            and C['ownerLabel'] in (row.get('tags') or ()) and (row.get('labels') or {}).get('lane') == C['ownerLabel']
            and (receipt is None or receipt['id'] == row['id'])):
        raise ValueError('POOL_OWNERSHIP_MISMATCH: ' + name + ' ' + str(row['id']))


def check_pool_request(name, row, requested):
    # A newly accepted pool can be visible before its first node exists.
    # Node timestamps, when available, must corroborate the request.
    if requested is None or any(provider_time(n['created_at']) < requested.replace(microsecond=0)
                                for n in (row.get('nodes') or ()) if n.get('created_at')):
        raise ValueError('POOL_CREATE_CUSTODY_MISSING: ' + name)


def baseline():
    if (D / 'armed.json').exists():
        raise RuntimeError('A billing window is already armed')
    live = pools()
    if any(p['name'] in SHAPES for p in live):
        raise RuntimeError('A requested name already exists')
    sizes = {s['slug']: s for s in json.loads(cmd(DO + ['compute', 'size', 'list', '-o', 'json']))}
    rates = {name: sizes[shape]['price_hourly'] for name, (shape, _) in SHAPES.items()}
    assert all('sfo2' in sizes[shape]['regions'] for shape, _ in SHAPES.values())
    assert rates[C['appPool']] == C['appHourlyUsd'] and rates[C['pgPool']] == C['pgHourlyUsd']
    volume_ids = [v['id'] for v in json.loads(cmd(DO + ['compute', 'volume', 'list', '-o', 'json']))]
    snaps = [v['id'] for v in json.loads(cmd(DO + ['compute', 'snapshot', 'list', '--resource', 'volume', '-o', 'json']))]
    save('opening.json', {'utc': stamp(), 'rates': rates, 'pools': {p['name']: p['id'] for p in live},
                          'volumeIds': volume_ids, 'snapshotIds': snaps})
    print('Baseline pools, volumes, snapshots:', len(live), len(volume_ids), len(snaps))


def active_timer(suffix):
    return cmd(['systemctl', '--user', 'is-active', UNIT + '-' + suffix + '.timer']).strip() == 'active'


# The longest armed window: 30 h (8 h until 2026-12-17, 5 h 30 min until 2026-12-04). Raised for the 24 h soak on the
# series tree (REQUAL-SERIES phase C: case deadline 98,696 s), under the maintainer's ruling that limits on nominal runs
# may be raised for them. The case's ceilingUsd still bounds the armed fleet's cost below.
MAX_ARMED = timedelta(hours=30)


def arm(cutoff):
    baseline()
    opening = now()
    hard = datetime.fromisoformat(cutoff)
    assert opening < hard <= opening + MAX_ARMED
    retire = hard - timedelta(minutes=30)
    backup = hard - timedelta(minutes=15)
    assert (retire - opening) >= timedelta(minutes=90)
    price = sum(read('opening.json')['rates'][name] * count for name, (_, count) in SHAPES.items())
    total = (hard - opening).total_seconds() / 3600 * price + 1.50
    assert total <= C['ceilingUsd']
    for suffix, when, action in [('retire', retire, 'teardown'), ('hardstop', backup, 'retire-pools')]:
        unit = UNIT + '-' + suffix
        cmd(['systemd-run', '--user', '--unit=' + unit, '--on-calendar=' + when.strftime('%Y-%m-%d %H:%M:%S UTC'),
             '--timer-property=AccuracySec=1s', '--timer-property=Persistent=true', '/usr/bin/python3', '-B', str(Path(__file__).resolve()), action])
        assert active_timer(suffix)
    save('armed.json', {'utc': opening.isoformat(), 'retireAt': retire.isoformat(),
                        'backupAt': backup.isoformat(), 'absenceBy': hard.isoformat(),
                        'storageReserveUsd': 1.5, 'maxFleetUsdWithReserve': total})
    print(read('armed.json'))


def create(name):
    armed = read('armed.json')
    opening = read('opening.json')
    assert active_timer('retire') and active_timer('hardstop')
    assert now() + timedelta(minutes=45) < datetime.fromisoformat(armed['retireAt'])
    assert name not in opening['pools']
    assert not any(p['name'] == name for p in pools())
    shape, count = SHAPES[name]
    args = POOL + ['create', CLUSTER, '--name', name, '--size', shape, '--count', str(count),
                   '--tag', C['ownerLabel'], '--label', 'lane=' + C['ownerLabel']]
    # Both pools carry the paid-run taint (only this run's pods tolerate it); the PostgreSQL pool also its own.
    args.extend(['--taint', C['paidTaint']])
    if name == C['pgPool']:
        args.extend(['--taint', C['pgTaint']])
    # Record our one bounded request before the provider can accept it.
    with (D / (name + '.create-intent.json')).open('x') as stream:
        json.dump(dict(intent_identity(name, opening, armed), requestedUtc=stamp()), stream)
        stream.flush()
        os.fsync(stream.fileno())
    result, = json.loads(cmd(args + ['-o', 'json'], timeout=CREATE_TIMEOUT_SECONDS))
    check_pool(name, result, opening)
    save(name + '.json', result)
    print(name, result['id'])


def retire_pool(name):
    receipt = pool_receipt(name)
    matches = pool_rows(name, pools(), receipt)
    opening = read('opening.json')
    requested = request_time(name, opening, read('armed.json')) if receipt is None else None
    if not matches:
        if create_pending(requested):
            return name + ' not visible while create reconciles'
        return name + ' absent'
    if len(matches) != 1:
        raise ValueError('POOL_CUSTODY_AMBIGUOUS: ' + name)
    live, = matches
    check_pool(name, live, opening, receipt)
    if receipt is None:
        check_pool_request(name, live, requested)
        save(name + '.json', live)
    cmd(POOL + ['delete', CLUSTER, live['id'], '--force'], timeout=180)
    return name + ' retirement requested'


def revoke_evidence_key():
    """External bucket (Amendment 2): the controller's key ends with the pools, at the retire timer and again at the hard
    stop. Revocation is a doctl call by key name (evidence_bucket.SpacesKeys), so it needs only doctl's own login, which
    the timers have, not the workstation's S3 account key. The bucket and its evidence are not touched here."""
    if C.get('storeExternal') is None:
        return None
    import sys
    sys.path.insert(0, C['harness'])   # the harness's evidence_bucket.py, as launch_case imports it
    import evidence_bucket
    keys = evidence_bucket.keys_for({'provider': C['storeExternal']['provider']}, os.environ)
    if keys.exists(C['storeBucket']):
        keys.revoke(C['storeBucket'])
    gone = not keys.exists(C['storeBucket'])
    save('evidence-key-revoked-' + str(int(now().timestamp())) + '.json', {'utc': stamp(), 'bucket': C['storeBucket'],
                                                                          'keyAbsent': gone})
    return gone


def retire_pools():
    if not (D / 'armed.json').exists():
        return
    try:
        revoke_evidence_key()
    except Exception as error:   # recorded; verify-close reports a key that remains
        save('evidence-key-revoke-error.json', {'utc': stamp(), 'error': str(error)[:300]})
    with ThreadPoolExecutor(max_workers=2) as threads:
        futures = [threads.submit(retire_pool, name) for name in SHAPES]
        outcomes = [(str(f.exception()) if f.exception() else f.result()) for f in futures]
        save('pool-retirement-' + str(int(now().timestamp())) + '.json', {'utc': stamp(), 'outcomes': outcomes})
        for f in futures:
            print(f.result())


def nodes():
    resources = json.loads(cmd(K + ['get', 'nodes', '-l', 'lane=' + C['ownerLabel'], '-o', 'json']))['items']
    result = {}
    for row in resources:
        meta, spec = row['metadata'], row['spec']
        name = meta['labels']['doks.digitalocean.com/node-pool']
        receipt = read(name + '.json')
        assert name in SHAPES and meta['labels']['doks.digitalocean.com/node-pool-id'] == receipt['id']
        prefix, number = spec['providerID'].rsplit('://', 1)
        assert prefix == 'digitalocean' and number.isdigit()
        result[meta['name']] = {'pool': name, 'nodeUid': meta['uid'], 'dropletId': int(number),
            'ready': any(c['type'] == 'Ready' and c['status'] == 'True' for c in row['status']['conditions'])}
    prior = read('worker-ids.json') if (D / 'worker-ids.json').exists() else {}
    save('worker-ids.json', dict(prior, **result))
    print('Ready run-owned nodes', sum(n['ready'] for n in result.values()), '/', sum(count for _, count in SHAPES.values()))


NODE_LOSS = 'node-loss-droplets.json'


def delete_droplet(node_name):
    """The node-loss run's one provider action (node_loss.Actor, droplet mode): delete the droplet behind one of the run's
    own app-pool nodes. The id comes from worker-ids.json (each row checked against our pool receipt by nodes()); the
    provider's droplet must carry the node's name. The intent is recorded before the request, so teardown and the absence
    check know the droplet even if the run stops here. No cordon, drain, pod or Node delete."""
    row = read('worker-ids.json').get(node_name)
    if not row or row['pool'] != C['appPool']:
        raise ValueError('NODE_LOSS_NOT_AN_APP_NODE: ' + node_name)
    droplet, = json.loads(cmd(DO + ['compute', 'droplet', 'get', str(row['dropletId']), '-o', 'json']))
    if droplet['id'] != row['dropletId'] or droplet['name'] != node_name:
        raise ValueError('NODE_LOSS_DROPLET_OWNERSHIP: ' + node_name)
    record = read(NODE_LOSS) if (D / NODE_LOSS).exists() else {'deleted': []}
    record['deleted'].append({'node': node_name, 'dropletId': row['dropletId'], 'tags': droplet.get('tags') or [],
                              'requestedUtc': stamp()})
    save(NODE_LOSS, record)
    cmd(DO + ['compute', 'droplet', 'delete', str(row['dropletId']), '--force'], timeout=120)
    return {'dropletId': row['dropletId'], 'node': node_name, 'provider': 'doctl compute droplet delete --force',
            'tags': droplet.get('tags') or []}


def teardown():
    if not (D / 'armed.json').exists():
        return
    try:
        subprocess.run(['/usr/bin/python3', '-B', str(D / 'close_resources.py')], check=True, timeout=300)
    finally:
        retire_pools()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=[
        'baseline', 'arm', 'create-app', 'create-pg', 'nodes', 'retire-one', 'retire-pools', 'teardown'
    ])
    parser.add_argument('--cutoff', help='Explicit ISO 8601 cutoff for arm')
    parser.add_argument('--pool', choices=SHAPES, help='Exact configured pool for retire-one')
    args = parser.parse_args()
    action = args.action
    if (action == 'retire-one') != (args.pool is not None):
        parser.error('Use --pool with retire-one')
    if action == 'retire-one':
        if not (D / 'armed.json').exists():
            parser.error('retire-one requires an armed run')
        print(retire_pool(args.pool))
        parser.exit()
    if action == 'arm':
        arm(args.cutoff)
        parser.exit()
    if action == 'create-app':
        create(C['appPool'])
    elif action == 'create-pg':
        create(C['pgPool'])
    else:
        {'baseline': baseline, 'nodes': nodes, 'retire-pools': retire_pools, 'teardown': teardown}[action]()
