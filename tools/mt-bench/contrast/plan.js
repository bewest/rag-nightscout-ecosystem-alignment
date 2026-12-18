'use strict';
// Site plan for N single-site processes. Writes <dir>/sites.private.json and one env file per site
// (mode 0600; they hold generated API_SECRETs and never leave the private work directory).
//   node plan.js <N> <portBase> <mongoPort> <dir>
// Every site enables the plugins a multitenant demo tenant enables
// (deploy/multitenant/config.js: settings.enable) and denies anonymous access as the demo tenant does
// (bootstrap.js: anonymous_roles ['denied']). A single site also always enables DEFAULT_FEATURES
// (lib/settings.js:184); that cannot be turned off and is part of the per-site cost.
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const [n, portBase, mongoPort, dir] = process.argv.slice(2);
const ENABLE = 'bgnow delta direction simplealarms treatmentnotify';
const sites = [];
for (let i = 0; i < Number(n); i++) {
  const site = { i, id: crypto.randomUUID(), host: `site-${i}.contrast.test`, port: Number(portBase) + i,
    db: `ns_con_site_${i}`, secret: crypto.randomBytes(24).toString('hex'), marker: `contrast-${i}-${crypto.randomBytes(4).toString('hex')}` };
  sites.push(site);
  const env = {
    PORT: site.port, HOSTNAME: '127.0.0.1', NODE_ENV: 'production', INSECURE_USE_HTTP: 'true',
    MONGODB_URI: `mongodb://127.0.0.1:${mongoPort}/${site.db}`, API_SECRET: site.secret,
    ENABLE, AUTH_DEFAULT_ROLES: 'denied', DISPLAY_UNITS: 'mg/dl', CUSTOM_TITLE: site.marker,
  };
  fs.writeFileSync(path.join(dir, 'sites', `${i}.env`), Object.entries(env).map(([k, v]) => `${k}='${v}'`).join('\n') + '\n', { mode: 0o600 });
}
fs.writeFileSync(path.join(dir, 'sites.private.json'), JSON.stringify(sites), { mode: 0o600 });
// Non-secret settings, for the record.
fs.writeFileSync(path.join(dir, 'site-settings.json'), JSON.stringify({ ENABLE, AUTH_DEFAULT_ROLES: 'denied', NODE_ENV: 'production', DISPLAY_UNITS: 'mg/dl', mongo: `one mongod, database per site (ns_con_site_<i>)` }) + '\n');
