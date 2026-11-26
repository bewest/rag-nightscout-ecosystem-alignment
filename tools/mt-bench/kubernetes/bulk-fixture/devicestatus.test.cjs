'use strict';
// Offline test of the builder's sealed device-status path and the lean entries/treatments COPY columns, against a
// PostgreSQL 16.15 container that has the join core's catalogues migrated (run it with devicestatus-offline.sh).
//   BULK_FIXTURE_APP_ROOT = a read-only tree of the join core with node_modules, BULK_FIXTURE_PG_URI = superuser URI.
const test = require('node:test');
const assert = require('node:assert');
const crypto = require('node:crypto');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const { pipeline } = require('node:stream/promises');
const { Readable } = require('node:stream');

const APP = process.env.BULK_FIXTURE_APP_ROOT, URI = process.env.BULK_FIXTURE_PG_URI;
if (!APP || !URI) { console.error('BULK_FIXTURE_APP_ROOT and BULK_FIXTURE_PG_URI are required'); process.exit(2); }
const { Client } = require(path.join(APP, 'node_modules/pg'));
const { from: copyFrom } = require('pg-copy-streams');
const ds = require('./devicestatus.cjs');
const NS = { keys: 't_keys', devicestatus: 't_ds', entries: 't_entries', treatments: 't_treatments' };
const CAT = n => path.join(APP, 'migrations/candidates', n);
const DAY = 86400000;
const tenants = Array.from({ length: 3 }, () => crypto.randomUUID());

function migrate (namespace, file) {
  const args = ['bin/nightscout.js', 'migrate', 'up', '--backend', 'postgres', '--namespace', namespace, '--catalogue', CAT(file),
    '--connection-env', 'PGURI', '--direct'];
  if (/nightscout_storage_keys_namespace/.test(fs.readFileSync(CAT(file), 'utf8'))) args.push('--storage-keys-namespace', NS.keys);
  execFileSync(process.execPath, args, { cwd: APP, env: { ...process.env, PGURI: URI }, stdio: ['ignore', 'pipe', 'pipe'] });
}
const csv = fields => fields.map(f => f === null ? '' : typeof f === 'number' ? f : '"' + String(f).replaceAll('"', '""') + '"').join(',') + '\n';
const iso = ms => new Date(ms).toISOString();

// One document per tenant per half-day for ten days back, plus a non-canonical created_at; ObjectId ids.
function documents (now) {
  const out = [];
  let n = 0;
  for (const tenant of tenants) {
    for (let h = 1; h <= 20; h++) {
      const created = iso(now - h * 12 * 3600000);
      out.push({ tenant, doc: { _id: crypto.randomBytes(12).toString('hex'), device: 'fixture://t', created_at: created, utcOffset: 0, srvCreated: ++n, srvModified: n } });
    }
    out.push({ tenant, doc: { _id: crypto.randomBytes(12).toString('hex'), device: 'fixture://t', created_at: 'not a canonical timestamp', srvCreated: ++n, srvModified: n } });
  }
  return out;
}

async function copyRows (db, heap, columns, rows, freeze) {
  const copy = db.query(copyFrom('COPY ' + heap + ' (' + columns.map(c => '"' + c + '"').join(',') + ') FROM STDIN WITH (FORMAT csv' + (freeze ? ', FREEZE true' : '') + ')'));
  await pipeline(Readable.from(rows.map(csv)), copy);
  return copy.rowCount;
}

let db;
test.before(async () => {
  migrate(NS.keys, 'postgres-lean-storage-keys-v1.json');
  migrate(NS.devicestatus, 'postgres-devicestatus-socket-order-v1.json');
  migrate(NS.entries, 'postgres-entries-lean-v1.json');
  migrate(NS.treatments, 'postgres-treatments-lean-v1.json');
  db = new Client({ connectionString: URI });
  await db.connect();
  require(path.join(APP, 'lib/storage/tenant-scope')).setTenancyMode('multi');
});
test.after(async () => { if (db) await db.end(); });

async function reset () {
  await db.query(`TRUNCATE ${NS.devicestatus}.devicestatus_rows, ${NS.devicestatus}.devicestatus_days`);
}
const heap = `"${NS.devicestatus}"."devicestatus_rows"`;

async function sealer () {
  const role = 't_app', pw = crypto.randomBytes(12).toString('hex');
  await db.query(`DROP ROLE IF EXISTS ${role}`).catch(() => {});
  await db.query(`CREATE ROLE ${role} LOGIN PASSWORD '${pw}'`);
  await db.query(`GRANT USAGE ON SCHEMA ${NS.devicestatus} TO ${role}`);
  const catalogue = JSON.parse(fs.readFileSync(CAT('postgres-devicestatus-socket-order-v1.json'), 'utf8'));
  await require(path.join(APP, 'tests/fixtures/tenant-insertion-grants')).grant(db, { namespace: NS.devicestatus, domain: 'devicestatus', role, catalogue, storageKeysNamespace: NS.keys });
  const u = new URL(URI); u.username = role; u.password = pw;
  return u.toString();
}

test('the sealed catalogue is selected and a row without a day is refused (red control: null day)', async () => {
  assert.ok(require(path.join(APP, 'lib/storage/devicestatus-sealing')).selected(
    JSON.parse(fs.readFileSync(CAT('postgres-devicestatus-socket-order-v1.json'), 'utf8'))), 'join catalogue is the sealed layout');
  await reset();
  const row = [tenants[0], 'objectid', JSON.stringify({ _id: 'a'.repeat(24), created_at: iso(Date.now()) })];
  // today's builder columns (tenant_id, id_kind, doc) fail on the NOT NULL day
  await assert.rejects(copyRows(db, heap, ['tenant_id', 'id_kind', 'doc'], [row], false), e => e.code === '23502' && /day/.test(e.message));
});

test('day supplied from the generator timestamp, seal job run: every document readable exactly once', async () => {
  await reset();
  const now = Date.now();
  const docs = documents(now);
  await ds.ensurePartitions(db, NS.devicestatus);
  await db.query('BEGIN'); await db.query(`TRUNCATE ${heap}`);
  const n = await copyRows(db, heap, ['tenant_id', 'id_kind', 'doc', 'day'],
    docs.map(({ tenant, doc }) => [tenant, 'objectid', JSON.stringify(doc), ds.dayOf(doc.created_at)]), false);
  await db.query('COMMIT');
  assert.strictEqual(n, docs.length);
  assert.strictEqual(await ds.verifyDays(db, NS.devicestatus, heap), 0);
  const job = await ds.seal({ ownerConnectionString: URI, connectionString: await sealer(), namespace: NS.devicestatus });
  const census = await ds.census(db, NS.devicestatus, heap);
  assert.strictEqual(census.hot + census.sealedDocuments, docs.length, JSON.stringify({ job, census }));
  assert.ok(census.sealedTenantDays > 0 && census.hot > 0, 'old days sealed, recent days stay hot: ' + JSON.stringify(census));
  assert.ok(job.tenants === tenants.length);
  // the non-canonical created_at keeps the sentinel day and is never sealed
  const infinite = (await db.query(`SELECT count(*)::int AS n FROM ${heap} WHERE day='infinity'`)).rows[0].n;
  assert.strictEqual(infinite, tenants.length);
});

test('red control: a wrong day is caught against the core SQL function', async () => {
  await reset();
  const now = Date.now();
  const docs = documents(now);
  await ds.ensurePartitions(db, NS.devicestatus);
  await copyRows(db, heap, ['tenant_id', 'id_kind', 'doc', 'day'],
    docs.map(({ tenant, doc }) => [tenant, 'objectid', JSON.stringify(doc), iso(now).slice(0, 10)]), false);
  assert.strictEqual(await ds.verifyDays(db, NS.devicestatus, heap) > 0, true);
});

test('dayOf agrees with devicestatus_day_of on canonical, offset, invalid and non-string values', async () => {
  const cases = ['2026-11-06T00:05:00.000Z', '2026-11-06T23:59:59Z', '2026-11-06T00:05:00.000+01:00', '2026-02-30T00:00:00.000Z',
    '2026-13-01T00:00:00.000Z', '2026-11-06 00:05:00', '', null, 12];
  for (const v of cases) {
    const sql = (await db.query(`SELECT ${NS.devicestatus}.devicestatus_day_of($1::jsonb)::text AS d`, [JSON.stringify(v)])).rows[0].d;
    assert.strictEqual(ds.dayOf(v), sql, 'value ' + JSON.stringify(v));
  }
});

test('lean entries and treatments: the builder\'s COPY columns are the join\'s plain columns and COPY FREEZE loads them', async () => {
  const codec = require(path.join(APP, 'lib/storage/lean-clinical-codec'));
  const write = require(path.join(APP, 'lib/storage/lean-clinical-write'));
  const keys = `"${NS.keys}"."storage_tenant_keys"`;
  await db.query(`INSERT INTO ${keys} (tenant_id) SELECT unnest($1::uuid[]) ON CONFLICT DO NOTHING`, [tenants]);
  const map = new Map((await db.query(`SELECT tenant_id::text,tenant_key FROM ${keys}`)).rows.map(r => [r.tenant_id, r.tenant_key]));
  const now = Date.now();
  const sample = {
    entries: i => ({ _id: crypto.randomBytes(12).toString('hex'), type: 'sgv', sgv: 100 + i, date: now - i * 300000, dateString: iso(now - i * 300000), device: 'x', srvCreated: i + 1, srvModified: i + 1 }),
    treatments: i => ({ _id: crypto.randomBytes(12).toString('hex'), eventType: 'Meal Bolus', created_at: iso(now - i * 300000), insulin: 1.5, srvCreated: i + 1, srvModified: i + 1 })
  };
  const dictionary = new Client({ connectionString: URI }); await dictionary.connect();
  try {
    for (const domain of ['entries', 'treatments']) {
      const relation = `"${NS[domain]}"."${domain}_rows"`;
      const physical = (await db.query(`SELECT attname, attgenerated FROM pg_attribute WHERE attrelid=$1::regclass AND attnum>0 AND NOT attisdropped`, [relation])).rows;
      const columns = ['tenant', ...codec.columns[domain].map(c => c === '_id' ? 'tagged_id' : c)];
      for (const c of columns) assert.ok(physical.some(p => p.attname === c && p.attgenerated === ''), domain + ' column ' + c);
      const w = write(dictionary, domain, { namespace: NS[domain], storageKeysNamespace: NS.keys });
      await db.query('BEGIN'); await db.query(`TRUNCATE ${relation}`);
      let total = 0;
      for (const tenant of tenants) {
        await dictionary.query("SELECT set_config('app.current_tenant_id',$1,false)", [tenant]);
        const docs = Array.from({ length: 5 }, (_, i) => sample[domain](i));
        const packed = JSON.parse(await w.payload(docs));
        assert.strictEqual(packed.length, docs.length);
        total += await copyRows(db, relation, columns, packed.map(row => {
          row.tenant = map.get(tenant); row.extras = row.extras === null ? null : JSON.stringify(row.extras);
          return columns.map(c => row[c]);
        }), true);
      }
      await db.query('COMMIT');
      assert.strictEqual((await db.query(`SELECT count(*)::int AS n FROM ${relation}`)).rows[0].n, total);
      assert.strictEqual(total, 15);
    }
  } finally { await dictionary.end(); }
});

test('the builder wires the day, the partitions, the day check and the seal job, and the image ships the module', () => {
  const load = fs.readFileSync(path.join(__dirname, 'load.cjs'), 'utf8');
  for (const call of ['dsSeal.dayOf(doc.created_at)', 'dsSeal.ensurePartitions(', 'dsSeal.verifyDays(', 'dsSeal.seal(', 'dsSeal.census(', "columns.push('day')"]) {
    assert.ok(load.includes(call), 'load.cjs lacks ' + call);
  }
  assert.ok(load.includes('!selection.sealed'), 'COPY FREEZE must be off for the partitioned heap');
  assert.match(fs.readFileSync(path.join(__dirname, 'Dockerfile'), 'utf8'), /load\.cjs[^\n]*devicestatus\.cjs/);
});
