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
// The one schema (migrations/postgres, contracts C3(7), C6(3)): every relation lives in it, the ledger is its schema_migrations.
const SCHEMA = 'nightscout';
const relation = table => name(SCHEMA) + '.' + name(table);

function requireThat (condition, code) {
  if (!condition) throw new Error('FIXTURE_FILES_' + code);
}

function csv (fields) {
  return fields.map(field => {
    if (field === null || field === undefined) return '';
    return typeof field === 'number' ? field : '"' + String(field).replaceAll('"', '""') + '"';
  }).join(',') + '\n';
}

// The ledger's (name, checksum) rows as installed, by digest: a reported fact (the build's key, the restore's receipt),
// never compared (forward fixtures, 2026-12-05).
async function ledger (db) {
  const rows = (await db.query('SELECT name,checksum FROM ' + relation('schema_migrations') + ' ORDER BY name COLLATE "C"')).rows;
  return digest(rows);
}

// The core's catalogue encoder (lib/storage/catalogue-encoder.js): per heap `{ table, heap, columns, encode(doc, ctx) }`. The
// builder writes its output by column name, so a catalogue change moves the fixture with the encoder and needs no
// hand-written layout here.
function encoder () { return app('lib/storage/catalogue-encoder'); }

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

// Per clinical domain: the heap and its COPY columns in physical order. Entries, treatments and device status are the
// encoder's heaps (integer tenant key); profile is a document table keyed by tenant uuid.
async function domains (db) {
  const enc = encoder();
  const out = {};
  for (const domain of DOMAINS) {
    const lean = Boolean(enc.heaps[domain]);
    const heap = lean ? enc.heaps[domain].heap : SCHEMA + '.' + domain;
    const found = (await db.query(`SELECT attname, format_type(atttypid,atttypmod) AS type FROM pg_attribute
      WHERE attrelid=$1::regclass AND attnum>0 AND NOT attisdropped AND attgenerated='' AND attidentity='' ORDER BY attnum`, [heap])).rows;
    const physical = found.map(row => row.attname);
    const columns = lean ? [...enc.heaps[domain].columns] : ['tenant_id', 'id_kind', 'doc'];
    checkEncoderColumns(physical, columns, domain);
    out[domain] = { heap, columns, lean, sealed: domain === 'devicestatus', tenantColumn: lean ? 'tenant' : 'tenant_id',
      types: Object.fromEntries(found.map(row => [row.attname, row.type])),
      timeKey: domain === 'treatments' ? 'created_ms' : TIME_KEYS[domain] };
  }
  return out;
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

module.exports = { APP, SCHEMA, checkSets, encoder, checkEncoderColumns, csvValue, checkUnique, app, DOMAINS, TIME_KEYS, STEP_MS, digest, name, relation, requireThat, csv, ledger, domains, roster };
