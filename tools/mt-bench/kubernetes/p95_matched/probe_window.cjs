'use strict';
// Evaluator window read, one arm per run, inside an evaluator Pod of that arm:
//
//   kubectl exec -i evaluator-0 -c evaluator -- node - <anchorMs> <repeats> <tenant,tenant,...> < probe_window.cjs
//
// It builds the durable replay exactly as the arm's evaluator does (lib/server/serve/evaluator-preview.js: domains,
// lean domains from the selected catalogues, checkpoint, clock and lifecycle tables) with the evaluator's own
// connection and tenant binding, and times consumer.window() for every tenant at the shared anchor, including the
// transaction and Node decode (as artifacts/storage-lean-20261125/matched-clinical-reads.cjs). Output is one JSON
// object on stdout: per-repeat timings, returned rows and a per-tenant content digest for the cross-arm check.
const path = require('node:path');
const { performance } = require('node:perf_hooks');
const { createHash } = require('node:crypto');
const ROOT = '/opt/app';
const load = name => require(path.join(ROOT, name));
const VOLATILE = new Set(['_id', 'identifier', 'srvModified', 'srvCreated']);

function canonical (value) {
  if (value?._bsontype === 'ObjectId') return 'objectid';
  if (Array.isArray(value)) return value.map(canonical);
  if (value !== null && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).filter(k => !VOLATILE.has(k)).sort().map(k => [k, canonical(value[k])]));
  }
  return value;
}

async function main () {
  const [anchorText, repeatsText, tenantText] = process.argv.slice(2);
  const anchor = Number(anchorText), repeats = Number(repeatsText), tenants = tenantText.split(',');
  if (!Number.isSafeInteger(anchor) || !(repeats >= 1) || tenants.length < 1) throw new Error('P95_WINDOW_INPUT');
  const settings = load('lib/server/serve/deployment-settings');
  const config = settings.evaluator(process.env);
  const ns = config.postgres.namespaces;
  const connectionString = settings.secret(process.env, config.postgres.connectionEnv);
  const scope = load('lib/storage/tenant-scope');
  scope.setTenancyMode('multi');
  const connection = await load('lib/storage/postgres-connection')({ connectionString, max: 1 });
  const clinical = ['entries', 'treatments', 'devicestatus', 'profile'].filter(d => ns[d]);
  const domains = Object.fromEntries(clinical.map(d => [d, ns[d] + '.' + d]));
  // The lean layout is selected by the installation key namespace (core postgres-domains.cataloguesFor).
  const leanDomains = ns.storageKeys ? ['entries', 'treatments'] : [];
  const consumer = load('lib/storage/postgres-durable-replay')({
    connection, domains, leanDomains, checkpointTable: ns.checkpoint + '.tenant_consumer_checkpoint',
    clockTable: ns.clock + '.tenant_write_clock', consumer: 'p95-matched-window', projectionVersion: 'clinical-current-rows-v1',
    pageSize: config.pageSize, maxRows: config.maxRows,
    level: { lifecycleTable: config.writerDriven.lifecycleNamespace + '.tenant_lifecycle_windows' }
  });
  const policy = load('lib/storage/clinical-working-set-policy').create({ extendedSettings: {} }, anchor);
  const bounded = await scope.withTenant(tenants[0], async () => (await connection.query(
    "SELECT NOT (rolsuper OR rolbypassrls) AS bounded, current_setting('row_security') = 'on' AS rls FROM pg_roles WHERE rolname=current_user")).rows[0]);
  if (!bounded.bounded || !bounded.rls) throw new Error('P95_WINDOW_ROLE_NOT_BOUNDED');
  const times = [], rows = [], content = {};
  try {
    for (let repeat = -1; repeat < repeats; repeat++) {
      const visit = repeat < 0 ? tenants.slice(0, 3) : tenants;
      const series = [];
      for (const tenant of visit) {
        await scope.withTenant(tenant, async () => {
          const start = performance.now();
          const value = await consumer.window({ maxRows: config.maxRows, maxBytes: config.maxBytes, policy });
          const ms = performance.now() - start;
          if (repeat < 0) return;
          series.push(ms);
          if (repeat === 0) {
            rows.push(value.rows.length);
            const docs = value.rows.map(r => JSON.stringify(canonical(r))).sort();
            content[tenant] = { rows: value.rows.length, content: createHash('sha256').update(JSON.stringify(docs)).digest('hex') };
          }
        });
      }
      if (repeat >= 0) times.push(series);
    }
  } finally { await connection.end(); }
  process.stdout.write(JSON.stringify({ version: 1, anchorMs: anchor, tenants: tenants.length, repeats, leanDomains, domains,
    times, returnedRows: rows.reduce((a, b) => a + b, 0), content }) + '\n');
}
main().catch(error => { process.stderr.write(String(error && error.stack) + '\n'); process.exitCode = 1; });
