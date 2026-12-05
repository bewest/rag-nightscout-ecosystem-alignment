'use strict';
// Restore one built fixture directory into a commissioned, empty capacity database with plain PostgreSQL COPY.
//   1. sha256sum -c SHA256SUMS; the MANIFEST binds the generator spec, roster, layout and catalogue ledgers.
//   2. The target's catalogue ledgers and heap columns must equal the manifest's; its active roster must be the manifest's.
//   3. Secondary indexes are dropped, the lean key and label tables and every domain file are copied with
//      `zstd -dc | node shift.cjs | psql \copy` (streams files at a time), indexes rebuilt, indexed witnesses checked.
//   4. Tenant clocks and evaluator pending marks advance; serving-role witness.
// Device status is sealed at restore (C5(5), clarified 2026-11-30). Staged (the default): each file is copied into an
// unlogged staging table that takes resend_order from the heap's own sequence; rows on or after the product's hot
// horizon go to the heap, and every earlier tenant-day is encoded by the product's `encode()` from PostgreSQL's jsonb
// text, as the seal job's foldDay does, straight into devicestatus_days (no hot row written and deleted).
// FIXTURE_SEAL=product loads every row hot and runs the product's seal job instead: the sealer qualification
// (qualify-sealer.sh) restores both ways and compares them.
// Inputs (Kubernetes Job paths by default): FIXTURE_REQUEST, FIXTURE_DIR, FIXTURE_PG_HOST, FIXTURE_ADMIN_PASSWORD_FILE,
// FIXTURE_SERVING_URL_FILE. The receipt is the last stdout line.
const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const { pipeline } = require('node:stream/promises');
const { Transform } = require('node:stream');
const { StringDecoder } = require('node:string_decoder');
const { to: copyTo, from: copyFrom } = require('pg-copy-streams');
const c = require('./common.cjs');
const dayOf = require('./day.cjs');

const { Client } = c.app('node_modules/pg');
const env = process.env;
const DIR = env.FIXTURE_DIR || '/fixture';
const UUID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const canonical = value => JSON.stringify(value, Object.keys(value).sort());
const SEAL = env.FIXTURE_SEAL || 'staged';
const STAGE = 'fixture_stage';

function run (command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: ['ignore', 'pipe', 'pipe'], ...options });
    let out = '', err = '';
    child.stdout.on('data', chunk => { out += chunk; });
    child.stderr.on('data', chunk => { err += chunk; });
    child.on('error', reject);
    child.on('close', code => resolve({ code, out, err }));
  });
}

function input () {
  const cfg = JSON.parse(fs.readFileSync(env.FIXTURE_REQUEST || '/run/fixture/request.json', 'utf8'));
  c.requireThat((env.FIXTURE_NAMESPACE === undefined || env.FIXTURE_NAMESPACE === cfg.namespace) &&
    /^[a-z][a-z0-9_]{0,23}$/.test(cfg.prefix), 'BINDING');
  c.requireThat(Array.isArray(cfg.roster) && cfg.roster.length >= 2 && cfg.roster.every(id => UUID.test(id)) &&
    new Set(cfg.roster).size === cfg.roster.length, 'ROSTER');
  const streams = cfg.streams ?? 1;
  c.requireThat(Number.isSafeInteger(streams) && streams >= 1 && streams <= 64, 'STREAMS');
  return { ...cfg, streams };
}

async function verifyFiles (cfg) {
  // The checksum list covers every file and the manifest; nothing is read before it passes.
  const sums = await run('sha256sum', ['-c', 'SHA256SUMS'], { cwd: DIR });
  c.requireThat(sums.code === 0, 'CHECKSUM');
  const bytes = fs.readFileSync(path.join(DIR, 'MANIFEST.json'));
  const manifestSha256 = createHash('sha256').update(bytes).digest('hex');
  c.requireThat(!cfg.manifestSha256 || cfg.manifestSha256 === manifestSha256, 'MANIFEST_BINDING');
  const listed = fs.readFileSync(path.join(DIR, 'SHA256SUMS'), 'utf8').trim().split('\n').map(line => line.slice(66));
  const manifest = JSON.parse(bytes);
  c.requireThat(manifest.version === 1 && manifest.files.every(f => listed.includes(f.name)) &&
    listed.length === manifest.files.length + 1 && listed.includes('MANIFEST.json'), 'MANIFEST_FILES');
  // The campaign's generator spec without its anchor, its roster and its layout are the fixture key.
  const spec = { ...cfg.spec };
  delete spec.anchorUnixMs;
  c.requireThat(canonical(spec) === canonical(manifest.key.generator), 'SPEC');
  c.requireThat(manifest.key.tenants === cfg.roster.length && manifest.tenants.every((t, i) => t.id === cfg.roster[i]), 'ROSTER_MISMATCH');
  c.requireThat(manifest.key.layout.prefix === cfg.prefix && manifest.key.layout.storageKeysNamespace === (cfg.storageKeysNamespace ?? null) &&
    manifest.key.uuidHandling === (cfg.uuidHandling ?? true), 'LAYOUT_KEY');
  return { manifest, manifestSha256 };
}

async function secondaryIndexes (db, heap) {
  return (await db.query(`SELECT indexrelid::regclass::text AS name, pg_get_indexdef(indexrelid) AS ddl
    FROM pg_index WHERE indrelid=$1::regclass AND indisvalid AND indisready AND NOT indisprimary
      AND NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conindid=indexrelid)
      AND NOT indisreplident AND NOT indisclustered ORDER BY indexrelid`, [heap])).rows;
}

// psql \copy from a decompressed, clock-moved stream. Returns the file's seconds; the server's COPY count must match.
async function copyFile (file, heap, columns, shift, pg) {
  const filter = shift ? ' | node ' + path.join(__dirname, 'shift.cjs') + ' "$2"' : '';
  const sql = '\\copy ' + heap + ' (' + columns.map(c.name).join(',') + ') FROM STDIN WITH (FORMAT csv)';
  const script = 'set -o pipefail; zstd -dcq "$1"' + filter + ' | psql -X -v ON_ERROR_STOP=1 -c "$3"';
  const began = performance.now();
  const result = await run('sh', ['-c', script, 'copy', path.join(DIR, file.name), JSON.stringify(shift || {}), sql],
    { env: { ...env, PGHOST: pg.host, PGPORT: pg.port || '5432', PGUSER: 'postgres', PGPASSWORD: pg.password, PGDATABASE: pg.database,
      PGAPPNAME: 'nightscout-fixture-restore' } });
  const m = /^COPY ([0-9]+)$/m.exec(result.out);
  if (result.code !== 0 || !m) {
    const code = /FIXTURE_FILES_[A-Z_]+/.exec(result.err)?.[0];
    throw new Error(code || 'FIXTURE_FILES_COPY_' + (file.domain || file.table).toUpperCase());
  }
  c.requireThat(Number(m[1]) === file.rows, 'COPY_COUNT');
  return (performance.now() - began) / 1000;
}

async function pool (items, width, work) {
  const queue = [...items];
  const results = [];
  let failure;
  await Promise.all(Array.from({ length: Math.min(width, queue.length) }, async () => {
    while (queue.length && !failure) {
      const item = queue.shift();
      try {
        results.push([item, await work(item)]);
      } catch (error) {
        failure ??= error;
      }
    }
  }));
  if (failure) throw failure;
  return results;
}

function expected (manifest, domain, shiftMs) {
  const move = value => value === null ? null : typeof value === 'number' ? value + shiftMs : new Date(Date.parse(value) + shiftMs).toISOString();
  return new Map(manifest.tenants.map(t => {
    const d = t.domains[domain];
    return [t.id, d ? { count: d.count, first: move(d.first), last: move(d.last), role: t.role, kind: t.kind, content: d.content }
      : { count: 0, first: null, last: null, role: 'unseeded' }];
  }));
}

// SEALED (staged seal): per tenant id, the count and first and last time of its members encoded outside the heap.
async function witness (db, domain, selection, byTenant, roster, storageKeysNamespace, sealed = new Map()) {
  const key = selection.timeKey;
  const scoped = selection.tenantColumn + '=' + (selection.lean ? 'k.tenant_key' : 'b.id');
  const edge = order => `(SELECT ${key}::text FROM ${selection.heap}
    WHERE ${scoped} AND ${key} IS NOT NULL ORDER BY ${key} ${order} LIMIT 1)`;
  const rosterBinding = selection.lean ? ' LEFT JOIN ' + c.relation(storageKeysNamespace, 'storage_tenant_keys') + ' k ON k.tenant_id=b.id' : '';
  const query = `SELECT b.id,d.n${key ? ', ' + edge('ASC') + ' AS first, ' + edge('DESC') + ' AS last' : ''}
    FROM unnest($1::uuid[]) WITH ORDINALITY AS b(id,ord)${rosterBinding} CROSS JOIN LATERAL
      (SELECT count(*)::int AS n FROM ${selection.heap} WHERE ${scoped}) d ORDER BY b.ord`;
  const result = await db.query(query, [roster]);
  const measured = [];
  const cast = key === '"date"' || key === 'created_ms' ? val => val === null ? null : Number(val) : val => val;
  for (const row of result.rows) {
    const want = byTenant.get(row.id);
    const s = sealed.get(row.id);
    if (s) Object.assign(row, { n: row.n + s.count, first: row.first === null || s.first < row.first ? s.first : row.first,
      last: row.last === null || s.last > row.last ? s.last : row.last });
    c.requireThat(row.n === want.count && (!key || (cast(row.first) === want.first && cast(row.last) === want.last)),
      'WITNESS_' + domain.toUpperCase());
    measured.push({ count: row.n, first: want.first, last: want.last, role: want.role, kind: want.kind });
  }
  const plan = (await db.query('EXPLAIN (FORMAT JSON) ' + query, [roster])).rows[0]['QUERY PLAN'][0].Plan;
  const indexes = node => [...(node['Index Name'] ? [node['Index Name']] : []), ...(node.Plans || []).flatMap(indexes)];
  const used = [...new Set(indexes(plan))];
  c.requireThat(used.length > 0 && (!selection.lean || used.some(index => index.startsWith(domain + '_'))), 'INDEX_WITNESS_' + domain.toUpperCase());
  return { sha256: c.digest(measured), contentSha256: c.digest(roster.map(id => byTenant.get(id)?.content ?? null)),
    indexes: used, witnesses: measured.length,
    deep: measured.flatMap((row, ordinal) => row.role === 'deep' ? [{ ordinal, ...row }] : []) };
}

// The witness tenants: the first two in roster order that the fixture gives entries (in a whole fixture, the first two
// of the roster; in a one-slice rehearsal, the first two of that slice).
function witnessTenants (manifest, roster) {
  const populated = new Set(manifest.tenants.filter(t => t.seeded && (t.domains?.entries?.count ?? 0) > 0).map(t => t.id));
  return roster.filter(id => populated.has(id)).slice(0, 2);
}

// COPY text format: a backslash escapes the next character.
const ESCAPED = { b: '\b', f: '\f', n: '\n', r: '\r', t: '\t', v: '\v' };
const unescapeText = text => text.includes('\\') ? text.replace(/\\(.)/g, (_, ch) => ESCAPED[ch] ?? ch) : text;

// The staged seal's devicestatus_days row from the product's encode() output, as COPY csv text in SEALED_COLUMNS order.
// devices (0104_devicestatus_days_devices) is what a device eq/$in prunes on; a NULL day is read, never pruned.
const SEALED_COLUMNS = ['tenant', 'day', 'body', 'ids', 'identifiers', 'devices', 'max_srv_modified', 'min_srv_modified', 'count'];
const sealedRow = (tenant, day, s) => c.csv([tenant, day, c.csvValue(s.body), c.csvValue(s.ids, 'bytea[]'),
  c.csvValue(s.identifiers, 'text[]'), c.csvValue(s.devices, 'text[]'), s.maxSrvModified, s.minSrvModified, s.count]);

// One staging table's tenant-days before the horizon, in (tenant, day) order, encoded and copied into devicestatus_days.
// The order comes from a narrow (tenant, day) index scan, not a sort of the whole rows: at 3k those sorts spilled 56.9 GB
// of temp files (R6-PGSIZE). The heap is close to file order, which is tenant then created_at, so the scan is almost
// sequential; it is not exact (PostgreSQL 16 fills earlier free space during COPY), so the ORDER BY stays.
async function encodeStage (stage, days, pg, horizon, tally) {
  const { encode } = c.app('lib/storage/devicestatus-days');
  const source = new Client({ ...pg, port: Number(pg.port), user: 'postgres', application_name: 'nightscout-fixture-restore' });
  const sink = new Client({ ...pg, port: Number(pg.port), user: 'postgres', application_name: 'nightscout-fixture-restore' });
  await source.connect(); await sink.connect();
  try {
    await source.query('CREATE INDEX ON ' + stage + ' (tenant, day)');
    await source.query('SET enable_sort=off');
    const utf8 = new StringDecoder('utf8');
    let rest = '', group = null;
    const close = push => {
      if (!group) return;
      const s = encode(group.members);
      c.requireThat(new Set(s.ids.map(id => id.toString('hex'))).size === s.count, 'DEVICESTATUS_SEAL_DUPLICATE_MEMBER');
      push(sealedRow(Number(group.tenant), group.day, s));
      const t = tally.get(group.tenant) ?? { count: 0, days: 0, first: group.first, last: group.last };
      tally.set(group.tenant, { count: t.count + s.count, days: t.days + 1,
        first: group.first < t.first ? group.first : t.first, last: group.last > t.last ? group.last : t.last });
      group = null;
    };
    const line = (text, push) => {
      const [tenant, day, order, createdAt, doc] = text.split('\t');
      // The product's devicestatus_day_of, mirrored (day.cjs): the day of every sealed member is its created_at's.
      c.requireThat(dayOf(unescapeText(createdAt)) === day, 'DEVICESTATUS_DAY');
      if (group && (group.tenant !== tenant || group.day !== day)) close(push);
      group ??= { tenant, day, members: [], first: createdAt, last: createdAt };
      group.members.push({ text: unescapeText(doc), resend_order: order });
      if (createdAt < group.first) group.first = createdAt;
      if (createdAt > group.last) group.last = createdAt;
    };
    const rows = new Transform({
      transform (chunk, _, done) {
        try {
          const lines = (rest + utf8.write(chunk)).split('\n');
          rest = lines.pop();
          for (const text of lines) line(text, row => this.push(row));
          done();
        } catch (error) { done(error); }
      },
      flush (done) {
        try { if (rest) line(rest, row => this.push(row)); close(row => this.push(row)); done(); } catch (error) { done(error); }
      }
    });
    await pipeline(source.query(copyTo(`COPY (SELECT tenant, day, resend_order, doc->>'created_at', doc::text FROM ${stage}
      WHERE day < '${horizon}' ORDER BY tenant, day) TO STDOUT`)), rows,
    sink.query(copyFrom(`COPY ${days} (${SEALED_COLUMNS.join(',')}) FROM STDIN WITH (FORMAT csv)`)));
  } finally {
    await source.end(); await sink.end();
  }
}

// The staged seal after the copy: hot rows into the heap, sealed days encoded, the seal locks the job would leave, staging
// dropped. Returns the sealed members per tenant id for the witness.
async function stageSeal (db, pick, stages, keys, pg, streams) {
  const horizon = new Date(Date.now() - c.app('lib/storage/devicestatus-sealing').HOT_MS).toISOString().slice(0, 10);
  let hot = 0;
  for (const stage of stages) {
    hot += (await db.query(`INSERT INTO ${pick.heap} (tenant,doc,day,resend_order) SELECT tenant,doc,day,resend_order
      FROM ${stage} WHERE day >= $1::date`, [horizon])).rowCount;
  }
  const tally = new Map();
  await pool(stages, streams, stage => encodeStage(stage, c.relation(pick.namespace, 'devicestatus_days'), pg, horizon, tally));
  const ids = new Map((await db.query('SELECT tenant_key::text AS key, tenant_id::text AS id FROM ' + keys +
    ' WHERE tenant_key = ANY($1::int[])', [[...tally.keys()]])).rows.map(row => [row.key, row.id]));
  await db.query('INSERT INTO ' + c.relation(pick.namespace, 'tenant_seal_lock') + ' (tenant_id) SELECT unnest($1::uuid[])', [[...ids.values()]]);
  await db.query('DROP SCHEMA ' + STAGE + ' CASCADE');
  await db.query('ANALYZE ' + c.relation(pick.namespace, 'devicestatus_days'));
  return { horizon, hot, sealed: new Map([...tally].map(([key, row]) => [ids.get(key), row])) };
}

async function servingWitness (db, connectionString, entries, keys) {
  await c.app('lib/server/serve/role-readiness').identity({ connectionString }, 'api');
  const serving = new Client({ connectionString, connectionTimeoutMillis: 5000 });
  await serving.connect();
  try {
    const query = `SELECT tenant_id::text AS tenant,count(*)::int AS n FROM ${entries.table}
      WHERE tenant_id=ANY($1::uuid[]) GROUP BY tenant_id ORDER BY tenant_id`;
    const admin = (await db.query(query, [keys])).rows;
    c.requireThat(admin.length === 2 && admin.every(row => row.n > 0), 'ISOLATION_WITNESS_EMPTY');
    c.requireThat(!(await serving.query(query, [keys])).rowCount, 'ISOLATION_UNBOUND');
    for (const tenant of keys) {
      await serving.query('BEGIN READ ONLY');
      await serving.query("SELECT set_config('app.current_tenant_id',$1,true)", [tenant]);
      const actual = (await serving.query(query, [keys])).rows;
      const want = admin.find(row => row.tenant === tenant);
      c.requireThat(actual.length === 1 && actual[0].tenant === tenant && actual[0].n === want.n, 'ISOLATION_SCOPE');
      const foreign = await serving.query('SELECT 1 FROM ' + entries.table + ' WHERE tenant_id=$1 LIMIT 1', [keys.find(id => id !== tenant)]);
      c.requireThat(foreign.rowCount === 0, 'ISOLATION_FOREIGN');
      await serving.query('COMMIT');
    }
    return { login: 'api', unboundRows: 0, scopes: 2, foreignRows: 0, populatedControl: true };
  } finally {
    await serving.end();
  }
}

async function main () {
  c.app('lib/storage/tenant-scope').setTenancyMode('multi');
  const start = performance.now();
  const cfg = input();
  c.requireThat(['staged', 'product'].includes(SEAL), 'SEAL_MODE');
  const timings = {};
  let t = performance.now();
  const { manifest, manifestSha256 } = await verifyFiles(cfg);
  timings.checksumSeconds = (performance.now() - t) / 1000;
  const pg = { host: env.FIXTURE_PG_HOST || 'postgres', port: env.FIXTURE_PG_PORT || '5432', database: 'nightscout_compose_test',
    password: fs.readFileSync(env.FIXTURE_ADMIN_PASSWORD_FILE || '/run/fixture-admin/postgres-password', 'utf8').trim() };
  const servingUrl = fs.readFileSync(env.FIXTURE_SERVING_URL_FILE || '/run/fixture-serving/ns_api_pg', 'utf8').trim();
  const target = new URL(servingUrl);
  c.requireThat(target.hostname === pg.host && target.pathname === '/' + pg.database, 'SERVING_TARGET');
  const db = new Client({ ...pg, port: Number(pg.port), user: 'postgres', application_name: 'nightscout-fixture-restore', connectionTimeoutMillis: 5000 });
  await db.connect();
  try {
    const state = (await db.query(`SELECT current_setting('data_checksums') AS checksums,
      current_setting('server_version') AS version, current_setting('wal_level') AS wal_level,
      rolsuper FROM pg_roles WHERE rolname=current_user`)).rows[0];
    c.requireThat(state.rolsuper && state.checksums === 'on', 'RESTORE_IDENTITY_OR_CHECKSUMS');
    c.requireThat((await db.query("SELECT pg_try_advisory_lock(hashtext('nightscout-bulk-fixture')) AS held")).rows[0].held, 'RESTORE_LOCK');
    const catalogue = await c.ledgers(db, cfg.prefix, cfg.storageKeysNamespace);
    c.requireThat(canonical(catalogue) === canonical(manifest.key.catalogue), 'CATALOGUE');
    const { bindings, domains } = await c.domains(db, cfg.prefix, cfg.storageKeysNamespace);
    for (const d of c.DOMAINS) c.requireThat(canonical(domains[d].columns) === canonical(manifest.key.layout.domains[d].columns), 'LAYOUT');
    // A fixture written by one encoder is not restored into a catalogue read by another (the version moves with the catalogue).
    c.requireThat((manifest.key.encoder ?? null) === (c.encoder()?.VERSION ?? null), 'ENCODER_VERSION');
    const clock = c.relation(bindings.clock, 'tenant_write_clock');
    const lifecycle = c.relation(bindings.control, 'tenant_lifecycle_windows');
    const writer = c.app('lib/writer-driven');
    const pending = writer.binding({ namespace: bindings.eval_checkpoint, consumer: cfg.consumer });
    const rosterIds = new Set(cfg.roster);
    const active = (await db.query('SELECT tenant_id::text FROM ' + lifecycle + " WHERE phase='active'")).rows;
    c.requireThat(active.length === cfg.roster.length && active.every(row => rosterIds.has(row.tenant_id)), 'ACTIVE_ROSTER');

    // Time: the history ends at the current 5-minute grid (or a stated grid point between the build anchor and now).
    const now = Date.now();
    const anchor = cfg.anchorUnixMs ?? Math.floor(now / c.STEP_MS) * c.STEP_MS;
    const shiftMs = anchor - manifest.buildAnchorUnixMs;
    c.requireThat(Number.isSafeInteger(anchor) && anchor <= now && shiftMs >= 0 && shiftMs % c.STEP_MS === 0, 'ANCHOR');

    await db.query('BEGIN');
    await db.query("SET LOCAL search_path=pg_catalog; SET LOCAL lock_timeout='5s'");
    const clocks = (await db.query('SELECT tenant_id::text,last_stamp FROM ' + clock +
      ' WHERE tenant_id=ANY($1::uuid[]) ORDER BY tenant_id FOR UPDATE', [cfg.roster])).rows;
    c.requireThat(clocks.length === cfg.roster.length, 'CLOCK_ROSTER');
    const original = new Map(clocks.map(row => [row.tenant_id, Number(row.last_stamp)]));
    // Server stamps stay above every commissioned clock: one offset for all rows, so no per-row database work.
    // A stated floor (srvStampFloorUnixMs) makes two restores' server stamps equal (the sealer qualification).
    const floor = cfg.srvStampFloorUnixMs ?? 0;
    c.requireThat(Number.isSafeInteger(floor), 'SRV_STAMP_FLOOR');
    const srvShiftMs = Math.max(shiftMs, Math.max(...original.values(), floor) - manifest.buildAnchorUnixMs);
    const savedIndexes = {};
    for (const d of c.DOMAINS) {
      const heap = domains[d].heap;
      await db.query('LOCK TABLE ' + heap + ' IN ACCESS EXCLUSIVE MODE');
      c.requireThat(!(await db.query('SELECT 1 FROM ' + heap + ' LIMIT 1')).rowCount, 'NONEMPTY_' + d.toUpperCase());
      savedIndexes[d] = await secondaryIndexes(db, heap);
      for (const index of savedIndexes[d]) await db.query('DROP INDEX ' + index.name);
    }
    if (bindings.storageKeys) {
      for (const table of ['storage_tenant_keys', 'storage_labels']) {
        c.requireThat(!(await db.query('SELECT 1 FROM ' + c.relation(bindings.storageKeys, table) + ' LIMIT 1')).rowCount, 'NONEMPTY_' + table.toUpperCase());
      }
    }
    await db.query('COMMIT');

    t = performance.now();
    if (bindings.storageKeys) {
      for (const table of ['storage_tenant_keys', 'storage_labels']) {
        const file = manifest.files.find(f => f.table === table);
        await copyFile(file, c.relation(bindings.storageKeys, table), file.columns, null, pg);
        const id = table === 'storage_tenant_keys' ? 'tenant_key' : 'label_key';
        await db.query(`SELECT setval(pg_get_serial_sequence($1,$2), (SELECT max(${id}) FROM ${c.relation(bindings.storageKeys, table)}))`,
          [c.relation(bindings.storageKeys, table), id]);
      }
    }
    timings.keysSeconds = (performance.now() - t) / 1000;
    const sealedDomain = c.DOMAINS.find(d => domains[d].sealed);
    const seal = c.app('scripts/seal-devicestatus');
    // The day partitions belong to the parent's owner, as the deployment's own seal job leaves them: built here as
    // `postgres` they are unreadable to the seal owner (a member of the table-owner role), whose emptiness read before a
    // drop then fails 42501 (R6-SHAKEOUT attempt 4, first seal after a UTC day boundary; core seal-devicestatus.js:182).
    if (sealedDomain) {
      const parent = domains[sealedDomain].namespace + '.devicestatus_rows';
      const owner = (await db.query('SELECT pg_get_userbyid(relowner) AS owner FROM pg_class WHERE oid = $1::regclass', [parent])).rows[0].owner;
      // Built as the connection's own role (the table owner role is NOBYPASSRLS, so ATTACH's foreign-key validation against the
      // forced-RLS key table fails 42501 under SET ROLE), then handed to the parent's owner.
      await seal.ensurePartitions(db, { namespace: domains[sealedDomain].namespace });
      for (const row of (await db.query(`SELECT c.oid::regclass::text AS child FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid WHERE i.inhparent = $1::regclass AND c.relowner <> (SELECT relowner FROM pg_class WHERE oid = $1::regclass)`, [parent])).rows) {
        await db.query('ALTER TABLE ' + row.child + ' OWNER TO "' + owner.replace(/"/g, '""') + '"');
      }
    }
    const work = manifest.files.filter(f => f.domain).sort((a, b) => b.rows - a.rows);
    // Staged seal: one unlogged staging table per device-status file, numbered from the heap's resend_order sequence.
    const staging = new Map();
    if (sealedDomain && SEAL === 'staged') {
      const sequence = (await db.query('SELECT pg_get_serial_sequence($1, $2) AS name', [domains[sealedDomain].heap, 'resend_order'])).rows[0].name;
      await db.query('CREATE SCHEMA ' + STAGE);
      for (const [i, file] of work.filter(f => f.domain === sealedDomain).entries()) {
        staging.set(file, STAGE + '.devicestatus_' + i);
        await db.query(`CREATE UNLOGGED TABLE ${STAGE}.devicestatus_${i} (tenant integer NOT NULL, doc jsonb NOT NULL, day date NOT NULL,
          resend_order bigint NOT NULL DEFAULT nextval('${sequence}'))`);
      }
    }
    t = performance.now();
    const options = { shiftMs, srvShiftMs, buildAnchorUnixMs: manifest.buildAnchorUnixMs };
    const copied = await pool(work, cfg.streams, file =>
      copyFile(file, staging.get(file) ?? domains[file.domain].heap, file.columns, { ...options, columns: file.columns }, pg));
    timings.copySeconds = (performance.now() - t) / 1000;
    let staged = null;
    if (staging.size) {
      t = performance.now();
      staged = await stageSeal(db, domains[sealedDomain], [...staging.values()], c.relation(bindings.storageKeys, 'storage_tenant_keys'), pg, cfg.streams);
      timings.sealSeconds = (performance.now() - t) / 1000;
    }

    t = performance.now();
    const results = {};
    await db.query('BEGIN');
    await db.query("SET LOCAL search_path=pg_catalog; SET LOCAL lock_timeout='5s'");
    for (const d of c.DOMAINS) {
      const pick = domains[d];
      const began = performance.now();
      // pg_get_indexdef names a partitioned parent `ON ONLY`, which would rebuild the parent alone (invalid, no partition
      // indexes). Rebuild on the whole partition tree, then require every index on the heap to be valid.
      for (const index of savedIndexes[d]) await db.query(index.ddl.replace(/ ON ONLY /, ' ON '));
      const indexSeconds = (performance.now() - began) / 1000;
      const invalid = await db.query(`SELECT count(*)::int AS n FROM pg_index i
        WHERE NOT i.indisvalid AND (i.indrelid=$1::regclass OR i.indrelid IN (SELECT inhrelid FROM pg_inherits WHERE inhparent=$1::regclass))`, [pick.heap]);
      c.requireThat(invalid.rows[0].n === 0, 'INVALID_INDEX_' + d.toUpperCase());
      let mark = performance.now();
      await db.query('ANALYZE ' + pick.heap);
      const analyzeSeconds = (performance.now() - mark) / 1000;
      mark = performance.now();
      if (pick.sealed) {
        const { rows: [row] } = await db.query(`SELECT count(*)::int AS n FROM ${pick.heap}
          WHERE day IS DISTINCT FROM ${c.name(pick.namespace)}.devicestatus_day_of(doc->'created_at')`);
        c.requireThat(row.n === 0, 'DEVICESTATUS_DAY');
      }
      const daySeconds = (performance.now() - mark) / 1000;
      const files = copied.filter(([file]) => file.domain === d);
      mark = performance.now();
      const witnessed = await witness(db, d, pick, expected(manifest, d, shiftMs), cfg.roster, bindings.storageKeys,
        d === sealedDomain && staged ? staged.sealed : undefined);
      results[d] = { documents: manifest.documents[d], files: files.length,
        copySeconds: files.reduce((sum, [, seconds]) => sum + seconds, 0), rebuiltIndexes: savedIndexes[d].length, indexSeconds,
        analyzeSeconds, ...(pick.sealed ? { daySeconds } : {}), witnessSeconds: (performance.now() - mark) / 1000, ...witnessed };
    }
    const seeded = manifest.tenants.filter(tenant => tenant.seeded);
    const floors = seeded.map(tenant => tenant.lastStamp + srvShiftMs);
    const updated = await db.query(`UPDATE ${clock} c SET last_stamp=f.stamp
      FROM unnest($1::uuid[],$2::bigint[],$3::bigint[]) f(id,stamp,prior)
      WHERE c.tenant_id=f.id AND c.last_stamp=f.prior AND f.stamp>f.prior`,
    [seeded.map(x => x.id), floors, seeded.map(x => original.get(x.id))]);
    c.requireThat(updated.rowCount === seeded.length, 'CLOCK_FLOOR');
    const pendingAtMs = Date.now();
    for (const [i, tenant] of seeded.entries()) await writer.mark(db.query.bind(db), pending, tenant.id, { floor: floors[i], at: pendingAtMs });
    await db.query('COMMIT');
    timings.indexAndWitnessSeconds = (performance.now() - t) / 1000;
    // Every row stays readable exactly once, hot or sealed.
    if (sealedDomain) {
      const pick = domains[sealedDomain];
      let job = null;
      if (SEAL === 'product') {
        t = performance.now();
        const owner = new URL('postgres://' + pg.host + ':' + pg.port + '/' + pg.database);
        owner.username = 'postgres'; owner.password = pg.password;
        // A restore seals every pending tenant (core 951c4b1ca scripts/seal-devicestatus.js, option all; C1(3), C5(5)): the phase split would leave a short-history tenant hot.
        job = await seal.sealAll({ ownerConnectionString: owner.toString(), connectionString: servingUrl, namespace: pick.namespace, all: true });
        timings.sealSeconds = (performance.now() - t) / 1000;
      }
      const hot = (await db.query(`SELECT count(*)::int AS n FROM ${pick.heap}`)).rows[0].n;
      const sealed = (await db.query(`SELECT COALESCE(sum(count),0)::int AS n, count(*)::int AS days FROM ${c.relation(pick.namespace, 'devicestatus_days')}`)).rows[0];
      c.requireThat(hot + sealed.n === manifest.documents[sealedDomain], 'DEVICESTATUS_SEAL_CENSUS');
      results[sealedDomain].seal = { mode: SEAL, ...(job ? { tenants: job.tenants, sealed: job.sealed, partitionsCreated: job.created.length,
        partitionsDropped: job.dropped.length } : { tenants: staged.sealed.size, sealed: sealed.n, horizon: staged.horizon }),
      hot, sealedDocuments: sealed.n, sealedTenantDays: sealed.days };
    }
    const isolation = await servingWitness(db, servingUrl, domains.entries, witnessTenants(manifest, cfg.roster));
    return { version: 1, status: 'LOADED', streams: cfg.streams, history: { ...cfg.spec, anchorUnixMs: anchor },
      tenants: cfg.roster.length, seededTenants: seeded.length, source: cfg.source, postgres: state.version,
      dataChecksums: state.checksums, walLevel: state.wal_level, catalogue, collections: results,
      ...(bindings.storageKeys ? { storageKeysNamespace: bindings.storageKeys } : {}),
      documents: Object.values(results).reduce((sum, row) => sum + row.documents, 0),
      fixture: { keySha256: manifest.keySha256, manifestSha256, buildAnchorUnixMs: manifest.buildAnchorUnixMs, shiftMs, srvShiftMs,
        builtSource: manifest.source, builtPostgres: manifest.postgres, files: manifest.files.length },
      isolation, pendingAtMs, timings, loadSeconds: (performance.now() - start) / 1000 };
  } finally {
    // A failed restore leaves the disposable database ineligible for reuse.
    await db.end();
  }
}

if (require.main !== module) module.exports = { witnessTenants, servingWitness, SEALED_COLUMNS, sealedRow };
else main().then(record => console.log(JSON.stringify(record)), error => {
  // PostgreSQL's detail/context can include an entire synthetic row.
  const code = /^FIXTURE_FILES_[A-Z_]+$/.test(error.message) ? error.message : error.code || error.name;
  console.error(JSON.stringify({ status: 'FAILED', code, constraint: error.constraint }));
  process.exitCode = 1;
});
