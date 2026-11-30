'use strict';
// Offline fixture build: one directory of per-domain, per-shard `*.csv.zst` files in the target heaps' column order, the
// lean key and label tables, a MANIFEST.json (key, row counts, per-tenant witnesses and content digests) and SHA256SUMS.
//   node build.cjs <request.json>   request: { pgUrl, out, spec (with anchorUnixMs), tenants, shards, prefix,
//                                              storageKeysNamespace, uuidHandling, source: {core, deploy, harness}, level,
//                                              seedRoles (optional: only these generator roles carry documents),
//                                              catalogue (optional: the expected ledger digest per kind, as the key holds it) }
// The selected catalogue (its schema_migrations checksums, the key's `catalogue`) is the build's only schema input: the
// heap columns and the encoder come from the application image that carries that catalogue.
// pgUrl names an empty scratch database (superuser) that this build installs the selected catalogues into and packs
// against. Nothing here touches a campaign database.
const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const { once } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const c = require('./common.cjs');

const { Client } = c.app('node_modules/pg');
const { to: copyTo } = require('pg-copy-streams');
const PIN = /^[a-f0-9]{40}$/;

// The deploy bootstrap's migrate step without its roles, owners and grants (deploy bindings/compose/multitenant/bootstrap.js).
async function install (db, pgUrl, prefix, storageKeysNamespace) {
  const { run } = c.app('lib/migrations/postgres');
  const { bindings, catalogues } = c.selection(prefix, storageKeysNamespace);
  const order = bindings.storageKeys ? [['storageKeys', catalogues.storageKeys],
    ...Object.entries(catalogues).filter(([kind]) => kind !== 'storageKeys')] : Object.entries(catalogues);
  const existing = await db.query('SELECT nspname FROM pg_namespace WHERE nspname LIKE $1', [prefix + '\\_%']);
  c.requireThat(!existing.rowCount, 'BUILD_DATABASE_NOT_EMPTY');
  for (const [kind, catalogue] of order) {
    await db.query('CREATE SCHEMA ' + c.name(bindings[kind]));
    await run('up', { direct: true, connectionString: pgUrl, namespace: bindings[kind], catalogue,
      ...(bindings.storageKeys && kind !== 'storageKeys' ? { storageKeysNamespace: bindings.storageKeys } : {}) });
  }
}

async function dump (db, sql, file, level) {
  const child = spawn('zstd', ['-q', '-f', '-T1', '-' + level, '-o', file], { stdio: ['pipe', 'ignore', 'inherit'] });
  const exited = once(child, 'close');
  const stream = db.query(copyTo('COPY (' + sql + ') TO STDOUT WITH (FORMAT csv)'));
  let rows = 0;
  stream.on('data', chunk => { for (const byte of chunk) if (byte === 10) rows++; });
  stream.pipe(child.stdin);
  await once(stream, 'end');
  const [code] = await exited;
  c.requireThat(code === 0, 'ZSTD');
  return rows;
}

function sha256 (file) {
  return new Promise((resolve, reject) => {
    const hash = createHash('sha256');
    fs.createReadStream(file).on('data', chunk => hash.update(chunk)).on('end', () => resolve(hash.digest('hex'))).on('error', reject);
  });
}

async function main () {
  const began = performance.now();
  const req = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const { pgUrl, out, spec, tenants, prefix = 'nsdemo', storageKeysNamespace, uuidHandling = true, level = 3 } = req;
  const shards = req.shards ?? 1;
  c.requireThat(spec.mode === 'synthetic-history-looping-2d-v2' && !spec.continuation && Number.isSafeInteger(spec.anchorUnixMs) &&
    spec.anchorUnixMs % c.STEP_MS === 0, 'SPEC');
  c.requireThat(Number.isSafeInteger(tenants) && tenants >= 2 && Number.isSafeInteger(shards) && shards >= 1, 'SIZE');
  c.requireThat(['core', 'deploy', 'harness'].every(key => PIN.test(req.source?.[key] || '')), 'SOURCE');
  const seeded = tenants - (spec.unseededTailTenants || 0);
  if (req.sets) c.checkSets(req.sets, tenants, spec.unseededTailTenants || 0);
  c.requireThat(seeded >= 1 && shards <= seeded, 'SEEDED_ROSTER');
  fs.mkdirSync(out, { recursive: false });
  const work = fs.mkdtempSync(path.join(out, '.work-'));
  const db = new Client({ connectionString: pgUrl, application_name: 'fixture-files-build' });
  await db.connect();
  const timings = {};
  try {
    const state = (await db.query(`SELECT current_setting('server_version') AS version, rolsuper FROM pg_roles WHERE rolname=current_user`)).rows[0];
    c.requireThat(state.rolsuper, 'BUILD_SUPERUSER');
    let t = performance.now();
    await install(db, pgUrl, prefix, storageKeysNamespace);
    timings.installSeconds = (performance.now() - t) / 1000;
    const ledgers = await c.ledgers(db, prefix, storageKeysNamespace);
    // The frozen catalogue, named by its checksums (the freeze notice's ledgers): the build refuses another image's catalogue.
    if (req.catalogue) c.requireThat(c.digest(Object.fromEntries(Object.entries(req.catalogue).sort())) === c.digest(Object.fromEntries(Object.entries(ledgers).sort())), 'CATALOGUE_PIN');
    const { bindings, domains } = await c.domains(db, prefix, storageKeysNamespace);
    const roster = c.roster(tenants);
    const tenantKeys = {};
    if (bindings.storageKeys) {
      // Keys 1..N in host order; the files carry them, so the restore needs no mapping.
      await db.query('INSERT INTO ' + c.relation(bindings.storageKeys, 'storage_tenant_keys') +
        ' (tenant_id) SELECT id FROM unnest($1::uuid[]) WITH ORDINALITY AS r(id, ord) ORDER BY ord', [roster.map(row => row.id)]);
      for (const row of (await db.query('SELECT tenant_id::text, tenant_key FROM ' +
        c.relation(bindings.storageKeys, 'storage_tenant_keys'))).rows) tenantKeys[row.tenant_id] = row.tenant_key;
      c.requireThat(roster.every(row => Number.isInteger(tenantKeys[row.id])), 'STORAGE_KEY_ROSTER');
    }
    t = performance.now();
    const seedRoles = req.seedRoles ?? null;
    c.requireThat(seedRoles === null || (Array.isArray(seedRoles) && seedRoles.length > 0 && seedRoles.every(r => typeof r === 'string')), 'SEED_ROLES');
    const job = { spec, tenants, seeded, stride: shards, out, work, prefix, storageKeysNamespace, uuidHandling, pgUrl, level, tenantKeys, seedRoles };
    const children = Array.from({ length: shards }, (_, shard) => {
      const file = path.join(work, 'job-' + shard + '.json');
      fs.writeFileSync(file, JSON.stringify({ ...job, shard }));
      const child = spawn(process.execPath, [path.join(__dirname, 'worker.cjs'), file], { stdio: ['ignore', 'inherit', 'inherit'] });
      return once(child, 'close').then(([code]) => code);
    });
    const codes = await Promise.all(children);
    c.requireThat(codes.every(code => code === 0), 'WORKER');
    timings.generateSeconds = (performance.now() - t) / 1000;
    const results = Array.from({ length: shards }, (_, shard) => JSON.parse(fs.readFileSync(path.join(work, 'shard-' + shard + '.json'), 'utf8')));
    const files = results.flatMap(r => r.files.map(f => ({ ...f, table: domains[f.domain].heap, columns: domains[f.domain].columns })));
    if (bindings.storageKeys) {
      const keys = c.relation(bindings.storageKeys, 'storage_tenant_keys'), labels = c.relation(bindings.storageKeys, 'storage_labels');
      files.push({ name: 'storage_tenant_keys.csv.zst', table: 'storage_tenant_keys', columns: ['tenant_id', 'tenant_key'],
        rows: await dump(db, 'SELECT tenant_id, tenant_key FROM ' + keys + ' ORDER BY tenant_key', path.join(out, 'storage_tenant_keys.csv.zst'), level) });
      files.push({ name: 'storage_labels.csv.zst', table: 'storage_labels', columns: ['tenant_id', 'label_key', 'kind', 'value'],
        rows: await dump(db, 'SELECT tenant_id, label_key, kind, value FROM ' + labels + ' ORDER BY label_key', path.join(out, 'storage_labels.csv.zst'), level) });
    }
    t = performance.now();
    for (const file of files) file.sha256 = await sha256(path.join(out, file.name));
    timings.checksumSeconds = (performance.now() - t) / 1000;
    const people = roster.map((row, ordinal) => {
      const merged = Object.assign({}, ...results.map(r => r.tenants[ordinal]).filter(Boolean));
      // A tenant left empty by seedRoles is not seeded: it has no clock floor or pending mark to move.
      return { ordinal, id: row.id, host: row.host, tenantKey: tenantKeys[row.id] ?? null, seeded: ordinal < seeded && merged.lastStamp != null,
        role: merged.role ?? 'unseeded', kind: merged.kind ?? null, lastStamp: merged.lastStamp ?? null, domains: merged.domains ?? {} };
    });
    const documents = Object.fromEntries(c.DOMAINS.map(d => [d, people.reduce((n, p) => n + (p.domains[d]?.count ?? 0), 0)]));
    for (const d of c.DOMAINS) {
      c.requireThat(documents[d] === files.filter(f => f.domain === d).reduce((n, f) => n + f.rows, 0), 'ROW_COUNT_' + d.toUpperCase());
    }
    const history = { ...spec };
    delete history.anchorUnixMs;
    const key = { generator: history, tenants, layout: { prefix, storageKeysNamespace: storageKeysNamespace || null,
      domains: Object.fromEntries(c.DOMAINS.map(d => [d, { columns: domains[d].columns, lean: domains[d].lean, sealed: domains[d].sealed, ordered: domains[d].ordered }])) },
    catalogue: ledgers, uuidHandling, ...(c.encoder() ? { encoder: c.encoder().VERSION } : {}),
    // A one-slice rehearsal (only these roles carry documents) is its own fixture, never the campaign's.
    ...(seedRoles ? { seedRoles } : {}) };
    const manifest = { version: 1, key, keySha256: c.digest(key), buildAnchorUnixMs: spec.anchorUnixMs, source: req.source,
      postgres: state.version, builtAt: new Date().toISOString(), shards, seededTenants: seeded, sets: req.sets ?? null, documents,
      files, tenants: people, buildSeconds: { ...timings, totalSeconds: (performance.now() - began) / 1000 } };
    fs.writeFileSync(path.join(out, 'MANIFEST.json'), JSON.stringify(manifest) + '\n');
    const sums = [...files.map(f => f.sha256 + '  ' + f.name), (await sha256(path.join(out, 'MANIFEST.json'))) + '  MANIFEST.json'];
    fs.writeFileSync(path.join(out, 'SHA256SUMS'), sums.join('\n') + '\n');
    fs.rmSync(work, { recursive: true });
    return { status: 'BUILT', keySha256: manifest.keySha256, manifestSha256: sums.at(-1).slice(0, 64), files: files.length, documents,
      postgres: state.version, buildSeconds: manifest.buildSeconds };
  } finally {
    await db.end();
  }
}

main().then(r => console.log(JSON.stringify(r)), error => {
  console.error(JSON.stringify({ status: 'FAILED', code: /^FIXTURE_FILES_/.test(error.message) ? error.message : (error.code || error.name), message: String(error.message).slice(0, 300) }));
  process.exitCode = 1;
});
