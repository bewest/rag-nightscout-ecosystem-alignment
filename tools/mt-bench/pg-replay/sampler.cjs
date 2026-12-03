'use strict';
// PostgreSQL observer for the PG-SCALE lab, as the superuser (one connection). Every 10 s: database, WAL, checkpointer,
// I/O, backends by login/state/wait event and ungranted locks. Every 30 s: every pg_stat_statements row (no top-N cut;
// pg_stat_statements.max 10000), text cut at 400 characters. JSON lines to <out>/pgstats.jsonl and statements.jsonl.
//   node sampler.cjs <config.json>     (same config as the driver: pg, adminPasswordFile, out; optional sampleSeconds)
const fs = require('node:fs');
const path = require('node:path');
const pg = require(require.resolve('pg', { paths: [process.env.PGREPLAY_APP || '/opt/app', process.cwd(), __dirname] }));

const config = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
fs.mkdirSync(config.out, { recursive: true });
const append = (name, obj) => fs.appendFileSync(path.join(config.out, name), JSON.stringify(obj) + '\n');
const every = (config.sampleSeconds || 10) * 1000;

const STATS = `SELECT json_build_object(
  'lsn', pg_wal_lsn_diff(pg_current_wal_lsn(), '0/0')::text,
  'db', (SELECT row_to_json(d) FROM (SELECT xact_commit, xact_rollback, blks_read, blks_hit, blk_read_time, blk_write_time,
          tup_returned, tup_fetched, tup_inserted, tup_updated, tup_deleted, temp_files, temp_bytes, deadlocks, numbackends
          FROM pg_stat_database WHERE datname = current_database()) d),
  'wal', (SELECT row_to_json(w) FROM (SELECT wal_records, wal_fpi, wal_bytes::text AS wal_bytes, wal_buffers_full, wal_write,
          wal_sync, wal_write_time, wal_sync_time FROM pg_stat_wal) w),
  'bgwriter', (SELECT row_to_json(b) FROM (SELECT checkpoints_timed, checkpoints_req, checkpoint_write_time, checkpoint_sync_time,
          buffers_checkpoint, buffers_clean, maxwritten_clean, buffers_backend, buffers_backend_fsync, buffers_alloc FROM pg_stat_bgwriter) b),
  'io', (SELECT json_agg(i) FROM (SELECT backend_type, object, context, reads, read_time, writes, write_time, extends, hits, evictions, fsyncs
          FROM pg_stat_io WHERE coalesce(reads,0)+coalesce(writes,0)+coalesce(hits,0)+coalesce(extends,0) > 0) i),
  'backends', (SELECT json_agg(a) FROM (SELECT usename, state, coalesce(wait_event_type || ':' || wait_event, '') AS wait, count(*) AS n
          FROM pg_stat_activity WHERE backend_type = 'client backend' GROUP BY 1, 2, 3) a),
  'locksWaiting', (SELECT json_agg(l) FROM (SELECT locktype, mode, count(*) AS n FROM pg_locks WHERE NOT granted GROUP BY 1, 2) l),
  'connections', (SELECT count(*) FROM pg_stat_activity WHERE backend_type = 'client backend'),
  'xactLongestSeconds', (SELECT coalesce(max(extract(epoch FROM now() - xact_start)), 0) FROM pg_stat_activity WHERE backend_type = 'client backend' AND xact_start IS NOT NULL)
) AS s`;
const STATEMENTS = `SELECT r.rolname AS role, s.queryid::text AS queryid, s.toplevel, s.calls, s.total_exec_time AS "execMs", s.rows,
  s.shared_blks_hit AS hit, s.shared_blks_read AS read, s.blk_read_time AS "readMs", s.temp_blks_written AS temp,
  s.wal_bytes::text AS "walBytes", s.wal_fpi AS "walFpi", left(regexp_replace(s.query, '(PASSWORD\\s+)''(?:[^'']|'''')*''', '\\1''?''', 'gi'), 400) AS query
  FROM pg_stat_statements s JOIN pg_roles r ON r.oid = s.userid WHERE s.dbid = (SELECT oid FROM pg_database WHERE datname = current_database())`;

async function main () {
  const client = new pg.Client({ ...config.pg, user: config.adminUser || 'postgres', password: fs.readFileSync(config.adminPasswordFile, 'utf8').trim(),
    application_name: 'pgreplay-sampler' });
  await client.connect();
  await client.query('CREATE EXTENSION IF NOT EXISTS pg_stat_statements');
  const info = (await client.query(`SELECT version(), current_setting('shared_buffers') AS shared_buffers, current_setting('max_connections') AS max_connections,
    current_setting('track_io_timing') AS track_io_timing, current_setting('wal_level') AS wal_level, current_setting('checkpoint_timeout') AS checkpoint_timeout,
    current_setting('max_wal_size') AS max_wal_size, current_setting('pg_stat_statements.max') AS pgss_max, pg_database_size(current_database())::text AS bytes`)).rows[0];
  append('pgstats.jsonl', { at: Date.now(), info });
  let n = 0;
  const loop = async () => {
    const at = Date.now();
    try {
      const s = (await client.query(STATS)).rows[0].s;
      append('pgstats.jsonl', { at, ...s });
      if (n++ % Math.max(1, Math.round(30000 / every)) === 0) append('statements.jsonl', { at, rows: (await client.query(STATEMENTS)).rows });
    } catch (e) { append('pgstats.jsonl', { at, error: String(e.code || e.message) }); }
    setTimeout(loop, Math.max(0, every - (Date.now() - at)));
  };
  loop();
  process.on('SIGTERM', () => process.exit(0));
}
main().catch(e => { console.error(e); process.exit(1); });
