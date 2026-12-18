#!/usr/bin/env python3
"""Post-drain memory lab (CONTROLLER-POSTDRAIN-MEMORY, 2026-12-18): the campaign controller's post-drain steps on
synthetic result files of 24 h soak size, under a memory cap.

The 2026-12-17/18 soak's controller (6 GiB cgroup, the template's driver + observer budget) was OOMKilled 17 min
after the drain while it processed the results: viewer-frames 1.67 GB, k6.log 945 MB. Measured on that packet, the
M3 join (latency_oracle.py) alone peaked at 11.6 GiB. This lab is the smallest test that can fail: run it inside a
cgroup at the old budget (or lower). A tree whose post-drain steps hold result files whole is killed; a tree whose
steps stream finishes.

    python3 postdrain_memory_lab.py generate DIR [--frames-bytes N] [--k6-bytes N]
    systemd-run --user --scope -p MemoryMax=6G -p MemorySwapMax=0 \\
        python3 postdrain_memory_lab.py run TREE DIR      # TREE: the tools/mt-bench directory under test

`run` executes, in one process as the controller's attach does: the offline M3 oracle (execute.offline_latency_oracle,
a child process), write_outcomes.score, readback_resolution, rolling_restart.segment_signals, the outcome gate
(assessor.judge), probe_latency.score and one progressive-upload sync of the load directory to a store that discards
what it receives. It prints each step's peak RSS (this process and its children) as one JSON line. The files are
synthetic (no user data); scores are not checked here, only that the steps finish. Exit 0 when every step finished.
"""
import argparse
import gzip
import json
import os
import random
import resource
import sys
import time
from pathlib import Path

RUN = 'lab-postdrain-load'
TENANTS = 3000
START_MS = 1_797_500_000_000


def tenant(i):
    return '30000%03x-3333-4333-8333-%012d' % (i % 4096, i)


def generate(out, frames_bytes, k6_bytes):
    load = Path(out) / 'packet' / 'load'
    load.mkdir(parents=True)
    rng = random.Random(1218)
    (load / 'runid').write_text(RUN)
    json.dump({'pins': {}, 'workload': {'logicalPollingClients': 2 * TENANTS}}, open(load.parent / 'run.json', 'w'))
    json.dump({'namespace': {'uid': 'lab'}, 'pins': {}, 'runId': RUN}, open(load / 'before.json', 'w'))
    json.dump({'viewerBindings': [{'tenant': tenant(i // 2), 'socket': i} for i in range(2 * TENANTS)],
               'window': {'startMs': START_MS}}, open(load / 'probe.json', 'w'))
    json.dump({'admissionsClosed': True, 'byTenant': {}}, open(load / 'probe-accounting.json', 'w'))
    (load / 'probe-writes.jsonl').write_text('')
    json.dump({'restartStartedAt': (START_MS + 80_000_000) / 1000, 'status': 'DONE'}, open(load / 'rolling-restart.json', 'w'))
    with gzip.open(load / 'k6-scheduling.csv.gz', 'wt') as trace:
        trace.write('metric_name,timestamp,metric_value,expected_response,status\nhttp_reqs,1797500001,1,true,200\n')
    # Writes: one accepted entry per line, unique per tenant; each seen by both of its tenant's viewer slots.
    writes = per_tenant = 0
    keys = [[] for _ in range(TENANTS)]
    frames_written = k6_written = 0
    pad = 'x' * 120
    with open(load / 'k6.log', 'w') as k6, open(load / 'viewer-frames.jsonl', 'w') as frames:
        while k6_written < k6_bytes or frames_written < frames_bytes:
            i = writes % TENANTS
            key = START_MS + (writes // TENANTS) * 1000 + i % 1000
            at = START_MS + writes * 27
            t = tenant(i)
            if k6_written < k6_bytes:
                msg = json.dumps({'event': 'm7-input-accepted', 'run': RUN, 'tenant': t, 'domain': 'entries', 'key': str(key),
                                  'documents': [[str(key), '']], 'acceptedAtMs': at, 'responseAtMs': at,
                                  'requestToAcceptanceMs': 20, 'shape': 'w_sgv'})
                line = 'time="2026-12-18T00:00:00Z" level=info msg=%s source=console\n' % json.dumps(msg)
                k6.write(line)
                k6_written += len(line)
                keys[i].append(key)
            for slot in (2 * i, 2 * i + 1):
                if frames_written >= frames_bytes:
                    break
                line = json.dumps({'event': 'viewer-frame', 'version': 2, 'run': RUN, 'tenant': t, 'socket': slot,
                                   'atMs': at + 300 + rng.randrange(900), 'delta': True,
                                   'keys': {'entries': [key], 'devicestatus': [], 'treatments': []}, 'pad': pad}) + '\n'
                frames.write(line)
                frames_written += len(line)
            writes += 1
    accepted = sum(len(k) for k in keys)
    json.dump({'metrics': {name: {'count': n} for name, n in dict(
        writes_ok=accepted, writes_uncertain=0, writes_refused=0, writes_ok_documents=accepted,
        writes_uncertain_documents=0).items()}}, open(load / 'k6-summary.json', 'w'))
    import hashlib
    def receipt(name):
        digest = hashlib.sha256((load / name).read_bytes()).hexdigest()
        json.dump({'run': RUN, 'pins': {}, 'namespaceUid': 'lab', 'sha256': digest}, open(load / (name + '.receipt.json'), 'w'))
    json.dump({'identity': 'lab-db', 'tenants': {tenant(i): ['1', '0'] for i in range(TENANTS)}}, open(load / 'write-baseline.json', 'w'))
    receipt('write-baseline.json')
    with open(load / 'write-readback.jsonl', 'w') as rows:
        for i in range(TENANTS):
            inputs = [['entries', RUN, [str(key), ''], n + 1] for n, key in enumerate(keys[i])]
            top = len(inputs) + 1
            rows.write(json.dumps({'identity': 'lab-db', 'tenant': tenant(i), 'inputs': inputs, 'outputTenant': tenant(i),
                                   'generation': 1, 'phase': 'active', 'clock': top, 'stateOK': True, 'outputAbsent': False,
                                   'outputOK': True, 'completed': top, 'observed': top, 'inputCheckpoint': top,
                                   'evaluated': top, 'revision': 1}) + '\n')
    receipt('write-readback.jsonl')
    json.dump({'rows': [{'tenant': tenant(i), 'accepted': len(keys[i]), 'stored': len(keys[i])} for i in range(TENANTS)]},
              open(load / 'oracle-findings.json', 'w'))
    print(json.dumps({'load': str(load), 'writes': accepted, 'k6Bytes': k6_written, 'framesBytes': frames_written}))


class DiscardingStore:
    """Receives uploads and keeps nothing: a streamed body is read in 1 MiB blocks, any other body is already bytes."""
    def put(self, key, body, content_type=None):
        if hasattr(body, 'reader'):
            stream = body.reader()
            while stream.read(1 << 20):
                pass
        else:
            bytes(body)


def peak_kib():
    return {'selfKiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'childrenKiB': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}


def run(tree, out):
    tree, load = Path(tree).resolve(), Path(out).resolve() / 'packet' / 'load'
    sys.path[:0] = [str(tree / 'kubernetes'), str(tree / 'm7-joined')]
    import execute
    import outcome_gate
    import packet_seal
    import probe_latency
    import rolling_restart
    import write_outcomes
    runid = (load / 'runid').read_text().strip()
    ids = [tenant(i) for i in range(TENANTS)]
    for name in ('m3-latency.json', 'm3-latency-rows.jsonl', 'latency-observation.json', 'write-outcomes.jsonl'):
        (load / name).unlink(missing_ok=True)
    steps = [
        ('offline_latency_oracle', lambda: execute.offline_latency_oracle(load, runid)),
        ('write_outcomes.score', lambda: write_outcomes.score(load, load / 'write-outcomes.jsonl')['verdict']),
        ('readback_resolution', lambda: write_outcomes.readback_resolution(load)),
        ('segment_signals', lambda: rolling_restart.segment_signals(load)),
        ('outcome_gate', lambda: outcome_gate.judge_kubernetes_load(load, ids)['verdict']),
        ('probe_latency.score', lambda: probe_latency.score(load, runid).get('verdict')),
        ('upload_sync', lambda: packet_seal.Uploader(DiscardingStore(), 'lab').sync(load)),
    ]
    for name, step in steps:
        began = time.time()
        value = step()
        print(json.dumps({'step': name, 'seconds': round(time.time() - began, 1), **peak_kib(),
                          'value': value if isinstance(value, (str, int, type(None))) else type(value).__name__}), flush=True)
    m3 = json.loads((load / 'm3-latency.json').read_text())
    print(json.dumps({'finished': True, 'm3': m3.get('verdict') or m3.get('overall', {}).get('matched')}), flush=True)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    g = sub.add_parser('generate')
    g.add_argument('dir')
    g.add_argument('--frames-bytes', type=float, default=2.1e9)
    g.add_argument('--k6-bytes', type=float, default=1.1e9)
    r = sub.add_parser('run')
    r.add_argument('tree')
    r.add_argument('dir')
    a = p.parse_args(argv)
    if a.command == 'generate':
        generate(a.dir, a.frames_bytes, a.k6_bytes)
        return 0
    return run(a.tree, a.dir)


if __name__ == '__main__':
    raise SystemExit(main())
