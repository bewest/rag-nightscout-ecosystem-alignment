'use strict';
// Synthetic upstream Nightscout for the vcpool connector workload. One process serves many
// synthetic single-tenant "sites" under /s/<site>/, each with its own source token, and answers
// only what the nightscout-connect Nightscout source reads (lib/sources/nightscout.js in the
// core image's nightscout-connect):
//   GET /s/<site>/api/v2/authorization/request/<token>   -> { token, iat, exp } (the bearer)
//   GET /s/<site>/api/v1/entries.json?find[dateString][$gt]=ISO&count=N
//   GET /s/<site>/api/v1/treatments.json?find[created_at][$gt]=ISO&count=N
//   GET /s/<site>/api/v1/devicestatus.json?find[created_at][$gt]=ISO&count=N
//   GET /s/<site>/api/v1/profiles.json, /api/v1/profile.json -> []
// and what the product's legacy move reads of a site (core lib/legacy-move/credentials.js, the loader's REST source
// lib/tenant-archive/sources/rest.js through comparator readWindow), with `api-secret: sha1(<site secret>)`:
//   GET /s/<site>/api/v2/authorization/roles, /subjects   -> shipping-style roles and two synthetic subjects
//   GET /s/<site>/api/v1/entries.json?find[date][$lt]=<ms>&count=1               (the oldest-record probe)
//   GET /s/<site>/api/v1/entries.json?find[date][$gte]=<ms>&find[date][$lt]=<ms>&count=N   (a window, [from, to))
//   the same on treatments and devicestatus with find[created_at][...]=<ISO>; food.json and activity.json -> []
// A site is "<site>": "<token>" (history from UPSTREAM_HISTORY_START_MS) or "<site>": {"secret", "historyStartMs"[, "shape"]}
// (a migrating site with its own history depth; shape "lcoh-v1" serves L-COH's Loop-shaped legacy records, see LCOH). A migrating site also answers at the root path of its own origin
// (Host: <site>[:port]), which is what the legacy move enrolls.
// Data is synthetic looping data, a pure function of (site, time): a CGM entry and a loop
// devicestatus every 5 minutes, a correction bolus every 30 minutes, each visible once the clock
// passes its timestamp, from historyStartMs on. The scorer uses the same generator, so the
// expected set is known without asking the server (a stopped server still has expectations).
//
//   node upstream.cjs serve      env UPSTREAM_SITES_FILE (JSON {"<site>": "<token>"}), UPSTREAM_HISTORY_START_MS, PORT,
//                                UPSTREAM_TIMING (aid-v1 default, or stress-20-40; see TIMINGS)
// Synthetic data only; no clinical meaning.
const crypto = require('node:crypto');
const http = require('node:http');
const fs = require('node:fs');

const STEP = 5 * 60 * 1000;
const KINDS = Object.freeze({
  entries: { field: 'dateString', every: 1 },
  devicestatus: { field: 'created_at', every: 1 },
  treatments: { field: 'created_at', every: 6 },
});
// When devicestatus and treatments reach the upstream after each glucose reading: [base ms, jitter ms).
// aid-v1 (default): an AID system uploads within a few seconds of the reading it acted on (maintainer,
// 2026-11-24: not expected later than about 18 s). stress-20-40: the earlier fixed 20 s / 40 s, which
// nightscout-connect's poll alignment (reading + 18..36 s) misses for treatments, so they wait a cycle.
const TIMINGS = Object.freeze({
  'aid-v1': Object.freeze({ entries: [0, 0], devicestatus: [2000, 3000], treatments: [4000, 3000] }),
  'stress-20-40': Object.freeze({ entries: [0, 0], devicestatus: [20000, 0], treatments: [40000, 0] }),
});
const DEFAULT_TIMING = 'aid-v1';
const hex = text => crypto.createHash('sha1').update(text).digest('hex').slice(0, 24);
// Per-site phase so sites do not all land on the same instant (0..290 s in 10 s steps).
const phase = site => (Number.parseInt(hex('phase:' + site).slice(0, 6), 16) % 30) * 10000;
function timingOf (name = DEFAULT_TIMING) {
  if (!Object.hasOwn(TIMINGS, name)) throw new Error('UPSTREAM_TIMING_UNKNOWN');
  return TIMINGS[name];
}
// The offset is a pure function of (site, kind, k, timing): the jitter is hashed, so the scorer
// regenerates exactly what the server served.
function offset (site, kind, k, timing) {
  const [base, jitter] = timingOf(timing)[kind];
  return base + (jitter ? Number.parseInt(hex('jitter:' + site + ':' + kind + ':' + k).slice(0, 6), 16) % jitter : 0);
}

function at (site, kind, k, timing) { return k * STEP + phase(site) + offset(site, kind, k, timing); }
function record (site, kind, k, timing) {
  const t = at(site, kind, k, timing), iso = new Date(t).toISOString(), id = hex(site + ':' + kind + ':' + k);
  const sgv = 110 + Math.round(45 * Math.sin(k / 9 + Number.parseInt(hex(site).slice(0, 4), 16)));
  if (kind === 'entries') return { _id: id, type: 'sgv', sgv, direction: 'Flat', device: 'synthetic-upstream', date: t, dateString: iso };
  if (kind === 'devicestatus') {
    return { _id: id, created_at: iso, device: 'synthetic-loop',
      loop: { timestamp: iso, iob: { iob: 1.2, timestamp: iso }, cob: { cob: 0, timestamp: iso },
        predicted: { startDate: iso, values: [sgv, sgv - 2, sgv - 4, sgv - 5, sgv - 6, sgv - 6] } } };
  }
  return { _id: id, created_at: iso, eventType: 'Correction Bolus', insulin: 0.5, enteredBy: 'synthetic-upstream' };
}
// Records of `kind` with historyStart <= time <= until, newest first. `since` is exclusive.
function records (site, kind, { historyStartMs, sinceMs = -Infinity, untilMs, limit = Infinity, timing }) {
  const spec = KINDS[kind], out = [];
  for (let k = Math.floor((untilMs - phase(site)) / STEP) + 1; out.length < limit; k--) {
    const t = at(site, kind, k, timing);
    if (t > untilMs) continue;
    if (t < historyStartMs || t <= sinceMs) break;
    if (k % spec.every === 0) out.push(record(site, kind, k, timing));
  }
  return out;
}
// L-COH's synthetic legacy source (local runs/r5-lab-coh-20261130/lab/legacy.js, ported unchanged in shape): records on
// fixed grids anchored at the epoch (entries 300 s, devicestatus 230 s, treatments 580 s; about 813 records a day), a Loop
// devicestatus with 72 predicted values, a temp basal or correction bolus by grid index. Ids derive from (site, kind, time).
// Used only for migrating cohort sites (shape lcoh-v1); the connector lab's sites keep the generator above.
const LCOH = Object.freeze({ entries: 300000, devicestatus: 230000, treatments: 580000 });
const md5 = text => crypto.createHash('md5').update(text).digest('hex');
const lcohId = (site, kind, t) => md5(site + kind[0] + t).slice(0, 24);
function lcohRecord (site, kind, k) {
  const t = k * LCOH[kind], iso = new Date(t).toISOString();
  if (kind === 'entries') {
    return { _id: lcohId(site, 'e', t), device: 'synthetic-cgm', date: t, dateString: iso, sysTime: iso, utcOffset: 0, type: 'sgv',
      sgv: 90 + ((k * 7) % 120), direction: 'Flat' };
  }
  if (kind === 'treatments') {
    return k % 3
      ? { _id: lcohId(site, 't', t), eventType: 'Temp Basal', created_at: iso, utcOffset: 0, enteredBy: 'synthetic', duration: 30, rate: 0.5, absolute: 0.5 }
      : { _id: lcohId(site, 't', t), eventType: 'Correction Bolus', created_at: iso, utcOffset: 0, enteredBy: 'synthetic', insulin: 0.5 };
  }
  const values = [];
  for (let i = 0; i < 72; i++) values.push(80 + ((i + k) % 60));
  return { _id: lcohId(site, 'd', t), device: 'loop://synthetic', created_at: iso, utcOffset: 0,
    loop: { name: 'Loop', version: '3.4', timestamp: iso, iob: { iob: 1.2, timestamp: iso }, cob: { cob: 12, timestamp: iso },
      predicted: { startDate: iso, values }, enacted: { timestamp: iso, rate: 0.5, duration: 30, received: true } },
    uploader: { battery: 80 } };
}
function lcohRecords (site, kind, { historyStartMs, sinceMs = -Infinity, untilMs, limit = Infinity }) {
  const P = LCOH[kind], out = [];
  const lo = Math.ceil(Math.max(historyStartMs, Number.isFinite(sinceMs) ? sinceMs + 1 : -Infinity) / P);
  for (let k = Math.floor(untilMs / P); k >= lo && out.length < limit; k--) out.push(lcohRecord(site, kind, k));
  return out;
}

// The identity a stored copy keeps: the record time in ms (entries `date`, others `created_at`).
const keyOf = (kind, doc) => kind === 'entries' ? Number(doc.date) : Date.parse(doc.created_at);

function bearerFor (secret, site, token) { return 'synthetic.' + crypto.createHmac('sha256', secret).update(site + ':' + token).digest('hex'); }

// The bounds a v1 find query puts on a kind's time field, as [sinceMs exclusive, untilMs inclusive]: $gt/$gte/$lt/$lte
// on entries `date` (ms) or `dateString`, and on `created_at` (ISO) elsewhere. null when a value does not parse.
function bounds (kind, params) {
  const fields = kind === 'entries' ? ['date', 'dateString'] : ['created_at'];
  let since = -Infinity, until = Infinity;
  for (const field of fields) {
    for (const op of ['$gt', '$gte', '$lt', '$lte']) {
      const raw = params.get('find[' + field + '][' + op + ']');
      if (raw === null) continue;
      const ms = field === 'date' ? Number(raw) : Date.parse(raw);
      if (!Number.isFinite(ms)) return null;
      if (op === '$gt') since = Math.max(since, ms);
      if (op === '$gte') since = Math.max(since, ms - 1);
      if (op === '$lt') until = Math.min(until, ms - 1);
      if (op === '$lte') until = Math.min(until, ms);
    }
  }
  return [since, until];
}
const siteSecret = value => typeof value === 'string' ? value : value.secret;
const sha1 = text => crypto.createHash('sha1').update(text).digest('hex');
// What enroll carries from a site (credentials.js mapLegacy): roles as the shipping defaults hold them, two subjects.
const ROLES = Object.freeze([{ name: 'admin', permissions: ['*'] }, { name: 'readable', permissions: ['*:*:read'] }]);
const subjects = site => [{ _id: hex('subject:' + site + ':uploader'), name: 'uploader', roles: ['admin'], notes: 'synthetic' },
  { _id: hex('subject:' + site + ':follower'), name: 'follower', roles: ['readable'], notes: 'synthetic' }];

function createServer ({ sites, historyStartMs, now = Date.now, secret = crypto.randomBytes(16), timing = DEFAULT_TIMING }) {
  timingOf(timing);
  const historyOf = site => typeof sites[site] === 'object' ? sites[site].historyStartMs : historyStartMs;
  const shapeOf = site => (typeof sites[site] === 'object' && sites[site].shape) || 'upstream-v1';
  for (const site of Object.keys(sites)) if (!['upstream-v1', 'lcoh-v1'].includes(shapeOf(site))) throw new Error('UPSTREAM_SHAPE_UNKNOWN');
  const counters = { requests: 0, refused: 0, served: 0 };
  const server = http.createServer((req, res) => {
    counters.requests += 1;
    const reply = (status, body) => { res.writeHead(status, { 'content-type': 'application/json' }); res.end(JSON.stringify(body)); };
    const url = new URL(req.url, 'http://upstream.invalid');
    if (url.pathname === '/healthz') return reply(200, { ok: true, ...counters });
    // A migrating site (object form) is also its own origin: the legacy move enrolls a bare origin and calls
    // <origin>/api/... (core lib/legacy-move/credentials.js), so a request at the root path names its site by the first
    // label of its Host header (one Service per cohort site, connectors.py cohort_services).
    const byHost = /^([a-z0-9-]{1,32})(?:[.:]|$)/.exec(String(req.headers.host || ''));
    const m = /^\/s\/([a-z0-9-]{1,32})(\/api\/.*)$/.exec(url.pathname) ||
      (byHost && typeof sites[byHost[1]] === 'object' && Object.hasOwn(sites, byHost[1]) && /^\/api\//.test(url.pathname) ? [null, byHost[1], url.pathname] : null);
    if (req.method !== 'GET' || !m || !Object.hasOwn(sites, m[1])) { counters.refused += 1; return reply(404, { status: 404 }); }
    const [, site, route] = m;
    const auth = /^\/api\/v2\/authorization\/request\/([^/]+)$/.exec(route);
    const token = siteSecret(sites[site]);
    if (auth) {
      if (auth[1] !== token) { counters.refused += 1; return reply(401, { status: 401 }); }
      const iat = Math.floor(now() / 1000);
      return reply(200, { token: bearerFor(secret, site, token), iat, exp: iat + 8 * 3600 });
    }
    const viaSecret = req.headers['api-secret'] === sha1(token);
    if (!viaSecret && req.headers.authorization !== 'Bearer ' + bearerFor(secret, site, token)) { counters.refused += 1; return reply(401, { status: 401 }); }
    if (route === '/api/v2/authorization/roles') return reply(200, ROLES);
    if (route === '/api/v2/authorization/subjects') return reply(200, subjects(site));
    if (['/api/v1/profiles.json', '/api/v1/profile.json', '/api/v1/food.json', '/api/v1/activity.json'].includes(route)) return reply(200, []);
    const coll = /^\/api\/v1\/(entries|treatments|devicestatus)\.json$/.exec(route);
    if (!coll) { counters.refused += 1; return reply(404, { status: 404 }); }
    const kind = coll[1], window = bounds(kind, url.searchParams);
    const count = Math.min(Number(url.searchParams.get('count') || 10), 10000);
    if (!window || !Number.isSafeInteger(count) || count < 1) { counters.refused += 1; return reply(400, { status: 400 }); }
    const read = shapeOf(site) === 'lcoh-v1' ? lcohRecords : records;
    const out = read(site, kind, { historyStartMs: historyOf(site), sinceMs: window[0], untilMs: Math.min(now(), window[1]), limit: count, timing });
    counters.served += out.length;
    return reply(200, out);
  });
  server.counters = counters;
  return server;
}

if (require.main === module && process.argv[2] === 'serve') {
  const sites = JSON.parse(fs.readFileSync(process.env.UPSTREAM_SITES_FILE, 'utf8'));
  const historyStartMs = Number(process.env.UPSTREAM_HISTORY_START_MS);
  if (!Number.isSafeInteger(historyStartMs)) throw new Error('UPSTREAM_HISTORY_START_MS required');
  const timing = process.env.UPSTREAM_TIMING || DEFAULT_TIMING;
  const server = createServer({ sites, historyStartMs, timing });
  server.listen(Number(process.env.PORT || 1337), '0.0.0.0', () => console.log(JSON.stringify({ state: 'upstream-listening', sites: Object.keys(sites).length, historyStartMs, timing })));
  process.on('SIGTERM', () => server.close(() => process.exit(0)));
}
module.exports = { STEP, KINDS, TIMINGS, DEFAULT_TIMING, LCOH, phase, offset, at, record, records, lcohRecord, lcohRecords, keyOf, bounds, subjects, createServer };
