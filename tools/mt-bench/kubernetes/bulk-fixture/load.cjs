'use strict';

const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const { once } = require('node:events');
const fs = require('node:fs');
const { createInterface } = require('node:readline');
const { pipeline } = require('node:stream/promises');
const { Client } = require('/opt/app/node_modules/pg');
const { ObjectId } = require('/opt/app/node_modules/mongodb');
const { from: copyFrom } = require('pg-copy-streams');
const { catalogues, layout } = require('/opt/app/deploy/multitenant/config');
const { validateCatalogue } = require('/opt/app/lib/migrations/catalogue');
const { isOrderedCatalogue } = require('/opt/app/lib/storage/postgres-insertion-readiness');
const sealing = require('/opt/app/lib/storage/devicestatus-sealing');
const dsSeal = require('./devicestatus.cjs');
const scope = require('/opt/app/lib/storage/tenant-scope');
const intent = require('/opt/app/lib/storage/write-intent');
const { encodeDocument } = require('/opt/app/lib/storage/postgres-identity');
const writer = require('/opt/app/lib/writer-driven');
const readiness = require('/opt/app/lib/server/serve/role-readiness');

const DOMAINS = ['profile', 'entries', 'devicestatus', 'treatments'];
const TIME_KEYS = { entries: '"date"', devicestatus: 'created_at', treatments: 'created_at' };
const UUID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const name = value => '"' + value.replaceAll('"', '""') + '"';
const relation = (namespace, table) => name(namespace) + '.' + name(table);
const stepMs = 300000;

function requireThat (condition, code) {
  if (!condition) throw new Error('BULK_FIXTURE_' + code);
}

function input () {
  const config = JSON.parse(fs.readFileSync('/run/fixture/request.json', 'utf8'));
  const now = Date.now();
  const epoch = Math.floor(now / stepMs) * stepMs;
  const spec = { ...config.spec, anchorUnixMs: config.spec.anchorUnixMs ?? epoch };
  requireThat(spec.mode === 'synthetic-history-looping-2d-v2' && !spec.continuation &&
    Number.isSafeInteger(spec.anchorUnixMs) && spec.anchorUnixMs <= now &&
    spec.anchorUnixMs >= now - 3600000, 'CLINICAL_ANCHOR');
  requireThat(process.env.FIXTURE_NAMESPACE === config.namespace && config.namespace.startsWith('ns-synth-') &&
    /^[a-z][a-z0-9_]{0,23}$/.test(config.prefix), 'BINDING');
  requireThat(Array.isArray(config.roster) && config.roster.length >= 2 &&
    config.roster.every(id => typeof id === 'string' && UUID.test(id)) &&
    new Set(config.roster).size === config.roster.length, 'ROSTER');
  requireThat(config.roster.length - (spec.unseededTailTenants || 0) >= 2, 'SEEDED_ROSTER');
  const seeded = config.roster.length - (spec.unseededTailTenants || 0);
  const streams = config.streams ?? 1;
  requireThat(Number.isSafeInteger(streams) && streams >= 1 && streams <= seeded, 'STREAMS');
  return { ...config, spec, seeded, streams };
}

async function catalogueLayout (db, bindings, env) {
  const selected = catalogues(env);
  const ledgers = {};
  if (bindings.storageKeys) selected.storageKeys = require('/opt/app/lib/storage/lean-storage-keys').catalogue;
  for (const kind of [...DOMAINS, 'clock', 'control', 'eval_checkpoint', ...(bindings.storageKeys ? ['storageKeys'] : [])]) {
    const files = validateCatalogue(selected[kind]).map(({ name, checksum }) => ({ name, checksum }));
    const rows = (await db.query('SELECT name,checksum FROM ' + relation(bindings[kind], 'schema_migrations') +
      ' ORDER BY name COLLATE "C"')).rows;
    requireThat(digest(files) === digest(rows), 'CATALOGUE_' + kind.toUpperCase());
    ledgers[kind] = digest(rows);
  }
  const domains = {};
  for (const domain of DOMAINS) {
    const namespace = bindings[domain];
    const sealed = domain === 'devicestatus' && sealing.selected(selected[domain]);
    const lean = Boolean(bindings.storageKeys && ['entries', 'treatments'].includes(domain));
    const heap = relation(namespace, lean || sealed ? domain + '_rows' : domain);
    const ordered = isOrderedCatalogue(selected[domain]);
    const columns = lean
      ? ['tenant', ...require('/opt/app/lib/storage/lean-clinical-codec').columns[domain]
        .map(col => col === '_id' ? 'tagged_id' : col)]
      : ['tenant_id', 'id_kind', 'doc'];
    if (ordered) columns.push('insertion_ordinal');
    if (sealed) columns.push('day');
    const { rows } = await db.query(`SELECT attname, format_type(atttypid,atttypmod) AS type, attgenerated
      FROM pg_attribute WHERE attrelid=$1::regclass AND attnum>0 AND NOT attisdropped`, [heap]);
    const physical = new Map(rows.map(row => [row.attname, row]));
    const types = lean ? { tenant: 'integer', tagged_id: 'bytea', extras: 'jsonb' }
      : { tenant_id: 'uuid', id_kind: 'text', doc: 'jsonb' };
    requireThat(Object.entries(types).every(([col, type]) => physical.get(col)?.type === type) &&
      columns.every(col => physical.get(col)?.attgenerated === ''), 'RESTORE_LAYOUT_' + domain.toUpperCase());
    if (lean) {
      await require('/opt/app/lib/storage/lean-storage-binding').verify(db.query.bind(db), namespace, domain, bindings.storageKeys);
    }
    domains[domain] = { namespace, heap, table: relation(namespace, domain), columns, ordered, lean, sealed,
      tenantColumn: lean ? 'tenant' : 'tenant_id', timeKey: lean && domain === 'treatments' ? 'created_ms' : TIME_KEYS[domain] };
  }
  return { ledgers, domains };
}

function normalize (domain, tenant, docs, env) {
  if (domain === 'entries' || domain === 'treatments') {
    const step = intent.forCollection({}, domain, 'v1/internal', { env });
    requireThat(step.identifiers(docs).length === 0, 'IDENTIFIER');
    return scope.withTenant(tenant, () => step.plan({ op: 'create', form: 'batch', docs }).docs);
  }
  if (domain === 'devicestatus') {
    // The generator sends UTC timestamps and has no client-supplied status IDs.
    for (const doc of docs) doc.utcOffset = 0;
  }
  return docs;
}

function csv (fields) {
  return fields.map(field => {
    if (field === null) return '';
    return typeof field === 'number' ? field : '"' + field.replaceAll('"', '""') + '"';
  }).join(',') + '\n';
}

async function copyShard (db, domain, selection, cfg, floors, env, shard, signal, freeze = false) {
  const { heap, columns, ordered, namespace, lean, sealed, pack, tenantKeys } = selection;
  const began = performance.now();
  const byTenant = new Map();
  const child = spawn('python3', ['-B', '/opt/fixture/generate.py', domain], { stdio: ['pipe', 'pipe', 'inherit'] });
  const exited = once(child, 'close').catch(() => []);
  // The generator writes one domain for one tenant per line. The async stream
  // applies PostgreSQL backpressure before asking for the next tenant.
  child.stdin.on('error', () => child.kill());
  child.stdin.end(JSON.stringify({ spec: cfg.spec, tenants: cfg.roster.length, shard: [shard, cfg.streams] }));
  let documents = 0;
  let expected = shard;
  async function * data () {
    for await (const line of createInterface({ input: child.stdout, crlfDelay: Infinity })) {
      const record = JSON.parse(line);
      const tenant = cfg.roster[record.ordinal];
      requireThat(record.ordinal === expected && expected < cfg.seeded && tenant, 'GENERATOR_ORDER');
      expected += cfg.streams;
      const docs = normalize(domain, tenant, record.documents, env);
      const key = TIME_KEYS[domain];
      let first = null;
      let last = null;
      let ordinal = 0;
      const content = createHash('sha256');
      for (const doc of docs) {
        ordinal++;
        let event = key === '"date"' ? doc.date : doc.created_at;
        if (key) {
          requireThat(key === '"date"' ? Number.isSafeInteger(event) : Number.isFinite(Date.parse(event)), 'CLINICAL_TIME');
          if (lean && domain === 'treatments') event = Date.parse(event);
          if (first === null || event < first) first = event;
          if (last === null || event > last) last = event;
        }
        if (doc._id === undefined) doc._id = new ObjectId(digest([cfg.spec.seed, record.ordinal, domain, ordinal]).slice(0, 24));
        content.update(JSON.stringify(doc) + '\n');
        const stamp = floors.get(tenant) + 1;
        floors.set(tenant, stamp);
        doc.srvCreated = doc.srvModified = stamp;
        if (!lean) {
          const row = encodeDocument(doc);
          const fields = [tenant, row.id_kind, JSON.stringify(row.doc)];
          if (ordered) fields.push(ordinal);
          if (sealed) fields.push(dsSeal.dayOf(doc.created_at));
          yield csv(fields);
        }
      }
      if (lean) {
        const packed = await pack(tenant, docs);
        requireThat(packed.length === docs.length, 'LEAN_COPY_ROWS');
        for (const row of packed) {
          row.tenant = tenantKeys.get(tenant);
          row.extras = row.extras === null ? null : JSON.stringify(row.extras);
          yield csv(columns.map(col => row[col]));
        }
      }
      documents += ordinal;
      byTenant.set(tenant, { count: ordinal, first, last, role: record.role, kind: record.kind,
        content: content.digest('hex') });
    }
    const [code] = await exited;
    requireThat(code === 0 && expected >= cfg.seeded, 'GENERATOR');
  }
  try {
    const copy = db.query(copyFrom('COPY ' + heap + ' (' + columns.map(name).join(',') +
      ') FROM STDIN WITH (FORMAT csv' + (freeze ? ', FREEZE true' : '') + ')'));
    await pipeline(data(), copy, { signal });
    requireThat(copy.rowCount === documents, 'COPY_COUNT');
  } finally {
    if (child.exitCode === null) child.kill();
    await exited;
  }
  const copySeconds = (performance.now() - began) / 1000;
  if (ordered) {
    const ids = [...byTenant.keys()];
    const counts = ids.map(id => byTenant.get(id).count);
    const changed = await db.query(`INSERT INTO ${relation(namespace, 'tenant_insertion_ordinal')} AS current
      (tenant_id,last_ordinal) SELECT id,n FROM unnest($1::uuid[],$2::bigint[]) AS seed(id,n) WHERE n>0
      ON CONFLICT (tenant_id) DO UPDATE SET last_ordinal=excluded.last_ordinal WHERE current.last_ordinal=0`, [ids, counts]);
    requireThat(changed.rowCount === counts.filter(n => n > 0).length, 'ORDINAL_FLOOR');
  }
  return { byTenant, documents, copySeconds };
}

async function copyDomain (connect, domain, selection, cfg, floors, env) {
  const began = performance.now();
  const cancel = new AbortController();
  let failure;
  const shards = await Promise.allSettled(Array.from({ length: cfg.streams }, async (_, shard) => {
    const stream = connect();
    try {
      await stream.connect();
      await stream.query('BEGIN');
      await stream.query("SET LOCAL search_path=pg_catalog; SET LOCAL lock_timeout='5s'");
      const result = await copyShard(stream, domain, selection, cfg, floors, env, shard, cancel.signal);
      await stream.query('COMMIT');
      return result;
    } catch (error) {
      failure ??= error;
      cancel.abort();
      throw error;
    } finally {
      await stream.end();
    }
  }));
  const byTenant = new Map();
  let documents = 0;
  for (const shard of shards) {
    if (shard.status === 'rejected') throw failure ?? shard.reason;
    for (const [tenant, record] of shard.value.byTenant) byTenant.set(tenant, record);
    documents += shard.value.documents;
  }
  requireThat(byTenant.size === cfg.seeded && documents > 0, 'COPY_COUNT');
  return { byTenant, documents, copySeconds: (performance.now() - began) / 1000,
    shards: shards.map(({ value }) => ({ tenants: value.byTenant.size, documents: value.documents,
      copySeconds: value.copySeconds })) };
}

async function prepareStorageKeys (db, namespace, roster) {
  const keys = relation(namespace, 'storage_tenant_keys');
  await db.query('INSERT INTO ' + keys + ' (tenant_id) SELECT id FROM unnest($1::uuid[]) AS roster(id)' +
    ' ON CONFLICT (tenant_id) DO NOTHING', [roster]);
  const { rows } = await db.query('SELECT tenant_id::text,tenant_key FROM ' + keys);
  const mapped = new Map(rows.map(row => [row.tenant_id, row.tenant_key]));
  requireThat(mapped.size === roster.length && roster.every(tenant => Number.isInteger(mapped.get(tenant))), 'STORAGE_KEY_ROSTER');
  return mapped;
}

async function copyFrozenDomains (db, connect, domains, storageKeysNamespace, tenantKeys, cfg, floors, env) {
  // The tenant keys are already committed. A second connection interns labels
  // while the load connection is busy with COPY in the disposable database.
  const dictionary = connect();
  const leanWrite = require('/opt/app/lib/storage/lean-clinical-write');
  const results = {};
  await dictionary.connect();
  try {
    for (const domain of DOMAINS) {
      const selection = domains[domain];
      if (selection.lean) {
        const { payload } = leanWrite(dictionary, domain, { namespace: selection.namespace, storageKeysNamespace });
        selection.pack = async (tenant, docs) => {
          await dictionary.query("SELECT set_config('app.current_tenant_id',$1,false)", [tenant]);
          return JSON.parse(await payload(docs));
        };
        selection.tenantKeys = tenantKeys;
      }
      await db.query('BEGIN');
      await db.query("SET LOCAL search_path=pg_catalog; SET LOCAL lock_timeout='5s'");
      await db.query('LOCK TABLE ' + selection.heap + ' IN ACCESS EXCLUSIVE MODE');
      requireThat(!(await db.query('SELECT 1 FROM ' + selection.heap + ' LIMIT 1')).rowCount, 'NONEMPTY_' + domain.toUpperCase());
      // A fresh, empty heap truncated in this transaction admits COPY FREEZE.
      await db.query('TRUNCATE ' + selection.heap);
      // COPY FREEZE is refused on a partitioned table; its partitions are still truncated in this transaction, so
      // the minimal-WAL skip applies.
      const loaded = await copyShard(db, domain, selection, cfg, floors, env, 0, undefined, !selection.sealed);
      requireThat(loaded.documents > 0, 'COPY_COUNT');
      await db.query('COMMIT');
      results[domain] = { ...loaded, freeze: !selection.sealed, shards: [{ tenants: loaded.byTenant.size,
        documents: loaded.documents, copySeconds: loaded.copySeconds }] };
    }
  } finally {
    await dictionary.end();
  }
  return results;
}

async function secondaryIndexes (db, heap) {
  return (await db.query(`SELECT indexrelid::regclass::text AS name, pg_get_indexdef(indexrelid) AS ddl
    FROM pg_index WHERE indrelid=$1::regclass AND indisvalid AND indisready AND NOT indisunique
      AND NOT indisreplident AND NOT indisclustered ORDER BY indexrelid`, [heap])).rows;
}

async function witness (db, domain, selection, loaded, roster, storageKeysNamespace) {
  const key = selection.timeKey;
  const scoped = selection.tenantColumn + '=' + (selection.lean ? 'k.tenant_key' : 'b.id');
  const edge = order => `(SELECT ${key}::text FROM ${selection.heap}
    WHERE ${scoped} AND ${key} IS NOT NULL ORDER BY ${key} ${order} LIMIT 1)`;
  const rosterBinding = selection.lean
    ? ' LEFT JOIN ' + relation(storageKeysNamespace, 'storage_tenant_keys') + ' k ON k.tenant_id=b.id' : '';
  const input = `SELECT b.id,d.n${key ? ', ' + edge('ASC') + ' AS first, ' + edge('DESC') + ' AS last' : ''}
    FROM unnest($1::uuid[]) WITH ORDINALITY AS b(id,ord)${rosterBinding} CROSS JOIN LATERAL
      (SELECT count(*)::int AS n FROM ${selection.heap} WHERE ${scoped}) d ORDER BY b.ord`;
  const result = await db.query(input, [roster]);
  const measured = [];
  for (const row of result.rows) {
    const want = loaded.byTenant.get(row.id) || { count: 0, first: null, last: null, role: 'unseeded' };
    const cast = domain === 'entries' || selection.lean ? val => val === null ? null : Number(val) : val => val;
    requireThat(row.n === want.count && (!key || (cast(row.first) === want.first && cast(row.last) === want.last)),
      'WITNESS_' + domain.toUpperCase());
    measured.push({ count: row.n, first: want.first, last: want.last, role: want.role, kind: want.kind });
  }
  const plan = (await db.query('EXPLAIN (FORMAT JSON) ' + input, [roster])).rows[0]['QUERY PLAN'][0].Plan;
  function indexes (node) {
    return [...(node['Index Name'] ? [node['Index Name']] : []), ...(node.Plans || []).flatMap(indexes)];
  }
  const used = [...new Set(indexes(plan))];
  requireThat(used.length > 0 && (!selection.lean || used.some(index => index.startsWith(domain + '_'))), 'INDEX_WITNESS_' + domain.toUpperCase());
  return { sha256: digest(measured), contentSha256: digest(roster.map(id => loaded.byTenant.get(id)?.content ?? null)),
    indexes: used, witnesses: measured.length,
    deep: measured.flatMap((row, ordinal) => row.role === 'deep' ? [{ ordinal, ...row }] : []) };
}

async function servingWitness (db, connectionString, entries, roster) {
  await readiness.identity({ connectionString }, 'api');
  const serving = new Client({ connectionString, connectionTimeoutMillis: 5000 });
  await serving.connect();
  try {
    const [target, other] = roster;
    const keys = [target, other];
    const query = `SELECT tenant_id::text AS tenant,count(*)::int AS n FROM ${entries.table}
      WHERE tenant_id=ANY($1::uuid[]) GROUP BY tenant_id ORDER BY tenant_id`;
    const admin = (await db.query(query, [keys])).rows;
    requireThat(admin.length === 2 && admin.every(row => row.n > 0), 'ISOLATION_WITNESS_EMPTY');
    requireThat(!(await serving.query(query, [keys])).rowCount, 'ISOLATION_UNBOUND');
    for (const tenant of keys) {
      await serving.query('BEGIN READ ONLY');
      await serving.query("SELECT set_config('app.current_tenant_id',$1,true)", [tenant]);
      const actual = (await serving.query(query, [keys])).rows;
      const expected = admin.find(row => row.tenant === tenant);
      requireThat(actual.length === 1 && actual[0].tenant === tenant && actual[0].n === expected.n, 'ISOLATION_SCOPE');
      const foreign = await serving.query('SELECT 1 FROM ' + entries.table + ' WHERE tenant_id=$1 LIMIT 1',
        [tenant === target ? other : target]);
      requireThat(foreign.rowCount === 0, 'ISOLATION_FOREIGN');
      await serving.query('COMMIT');
    }
    return { login: 'api', unboundRows: 0, scopes: 2, foreignRows: 0, populatedControl: true };
  } finally {
    await serving.end();
  }
}

async function main () {
  scope.setTenancyMode('multi');
  const cfg = input();
  const start = performance.now();
  const host = 'postgres';
  const database = 'nightscout_compose_test';
  const servingUrl = fs.readFileSync('/run/fixture-serving/ns_api_pg', 'utf8').trim();
  const target = new URL(servingUrl);
  requireThat(target.hostname === host && target.pathname === '/' + database, 'SERVING_TARGET');
  const password = fs.readFileSync('/run/fixture-admin/postgres-password', 'utf8').trim();
  const connect = () => new Client({ host, database, user: 'postgres', application_name: 'nightscout-bulk-fixture',
    connectionTimeoutMillis: 5000, password });
  const db = connect();
  await db.connect();
  try {
    const state = (await db.query(`SELECT current_setting('data_checksums') AS checksums,
      current_setting('server_version') AS version, current_setting('wal_level') AS wal_level,
      rolsuper FROM pg_roles WHERE rolname=current_user`)).rows[0];
    requireThat(state.rolsuper && state.checksums === 'on', 'BUILDER_IDENTITY_OR_CHECKSUMS');
    const { rows: [lock] } = await db.query("SELECT pg_try_advisory_lock(hashtext('nightscout-bulk-fixture')) AS held");
    requireThat(lock.held, 'BUILD_LOCK');
    await db.query('BEGIN');
    await db.query("SET LOCAL search_path=pg_catalog; SET LOCAL lock_timeout='5s'");
    const deployEnv = { ...process.env, NS_STORAGE_KEYS_NAMESPACE: cfg.storageKeysNamespace };
    const bindings = layout(cfg.prefix, deployEnv).namespaces;
    requireThat(bindings.storageKeys === cfg.storageKeysNamespace, 'STORAGE_KEYS_BINDING');
    const freeze = Boolean(bindings.storageKeys);
    requireThat(!freeze || (state.wal_level === 'minimal' && cfg.streams === 1), 'LEAN_COPY_MODE');
    const selected = await catalogueLayout(db, bindings, deployEnv);
    const clock = relation(bindings.clock, 'tenant_write_clock');
    const lifecycle = relation(bindings.control, 'tenant_lifecycle_windows');
    const pending = writer.binding({ namespace: bindings.eval_checkpoint, consumer: cfg.consumer });
    const rosterIds = new Set(cfg.roster);
    const active = (await db.query('SELECT tenant_id::text FROM ' + lifecycle + " WHERE phase='active'")).rows;
    requireThat(active.length === cfg.roster.length && active.every(row => rosterIds.has(row.tenant_id)), 'ACTIVE_ROSTER');
    const clocks = (await db.query('SELECT tenant_id::text,last_stamp FROM ' + clock +
      ' WHERE tenant_id=ANY($1::uuid[]) ORDER BY tenant_id FOR UPDATE', [cfg.roster])).rows;
    requireThat(clocks.length === cfg.roster.length, 'CLOCK_ROSTER');
    const original = new Map(clocks.map(row => [row.tenant_id, Number(row.last_stamp)]));
    const floors = new Map(clocks.map(row => [row.tenant_id, Math.max(original.get(row.tenant_id), cfg.spec.anchorUnixMs)]));
    const results = {};
    const env = { uuidHandling: cfg.uuidHandling };
    const savedIndexes = {};
    for (const domain of DOMAINS) {
      const pick = selected.domains[domain];
      await db.query('LOCK TABLE ' + pick.heap + ' IN ACCESS EXCLUSIVE MODE');
      requireThat(!(await db.query('SELECT 1 FROM ' + pick.heap + ' LIMIT 1')).rowCount, 'NONEMPTY_' + domain.toUpperCase());
      savedIndexes[domain] = await secondaryIndexes(db, pick.heap);
      for (const index of savedIndexes[domain]) await db.query('DROP INDEX ' + index.name);
      if (pick.ordered) await db.query('ALTER TABLE ' + pick.heap + ' DISABLE TRIGGER tenant_insertion_allocate');
    }
    const tenantKeys = freeze ? await prepareStorageKeys(db, bindings.storageKeys, cfg.roster) : null;
    await db.query('COMMIT');
    // Sealed device status: the daily partitions exist before the COPY (the core's own job makes them).
    for (const domain of DOMAINS) {
      if (selected.domains[domain].sealed) {
        await dsSeal.ensurePartitions(db, selected.domains[domain].namespace);
      }
    }
    const loads = freeze
      ? await copyFrozenDomains(db, connect, selected.domains, bindings.storageKeys, tenantKeys, cfg, floors, env)
      : {};
    if (!freeze) {
      for (const domain of DOMAINS) {
        loads[domain] = await copyDomain(connect, domain, selected.domains[domain], cfg, floors, env);
      }
    }
    await db.query('BEGIN');
    await db.query("SET LOCAL search_path=pg_catalog; SET LOCAL lock_timeout='5s'");
    for (const domain of DOMAINS) {
      const pick = selected.domains[domain];
      const loaded = loads[domain];
      const indexes = savedIndexes[domain];
      if (pick.ordered) await db.query('ALTER TABLE ' + pick.heap + ' ENABLE TRIGGER tenant_insertion_allocate');
      const rebuilding = performance.now();
      for (const index of indexes) await db.query(index.ddl);
      const indexSeconds = (performance.now() - rebuilding) / 1000;
      await db.query('ANALYZE ' + pick.heap);
      // The day the COPY supplied must be the one the core's SQL function computes.
      if (pick.sealed) requireThat(await dsSeal.verifyDays(db, pick.namespace, pick.heap) === 0, 'DEVICESTATUS_DAY');
      results[domain] = { documents: loaded.documents, ...(loaded.freeze === undefined ? {} : { freeze: loaded.freeze }), copySeconds: loaded.copySeconds, rebuiltIndexes: indexes.length,
        indexSeconds, shards: loaded.shards, ...(await witness(db, domain, pick, loaded, cfg.roster, bindings.storageKeys)) };
    }
    const ids = cfg.roster.slice(0, cfg.seeded);
    const updated = await db.query(`UPDATE ${clock} c SET last_stamp=f.stamp
      FROM unnest($1::uuid[],$2::bigint[],$3::bigint[]) f(id,stamp,prior)
      WHERE c.tenant_id=f.id AND c.last_stamp=f.prior`, [ids, ids.map(id => floors.get(id)), ids.map(id => original.get(id))]);
    requireThat(updated.rowCount === ids.length, 'CLOCK_FLOOR');
    const pendingAtMs = Date.now();
    for (const id of ids) await writer.mark(db.query.bind(db), pending, id, { floor: floors.get(id), at: pendingAtMs });
    await db.query('COMMIT');
    // The core's seal job, after the load: every row stays readable exactly once, hot or sealed.
    for (const domain of DOMAINS) {
      const pick = selected.domains[domain];
      if (!pick.sealed) continue;
      const owner = new URL('postgres://' + host + '/' + database);
      owner.username = 'postgres'; owner.password = password;
      const job = await dsSeal.seal({ ownerConnectionString: owner.toString(), connectionString: servingUrl, namespace: pick.namespace });
      const census = await dsSeal.census(db, pick.namespace, pick.heap);
      requireThat(census.hot + census.sealedDocuments === loads[domain].documents, 'DEVICESTATUS_SEAL_CENSUS');
      results[domain].seal = { tenants: job.tenants, sealed: job.sealed, partitionsCreated: job.created.length,
        partitionsDropped: job.dropped.length, ...census };
    }
    const isolation = await servingWitness(db, servingUrl, selected.domains.entries, cfg.roster);
    return { version: 1, status: 'LOADED', streams: cfg.streams, history: cfg.spec, tenants: cfg.roster.length, seededTenants: ids.length,
      source: cfg.source, postgres: state.version, dataChecksums: state.checksums, catalogue: selected.ledgers, collections: results,
      ...(freeze ? { storageKeysNamespace: bindings.storageKeys, walLevel: state.wal_level, copyFreeze: true } : {}),
      documents: Object.values(results).reduce((sum, row) => sum + row.documents, 0),
      isolation, pendingAtMs, loadSeconds: (performance.now() - start) / 1000 };
  } finally {
    // A failed build leaves the disposable database ineligible for reuse.
    await db.end();
  }
}

main().then(record => console.log(JSON.stringify(record)), error => {
  // PostgreSQL's detail/context can include an entire synthetic COPY row.
  const code = /^BULK_FIXTURE_[A-Z_]+$/.test(error.message) ? error.message : error.code || error.name;
  console.error(JSON.stringify({ status: 'FAILED', code, constraint: error.constraint }));
  process.exitCode = 1;
});
