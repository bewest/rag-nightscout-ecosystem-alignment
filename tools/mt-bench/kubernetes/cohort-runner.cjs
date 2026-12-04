'use strict';
// The cohort-move Job's command (cohort_move.py): the product's legacy move of one cohort through the image's own
// /opt/app/deploy/multitenant/move.js, then the cohort's status, as one result line on stdout. Holds no database
// credential: admin runs the loader as its child under the migration login (deploy load-as-migration.js).
//   1. enroll only, retried while admin's optional cohort Secret volume is still empty (enroll records nothing on a
//      refusal and answers "already enrolled" when repeated);
//   2. move.js again with the load: enroll repeats as "already enrolled", then ONE cohort load (not retried: the
//      synthetic source moves with time, and an initial import of a different archive is refused);
//   3. GET /v1/migration/status?cohort=<label>: each tenant's stored load receipt (completion time, rows per domain).
// While the load request is open, the same status is read every COHORT_STATUS_EVERY_MS (default 60 s; 0 turns it off),
// each read bounded by COHORT_STATUS_TIMEOUT_MS (default 30 s): what an operator watching the move sees (core answers
// status from the committed record during a load since claude/cohort-status-lock-20261204). One compact row per read:
// t (ms after the load request), ms (answer time), code (HTTP status or the error's name), loaded (tenants whose stored
// load receipt is ok), running (tenants with a `running` row). At most 1,000 rows.
// Synthetic data only. Env: NS_MOVE_ADMIN_URL, COHORT_PLAN, COHORT_ENROLL_ATTEMPTS, COHORT_ENROLL_PAUSE_MS, COHORT_LOAD_TIMEOUT_MS
// (the cohort load request's timeout; move.js's 1 h default when unset), COHORT_STATUS_EVERY_MS, COHORT_STATUS_TIMEOUT_MS.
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

const MAX_STATUS_POLLS = 1000;

// One status read while the load runs: compact, no tenant id or hostname.
async function poll (fetchImpl, url, timeoutMs, now, startedMs) {
  const at = now(), row = { t: at - startedMs };
  try {
    const res = await fetchImpl(url, { signal: AbortSignal.timeout(timeoutMs) });
    const body = await res.json();
    const rows = Array.isArray(body?.checked) ? body.checked : [];
    const named = name => rows.filter(r => (r?.detail?.status || []).some(item => item && item.name === name && (name !== 'load' || item.ok === true))).length;
    Object.assign(row, { ms: now() - at, code: res.status, loaded: named('load'), running: named('running') });
  } catch (error) { Object.assign(row, { ms: now() - at, code: error.name || 'Error' }); }
  return row;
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
  const every = Number(env.COHORT_STATUS_EVERY_MS ?? 60000), statusTimeout = Number(env.COHORT_STATUS_TIMEOUT_MS || 30000);
  const statusUrl = new URL('/v1/migration/status?cohort=' + encodeURIComponent(plan.cohort), admin);
  // The watcher's own timer (not `sleep`), cleared when the load returns.
  let loading = true, watcher = null, stopWatch;
  const stopped = new Promise(resolve => { stopWatch = resolve; });
  const wait = ms => new Promise(resolve => { const timer = setTimeout(resolve, ms); stopped.then(() => { clearTimeout(timer); resolve(); }); });
  if (every > 0) {
    out.statusPolls = [];
    watcher = (async () => {
      while (loading) {
        await wait(every);
        if (!loading) return;
        if (out.loadStartedAtMs === undefined) continue;
        const row = await poll(fetchImpl, statusUrl, statusTimeout, now, out.loadStartedAtMs);
        if (out.statusPolls.length < MAX_STATUS_POLLS) out.statusPolls.push(row);
      }
    })();
  }
  try { await move.move(plan, { post, log }); out.load = { ok: true }; } catch (error) { out.load = { ok: false, code: error.code || error.cause?.code || 'MOVE_FAILED' }; }
  out.loadEndedAtMs = now();
  loading = false; stopWatch();
  if (watcher) await watcher;
  try {
    const res = await fetchImpl(statusUrl, { signal: AbortSignal.timeout(60000) });
    out.statusCode = res.status;
    out.tenants = summarize(await res.json(), plan);
  } catch (error) { out.status = { ok: false, code: error.name }; }
  return out;
}

if (require.main === module) {
  run().then(out => { console.log(JSON.stringify(out)); process.exitCode = out.load?.ok ? 0 : 1; },
    error => { console.log(JSON.stringify({ version: 1, enrollAttempts: 0, error: error.code || error.name })); process.exitCode = 1; });
}
module.exports = { run, summarize, poll };
