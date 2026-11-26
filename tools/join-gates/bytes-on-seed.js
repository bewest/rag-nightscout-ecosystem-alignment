'use strict';
// Gate 2: bytes per row and per tenant-day, by table, on the storage-volume brief section 3 seed
// (100 synthetic tenants x 14 days, 1.19 M documents), loaded through the candidate's own
// migrations and writers, then VACUUM (ANALYZE).
//   node bytes-on-seed.js --tree <core tree> --pg <admin uri> --seed <dir with *.ndjson> --out <json>
//        [--control extra-index|drop-row] [--baseline-commit <sha> --baseline-report <json>]
// Method follows the J4 handoff's measure.js (device status through the view, then seal) and the
// lean-freeze bytes lane's load-product.js (entries and treatments through lean-clinical-write).
// Bytes are a signal, not a gate (maintainer, 2026-11-26): there is no budget. The report gives bytes per row and per
// tenant-day by table and the delta against the named baseline commit's report. Exit 1 only on a measurement error
// (a count that differs from what was loaded, a missing table). Device status is measured hot plus sealed
// (devicestatus_rows plus devicestatus_days), and both are reported, because J4 empties the hot table once sealed.
const fs = require('node:fs');
const path = require('node:path');
const readline = require('node:readline');
const { execFileSync } = require('node:child_process');
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; };
const tree = path.resolve(arg('tree')), uri = arg('pg'), seed = arg('seed'), outFile = arg('out');
const control = arg('control', '');
const baselineCommit = arg('baseline-commit', ''), baselineFile = arg('baseline-report', '');
const { summarize, delta } = require('./bytes-report');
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
    const table = "g_entries.entries_rows";
    await admin.query(`CREATE INDEX control_extra ON ${table} (tenant, srv_modified, date, sgv, type, direction, device)`).catch(async () =>
      admin.query(`CREATE INDEX control_extra ON g_entries.entries_rows ((doc->>'sgv'))`));
  }
  if (control === 'drop-row') await admin.query(`DELETE FROM ${NS.entries}.entries_rows WHERE ctid = (SELECT ctid FROM ${NS.entries}.entries_rows LIMIT 1)`);
  await admin.query('VACUUM (ANALYZE)');
  const rels = (await admin.query(`SELECT n.nspname ns, c.relname rel, c.relkind kind, pg_relation_size(c.oid)::bigint heap,
      COALESCE(pg_total_relation_size(NULLIF(c.reltoastrelid,0)),0)::bigint toast, pg_indexes_size(c.oid)::bigint idx
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE c.relkind IN ('r') AND n.nspname = ANY($1) AND c.relname <> 'schema_migrations' ORDER BY 1,2`, [Object.values(NS)])).rows;
  const byNs = {};
  for (const r of rels) { const o = byNs[r.ns] ||= { relations: {}, heap: 0, toast: 0, idx: 0 };
    o.relations[r.rel] = { heap: Number(r.heap), toast: Number(r.toast), indexes: Number(r.idx) };
    o.heap += Number(r.heap); o.toast += Number(r.toast); o.idx += Number(r.idx); }
  const count = async (sql) => { try { return Number((await admin.query(sql)).rows[0].n); } catch { return null; } };
  const counts = {};
  for (const coll of ['entries', 'treatments', 'profile']) counts[coll] = await count(`SELECT count(*) AS n FROM ${NS[coll]}.${coll}`);
  // device status: the view reads only the hot table, which is empty once J4 has sealed; count both.
  counts.devicestatus = { hot: await count(`SELECT count(*) AS n FROM ${NS.devicestatus}.devicestatus_rows`) ?? await count(`SELECT count(*) AS n FROM ${NS.devicestatus}.devicestatus`),
    sealed: await count(`SELECT COALESCE(sum(count),0) AS n FROM ${NS.devicestatus}.devicestatus_days`) };
  const tenantDayCounts = Object.fromEntries(Object.entries(tenantDays).map(([k, v]) => [k, v.size]));
  const { tables, failures } = summarize({ loaded, tenantDays: tenantDayCounts, byNs: Object.fromEntries(Object.keys(NS).filter(k => k !== "keys").map(k => [k, byNs[NS[k]]])), counts });
  const keysBytes = byNs[NS.keys] ? byNs[NS.keys].heap + byNs[NS.keys].toast + byNs[NS.keys].idx : 0;
  let baseline = null;
  if (baselineFile) {
    try { baseline = delta(tables, JSON.parse(fs.readFileSync(baselineFile, 'utf8')), baselineCommit, baselineFile); }
    catch (e) { failures.push('BASELINE_UNREADABLE ' + baselineFile); }
  }
  const report = { gate: 'bytes-on-seed', tree, control: control || null, postgres: version, seed, tenants: tenants.size, layout: leanWriter ? 'lean' : 'catalogue-default',
    migrations: applied, seal, storageKeysBytes: keysBytes, baseline, tables, failures };
  fs.writeFileSync(outFile, JSON.stringify(report, null, 1));
  for (const [c, t] of Object.entries(tables)) console.log(c.padEnd(13), 'rows', String(t.rows).padStart(8), 'B/row', String(t.bytesPerRow).padStart(8),
    '(heap', t.heapPerRow + ' toast', t.toastPerRow + ' idx', t.indexPerRow + ')', 'MB/tenant-day', t.mbPerTenantDay);
  const ds = tables.devicestatus.split;
  console.log('devicestatus hot', ds.hot.rows, 'rows', ds.hot.bytes, 'B | sealed', ds.sealed.docs, 'docs', ds.sealed.bytes, 'B | combined B/doc', ds.combinedBytesPerDoc);
  if (baseline) for (const [c, d] of Object.entries(baseline.tables)) if (d && d.bytesPerRow) console.log('vs', baselineCommit || baselineFile, c.padEnd(13), 'B/row', d.bytesPerRow.was, '->', d.bytesPerRow.now, '(' + (d.bytesPerRow.delta >= 0 ? '+' : '') + d.bytesPerRow.delta + ')');
  console.log('seal:', JSON.stringify(seal), '| keys bytes', keysBytes, '| failures:', failures.length ? failures.join('; ') : 'none');
  await admin.end();
  process.exitCode = failures.length ? 1 : 0;
})().catch(e => { console.error('GATE_ERROR', e && e.stack || e); process.exit(2); });
