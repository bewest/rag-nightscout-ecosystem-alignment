"""Host memory sampler for a local kind run: one line every INTERVAL seconds into <case dir>/host-memory.log.

    python3 host_memory.py CASE_DIR [INTERVAL_SECONDS]      run in the background with the launcher; stop it when the run ends

Line: `<epoch seconds> <MemAvailable kB> <MemTotal kB> <pgmajfault counter>` (/proc/meminfo, /proc/vmstat). The cluster
Prometheus has no node-level memory series (cAdvisor sees containers only, no node-exporter), and a node that runs out of
memory shows nowhere else. k_signals.host_memory() reads the file; it is a reported signal, never a gate."""
import sys
import time
from pathlib import Path


def sample(meminfo='/proc/meminfo', vmstat='/proc/vmstat', clock=time.time):
    mem = dict(line.split(':', 1) for line in Path(meminfo).read_text().splitlines())
    vm = dict(line.split() for line in Path(vmstat).read_text().splitlines())
    return '%d %d %d %d' % (clock(), int(mem['MemAvailable'].split()[0]), int(mem['MemTotal'].split()[0]), int(vm['pgmajfault']))


if __name__ == '__main__':
    target = Path(sys.argv[1]) / 'host-memory.log'
    every = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
    while True:
        with target.open('a') as stream:
            stream.write(sample() + '\n')
        time.sleep(every)
