#!/usr/bin/env python3
"""The Kubernetes node-removal timeline, measured outside spend before the node-loss run (C5(4)(3); C5(6) Open; brief
R6-RUNSPLIT section 3). A throwaway one-node pool and one dummy StatefulSet Pod; the node's droplet is deleted through the
provider; the probe records the droplet delete request, Node NotReady, Node object deleted, the Pod deleted, recreated
(scheduled) and Ready, and the pool's replacement droplet, if any.

  node_removal_probe.py plan  --out DIR [--shape S] [--bound SECONDS]   offline: names, commands, cost forecast
  node_removal_probe.py run   --out DIR --cutoff ISO [...]              live: creates the pool, deletes its droplet
  node_removal_probe.py retire --out DIR                                teardown only (the armed timer calls it)

Nothing here force-deletes a Pod or a Node, changes a toleration, cordons or drains: the probe only deletes the droplet
and watches what Kubernetes and the DigitalOcean cloud controller do. The Pod's only toleration is for the probe pool's own
NoSchedule taint (so nothing else lands there); its not-ready and unreachable tolerations are the cluster defaults.
Placement: the Pod prefers the probe node (weight 100) and may be recreated on any untainted node of the cluster after
the loss, as a lost slice is on the surviving nodes. A Pod not first placed on the probe node is refused before any delete.

Stop rule (the coordinator's, recorded in the result): if the Pod is not Ready again within STOP_RULE_SECONDS of the
delete request, the result says STOP_BEFORE_SPEND and the node-loss run waits for the maintainer (shortening eviction or
deleting the Node on droplet loss is a one-writer-per-tenant question: the evaluator has no lease).
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

KUBECTL = '/home/bewest/.local/bin/kubectl'
DOCTL = '/snap/bin/doctl'
CLUSTER = 'do-helloworld'
CONTEXT = 'do-sfo2-do-helloworld'
SHAPE = 's-1vcpu-2gb'
IMAGE = 'registry.k8s.io/pause:3.10'
STOP_RULE_SECONDS = 60
BOUND_SECONDS = 900          # observation after the delete request
READY_SECONDS = 900          # pool node Ready, then Pod Ready
SETUP_SECONDS = 1200         # forecast: pool create, node Ready, Pod Ready
TEARDOWN_SECONDS = 600       # forecast: pool delete and absence
CEILING_USD = 0.25
POLL_SECONDS = 1.0


class Refused(RuntimeError):
    pass


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def epoch(text):
    return datetime.fromisoformat(text.replace('Z', '+00:00')).timestamp() if text else None


def names(out):
    """Names derived from the output directory's stamp (written once by `plan`/`run`)."""
    stamp = json.loads((Path(out) / 'probe-plan.json').read_text())['stamp']
    owner = 'nlprobe-' + stamp
    return {'pool': owner, 'namespace': owner, 'owner': owner, 'taint': 'nightscout.org/probe=%s:NoSchedule' % owner,
            'unit': 'nightscout-' + owner}


def statefulset(n):
    key, rest = n['taint'].split('=', 1)
    value, effect = rest.split(':')
    return {'apiVersion': 'apps/v1', 'kind': 'StatefulSet',
            'metadata': {'name': 'probe', 'namespace': n['namespace'], 'labels': {'lane': n['owner']}},
            'spec': {'replicas': 1, 'serviceName': 'probe', 'selector': {'matchLabels': {'app': 'probe'}},
                     'template': {'metadata': {'labels': {'app': 'probe', 'lane': n['owner']}}, 'spec': {
                         'terminationGracePeriodSeconds': 5,
                         'tolerations': [{'key': key, 'operator': 'Equal', 'value': value, 'effect': effect}],
                         'affinity': {'nodeAffinity': {'preferredDuringSchedulingIgnoredDuringExecution': [
                             {'weight': 100, 'preference': {'matchExpressions': [
                                 {'key': 'lane', 'operator': 'In', 'values': [n['owner']]}]}}]}},
                         'containers': [{'name': 'pause', 'image': IMAGE,
                                         'resources': {'requests': {'cpu': '10m', 'memory': '16Mi'},
                                                       'limits': {'cpu': '50m', 'memory': '32Mi'}}}]}}}}


def forecast(rate, bound=BOUND_SECONDS):
    """Upper estimate: the original and one replacement droplet for the whole probe, each billed at least one hour."""
    seconds = SETUP_SECONDS + bound + TEARDOWN_SECONDS
    return {'hourlyUsd': rate, 'seconds': seconds, 'droplets': 2,
            'upperUsd': round(2 * rate * max(1.0, seconds / 3600), 4),
            'basis': 'two droplets (the probe node and a possible pool replacement), each billed for the whole probe and '
                     'at least one hour'}


class Probe:
    """SH(argv, data=None) -> stdout, raising on a non-zero exit. CLOCK and SLEEP are injectable (tests)."""

    def __init__(self, out, sh, *, context=CONTEXT, cluster=CLUSTER, shape=SHAPE, bound=BOUND_SECONDS,
                 clock=time.time, sleep=time.sleep, ceiling=CEILING_USD):
        self.out, self.sh, self.context, self.cluster, self.shape = Path(out), sh, context, cluster, shape
        self.bound, self.clock, self.sleep, self.ceiling = bound, clock, sleep, ceiling
        self.n = names(out)
        self.k = [KUBECTL, '--context', context, '--request-timeout=20s']
        self.pool_cmd = [DOCTL, 'kubernetes', 'cluster', 'node-pool']
        self.result = {'version': 1, 'names': self.n, 'shape': shape, 'stopRuleSeconds': STOP_RULE_SECONDS,
                       'boundSeconds': bound, 'events': {}}
        if (self.out / 'probe-result.json').is_file():   # a retire in a later process keeps the droplet ids it knew
            self.result = json.loads((self.out / 'probe-result.json').read_text())

    # -- records
    def save(self, name, value):
        target = self.out / name
        temp = target.with_suffix(target.suffix + '.partial')
        temp.write_text(json.dumps(value, indent=2) + '\n')
        temp.replace(target)

    def mark(self, key, value=None):
        self.result['events'].setdefault(key, value if value is not None else self.clock())
        self.save('probe-result.json', self.result)

    def kube_json(self, *args):
        raw = self.sh(self.k + list(args) + ['-o', 'json'])
        return json.loads(raw) if raw.strip() else None

    # -- provider
    def pools(self):
        return json.loads(self.sh(self.pool_cmd + ['list', self.cluster, '-o', 'json']))

    def own_pool(self):
        rows = [p for p in self.pools() if p['name'] == self.n['pool']]
        if len(rows) > 1:
            raise Refused('PROBE_POOL_AMBIGUOUS')
        if rows and not (self.n['owner'] in (rows[0].get('tags') or ()) and (rows[0].get('labels') or {}).get('lane') == self.n['owner']):
            raise Refused('PROBE_POOL_OWNERSHIP')
        return rows[0] if rows else None

    def rate(self):
        sizes = {s['slug']: s for s in json.loads(self.sh([DOCTL, 'compute', 'size', 'list', '-o', 'json']))}
        return sizes[self.shape]['price_hourly']

    # -- phases
    def preflight(self, cutoff):
        if self.own_pool() is not None:
            raise Refused('PROBE_POOL_EXISTS')
        rate = self.rate()
        plan = forecast(rate, self.bound)
        if plan['upperUsd'] > self.ceiling:
            raise Refused('PROBE_FORECAST_OVER_CEILING')
        hard = datetime.fromisoformat(cutoff)
        start = datetime.fromtimestamp(self.clock(), timezone.utc)
        if not start + timedelta(seconds=plan['seconds']) < hard <= start + timedelta(hours=2):
            raise Refused('PROBE_CUTOFF')
        self.result['forecast'] = plan
        self.save('probe-result.json', self.result)
        return hard

    def arm(self, hard):
        """A user timer runs `retire` at the cutoff whatever happens to this process (the paid launcher's pattern)."""
        when = hard.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        self.sh(['systemd-run', '--user', '--unit=' + self.n['unit'], '--on-calendar=' + when, '--timer-property=AccuracySec=1s',
                 '/usr/bin/python3', '-B', str(Path(__file__).resolve()), 'retire', '--out', str(self.out.resolve()),
                 '--context', self.context, '--cluster', self.cluster])
        self.mark('timerArmedAt')

    def create(self):
        with (self.out / 'pool.create-intent.json').open('x') as stream:
            json.dump({'pool': self.n['pool'], 'shape': self.shape, 'requestedUtc': iso(self.clock())}, stream)
        row, = json.loads(self.sh(self.pool_cmd + ['create', self.cluster, '--name', self.n['pool'], '--size', self.shape,
                                                   '--count', '1', '--tag', self.n['owner'], '--label', 'lane=' + self.n['owner'],
                                                   '--taint', self.n['taint'], '-o', 'json']))
        self.save('pool.json', row)
        self.mark('poolCreatedAt')

    def wait(self, check, seconds, code):
        end = self.clock() + seconds
        while self.clock() < end:
            value = check()
            if value:
                return value
            self.sleep(5)
        raise Refused(code)

    def probe_node(self):
        items = (self.kube_json('get', 'nodes', '-l', 'lane=' + self.n['owner']) or {'items': []})['items']
        ready = [n for n in items if any(c['type'] == 'Ready' and c['status'] == 'True' for c in n['status']['conditions'])]
        return ready[0] if len(items) == 1 and ready else None

    def deploy(self):
        self.sh(self.k + ['create', 'namespace', self.n['namespace']])
        self.sh(self.k + ['label', 'namespace', self.n['namespace'], 'lane=' + self.n['owner']])
        self.sh(self.k + ['apply', '-f', '-'], data=json.dumps(statefulset(self.n)))
        self.mark('statefulSetAppliedAt')

    def pod(self):
        items = (self.kube_json('-n', self.n['namespace'], 'get', 'pods', '-l', 'app=probe') or {'items': []})['items']
        return items[0] if items else None

    def droplet_of(self, node):
        prefix, number = node['spec']['providerID'].rsplit('://', 1)
        if prefix != 'digitalocean' or not number.isdigit():
            raise Refused('PROBE_PROVIDER_ID')
        droplet, = json.loads(self.sh([DOCTL, 'compute', 'droplet', 'get', number, '-o', 'json']))
        pool = self.own_pool()
        if droplet['name'] != node['metadata']['name'] or not pool or int(number) not in {int(x['droplet_id']) for x in pool.get('nodes') or () if x.get('droplet_id')}:
            raise Refused('PROBE_DROPLET_OWNERSHIP')
        return int(number)

    def delete_droplet(self, node):
        droplet = self.droplet_of(node)
        self.result['droplet'] = {'id': droplet, 'node': node['metadata']['name'], 'nodeUid': node['metadata']['uid']}
        self.save('droplet.delete-intent.json', dict(self.result['droplet'], requestedUtc=iso(self.clock())))
        self.mark('dropletDeleteRequestedAt')
        self.sh([DOCTL, 'compute', 'droplet', 'delete', str(droplet), '--force'])
        self.mark('dropletDeleteReturnedAt')

    def observe(self, node, pod):
        """Every POLL_SECONDS until the Pod is Ready again (a new uid) plus 30 s, or the bound."""
        name, old_uid = node['metadata']['name'], pod['metadata']['uid']
        t0 = self.result['events']['dropletDeleteRequestedAt']
        samples, replacements, last_pool = [], set(), 0
        while self.clock() - t0 < self.bound:
            now = self.clock()
            try:
                nodes = (self.kube_json('get', 'nodes') or {'items': []})['items']
                mine = next((n for n in nodes if n['metadata']['name'] == name), None)
                if mine is None:
                    self.mark('nodeDeletedAt', now)
                else:
                    ready = next((c for c in mine['status']['conditions'] if c['type'] == 'Ready'), {})
                    if ready.get('status') != 'True':
                        self.mark('nodeNotReadyAt', now)
                        self.mark('nodeNotReadyTransition', epoch(ready.get('lastTransitionTime')))
                current = self.pod()
                if current is None or current['metadata']['uid'] != old_uid:
                    self.mark('podDeletedAt', now)
                elif current['metadata'].get('deletionTimestamp'):
                    self.mark('podDeletionTimestamp', epoch(current['metadata']['deletionTimestamp']))
                if current is not None and current['metadata']['uid'] != old_uid:
                    self.mark('podRecreatedAt', now)
                    self.mark('podRecreatedCreationTimestamp', epoch(current['metadata'].get('creationTimestamp')))
                    conds = {c['type']: c for c in current['status'].get('conditions') or ()}
                    if (conds.get('PodScheduled') or {}).get('status') == 'True':
                        self.mark('podScheduledAt', now)
                        self.result['replacementNode'] = current['spec'].get('nodeName')
                    if (conds.get('Ready') or {}).get('status') == 'True':
                        self.mark('podReadyAt', now)
                        self.mark('podReadyTransition', epoch(conds['Ready'].get('lastTransitionTime')))
                samples.append([round(now - t0, 3), mine is not None, (current or {}).get('metadata', {}).get('uid') == old_uid])
                if now - last_pool >= 15:
                    last_pool = now
                    pool = self.own_pool()
                    for row in (pool or {}).get('nodes') or ():
                        if row.get('droplet_id') and int(row['droplet_id']) != self.result['droplet']['id']:
                            replacements.add(int(row['droplet_id']))
                            self.mark('poolReplacementSeenAt', now)
            except (subprocess.SubprocessError, ValueError, KeyError) as error:
                samples.append([round(now - t0, 3), 'error', type(error).__name__])
            ready_at = self.result['events'].get('podReadyAt')
            if ready_at is not None and now - ready_at >= 30:
                break
            self.sleep(POLL_SECONDS)
        self.result['replacementDroplets'] = sorted(replacements)
        self.result['samples'] = samples[-2000:]

    def verdict(self):
        e = self.result['events']
        t0 = e.get('dropletDeleteRequestedAt')
        rel = {k: round(v - t0, 3) for k, v in e.items() if t0 is not None and isinstance(v, (int, float)) and k.endswith('At')
               and v >= t0}
        self.result['secondsFromDeleteRequest'] = rel
        ready = rel.get('podReadyAt')
        if ready is None:
            self.result.update(timeline='NOT_RECREATED_WITHIN_BOUND' if t0 is not None else 'NOT_MEASURED',
                               stopRule='STOP_BEFORE_SPEND' if t0 is not None else 'UNMEASURED')
        else:
            self.result.update(timeline='MEASURED', removalSeconds=ready,
                               stopRule='STOP_BEFORE_SPEND' if ready > STOP_RULE_SECONDS else 'WITHIN_60_S')
        self.save('probe-result.json', self.result)

    def run(self, cutoff):
        hard = self.preflight(cutoff)
        self.arm(hard)
        try:
            self.create()
            node = self.wait(self.probe_node, READY_SECONDS, 'PROBE_NODE_NOT_READY')
            self.mark('nodeReadyAt')
            self.deploy()
            pod = self.wait(lambda: (lambda p: p if p and any(c['type'] == 'Ready' and c['status'] == 'True'
                                                               for c in p['status'].get('conditions') or ()) else None)(self.pod()),
                            READY_SECONDS, 'PROBE_POD_NOT_READY')
            if pod['spec'].get('nodeName') != node['metadata']['name']:
                raise Refused('PROBE_POD_NOT_ON_PROBE_NODE')
            self.result['pod'] = {'uid': pod['metadata']['uid'], 'node': pod['spec']['nodeName']}
            self.mark('podReadyBeforeAt')
            self.delete_droplet(node)
            self.observe(node, pod)
        except Exception as error:
            self.result['stopped'] = type(error).__name__ + ': ' + str(error)[:300]
            raise
        finally:
            self.verdict()
            self.retire()
        return self.result

    def retire(self):
        """Delete the namespace and the pool (ownership checked), then verify absence until the cutoff timer's own retire.
        Records the cost upper estimate."""
        close = {'utc': iso(self.clock()), 'steps': {}}
        for name, step in (('namespace', lambda: self.sh(self.k + ['delete', 'namespace', self.n['namespace'],
                                                                   '--ignore-not-found=true', '--wait=false'])),
                           ('pool', self.retire_pool)):
            try:
                step()
                close['steps'][name] = 'done'
            except Exception as error:
                close['steps'][name] = type(error).__name__ + ': ' + str(error)[:200]
        end = self.clock() + TEARDOWN_SECONDS
        while True:
            left = self.remaining()
            if not any(left.values()) or self.clock() >= end:
                break
            self.sleep(10)
        close.update(remaining=left, empty=not any(left.values()))
        try:
            started = json.loads((self.out / 'pool.create-intent.json').read_text())['requestedUtc']
            seconds = self.clock() - datetime.fromisoformat(started).timestamp()
            rate = (self.result.get('forecast') or {}).get('hourlyUsd') or self.rate()
            droplets = 1 + len(self.result.get('replacementDroplets') or ())
            close['costUpperEstimateUsd'] = round(droplets * rate * max(1.0, seconds / 3600), 4)
            close['costBasis'] = '%d droplet(s), each billed at least one hour' % droplets
        except (OSError, ValueError, KeyError):
            close['costUpperEstimateUsd'] = None
        self.save('probe-close.json', close)
        if close['empty']:
            try:
                self.sh(['systemctl', '--user', 'stop', self.n['unit'] + '.timer'])
            except Exception:
                pass
        return close

    def retire_pool(self):
        pool = self.own_pool()
        if pool is not None and (pool.get('status') or {}).get('state') != 'deleting':
            self.sh(self.pool_cmd + ['delete', self.cluster, pool['id'], '--force'])

    def remaining(self):
        pool = self.own_pool()
        droplets = json.loads(self.sh([DOCTL, 'compute', 'droplet', 'list', '-o', 'json']))
        known = {(self.result.get('droplet') or {}).get('id'), *(self.result.get('replacementDroplets') or ())} - {None}
        held = sorted(d['id'] for d in droplets if d['id'] in known or self.n['owner'] in (d.get('tags') or ()))
        ns = self.sh(self.k + ['get', 'namespace', self.n['namespace'], '--ignore-not-found=true', '-o', 'name']).strip()
        return {'pool': [pool['id']] if pool else [], 'droplets': held, 'namespace': [ns] if ns else []}


def shell(argv, data=None):
    return subprocess.run([str(a) for a in argv], input=data, text=True, capture_output=True, check=True, timeout=240).stdout


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('plan', 'run', 'retire'))
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cutoff')
    parser.add_argument('--context', default=CONTEXT)
    parser.add_argument('--cluster', default=CLUSTER)
    parser.add_argument('--shape', default=SHAPE)
    parser.add_argument('--bound', type=int, default=BOUND_SECONDS)
    parser.add_argument('--hourly-usd', type=float, help='plan only: the shape rate, read from doctl at run time')
    args = parser.parse_args(argv)
    os.umask(0o077)
    if args.action in ('plan', 'run') and not (args.out / 'probe-plan.json').exists():
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / 'probe-plan.json').write_text(json.dumps({'stamp': datetime.now(timezone.utc).strftime('%m%d%H%M')}) + '\n')
    if args.action == 'plan':
        n = names(args.out)
        print(json.dumps({'names': n, 'statefulSet': statefulset(n), 'stopRuleSeconds': STOP_RULE_SECONDS,
                          'forecast': forecast(args.hourly_usd, args.bound) if args.hourly_usd else 'rate read at run time'}, indent=1))
        return 0
    probe = Probe(args.out, shell, context=args.context, cluster=args.cluster, shape=args.shape, bound=args.bound)
    if args.action == 'retire':
        print(json.dumps(probe.retire()))
        return 0
    if not args.cutoff:
        parser.error('run requires --cutoff')
    result = probe.run(args.cutoff)
    print(json.dumps({k: result.get(k) for k in ('timeline', 'removalSeconds', 'stopRule', 'secondsFromDeleteRequest')}, indent=1))
    return 0 if result.get('stopRule') == 'WITHIN_60_S' else 1


if __name__ == '__main__':
    raise SystemExit(main())
