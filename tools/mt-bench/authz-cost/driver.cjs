'use strict';
// Fixed-rate driver for the api's socket-authority contract and a v1 token read. Runs in a
// container from the image under test (its node_modules and lib), on the Compose backend network,
// with the private ipc directory mounted at /run/ns-ipc and the synthetic tenant file at
// /tenants.private.json. Synthetic tenants only; output never contains a credential.
//   node driver.cjs --windows anon:60:100,jwt:60:100,v1:60:50 [--tenants N] [--profile 0|1] --out /out/x.json
// A window is mode:seconds:rate. Modes:
//   anon   authorizeSocket, namespace '/', credential {}            (realtime's warm probe shape)
//   jwt    authorizeSocket, namespace '/', credential {token: JWT}  (the stock browser client)
//   bad    authorizeSocket with a JWT whose signature is altered    (refusal path)
//   idle   no calls for the window; per-call figures are per second (the api's background load)
//   v1     GET /api/v1/entries/sgv.json?count=1&token=<subject token> through the api listener
// Calls cycle round-robin over the tenants, so at R/s each tenant repeats every N/R seconds.
const fs = require('node:fs');
const http = require('node:http');
const crypto = require('node:crypto');
const { performance } = require('node:perf_hooks');
const clients = require('/opt/app/lib/server/internal-api/clients');

const arg = (name, fallback) => { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : fallback; };
const all = JSON.parse(fs.readFileSync(arg('tenantsFile', '/tenants.private.json'), 'utf8'));
const tenants = all.slice(0, Number(arg('tenants', all.length)));
const windows = arg('windows', 'anon:30:50').split(',').map(s => { const [mode, secs, rate] = s.split(':'); return { mode, secs: Number(secs), rate: Number(rate) }; });
const PROFILE = arg('profile', '0') === '1';
const API = arg('api', 'http://api:1337');
const LABEL = arg('label', 'run');
const out = arg('out', '/out/driver.json');
const jwtCache = arg('jwtCache', '/work/jwts.private.json');
const agent = new http.Agent({ keepAlive: true, maxSockets: 64 });
const authority = clients.socketAuthority({ socketPath: '/run/ns-ipc/api.sock', maxBytes: 1048576, timeoutMs: 15000 });

function control (pathname) {
  return new Promise((resolve, reject) => {
    const req = http.request({ socketPath: '/run/ns-ipc/bench-api.sock', path: pathname, method: 'GET' }, res => {
      const chunks = []; res.on('data', c => chunks.push(c)); res.on('end', () => {
        try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); } catch (e) { reject(e); }
      });
    });
    req.on('error', reject); req.end();
  });
}
function get (t, pathname, timeout = 15000) {
  const url = new URL(API);
  return new Promise(resolve => {
    const req = http.request({ hostname: url.hostname, port: url.port, path: pathname, method: 'GET', agent, timeout,
      headers: { host: t.host, accept: 'application/json' } }, res => {
      const chunks = []; res.on('data', c => chunks.push(c)); res.on('end', () => resolve({ status: res.statusCode, body: Buffer.concat(chunks).toString('utf8') }));
    });
    req.on('timeout', () => req.destroy(new Error('timeout')));
    req.on('error', e => resolve({ status: 0, body: String(e.message) }));
    req.end();
  });
}
async function exchangeAll () {
  let cache = {};
  try { cache = JSON.parse(fs.readFileSync(jwtCache, 'utf8')); } catch { /* none yet */ }
  const now = Math.floor(Date.now() / 1000);
  const todo = tenants.filter(t => { const j = cache[t.id]; if (!j) return true;
    const exp = JSON.parse(Buffer.from(j.split('.')[1], 'base64url').toString()).exp; return exp - now < 3600; });
  let next = 0;
  await Promise.all(Array.from({ length: 8 }, async () => {
    while (next < todo.length) {
      const t = todo[next++];
      for (let k = 0; k < 5; k++) {
        const r = await get(t, '/api/v2/authorization/request/' + encodeURIComponent(t.token), 60000);
        if (r.status === 200) { cache[t.id] = JSON.parse(r.body).token; break; }
        await new Promise(res => setTimeout(res, 1000 * (k + 1)));
      }
      if (!cache[t.id]) throw new Error('exchange refused for a tenant');
    }
  }));
  fs.writeFileSync(jwtCache, JSON.stringify(cache), { mode: 0o600 });
  return cache;
}
const pct = (xs, p) => { if (!xs.length) return null; const s = xs.slice().sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };

async function call (mode, t, jwts) {
  if (mode === 'v1') {
    const r = await get(t, '/api/v1/entries/sgv.json?count=1&token=' + encodeURIComponent(t.token));
    return { outcome: 'http' + r.status, decision: r.status };
  }
  let credential = {};
  if (mode === 'jwt') credential = { token: jwts[t.id] };
  if (mode === 'bad') { const p = jwts[t.id].split('.'); const s = Buffer.from(p[2], 'base64url'); s[0] ^= 1; credential = { token: p[0] + '.' + p[1] + '.' + s.toString('base64url') }; }
  try {
    const r = await authority.authorizeSocket({ host: t.host, tenant: t.id, namespace: '/', credential });
    return { outcome: r.denied ? 'denied' : 'allowed', decision: r.denied ? 'denied' : JSON.stringify([r.permissions, r.collections]) };
  } catch (e) { return { outcome: 'error:' + (e.code || e.message), decision: 'error' }; }
}

async function runWindow ({ mode, secs, rate }, jwts, index) {
  const label = LABEL + '-' + index + '-' + mode;
  await control('/start?profile=' + (PROFILE ? 1 : 0) + '&label=' + encodeURIComponent(label));
  const latencies = [], outcomes = {}, decisions = new Map(), inflight = new Set();
  let issued = 0, maxInflight = 0, cursor = 0;
  const t0 = performance.now(), total = Math.round(secs * rate);
  if (mode === 'idle') await new Promise(resolve => setTimeout(resolve, secs * 1000));
  else await new Promise(resolve => {
    const tick = () => {
      const due = Math.min(total, Math.floor((performance.now() - t0) * rate / 1000) + 1);
      while (issued < due) {
        const t = tenants[cursor++ % tenants.length]; issued++;
        const at = performance.now();
        const p = call(mode, t, jwts).then(r => {
          latencies.push(performance.now() - at); outcomes[r.outcome] = (outcomes[r.outcome] || 0) + 1;
          decisions.set(t.id, r.decision); inflight.delete(p);
        });
        inflight.add(p); maxInflight = Math.max(maxInflight, inflight.size);
      }
      if (issued >= total) return resolve();
      setTimeout(tick, Math.max(1, Math.min(20, 1000 / rate)));
    };
    tick();
  });
  await Promise.all(inflight);
  const elapsed = performance.now() - t0;
  const api = await control('/stop');
  // Decision fingerprint: per tenant, the last answer (permissions + collections, denied, or status).
  const fp = crypto.createHash('sha256').update(JSON.stringify([...decisions.entries()].sort())).digest('hex');
  const distinct = {}; for (const d of decisions.values()) distinct[d] = (distinct[d] || 0) + 1;
  const calls = mode === 'idle' ? secs : latencies.length; // idle: per second instead of per call
  return { mode, secs, rate, tenants: tenants.length, calls, elapsedMs: elapsed, achievedPerS: calls * 1000 / elapsed, maxInflight,
    outcomes, latencyMs: { p50: pct(latencies, 0.5), p95: pct(latencies, 0.95), p99: pct(latencies, 0.99) },
    decisionFingerprint: fp, decisionsDistinct: distinct,
    perCall: { mainThreadMs: api.cpu.mainMs / calls, processCpuMs: api.cpu.totalMs / calls,
      nonMainCpuMs: (api.cpu.totalMs - api.cpu.mainMs) / calls, gcPauseMs: api.counters.gc.ms / calls,
      statements: api.counters.queries / calls, transactions: api.counters.begin / calls,
      vault: Object.fromEntries(Object.entries(api.counters.vault).map(([k, v]) => [k, v / calls])),
      sampledAllocatedKiB: api.profiles ? api.profiles.sampledAllocatedBytes / calls / 1024 : null },
    api };
}

(async () => {
  const needJwt = windows.some(w => w.mode === 'jwt' || w.mode === 'bad');
  const jwts = needJwt ? await exchangeAll() : {};
  const results = [];
  for (let i = 0; i < windows.length; i++) {
    const r = await runWindow(windows[i], jwts, i);
    console.log(JSON.stringify({ mode: r.mode, rate: r.rate, tenants: r.tenants, calls: r.calls, achieved: +r.achievedPerS.toFixed(1),
      outcomes: r.outcomes, p50: r.latencyMs.p50 && +r.latencyMs.p50.toFixed(1), elu: +r.api.eventLoopUtilization.toFixed(3),
      perCall: Object.fromEntries(Object.entries(r.perCall).map(([k, v]) => [k, typeof v === 'number' ? +v.toFixed(3) : v])) }));
    results.push(r);
    await new Promise(res => setTimeout(res, 3000));
  }
  fs.writeFileSync(out, JSON.stringify({ label: LABEL, at: new Date().toISOString(), results }, null, 1));
  agent.destroy();
})().catch(e => { console.error('driver failed:', e.code || e.message); process.exit(1); });
