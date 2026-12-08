'use strict';
// Local timing only: commission an empty PostgreSQL database the way the operator's migrate step and provisioning leave
// it for the restore (the one schema and its ledger, login roles in the schema's group roles, and per tenant the clock,
// the evaluator's provisioned pending row and the active lifecycle window). No Vault, registry, credentials or serving
// processes.
//   node commission-local.cjs <adminUrl> <tenants> <out-dir for the login role URLs>
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const c = require('./common.cjs');

const { Client } = c.app('node_modules/pg');
const CONSUMER = 'evaluator-compose-demo';
// Login role -> the schema's group role it serves as (migrations/postgres/0001_tenancy.sql); the URL file each is written to.
const LOGINS = { api: ['nightscout_api', 'ns_api_pg'], seal: ['nightscout_seal_operator', 'ns_seal_pg'] };

async function main () {
  const [adminUrl, count, out] = process.argv.slice(2);
  const q = c.name;
  const admin = new Client({ connectionString: adminUrl });
  await admin.connect();
  try {
    await c.app('lib/migrations/postgres').run('up', { direct: true, connectionString: adminUrl });
    const urls = {};
    for (const [kind, [group, file]] of Object.entries(LOGINS)) {
      const login = 'fixture_' + kind, password = crypto.randomBytes(32).toString('hex');
      await admin.query('CREATE ROLE ' + q(login) + " LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '" + password + "'");
      await admin.query('GRANT ' + q(group) + ' TO ' + q(login));
      const url = new URL(adminUrl);
      url.username = login; url.password = password;
      fs.writeFileSync(path.join(out, file), url.toString(), { mode: 0o600 });
      urls[kind] = file;
    }
    // Provisioning's rows for each roster tenant (core lib/tenant-registry/provision.js: clock, checkpoint, lifecycle).
    const rules = c.app('lib/tenant-registry/rules');
    const typed = c.app('lib/writer-driven').provisionedRow;
    const roster = c.roster(Number(count));
    const at = Date.now();
    for (const { id } of roster) {
      await admin.query('BEGIN');
      await admin.query('INSERT INTO ' + c.relation('tenant_write_clock') + ' (tenant_id, last_stamp) VALUES ($1, $2)', [id, at]);
      const row = typed(at);
      await admin.query('INSERT INTO ' + c.relation('tenant_consumer_checkpoint') + ' (tenant_id, consumer, contract_digest, checkpoint, ' +
        row.columns + ') VALUES ($1, $2, $3, 0, $4, $5, $6, $7, $8, $9::jsonb)', [id, CONSUMER + '-completed', '0'.repeat(64), ...row.values]);
      await admin.query('INSERT INTO ' + c.relation('tenant_lifecycle_windows') + " (tenant_id, lock_key, phase, generation) VALUES ($1, $2, 'active', 1)", [id, rules.lockKey(id)]);
      await admin.query('COMMIT');
    }
    fs.writeFileSync(path.join(out, 'roster.json'), JSON.stringify(roster));
    console.log(JSON.stringify({ commissioned: roster.length, consumer: CONSUMER + '-completed', logins: urls }));
  } finally {
    await admin.end();
  }
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
