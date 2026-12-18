'use strict';
// Reduce a .cpuprofile and a sampled .heapprofile (instrument.cjs) to ranked tables per call.
//   node reduce.js <base path without extension> <calls> [top]
// Self time by function (file:line, paths from /opt/app), inclusive time of the frames named in
// FRAMES, self time by category, and sampled allocation by function and by inclusive frame.
const fs = require('node:fs');
const [base, callsArg, topArg] = process.argv.slice(2);
const calls = Number(callsArg), TOP = Number(topArg || 25);
const cpu = JSON.parse(fs.readFileSync(base + '.cpuprofile', 'utf8'));
const heap = JSON.parse(fs.readFileSync(base + '.heapprofile', 'utf8'));
const short = url => (url || '').replace(/^file:\/\//, '').replace(/^\/opt\/app\//, '');
const where = cf => (cf.url ? short(cf.url) + ':' + (cf.lineNumber + 1) : '(' + (cf.functionName || 'native') + ')');
const name = cf => (cf.functionName || '(anonymous)') + ' ' + where(cf);

// CPU: sample time per node from timeDeltas.
const nodes = new Map(cpu.nodes.map(n => [n.id, n]));
const parent = new Map(); for (const n of cpu.nodes) for (const c of n.children || []) parent.set(c, n.id);
const selfUs = new Map();
for (let i = 0; i < cpu.samples.length; i++) selfUs.set(cpu.samples[i], (selfUs.get(cpu.samples[i]) || 0) + (cpu.timeDeltas[i] || 0));
const totalUs = [...selfUs.values()].reduce((a, b) => a + b, 0);
const idleUs = [...selfUs].filter(([id]) => nodes.get(id).callFrame.functionName === '(idle)').reduce((a, [, v]) => a + v, 0);
const busyUs = totalUs - idleUs;
const bySelf = new Map(), byCat = new Map(), inclusive = new Map();
function category (cf) {
  const u = short(cf.url), f = cf.functionName;
  if (f === '(garbage collector)') return 'GC (main-thread pauses)';
  if (f === '(idle)') return 'idle';
  if (f === '(program)') return '(program)';
  if (/node_modules\/pg-protocol\//.test(u)) return 'pg-protocol (wire parse/serialize)';
  if (/node_modules\/pg\//.test(u)) return 'pg (client/pool)';
  if (/node_modules\/pg-pool\//.test(u)) return 'pg-pool';
  if (/node_modules\/shiro-trie\//.test(u)) return 'shiro-trie';
  if (/undici|internal\/deps\/undici/.test(u)) return 'undici (fetch, Vault)';
  if (/^node:internal\/(http|_http)|node:_http|node:http/.test(u)) return 'node http';
  if (/^node:internal\/(streams|net|stream_base)|node:net|node:stream/.test(u)) return 'node streams/net';
  if (/^node:internal\/crypto|node:crypto/.test(u)) return 'node crypto';
  if (/^node:internal\/async_hooks|async_local_storage|node:async_hooks/.test(u)) return 'async_hooks/ALS';
  if (/^node:/.test(u)) return 'node other';
  if (/node_modules\/(ajv|@exodus|json-schema)/.test(u) || /schema\.js$/.test(u)) return 'schema validation';
  if (/^lib\//.test(u)) return 'lib/' + u.split('/')[1] + (u.split('/')[2] && !u.split('/')[2].endsWith('.js') ? '/' + u.split('/')[2] : '');
  if (/node_modules\//.test(u)) return 'node_modules/' + u.split('node_modules/')[1].split('/')[0];
  if (!u) return 'native/builtin (' + (f || '?') + ')';
  return 'other';
}
for (const [id, us] of selfUs) {
  const cf = nodes.get(id).callFrame; if (cf.functionName === '(idle)') continue;
  const k = name(cf); bySelf.set(k, (bySelf.get(k) || 0) + us);
  const c = category(cf); byCat.set(c, (byCat.get(c) || 0) + us);
  // inclusive: add to every distinct ancestor frame name once
  const seen = new Set(); let cur = id;
  while (cur !== undefined) { const nm = name(nodes.get(cur).callFrame); if (!seen.has(nm)) { seen.add(nm); inclusive.set(nm, (inclusive.get(nm) || 0) + us); } cur = parent.get(cur); }
}
const ms = us => +(us / 1000 / calls).toFixed(3);
const pct = us => +(100 * us / busyUs).toFixed(1);
const table = (m, n = TOP) => [...m].sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => ({ msPerCall: ms(v), pctBusy: pct(v), frame: k }));
const lib = new Map([...inclusive].filter(([k]) => / lib\//.test(k)));

// Heap sampling: self bytes per node; inclusive per frame.
const hSelf = new Map(), hIncl = new Map(), hCat = new Map(); let hTotal = 0;
(function walk (n, stack) {
  const k = name(n.callFrame); const here = stack.includes(k) ? stack : stack.concat(k);
  if (n.selfSize) {
    hTotal += n.selfSize; hSelf.set(k, (hSelf.get(k) || 0) + n.selfSize);
    for (const s of here) hIncl.set(s, (hIncl.get(s) || 0) + n.selfSize);
    const c = category(n.callFrame); hCat.set(c, (hCat.get(c) || 0) + n.selfSize);
  }
  for (const c of n.children || []) walk(c, here);
})(heap.head, []);
const kib = b => +(b / 1024 / calls).toFixed(2);
const htable = (m, n = TOP) => [...m].sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => ({ KiBPerCall: kib(v), pct: +(100 * v / hTotal).toFixed(1), frame: k }));

console.log(JSON.stringify({ calls, profiledMs: totalUs / 1000, busyMsPerCall: ms(busyUs), idlePct: +(100 * idleUs / totalUs).toFixed(1),
  byCategory: table(byCat, 40), selfTop: table(bySelf), libInclusiveTop: table(lib, 40),
  allocation: { sampledKiBPerCall: kib(hTotal), byCategory: htable(hCat, 30), selfTop: htable(hSelf), libInclusiveTop: htable(new Map([...hIncl].filter(([k]) => / lib\//.test(k))), 40) } }, null, 1));
