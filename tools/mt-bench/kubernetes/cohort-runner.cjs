'use strict';
// The cohort-move Job's command (cohort_move.py): the product's legacy move of one cohort through the image's own
// /opt/app/deploy/multitenant/move.js, then the cohort's status, as one result line on stdout. Holds no database
// credential: admin runs the loader as its child under the migration login (deploy load-as-migration.js).
//   1. enroll only, retried while admin's optional cohort Secret volume is still empty (enroll records nothing on a
//      refusal and answers "already enrolled" when repeated);
//   2. move.js again with the load: enroll repeats as "already enrolled", then ONE cohort load (not retried: the
//      synthetic source moves with time, and an initial import of a different archive is refused);
//   3. GET /v1/migration/status?cohort=<label>: each tenant's stored load receipt (completion time, rows per domain).
// Synthetic data only. Env: NS_MOVE_ADMIN_URL, COHORT_PLAN, COHORT_ENROLL_ATTEMPTS, COHORT_ENROLL_PAUSE_MS, COHORT_LOAD_TIMEOUT_MS
// (the cohort load request's timeout; move.js's 1 h default when unset).
const fs = require('node:fs');
const MOVE = process.env.COHORT_MOVE_MODULE || '/opt/app/deploy/multitenant/move.js';

// A core receipt's `at` is an ISO string (core lib/legacy-move/receipt.js); epoch ms for the cohort's arithmetic.
function receiptMs (at) {
  const ms = typeof at === 'string' ? Date.parse(at) : NaN;
  return Number.isFinite(ms) ? ms : null;
}

function summarize (status, plan) {
  const rows = Array.isArray(status?.checked) ? status.checked : [];
  return plan.tenants.map(({ tenant }) => {
    const row = rows.find(r => r && r.name === tenant);
    const load = (row?.detail?.status || []).find(r => r && r.name === 'load');
    const perDomain = load?.detail?.perDomain;
    return { tenant, statusOk: row ? row.ok === true : null, loadOk: load ? load.ok === true : null,
      loadAt: receiptMs(load?.detail?.at),
      rows: perDomain && typeof perDomain === 'object'
        ? Object.fromEntries(Object.entries(perDomain).map(([domain, d]) => [domain, typeof d?.admitted === 'number' ? d.admitted : null])) : null,
      failed: load?.detail?.failed || null };
  });
}

async function run ({ env = process.env, move = require(MOVE), fetchImpl = globalThis.fetch, now = Date.now,
  sleep = ms => new Promise(resolve => setTimeout(resolve, ms)), log = event => console.error(JSON.stringify(event)) } = {}) {
  const plan = JSON.parse(fs.readFileSync(env.COHORT_PLAN, 'utf8'));
  const admin = env.NS_MOVE_ADMIN_URL, attempts = Number(env.COHORT_ENROLL_ATTEMPTS || 12), pause = Number(env.COHORT_ENROLL_PAUSE_MS || 30000);
  const out = { version: 1, cohort: plan.cohort, startedAtMs: now(), enrollAttempts: 0 };
  const base = env.COHORT_LOAD_TIMEOUT_MS ? move.httpPost(admin, Number(env.COHORT_LOAD_TIMEOUT_MS)) : move.httpPost(admin);
  const post = (path, body) => { if (path === '/v1/migration/cohort/load') out.loadStartedAtMs = now(); return base(path, body); };
  for (;;) {
    out.enrollAttempts += 1;
    try { await move.move(plan, { post, load: false, log }); out.enrolledAtMs = now(); break; } catch (error) {
      if (out.enrollAttempts >= attempts) { out.enroll = { ok: false, code: error.code || 'MOVE_FAILED' }; return out; }
      await sleep(pause);
    }
  }
  try { await move.move(plan, { post, log }); out.load = { ok: true }; } catch (error) { out.load = { ok: false, code: error.code || error.cause?.code || 'MOVE_FAILED' }; }
  out.loadEndedAtMs = now();
  try {
    const res = await fetchImpl(new URL('/v1/migration/status?cohort=' + encodeURIComponent(plan.cohort), admin), { signal: AbortSignal.timeout(60000) });
    out.statusCode = res.status;
    out.tenants = summarize(await res.json(), plan);
  } catch (error) { out.status = { ok: false, code: error.name }; }
  return out;
}

if (require.main === module) {
  run().then(out => { console.log(JSON.stringify(out)); process.exitCode = out.load?.ok ? 0 : 1; },
    error => { console.log(JSON.stringify({ version: 1, enrollAttempts: 0, error: error.code || error.name })); process.exitCode = 1; });
}
module.exports = { run, summarize };
