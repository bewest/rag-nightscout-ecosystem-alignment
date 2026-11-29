'use strict';
// One build shard: generate every domain for the tenants start, start+stride, ... and write one compressed CSV file per
// domain in the target heap's column order. The rows are what the product writes: the v1/internal write step normalizes
// entries and treatments, and the core's lean packer encodes them and interns their labels in the build database.
const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const { once } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const { createInterface } = require('node:readline');
const c = require('./common.cjs');

const { Client } = c.app('node_modules/pg');
const { ObjectId } = c.app('node_modules/mongodb');
const scope = c.app('lib/storage/tenant-scope');
const intent = c.app('lib/storage/write-intent');
const { encodeDocument } = c.app('lib/storage/postgres-identity');
const dayOf = require('./day.cjs');
const shift = require('./shift.cjs');
const GENERATOR = process.env.FIXTURE_GENERATOR || path.join(__dirname, 'generate.py');

function normalize (domain, tenant, docs, env) {
  if (domain === 'entries' || domain === 'treatments') {
    const step = intent.forCollection({}, domain, 'v1/internal', { env });
    c.requireThat(step.identifiers(docs).length === 0, 'IDENTIFIER');
    return scope.withTenant(tenant, () => step.plan({ op: 'create', form: 'batch', docs }).docs);
  }
  // The generator sends UTC timestamps and has no client-supplied status IDs.
  if (domain === 'devicestatus') for (const doc of docs) doc.utcOffset = 0;
  return docs;
}

// zstd as a child process with backpressure; resolves to the file's row count when it has exited cleanly.
function compressed (file, level) {
  const child = spawn('zstd', ['-q', '-f', '-T1', '-' + level, '-o', file], { stdio: ['pipe', 'ignore', 'inherit'] });
  const exited = once(child, 'close');
  let rows = 0;
  return {
    async write (text) {
      rows++;
      if (!child.stdin.write(text)) await once(child.stdin, 'drain');
    },
    async end () {
      child.stdin.end();
      const [code] = await exited;
      c.requireThat(code === 0, 'ZSTD');
      return rows;
    }
  };
}

// Every in-window number the restore will not move must be a known non-time field; otherwise a restored fixture would
// keep a stale time. Times in canonical ISO text are moved whatever their key, so they need no list.
const NOT_TIME = new Set(['pumpId']);
function audit (doc, inside) {
  const stack = [[doc, null]];
  while (stack.length) {
    const [value, key] = stack.pop();
    if (value !== null && typeof value === 'object') {
      for (const [k, v] of Object.entries(value)) stack.push([v, Array.isArray(value) ? null : k]);
    } else if (typeof value === 'number' && inside(value) && !shift.NUMERIC.has(key) && !NOT_TIME.has(key)) {
      throw new Error('FIXTURE_FILES_UNMOVED_TIME_FIELD');
    }
  }
}

// One tenant's rows from the core's catalogue encoder. Labels are allocated in the build database first (the encoder's
// ctx.label is synchronous), the unique keys are checked, and every value is written as COPY text for its column type.
async function encodeTenant (db, pick, heap, enc, tenant, tenantKey, storageKeysNamespace, docs, seen) {
  const wanted = new Map();
  const collect = { tenantKey, label: (kind, value) => { wanted.set(kind + '\0' + value, [kind, value]); return 1; } };
  for (const doc of docs) heap.encode(doc, collect);
  const keys = new Map();
  if (wanted.size) {
    const rows = [...wanted.values()];
    const made = await db.query('INSERT INTO ' + c.relation(storageKeysNamespace, 'storage_labels') + ' (tenant_id, kind, value) ' +
      'SELECT $1, k, v FROM unnest($2::text[], $3::text[]) AS x(k, v) ON CONFLICT DO NOTHING RETURNING kind, value, label_key',
    [tenant, rows.map(r => r[0]), rows.map(r => r[1])]);
    for (const row of made.rows) keys.set(row.kind + '\0' + row.value, row.label_key);
    if (keys.size < wanted.size) {
      const known = await db.query('SELECT kind, value, label_key FROM ' + c.relation(storageKeysNamespace, 'storage_labels') + ' WHERE tenant_id=$1', [tenant]);
      for (const row of known.rows) keys.set(row.kind + '\0' + row.value, row.label_key);
    }
  }
  const context = { tenantKey, label: (kind, value) => keys.get(kind + '\0' + value) };
  const entries = docs.map(doc => ({ doc, values: heap.encode(doc, context) }));
  c.checkUnique(heap.table, pick.columns, enc.UNIQUE_KEYS[heap.table] || [], entries, seen);
  return entries.map(({ values }) => c.csv(values.map((value, i) => c.csvValue(value, pick.types[pick.columns[i]]))));
}

async function main () {
  scope.setTenancyMode('multi');
  const job = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const { spec, tenants, seeded, shard, stride, out, prefix, storageKeysNamespace, uuidHandling, pgUrl, level } = job;
  const roster = c.roster(tenants).map(row => row.id);
  const tenantKeys = new Map(Object.entries(job.tenantKeys));
  const { inside } = shift.mover({ shiftMs: 0, srvShiftMs: 0, buildAnchorUnixMs: spec.anchorUnixMs });
  const db = new Client({ connectionString: pgUrl, application_name: 'fixture-files-build-' + shard });
  await db.connect();
  const result = { shard, files: [], tenants: {} };
  try {
    const { domains } = await c.domains(db, prefix, storageKeysNamespace);
    const leanWrite = c.app('lib/storage/lean-clinical-write');
    const enc = c.encoder();
    const env = { uuidHandling };
    const floors = new Map();
    for (const domain of c.DOMAINS) {
      const pick = domains[domain];
      const pack = pick.lean && !pick.encoded ? leanWrite(db, domain, { namespace: pick.namespace, storageKeysNamespace }).payload : null;
      const file = domain + '.' + String(shard).padStart(3, '0') + '.csv.zst';
      const sink = compressed(path.join(out, file), level);
      const child = spawn('python3', ['-B', GENERATOR, domain], { stdio: ['pipe', 'pipe', 'inherit'] });
      const exited = once(child, 'close');
      child.stdin.end(JSON.stringify({ spec, tenants, shard: [shard, stride], ...(job.seedRoles ? { seedRoles: job.seedRoles } : {}) }));
      let expected = shard;
      const timeKey = c.TIME_KEYS[domain];
      // One tenant may arrive in parts (generate.py PART); its counters, content digest and unique keys span the parts.
      let at = null;
      for await (const line of createInterface({ input: child.stdout, crlfDelay: Infinity })) {
        const record = JSON.parse(line);
        const part = record.part ?? 0, final = record.final ?? true;
        if (part === 0) {
          c.requireThat(at === null && record.ordinal === expected && expected < seeded && roster[record.ordinal], 'GENERATOR_ORDER');
          expected += stride;
          at = { tenant: roster[record.ordinal], ordinal: record.ordinal, part: 0, first: null, last: null, count: 0,
            content: createHash('sha256'), seen: new Map() };
        } else {
          c.requireThat(at !== null && record.ordinal === at.ordinal && part === at.part + 1, 'GENERATOR_ORDER');
          at.part = part;
        }
        const tenant = at.tenant;
        const docs = normalize(domain, tenant, record.documents, env);
        const encodedDocs = [];
        for (const doc of docs) {
          const ordinal = ++at.count;
          let event = timeKey === '"date"' ? doc.date : doc.created_at;
          if (timeKey) {
            c.requireThat(timeKey === '"date"' ? Number.isSafeInteger(event) : Number.isFinite(Date.parse(event)), 'CLINICAL_TIME');
            if (pick.lean && domain === 'treatments') event = Date.parse(event);
            if (at.first === null || event < at.first) at.first = event;
            if (at.last === null || event > at.last) at.last = event;
          }
          audit(doc, inside);
          if (doc._id === undefined) doc._id = new ObjectId(c.digest([spec.seed, record.ordinal, domain, ordinal]).slice(0, 24));
          at.content.update(JSON.stringify(doc) + '\n');
          // Server stamps count up from the build anchor; the restore moves them above the commissioned clocks.
          const stamp = (floors.get(tenant) ?? spec.anchorUnixMs) + 1;
          floors.set(tenant, stamp);
          doc.srvCreated = doc.srvModified = stamp;
          if (pick.encoded) {
            encodedDocs.push(doc);
          } else if (!pick.lean) {
            const row = encodeDocument(doc);
            const fields = [tenant, row.id_kind, JSON.stringify(row.doc)];
            if (pick.sealed) fields.push(dayOf(doc.created_at));
            await sink.write(c.csv(fields));
          }
        }
        if (pick.encoded) {
          for (const line of await encodeTenant(db, pick, enc.heaps[domain], enc, tenant, tenantKeys.get(tenant), storageKeysNamespace, encodedDocs, at.seen)) {
            await sink.write(line);
          }
        } else if (pick.lean && docs.length) {
          await db.query("SELECT set_config('app.current_tenant_id',$1,false)", [tenant]);
          const packed = JSON.parse(await pack(docs));
          c.requireThat(packed.length === docs.length, 'LEAN_ROWS');
          for (const row of packed) {
            row.tenant = tenantKeys.get(tenant);
            row.extras = row.extras === null ? null : JSON.stringify(row.extras);
            await sink.write(c.csv(pick.columns.map(col => row[col])));
          }
        }
        if (final) {
          const entry = result.tenants[record.ordinal] ??= { role: record.role, kind: record.kind, domains: {} };
          entry.domains[domain] = { count: at.count, first: at.first, last: at.last, content: at.content.digest('hex') };
          at = null;
        }
      }
      c.requireThat(at === null, 'GENERATOR_ORDER');
      const [code] = await exited;
      c.requireThat(code === 0 && expected >= seeded, 'GENERATOR');
      const rows = await sink.end();
      result.files.push({ name: file, domain, shard, rows });
    }
    for (const [tenant, stamp] of floors) result.tenants[roster.indexOf(tenant)].lastStamp = stamp;
  } finally {
    await db.end();
  }
  fs.writeFileSync(path.join(job.work, 'shard-' + shard + '.json'), JSON.stringify(result));
}

main().catch(error => {
  console.error(JSON.stringify({ status: 'FAILED', shard: process.argv[2], code: /^FIXTURE_FILES_/.test(error.message) ? error.message : (error.code || error.name), message: String(error.message).slice(0, 300) }));
  process.exitCode = 1;
});
