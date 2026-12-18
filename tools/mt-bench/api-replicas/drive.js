'use strict';

// Bench driver (runs inside the bench image on the Compose backend network; synthetic tenants).
// Calls the api's private socket-authority contract (authorizeSocket) through core's own client,
// at a fixed concurrency (closed loop), against one address (the service address by default).
//
//   node /opt/bench/drive.js --target http://api-internal:7001 --concurrency 64 --seconds 60 \
//        [--tenants /run/ns-config/tenants.json] [--limit 1000]
//
// Prints one JSON line: calls, permitted/denied counts, latency percentiles, per-second throughput
// and the failure classes that matter for drain:
//   refused   no connection was established (the callee was not listening: not delivered)
//   inflight  the request was fully sent and the connection then failed before a complete answer
//             (an in-flight call lost; with the drain wait in place this should be zero)
//   notReady  an answered 503 SOCKET_IPC_NOT_READY
//   other     anything else
const fs = require('node:fs');
const http = require('node:http');
const transport = require('/opt/app/lib/server/internal-api/transport');
const contracts = require('/opt/app/lib/server/internal-api/contracts');

const args = process.argv.slice(2);
const opt = (name, value) => { const i = args.indexOf('--' + name); return i >= 0 ? args[i + 1] : value; };
const target = opt('target', 'http://api-internal:7001');
const concurrency = Number(opt('concurrency', '64')), seconds = Number(opt('seconds', '60'));
const tenants = JSON.parse(fs.readFileSync(opt('tenants', '/run/ns-config/tenants.json'), 'utf8')).tenants.slice(0, Number(opt('limit', '1000000')));
if (!tenants.length || !Number.isSafeInteger(concurrency) || concurrency < 1 || !(seconds > 0)) throw new Error('usage');

// Observe each request's connection and send state through the client's request injection point.
let current = null;
const request = (options, callback) => {
  const req = http.request(options, callback), state = current;
  req.on('socket', socket => { socket.once('connect', () => { state.connected = true; }); if (!socket.connecting) state.connected = true; });
  req.on('finish', () => { state.sent = true; });
  req.on('response', res => { state.answered = true; res.on('end', () => { state.complete = true; }); });
  return req;
};
const raw = transport.client({ url: target.replace(/\/?$/, '/'), trust: 'network', maxBytes: 1048576, timeoutMs: 10000 }, contracts.socketAuthority, request);
// --retry: realtime's own client (one retry of a not-ready authorize on a new connection).
const api = args.includes('--retry') ? require('/opt/app/lib/server/realtime/api-client').create(raw) : raw;

const out = { target, retry: args.includes('--retry'), concurrency, seconds, tenants: tenants.length, calls: 0, permitted: 0, denied: 0, refused: 0, inflight: 0, notReady: 0, other: 0, perSecond: [] };
const latencies = [];
const start = Date.now(), end = start + seconds * 1000;
let bucket = 0, bucketAt = start;
async function worker (w) {
  let i = w;
  while (Date.now() < end) {
    const tenant = tenants[i % tenants.length]; i += concurrency;
    const state = { connected: false, sent: false, answered: false, complete: false };
    const t0 = process.hrtime.bigint();
    try {
      current = state;
      const pending = api.authorizeSocket({ host: tenant.host, tenant: tenant.id, namespace: '/', credential: { token: tenant.dataToken } });
      current = null;
      const reply = await pending;
      if (reply.denied) out.denied++; else out.permitted++;
      latencies.push(Number(process.hrtime.bigint() - t0) / 1e6);
    } catch (error) {
      current = null;
      if (state.answered && error.notReady) out.notReady++;
      else if (!state.connected) out.refused++;
      else if (state.sent && !state.complete) out.inflight++;
      else out.other++;
    }
    out.calls++; bucket++;
    const now = Date.now();
    if (now - bucketAt >= 1000) { out.perSecond.push(bucket); bucket = 0; bucketAt = now; }
  }
}
Promise.all(Array.from({ length: concurrency }, (_, w) => worker(w))).then(() => {
  latencies.sort((a, b) => a - b);
  const p = q => latencies.length ? Math.round(latencies[Math.min(latencies.length - 1, Math.floor(q * latencies.length))] * 10) / 10 : null;
  const elapsed = (Date.now() - start) / 1000;
  Object.assign(out, { elapsedS: Math.round(elapsed * 10) / 10, perS: Math.round((out.permitted + out.denied) / elapsed), p50: p(0.5), p95: p(0.95), p99: p(0.99) });
  process.stdout.write(JSON.stringify(out) + '\n');
});
