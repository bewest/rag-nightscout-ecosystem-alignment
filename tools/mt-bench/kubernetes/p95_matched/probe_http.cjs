'use strict';
// Matched 1k HTTP read probe, one arm per run. Runs inside the arm's own namespace in a probe Pod (the arm's app
// image, node only) against the edge Service, one request in flight. Synthetic tenants only.
//
//   node probe_http.cjs reads <roster.json> <anchorMs> <repeats> <out.json>
//   node probe_http.cjs write <roster.json> <anchorMs> <tenantIndex> <attempt> <write|resend>   (one 288-treatment POST)
//
// Every time window is absolute, from the shared anchor, so both arms request the same rows whatever the wall
// clock. Timing covers the request until the body is fully read. Content is compared between arms by digest after
// dropping the fields the server assigns per installation (_id, identifier, srvModified, srvCreated): rows are
// sorted for a content digest, and the primary sort key sequence is digested separately for order.
const fs = require('node:fs');
const { performance } = require('node:perf_hooks');
const { createHash } = require('node:crypto');

const EDGE = process.env.P95_EDGE || 'http://edge:8080';
const HOUR = 3600000;
const VOLATILE = new Set(['_id', 'identifier', 'srvModified', 'srvCreated']);

function canonical (value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value !== null && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).filter(k => !VOLATILE.has(k)).sort().map(k => [k, canonical(value[k])]));
  }
  return value;
}
const sha = text => createHash('sha256').update(text).digest('hex');
function digests (rows, sortKey) {
  const docs = rows.map(r => JSON.stringify(canonical(r)));
  return { rows: rows.length, content: sha(JSON.stringify([...docs].sort())),
    order: sortKey ? sha(JSON.stringify(rows.map(r => r[sortKey] ?? null))) : null };
}

async function bearer (tenant) {
  // API v3 takes a Bearer credential. Try the tenant data token directly, else exchange it (outside timing).
  const probe = await fetch(EDGE + '/api/v3/entries?limit=1', { headers: { Host: tenant.host, Authorization: 'Bearer ' + tenant.token } });
  await probe.arrayBuffer();
  if (probe.status === 200) return { value: tenant.token, kind: 'data-token' };
  const r = await fetch(EDGE + '/api/v2/authorization/request/' + encodeURIComponent(tenant.token), { headers: { Host: tenant.host } });
  const body = await r.json().catch(() => ({}));
  if (r.status !== 200 || typeof body.token !== 'string') throw new Error('V3_CREDENTIAL_' + r.status + '_' + probe.status);
  return { value: body.token, kind: 'exchanged-jwt' };
}

function operations (anchor) {
  const from = anchor - 48 * HOUR, iso = ms => new Date(ms).toISOString();
  const q = params => Object.entries(params).map(([k, v]) => encodeURIComponent(k) + '=' + encodeURIComponent(v)).join('&');
  return [
    { op: 'v1_entries_48h', path: () => '/api/v1/entries.json?' + q({ 'find[date][$gte]': from, 'find[date][$lte]': anchor, count: 1000 }), key: 'date' },
    { op: 'v1_treatments_48h', path: () => '/api/v1/treatments.json?' + q({ 'find[created_at][$gte]': iso(from), 'find[created_at][$lte]': iso(anchor), count: 1000 }), key: 'created_at' },
    // pumpType is not a column of either layout: document field (arm A) and lean extras (arm B).
    { op: 'v1_treatments_untyped_field', path: () => '/api/v1/treatments.json?' + q({ 'find[pumpType]': 'OMNIPOD_DASH', count: 100 }), key: 'created_at' },
    { op: 'v3_entries_history_p1', v3: true, path: () => '/api/v3/entries/history/0?limit=100', page: 'entries' },
    { op: 'v3_entries_history_p2', v3: true, path: s => '/api/v3/entries/history/' + s.entries + '?limit=100' },
    { op: 'v3_treatments_history_p1', v3: true, path: () => '/api/v3/treatments/history/0?limit=100', page: 'treatments' },
    { op: 'v3_treatments_history_p2', v3: true, path: s => '/api/v3/treatments/history/' + s.treatments + '?limit=100' }
  ];
}

async function timed (tenant, credential, operation, state) {
  const path = operation.path(state);
  const url = EDGE + path + (operation.v3 ? '' : (path.includes('?') ? '&' : '?') + 'token=' + encodeURIComponent(tenant.token));
  const headers = { Host: tenant.host, ...(operation.v3 ? { Authorization: 'Bearer ' + credential.value } : {}) };
  const start = performance.now();
  const response = await fetch(url, { headers });
  const text = await response.text();
  const ms = performance.now() - start;
  let rows = null;
  if (response.status === 200) {
    const body = JSON.parse(text);
    rows = Array.isArray(body) ? body : (body.result || []);
    if (operation.page) state[operation.page] = rows.reduce((m, r) => Math.max(m, Number(r.srvModified) || 0), 0);
  }
  return { ms, status: response.status, rows };
}

async function reads (roster, anchor, repeats, out) {
  const ops = operations(anchor), credentials = [], times = {}, statuses = {}, content = {}, rowCounts = {};
  for (const tenant of roster) credentials.push(await bearer(tenant));
  const started = new Date().toISOString();
  for (let repeat = -1; repeat < repeats; repeat++) {
    // repeat -1 warms three tenants and is discarded.
    const visit = repeat < 0 ? roster.slice(0, 3) : roster;
    for (let i = 0; i < visit.length; i++) {
      const state = {};
      for (const operation of ops) {
        const r = await timed(visit[i], credentials[i], operation, state);
        if (repeat < 0) continue;
        ((times[operation.op] ??= [])[repeat] ??= []).push(r.ms);
        (statuses[operation.op] ??= {})[r.status] = ((statuses[operation.op] ??= {})[r.status] || 0) + 1;
        if (r.rows) (rowCounts[operation.op] ??= 0, rowCounts[operation.op] += r.rows.length);
        if (repeat === 0 && r.rows) (content[operation.op] ??= {})[visit[i].id] = digests(r.rows, operation.key);
      }
    }
  }
  const result = { version: 1, edge: EDGE, anchorMs: anchor, tenants: roster.length, repeats, started, finished: new Date().toISOString(),
    credentialKinds: [...new Set(credentials.map(c => c.kind))], times, statuses, returnedRows: rowCounts, content };
  fs.writeFileSync(out, JSON.stringify(result));
  process.stdout.write(JSON.stringify({ written: out, statuses }) + '\n');
}

async function write (roster, anchor, index, attempt, mode) {
  // 288 synthetic correction boluses for one tenant without identifiers: the v1 fallback key (created_at,
  // eventType) makes the second POST a resend of the same documents. Spread 1 minute apart from anchor-47h so the
  // 48h reads above are already taken; this phase runs last.
  const tenant = roster[index];
  const base = anchor - 47 * HOUR + attempt * 300 * 60000;
  const docs = Array.from({ length: 288 }, (_, k) => ({ eventType: 'Correction Bolus', insulin: 0.05,
    created_at: new Date(base + k * 60000).toISOString(), enteredBy: 'p95-matched-lock-probe', utcOffset: 0, notes: mode }));
  const start = performance.now();
  const response = await fetch(EDGE + '/api/v1/treatments?token=' + encodeURIComponent(tenant.token), {
    method: 'POST', headers: { Host: tenant.host, 'Content-Type': 'application/json' }, body: JSON.stringify(docs) });
  const body = await response.text();
  const ms = performance.now() - start;
  let stored = null;
  try { stored = JSON.parse(body).length; } catch { stored = null; }
  process.stdout.write(JSON.stringify({ tenant: tenant.id, mode, attempt, status: response.status, ms, acknowledged: stored }) + '\n');
}

if (require.main === module) {
  const [action, file, anchorText, a, b, c] = process.argv.slice(2);
  const roster = JSON.parse(fs.readFileSync(file, 'utf8')).sort((x, y) => x.host < y.host ? -1 : 1);
  const anchor = Number(anchorText);
  if (!Number.isSafeInteger(anchor) || !roster.length) throw new Error('P95_PROBE_INPUT');
  const run = action === 'reads' ? reads(roster, anchor, Number(a), b)
    : action === 'write' ? write(roster, anchor, Number(a), Number(b), c) : Promise.reject(new Error('P95_PROBE_ACTION'));
  run.catch(error => { process.stderr.write(String(error && error.message) + '\n'); process.exitCode = 1; });
}
module.exports = { canonical, digests, operations };
