'use strict';
// PG-SCALE replay driver. Replays transaction templates (templates.py output: the statements the core head's own builders
// emitted in a real-roles capture, with their parameters typed) against a restored fixture at the measured per-tenant
// rates, open loop, under the same database logins. It never slows down to keep pace: a transaction that cannot get a
// connection waits in its login's queue and the wait is recorded as backlog.
//
//   node driver.cjs <config.json>
// config: { templates, pg: {host, port, database}, passwords: {<login>: file}, adminPasswordFile, out,
//           points: [{name, tenants, rateFactor, seconds, rampSeconds}], pools: {<login>: n} | poolPer1k,
//           fixedRates: {<kind id or statement text>: units/s} (optional; replaces the roster-scaled rate of those kinds),
//           roster: {from: 'database'} , seed }
// Output (config.out): driver.jsonl (one line per 10 s interval per point: per kind and per class counts, errors,
// latency histograms, start delays, backlog, host CPU), points.jsonl (point marks), setup.json.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const rr = require('./resolve.cjs');

function loadPg () {
  for (const base of [process.env.PGREPLAY_APP || '/opt/app', process.cwd(), __dirname]) {
    try { return require(require.resolve('pg', { paths: [base] })); } catch { /* next */ }
  }
  throw new Error('PGREPLAY_PG_MODULE_MISSING');
}
const pg = loadPg();
// Values come back as text: the replay never interprets result types beyond binding a cell to a later parameter.
for (const oid of [20, 114, 1082, 1114, 1184, 3802, 1700, 1016, 199, 3807]) pg.types.setTypeParser(oid, v => v);

const config = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = config.out;
fs.mkdirSync(out, { recursive: true });
const write = (name, obj) => fs.appendFileSync(path.join(out, name), JSON.stringify(obj) + '\n');
const T = JSON.parse(fs.readFileSync(config.templates, 'utf8'));
const readSecret = file => fs.readFileSync(file, 'utf8').trim();

// ---- deterministic randomness (seeded) so two runs of one point issue the same sequence shape
let seed = BigInt(config.seed || 20261203) + BigInt(process.env.PGREPLAY_WORKER || 0) * 7919n;
function rand () { seed = (seed * 6364136223846793005n + 1442695040888963407n) & ((1n << 64n) - 1n); return Number(seed >> 11n) / 2 ** 53; }
const expo = rate => -Math.log(1 - rand()) / rate;

// ---- histograms: 20 log buckets per decade from 10 us to 100 s
const BUCKETS = 20 * 7;
const bucketOf = us => Math.max(0, Math.min(BUCKETS - 1, Math.floor(20 * Math.log10(Math.max(us, 10) / 10))));
const bucketUpper = b => 10 * 10 ** ((b + 1) / 20);
function hist () { return new Array(BUCKETS).fill(0); }
function quantile (h, q) {
  const n = h.reduce((a, b) => a + b, 0); if (!n) return null;
  let acc = 0; for (let b = 0; b < BUCKETS; b++) { acc += h[b]; if (acc >= q * n) return bucketUpper(b); }
  return bucketUpper(BUCKETS - 1);
}

// ---- value rehydration and substitution
const ISO = /\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})/g;
const UUIDRE = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi;
const HEX24 = /(?<![0-9a-f])[0-9a-f]{24}(?![0-9a-f])/g; // also after a bytea \\x prefix
// A notification cycle key ('realtime-cycle:generation=1:<64 hex>') is a new head per alarm cycle: made fresh with the request ids.
const CYCLE_KEY = /(generation=\d+:)([0-9a-f]{64})(?![0-9a-f])/g;
// JSON parameters (lean row batches) carry epoch-millisecond times as numbers (date, srv_modified, created_ms): moved
// with the ISO times, so a replayed row is new rather than an ON CONFLICT no-op on the captured (tenant, date, type).
const EPOCH_MS_IN_JSON = /([:\[,]\s*)(1\d{12})(?=\s*[,\]}])/g;
function shiftIso (text, shiftMs, lo, hi) {
  if (text.length > 1 && (text[0] === '[' || text[0] === '{')) {
    text = text.replace(EPOCH_MS_IN_JSON, (m, pre, n) => { const t = Number(n); return t >= lo && t <= hi ? pre + String(t + shiftMs) : m; });
  }
  return text.replace(ISO, m => { const t = Date.parse(m); if (!(t >= lo && t <= hi)) return m;
    const s = new Date(t + shiftMs).toISOString(); return m.endsWith('Z') ? s : s; });
}
function makeContext (sample, target, nowMs) {
  // One transaction instance: the source tenant's ids become the target's; times move by now - capture time; fresh
  // identifiers are consistent inside the instance.
  const shiftMs = nowMs - sample.t0Ms;
  return { sample, target, shiftMs, fresh: new Map(), results: [], labels: new Map(),
    lo: T.window.loMs, hi: T.window.hiMs };
}
// templates.py marks lean row label ids as "@@label:<n>@@" (T.labels[n] = [kind, value]); unresolved: null (no label).
const LABEL_MARK = /"@@label:(\d+)@@"/g;
function relabel (ctx, v) {
  if (v && typeof v === 'object' && !Buffer.isBuffer(v) && !(v instanceof Date)) {
    const text = JSON.stringify(v);
    return text.includes('@@label:') ? JSON.parse(relabel(ctx, text)) : v;
  }
  if (typeof v !== 'string' || !v.includes('@@label:')) return v;
  return v.replace(LABEL_MARK, (m, n) => { const l = T.labels && T.labels[Number(n)]; return (l && (ctx.labels.get(l[0] + '\u0000' + l[1]) || (ctx.target.labels && ctx.target.labels[Number(n)]))) || 'null'; });
}
function freshFor (ctx, value) {
  let v = ctx.fresh.get(value);
  if (!v) { v = /^[0-9a-f]{64}$/.test(value) ? crypto.randomBytes(32).toString('hex') : /^[0-9a-f]{24}$/.test(value) ? crypto.randomBytes(12).toString('hex') : crypto.randomUUID(); ctx.fresh.set(value, v); }
  return v;
}
function rewriteText (ctx, text, fresh) {
  if (typeof text !== 'string' || !text) return text;
  const src = ctx.sample.tenant;
  let s = text;
  if (src) s = s.split(src.id).join(ctx.target.id);
  if (fresh) {
    s = s.replace(UUIDRE, m => (src && m.toLowerCase() === src.id) || m.toLowerCase() === ctx.target.id ? m : freshFor(ctx, m.toLowerCase()));
    s = s.replace(HEX24, m => freshFor(ctx, m));
    s = s.replace(CYCLE_KEY, (m, pre, hex) => pre + freshFor(ctx, hex));
  } else if (ctx.fresh.size) {
    // a later statement of the unit names what an earlier one made fresh: the same new identifier
    for (const [from, to] of ctx.fresh) if (s.includes(from)) s = s.split(from).join(to);
  }
  return shiftIso(s, ctx.shiftMs, ctx.lo, ctx.hi);
}
function param (ctx, spec, raw, stmt) {
  switch (spec.t) {
    case 'tenant': return ctx.target.id;
    case 'key': return typeof raw === 'number' ? ctx.target.key : String(ctx.target.key);
    case 'bind': {
      const row = ctx.results[spec.s];
      const v = row && Object.prototype.hasOwnProperty.call(row, spec.col) ? row[spec.col] : undefined;
      if (v !== undefined) return v;
      break; // the earlier statement returned no row: keep the captured value
    }
    case 'timeMs': return typeof raw === 'number' ? raw + ctx.shiftMs : String(Number(raw) + ctx.shiftMs);
    case 'timeS': return typeof raw === 'number' ? raw + Math.round(ctx.shiftMs / 1000) : String(Number(raw) + Math.round(ctx.shiftMs / 1000));
    default: break;
  }
  return valueOf(ctx, raw, stmt.fresh);
}
function valueOf (ctx, raw, fresh) {
  if (raw === null || raw === undefined) return null;
  if (typeof raw === 'string') return rewriteText(ctx, raw, fresh);
  if (typeof raw !== 'object') return raw;
  if (raw.date) return rewriteText(ctx, raw.date, false);
  if (raw.bigint) return raw.bigint;
  if (raw.json !== undefined) { const text = rewriteText(ctx, raw.json, fresh); return raw.array ? JSON.parse(text) : text; }
  if (raw.text !== undefined) return rewriteText(ctx, raw.text, fresh);
  if (raw.buffer !== undefined) return Buffer.alloc(raw.buffer);
  return null;
}

// ---- roster of the target database (tenant id, storage key, class from the fixture manifest when given)
async function roster (admin) {
  const keys = (await admin.query('SELECT tenant_id::text AS id, tenant_key::text AS key FROM ' +
    (config.storageKeysNamespace || 'nsdemo_storagekeys') + '.storage_tenant_keys')).rows;
  const byId = new Map(keys.map(r => [r.id, Number(r.key)]));
  let tenants;
  if (config.manifest) {
    // The fixture manifest's ordinal order and generator role (deep, looping, cgm-only); its tenantKey is checked
    // against the restored storage keys below.
    const m = JSON.parse(fs.readFileSync(config.manifest, 'utf8'));
    tenants = m.tenants.map(t => ({ i: t.ordinal, id: t.id, cls: ['deep', 'cgm-only'].includes(t.role) ? t.role : 'looping', seeded: t.seeded !== false }))
      .filter(t => t.seeded).sort((a, b) => a.i - b.i);
  } else {
    tenants = [...byId.keys()].sort().map((id, i) => ({ i, id, cls: 'looping' }));
  }
  tenants = tenants.filter(t => byId.has(t.id)).map(t => ({ ...t, key: byId.get(t.id) }));
  return tenants;
}

// Lean rows name labels by per-installation id. The services intern a tenant's labels once and cache the ids, so most
// captured writes carry ids without interning them in the unit; the replay interns T.labels for every roster tenant
// at setup (the state a running stack reaches after its first writes) and resolves each marker from that table.
async function internLabels (admin, tenants) {
  const labels = T.labels || [];
  if (!labels.length) return 0;
  const fn = '"' + (config.storageKeysNamespace || 'nsdemo_storagekeys') + '".intern_storage_label';
  const kinds = labels.map(l => l[0]); const values = labels.map(l => l[1]);
  const started = Date.now();
  for (const t of tenants) {
    await admin.query('BEGIN');
    await admin.query("SELECT set_config('app.current_tenant_id', $1, true)", [t.id]);
    const r = await admin.query('SELECT ' + fn + '(k, v)::text AS id FROM unnest($1::text[], $2::text[]) WITH ORDINALITY AS x(k, v, n) ORDER BY n', [kinds, values]);
    await admin.query('COMMIT');
    t.labels = r.rows.map(row => row.id);
  }
  return { labels: labels.length, tenants: tenants.length, seconds: (Date.now() - started) / 1000 };
}

// A notification producer's state row exists in a running stack (the product inserts it on first use and then only
// updates it under a revision guard); a commission-local restore has none. Created once per tenant, as the labels are.
async function seedOutboxState (admin, tenants) {
  const seed = rr.stateSeed(T);
  if (!seed || config.seedOutboxState === false) return null;
  const started = Date.now();
  const r = await admin.query('INSERT INTO ' + seed.table + " (tenant_id, consumer, revision, config_identity, producer) SELECT t, $2, 1, $3, '{}'::jsonb FROM unnest($1::uuid[]) AS t ON CONFLICT DO NOTHING",
    [tenants.map(t => t.id), seed.consumer, seed.config]);
  return { table: seed.table, consumer: seed.consumer, inserted: r.rowCount, seconds: (Date.now() - started) / 1000 };
}

async function setPasswords (admin) {
  const out = {};
  for (const login of Object.keys(T.logins)) {
    const exists = (await admin.query('SELECT 1 FROM pg_roles WHERE rolname=$1 AND rolcanlogin', [login])).rowCount;
    if (!exists) { out[login] = 'ROLE_ABSENT'; continue; }
    const pw = crypto.randomBytes(24).toString('hex');
    await admin.query('ALTER ROLE ' + JSON.stringify(login) + " PASSWORD '" + pw + "'");
    out[login] = pw;
  }
  return out;
}

function cpuSample () {
  const line = fs.readFileSync('/proc/stat', 'utf8').split('\n')[0].trim().split(/\s+/).slice(1).map(Number);
  const idle = line[3] + (line[4] || 0); const total = line.reduce((a, b) => a + b, 0);
  let cg = null; try { cg = Number(/usage_usec (\d+)/.exec(fs.readFileSync('/sys/fs/cgroup/cpu.stat', 'utf8'))[1]); } catch { /* no cgroup v2 */ }
  return { at: Date.now(), idle, total, cgroupUsageUs: cg };
}

// The coordinator sets up (roster, login passwords), fixes every point's wall-clock window and forks
// config.workers processes; worker w replays the tenants whose ordinal position is w modulo the worker count, with its
// share of each login's pool, so the client side scales past one Node thread. Points run back to back on one schedule.
async function main () {
  const W = config.workers || 1;
  if (process.env.PGREPLAY_WORKER !== undefined) return worker(Number(process.env.PGREPLAY_WORKER), W);
  const admin = new pg.Client({ ...config.pg, user: config.adminUser || 'postgres', password: readSecret(config.adminPasswordFile) });
  await admin.connect();
  const tenantsAll = await roster(admin);
  const passwords = await setPasswords(admin);
  const labelled = await internLabels(admin, tenantsAll);
  const seeded = await seedOutboxState(admin, tenantsAll);
  await admin.end();
  const absent = Object.entries(passwords).filter(([, v]) => v === 'ROLE_ABSENT').map(([k]) => k);
  write('setup.json', { at: Date.now(), tenants: tenantsAll.length, absentLogins: absent, kinds: T.kinds.length, workers: W, labelled, seeded });
  if (absent.length && !config.allowAbsentLogins) throw new Error('PGREPLAY_LOGIN_ABSENT:' + absent.join(','));
  const maxTenants = Math.max(...config.points.map(p => p.tenants));
  if (tenantsAll.length < maxTenants) throw new Error('PGREPLAY_ROSTER_SHORT:' + tenantsAll.length + '<' + maxTenants);
  let at = Date.now() + (config.leadSeconds ?? 20) * 1000;
  const schedule = config.points.map(p => {
    const row = { ...p, startAt: at, endAt: at + p.seconds * 1000 };
    at = row.endAt + (config.gapSeconds ?? 60) * 1000;   // drain and pool turnover between points
    return row;
  });
  const shared = path.join(out, '.setup.private.json');
  fs.writeFileSync(shared, JSON.stringify({ tenants: tenantsAll, passwords, schedule }), { mode: 0o600 });
  const { fork } = require('node:child_process');
  const kids = Array.from({ length: W }, (_, w) => fork(__filename, process.argv.slice(2), { env: { ...process.env, PGREPLAY_WORKER: String(w) } }));
  for (const p of schedule) {
    setTimeout(() => write('points.jsonl', { point: p.name, event: 'start', at: p.startAt, tenants: p.tenants, rateFactor: p.rateFactor || 1,
      seconds: p.seconds, rampSeconds: p.rampSeconds || 0, workers: W }), Math.max(0, p.startAt - Date.now()));
    setTimeout(() => write('points.jsonl', { point: p.name, event: 'end', at: p.endAt }), Math.max(0, p.endAt - Date.now()));
  }
  const codes = await Promise.all(kids.map(k => new Promise(r => k.on('exit', c => r(c)))));
  fs.rmSync(shared, { force: true });
  write('setup.json', { at: Date.now(), done: true, workerExitCodes: codes });
  if (codes.some(c => c)) process.exit(1);
}

async function worker (w, W) {
  const setup = JSON.parse(fs.readFileSync(path.join(out, '.setup.private.json'), 'utf8'));
  const kinds = T.kinds.filter(k => setup.passwords[k.login] && setup.passwords[k.login] !== 'ROLE_ABSENT' && k.ratePerTenantPerS > 0);
  const logins = [...new Set(kinds.map(k => k.login))];
  if (config.resolveOwnRows !== false) for (const k of kinds) k.own = rr.classifyKind(k);
  for (const point of setup.schedule) {
    const mine = setup.tenants.slice(0, point.tenants).filter((_, i) => i % W === w);
    const load = point.tenants * (point.rateFactor || 1);
    const pools = {}, sizes = {};
    for (const login of logins) {
      const per1k = config.poolPer1k?.[login] ?? T.logins[login]?.poolPer1k ?? 1;
      sizes[login] = Math.max(1, Math.ceil(per1k * load / 1000 / W));
      pools[login] = new pg.Pool({ ...config.pg, user: login, password: setup.passwords[login], max: sizes[login], idleTimeoutMillis: 0,
        application_name: 'pgreplay-' + login });
    }
    // Open every pooled backend before the point starts and keep it (the serving pools keep theirs).
    await Promise.all(Object.entries(pools).map(async ([login, pool]) => {
      const held = await Promise.all(Array.from({ length: sizes[login] }, () => pool.connect()));
      held.forEach(c => c.release());
    }));
    if (w === 0) write('setup.json', { at: Date.now(), point: point.name, poolsPerWorker: sizes, workers: W });
    await new Promise(r => setTimeout(r, Math.max(0, point.startAt - Date.now())));
    await runPoint(point, mine, kinds, pools, w);
    await Promise.all(Object.values(pools).map(p => p.end()));
  }
}

// config.fixedRates: { "<kind id or text in one of its statements>": units per second over all workers }. A kind listed
// here is replayed at that rate whatever the roster and the point's rateFactor: for work the product does per process
// or per wake (the discovery sweep), not per tenant.
function fixedRate (k) {
  const fixed = config.fixedRates || {};
  if (fixed[k.id] !== undefined) return Number(fixed[k.id]);
  const hit = Object.entries(fixed).find(([m]) => k.statements.some(s => s.text.includes(m)));
  return hit ? Number(hit[1]) : undefined;
}

function runPoint (point, tenants, kinds, pools, w) {
  return new Promise(resolve => {
    const byClass = new Map();
    for (const t of tenants) { if (!byClass.has(t.cls)) byClass.set(t.cls, []); byClass.get(t.cls).push(t); }
    const startMs = point.startAt; const endMs = point.endAt; const rampMs = (point.rampSeconds || 0) * 1000;
    let interval = fresh(); let inflight = 0; let queued = 0; let last = cpuSample();
    const ownPools = rr.newPools();   // this worker's own notification requests (its tenants only)
    function fresh () { return { kinds: {}, classes: {}, errors: {}, startDelay: hist(), issued: 0, done: 0, own: {}, guards: 0 }; }
    const stats = (bag, key) => bag[key] || (bag[key] = { n: 0, stmts: 0, rows: 0, errors: 0, lat: hist() });
    // One scheduler tick every 2 ms fires every arrival that is due (Poisson per kind; ramped rate in the ramp).
    const arrivals = [];
    for (const k of kinds) {
      const fixed = fixedRate(k);
      const rate = fixed !== undefined ? fixed / (config.workers || 1) : k.ratePerTenantPerS * tenants.length * (point.rateFactor || 1);
      if (rate > 0) arrivals.push({ k, rate, next: startMs + 1000 * expo(rate) });
    }
    const tick = setInterval(() => {
      const now = Date.now();
      for (const a of arrivals) {
        while (a.next <= now && a.next < endMs) {
          const at = a.next; fire(a.k, at);
          const ramp = rampMs && at - startMs < rampMs ? Math.max(0.05, (at - startMs) / rampMs) : 1;
          a.next = at + 1000 * expo(a.rate * ramp);
        }
      }
    }, 2);
    function pick (k) {
      const sample = k.samples[Math.floor(rand() * k.samples.length)];
      const pool = (sample.tenant && byClass.get(sample.tenant.cls)) || tenants;
      const target = pool[Math.floor(rand() * pool.length)];
      return { sample, target };
    }
    async function fire (k, scheduledAt) {
      let { sample, target } = pick(k);
      // A follow-up of the request lifecycle works on a request this replay created (and its tenant).
      let entry = null;
      if (k.own && k.own.role !== 'create') {
        entry = rr.takeFor(k.own.role, ownPools, rand);
        const tally = interval.own[k.own.role] || (interval.own[k.own.role] = { hit: 0, miss: 0 });
        if (entry) { target = entry.target; tally.hit++; } else tally.miss++;
      }
      interval.issued++; queued++;
      const client = await pools[k.login].connect();
      queued--; inflight++;
      const began = Date.now(); interval.startDelay[bucketOf((began - scheduledAt) * 1000)]++;
      const ctx = makeContext(sample, target, began);
      const ks = stats(interval.kinds, k.id); const cs = stats(interval.classes, k.cls);
      const t0 = process.hrtime.bigint(); let failed = null;
      try {
        for (let i = 0; i < k.statements.length; i++) {
          const st = k.statements[i];
          if (st.gapUs >= 1000 && i > 0) await new Promise(r => setTimeout(r, Math.min(st.gapUs, 200000) / 1000));
          const values = st.params.map((spec, j) => param(ctx, spec, sample.params[i][j], st));
          if (entry && i === k.own.lookup) values[1] = entry.id;
          interval.guards += rr.rebindGuards(st, i, values, ctx.results);
          // templates.py masks the unit tenant's id in statement text as <uuid> (set_config literals in simple-protocol strings)
          const text = (sample.tenant ? st.text.split(sample.tenant.id).join(target.id) : st.text).split('<uuid>').join(target.id);
          const r = await client.query({ text, values: values.map(v => relabel(ctx, v)) });
          ctx.results[i] = r.rows && r.rows[0] ? r.rows[0] : null;
          // The unit's own label interning (kind, label, id rows): lean row JSON markers resolve to these ids.
          if (st.text.includes('intern_storage_label') && r.rows) for (const row of r.rows) if (row.kind && row.id) ctx.labels.set(row.kind + '\u0000' + row.label, String(row.id));
          ks.stmts++; ks.rows += r.rowCount || 0;
        }
      } catch (e) {
        failed = e.code || 'ERR';
        try { await client.query('ROLLBACK'); } catch { /* connection may be gone */ }
      }
      const us = Number(process.hrtime.bigint() - t0) / 1000;
      if (!failed && k.own) rr.recordSuccess(k.own.role, ownPools, entry, k.own.role === 'create' ? ctx.results[k.own.insert] : null, target);
      client.release(); inflight--;
      for (const s of [ks, cs]) { s.n++; s.lat[bucketOf(us)]++; if (failed) s.errors++; }
      if (failed) interval.errors[k.id + ':' + failed] = (interval.errors[k.id + ':' + failed] || 0) + 1;
      interval.done++;
    }
    const flushEvery = setInterval(() => {
      const now = cpuSample();
      const host = { busy: 1 - (now.idle - last.idle) / Math.max(1, now.total - last.total),
        cgroupCores: now.cgroupUsageUs !== null && last.cgroupUsageUs !== null ? (now.cgroupUsageUs - last.cgroupUsageUs) / ((now.at - last.at) * 1000) : null };
      last = now;
      const brief = bag => Object.fromEntries(Object.entries(bag).map(([k, s]) => [k, { n: s.n, stmts: s.stmts, rows: s.rows, errors: s.errors, p95us: quantile(s.lat, 0.95) }]));
      const summarize = bag => Object.fromEntries(Object.entries(bag).map(([k, s]) => [k, { n: s.n, stmts: s.stmts, rows: s.rows, errors: s.errors,
        p50us: quantile(s.lat, 0.5), p95us: quantile(s.lat, 0.95), p99us: quantile(s.lat, 0.99), hist: s.lat.map((v, b) => v ? [b, v] : null).filter(Boolean) }]));
      write('driver-' + w + '.jsonl', { point: point.name, worker: w, at: Date.now(), issued: interval.issued, done: interval.done, inflight, queued,
        startDelayP95us: quantile(interval.startDelay, 0.95), startDelayMaxBucketUs: quantile(interval.startDelay, 1), host,
        errors: interval.errors, classes: summarize(interval.classes), kinds: brief(interval.kinds),
        own: interval.own, ownPending: ownPools.pending.length, ownClaimed: ownPools.claimed.length, guardsRebound: interval.guards });
      if (config.stopQueued && queued > config.stopQueued) { write('points.jsonl', { point: point.name, worker: w, event: 'stop-backlog', at: Date.now(), queued }); finish(); }
      interval = fresh();
    }, 10000);
    let finished = false;
    function finish () {
      if (finished) return; finished = true;
      clearInterval(tick);
      clearInterval(flushEvery);
      const drainStart = Date.now();
      const wait = setInterval(() => {
        if ((inflight === 0 && queued === 0) || Date.now() - drainStart > 60000) {
          clearInterval(wait);
          write('points.jsonl', { point: point.name, worker: w, event: 'drained', at: Date.now(), inflight, queued });
          resolve();
        }
      }, 200);
    }
    setTimeout(finish, endMs - Date.now() + 50);
  });
}

main().catch(e => { write('setup.json', { at: Date.now(), fatal: String(e && e.stack || e) }); console.error(e); process.exit(1); });
