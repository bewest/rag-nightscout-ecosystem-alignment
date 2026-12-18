'use strict';
// Reads "<service>\t<DIAGREP json>" lines (replicas.sh diag_window) and reports, per replica, the
// requests received and the main-thread figures between two millisecond timestamps:
//   node diag-window.js <raw> <t0 ms> <t1 ms>
// Counters are cumulative per process: the window is the last sample at or before t1 minus the last
// sample at or before t0 (a replica that restarted in the window is reported with restarted: true).
const fs = require('node:fs');
const [file, t0, t1] = process.argv.slice(2).map((v, i) => i ? Number(v) : v);
const rows = {};
for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
  const tab = line.indexOf('\t'); if (tab < 0) continue;
  try { (rows[line.slice(0, tab)] ||= []).push(JSON.parse(line.slice(tab + 1))); } catch {}
}
const out = { t0, t1, seconds: (t1 - t0) / 1000, replicas: {} };
for (const [service, samples] of Object.entries(rows)) {
  samples.sort((a, b) => a.t - b.t);
  const at = t => [...samples].reverse().find(s => s.t <= t);
  const a = at(t0) || samples[0], b = at(t1);
  if (!a || !b) continue;
  const inside = samples.filter(s => s.t > t0 && s.t <= t1);
  const restarted = inside.some((s, i) => i && s.authorize < inside[i - 1].authorize);
  const d = k => b[k] - a[k], secs = (b.t - a.t) / 1000;
  out.replicas[service] = { authorize: d('authorize'), mutate: d('mutate'), lifecycle: d('lifecycle'), http: d('http'),
    eluMean: inside.length ? Math.round(inside.reduce((x, s) => x + s.elu, 0) / inside.length * 1000) / 1000 : null,
    eluMax: inside.length ? Math.max(...inside.map(s => s.elu)) : null,
    mainCores: secs > 0 ? Math.round(d('cpuMain') / secs * 100) / 100 : null, allCores: secs > 0 ? Math.round(d('cpuAll') / secs * 100) / 100 : null,
    restarted };
}
const total = k => Object.values(out.replicas).reduce((x, r) => x + r[k], 0);
for (const k of ['authorize', 'http']) {
  const t = total(k); out[k] = t;
  out[k + 'Share'] = Object.fromEntries(Object.entries(out.replicas).map(([s, r]) => [s, t ? Math.round(r[k] / t * 1000) / 1000 : null]));
}
process.stdout.write(JSON.stringify(out) + '\n');
