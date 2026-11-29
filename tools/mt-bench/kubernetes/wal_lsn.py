"""WAL written during a load stage, as an LSN difference (a K receipt signal, never a gate).

The lab metrics exporter (deploy lab-metrics.libsonnet, postgres_exporter v0.19.0 default collectors) exposes no
pg_stat_wal and no LSN; its pg_wal_size_bytes is the size of pg_wal, which recycling keeps flat. So the controller reads
pg_current_wal_lsn() through the read-only SQL transport every EVERY seconds while the load runs and appends one line per
read to <load>/wal-lsn.jsonl: {"at": controller epoch seconds (midpoint of the read), "lsn": "X/Y"}. A failed read is a
line with "error" and no lsn. `over` turns the samples inside a window into bytes and a rate.
"""
import json
import threading
import time
from pathlib import Path

QUERY = 'SELECT pg_current_wal_lsn()::text;'
EVERY = 10.0
FILE = 'wal-lsn.jsonl'


def lsn_bytes(text):
    high, low = text.strip().split('/')
    return (int(high, 16) << 32) | int(low, 16)


class Sampler:
    def __init__(self, read, out, every=EVERY, clock=time.time):
        self.read, self.path, self.every, self.clock = read, Path(out) / FILE, every, clock
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def sample(self):
        before = self.clock()
        try:
            row = {'lsn': self.read(QUERY).strip()}
            lsn_bytes(row['lsn'])
        except Exception as error:   # a gap in the samples, never a stop
            row = {'error': type(error).__name__}
        row['at'] = round((before + self.clock()) / 2, 3)
        with self.path.open('a') as stream:
            stream.write(json.dumps(row, sort_keys=True) + '\n')

    def loop(self):
        while True:
            self.sample()
            if self.stop_event.wait(self.every):
                return

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        if self.thread.is_alive():
            self.stop_event.set()
            self.thread.join(timeout=60)
            self.sample()


def over(path, start, end):
    """WAL bytes between the first and the last good sample inside [start, end] (epoch seconds)."""
    path = Path(path)
    if not path.is_file():
        return {'verdict': 'UNMEASURED', 'reason': 'no ' + FILE}
    rows = []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
            if 'lsn' in row and start <= row['at'] <= end:
                rows.append((row['at'], lsn_bytes(row['lsn'])))
        except (ValueError, KeyError, TypeError):
            continue
    if len(rows) < 2 or rows[-1][0] <= rows[0][0]:
        return {'verdict': 'UNMEASURED', 'reason': 'fewer than two LSN samples inside the window'}
    (first_at, first), (last_at, last) = rows[0], rows[-1]
    return {'verdict': 'OBSERVED', 'method': 'LSN difference: pg_current_wal_lsn() read by the controller every %g s' % EVERY,
            'bytes': last - first, 'seconds': round(last_at - first_at, 3),
            'bytesPerSecond': round((last - first) / (last_at - first_at), 1), 'samples': len(rows),
            'coverage': 'first to last sample inside the window; up to one sampling interval at each end is outside it'}
