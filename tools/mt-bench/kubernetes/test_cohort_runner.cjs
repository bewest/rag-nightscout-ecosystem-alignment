'use strict';
// node --test tools/mt-bench/kubernetes/test_cohort_runner.cjs
//   NS_DEPLOY_MOVE=<deploy checkout>/bindings/compose/multitenant/move.js (the product's move.js the image carries)
// The cohort Job's runner against a stub admin: enroll retried until admin's cohort Secret answers, one load, the status rows.
// The stub's load receipt carries `at` as core does, an ISO string (R6-SHAKEOUT attempt 3: a number-only read left loadAt null).
const test = require('node:test'), assert = require('node:assert/strict'), http = require('node:http'), fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const runner = require('./cohort-runner.cjs');
const MOVE = process.env.NS_DEPLOY_MOVE || '/mnt/data/nightscout-workspace/worktrees/nightscout-deploy/r6-paid-cohortjob-20261201/bindings/compose/multitenant/move.js';
const A = '0b0e2c1d-1111-4222-8333-444455556666', B = '0b0e2c1d-1111-4222-8333-444455556667';

async function admin (refusals) {
  const seen = [];
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', c => { body += c; });
    req.on('end', () => {
      seen.push({ method: req.method, url: req.url, body: body ? JSON.parse(body) : null });
      const reply = (status, value) => { res.writeHead(status, { 'content-type': 'application/json' }); res.end(JSON.stringify(value)); };
      if (/\/enroll$/.test(req.url)) return refusals-- > 0 ? reply(409, { ok: false, checked: [{ name: 'MIGRATION_CREDENTIALS_REFUSED', ok: false }] }) : reply(200, { ok: true });
      if (req.url === '/v1/migration/cohort/load') return reply(200, { ok: true, checked: [{ name: A, ok: true }, { name: B, ok: true }] });
      if (req.url.startsWith('/v1/migration/status?cohort=')) {
        const row = (tenant, at) => ({ name: tenant, ok: true, detail: { status: [{ name: 'state', ok: true, detail: 'loaded' },
          { name: 'load', ok: true, detail: { at, perDomain: { entries: { admitted: 4032 }, devicestatus: { admitted: 4032 }, food: { admitted: 0 } }, failed: [] } }] } });
        return reply(200, { ok: true, checked: [row(A, new Date(2000).toISOString()), row(B, new Date(3000).toISOString())] });
      }
      reply(404, {});
    });
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  return { seen, url: 'http://127.0.0.1:' + server.address().port, close: () => new Promise(resolve => server.close(resolve)) };
}

test('enroll is retried while refused, the load runs once, and the status rows are summarized', async t => {
  if (!fs.existsSync(MOVE)) return t.skip('NS_DEPLOY_MOVE not found');
  const up = await admin(2), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cohort-runner-'));
  try {
    const plan = { cohort: 'cohort-r1', tenants: [A, B].map((tenant, i) => ({ tenant, hostname: 'cohort-' + i + '.test',
      legacyUpstream: 'http://cohort-' + i + ':1337', source: 'http://cohort-' + i + ':1337' })) };
    fs.writeFileSync(path.join(dir, 'plan.json'), JSON.stringify(plan));
    let clock = 1000;
    const out = await runner.run({ env: { COHORT_PLAN: path.join(dir, 'plan.json'), NS_MOVE_ADMIN_URL: up.url, COHORT_ENROLL_ATTEMPTS: '5', COHORT_ENROLL_PAUSE_MS: '1' },
      move: require(MOVE), now: () => (clock += 100), sleep: async () => {}, log: () => {} });
    assert.equal(out.enrollAttempts, 3);
    assert.deepEqual(out.load, { ok: true });
    assert.equal(up.seen.filter(r => r.url === '/v1/migration/cohort/load').length, 1);
    assert.deepEqual(up.seen.find(r => r.url === '/v1/migration/cohort/load').body, { tenants: [A, B] });
    assert.ok(out.loadStartedAtMs > out.enrolledAtMs && out.loadEndedAtMs > out.loadStartedAtMs);
    assert.deepEqual(out.tenants.map(r => [r.tenant, r.loadOk, r.loadAt, r.rows.entries]), [[A, true, 2000, 4032], [B, true, 3000, 4032]]);
    // Enroll carries what move.js sends: hostname, origin and source, never a secret.
    const enroll = up.seen.find(r => /\/enroll$/.test(r.url)).body;
    assert.deepEqual(Object.keys(enroll).sort(), ['cohort', 'hostname', 'legacyUpstream', 'source']);
  } finally { await up.close(); fs.rmSync(dir, { recursive: true, force: true }); }
});

test('enroll still refused after the attempts: no load is sent', async t => {
  if (!fs.existsSync(MOVE)) return t.skip('NS_DEPLOY_MOVE not found');
  const up = await admin(99), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cohort-runner-'));
  try {
    fs.writeFileSync(path.join(dir, 'plan.json'), JSON.stringify({ cohort: 'c', tenants: [{ tenant: A, hostname: 'cohort-0.test', legacyUpstream: 'http://cohort-0:1337' }] }));
    const out = await runner.run({ env: { COHORT_PLAN: path.join(dir, 'plan.json'), NS_MOVE_ADMIN_URL: up.url, COHORT_ENROLL_ATTEMPTS: '3', COHORT_ENROLL_PAUSE_MS: '1' },
      move: require(MOVE), sleep: async () => {}, log: () => {} });
    assert.equal(out.enrollAttempts, 3);
    assert.equal(out.enroll.ok, false);
    assert.equal(out.loadStartedAtMs, undefined);
    assert.equal(up.seen.filter(r => r.url === '/v1/migration/cohort/load').length, 0);
  } finally { await up.close(); fs.rmSync(dir, { recursive: true, force: true }); }
});

// A transport failure without its own code (global fetch's TypeError) keeps its cause's code, not a bare MOVE_FAILED
// (DEEP-COHORT a3: UND_ERR_HEADERS_TIMEOUT at 300 s was recorded as MOVE_FAILED).
test('a load failure keeps error.cause.code', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'cohort-runner-'));
  try {
    fs.writeFileSync(path.join(dir, 'plan.json'), JSON.stringify({ cohort: 'c', tenants: [] }));
    const move = { httpPost: () => async () => ({ status: 200, body: {} }),
      move: async (plan, { load }) => { if (load !== false) throw new TypeError('fetch failed', { cause: { code: 'UND_ERR_HEADERS_TIMEOUT' } }); } };
    const out = await runner.run({ env: { COHORT_PLAN: path.join(dir, 'plan.json'), NS_MOVE_ADMIN_URL: 'http://127.0.0.1:9' },
      move, fetchImpl: async () => { throw new Error('status unavailable'); }, sleep: async () => {}, log: () => {} });
    assert.deepEqual(out.load, { ok: false, code: 'UND_ERR_HEADERS_TIMEOUT' });
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
