'use strict';
// Waits until every site answers GET /api/v1/status.json (api-secret) with 200; prints per-site
// seconds from the call (sites were spawned just before) and the time all were ready.
//   node ready.js <dir> [timeoutSeconds]
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const dir = process.argv[2], limit = Number(process.argv[3] || 600) * 1000;
const sites = JSON.parse(fs.readFileSync(path.join(dir, 'sites.private.json'), 'utf8'));
const t0 = Date.now(), ready = new Array(sites.length).fill(null);
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  await Promise.all(sites.map(async (s, k) => {
    const h = crypto.createHash('sha1').update(s.secret).digest('hex');
    while (Date.now() - t0 < limit) {
      try { const r = await fetch(`http://127.0.0.1:${s.port}/api/v1/status.json`, { headers: { 'api-secret': h }, signal: AbortSignal.timeout(5000) });
        if (r.status === 200) { await r.text(); ready[k] = (Date.now() - t0) / 1000; return; } } catch {}
      await sleep(250);
    }
  }));
  const ok = ready.filter(v => v !== null).sort((a, b) => a - b);
  const q = p => ok.length ? ok[Math.min(ok.length - 1, Math.ceil(p * ok.length) - 1)] : null;
  console.log(JSON.stringify({ ready: ok.length, of: sites.length, p50: q(0.5), p95: q(0.95), allSeconds: ok.length === sites.length ? ok[ok.length - 1] : null }));
  process.exit(ok.length === sites.length ? 0 : 1);
})();
