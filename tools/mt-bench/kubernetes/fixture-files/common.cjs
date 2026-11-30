'use strict';
// Shared by the offline build and the restore: the selected catalogue's physical layout, its ledgers, and the CSV form.
const { createHash } = require('node:crypto');

const APP = process.env.FIXTURE_APP_ROOT || '/opt/app';
const app = name => require(APP + '/' + name);
const DOMAINS = ['profile', 'entries', 'devicestatus', 'treatments'];
const TIME_KEYS = { entries: '"date"', devicestatus: 'created_at', treatments: 'created_at' };
const STEP_MS = 300000;
const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const name = value => '"' + value.replaceAll('"', '""') + '"';
const relation = (namespace, table) => name(namespace) + '.' + name(table);

function requireThat (condition, code) {
  if (!condition) throw new Error('FIXTURE_FILES_' + code);
}

function csv (fields) {
  return fields.map(field => {
    if (field === null || field === undefined) return '';
    return typeof field === 'number' ? field : '"' + String(field).replaceAll('"', '""') + '"';
  }).join(',') + '\n';
}

function deployEnv (storageKeysNamespace) {
  return { ...process.env, NS_STORAGE_KEYS_NAMESPACE: storageKeysNamespace || '' };
}

// The deploy plan's selection, plus the lean key catalogue when the layout names one (deploy bootstrap.js migrate).
function selection (prefix, storageKeysNamespace) {
  const plan = app('deploy/multitenant/config');
  const env = deployEnv(storageKeysNamespace);
  const bindings = plan.layout(prefix, env).namespaces;
  requireThat((bindings.storageKeys || null) === (storageKeysNamespace || null), 'STORAGE_KEYS_BINDING');
  const catalogues = plan.catalogues(env);
  if (bindings.storageKeys) catalogues.storageKeys = app('lib/storage/lean-storage-keys').catalogue;
  return { bindings, catalogues };
}

const LEDGER_KINDS = keys => [...DOMAINS, 'clock', 'control', 'eval_checkpoint', ...(keys ? ['storageKeys'] : [])];

// The catalogue key: each selected kind's schema_migrations (name, checksum), checked against the source catalogue.
async function ledgers (db, prefix, storageKeysNamespace) {
  const { validateCatalogue } = app('lib/migrations/catalogue');
  const { bindings, catalogues } = selection(prefix, storageKeysNamespace);
  const out = {};
  for (const kind of LEDGER_KINDS(bindings.storageKeys)) {
    const files = validateCatalogue(catalogues[kind]).map(({ name, checksum }) => ({ name, checksum }));
    const rows = (await db.query('SELECT name,checksum FROM ' + relation(bindings[kind], 'schema_migrations') +
      ' ORDER BY name COLLATE "C"')).rows;
    requireThat(digest(files) === digest(rows), 'CATALOGUE_' + kind.toUpperCase());
    out[kind] = digest(rows);
  }
  return out;
}

// The core's catalogue encoder (S0-encoder, lib/storage/catalogue-encoder.js), when the application image carries one:
// per heap `{ table, heap(namespace), columns, encode(doc, ctx) }`. The builder writes its output by column name, so a
// catalogue change moves the fixture with the encoder and needs no hand-written layout here. An image without it keeps the
// layout below (the round-3 base).
function encoder () {
  try { return app('lib/storage/catalogue-encoder'); } catch (error) {
    if (error.code === 'MODULE_NOT_FOUND' && /catalogue-encoder/.test(error.message)) return null;
    throw error;
  }
}

// The heap's COPY columns in physical order: not dropped, not generated, not identity. They must be exactly the encoder's.
function checkEncoderColumns (physical, wanted, domain) {
  requireThat(Array.isArray(physical) && Array.isArray(wanted) && physical.length === wanted.length &&
    physical.every((name, i) => name === wanted[i]), 'ENCODER_COLUMNS_' + domain.toUpperCase());
}

// One encoder value as COPY ... FORMAT csv text for its PostgreSQL column type.
function arrayText (items, quote) { return '{' + items.map(item => item === null ? 'NULL' : quote(item)).join(',') + '}'; }
function csvValue (value, type) {
  if (value === null || value === undefined) return null;
  if (Buffer.isBuffer(value)) return '\\x' + value.toString('hex');
  if (Array.isArray(value)) {
    return type === 'bytea[]' ? arrayText(value, item => '"\\\\x' + item.toString('hex') + '"')
      : arrayText(value, item => '"' + String(item).replaceAll('\\', '\\\\').replaceAll('"', '\\"') + '"');
  }
  if (type === 'jsonb') return JSON.stringify(value);
  return value;
}

// Each heap's published unique keys, checked on one tenant's rows before they are written. `entries` is [{ values, doc }].
// A key with a `where` predicate on identifier skips an absent or empty identifier; `nullsDistinct` skips a null part; a
// trigger key (device status) is checked on the document's own `_id` and identifier.
// SEEN (optional) carries the tuples of earlier parts of the same tenant, so a tenant written in parts is checked whole.
function checkUnique (table, columns, keys, entries, seenByKey = new Map()) {
  const tenantFree = key => key.columns.filter(name => name !== 'tenant');
  for (const [index, key] of keys.entries()) {
    if (!seenByKey.has(index)) seenByKey.set(index, new Set());
    const seen = seenByKey.get(index);
    for (const { values, doc } of entries) {
      const part = name => {
        const at = columns.indexOf(name);
        if (at >= 0) return Buffer.isBuffer(values[at]) ? values[at].toString('hex') : values[at];
        if (name === 'object_id') return String(doc._id);
        if (name === 'identifier') return doc.identifier ?? null;
        throw new Error('FIXTURE_FILES_UNIQUE_KEY_COLUMN');
      };
      const tuple = tenantFree(key).map(part);
      const at = tenantFree(key).indexOf('identifier');
      if (at >= 0 && (key.where || key.trigger) && (tuple[at] === null || tuple[at] === '')) continue;
      if (key.nullsDistinct && tuple.some(x => x === null)) continue;
      const id = JSON.stringify(tuple);
      requireThat(!seen.has(id), 'UNIQUE_' + table.toUpperCase());
      seen.add(id);
    }
  }
}

// Per clinical domain: the heap, its COPY columns in physical order and whether it is lean, ordered or sealed.
async function domains (db, prefix, storageKeysNamespace) {
  const { bindings, catalogues } = selection(prefix, storageKeysNamespace);
  const sealing = app('lib/storage/devicestatus-sealing');
  const { isOrderedCatalogue } = app('lib/storage/postgres-insertion-readiness');
  const out = {};
  for (const domain of DOMAINS) {
    const namespace = bindings[domain];
    const sealed = domain === 'devicestatus' && sealing.selected(catalogues[domain]);
    const lean = Boolean(bindings.storageKeys && ['entries', 'treatments'].includes(domain));
    const heap = relation(namespace, lean || sealed ? domain + '_rows' : domain);
    // The insertion-ordinal layout is retired in the selected cores; refuse it rather than load it half-supported.
    const ordered = isOrderedCatalogue(catalogues[domain]);
    requireThat(!ordered, 'ORDERED_LAYOUT_UNSUPPORTED_' + domain.toUpperCase());
    const enc = encoder();
    if (enc && enc.heaps[domain]) {
      // Encoder layout: integer tenant key, columns and values from the encoder, heap named by it.
      const heapName = enc.heaps[domain].heap(namespace);
      const found = (await db.query(`SELECT attname, format_type(atttypid,atttypmod) AS type FROM pg_attribute
        WHERE attrelid=$1::regclass AND attnum>0 AND NOT attisdropped AND attgenerated='' AND attidentity='' ORDER BY attnum`, [heapName])).rows;
      const physical = found.map(row => row.attname);
      checkEncoderColumns(physical, enc.heaps[domain].columns, domain);
      if (domain !== 'devicestatus') await app('lib/storage/lean-storage-binding').verify(db.query.bind(db), namespace, domain, bindings.storageKeys);
      out[domain] = { namespace, heap: heapName, table: relation(namespace, domain), columns: [...enc.heaps[domain].columns],
        lean: true, sealed: domain === 'devicestatus', ordered: false, encoded: true, tenantColumn: 'tenant',
        types: Object.fromEntries(found.map(row => [row.attname, row.type])),
        timeKey: domain === 'treatments' ? 'created_ms' : TIME_KEYS[domain] };
      continue;
    }
    const columns = lean
      ? ['tenant', ...app('lib/storage/lean-clinical-codec').columns[domain].map(col => col === '_id' ? 'tagged_id' : col)]
      : ['tenant_id', 'id_kind', 'doc'];
    if (sealed) columns.push('day');
    const { rows } = await db.query(`SELECT attname, format_type(atttypid,atttypmod) AS type, attgenerated
      FROM pg_attribute WHERE attrelid=$1::regclass AND attnum>0 AND NOT attisdropped`, [heap]);
    const physical = new Map(rows.map(row => [row.attname, row]));
    const types = lean ? { tenant: 'integer', tagged_id: 'bytea', extras: 'jsonb' } : { tenant_id: 'uuid', id_kind: 'text', doc: 'jsonb' };
    requireThat(Object.entries(types).every(([col, type]) => physical.get(col)?.type === type) &&
      columns.every(col => physical.get(col)?.attgenerated === ''), 'RESTORE_LAYOUT_' + domain.toUpperCase());
    if (lean) await app('lib/storage/lean-storage-binding').verify(db.query.bind(db), namespace, domain, bindings.storageKeys);
    out[domain] = { namespace, heap, table: relation(namespace, domain), columns, ordered, lean, sealed,
      tenantColumn: lean ? 'tenant' : 'tenant_id', timeKey: lean && domain === 'treatments' ? 'created_ms' : TIME_KEYS[domain] };
  }
  return { bindings, domains: out };
}

// The primer's synthetic roster (deploy demo-tenants.js, prime.js seedOf), in the host order the generator ordinals use.
function roster (count) {
  const demo = app('deploy/multitenant/demo-tenants');
  const rows = demo.tenantIds(count).map((id, index) => ({ id, host: demo.tenantAlias(index) }));
  return rows.sort((a, b) => a.host < b.host ? -1 : a.host > b.host ? 1 : 0);
}

// The K case's tenant sets as ordinal ranges [start, end) over the host-ordered roster: served and follower are seeded
// (inside the seeded prefix), the import set is the empty, commissioned tail the spec leaves unseeded; no two overlap.
function checkSets (sets, tenants, unseededTail) {
  const seeded = tenants - unseededTail;
  const names = ['served', 'follower', 'import'];
  requireThat(sets && typeof sets === 'object' && Object.keys(sets).every(k => names.includes(k)) && sets.served, 'SETS_FIELDS');
  const taken = [];
  for (const name of names) {
    for (const range of sets[name] ?? []) {
      requireThat(Array.isArray(range) && range.length === 2 && range.every(Number.isSafeInteger) && range[0] < range[1] &&
        range[0] >= 0 && range[1] <= tenants, 'SETS_RANGE_' + name.toUpperCase());
      requireThat(name === 'import' ? range[0] >= seeded : range[1] <= seeded, 'SETS_UNSEEDED_RANGE_' + name.toUpperCase());
      taken.push([range[0], range[1]]);
    }
  }
  taken.sort((a, b) => a[0] - b[0]);
  requireThat(taken.every((r, i) => i === 0 || taken[i - 1][1] <= r[0]), 'SETS_OVERLAP');
  const imported = (sets.import ?? []).reduce((n, [a, b]) => n + b - a, 0);
  requireThat(imported === unseededTail, 'SETS_UNSEEDED_RANGE_IMPORT');
}

module.exports = { APP, checkSets, encoder, checkEncoderColumns, csvValue, checkUnique, app, DOMAINS, TIME_KEYS, STEP_MS, digest, name, relation, requireThat, csv, selection, ledgers, domains, roster, deployEnv };
