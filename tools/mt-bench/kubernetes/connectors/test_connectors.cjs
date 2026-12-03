'use strict';
// node --test tools/mt-bench/kubernetes/connectors/test_connectors.cjs
//   NS_CORE_ROOT=<cgm-remote-monitor tree with node_modules> (for the real nightscout-connect source)
// The synthetic upstream answers the real nightscout-connect Nightscout source driver, and the
// connector score counts misses, late records and duplicates.
const test = require('node:test'), assert = require('node:assert/strict'), path = require('node:path'), fs = require('node:fs');
const upstream = require('./upstream.cjs'), score = require('./score.cjs');
const CORE = process.env.NS_CORE_ROOT || '/mnt/data/nightscout-workspace/worktrees/cgm-remote-monitor/round-8898-core-20261122';
const STEP = upstream.STEP, HOUR = 3600000;

async function serve (options) {
  const server = upstream.createServer(options);
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  return { server, origin: 'http://127.0.0.1:' + server.address().port, close: () => new Promise(resolve => server.close(resolve)) };
}

test('generator: 5-minute entries and devicestatus, 30-minute treatments, newest first, bounded by history and now', () => {
  const now = 1795463000000, historyStartMs = now - 3 * HOUR;
  const entries = upstream.records('s0', 'entries', { historyStartMs, untilMs: now });
  const status = upstream.records('s0', 'devicestatus', { historyStartMs, untilMs: now });
  const treatments = upstream.records('s0', 'treatments', { historyStartMs, untilMs: now });
  assert.ok(entries.length >= 35 && entries.length <= 37, String(entries.length));
  assert.ok(Math.abs(status.length - entries.length) <= 1);
  assert.ok(treatments.length >= 5 && treatments.length <= 7, String(treatments.length));
  for (const list of [entries, status, treatments]) {
    const keys = list.map(r => r.date ?? Date.parse(r.created_at));
    assert.deepEqual(keys, [...keys].sort((a, b) => b - a));
    assert.ok(keys.every(k => k <= now && k >= historyStartMs));
    assert.equal(new Set(list.map(r => r._id)).size, list.length);
  }
  assert.deepEqual(upstream.records('s0', 'entries', { historyStartMs, untilMs: now }), entries, 'deterministic');
  assert.notEqual(upstream.phase('s0'), upstream.phase('s1'), 'sites are phased apart');
});

test('the real nightscout-connect Nightscout source reads the synthetic upstream with a token', async t => {
  const modules = path.join(CORE, 'node_modules');
  if (!fs.existsSync(path.join(modules, 'nightscout-connect'))) return t.skip('NS_CORE_ROOT has no nightscout-connect');
  const sources = require(path.join(modules, 'nightscout-connect/lib/sources')), axios = require(path.join(modules, 'axios'));
  const now = Date.now(), historyStartMs = now - 2 * HOUR, token = 'synthetic-source-token';
  const up = await serve({ sites: { s3: token }, historyStartMs });
  try {
    const driverOf = sources({ kind: 'nightscout' });
    const make = credential => {
      const url = new URL(up.origin + '/s/s3'); url.searchParams.set('token', credential);
      const v = driverOf.validate({ sourceEndpoint: url.href, sourceApiSecret: '', sourceCollections: ['entries', 'treatments', 'devicestatus'] });
      assert.ok(v.ok);
      const quiet = { debug () {}, info () {}, warn () {}, error () {}, log () {} };
      return driverOf(v.config, axios, quiet);
    };
    const impl = make(token);
    const session = await impl.sessionFromAuth(await impl.authFromCredentials());
    assert.ok(session.bearer && session.ttl > 0);
    const first = impl.transformGlucose(await impl.dataFromSesssion(session, {}));
    for (const kind of ['entries', 'treatments', 'devicestatus']) {
      assert.deepEqual(first[kind].map(r => r._id), upstream.records('s3', kind, { historyStartMs, untilMs: Date.now() }).map(r => r._id), kind);
    }
    assert.deepEqual(first.profiles, []);
    // A bookmark at the newest stored row returns nothing new (the restart case).
    const bookmark = { entries: new Date(first.entries[0].dateString), treatments: new Date(first.treatments[0].created_at), devicestatus: new Date(first.devicestatus[0].created_at) };
    const again = impl.transformGlucose(await impl.dataFromSesssion(session, bookmark));
    assert.deepEqual([again.entries.length, again.treatments.length, again.devicestatus.length], [0, 0, 0]);
    // A wrong token is refused at the token exchange.
    const wrong = make('not-the-token');
    await assert.rejects(wrong.sessionFromAuth(await wrong.authFromCredentials()), e => (e.response?.status ?? e.status) === 401);
    assert.ok(up.server.counters.refused >= 1);
  } finally { await up.close(); }
});

test('score: complete and on time passes; a missing record, a late record and a duplicate each fail', () => {
  const historyStartMs = 1795450000000, enteredAt = historyStartMs + 2 * HOUR, from = enteredAt, until = enteredAt + 20 * 60000;
  const input = { historyStartMs, tenants: [{ site: 's1', enteredAt }] };
  const lines = [];
  for (const kind of Object.keys(upstream.KINDS)) {
    for (const r of upstream.records('s1', kind, { historyStartMs, untilMs: until })) {
      const key = upstream.keyOf(kind, r), available = Math.max(key, enteredAt);
      lines.push({ t: 'seen', site: 's1', kind, key, srvCreated: available + 30000, seenAt: available + 35000, id: r._id });
    }
  }
  const ok = score.summarize(input, lines, { from, until, missAfterMs: 360000 });
  assert.equal(ok.verdict, 'PASS', JSON.stringify(ok));
  assert.ok(ok.live.scored >= 4 && ok.backfill.scored > 40, JSON.stringify([ok.live.scored, ok.backfill.scored]));
  assert.equal(ok.live.stored.p50, 30000);
  // Drop one live record: one miss.
  const liveKey = upstream.records('s1', 'entries', { historyStartMs, untilMs: until - 360000 })[0].date;
  const missing = lines.filter(l => !(l.kind === 'entries' && l.key === liveKey));
  const m = score.summarize(input, missing, { from, until, missAfterMs: 360000 });
  assert.deepEqual([m.verdict, m.misses], ['FAIL', 1]);
  // Store one live record 7 minutes after it was available: late.
  const late = lines.map(l => l.kind === 'entries' && l.key === liveKey ? { ...l, srvCreated: l.key + 420000, seenAt: l.key + 425000 } : l);
  const lt = score.summarize(input, late, { from, until, missAfterMs: 360000 });
  assert.deepEqual([lt.verdict, lt.late], ['FAIL', 1]);
  // Two stored copies of one record time: a duplicate.
  const dup = [...lines, { t: 'pass', site: 's1', kind: 'entries', at: until, status: 200, stored: 2, duplicates: [[liveKey, 2]] }];
  const d = score.summarize(input, dup, { from, until, missAfterMs: 360000 });
  assert.deepEqual([d.verdict, d.duplicates], ['FAIL', 1]);
});

test('score: a follower that already holds history is expected only above its floor (tenants[].floorMs)', () => {
  const historyStartMs = 1795450000000, enteredAt = historyStartMs + 2 * HOUR, from = enteredAt, until = enteredAt + 20 * 60000;
  const floorMs = historyStartMs + 90 * 60000;   // newest record the tenant already held; the connector resumes after it
  const lines = [];
  for (const kind of Object.keys(upstream.KINDS)) {
    for (const r of upstream.records('s1', kind, { historyStartMs: floorMs + 1, untilMs: until })) {
      const key = upstream.keyOf(kind, r), available = Math.max(key, enteredAt);
      lines.push({ t: 'seen', site: 's1', kind, key, srvCreated: available + 30000, seenAt: available + 35000, id: r._id });
    }
  }
  const options = { from, until, missAfterMs: 360000 };
  const whole = score.summarize({ historyStartMs, tenants: [{ site: 's1', enteredAt }] }, lines, options);
  assert.equal(whole.verdict, 'FAIL'); assert.ok(whole.misses > 0, 'without a floor the overlap with held history is counted as misses');
  const floored = score.summarize({ historyStartMs, tenants: [{ site: 's1', enteredAt, floorMs }] }, lines, options);
  assert.equal(floored.verdict, 'PASS', JSON.stringify(floored));
  assert.ok(floored.backfill.scored > 0 && floored.backfill.scored < whole.backfill.scored);
  // Red: a record above the floor that is not stored still fails.
  const key = upstream.records('s1', 'entries', { historyStartMs: floorMs + 1, untilMs: until - 360000 })[0].date;
  const missing = score.summarize({ historyStartMs, tenants: [{ site: 's1', enteredAt, floorMs }] }, lines.filter(l => !(l.kind === 'entries' && l.key === key)), options);
  assert.deepEqual([missing.verdict, missing.misses], ['FAIL', 1]);
});

test('score: with the close read a record stored after the sliding read left it is late, and a record never stored is told apart', async () => {
  const historyStartMs = 1795450000000, enteredAt = historyStartMs + 2 * HOUR, from = enteredAt, until = enteredAt + 30 * 60000;
  const input = { historyStartMs, tenants: [{ site: 's1', enteredAt }] };
  const lines = [];
  for (const kind of Object.keys(upstream.KINDS)) {
    for (const r of upstream.records('s1', kind, { historyStartMs, untilMs: until })) {
      const key = upstream.keyOf(kind, r), available = Math.max(key, enteredAt);
      lines.push({ t: 'seen', site: 's1', kind, key, srvCreated: available + 30000, seenAt: available + 35000, id: r._id });
    }
  }
  const live = upstream.records('s1', 'entries', { historyStartMs, untilMs: until - 360000 }).map(r => r.date).filter(k => k >= enteredAt);
  const [lateKey, lostKey] = live;
  const options = { from, until, missAfterMs: 360000 };
  const without = lines.filter(l => !(l.kind === 'entries' && (l.key === lateKey || l.key === lostKey)));
  // no close read: both are misses, neither confirmed
  const a = score.summarize(input, without, options);
  assert.deepEqual([a.misses, a.missesNeverStored, a.missesUnconfirmed, a.late], [2, 0, 2, 0]);
  // the close read (score.cjs final, against a fake api) finds the late one with its srvCreated, never the lost one
  const store = { entries: lines.filter(l => l.kind === 'entries' && l.key !== lostKey && l.key !== lateKey).map(l => l.key).concat([lateKey]) };
  const out = [];
  const read = async (origin, host, route) => {
    const kind = route.includes('entries') ? 'entries' : route.includes('treatments') ? 'treatments' : 'devicestatus';
    const keys = kind === 'entries' ? store.entries : [];
    return { status: 200, body: keys.map(k => ({ device: 'synthetic-upstream', date: k, _id: String(k), srvCreated: k === lateKey ? lateKey + 500000 : k + 30000 })) };
  };
  const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'score-final-'));
  fs.writeFileSync(path.join(dir, 'input.json'), JSON.stringify({ apiOrigin: 'http://api.test', historyStartMs, tenants: [{ site: 's1', host: 't.test', token: 'x' }] }));
  await score.final({ SCORE_INPUT_FILE: path.join(dir, 'input.json') }, line => out.push(line), { read, now: () => until + 60000 });
  assert.equal(out.filter(l => l.t === 'final' && l.complete).length, 3);
  const closing = out.filter(l => l.t === 'final' || (l.t === 'seen' && l.key === lateKey));
  const b = score.summarize(input, [...without, ...closing], options);
  assert.deepEqual([b.misses, b.missesNeverStored, b.missesUnconfirmed, b.late], [1, 1, 0, 1]);
  // a close read that hit the row limit is not a confirmation
  const truncated = closing.map(l => l.t === 'final' ? { ...l, complete: false } : l);
  const c = score.summarize(input, [...without, ...truncated], options);
  assert.deepEqual([c.missesNeverStored, c.missesUnconfirmed], [0, 1]);
});

test('a later point scores its own live misses and duplicates after one connector entry', () => {
  const historyStartMs = 1795450000000, enteredAt = historyStartMs + HOUR;
  const from = enteredAt + HOUR, until = from + 20 * 60000;
  const input = { historyStartMs, tenants: [{ site: 's1', enteredAt }] };
  const lines = [];
  for (const kind of Object.keys(upstream.KINDS)) {
    for (const record of upstream.records('s1', kind, { historyStartMs: from, untilMs: until })) {
      const key = upstream.keyOf(kind, record);
      lines.push({ t: 'seen', site: 's1', kind, key, srvCreated: key + 1000, seenAt: key + 2000 });
    }
  }
  const pass = { t: 'pass', site: 's1', kind: 'entries', at: until, status: 200 };
  const options = { from, until, missAfterMs: 360000 };
  // An earlier observation stays in its own point. The same duplicate observed again is a current failure.
  const oldDuplicate = { ...pass, at: from - 1, duplicates: [[enteredAt - 1000, 2]] };
  const observed = [...lines, oldDuplicate];
  const ok = score.summarize(input, observed, options);
  assert.equal(ok.verdict, 'PASS');
  assert.equal(ok.backfill.scored, 0);
  assert.equal(ok.live.scored, ok.live.stored.n);
  const stillDuplicated = score.summarize(input, [...observed, { ...oldDuplicate, at: until }], options);
  assert.equal(stillDuplicated.duplicates, 1);
  assert.equal(stillDuplicated.verdict, 'FAIL');
  const current = lines.find(line => line.kind === 'entries' && line.key <= until - options.missAfterMs);
  const missing = score.summarize(input, observed.filter(line => line !== current), options);
  assert.equal(missing.misses, 1);
  const duplicated = score.summarize(input, [...observed, { ...pass, duplicates: [[current.key, 2]] }], options);
  assert.equal(duplicated.duplicates, 1);
  assert.equal(duplicated.verdict, 'FAIL');
});

test('score: a stopped upstream still has expectations, so its records count as misses', () => {
  const historyStartMs = 1795450000000, enteredAt = historyStartMs + 2 * HOUR, until = enteredAt + 25 * 60000, stoppedAt = enteredAt + 5 * 60000;
  const input = { historyStartMs, tenants: [{ site: 's2', enteredAt }] };
  const lines = [];
  for (const kind of Object.keys(upstream.KINDS)) {
    for (const r of upstream.records('s2', kind, { historyStartMs, untilMs: stoppedAt })) {
      const key = upstream.keyOf(kind, r), available = Math.max(key, enteredAt);
      lines.push({ t: 'seen', site: 's2', kind, key, srvCreated: available + 20000, seenAt: available + 25000 });
    }
  }
  const s = score.summarize(input, lines, { from: enteredAt, until, missAfterMs: 360000 });
  assert.equal(s.verdict, 'FAIL');
  assert.ok(s.misses >= 4, String(s.misses));
});

test('upstream timing: aid-v1 (default) lands devicestatus and treatments a few seconds after the reading; stress-20-40 keeps 20/40 s', () => {
  const after = (timing, kind, k) => upstream.at('s4', kind, k, timing) - upstream.at('s4', 'entries', k, timing);
  for (let k = 1000; k < 1200; k++) {
    for (const [kind, lo, hi] of [['devicestatus', 2000, 5000], ['treatments', 4000, 7000]]) {
      const ms = after(undefined, kind, k);
      assert.ok(ms >= lo && ms < hi, kind + ' ' + ms);
      assert.equal(ms, after('aid-v1', kind, k), 'default is aid-v1');
    }
    assert.equal(after('stress-20-40', 'devicestatus', k), 20000);
    assert.equal(after('stress-20-40', 'treatments', k), 40000);
  }
  assert.ok(new Set(Array.from({ length: 50 }, (_, k) => after('aid-v1', 'treatments', k))).size > 1, 'jittered');
  assert.throws(() => upstream.createServer({ sites: {}, historyStartMs: 0, timing: 'unknown' }), /UPSTREAM_TIMING_UNKNOWN/);
  // The scorer regenerates the same records as the server for a named timing.
  const historyStartMs = 1795450000000, enteredAt = historyStartMs + HOUR, until = enteredAt + 30 * 60000;
  const input = { historyStartMs, timing: 'stress-20-40', tenants: [{ site: 's4', enteredAt }] };
  const lines = Object.keys(upstream.KINDS).flatMap(kind => upstream.records('s4', kind, { historyStartMs, untilMs: until, timing: 'stress-20-40' })
    .map(r => { const key = upstream.keyOf(kind, r); return { t: 'seen', site: 's4', kind, key, srvCreated: Math.max(key, enteredAt) + 1000, seenAt: Math.max(key, enteredAt) + 2000 }; }));
  const s = score.summarize(input, lines, { from: enteredAt, until, missAfterMs: 360000 });
  assert.deepEqual([s.verdict, s.timing, s.misses], ['PASS', 'stress-20-40', 0]);
  // Scored against the wrong timing, the same stored set is all misses for devicestatus and treatments.
  const wrong = score.summarize({ ...input, timing: 'aid-v1' }, lines, { from: enteredAt, until, missAfterMs: 360000 });
  assert.equal(wrong.verdict, 'FAIL');
});

test('poll: the read window starts at the history start for one miss-after window, then slides with the clock', async () => {
  const os = require('node:os'), path = require('node:path');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'score-poll-'));
  const file = path.join(dir, 'input.json');
  const historyStartMs = 1_000_000;
  fs.writeFileSync(file, JSON.stringify({ apiOrigin: 'http://api.test', historyStartMs,
    tenants: [{ site: 's0', host: 't0.test', token: 'x' }] }));
  let clock = historyStartMs + 3 * 3600000;
  const recordAt = clock - 1000, lowers = [], lines = [];
  const read = async (origin, host, route) => {
    const q = new URL(route, origin).searchParams;
    const lower = q.get('find[date][$gte]') ?? Date.parse(q.get('find[created_at][$gte]'));
    lowers.push(Number(lower));
    // One record in the window, stored twice in the first sweep: the duplicate is still reported.
    const doc = { device: 'synthetic-upstream', date: recordAt, created_at: new Date(recordAt).toISOString(), _id: 'a', srvCreated: recordAt + 500 };
    return { status: 200, body: lowers.length <= 3 ? [doc, { ...doc, _id: 'b' }] : [doc] };
  };
  const env = { SCORE_INPUT_FILE: file, SCORE_EVERY_MS: '10000', SCORE_MISS_AFTER_MS: '360000' };
  const start = clock;
  await score.poll(env, line => lines.push(line), { read, now: () => clock, wait: async ms => { clock += ms; }, sweeps: 40 });
  const windowMs = 370000, kinds = 3;
  const perSweep = Array.from({ length: 40 }, (_, i) => lowers[i * kinds]);
  perSweep.forEach((lower, i) => {
    const at = start + i * 10000;
    assert.strictEqual(lower, at - start < windowMs ? historyStartMs : at - windowMs, 'sweep ' + i);
  });
  assert.ok(perSweep[39] > historyStartMs + 3 * 3600000, 'the lower bound advanced past the history start');
  assert.ok(lines.some(l => l.t === 'pass' && l.duplicates), 'a duplicate within one read is still reported');
  assert.strictEqual(lines.filter(l => l.t === 'seen').length, 6, 'first sightings once per document, not per read');
  assert.strictEqual(lines.find(l => l.t === 'sweep').rows, 6);
});

test('bounds: $gt/$gte/$lt/$lte on entries date (ms) and dateString, created_at elsewhere; a bad value is refused', () => {
  const q = text => new URLSearchParams(text);
  assert.deepEqual(upstream.bounds('entries', q('find[date][$gte]=100&find[date][$lt]=200')), [99, 199]);
  assert.deepEqual(upstream.bounds('entries', q('find[dateString][$gt]=1970-01-01T00:00:00.100Z')), [100, Infinity]);
  assert.deepEqual(upstream.bounds('treatments', q('find[created_at][$lt]=1970-01-01T00:00:00.200Z')), [-Infinity, 199]);
  assert.deepEqual(upstream.bounds('devicestatus', q('')), [-Infinity, Infinity]);
  assert.equal(upstream.bounds('entries', q('find[date][$lt]=soon')), null);
});

test('the product loader REST source and enroll credential reads see N history days of a migrating site', async t => {
  const rest = path.join(CORE, 'lib/tenant-archive/sources/rest.js');
  if (!fs.existsSync(path.join(CORE, 'node_modules/mongodb')) || !fs.existsSync(rest)) return t.skip('NS_CORE_ROOT has no loader REST source');
  const crypto = require('node:crypto');
  const now = Date.now(), days = 3, historyStartMs = now - days * 86400000, secret = 'synthetic-root-secret-0123456789';
  const up = await serve({ sites: { m0: { secret, historyStartMs }, c0: 'connector-token' }, historyStartMs: now - HOUR });
  try {
    const source = require(rest).create({ url: up.origin + '/s/m0', credential: secret, pageSize: 500 });
    for (const kind of ['entries', 'treatments', 'devicestatus']) {
      const read = [];
      for await (const doc of source.documents(kind)) read.push(String(doc._id));
      const expected = upstream.records('m0', kind, { historyStartMs, untilMs: Date.now() }).map(r => r._id);
      assert.deepEqual(new Set(read), new Set(expected), kind);
      assert.equal(read.length, expected.length, kind + ' read once each');
      assert.ok(expected.length >= days * (kind === 'treatments' ? 47 : 287), kind + ' covers the history days');
    }
    for (const kind of ['profile', 'food', 'activity']) {
      const read = [];
      for await (const doc of source.documents(kind)) read.push(doc);
      assert.deepEqual(read, [], kind);
    }
    // Enroll's credential carry (core lib/legacy-move/credentials.js): v2 roles and subjects with api-secret sha1(root).
    const headers = { 'api-secret': crypto.createHash('sha1').update(secret).digest('hex') };
    const roles = await fetch(up.origin + '/s/m0/api/v2/authorization/roles', { headers });
    const subjects = await fetch(up.origin + '/s/m0/api/v2/authorization/subjects', { headers });
    assert.equal(roles.status, 200);
    assert.deepEqual((await roles.json()).map(r => r.name), ['admin', 'readable']);
    assert.deepEqual((await subjects.json()).map(s => s.roles), [['admin'], ['readable']]);
    // Another site's secret, or none, is refused; the connector site keeps its token flow and its shallow history.
    assert.equal((await fetch(up.origin + '/s/c0/api/v2/authorization/roles', { headers })).status, 401);
    assert.equal((await fetch(up.origin + '/s/m0/api/v1/entries.json?count=1')).status, 401);
  } finally { await up.close(); }
});

test('a migrating site answers at the root path of its own origin (Host: <site>[:port]), as the legacy move enrolls it', async () => {
  const crypto = require('node:crypto'), http = require('node:http');
  const now = Date.now(), historyStartMs = now - 2 * HOUR, secret = 'synthetic-root-secret-0123456789';
  const up = await serve({ sites: { 'cohort-0': { secret, historyStartMs }, c0: 'connector-token' }, historyStartMs: now - HOUR });
  const port = up.server.address().port;
  const get = (host, route, headers = {}) => new Promise((resolve, reject) => {
    http.get({ host: '127.0.0.1', port, path: route, headers: { host, ...headers } }, res => {
      let body = ''; res.on('data', chunk => { body += chunk; });
      res.on('end', () => resolve({ status: res.statusCode, body: body ? JSON.parse(body) : null }));
    }).on('error', reject);
  });
  try {
    const auth = { 'api-secret': crypto.createHash('sha1').update(secret).digest('hex') };
    const roles = await get('cohort-0:' + port, '/api/v2/authorization/roles', auth);
    assert.equal(roles.status, 200);
    assert.deepEqual(roles.body.map(r => r.name), ['admin', 'readable']);
    assert.equal((await get('cohort-0', '/api/v2/authorization/subjects', auth)).body.length, 2);
    const from = historyStartMs, to = historyStartMs + HOUR;
    const window = await get('cohort-0:' + port, '/api/v1/entries.json?find[date][$gte]=' + from + '&find[date][$lt]=' + to + '&count=100', auth);
    assert.deepEqual(window.body.map(r => r._id), upstream.records('cohort-0', 'entries', { historyStartMs, sinceMs: from - 1, untilMs: to - 1 }).map(r => r._id));
    assert.deepEqual((await get('cohort-0', '/api/v1/food.json', auth)).body, []);
    // The /s/<site>/ form still works; a connector (token-form) site, an unknown host and a missing secret are refused.
    assert.equal((await get('127.0.0.1:' + port, '/s/cohort-0/api/v2/authorization/roles', auth)).status, 200);
    assert.equal((await get('c0:' + port, '/api/v2/authorization/roles', auth)).status, 404);
    assert.equal((await get('cohort-9:' + port, '/api/v2/authorization/roles', auth)).status, 404);
    assert.equal((await get('cohort-0:' + port, '/api/v2/authorization/roles')).status, 401);
  } finally { await up.close(); }
});

test('a migrating site of shape lcoh-v1 serves L-COH\'s Loop-shaped legacy records at any depth', async () => {
  const crypto = require('node:crypto'), http = require('node:http');
  const DAY = 24 * HOUR, now = Date.now(), historyStartMs = now - 2190 * DAY, secret = 'synthetic-root-secret-lcoh';
  const per = kind => upstream.lcohRecords('d', kind, { historyStartMs: now - 10 * DAY, untilMs: now }).length / 10;
  assert.ok(Math.abs(per('entries') - 288) <= 0.2 && Math.abs(per('devicestatus') - 375.65) <= 0.2 && Math.abs(per('treatments') - 148.97) <= 0.2);
  const ds = upstream.lcohRecord('d', 'devicestatus', 7);
  assert.equal(ds.loop.predicted.values.length, 72);
  assert.throws(() => upstream.createServer({ sites: { x: { secret, historyStartMs, shape: 'nope' } }, historyStartMs }), /UPSTREAM_SHAPE_UNKNOWN/);
  const up = await serve({ sites: { 'cohort-1': { secret, historyStartMs, shape: 'lcoh-v1' } }, historyStartMs: now - HOUR });
  const port = up.server.address().port;
  const get = route => new Promise((resolve, reject) => {
    http.get({ host: '127.0.0.1', port, path: route, headers: { host: 'cohort-1:' + port, 'api-secret': crypto.createHash('sha1').update(secret).digest('hex') } }, res => {
      let body = ''; res.on('data', chunk => { body += chunk; }); res.on('end', () => resolve(JSON.parse(body)));
    }).on('error', reject);
  });
  try {
    // The loader's oldest-record probe: nothing before the history start, one record just after it.
    assert.deepEqual(await get('/api/v1/entries.json?find[date][$lt]=' + historyStartMs + '&count=1'), []);
    const oldest = await get('/api/v1/entries.json?find[date][$lt]=' + (historyStartMs + HOUR) + '&count=1');
    assert.ok(oldest.length === 1 && oldest[0].date >= historyStartMs);
    const from = new Date(historyStartMs + DAY).toISOString(), to = new Date(historyStartMs + 2 * DAY).toISOString();
    const day = await get('/api/v1/devicestatus.json?find[created_at][$gte]=' + from + '&find[created_at][$lt]=' + to + '&count=10000');
    assert.ok(day.length >= 375 && day.length <= 376 && day.every(r => r.created_at >= from && r.created_at < to));
  } finally { await up.close(); }
});
