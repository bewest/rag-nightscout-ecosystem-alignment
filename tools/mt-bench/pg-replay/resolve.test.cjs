'use strict';
// node --test tools/mt-bench/pg-replay/resolve.test.cjs
const test = require('node:test');
const assert = require('node:assert');
const r = require('./resolve.cjs');

const REQ = '"nsdemo_outbox".tenant_notification_requests';
const sample = () => ({ t: 'sample' });
const kind = (texts, params = {}) => ({ statements: texts.map((text, i) => ({ text, params: params[i] || [] })), samples: [] });
const insertKind = kind(['BEGIN', 'INSERT INTO ' + REQ + ' (tenant_id,request_id) VALUES ($1,$2) RETURNING *', 'COMMIT']);
const lookup = 'SELECT * FROM ' + REQ + ' WHERE tenant_id=$1 AND request_id=$2';
const mk = update => kind(['BEGIN', lookup, 'SELECT * FROM ' + REQ + ' WHERE tenant_id=$1 AND request_id=$2 FOR UPDATE', update, 'COMMIT'],
  { 1: [{ t: 'tenant' }, sample()] });
const claim = mk('UPDATE ' + REQ + " SET state='attempting',attempt=attempt+1,attempt_token=$3,attempt_until=$4 WHERE tenant_id=$1 AND request_id=$2 RETURNING *");
const extend = mk('UPDATE ' + REQ + ' SET attempt_until=$3 WHERE tenant_id=$1 AND request_id=$2 AND attempt_token=$4');
const accept = mk('UPDATE ' + REQ + ' SET state=$4,next_at=$5,accepted_at=$6,receipt=$7::jsonb WHERE tenant_id=$1 AND request_id=$2 AND attempt_token=$3');

test('classifyKind names each part of the request lifecycle and ignores other kinds', () => {
  assert.deepStrictEqual(r.classifyKind(insertKind), { role: 'create', insert: 1, lookup: -1 });
  assert.deepStrictEqual(r.classifyKind(claim), { role: 'claim', insert: -1, lookup: 1 });
  assert.strictEqual(r.classifyKind(extend).role, 'extend');
  assert.strictEqual(r.classifyKind(accept).role, 'accept');
  assert.strictEqual(r.classifyKind(kind(['SELECT * FROM ' + REQ + ' WHERE tenant_id=$1 AND consumer=$2 ORDER BY created_at LIMIT $3'])), null);
  // a lookup whose id is already bound (not a sampled captured id) needs no resolution
  const bound = kind(['BEGIN', lookup, 'UPDATE ' + REQ + ' SET attempt_until=$3 WHERE tenant_id=$1 AND request_id=$2'], { 1: [{ t: 'tenant' }, { t: 'bind', s: 0, col: 'request_id' }] });
  assert.strictEqual(r.classifyKind(bound), null);
});

test('pools: claim takes the oldest pending, accept removes a claimed request, extend keeps it', () => {
  const pools = r.newPools(); const rand = () => 0;
  assert.strictEqual(r.takeFor('claim', pools, rand), null);
  assert.strictEqual(r.takeFor('accept', pools, rand), null);
  r.recordSuccess('create', pools, null, { request_id: 'a' }, 't1');
  r.recordSuccess('create', pools, null, { request_id: 'b' }, 't2');
  r.recordSuccess('create', pools, null, null, 't3');           // an insert that returned no row is not recorded
  const a = r.takeFor('claim', pools, rand);
  assert.deepStrictEqual(a, { target: 't1', id: 'a' });
  assert.strictEqual(pools.pending.length, 1);
  r.recordSuccess('claim', pools, a, null, 't1');
  assert.strictEqual(r.takeFor('extend', pools, rand), a);
  assert.strictEqual(pools.claimed.length, 1);
  assert.strictEqual(r.takeFor('accept', pools, rand), a);
  assert.strictEqual(pools.claimed.length, 0);
});

test('guardColumns reads WHERE guards only, not SET assignments', () => {
  const text = 'UPDATE "x".c SET checkpoint=$3,output_revision=$10 WHERE tenant_id=$1 AND consumer=$2 AND work_version=2 AND work_observed IS NOT DISTINCT FROM $19::bigint[] AND output_revision=$25::bigint RETURNING work_enabled';
  assert.deepStrictEqual(r.guardColumns(text), [['tenant_id', 0], ['consumer', 1], ['work_observed', 18], ['output_revision', 24]]);
  assert.deepStrictEqual(r.guardColumns('SELECT * FROM x WHERE a=$1'), []);
  assert.deepStrictEqual(r.guardColumns('INSERT INTO x (a) VALUES ($1)'), []);
});

test('rebindGuards replaces sampled guards from the unit\'s own earlier row and nothing else', () => {
  const st = { text: 'UPDATE c SET v=$3 WHERE tenant_id=$1 AND a IS NOT DISTINCT FROM $4 AND b=$5 AND c=$6', params: [{ t: 'tenant' }, sample(), sample(), sample(), { t: 'bind', s: 0, col: 'b' }, sample()] };
  const values = ['T', 'k', 'new', 'old-a', 'bound-b', 'old-c'];
  const n = r.rebindGuards(st, 2, values, [null, { a: '{1,2}', b: 'x' }]);
  assert.strictEqual(n, 1);                                    // a (sampled, present); b is bound; c is not in the row
  assert.deepStrictEqual(values, ['T', 'k', 'new', '{1,2}', 'bound-b', 'old-c']);
  assert.strictEqual(r.rebindGuards(st, 0, ['T', 'k', 'n', 'o', 'b', 'c'], [{ a: '1' }]), 0);   // only earlier statements count
});

test('stateSeed finds the producer state update and its captured consumer and config identity', () => {
  const text = 'UPDATE "nsdemo_outbox".tenant_notification_state SET revision=$3,config_identity=$4,producer=$5::jsonb WHERE tenant_id=$1 AND consumer=$2 AND revision=$6 RETURNING *';
  const k = { statements: [{ text: 'BEGIN' }, { text }], samples: [{ params: [[], ['t', 'realtime-x', 24, 'cfg', '{}', 7]] }] };
  assert.deepStrictEqual(r.stateSeed({ kinds: [insertKind, k] }), { table: '"nsdemo_outbox".tenant_notification_state', consumer: 'realtime-x', config: 'cfg' });
  assert.strictEqual(r.stateSeed({ kinds: [insertKind] }), null);
});

test('rebindGuards: a sampled SET value equal to a rebound guard follows it; short values do not', () => {
  const st = { text: 'UPDATE c SET done=$3,n=$4,m=$5 WHERE tenant_id=$1 AND obs IS NOT DISTINCT FROM $6', params: [{ t: 'tenant' }, sample(), sample(), sample(), sample(), sample()] };
  const captured = [1796322759530, '1', '1', '1', null, '1'];
  const values = ['T', 'k', captured.slice(), '1', 'other', captured.slice()];
  r.rebindGuards(st, 2, values, [null, { obs: '{7,8,9,10,11,12}' }]);
  assert.deepStrictEqual(values.slice(2), ['{7,8,9,10,11,12}', '1', 'other', '{7,8,9,10,11,12}']);
});
