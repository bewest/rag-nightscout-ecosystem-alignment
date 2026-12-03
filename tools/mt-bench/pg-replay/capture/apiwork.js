'use strict';
// apiwork.js <state dir> <port> <N> <seconds> <samples.json> <roster.json> <out.jsonl>
// Capture-run client load for tenants [0, N): every request shape of looping-v2 and client-mix-v1 that reaches the
// database (uploads, follower reads, AAPS v3 status/lastModified/history, LoopFollow and report range reads on deep
// tenants, edit/delete), so the real roles emit every statement class once per tenant at least. Rates here only make
// the shapes frequent enough to sample; the replay's rates come from the measured run (templates.py). Synthetic only.
const fs = require('node:fs'), http = require('node:http'), crypto = require('node:crypto');
const [STATE, PORT, N, DUR, SAMPLES, ROSTER, OUT] = process.argv.slice(2);
const port = Number(PORT), n = Number(N), dur = Number(DUR);
const tenants = require(STATE + '/primer/tenants.json').tenants.slice(0, n).map(t => ({ id: t.id, host: t.host, token: t.dataToken }));
const samples = JSON.parse(fs.readFileSync(SAMPLES, 'utf8'));
const roster = JSON.parse(fs.readFileSync(ROSTER, 'utf8'));
const out = fs.openSync(OUT, 'a');
const agent = new http.Agent({ keepAlive: true, maxSockets: 32 });
const stat = { sent: 0, ok: 0, bad: {} };
const request = (t, method, path, body, headers = {}) => new Promise(resolve => {
  const data = body === undefined || body === null ? null : Buffer.from(JSON.stringify(body));
  const req = http.request({ host: '127.0.0.1', port, method, path, agent, timeout: 60000,
    headers: { host: t.host + ':' + port, accept: 'application/json', ...headers, ...(data ? { 'content-type': 'application/json', 'content-length': data.length } : {}) } }, res => {
    let b = ''; res.on('data', d => { b += d; }); res.on('end', () => resolve({ status: res.statusCode, body: b }));
  });
  req.on('timeout', () => req.destroy(new Error('timeout'))); req.on('error', e => resolve({ status: 0, body: String(e.code || e.message) }));
  req.end(data);
});
const tok = t => 'token=' + encodeURIComponent(t.token);
const jwts = new Map();
async function jwt (t) {
  if (jwts.has(t.id)) return jwts.get(t.id);
  const r = await request(t, 'GET', '/api/v2/authorization/request/' + encodeURIComponent(t.token));
  const j = r.status === 200 ? JSON.parse(r.body).token : null; jwts.set(t.id, j); return j;
}
function restamp (doc, now) {
  const iso = new Date(now).toISOString();
  const d = JSON.parse(JSON.stringify(doc));
  for (const k of ['dateString', 'created_at', 'timestamp']) if (typeof d[k] === 'string') d[k] = iso;
  for (const k of ['date', 'mills']) if (typeof d[k] === 'number') d[k] = now;
  for (const k of ['syncIdentifier', 'id', 'identifier', 'uuid', '_id', 'NSCLIENT_ID', 'pumpId']) if (d[k] !== undefined) d[k] = k === 'pumpId' ? now : crypto.randomUUID();
  return d;
}
const iso = ms => new Date(ms).toISOString();
const ops = {
  w_entries: async (t, i, now) => samples[i]?.entries && request(t, 'POST', '/api/v1/entries?' + tok(t), [restamp(samples[i].entries, now)]),
  w_devicestatus: async (t, i, now) => samples[i]?.devicestatus && request(t, 'POST', '/api/v1/devicestatus?' + tok(t), [restamp(samples[i].devicestatus, now)]),
  w_treatments_v1: async (t, i, now) => samples[i]?.treatments && request(t, 'POST', '/api/v1/treatments?' + tok(t), [restamp(samples[i].treatments, now)]),
  w_treatments_v3: async (t, i, now) => { const j = await jwt(t); const s = samples[i]?.treatments; if (!j || !s) return null;
    const d = restamp(s, now); d.identifier = crypto.randomUUID(); delete d._id; d.date = now; d.app = 'synthetic';
    return request(t, 'POST', '/api/v3/treatments', d, { authorization: 'Bearer ' + j }); },
  r_sgv: t => request(t, 'GET', '/api/v1/entries/sgv.json?count=1&' + tok(t)),
  r_devicestatus: t => request(t, 'GET', '/api/v1/devicestatus.json?count=1&' + tok(t)),
  r_treatments: t => request(t, 'GET', '/api/v1/treatments.json?count=10&' + tok(t)),
  r_status: t => request(t, 'GET', '/api/v1/status.json?' + tok(t)),
  r_profile: t => request(t, 'GET', '/api/v1/profile.json?' + tok(t)),
  v3_chain: async (t, i, now) => { const j = await jwt(t); if (!j) return null; const h = { authorization: 'Bearer ' + j };
    await request(t, 'GET', '/api/v3/status', null, h); await request(t, 'GET', '/api/v3/lastModified', null, h);
    for (const c of ['entries', 'treatments', 'devicestatus']) await request(t, 'GET', '/api/v3/' + c + '/history/' + (now - 300000) + '?limit=500', null, h);
    return { status: 200 }; },
  range: async (t, i, now) => { const span = roster[i].cls === 'deep' ? 14 : 2; const from = now - span * 86400000;
    await request(t, 'GET', '/api/v1/entries.json?find[dateString][$gte]=' + iso(from) + '&find[type][$ne]=cal&count=16128&' + tok(t));
    await request(t, 'GET', '/api/v1/treatments.json?find[created_at][$gte]=' + iso(from) + '&find[created_at][$lte]=' + iso(now) + '&count=5000&' + tok(t));
    await request(t, 'GET', '/api/v1/entries.json?find[date][$gte]=' + from + '&find[date][$lt]=' + (from + 86400000) + '&count=10000&' + tok(t));
    await request(t, 'GET', '/api/v1/treatments.json?find[created_at][$gte]=' + iso(from) + '&find[created_at][$lt]=' + iso(from + 86400000) + '&count=1000&' + tok(t));
    return request(t, 'GET', '/api/v1/devicestatus.json?find[created_at][$gte]=' + iso(from) + '&find[created_at][$lt]=' + iso(from + 86400000) + '&' + tok(t)); },
  edit_delete: async (t, i, now) => { const j = await jwt(t); if (!j) return null; const h = { authorization: 'Bearer ' + j };
    const d = now - 1000; await request(t, 'POST', '/api/v1/entries?' + tok(t), [{ type: 'mbg', mbg: 101, date: d, dateString: iso(d), device: 'synthetic-ed' }]);
    await request(t, 'DELETE', '/api/v1/entries.json?' + tok(t) + '&find[date][$in][]=' + d + '&find[type]=mbg');
    const id = crypto.randomUUID();
    await request(t, 'POST', '/api/v3/treatments', { identifier: id, date: now, app: 'synthetic', eventType: 'Note', notes: 'synthetic' }, h);
    await request(t, 'PATCH', '/api/v3/treatments/' + id, { notes: 'synthetic edit' }, h);
    return request(t, 'DELETE', '/api/v3/treatments/' + id, null, h); }
};
// seconds between one tenant's calls of each op (capture density, not the measured mix)
const period = { w_entries: 300, w_devicestatus: 230, w_treatments_v1: 600, w_treatments_v3: 900, r_sgv: 60, r_devicestatus: 300,
  r_treatments: 300, r_status: 300, r_profile: 1800, v3_chain: 600, range: 900, edit_delete: 1200 };
const end = Date.now() + dur * 1000;
function schedule (i, op) {
  const p = period[op] * 1000 * (0.9 + Math.random() * 0.2);
  const fire = async () => {
    const now = Date.now(); if (now > end) return;
    stat.sent++;
    const r = await ops[op](tenants[i], i, now);
    if (r && (r.status === 200 || r.status === 201 || r.status === 204)) stat.ok++; else { const k = op + ':' + (r ? r.status : 'skip'); stat.bad[k] = (stat.bad[k] || 0) + 1; }
    fs.writeSync(out, JSON.stringify([i, op, now, Date.now(), r ? r.status : null]) + '\n');
    setTimeout(fire, p);
  };
  setTimeout(fire, Math.random() * p);
}
for (let i = 0; i < n; i++) for (const op of Object.keys(ops)) schedule(i, op);
setInterval(() => console.log(JSON.stringify({ at: Date.now(), ...stat })), 15000);
setTimeout(() => { console.log(JSON.stringify({ final: true, ...stat })); setTimeout(() => process.exit(0), 5000); }, dur * 1000 + 5000);
