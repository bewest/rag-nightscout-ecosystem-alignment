'use strict';
// Per-site operator provisioning through the site's own API (API_SECRET), the same three steps an
// operator takes on a single site today: create a role carrying the multitenant demo role's
// permissions, create a subject holding it, read the subject's access token. Adds `token` to
// sites.private.json; prints the step count and timing.  node provision.js <dir>
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const dir = process.argv[2], file = path.join(dir, 'sites.private.json');
const sites = JSON.parse(fs.readFileSync(file, 'utf8'));
const PERMISSIONS = ['api:*:read', 'api:*:create,update,delete', 'notifications:*:ack']; // bootstrap.js demo role
let requests = 0;
async function call (s, method, p, body) {
  requests++;
  const r = await fetch(`http://127.0.0.1:${s.port}${p}`, { method, body: body && JSON.stringify(body),
    headers: { 'api-secret': crypto.createHash('sha1').update(s.secret).digest('hex'), 'content-type': 'application/json', accept: 'application/json' } });
  const text = await r.text();
  if (r.status >= 300) throw new Error(`${method} ${p} ${r.status}`);
  return text ? JSON.parse(text) : null;
}
(async () => {
  const t0 = Date.now(); const queue = [...sites]; let failed = 0;
  await Promise.all(Array.from({ length: 16 }, async () => {
    for (let s; (s = queue.shift());) {
      try {
        await call(s, 'POST', '/api/v2/authorization/roles', { name: 'demo', permissions: PERMISSIONS, notes: 'contrast bench' });
        await call(s, 'POST', '/api/v2/authorization/subjects', { name: 'bench-uploader', roles: ['demo'], notes: 'synthetic' });
        const subj = (await call(s, 'GET', '/api/v2/authorization/subjects')).find(x => x.name === 'bench-uploader');
        if (!subj || !subj.accessToken) throw new Error('no access token');
        s.token = subj.accessToken;
      } catch (e) { failed++; console.error(`site ${s.i}: ${e.message}`); }
    }
  }));
  fs.writeFileSync(file, JSON.stringify(sites), { mode: 0o600 });
  console.log(JSON.stringify({ sites: sites.length, failed, apiRequestsPerSite: requests / sites.length, seconds: (Date.now() - t0) / 1000 }));
  process.exit(failed ? 1 : 0);
})();
