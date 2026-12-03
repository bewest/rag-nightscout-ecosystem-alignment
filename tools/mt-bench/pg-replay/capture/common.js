'use strict';
// Capture-lab helpers: tenants from the private primer roster (PGREPLAY_STATE), edge on 127.0.0.1:PGREPLAY_PORT. Synthetic only.
const http = require('http');
const STATE = process.env.PGREPLAY_STATE;
exports.tenants = () => require(STATE + '/primer/tenants.json').tenants.map(t => ({ id: t.id, host: t.host, token: t.dataToken }));
exports.BASE = { host: '127.0.0.1', port: Number(process.env.PGREPLAY_PORT) };
const agent = new http.Agent({ keepAlive: true, maxSockets: 64 });
exports.request = (t, method, path, body, timeout = 120000) => new Promise((resolve) => {
  const data = body === undefined ? null : Buffer.from(JSON.stringify(body));
  const req = http.request({ host: exports.BASE.host, port: exports.BASE.port, method, path, agent, timeout,
    headers: { host: t.host + ':' + exports.BASE.port, accept: 'application/json', ...(data ? { 'content-type': 'application/json', 'content-length': data.length } : {}) } }, res => {
    let b = ''; res.on('data', d => { b += d; }); res.on('end', () => resolve({ status: res.statusCode, body: b }));
  });
  req.on('timeout', () => req.destroy(new Error('timeout'))); req.on('error', e => resolve({ status: 0, body: String(e.code || e.message) }));
  req.end(data);
});
