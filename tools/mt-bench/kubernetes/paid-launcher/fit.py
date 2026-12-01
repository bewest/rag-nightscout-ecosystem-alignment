"""Fit the exact fresh campaign against previous or live worker allocatable capacity."""
import argparse
from collections import defaultdict
import copy
from pathlib import Path
import json
import sys

import fleet
import launch_case
sys.path.insert(0, str(launch_case.HARNESS))
import kube_adapter as k

POOL = 'doks.digitalocean.com/node-pool'
A = fleet.D.parent


def budget(pod):
    pod = copy.deepcopy(pod)
    for c in [*pod.get('initContainers', ()), *pod['containers']]:
        requests = c.setdefault('resources', {}).setdefault('requests', {})
        for name in ('cpu','memory','ephemeral-storage'):
            requests.setdefault(name, '0')
    result = k.resource_budget.pod_budget(pod, 'requests-v1', k.need)
    return result['millicpus'], result['memoryBytes']


def plus(a, b):
    return tuple(x + y for x, y in zip(a, b))


def leftover(a, b):
    return tuple(x - y for x, y in zip(a, b))


def planned(out):
    m = launch_case.read(out/'campaign.json')
    apps, pg = m['nodePools']
    stage_dir = out/(m['campaign']+'-ladder-a1')/'stages'
    docs = [launch_case.read(x) for x in sorted(stage_dir.glob('*.json'))]
    docs += [launch_case.read(out/'controller-render.json'), {'items':launch_case.store_resources()}]
    pods = defaultdict(list)
    for doc in docs:
        for item in doc['items']:
            if item['kind'] not in ('Job', 'Deployment', 'StatefulSet', 'CronJob'):
                continue
            # A CronJob (the hourly device-status seal, deploy round 6) holds one Job's pod at a time (Forbid).
            spec = item['spec']['jobTemplate']['spec'] if item['kind'] == 'CronJob' else item['spec']
            pod = spec['template']['spec']
            assert not any(pod.get(key) for key in ('affinity','topologySpreadConstraints','nodeName','hostNetwork'))
            pool = pod['nodeSelector'][POOL]
            assert pool in (apps, pg)
            pods[pool].extend([(item['metadata']['name'], budget(pod))]*spec.get('replicas', spec.get('parallelism',1)))
    copy = m['standard']['freshCopy']
    pods[apps].append(('fresh COPY', (copy['millicpu'], copy['memoryMiB']*2**20)))
    return m, pods


def reserve_previous(m):
    source = A/'paid-c5-ladder-20261124/attempt10/10-node-fit.json'
    data = launch_case.read(source)['nodes']
    free = {}
    for target, old in zip(m['nodePools'], ('c5nom-app','c5nom-pg')):
        rows = [n for n in data if n['pool'] == old]
        cap = tuple(min(row['allocatable'][i] for row in rows) for i in range(2))
        platform = tuple(max(sum(p['current'][i] for p in row['pods'] if p['role']=='existing')
                             for row in rows) for i in range(2))
        free[target] = [leftover(cap, platform)] * (3 if old=='c5nom-app' else 1)
    return free


def live(m):
    nodes = json.loads(fleet.cmd(fleet.K+['get','nodes','-l','lane='+fleet.C['ownerLabel'],'-o','json']))['items']
    podlist = json.loads(fleet.cmd(fleet.K+['get','pods','-A','-o','json']))['items']
    current = defaultdict(lambda:(0,0))
    for entry in podlist:
        if entry.get('status',{}).get('phase') in ('Failed','Succeeded'):
            continue
        node = entry['spec'].get('nodeName')
        if node:
            current[node] = plus(current[node], budget(entry['spec']))
    from resource_budget import quantity
    free = defaultdict(list)
    for n in sorted(nodes, key=lambda x: x['metadata']['name']):
        name = n['metadata']['name']
        pool = n['metadata']['labels'][POOL]
        assert pool in m['nodePools'] and not n['spec'].get('unschedulable')
        conditions = {row['type']: row['status'] for row in n['status']['conditions']}
        assert conditions['Ready'] == 'True'
        assert all(conditions.get(kind) == 'False' for kind in ('MemoryPressure','DiskPressure','PIDPressure'))
        blocked = {(t['key'], t.get('value'), t['effect']) for t in n['spec'].get('taints', ())
                   if t['effect'] in ('NoSchedule','NoExecute')}
        expected = {('nominal-pg','only','NoSchedule')} if pool == m['nodePools'][1] else set()
        assert blocked == expected
        cap = n['status']['allocatable']
        size = (quantity(cap['cpu'], True, k.need), quantity(cap['memory'], False, k.need))
        free[pool].append(leftover(size, current[name]))
    assert [len(free[name]) for name in m['nodePools']] == [3,1]
    return free


def fit(offer, capacity):
    sizes = [max(row[i] for row in capacity) for i in range(2)]
    remaining = list(capacity)
    placement = [[] for _ in capacity]
    def weight(amount):
        return max(v / cap for v, cap in zip(amount, sizes))
    for name, request in sorted(offer, key=lambda row: weight(row[1]), reverse=True):
        allowed = [i for i, room in enumerate(remaining) if all(v>=0 for v in leftover(room,request))]
        if not allowed:
            raise ValueError(f'POD_DOES_NOT_FIT:{name}:{request}:{remaining}')
        slot = max(allowed,key=lambda i:min(v/cap for v,cap in zip(leftover(remaining[i],request),sizes)))
        remaining[slot] = leftover(remaining[slot],request)
        placement[slot].append(name)
    return {'starting':capacity,'remaining':remaining,'placement':placement}


def run(out, use_live):
    m, requests = planned(out)
    free = live(m) if use_live else reserve_previous(m)
    if use_live:
        # The evidence store is already Ready and its actual allocation is counted in live().
        pool = m['nodePools'][0]
        requests[pool] = [(name, amount) for name, amount in requests[pool] if name != 's3']
    report = {pool:fit(requests[pool],free[pool]) for pool in m['nodePools']}
    fleet.save('live-fit.json' if use_live else 'projected-fit.json',dict(verdict='PASS', pools=report))
    return report


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--live', action='store_true')
    args=parser.parse_args()
    run(args.out,args.live)

