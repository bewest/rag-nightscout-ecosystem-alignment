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

module.exports = { APP, checkSets, app, DOMAINS, TIME_KEYS, STEP_MS, digest, name, relation, requireThat, csv, selection, ledgers, domains, roster, deployEnv };
