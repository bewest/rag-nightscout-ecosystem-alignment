'use strict';

// Load-spread workload (host side; socket.io-client from a core checkout via NODE_PATH; synthetic
// tenants). For K tenants: one public HTTP token exchange through the edge (nginx -> api service),
// then one stock Socket.IO client that sends `authorize` (realtime -> api authorizeSocket over the
// private service address), held open for --hold ms, then closed. Prints one JSON line.
//
//   NODE_PATH=<core>/node_modules node sockets.js --base http://127.0.0.1:PORT --tenants FILE --count 200 [--hold 2000]
const fs = require('node:fs');
const http = require('node:http');
const { io } = require('socket.io-client');
const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, all) => (i % 2 ? a : [...a, [v.replace(/^--/, ''), all[i + 1]]]), []));
const base = new URL(args.base);
const tenants = JSON.parse(fs.readFileSync(args.tenants, 'utf8')).slice(0, Number(args.count || 200));
const HOLD = Number(args.hold || 2000);
const lookup = (hostname, options, cb) => (options && options.all) ? cb(null, [{ address: base.hostname, family: 4 }]) : cb(null, base.hostname, 4);
const agent = new http.Agent({ keepAlive: true, lookup, maxSockets: 64 });
const sleep = ms => new Promise(r => setTimeout(r, ms));
function get (t, p) {
  return new Promise(resolve => {
    const req = http.request({ host: base.hostname, port: base.port, path: p, agent, headers: { host: t.host, accept: 'application/json' }, timeout: 30000 },
      res => { let b = ''; res.on('data', d => { b += d; }); res.on('end', () => resolve({ status: res.statusCode, body: b })); });
    req.on('error', () => resolve({ status: 0 })); req.on('timeout', () => { req.destroy(); resolve({ status: 0 }); }); req.end();
  });
}
async function one (t, out) {
  const r = await get(t, '/api/v2/authorization/request/' + encodeURIComponent(t.token));
  if (r.status !== 200) { out.exchangeFailed++; return; }
  out.exchanged++;
  const jwt = JSON.parse(r.body).token;
  await new Promise(resolve => {
    const socket = io('http://' + t.host + ':' + base.port, { transports: ['polling'], agent, reconnection: false, timeout: 20000 });
    const finish = key => { out[key]++; clearTimeout(timer); setTimeout(() => { socket.close(); resolve(); }, key === 'authorized' ? HOLD : 0); };
    const timer = setTimeout(() => finish('timedOut'), 30000);
    socket.on('connect', () => socket.emit('authorize', { client: 'web', token: jwt, history: 1, status: true }, data => finish(data && data.read ? 'authorized' : 'refused')));
    socket.on('connect_error', () => finish('connectError'));
  });
}
(async () => {
  const out = { count: tenants.length, exchanged: 0, exchangeFailed: 0, authorized: 0, refused: 0, connectError: 0, timedOut: 0 };
  const queue = [...tenants];
  await Promise.all(Array.from({ length: 16 }, async () => { while (queue.length) { await one(queue.shift(), out); await sleep(5); } }));
  process.stdout.write(JSON.stringify(out) + '\n'); process.exit(0);
})();
