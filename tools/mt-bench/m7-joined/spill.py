"""A scratch SQLite file for the post-drain joins, so their memory does not grow with the load's length.

The joins (latency_oracle.main, write_outcomes.score, assessor.assess) used to hold every write, stored row and frame
of the run in Python containers. A 24 h soak held 11.6 GiB in the M3 join alone and the campaign controller (6 GiB
cgroup) was OOMKilled after the drain (CONTROLLER-POSTDRAIN-MEMORY, 2026-12-18). The rows now go to a temporary
SQLite file outside the case directory (the progressive upload never sees it) and are read back by index.

Columns are declared without a type, so SQLite keeps each value's own type: an integer key never equals its text
form, and 5 equals 5.0, as in a Python dict. Values that are not plain scalars travel as JSON text.
"""
import contextlib
import math
import shutil
import sqlite3
import tempfile
from pathlib import Path

# Pages the scratch file may cache in memory (negative: KiB). The joins read by index; a larger cache only saves I/O.
CACHE_KIB = 64 * 1024


@contextlib.contextmanager
def scratch(prefix='spill-'):
    """A connection to a new SQLite file in a private temporary directory, removed on exit."""
    directory = tempfile.mkdtemp(prefix=prefix)
    conn = sqlite3.connect(str(Path(directory) / 'join.sqlite'), isolation_level=None)
    try:
        for pragma in ('journal_mode=OFF', 'synchronous=OFF', 'temp_store=FILE', 'cache_size=-%d' % CACHE_KIB):
            conn.execute('PRAGMA ' + pragma)
        conn.execute('BEGIN')
        yield conn
    finally:
        conn.close()
        shutil.rmtree(directory, ignore_errors=True)


def pct_index(n, p):
    """latency_oracle.pct's index into the sorted values: ceil(p/100 n) - 1, clamped."""
    return min(n - 1, max(0, math.ceil(p / 100 * n) - 1))


def nth(conn, table, column, index, where='', params=()):
    """The index-th smallest value of `column` (0-based), as sorted(values)[index]."""
    row = conn.execute('SELECT %s FROM %s %s ORDER BY %s LIMIT 1 OFFSET ?' % (column, table, where, column),
                       (*params, index)).fetchone()
    return row[0]
