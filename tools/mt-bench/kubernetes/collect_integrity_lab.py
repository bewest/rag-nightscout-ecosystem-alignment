#!/usr/bin/env python3
"""Collect-path integrity lab (COLLECT-PATH-INTEGRITY, 2026-12-18): the workstation collect of one sealed attempt of
24 h soak size from the transient SeaweedFS store, through a slow link.

The 2026-12-17/18 soak's collected `k6.log` (945 MB) and `viewer-frames.jsonl` (1.67 GB) had the sealed lengths but not
the sealed sha256 (PACKET_FILE_ALTERED): each held the store's error text `read chunk: context canceled\\n` at a 64 KiB
boundary, followed by 32 KiB of the right bytes, and lost 29 bytes after those. The store (SeaweedFS 3.97, `weed
server`) cuts a GET body that streams longer than about its filer's idle timeout and writes its error text into the
body it already started; the collect continued the cut body with `Range: bytes=<received>-`, so the error text stayed
and as many real bytes were skipped. This lab is the smallest test that can fail: a store like the soak's (on kind,
reached through `kubectl port-forward`), an object of soak size, and a link slow enough that one GET takes longer than
the store's timeout (the soak's forward to a remote cluster was; a local forward is not, so `--rate` paces it).

    kubectl -n NS port-forward svc/s3 PORT:8333 &
    export NS_EVIDENCE_ENDPOINT=http://127.0.0.1:PORT NS_EVIDENCE_BUCKET=lab NS_EVIDENCE_ACCESS_KEY=.. NS_EVIDENCE_SECRET_KEY=..
    python3 collect_integrity_lab.py seed TREE DIR [--bytes N]   # synthetic file, uploaded and sealed as one attempt
    python3 collect_integrity_lab.py probe TREE [--rate MBps]     # one plain GET: where the store cut it, what it wrote
    python3 collect_integrity_lab.py collect TREE OUT [--rate MBps]   # `campaign.py collect` of the attempt

TREE is the tools/mt-bench directory under test. `collect` prints one JSON line and exits 0 only when the collected file
is byte-identical to the sealed one (seal-check verified). `collect` deletes what it verified, as the real one does:
`seed` again before the next run. Synthetic data only.
"""
import argparse
import hashlib
import json
import os
import socket
import sys
import threading
import time
import urllib.parse
from pathlib import Path

CAMPAIGN, CASE, REL = 'lab', 'soak', 'runtime/packet/load/k6.log'
MARK = b'read chunk:'


def modules(tree):
    sys.path.insert(0, str(Path(tree) / 'kubernetes'))
    import campaign
    import evidence_store
    import packet_seal
    return campaign, evidence_store, packet_seal


def generate(path, size):
    line = 'time="2026-12-18T09:19:29Z" level=info msg="{\\"event\\":\\"lab-line\\",\\"n\\":%012d,\\"pad\\":\\"%s\\"}" source=console\n'
    with open(path, 'wb', buffering=1 << 22) as out:
        n = written = 0
        while written < size:
            row = (line % (n, 'x' * (n % 97))).encode()
            out.write(row)
            written += len(row)
            n += 1


def seed(a):
    campaign, evidence_store, packet_seal = modules(a.tree)
    store = evidence_store.Store.from_env()
    if not store.bucket_exists():
        store.create_bucket()
    path = Path(a.dir) / 'k6.log'
    if not path.exists() or path.stat().st_size < a.bytes:
        generate(path, a.bytes)
    pfx = campaign.attempt_prefix(CAMPAIGN, CASE, 1)
    with open(path, 'rb') as fh:
        body = packet_seal.file_body(fh)
        store.put(pfx + packet_seal.FILES + REL, body)
    seal = {'version': 1, 'sealedAt': time.time(), 'status': 'interrupted', 'sealedFrom': 'store',
            'files': {REL: {'sha256': body.sha256, 'bytes': body.size}}}
    store.put(pfx + packet_seal.SEAL, json.dumps(seal).encode(), 'application/json')
    store.put(campaign.case_prefix(CAMPAIGN, CASE) + 'status.json',
              json.dumps({'state': 'UNMEASURED', 'attempts': [{'attempt': 1}]}).encode(), 'application/json')
    print(json.dumps({'seeded': REL, 'bytes': body.size, 'sha256': body.sha256}))


class Paced:
    """A TCP relay to the forward that sends at most `rate` bytes/s towards the client: the slow link."""
    def __init__(self, target, rate):
        self.target, self.rate = target, rate
        self.server = socket.create_server(('127.0.0.1', 0))
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            client, _ = self.server.accept()
            upstream = socket.create_connection(self.target)
            threading.Thread(target=self.pipe, args=(client, upstream, 0), daemon=True).start()
            threading.Thread(target=self.pipe, args=(upstream, client, self.rate), daemon=True).start()

    @staticmethod
    def pipe(src, dst, rate):
        start, sent = time.monotonic(), 0
        try:
            while data := src.recv(1 << 16):
                dst.sendall(data)
                sent += len(data)
                if rate:
                    ahead = sent / rate - (time.monotonic() - start)
                    if ahead > 0:
                        time.sleep(ahead)
        except OSError:
            pass
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def paced_env(rate):
    parsed = urllib.parse.urlsplit(os.environ['NS_EVIDENCE_ENDPOINT'])
    relay = Paced((parsed.hostname, parsed.port), int(rate * 1e6))
    os.environ['NS_EVIDENCE_ENDPOINT'] = '%s://127.0.0.1:%d' % (parsed.scheme, relay.port)


def probe(a):
    """One plain GET, read in blocks: when and where the body ended, against its Content-Length, and where the store's
    error text sits in what arrived."""
    import http.client
    campaign, evidence_store, packet_seal = modules(a.tree)
    paced_env(a.rate)
    store = evidence_store.Store.from_env()
    key = campaign.attempt_prefix(CAMPAIGN, CASE, 1) + packet_seal.FILES + REL
    got, marks, tail, answer = 0, [], b'', {}
    started = time.monotonic()

    def sink(chunk):
        nonlocal got, tail
        window = tail + chunk
        at = window.find(MARK)
        while at >= 0:
            marks.append({'offset': got - len(tail) + at, 'text': window[at:at + 40].split(b'\n')[0].decode(errors='replace')})
            at = window.find(MARK, at + 1)
        got += len(chunk)
        tail = chunk[-len(MARK):]
    cut = None
    try:
        store._request('GET', key, None, b'', None, False, answer, sink=sink)
    except http.client.IncompleteRead as error:
        cut = error.expected
    print(json.dumps({'contentLength': int(answer.get('content-length', 0)), 'received': got, 'missing': cut,
                      'seconds': round(time.monotonic() - started, 1), 'rateMBps': a.rate, 'storeErrorText': marks}))


def collect(a):
    campaign, evidence_store, packet_seal = modules(a.tree)
    paced_env(a.rate)
    store = evidence_store.Store.from_env()
    store.read_tries = campaign.COLLECT_READ_TRIES
    asked = []
    opener = store.opener

    def counting(req, timeout=None):
        asked.append(req.get_header('Range'))
        return opener(req, timeout=timeout)
    store.opener = counting
    started = time.monotonic()
    error = None
    try:
        report = campaign.collect(store, CAMPAIGN, a.out, CASE)
    except Exception as exc:   # a typed refusal is a result here, not a crash
        report, error = None, repr(exc)
    check_path = Path(a.out) / CASE / 'attempt-1.seal-check.json'
    check = json.loads(check_path.read_text()) if check_path.exists() else None
    path = Path(a.out) / CASE / 'attempt-1' / 'files' / REL
    marks = []
    if path.exists():
        with open(path, 'rb') as fh:
            data, base = fh.read(1 << 24), 0
            while data:
                at = data.find(MARK)
                while at >= 0:
                    marks.append(base + at)
                    at = data.find(MARK, at + 1)
                base += len(data) - len(MARK)
                fh.seek(base)
                data = fh.read(1 << 24)
                if len(data) <= len(MARK):
                    break
    ok = bool(check and check.get('verified'))
    print(json.dumps({'verified': ok, 'sealCheck': check, 'error': error, 'requests': len(asked),
                      'ranges': [r for r in asked if r], 'storeErrorTextAt': sorted(set(marks)),
                      'seconds': round(time.monotonic() - started, 1), 'rateMBps': a.rate,
                      'report': {k: report[k] for k in ('collected', 'failures', 'sealMismatch', 'retried') if report and k in report}}))
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('seed')
    s.add_argument('tree')
    s.add_argument('dir')
    s.add_argument('--bytes', type=int, default=1_100_000_000)
    for name in ('probe', 'collect'):
        s = sub.add_parser(name)
        s.add_argument('tree')
        if name == 'collect':
            s.add_argument('out')
        s.add_argument('--rate', type=float, default=12.0, help='MB/s towards the workstation (0 = unpaced)')
    a = p.parse_args(argv)
    return {'seed': seed, 'probe': probe, 'collect': collect}[a.cmd](a) or 0


if __name__ == '__main__':
    sys.exit(main())
