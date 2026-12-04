'use strict';
// Row resolution for the replay driver: a follow-up statement must change a row the replay owns, not a row of the
// capture. Pure functions (no database, no clock), so the rules are testable; driver.cjs applies them.
//
// Three rules, each stated by the statement texts of the templates (the template format is unchanged):
//  1. Own-request pools. A kind that INSERTs a notification request records the id the database returned; the kinds that
//     look a request up by id (claim, heartbeat/extend, accept) take an id from those pools, and the tenant it belongs
//     to, instead of a sampled captured id (which matches nothing in a restored fixture). Claim takes the oldest
//     pending request, accept removes a claimed one, extend reads a claimed one.
//  2. Own-row guards. An UPDATE or DELETE whose WHERE guards (col = $n, col IS NOT DISTINCT FROM $n) are sampled from
//     the capture takes the value from the row an earlier statement of the same unit read, when that row has the column.
//  3. Seeded state. A notification producer's state row is created by the product on first use and then only updated
//     under a revision guard; a commission-local restore has none, so the driver creates it once per tenant at setup.

const REQUESTS = /^\s*(INSERT INTO|UPDATE|SELECT \* FROM)\s+"[^"]+"\.tenant_notification_requests\b/;
const LOOKUP = /^\s*SELECT \* FROM "[^"]+"\.tenant_notification_requests WHERE tenant_id=\$1 AND request_id=\$2\s*$/;
const INSERT = /^\s*INSERT INTO "[^"]+"\.tenant_notification_requests\b/;
const CLAIM = /^\s*UPDATE "[^"]+"\.tenant_notification_requests SET state='attempting'/;
const EXTEND = /^\s*UPDATE "[^"]+"\.tenant_notification_requests SET attempt_until=\$3 WHERE/;
const ACCEPT = /^\s*UPDATE "[^"]+"\.tenant_notification_requests SET state=\$4,next_at=\$5,accepted_at=\$6/;
const STATE_UPDATE = /^\s*UPDATE ("[^"]+"\.tenant_notification_state) SET revision=\$3,config_identity=\$4,producer=\$5::jsonb WHERE tenant_id=\$1 AND consumer=\$2 AND revision=\$6/;

// The kind's part in the request lifecycle: { role: 'create'|'claim'|'extend'|'accept', insert, lookup } or null.
function classifyKind (kind) {
  const texts = kind.statements.map(s => s.text);
  if (!texts.some(t => REQUESTS.test(t))) return null;
  const insert = texts.findIndex(t => INSERT.test(t));
  if (insert >= 0) return { role: 'create', insert, lookup: -1 };
  const lookup = texts.findIndex((t, i) => LOOKUP.test(t) && kind.statements[i].params[1] && kind.statements[i].params[1].t === 'sample');
  if (lookup < 0) return null;
  const role = texts.some(t => CLAIM.test(t)) ? 'claim' : texts.some(t => EXTEND.test(t)) ? 'extend' : texts.some(t => ACCEPT.test(t)) ? 'accept' : null;
  return role ? { role, insert: -1, lookup } : null;
}

function newPools () { return { pending: [], claimed: [] }; }

// The request a follow-up unit works on: { target, id } or null when the replay holds none (the unit then runs as
// captured and matches nothing; counted by the driver as a miss). rand() is the driver's seeded generator.
function takeFor (role, pools, rand) {
  if (role === 'claim') return pools.pending.shift() || null;
  if (!pools.claimed.length) return null;
  const at = Math.floor(rand() * pools.claimed.length);
  if (role === 'extend') return pools.claimed[at];
  const entry = pools.claimed[at];   // accept
  pools.claimed[at] = pools.claimed[pools.claimed.length - 1]; pools.claimed.pop();
  return entry;
}

// After a unit succeeded: a create records the returned request; a claim moves its request to claimed.
const POOL_CAP = 200000;
function recordSuccess (role, pools, entry, insertedRow, target) {
  if (role === 'create' && insertedRow && insertedRow.request_id && pools.pending.length < POOL_CAP) pools.pending.push({ target, id: String(insertedRow.request_id) });
  else if (role === 'claim' && entry) pools.claimed.push(entry);
}

// WHERE guards of an UPDATE or DELETE: [[column, zero-based parameter index], ...]. SET assignments are not guards.
function guardColumns (text) {
  if (!/^\s*(UPDATE|DELETE)\b/i.test(text)) return [];
  const at = text.search(/\sWHERE\s/i);
  if (at < 0) return [];
  const out = [];
  for (const m of text.slice(at).matchAll(/\b([a-z_][a-z0-9_]*)\s*(?:=|IS NOT DISTINCT FROM)\s*\$(\d+)/gi)) out.push([m[1].toLowerCase(), Number(m[2]) - 1]);
  return out;
}

// Replace sampled guard values with the columns of the latest earlier first row that has them. Returns the number
// rebound. `results[s]` is statement s's first row (or null); `st.params[j].t` is the template's typing.
// A sampled value that the capture shows equal to a rebound guard's (a completion mark set to the very value the guard
// observed, which a CHECK on the row ties together) follows it. Short values are never matched: '1' proves nothing.
function rebindGuards (st, i, values, results) {
  if (!st.guards) st.guards = guardColumns(st.text);
  const moved = [];
  for (const [col, j] of st.guards) {
    if (!st.params[j] || st.params[j].t !== 'sample') continue;
    for (let s = i - 1; s >= 0; s--) {
      const row = results[s];
      if (row && Object.prototype.hasOwnProperty.call(row, col)) { moved.push([j, JSON.stringify(values[j]), row[col]]); values[j] = row[col]; break; }
    }
  }
  const guardIdx = new Set(st.guards.map(g => g[1]));
  for (const [, old, now] of moved) {
    if (!old || old.length < 12) continue;
    values.forEach((v, k) => { if (!guardIdx.has(k) && st.params[k] && st.params[k].t === 'sample' && JSON.stringify(v) === old) values[k] = now; });
  }
  return moved.length;
}

// The state row to seed: { table, consumer, config } from the first template kind that updates it, or null.
function stateSeed (T) {
  for (const k of T.kinds) {
    for (let i = 0; i < k.statements.length; i++) {
      const m = STATE_UPDATE.exec(k.statements[i].text);
      const p = k.samples[0] && k.samples[0].params[i];
      if (m && p && typeof p[1] === 'string' && typeof p[3] === 'string') return { table: m[1], consumer: p[1], config: p[3] };
    }
  }
  return null;
}

module.exports = { classifyKind, newPools, takeFor, recordSuccess, guardColumns, rebindGuards, stateSeed };
