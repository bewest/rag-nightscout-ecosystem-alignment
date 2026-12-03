'use strict';
// Brings a restored fixture database to the privilege state the running stack has: the deploy bootstrap's database
// step (deploy/multitenant/bootstrap.js ensureDatabase: missing roles, migrate up, every grant, membership and
// role-scoped policy, the trusted-policy check and the deployment verification), run once, as run d's stack ran it at
// start. The fixture restore commissions only what the restore needs (commission-local.cjs), so without this the
// evaluator lacks its output UPDATE columns and the pgstream policies, and every replayed checkpoint write is refused.
// No Vault: only the database half of converge. Seeded vcpool, migration and seal credentials are generated in a
// temporary directory and removed; the replay driver sets every replayed login's password itself.
//   PGREPLAY_ADMIN_URL=postgres://postgres:...@host:5432/db node converge-db.cjs [storageKeysNamespace]
const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const APP = process.env.PGREPLAY_APP || '/opt/app';
process.env.NS_STORAGE_KEYS_NAMESPACE = process.argv[2] || process.env.NS_STORAGE_KEYS_NAMESPACE || 'nsdemo_storagekeys';
const app = name => require(path.join(APP, name));

async function main () {
  const adminUrl = process.env.PGREPLAY_ADMIN_URL;
  if (!adminUrl) throw new Error('PGREPLAY_ADMIN_URL required');
  const { Client } = app('node_modules/pg');
  const plan = app('deploy/multitenant/config');
  const bootstrap = app('deploy/multitenant/bootstrap');
  const l = plan.layout('nsdemo', process.env);
  if (l.namespaces.storageKeys !== process.env.NS_STORAGE_KEYS_NAMESPACE) throw new Error('STORAGE_KEYS_BINDING');
  const credentials = fs.mkdtempSync(path.join(os.tmpdir(), 'pgreplay-cred-'));
  const admin = new Client({ connectionString: adminUrl });
  await admin.connect();
  const started = Date.now();
  try {
    for (const ext of ['vcpool', 'migration', 'seal']) app('deploy/multitenant/' + ext).seed(credentials);
    const seeded = { postgres: Object.fromEntries(Object.keys(l.roles).map(kind => [kind, crypto.randomBytes(32).toString('hex')])) };
    const states = await bootstrap.ensureDatabase({ admin, pg: new URL(adminUrl), l, seeded, options: { credentials } });
    console.log(JSON.stringify({ converged: true, states, seconds: (Date.now() - started) / 1000 }));
  } finally {
    await admin.end();
    fs.rmSync(credentials, { recursive: true, force: true });
  }
}

main().catch(error => { console.error(error.stack || error.message); process.exitCode = 1; });
