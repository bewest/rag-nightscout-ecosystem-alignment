"""Verify the exact run-owned provider and cluster resources have gone away."""
from datetime import datetime
import json
from fleet import (
    C, D, DO, K, RUN, SHAPES, check_pool, check_pool_request, cmd, create_pending, now, pool_receipt, pool_rows, pools,
    read, request_time, save, stamp,
)

live_pools = pools()
cloud_droplets = json.loads(cmd(DO + ['compute', 'droplet', 'list', '-o', 'json']))
live_droplets = {v['id'] for v in cloud_droplets}
known_nodes = read('worker-ids.json') if (D / 'worker-ids.json').exists() else {}
storage_measured = (D / 'storage-custody.json').is_file()
storage_started = (D / 'storage-start-intent.json').exists() or (D / 'store.private.json').exists()
storage = read('storage-custody.json') if storage_measured else {'volumes': [], 'children': {}}
opening = read('opening.json')
plan = read('armed.json')
cloud_volumes = json.loads(cmd(DO + ['compute', 'volume', 'list', '-o', 'json']))
claims = set(storage.get('claims', ()))
created = D / 'collected/ladder/attempt-1/files/runtime/created.json'
if created.is_file():
    claims.update('pvc-' + row['uid'] for row in json.loads(created.read_bytes())
                  if row['kind'] == 'PersistentVolumeClaim')
held_volumes = {v['id'] for v in cloud_volumes
                if v['id'] in storage['volumes'] or v['name'] in claims}
assert not held_volumes.intersection(opening['volumeIds'])
snapshot_ids = {str(v['id']) for v in json.loads(cmd(DO + ['compute', 'snapshot', 'list', '--resource', 'volume', '-o', 'json']))}
pool_observations = {}
pool_issues = {}
pending_creates = []
attempted = set()
owned = set()
for name in SHAPES:
    receipt = pool_receipt(name)
    matches = pool_rows(name, live_pools, receipt)
    if matches:
        pool_observations[name] = matches
        attempted.add(name)
    if receipt:
        attempted.add(name)
        owned.add(name)
    try:
        requested = request_time(name, opening, plan)
        if requested is not None:
            attempted.add(name)
        if len(matches) > 1:
            raise ValueError('POOL_CUSTODY_AMBIGUOUS: ' + name)
        if matches:
            row, = matches
            check_pool(name, row, opening, receipt)
            if receipt is None:
                check_pool_request(name, row, requested)
            owned.add(name)
        elif receipt is None and create_pending(requested):
            pending_creates.append(name)
    except (KeyError, ValueError) as error:
        pool_issues[name] = str(error)
# The node-loss run deleted a droplet (fleet.delete_droplet) and the pool may have replaced it: the deleted id stays in
# custody until the provider no longer lists it, and replacements are in worker-ids.json (fleet.nodes during the run).
node_loss = read('node-loss-droplets.json') if (D / 'node-loss-droplets.json').exists() else {'deleted': []}
lost_droplets = {row['dropletId'] for row in node_loss['deleted']}
remaining = {
    'pools': sorted(pool_observations),
    'poolIssues': pool_issues,
    'pendingPoolCreates': sorted(pending_creates),
    'droplets': sorted(({n['dropletId'] for n in known_nodes.values()} | lost_droplets) & live_droplets
                       | {v['id'] for v in cloud_droplets if C['ownerLabel'] in v.get('tags', ())}),
    'volumes': sorted(held_volumes),
    'snapshots': sorted(snapshot_ids.intersection(str(v['handle']) for v in storage['children'].values() if v.get('handle'))),
}
if storage_started and not storage_measured:
    remaining['storageCustody'] = 'Storage provisioning was attempted and custody is missing'
for ns in (C['storeNamespace'], C['namespacePrefix'] + RUN + '-ladder-a1'):
    if cmd(K + ['get', 'ns', ns, '--ignore-not-found=true', '-o', 'name']).strip():
        remaining.setdefault('namespaces', []).append(ns)
for label, scope, kinds in [
    ('nightscout.org/campaign=' + RUN, ['-n', 'bench-control'], 'job,pod,configmap,secret,serviceaccount,role,rolebinding'),
    ('nightscout.org/campaign=' + RUN, [], 'clusterrole,clusterrolebinding,validatingadmissionpolicy,validatingadmissionpolicybinding'),
    ('app.kubernetes.io/name=prepull-' + RUN, ['-n','bench-control'], 'daemonset'),
    ('nightscout.org/case-supervisor=' + RUN + '-ladder-a1', ['-n','bench-control'], 'job,pod,serviceaccount,role,rolebinding'),
    ('nightscout.org/case-supervisor=' + RUN + '-ladder-a1', [], 'clusterrole,clusterrolebinding'),
    ('nightscout.org/run-id=' + RUN + '-ladder-a1', [], 'volumesnapshotcontents,clusterrole,clusterrolebinding'),
]:
    refs = cmd(K + scope + ['get', kinds, '-l', label, '-o', 'name']).strip().splitlines()
    if refs:
        remaining.setdefault('objects', []).extend(refs)
# The candidate's capture (snapshot_store.py) is kept on purpose: exactly the contents labelled with the named fixture
# ids (this run's own restore-only capture, or the snapshot it ran from) and their provider snapshots. A content labelled
# with any other fixture id of this campaign is a leftover; nothing else is exempt.
case = json.loads((D / 'case.json').read_text()) if (D / 'case.json').is_file() else {}   # paid_launcher.prepare writes it
named = ([RUN + '-ladder-a1'] if case.get('restoreOnly') else []) + \
        ([case['fromSnapshot']['fixtureId']] if case.get('fromSnapshot') else [])
labelled = json.loads(cmd(K + ['get', 'volumesnapshotcontents', '-l', 'nightscout.org/fixture', '-o', 'json']) or '{"items":[]}')['items']
fixture_of = lambda x: x['metadata']['labels']['nightscout.org/fixture']
kept_contents = [x for x in labelled if fixture_of(x) in named]
stray = [x for x in labelled if fixture_of(x).startswith(RUN + '-') and fixture_of(x) not in named]
if stray:
    remaining.setdefault('objects', []).extend('volumesnapshotcontent/' + x['metadata']['name'] for x in stray)
kept_handles = {str((x.get('status') or {}).get('snapshotHandle') or x['spec']['source'].get('snapshotHandle')) for x in kept_contents}
kept = {'fixtureIds': named, 'volumeSnapshotContents': sorted(x['metadata']['name'] for x in kept_contents),
        'deletionPolicies': sorted({x['spec']['deletionPolicy'] for x in kept_contents}),
        'providerSnapshots': sorted(snapshot_ids & kept_handles), 'reason': 'candidate materialization, kept until the candidate retires (C5(5))'}
if case.get('restoreOnly') and not (len(kept_contents) == 4 and kept['deletionPolicies'] == ['Retain']):
    kept['problem'] = 'the restore qualification did not leave four Retain contents'
end = now()
# Pool creation can start after the guard is armed; charging all four from arming bounds the run conservatively.
seconds = (end - datetime.fromisoformat(plan['utc'])).total_seconds()
rate = sum(opening['rates'][name] * SHAPES[name][1] for name in attempted)
total = rate * seconds / 3600 + plan['storageReserveUsd']
# Worst case for each lost droplet: the pool's replacement billed one more full app-node hour.
replacement_usd = len(lost_droplets) * opening['rates'][C['appPool']]
total += replacement_usd
empty = not any(remaining.values())
save('provider-close.json', {'utc': stamp(), 'empty': empty, 'remaining': remaining,
    'ownedPools': len(owned), 'ownedVolumes': len(storage['volumes']),
    'ownedSnapshots': len(storage['children']), 'elapsedSeconds': seconds,
    'storageCustody': 'observed' if storage_measured else 'missing' if storage_started else 'before-provisioning',
    'poolObservations': pool_observations, 'attemptedPools': sorted(attempted),
    'costUpperEstimateUsd': round(total, 4), 'nodeLossDroplets': sorted(lost_droplets),
    'nodeLossReplacementUsd': replacement_usd, 'keptSnapshots': kept, 'includesStorageReserveUsd': plan['storageReserveUsd'],
    'forecastBasis': 'Full requested fleet billed from arming to this absence check, plus storage reserve.', 'invoiceSeen': False})
print('Verified absence:', empty, 'cost upper estimate USD:', round(total, 4))
if empty:
    for timer in ('nightscout-' + RUN + '-retire.timer', 'nightscout-' + RUN + '-hardstop.timer'):
        state = cmd(['systemctl', '--user', 'show', timer, '-p', 'ActiveState', '--value']).strip()
        if state in ('active', 'activating'):
            cmd(['systemctl', '--user', 'stop', timer])
    (D / 'store.private.json').unlink(missing_ok=True)
raise SystemExit(not empty)
