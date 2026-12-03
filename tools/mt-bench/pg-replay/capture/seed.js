'use strict';
// (from RT-PRIME-PROFILE lab) seed.js <from> <to> <concurrency> < gen.py output : POST each tenant's generated documents (profile first) via API v1.
const c = require('./common'); const readline = require('readline');
const [from, to, conc] = process.argv.slice(2).map(Number);
const roster = c.tenants();
const BATCH = { '/api/v1/entries': 200, '/api/v1/devicestatus': 50, '/api/v1/treatments': 100, '/api/v1/profile': 1 };
let done = 0, fail = 0, retries = 0, docs = 0; const t0 = Date.now(); const queue = []; let ended = false, waiters = [];
const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on('line', l => { const d = JSON.parse(l); if (d.i < from || d.i >= to) return; queue.push(d); if (queue.length > 2 * conc) rl.pause(); const w = waiters.shift(); if (w) w(); });
rl.on('close', () => { ended = true; for (const w of waiters.splice(0)) w(); });
const next = async () => { while (!queue.length && !ended) await new Promise(r => waiters.push(r)); if (queue.length <= conc) rl.resume(); return queue.shift(); };
async function one (d) {
  const t = roster[d.i];
  for (const [route, all] of d.requests) for (let k = 0; k < all.length; k += BATCH[route]) {
    const part = all.slice(k, k + BATCH[route]); let r;
    for (let a = 0; a < 30; a++) { r = await c.request(t, 'POST', route + '?token=' + encodeURIComponent(t.token), part); if (r.status === 200) break; retries++; await new Promise(s => setTimeout(s, 2000)); }
    if (r.status !== 200) { fail++; console.error(d.i, route, r.status, r.body.slice(0, 160)); return; }
    docs += part.length;
  }
}
async function worker () { for (let d; (d = await next());) { await one(d); done++; if (done % 25 === 0) console.log(JSON.stringify({ done, fail, retries, docs, s: (Date.now() - t0) / 1000 })); } }
Promise.all(Array.from({ length: conc }, worker)).then(() => { console.log(JSON.stringify({ done, fail, retries, docs, s: (Date.now() - t0) / 1000 })); process.exit(fail ? 1 : 0); });
