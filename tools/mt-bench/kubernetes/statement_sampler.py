"""pg_stat_statements snapshots while a load stage runs, for statement_window.py (a K receipt signal, never a gate).

The controller reads the cumulative view through the read-only SQL transport every EVERY seconds and appends one line per
read to <load>/statements.jsonl: {"at": midpoint epoch seconds, "info": {"stats_reset"}, "rows": [...]}. It is started
before the priming wait, so the first sample precedes the load window and statement_window can bracket it (a sampler started
after the load began leaves the window start unbracketed). The top ROWS statements by execution time are kept; a failed read
is a line with "error" and no rows.
"""
import json

import wal_lsn

FILE = 'statements.jsonl'
EVERY = 30.0
ROWS = 400
QUERY = ("SELECT json_build_object('stats_reset', (SELECT stats_reset::text FROM pg_stat_statements_info), 'rows', "
         "(SELECT coalesce(json_agg(r), '[]'::json) FROM (SELECT s.queryid::text AS \"queryid\", u.rolname AS \"role\", "
         "d.datname AS \"db\", s.toplevel AS \"toplevel\", s.calls AS \"calls\", s.shared_blks_hit AS \"hit\", "
         "s.shared_blks_read AS \"read\", s.total_exec_time AS \"execMs\", left(s.query, 160) AS \"query\" "
         "FROM pg_stat_statements s JOIN pg_roles u ON u.oid = s.userid LEFT JOIN pg_database d ON d.oid = s.dbid "
         "ORDER BY s.total_exec_time DESC LIMIT %d) r))::text;" % ROWS)


class Sampler(wal_lsn.Sampler):
    def __init__(self, read, out, every=EVERY, clock=wal_lsn.time.time):
        super().__init__(read, out, every, clock)
        self.path = wal_lsn.Path(out) / FILE

    def sample(self):
        before = self.clock()
        try:
            value = json.loads(self.read(QUERY).strip())
            row = {'info': {'stats_reset': value.get('stats_reset')}, 'rows': value['rows']}
        except Exception as error:   # a gap in the samples, never a stop
            row = {'error': type(error).__name__, 'rows': []}
        row['at'] = round((before + self.clock()) / 2, 3)
        with self.path.open('a') as stream:
            stream.write(json.dumps(row, sort_keys=True) + '\n')
