"""Keep previous-container diagnostics and timing evidence for the standalone case."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
import time
from fleet import C, D, K, RUN, stamp

NS = C['namespacePrefix'] + RUN + '-ladder-a1'
seen_exits = set()
collector = D.parent / 'storage-tiering-review-20261124/index-trial/pgstats-with-identity.sh'


def append(name, value):
    with (D / name).open('a') as stream:
        print(json.dumps(value, separators=(',', ':')), file=stream)


def pods(namespace, *args):
    out = subprocess.check_output(K + ['-n', namespace, 'get', 'pods', *args, '-o', 'json'],
                                  stderr=subprocess.PIPE, timeout=25)
    return json.loads(out)['items']


def observe_exits(pod):
    meta = pod['metadata']
    for container in pod['status'].get('containerStatuses', []):
        count = container.get('restartCount', 0)
        previous = container.get('lastState', {}).get('terminated')
        latest = container.get('state', {}).get('terminated', {})
        if not (count or latest.get('exitCode', 0)):
            continue
        key = (meta['uid'], container['name'], count, bool(latest))
        if key in seen_exits:
            continue
        args = K + ['-n', NS, 'logs', meta['name'], '-c', container['name'], '--timestamps', '--limit-bytes=1048576']
        if previous and not latest:
            args.append('--previous')
        r = subprocess.run(args, capture_output=True, timeout=25)
        append('exits.jsonl', {'at': stamp(), 'pod': meta['name'], 'uid': meta['uid'],
            'container': container['name'], 'restartCount': count, 'lastTermination': previous, 'currentTermination': latest,
            'logsAvailable': r.returncode == 0})
        if not r.returncode:
            (D / ('exit-' + '-'.join(map(str, key)) + '.log')).write_bytes(r.stdout)
            seen_exits.add(key)


def clocks(sources):
    def bracket(item):
        name, (ns, pod, command) = item
        low, high = -math.inf, math.inf
        for _ in range(3):
            mono, start = time.monotonic(), time.time() * 1000
            value = int(subprocess.check_output(K + ['-n', ns, 'exec', pod] + command,
                                                stderr=subprocess.PIPE, timeout=12))
            end = time.time() * 1000
            assert abs(end - start - (time.monotonic() - mono) * 1000) < 5
            low, high = max(low, value - end), min(high, value + 1 - start)
        assert low <= high
        return name, {'pod': pod, 'lowerMs': low, 'upperMs': high}
    with ThreadPoolExecutor(max_workers=len(sources)) as threads:
        bounds = dict(threads.map(bracket, sources.items()))
    bound = math.ceil(max(v['upperMs'] for v in bounds.values()) - min(v['lowerMs'] for v in bounds.values()))
    append('clock-samples.jsonl', {'at': stamp(), 'worstPairBoundMs': bound, 'bounds': bounds})


def sample(last_clock_sample, ordinal):
    cp = pods('bench-control', '-l', 'job-name=campaign-' + RUN)
    roles = pods(NS)
    now = time.monotonic()
    sources = {}
    selected = []
    for pod in roles:
        meta, spec, status = pod['metadata'], pod['spec'], pod['status']
        name, node = meta['name'], spec.get('nodeName')
        observe_exits(pod)
        selected.append({'name': name, 'node': node, 'phase': status.get('phase'), 'uid': meta['uid'],
            'restarts': sum(c.get('restartCount', 0) for c in status.get('containerStatuses', ()))})
        if status.get('phase') != 'Running':
            continue
        if (meta.get('labels') or {}).get('app.kubernetes.io/component') == 'evaluator':   # set named per K (deploy A1)
            sources.setdefault('evaluator/' + node, (NS, name, ['--', 'node', '-p', 'Date.now()']))
        if name.startswith('k6-'):
            sources['writer'] = (NS, name, ['-c', 'artifact-exporter', '--', 'node', '-p', 'Date.now()'])
        if name == 'postgres-0':
            sources['database'] = (NS, name, ['-c', 'postgres', '--', 'psql', '-XAtq', '-U', 'postgres',
                '-d', 'nightscout_compose_test', '-c', 'SELECT floor(extract(epoch from clock_timestamp())*1000)::bigint'])
    append('pods.jsonl', {'at': stamp(), 'controllerCount': len(cp), 'pods': selected})
    if cp and cp[0]['status'].get('phase') == 'Running':
        viewer = cp[0]['metadata']['name']
        sources['viewer'] = ('bench-control', viewer, ['--', 'python3', '-c',
            'import time;print(time.time_ns() // 1000000)'])
        port_sample = """import json
from pathlib import Path
from collections import Counter
ports, states = set(), Counter()
for table in ('tcp', 'tcp6'):
    for row in (Path('/proc/net') / table).read_text().splitlines()[1:]:
        _, local, remote, state, *_ = row.split()
        if int(remote.split(':')[-1], 16) == 8080:
            ports.add(int(local.split(':')[-1], 16))
            states[state] += 1
print(json.dumps(dict(ports=len(ports), states=states, portRange=Path('/proc/sys/net/ipv4/ip_local_port_range').read_text().split())))"""
        response = subprocess.run(K + ['-n', 'bench-control', 'exec', viewer, '--', 'python3', '-c', port_sample],
                                  capture_output=True, timeout=20)
        if response.returncode == 0:
            append('viewer-ports.jsonl', dict(at=stamp(), **json.loads(response.stdout)))
    if 'database' in sources and ordinal % 8 == 0:
        subprocess.run(['/bin/bash', str(collector), C['context'], NS, str(D / 'pgstats.jsonl'), stamp()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
    if {'writer','database','viewer'} <= sources.keys() and len(sources) >= 4 and now - last_clock_sample >= 480:
        clocks(sources)
        return now
    return last_clock_sample


if __name__ == '__main__':
    last_clock = float('-inf')
    ordinal = 0
    deadline = datetime.fromisoformat(json.loads((D/'armed.json').read_bytes())['retireAt'])
    try:
        while datetime.now(timezone.utc) < deadline and not (D / 'observation-ended').exists():
            try:
                if ordinal % 4 == 0:
                    subprocess.run([sys.executable, '-B', str(D / 'close_resources.py'), 'observe'],
                                   timeout=60, check=True)
                last_clock = sample(last_clock, ordinal)
            except (OSError, ValueError, AssertionError, subprocess.SubprocessError) as err:
                append('observation-errors.jsonl', {'at': stamp(), 'error': type(err).__name__})
            ordinal += 1
            time.sleep(25)
    except KeyboardInterrupt:
        pass
