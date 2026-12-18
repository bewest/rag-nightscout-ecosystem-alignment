'use strict';
// Bench-only preload for the api role (NODE_OPTIONS=--require /bench/instrument.cjs). Synthetic
// deployments only; never in an image. It counts, per measurement window: PostgreSQL statements
// and transactions by pool (application_name), operation-pool waits, Vault Transit calls by
// operation, main-thread and per-thread CPU (/proc/self/task), event-loop utilisation, GC pauses
// on the main thread, and, in a profiling window, a CPU profile and a sampled allocation profile
// that includes collected objects (so its total approximates bytes allocated).
//
// Control: HTTP on the unix socket BENCH_CONTROL_SOCKET (default /run/ns-ipc/bench-api.sock).
//   GET /start?profile=0|1&label=x   reset counters (and start profilers)
//   GET /stop                        stop; returns the window's JSON; profiles to BENCH_OUT/<label>.*
// The container's healthcheck runs node with the same NODE_OPTIONS: arm only in the api process.
if (!(/entrypoint\.js$/.test(process.argv[1] || '') && process.argv[2] === 'api')) return;
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const inspector = require('node:inspector');
const { performance, PerformanceObserver } = require('node:perf_hooks');

const OUT = process.env.BENCH_OUT || '/bench-out';
const CONTROL = process.env.BENCH_CONTROL_SOCKET || '/run/ns-ipc/bench-api.sock';
const TICK = 100; // USER_HZ on Linux
let pg;
try { pg = require(require.resolve('pg', { paths: ['/opt/app'] })); } catch { pg = null; }

const zero = () => ({ queries: 0, begin: 0, commit: 0, rollback: 0, byPool: {}, byStatement: {}, poolWaits: 0, poolWaitMs: 0,
  vault: {}, gc: { count: 0, ms: 0, byKind: {} } });
let w = zero();
const kinds = { 1: 'minor', 2: 'major', 4: 'incremental', 8: 'weakcb', 16: 'all' };

function classify (text) {
  const t = text.replace(/\s+/g, ' ').trim();
  if (/^BEGIN/i.test(t)) return 'BEGIN';
  if (/^COMMIT/i.test(t)) return 'COMMIT';
  if (/^ROLLBACK/i.test(t)) return 'ROLLBACK';
  // Normalise identifiers and literals so statements group by shape.
  return t.replace(/"[a-z0-9_]+"\./g, '').replace(/\$[0-9]+/g, '$').slice(0, 90);
}
if (pg) {
  const query = pg.Client.prototype.query;
  pg.Client.prototype.query = function (config, values, callback) {
    const text = typeof config === 'string' ? config : config && config.text;
    if (typeof text === 'string') {
      w.queries++;
      const k = classify(text);
      if (k === 'BEGIN') w.begin++; else if (k === 'COMMIT') w.commit++; else if (k === 'ROLLBACK') w.rollback++;
      const pool = (this.connectionParameters && this.connectionParameters.application_name) || 'unnamed';
      const row = w.byPool[pool] || (w.byPool[pool] = { queries: 0, begin: 0 });
      row.queries++; if (k === 'BEGIN') row.begin++;
      w.byStatement[pool + ' | ' + k] = (w.byStatement[pool + ' | ' + k] || 0) + 1;
    }
    return query.apply(this, arguments);
  };
  const connect = pg.Pool.prototype.connect;
  pg.Pool.prototype.connect = function (callback) {
    if (callback) return connect.call(this, callback);
    const started = performance.now(); const waiting = this.idleCount === 0 && this.totalCount >= this.options.max;
    return connect.call(this).then(client => {
      if (waiting) { w.poolWaits++; w.poolWaitMs += performance.now() - started; }
      return client;
    });
  };
}
const fetch0 = globalThis.fetch;
globalThis.fetch = function (input, init) {
  const url = String(input && input.url || input);
  const m = /\/v1\/[^/]+\/(encrypt|decrypt|hmac|verify|rewrap|sign)\//.exec(url);
  const key = m ? m[1] : (url.includes('/v1/') ? 'vault-other' : 'other');
  w.vault[key] = (w.vault[key] || 0) + 1;
  return fetch0.apply(this, arguments);
};
new PerformanceObserver(list => {
  for (const e of list.getEntries()) {
    w.gc.count++; w.gc.ms += e.duration;
    const k = kinds[e.detail && e.detail.kind] || String(e.detail && e.detail.kind);
    w.gc.byKind[k] = (w.gc.byKind[k] || 0) + e.duration;
  }
}).observe({ entryTypes: ['gc'] });

function threads () {
  const rows = {};
  for (const tid of fs.readdirSync('/proc/self/task')) {
    try {
      const stat = fs.readFileSync('/proc/self/task/' + tid + '/stat', 'utf8');
      const close = stat.lastIndexOf(')');
      const comm = stat.slice(stat.indexOf('(') + 1, close);
      const f = stat.slice(close + 2).split(' ');
      rows[tid] = { comm, ticks: Number(f[11]) + Number(f[12]) };
    } catch { /* thread exited */ }
  }
  return rows;
}
function cpuDelta (a, b) {
  const byComm = {}; let main = 0, total = 0;
  for (const [tid, row] of Object.entries(b)) {
    const d = (row.ticks - (a[tid] ? a[tid].ticks : 0)) * 1000 / TICK;
    total += d;
    if (Number(tid) === process.pid) main += d;
    else byComm[row.comm] = (byComm[row.comm] || 0) + d;
  }
  return { mainMs: main, totalMs: total, otherByThreadNameMs: byComm };
}

let session, window0 = null;
function post (method, params = {}) {
  return new Promise((resolve, reject) => session.post(method, params, (e, r) => e ? reject(e) : resolve(r)));
}
async function start (profile, label) {
  w = zero();
  window0 = { label, profile, at: performance.now(), elu: performance.eventLoopUtilization(), threads: threads(),
    cpu: process.cpuUsage(), heap: process.memoryUsage() };
  if (profile) {
    session = new inspector.Session(); session.connect();
    await post('Profiler.enable'); await post('Profiler.setSamplingInterval', { interval: 250 });
    await post('HeapProfiler.enable');
    await post('HeapProfiler.startSampling', { samplingInterval: 8192,
      includeObjectsCollectedByMajorGC: true, includeObjectsCollectedByMinorGC: true });
    await post('Profiler.start');
  }
  return { started: label };
}
async function stop () {
  if (!window0) throw new Error('not started');
  let profiles = null;
  if (window0.profile) {
    const cpu = (await post('Profiler.stop')).profile;
    const heap = (await post('HeapProfiler.stopSampling')).profile;
    session.disconnect(); session = null;
    fs.mkdirSync(OUT, { recursive: true });
    const base = path.join(OUT, window0.label);
    fs.writeFileSync(base + '.cpuprofile', JSON.stringify(cpu));
    fs.writeFileSync(base + '.heapprofile', JSON.stringify(heap));
    const sum = n => (n.selfSize || 0) + (n.children || []).reduce((s, c) => s + sum(c), 0);
    profiles = { cpu: base + '.cpuprofile', heap: base + '.heapprofile', sampledAllocatedBytes: sum(heap.head) };
  }
  const ms = performance.now() - window0.at;
  const elu = performance.eventLoopUtilization(window0.elu);
  const result = { label: window0.label, wallMs: ms, eventLoopUtilization: elu.utilization,
    cpu: cpuDelta(window0.threads, threads()), processCpuUs: process.cpuUsage(window0.cpu),
    heapUsedBefore: window0.heap.heapUsed, heapUsedAfter: process.memoryUsage().heapUsed, counters: w, profiles };
  window0 = null;
  return result;
}
try { fs.unlinkSync(CONTROL); } catch { /* absent */ }
const server = http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://bench');
    const body = url.pathname === '/start' ? await start(url.searchParams.get('profile') === '1', url.searchParams.get('label') || 'window')
      : url.pathname === '/stop' ? await stop() : url.pathname === '/gc' && global.gc ? (global.gc(), { gc: true }) : { error: 'unknown' };
    res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify(body));
  } catch (error) { res.writeHead(500); res.end(JSON.stringify({ error: String(error && error.message) })); }
});
server.listen(CONTROL, () => { try { fs.chmodSync(CONTROL, 0o600); } catch { /* best effort */ } });
server.unref();
