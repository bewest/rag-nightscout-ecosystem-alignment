'use strict';
// Samples every 2 s until killed: per site process CPU % (utime+stime delta from /proc/<pid>/stat over
// the wall interval; 100 = one core) and RSS (/proc/<pid>/statm), host load, and docker stats for the
// mongod and nginx containers. PIDs are re-read each sample (a restart replaces them).
//   node sample.js <deploy-dir> <out-dir> <mongo-container> <nginx-container>
const fs = require('node:fs'), path = require('node:path'), { execFile } = require('node:child_process');
const [dir, out, mongo, nginx] = process.argv.slice(2);
const TICK = 100, PAGE = 4096; // CLK_TCK and page size on this host (getconf)
const procF = path.join(out, 'proc.tsv'), dockF = path.join(out, 'docker-stats.tsv'), loadF = path.join(out, 'host-load.tsv');
fs.writeFileSync(procF, 't\tsite\tpid\tcpu_pct\trss_mib\n');
fs.writeFileSync(dockF, 't\tcontainer\tcpu_pct\tmem\n');
fs.writeFileSync(loadF, 't\tload1\tload5\tload15\n');
const last = new Map();
// mongod is sampled from /proc like the sites (row site = 'mongod'): docker stats takes ~5 s per call.
const mongodPid = Number(require('node:child_process').execFileSync('docker', ['inspect', '-f', '{{.State.Pid}}', mongo]).toString().trim());
function pids () {
  return [...fs.readdirSync(path.join(dir, 'pids')).map(i => [i, Number(fs.readFileSync(path.join(dir, 'pids', i), 'utf8'))]), ['mongod', mongodPid]];
}
function sampleProcs () {
  const t = Date.now() / 1000, rows = [];
  for (const [site, pid] of pids()) {
    try {
      const stat = fs.readFileSync(`/proc/${pid}/stat`, 'utf8'); const f = stat.slice(stat.lastIndexOf(')') + 2).split(' ');
      const ticks = Number(f[11]) + Number(f[12]);
      const rss = Number(fs.readFileSync(`/proc/${pid}/statm`, 'utf8').split(' ')[1]) * PAGE / 1048576;
      const prev = last.get(pid); last.set(pid, { t, ticks });
      if (prev) rows.push([t, site, pid, ((ticks - prev.ticks) / TICK / (t - prev.t) * 100).toFixed(1), rss.toFixed(1)].join('\t'));
    } catch { rows.push([t, site, pid, '', ''].join('\t')); } // process not running at this instant
  }
  fs.appendFileSync(procF, rows.join('\n') + '\n');
  fs.appendFileSync(loadF, [t, ...fs.readFileSync('/proc/loadavg', 'utf8').split(' ').slice(0, 3)].join('\t') + '\n');
}
let busy = false;
function sampleDocker () {
  if (busy) return; busy = true; const t = Date.now() / 1000;
  execFile('docker', ['stats', '--no-stream', '--format', '{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}', mongo, nginx], (e, so) => {
    busy = false; if (!e) fs.appendFileSync(dockF, so.split('\n').filter(Boolean).map(l => t + '\t' + l).join('\n') + '\n');
  });
}
sampleProcs(); sampleDocker();
setInterval(() => { sampleProcs(); sampleDocker(); }, 2000);
for (const s of ['SIGTERM', 'SIGINT']) process.on(s, () => process.exit(0));
