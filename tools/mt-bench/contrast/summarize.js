'use strict';
// Builds summary.json for one contrast run directory.  node summarize.js <run-dir> <sites>
// k6 and probe fields are read exactly as ../compose-baseline/summarize.js reads them.
const fs = require('node:fs'), path = require('node:path');
const dir = process.argv[2], sites = Number(process.argv[3]);
const read = f => { try { return fs.readFileSync(path.join(dir, f), 'utf8'); } catch { return null; } };
const kv = text => Object.fromEntries((text || '').split('\n').filter(Boolean).map(l => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1)]));
const tsv = text => { const [h, ...rows] = (text || '').split('\n').filter(Boolean); const k = (h || '').split('\t'); return rows.map(r => Object.fromEntries(r.split('\t').map((v, i) => [k[i], v]))); };
const phases = Object.fromEntries(Object.entries(kv(read('phases.txt'))).map(([k, v]) => [k, Number(v)]));
const windowOf = t => t >= phases.idle_start && t <= phases.idle_end ? 'idle' : t >= phases.load_start && t <= phases.load_end ? 'load' : null;
const mean = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : null;
const max = a => a.length ? Math.max(...a) : null;
const r1 = v => v === null || v === undefined ? null : Math.round(v * 10) / 10;
const mib = s => { const m = /^([\d.]+)([KMG]i?B)/.exec(s || ''); if (!m) return null; return Number(m[1]) * ({ KiB: 1 / 1024, MiB: 1, GiB: 1024, KB: 1 / 1024, MB: 1, GB: 1024 }[m[2]] || 1); };

let k6 = null;
const k6raw = read('k6-summary.json');
if (k6raw) {
  const m = JSON.parse(k6raw).metrics; const shapes = {};
  for (const [key, v] of Object.entries(m)) {
    const d = /^http_req_duration\{shape:(\w+)\}$/.exec(key);
    if (d) (shapes[d[1]] ||= {}).latencyMs = { p50: r1(v.med), p95: r1(v['p(95)']), p99: r1(v['p(99)']), max: r1(v.max), n: v.count };
    const f = /^http_req_failed\{shape:(\w+)\}$/.exec(key);
    if (f) (shapes[f[1]] ||= {}).failedRate = v.value ?? v.rate ?? null;
  }
  k6 = { shapes, requests: m.http_reqs?.count, rps: r1(m.http_reqs?.rate), droppedIterations: m.dropped_iterations?.count || 0,
    writesOk: m.writes_ok?.count || 0, writesUncertain: m.writes_uncertain?.count || 0, writesRefused: m.writes_refused?.count || 0,
    overall: m.http_req_duration && { p50: r1(m.http_req_duration.med), p95: r1(m.http_req_duration['p(95)']), p99: r1(m.http_req_duration['p(99)']) } };
}

// Site processes: per-site CPU and RSS, the hot site (0), and the all-site total per sample.
const procAll = tsv(read('proc.tsv')).filter(r => r.cpu_pct !== '');
const proc = procAll.filter(r => r.site !== 'mongod');
const processes = {};
for (const w of ['idle', 'load']) {
  const rows = proc.filter(r => windowOf(Number(r.t)) === w);
  const byT = new Map();
  for (const r of rows) { const a = byT.get(r.t) || { cpu: 0, rss: 0, n: 0 }; a.cpu += Number(r.cpu_pct); a.rss += Number(r.rss_mib); a.n++; byT.set(r.t, a); }
  const full = [...byT.values()].filter(a => a.n === sites); // samples that saw every site process
  const hot = rows.filter(r => r.site === '0'), cold = rows.filter(r => r.site !== '0');
  processes[w] = {
    samples: byT.size, fullSamples: full.length,
    totalCpuPctMean: r1(mean(full.map(a => a.cpu))), totalCpuPctMax: r1(max(full.map(a => a.cpu))),
    totalRssMiBMax: r1(max(full.map(a => a.rss))), totalRssMiBMean: r1(mean(full.map(a => a.rss))),
    perSiteCpuPctMean: r1(mean(rows.map(r => Number(r.cpu_pct)))), coldSiteCpuPctMean: r1(mean(cold.map(r => Number(r.cpu_pct)))),
    hotSiteCpuPctMean: r1(mean(hot.map(r => Number(r.cpu_pct)))), hotSiteCpuPctMax: r1(max(hot.map(r => Number(r.cpu_pct)))),
    perSiteRssMiBMean: r1(mean(rows.map(r => Number(r.rss_mib)))), perSiteRssMiBMax: r1(max(rows.map(r => Number(r.rss_mib)))),
  };
}
const containers = {};
for (const r of tsv(read('docker-stats.tsv'))) {
  const w = windowOf(Number(r.t)); if (!w) continue;
  const role = r.container.replace(/^ns-con-/, '').replace(/-n\d+$/, '');
  const c = (containers[role] ||= { idle: { cpu: [], rss: [] }, load: { cpu: [], rss: [] } });
  c[w].cpu.push(parseFloat(r.cpu_pct)); c[w].rss.push(mib((r.mem || '').split(' / ')[0]));
}
const cpuRss = Object.fromEntries(Object.entries(containers).map(([role, c]) => [role, Object.fromEntries(['idle', 'load'].map(w => [w,
  { cpuPctMean: r1(mean(c[w].cpu)), cpuPctMax: r1(max(c[w].cpu)), rssMiBMax: r1(max(c[w].rss)), samples: c[w].cpu.length }]))]));
// mongod from /proc (2 s cadence) replaces the docker stats CPU figure when present.
for (const w of ['idle', 'load']) {
  const rows = procAll.filter(r => r.site === 'mongod' && windowOf(Number(r.t)) === w);
  if (rows.length) { const c = ((cpuRss.mongo ||= {})[w] ||= {}); c.cpuPctMean = r1(mean(rows.map(r => Number(r.cpu_pct)))); c.cpuPctMax = r1(max(rows.map(r => Number(r.cpu_pct))));
    c.rssMiBMax = r1(max(rows.map(r => Number(r.rss_mib)))); c.samples = rows.length; c.instrument = '/proc'; }
}
const load = tsv(read('host-load.tsv'));
const loadIn = w => r1(mean(load.filter(r => windowOf(Number(r.t)) === w).map(r => Number(r.load1))));

// Disk: storage + index growth of the written collections across all sites, per stored run row.
const disk = text => {
  const o = { coll: {}, db: { data: 0, storage: 0, index: 0, n: 0 }, run: {} };
  for (const l of (text || '').split('\n').filter(Boolean)) {
    const p = l.split('\t');
    if (p[0] === 'db_bytes') { o.db.data += Number(p[2]); o.db.storage += Number(p[3]); o.db.index += Number(p[4]); o.db.n++; }
    if (p[0] === 'coll') { const c = (o.coll[p[2]] ||= { docs: 0, bytes: 0, size: 0 }); c.docs += Number(p[3]); c.size += Number(p[4]); c.bytes += Number(p[5]) + Number(p[6]); }
    if (p[0] === 'run_rows') o.run[p[1]] = { rows: Number(p[2]), bsonBytes: Number(p[3]) };
  }
  return o;
};
const d0 = disk(read('disk-before.txt')), d1 = disk(read('disk.txt')), de = disk(fs.existsSync(path.join(dir, '..', 'disk-empty.txt')) ? fs.readFileSync(path.join(dir, '..', 'disk-empty.txt'), 'utf8') : '');
let diskOut = null;
if (Object.keys(d1.run).length) {
  const per = {};
  for (const k of ['entries', 'devicestatus', 'treatments']) {
    const rows = d1.run[k]?.rows || 0, grown = (d1.coll[k]?.bytes || 0) - (d0.coll[k]?.bytes || 0);
    per[k] = { rows, storageGrowthBytes: grown, bytesPerRow: rows ? Math.round(grown / rows) : null, bsonBytesPerRow: rows ? Math.round(d1.run[k].bsonBytes / rows) : null };
  }
  const day = f => ['entries', 'devicestatus', 'treatments'].reduce((a, k) => a + (per[k][f] || 0) * 288, 0);
  diskOut = { perDomain: per, bytesPerSiteDay: day('bytesPerRow'), bsonBytesPerSiteDay: day('bsonBytesPerRow'),
    emptySiteBytes: de.db.n ? Math.round((de.db.storage + de.db.index) / de.db.n) : null,
    allSitesStorageIndexBytes: d1.db.storage + d1.db.index };
}
// MongoDB server-side operation time per phase: `top` time over the site databases (cumulative µs).
const ops = [0, 1, 2].map(k => { try { return JSON.parse(read(`dbops-${k}.json`)); } catch { return null; } });
const dbPhase = (a, b) => {
  if (!a || !b) return null; const sec = b.t - a.t;
  return { seconds: r1(sec), dbMsPerSec: r1((b.topUs - a.topUs) / 1000 / sec), opsPerSec: r1((b.topOps - a.topOps) / sec),
    readWriteLatencyMsPerSec: r1(((b.reads.us - a.reads.us) + (b.writes.us - a.writes.us)) / 1000 / sec), connections: b.connections };
};
const db = { idle: dbPhase(ops[0], ops[1]), load: dbPhase(ops[1], ops[2]) };
// Marginal cost per site (tenant) in the units the multitenant lanes report.
const perMin = pct => pct === null || pct === undefined ? null : r1(pct / 100 * 60000 / sites);
const marginal = Object.fromEntries(['idle', 'load'].map(w => {
  const p = processes[w] || {}, mg = cpuRss.mongo?.[w] || {}, ng = cpuRss.nginx?.[w] || {};
  const app = perMin(p.totalCpuPctMean), mongoCpu = perMin(mg.cpuPctMean), nginxCpu = perMin(ng.cpuPctMean);
  return [w, { appCpuMsPerTenantMinute: app, mongoCpuMsPerTenantMinute: mongoCpu, nginxCpuMsPerTenantMinute: nginxCpu,
    totalCpuMsPerTenantMinute: app === null ? null : r1(app + (mongoCpu || 0) + (nginxCpu || 0)),
    appRssMiBPerTenant: p.totalRssMiBMean ? r1(p.totalRssMiBMean / sites) : null, mongoRssMiBPerTenant: mg.rssMiBMax ? r1(mg.rssMiBMax / sites) : null,
    dbMsPerTenantMinute: db[w] ? r1(db[w].dbMsPerSec * 60 / sites) : null }];
}));
const oracleText = read('oracle.txt') || '';
const verdict = /ORACLE (GREEN|RED)[^\n]*/.exec(oracleText);
const restartLog = read('restart.log') || '';
const workload = (() => { try { return JSON.parse(read('bench.json')); } catch { return null; } })();
const summary = {
  shape: 'single-site processes', tenants: sites, runid: (read('runid') || '').trim(), workload,
  host: { before: kv(read('host-before.txt')), after: kv(read('host-after.txt')), load1MeanIdle: loadIn('idle'), load1MeanLoad: loadIn('load') },
  deploy: (() => { try { return JSON.parse(fs.readFileSync(path.join(dir, '..', 'deploy.json'), 'utf8')); } catch { return null; } })(),
  phases, k6, fanout: (() => { try { return JSON.parse(read('fanout.json')); } catch { return null; } })(),
  processes, cpuRss, db, marginal, disk: diskOut, oracle: verdict ? verdict[0] : 'UNMEASURED', restartLog: restartLog.trim() || null,
};
process.stdout.write(JSON.stringify(summary, null, 2) + '\n');
