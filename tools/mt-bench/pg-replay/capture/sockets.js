'use strict';
// sockets.js <N> <out.jsonl>: one websocket per tenant [0,N); logs frames (tenant, recv time, delta flag). Synthetic tenants only.
const fs = require('fs'), http = require('http'); const { io } = require('socket.io-client'); const c = require('./common');
const [N, outFile] = [Number(process.argv[2]), process.argv[3]]; const tenants = c.tenants(); const out = fs.openSync(outFile, 'a');
const lookup = (h, o, cb) => (o && o.all) ? cb(null, [{ address: '127.0.0.1', family: 4 }]) : cb(null, '127.0.0.1', 4);
const agent = new http.Agent({ keepAlive: true, lookup });
const stat = { connected: 0, authorized: 0, frames: 0, errors: 0, disconnects: 0, exchangeFail: 0 };
async function exchange (t) { const r = await c.request(t, 'GET', '/api/v2/authorization/request/' + encodeURIComponent(t.token)); if (r.status !== 200) { stat.exchangeFail++; return null; } return JSON.parse(r.body).token; }
function open (i, jwt) {
  const t = tenants[i];
  const s = io('http://' + t.host + ':' + c.BASE.port, { transports: ['websocket'], agent, reconnection: true, reconnectionDelay: 500, reconnectionDelayMax: 5000, timeout: 20000 });
  s.on('connect', () => { stat.connected++; s.emit('authorize', { client: 'web', token: jwt, history: 1 }, ack => { if (ack) stat.authorized++; }); });
  s.on('disconnect', () => { stat.disconnects++; }); s.on('connect_error', () => { stat.errors++; });
  s.on('dataUpdate', frame => { stat.frames++; fs.writeSync(out, JSON.stringify([i, Date.now(), frame?.delta ? 1 : 0]) + '\n'); });
}
(async () => { let n = 0; for (let i = 0; i < N; i++) { const jwt = await exchange(tenants[i]); if (jwt) open(i, jwt); if (++n % 20 === 0) await new Promise(r => setTimeout(r, 300)); }
  console.log(JSON.stringify({ opened: n, ...stat })); setInterval(() => console.log(JSON.stringify({ at: Date.now(), ...stat })), 10000); })();
