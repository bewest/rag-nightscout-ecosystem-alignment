"""Warm a PostgreSQL volume created from a snapshot before load (C5(6): "capacity load starts after ... a warm volume").

A block volume restored from a provider snapshot can be slow on first read of each block; one sequential read of every
file under the data directory, inside the PostgreSQL container, touches each allocated block once. The time and bytes are
a reported signal (T4), never a gate. `run(args, seconds)` executes in the PostgreSQL container and returns stdout."""
import time

READ_ALL = 'find "$PGDATA" -type f -print0 | xargs -0 cat | wc -c'


def warm(run, seconds, clock=time.monotonic):
    began = clock()
    try:
        raw = run(['sh', '-c', READ_ALL], seconds)
        read = int((raw.decode() if isinstance(raw, bytes) else raw).strip().splitlines()[-1])
    except Exception as error:  # noqa: BLE001 - a signal: the run continues on a cold volume and says so
        return {'version': 1, 'status': 'UNMEASURED', 'reason': type(error).__name__, 'seconds': round(clock() - began, 3),
                'method': READ_ALL}
    elapsed = round(clock() - began, 3)
    return {'version': 1, 'status': 'MEASURED', 'seconds': elapsed, 'bytes': read,
            'bytesPerSecond': round(read / elapsed, 1) if elapsed > 0 else None, 'method': READ_ALL}
