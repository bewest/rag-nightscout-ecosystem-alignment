'use strict';
// Local timing only: commission an empty PostgreSQL database the way the deploy bootstrap and provisioning leave it for
// the restore (roles, catalogues with their owners, the deploy grants, and per tenant the clock, the evaluator's
// provisioned pending row and the active lifecycle window). No Vault, registry, credentials or serving processes.
//   node commission-local.cjs <adminUrl> <tenants> <storageKeysNamespace|''> <out-dir for the api role URL>
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const c = require('./common.cjs');

const { Client } = c.app('node_modules/pg');
const CONSUMER = 'evaluator-compose-demo';

async function main () {
  const [adminUrl, count, keys, out] = process.argv.slice(2);
  const env = c.deployEnv(keys);
  const plan = c.app('deploy/multitenant/config');
  const l = plan.layout('nsdemo', env), q = plan.quote;
  const admin = new Client({ connectionString: adminUrl });
  await admin.connect();
  try {
    await admin.query('CREATE ROLE ' + q(l.owner) + ' NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION');
    await admin.query('CREATE ROLE ' + q(l.managementAuthorityOwner) + ' NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION');
    const passwords = {};
    for (const [kind, role] of Object.entries(l.roles)) {
      passwords[kind] = crypto.randomBytes(32).toString('hex');
      await admin.query('CREATE ROLE ' + q(role) + " LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '" + passwords[kind] + "'");
    }
    // deploy bootstrap.js migrate(fresh=true)
    const { run } = c.app('lib/migrations/postgres');
    const storageKeys = l.namespaces.storageKeys;
    const lean = storageKeys ? new Set(['entries', 'treatments']) : new Set();
    const catalogues = plan.catalogues(env);
    const ordered = storageKeys ? [['storageKeys', c.app('lib/storage/lean-storage-keys').catalogue], ...Object.entries(catalogues)] : Object.entries(catalogues);
    for (const [kind, catalogue] of ordered) {
      const namespace = l.namespaces[kind];
      await admin.query('CREATE SCHEMA ' + q(namespace));
      await run('up', { direct: true, connectionString: adminUrl, namespace, catalogue, ...(storageKeys && kind !== 'storageKeys' ? { storageKeysNamespace: storageKeys } : {}) });
      for (const row of (await admin.query('SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname=$1 AND tableowner=current_user', [namespace])).rows) {
        await admin.query('ALTER TABLE ' + q(namespace) + '.' + q(row.tablename) + ' OWNER TO ' + q(l.owner));
      }
      for (const row of (await admin.query('SELECT p.oid::regprocedure::text AS signature FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname=$1 AND pg_get_userbyid(p.proowner)=current_user', [namespace])).rows) {
        await admin.query('ALTER FUNCTION ' + row.signature + ' OWNER TO ' + q(l.owner));
      }
      if (lean.has(kind)) {
        await admin.query('ALTER VIEW ' + q(namespace) + '.' + q(kind) + ' OWNER TO ' + q(l.owner));
        await admin.query('REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA ' + q(namespace) + ' FROM PUBLIC');
      }
      await admin.query('ALTER SCHEMA ' + q(namespace) + ' OWNER TO ' + q(l.owner));
    }
    for (const sql of plan.grants(l, { nativeSelection: plan.nativeSelection(l.prefix) })) await admin.query(sql);
    // Provisioning's rows for each roster tenant (core lib/tenant-registry/provision.js: clock, checkpoint, lifecycle).
    const rules = c.app('lib/tenant-registry/rules');
    const typed = c.app('lib/writer-driven').provisionedRow;
    const roster = c.roster(Number(count));
    const at = Date.now();
    for (const { id } of roster) {
      await admin.query('BEGIN');
      await admin.query('INSERT INTO ' + q(l.namespaces.clock) + '.tenant_write_clock (tenant_id, last_stamp) VALUES ($1, $2)', [id, at]);
      const row = typed(at);
      await admin.query('INSERT INTO ' + q(l.namespaces.eval_checkpoint) + '.tenant_consumer_checkpoint (tenant_id, consumer, contract_digest, checkpoint, ' +
        row.columns + ') VALUES ($1, $2, $3, 0, $4, $5, $6, $7, $8, $9::jsonb)', [id, CONSUMER + '-completed', '0'.repeat(64), ...row.values]);
      await admin.query('INSERT INTO ' + q(l.namespaces.control) + ".tenant_lifecycle_windows (tenant_id, lock_key, phase, generation) VALUES ($1, $2, 'active', 1)", [id, rules.lockKey(id)]);
      await admin.query('COMMIT');
    }
    const api = new URL(adminUrl);
    api.username = l.roles.api; api.password = passwords.api;
    fs.writeFileSync(path.join(out, 'ns_api_pg'), api.toString(), { mode: 0o600 });
    fs.writeFileSync(path.join(out, 'roster.json'), JSON.stringify(roster));
    console.log(JSON.stringify({ commissioned: roster.length, consumer: CONSUMER + '-completed', storageKeysNamespace: storageKeys || null }));
  } finally {
    await admin.end();
  }
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
