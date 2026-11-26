'use strict';
// Gate 2: bytes per row and per tenant-day, by table, on the storage-volume brief section 3 seed
// (100 synthetic tenants x 14 days, 1.19 M documents), loaded through the candidate's own
// migrations and writers, then VACUUM (ANALYZE).
//   node bytes-on-seed.js --tree <core tree> --pg <admin uri> --seed <dir with *.ndjson> --out <json>
//        [--control extra-index] [--budget entries=440,treatments=530,devicestatus-sealed=200]
// Method follows the J4 handoff's measure.js (device status through the view, then seal) and the
// lean-freeze bytes lane's load-product.js (entries and treatments through lean-clinical-write).
// Exit 1 when a count differs from what was loaded or a budget is exceeded.
const fs = require('node:fs');
const path = require('node:path');
const readline = require('node:readline');
const { execFileSync } = require('node:child_process');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; };
const tree = path.resolve(arg('tree')), uri = arg('pg'), seed = arg('seed'), outFile = arg('out');
const control = arg('control', '');
const budget = Object.fromEntries((arg('budget', 'entries=440,treatments=530,devicestatus-sealed=200')).split(',').map(s => s.split('=')).map(([k, v]) => [k, Number(v)]));
const req = m => require(path.join(tree, m));
const { Client } = req('node_modules/pg');
const log = (...a) => console.error(new Date().toISOString().slice(11, 19), ...a);
const NS = { keys: 'g_keys', entries: 'g_entries', treatments: 'g_treatments', devicestatus: 'g_devicestatus', profile: 'g_profile' };
const CAT = n => path.join(tree, 'migrations/candidates', n);
const exists = f => fs.existsSync(f);

function migrate (namespace, file, keys) {
  const args = ['bin/nightscout.js', 'migrate', 'up', '--backend', 'postgres', '--namespace', namespace, '--catalogue', file,
    '--connection-env', 'PGURI', '--direct'];
  const needsKeys = /nightscout_storage_keys_namespace/.test(fs.readFileSync(file, 'utf8'));
  if (needsKeys) args.push('--storage-keys-namespace', keys);
  execFileSync(process.execPath, args, { cwd: tree, env: { ...process.env, PGURI: uri }, stdio: ['ignore', 'pipe', 'pipe'] });
  return { namespace, catalogue: path.basename(file), storageKeys: needsKeys };
}
const pick = (...names) => names.map(CAT).find(exists);

async function* seedLines (coll) {
  const rl = readline.createInterface({ input: fs.createReadStream(path.join(seed, coll + '.ndjson')) });
  for await (const l of rl) if (l) yield l;
}

(async () => {
  const admin = new Client({ connectionString: uri }); await admin.connect();
  await admin.query('SET max_parallel_maintenance_workers = 0');
  const version = (await admin.query('SHOW server_version')).rows[0].server_version;
  const applied = [];
  const lean = pick('postgres-entries-lean-v1.json') && pick('postgres-treatments-lean-v1.json');
  if (lean) applied.push(migrate(NS.keys, pick('postgres-lean-storage-keys-v1.json'), NS.keys));
  applied.push(migrate(NS.entries, pick('postgres-entries-lean-v1.json', 'postgres-entries-v1.json'), NS.keys));
  applied.push(migrate(NS.treatments, pick('postgres-treatments-lean-v1.json', 'postgres-treatments-socket-order-v1.json', 'postgres-treatments-v1.json'), NS.keys));
  applied.push(migrate(NS.devicestatus, pick('postgres-devicestatus-socket-order-v1.json', 'postgres-devicestatus-v1.json'), NS.keys));
  applied.push(migrate(NS.profile, pick('postgres-profile-socket-order-v1.json', 'postgres-profile-v1.json'), NS.keys));
  log('migrated', applied.map(a => a.namespace + ':' + a.catalogue).join(' '));

  const loaded = {}, tenantDays = {}, tenants = new Set();
  const note = (coll, t, ms) => { tenants.add(t); if (ms) (tenantDays[coll] ||= new Set()).add(t + ' ' + new Date(ms).toISOString().slice(0, 10)); };
  const timeOf = (coll, d) => coll === 'entries' ? d.date : Date.parse(d.created_at || d.startDate);

  // entries and treatments through the candidate's lean writer, arrival order (srvModified, tenant)
  const leanWriter = exists(path.join(tree, 'lib/storage/lean-clinical-write.js')) && lean;
  for (const coll of ['entries', 'treatments']) {
    const keyed = [];
    for await (const l of seedLines(coll)) keyed.push([Number(/"srvModified":(\d+)/.exec(l)[1]), l.slice(6, 42), l]);
    keyed.sort((a, b) => a[0] - b[0] || (a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0));
    let n = 0;
    const t0 = Date.now();
    const write = leanWriter ? req('lib/storage/lean-clinical-write.js')(admin, coll, { namespace: NS[coll], storageKeysNamespace: NS.keys }) : null;
    for (let i = 0; i < keyed.length; i += 1000) {
      const byT = new Map();
      for (const [, t, l] of keyed.slice(i, i + 1000)) {
        const d = JSON.parse(l).d; note(coll, t, timeOf(coll, d));
        if (!byT.has(t)) byT.set(t, []); byT.get(t).push(d);
      }
      await admin.query('BEGIN');
      for (const [t, docs] of byT) {
        await admin.query("SELECT set_config('app.current_tenant_id',$1,true)", [t]);
        if (write) {
          const rows = docs.map(d => ({ id_kind: /^[0-9a-f]{24}$/.test(d._id) ? 'objectid' : 'string', doc: d }));
          const r = await write.insertRows(rows, false, null);
          if (Number(r.rows[0].n) !== rows.length) throw new Error('LOAD_SHORT_BATCH ' + coll);
        } else {
          await admin.query(`INSERT INTO ${NS[coll]}.${coll}(tenant_id,id_kind,doc) SELECT $1::uuid, CASE WHEN d->>'_id' ~ '^[0-9a-f]{24}$' THEN 'objectid' ELSE 'string' END, d FROM jsonb_array_elements($2::jsonb) d`, [t, JSON.stringify(docs)]);
        }
        n += docs.length;
      }
      await admin.query('COMMIT');
    }
    loaded[coll] = n; log(coll, n, ((Date.now() - t0) / 1000).toFixed(0) + 's');
  }
  // device status and profile through the migrated view, per tenant in arrival order
  for (const coll of ['devicestatus', 'profile']) {
    let tenant = null, batch = [], n = 0;
    const flush = async () => {
      if (!batch.length) return;
      await admin.query('BEGIN');
      await admin.query("SELECT set_config('app.current_tenant_id',$1,true)", [tenant]);
      await admin.query(`INSERT INTO ${NS[coll]}.${coll}(tenant_id,id_kind,doc) SELECT $1::uuid, CASE WHEN d->>'_id' ~ '^[0-9a-f]{24}$' THEN 'objectid' ELSE 'string' END, d FROM jsonb_array_elements($2::jsonb) d`, [tenant, JSON.stringify(batch)]);
      await admin.query('COMMIT'); n += batch.length; batch = [];
    };
    const t0 = Date.now();
    for await (const line of seedLines(coll)) {
      const { t, d } = JSON.parse(line);
      if (t !== tenant) { await flush(); tenant = t; }
      note(coll, t, coll === 'profile' ? undefined : timeOf(coll, d));
      batch.push(d); if (batch.length >= 2000) await flush();
    }
    await flush(); loaded[coll] = n; log(coll, n, ((Date.now() - t0) / 1000).toFixed(0) + 's');
  }

  // device-status seal when the candidate has the tenant-day seal job (sealAll)
  let seal = { ran: false, reason: 'candidate has no sealAll (no tenant-day seal job)' };
  const jobFile = path.join(tree, 'scripts/seal-devicestatus.js');
  if (exists(jobFile) && typeof req('scripts/seal-devicestatus.js').sealAll === 'function') {
    const role = 'g_app', pw = require('node:crypto').randomBytes(12).toString('hex');
    await admin.query(`DROP ROLE IF EXISTS ${role}`).catch(() => {});
    await admin.query(`CREATE ROLE ${role} LOGIN PASSWORD '${pw}'`);
    await admin.query(`GRANT USAGE ON SCHEMA ${NS.devicestatus} TO ${role}`);
    const cat = JSON.parse(fs.readFileSync(pick('postgres-devicestatus-socket-order-v1.json', 'postgres-devicestatus-v1.json'), 'utf8'));
    const hasKeys = /nightscout_storage_keys_namespace/.test(JSON.stringify(cat));
    await req('tests/fixtures/tenant-insertion-grants').grant(admin, { namespace: NS.devicestatus, domain: 'devicestatus', role, catalogue: cat, ...(hasKeys ? { storageKeysNamespace: NS.keys } : {}) });
    const u = new URL(uri); u.username = role; u.password = pw;
    require(path.join(tree, 'lib/storage/tenant-scope')).setTenancyMode('multi');
    const t0 = Date.now();
    const job = await req('scripts/seal-devicestatus').sealAll({ ownerConnectionString: uri, connectionString: u.toString(), namespace: NS.devicestatus });
    seal = { ran: true, seconds: (Date.now() - t0) / 1000, sealedDocs: job.sealed, tenants: job.tenants };
    log('sealed', JSON.stringify(seal));
  }
  if (control === 'extra-index') {
    const table = leanWriter ? 'g_entries.entries_rows' : 'g_entries.entries_rows';
    await admin.query(`CREATE INDEX control_extra ON ${table} (tenant, srv_created)`).catch(async () =>
      admin.query(`CREATE INDEX control_extra ON g_entries.entries_rows ((doc->>'sgv'))`));
  }
  await admin.query('VACUUM (ANALYZE)');
  const rels = (await admin.query(`SELECT n.nspname ns, c.relname rel, c.relkind kind, pg_relation_size(c.oid)::bigint heap,
      COALESCE(pg_total_relation_size(NULLIF(c.reltoastrelid,0)),0)::bigint toast, pg_indexes_size(c.oid)::bigint idx
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE c.relkind IN ('r') AND n.nspname = ANY($1) AND c.relname <> 'schema_migrations' ORDER BY 1,2`, [Object.values(NS)])).rows;
  const byNs = {};
  for (const r of rels) { const o = byNs[r.ns] ||= { relations: {}, heap: 0, toast: 0, idx: 0 };
    o.relations[r.rel] = { heap: Number(r.heap), toast: Number(r.toast), indexes: Number(r.idx) };
    o.heap += Number(r.heap); o.toast += Number(r.toast); o.idx += Number(r.idx); }
  const count = async (ns, coll) => { try { return Number((await admin.query(`SELECT count(*) AS n FROM ${ns}.${coll}`)).rows[0].n); } catch { return null; } };
  const tables = {}; const failures = [];
  for (const coll of ['entries', 'treatments', 'devicestatus', 'profile']) {
    const o = byNs[NS[coll]] || { relations: {}, heap: 0, toast: 0, idx: 0 };
    const total = o.heap + o.toast + o.idx, rows = loaded[coll], td = tenantDays[coll] ? tenantDays[coll].size : null;
    const tableCount = await count(NS[coll], coll);
    if (tableCount !== null && tableCount !== rows) failures.push('COUNT_MISMATCH ' + coll + ' loaded ' + rows + ' table ' + tableCount);
    tables[coll] = { rows, tenantDays: td, heapBytes: o.heap, toastBytes: o.toast, indexBytes: o.idx, totalBytes: total,
      bytesPerRow: +(total / rows).toFixed(1), heapPerRow: +(o.heap / rows).toFixed(1), toastPerRow: +(o.toast / rows).toFixed(1), indexPerRow: +(o.idx / rows).toFixed(1),
      mbPerTenantDay: td ? +(total / td / 1e6).toFixed(4) : null, relations: o.relations };
  }
  const keysBytes = byNs[NS.keys] ? byNs[NS.keys].heap + byNs[NS.keys].toast + byNs[NS.keys].idx : 0;
  const budgets = { entries: tables.entries.bytesPerRow, treatments: tables.treatments.bytesPerRow, 'devicestatus-sealed': seal.ran ? tables.devicestatus.bytesPerRow : null };
  for (const [k, limit] of Object.entries(budget)) if (budgets[k] !== null && budgets[k] !== undefined && budgets[k] > limit) failures.push('OVER_BUDGET ' + k + ' ' + budgets[k] + ' > ' + limit);
  const report = { gate: 'bytes-on-seed', tree, control: control || null, postgres: version, seed, tenants: tenants.size, layout: leanWriter ? 'lean' : 'catalogue-default',
    migrations: applied, seal, storageKeysBytes: keysBytes, budget, tables, failures };
  fs.writeFileSync(outFile, JSON.stringify(report, null, 1));
  for (const [c, t] of Object.entries(tables)) console.log(c.padEnd(13), 'rows', String(t.rows).padStart(8), 'B/row', String(t.bytesPerRow).padStart(8),
    '(heap', t.heapPerRow + ' toast', t.toastPerRow + ' idx', t.indexPerRow + ')', 'MB/tenant-day', t.mbPerTenantDay);
  console.log('seal:', JSON.stringify(seal), '| keys bytes', keysBytes, '| failures:', failures.length ? failures.join('; ') : 'none');
  await admin.end();
  process.exitCode = failures.length ? 1 : 0;
})().catch(e => { console.error('GATE_ERROR', e && e.stack || e); process.exit(2); });
