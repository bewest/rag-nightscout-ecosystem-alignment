'use strict';

// Bench instrument (preloaded with -r in each api replica; not core). Every 2 s prints one line
//   DIAGREP {"r":"api-2","t":<ms>,"elu":<0..1>,"cpuMain":<s>,"cpuAll":<s>,"authorize":n,"mutate":n,"lifecycle":n,"http":n,"inflight":n}
// counting requests by the server that received them: the private /authorize and /mutate
// (socket-authority contract), lifecycle-participant calls, and every other (public) request.
// Counters are cumulative; the reader differences them. The replica name is NS_BENCH_REPLICA.
const http = require('node:http');
const fs = require('node:fs');
const { performance } = require('node:perf_hooks');
const counts = { authorize: 0, mutate: 0, lifecycle: 0, http: 0 };
let inflight = 0;
const emit = http.Server.prototype.emit;
http.Server.prototype.emit = function (event, req, res) {
  if (event === 'request' && req && res) {
    const url = req.url || '';
    const key = url === '/authorize' ? 'authorize' : url === '/mutate' ? 'mutate'
      : req.headers['x-nightscout-internal-service'] === 'lifecycle-participant' ? 'lifecycle' : 'http';
    counts[key]++; inflight++;
    let done = false; const settle = () => { if (!done) { done = true; inflight--; } };
    res.once('finish', settle); res.once('close', settle);
  }
  return emit.apply(this, arguments);
};
const tick = () => {
  const ticks = path => { try { const f = fs.readFileSync(path, 'utf8').split(') ')[1].split(' '); return (Number(f[11]) + Number(f[12])) / 100; } catch { return null; } };
  return { main: ticks('/proc/self/task/' + process.pid + '/stat'), all: ticks('/proc/self/stat') };
};
let last = performance.eventLoopUtilization();
const timer = setInterval(() => {
  const now = performance.eventLoopUtilization(); const elu = performance.eventLoopUtilization(now, last); last = now;
  const cpu = tick();
  process.stdout.write('DIAGREP ' + JSON.stringify({ r: process.env.NS_BENCH_REPLICA || 'api', t: Date.now(), elu: Math.round(elu.utilization * 1000) / 1000,
    cpuMain: cpu.main, cpuAll: cpu.all, ...counts, inflight }) + '\n');
}, 2000);
timer.unref();
