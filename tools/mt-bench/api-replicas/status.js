'use strict';
// Run inside one api replica (mounted at /opt/bench): GET a tenant's latest entry on this replica's
// own public listener (127.0.0.1:1337), not through the edge. Prints {replica, host, status, code}.
//   node /opt/bench/status.js <host> <token>
const http = require('node:http');
const [host, token] = process.argv.slice(2);
const req = http.request({ host: '127.0.0.1', port: 1337, path: '/api/v1/entries.json?count=1&token=' + encodeURIComponent(token), headers: { host, accept: 'application/json' }, timeout: 5000 },
  res => { let b = ''; res.on('data', d => { b += d; }); res.on('end', () => {
    let code = null; try { const v = JSON.parse(b); code = v.code || v.error || (Array.isArray(v) ? 'rows:' + v.length : null); } catch {}
    console.log(JSON.stringify({ replica: process.env.NS_BENCH_REPLICA, host, status: res.statusCode, code }));
  }); });
req.on('error', e => console.log(JSON.stringify({ replica: process.env.NS_BENCH_REPLICA, host, error: e.code })));
req.on('timeout', () => req.destroy(Object.assign(new Error(), { code: 'TIMEOUT' }))); req.end();
