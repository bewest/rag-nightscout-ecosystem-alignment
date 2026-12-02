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
            assert not any(pod.get(key) for key in ('affinity','nodeName','hostNetwork'))
            # A soft spread (ScheduleAnyway; deploy round 6 spreads realtime and evaluator by hostname, C5(6)) never
            # makes a pod unschedulable, so the request fit is unchanged; a hard spread is not modelled and is refused.
            assert all(t.get('whenUnsatisfiable') == 'ScheduleAnyway' for t in pod.get('topologySpreadConstraints', ()))
            pool = pod['nodeSelector'][POOL]
            assert pool in (apps, pg)
            pods[pool].extend([(item['metadata']['name'], budget(pod))]*spec.get('replicas', spec.get('parallelism',1)))
    copy = m['standard']['freshCopy']
    pods[apps].append(('fresh COPY', (copy['millicpu'], copy['memoryMiB']*2**20)))
    return m, pods


# Allocatable (millicpus, bytes) per DigitalOcean Kubernetes node shape, and where each figure comes from. The live
# fit (--live) reads the real nodes; this table serves only the projected fit before any pool is bought.
ALLOCATABLE = {
    # measured: paid DOKS nodes, 2026-11-24 (artifacts paid-c5-ladder-20261124/attempt10/10-node-fit.json, pool c5nom-app)
    'g-16vcpu-64gb': (15860, 61873381376),
    # measured: same file, pool c5nom-pg
    'm-16vcpu-128gb': (15860, 125396086784),
    # measured: prepaid DOKS nodes (k1-components-20261118/fit-nodes.json, r6-prepaid-rollout-20261201/nodes.json)
    's-4vcpu-8gb': (3890, 6568216 * 1024),
    's-2vcpu-4gb': (1900, 3074892 * 1024),
    # read-derived, never measured on DOKS: CPU reserve interpolated between the measured 4-vCPU (110m) and 16-vCPU
    # (140m) nodes; memory lost to the platform interpolated by nominal size between the measured 8 GB (1.74 GiB) and
    # 64 GB (6.38 GiB) nodes, 3.73 GiB at 32 GB, rounded down to 28 GiB allocatable. Replace with the live fit's figure
    # once a g-8vcpu-32gb node has been read.
    'g-8vcpu-32gb': (7880, 28 * 2**30),
}
# Platform pods (DaemonSets and DOKS system pods) already on a node before the case: measured on the paid DOKS nodes of
# 2026-11-24 (same file), the largest per node of each pool kind. The pool tainted for PostgreSQL carries fewer.
PLATFORM = {'app': (727, 931135488), 'pg': (617, 792723456)}


def projected(m):
    """Free capacity per node of each pool: the admission's shape and count, the shape's allocatable less the platform
    pods. A shape without an allocatable figure is refused rather than guessed."""
    free = {}
    for target, kind in zip(m['nodePools'], ('app', 'pg')):
        shape, count = fleet.SHAPES[target]
        if shape not in ALLOCATABLE:
            raise ValueError('FIT_SHAPE_UNKNOWN:' + shape)
        free[target] = [leftover(ALLOCATABLE[shape], PLATFORM[kind])] * count
    return free


def taint(value):
    """('key', 'value', 'Effect') from the admission's pgTaint, key=value:Effect."""
    pair, effect = value.rsplit(':', 1)
    key, _, text = pair.partition('=')
    return key, text or None, effect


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
        expected = {taint(fleet.C['paidTaint'])} | ({taint(fleet.C['pgTaint'])} if pool == m['nodePools'][1] else set())
        assert blocked == expected
        cap = n['status']['allocatable']
        size = (quantity(cap['cpu'], True, k.need), quantity(cap['memory'], False, k.need))
        free[pool].append(leftover(size, current[name]))
    assert [len(free[name]) for name in m['nodePools']] == [fleet.SHAPES[name][1] for name in m['nodePools']]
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
    free = live(m) if use_live else projected(m)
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

