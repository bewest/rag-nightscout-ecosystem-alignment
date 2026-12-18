'use strict';
// Confirms each site's own process serves its Host: GET /api/v1/status.json through nginx with that
// site's Host and token must return that site's distinct marker (CUSTOM_TITLE). MARKERS_ROTATE=1
// shifts the expected markers by one site (the break-it control: must go red).
//   node markers.js <dir> <baseUrl>
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
const [dir, base] = process.argv.slice(2); const u = new URL(base);
const sites = JSON.parse(fs.readFileSync(path.join(dir, 'sites.private.json'), 'utf8'));
const rotate = process.env.MARKERS_ROTATE === '1' && sites.length > 1 ? 1 : 0;
if (process.env.MARKERS_ROTATE === '1' && sites.length === 1) sites[0] = { ...sites[0], marker: sites[0].marker + '-rotated' };
const get = (s) => new Promise(resolve => {
  http.get({ host: u.hostname, port: u.port, path: '/api/v1/status.json?token=' + encodeURIComponent(s.token), headers: { host: s.host, accept: 'application/json' }, timeout: 10000 }, res => {
    let b = ''; res.on('data', d => { b += d; }); res.on('end', () => { try { resolve({ status: res.statusCode, title: JSON.parse(b).settings.customTitle }); } catch { resolve({ status: res.statusCode }); } });
  }).on('error', () => resolve({ status: 0 }));
});
(async () => {
  let bad = 0; const seen = new Set();
  for (let k = 0; k < sites.length; k++) {
    const s = sites[k], expect = sites[(k + rotate) % sites.length].marker;
    const r = await get(s);
    const ok = r.status === 200 && r.title === expect && !seen.has(r.title);
    seen.add(r.title);
    if (!ok) bad++;
    console.log(`site ${s.i}\t${r.status}\t${ok ? 'ok' : 'MISMATCH'}`);
  }
  console.log(`MARKERS ${bad ? 'RED' : 'GREEN'}: sites ${sites.length}, mismatched ${bad}`);
  process.exit(bad ? 1 : 0);
})();
