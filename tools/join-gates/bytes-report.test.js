'use strict';
// node --test tools/join-gates/bytes-report.test.js
const test = require('node:test');
const assert = require('node:assert');
const { summarize, delta } = require('./bytes-report');

const rel = (heap, toast, indexes) => ({ heap, toast, indexes });
function input (over = {}) {
  return {
    loaded: { entries: 100, treatments: 50, devicestatus: 200, profile: 4 },
    tenantDays: { entries: 10, treatments: 5, devicestatus: 20, profile: null },
    byNs: {
      entries: { relations: { entries_rows: rel(30000, 0, 10000) } },
      treatments: { relations: { treatments_rows: rel(20000, 0, 10000) } },
      devicestatus: { relations: { devicestatus_rows_default: rel(0, 0, 8192), devicestatus_days: rel(40000, 200000, 4000) } },
      profile: { relations: { profile_rows: rel(8192, 0, 0) } } },
    counts: { entries: 100, treatments: 50, profile: 4, devicestatus: { hot: 0, sealed: 200 } },
    ...over };
}

test('sealed device status is counted hot plus sealed and both are reported', () => {
  const { tables, failures } = summarize(input());
  assert.deepStrictEqual(failures, []);
  const s = tables.devicestatus.split;
  assert.strictEqual(s.hot.rows, 0);
  assert.strictEqual(s.sealed.docs, 200);
  assert.strictEqual(s.sealed.bytes, 244000);
  assert.strictEqual(tables.devicestatus.totalBytes, 252192);
  assert.strictEqual(s.combinedBytesPerDoc, 1261);
});

test('no budget: a very large row size does not fail', () => {
  const big = input({ byNs: { ...input().byNs, entries: { relations: { entries_rows: rel(5e7, 0, 5e7) } } } });
  const { tables, failures } = summarize(big);
  assert.deepStrictEqual(failures, []);
  assert.ok(tables.entries.bytesPerRow >= 1e6);
});

test('red control: a count that differs from what was loaded fails', () => {
  const { failures } = summarize(input({ counts: { entries: 99, treatments: 50, profile: 4, devicestatus: { hot: 0, sealed: 200 } } }));
  assert.deepStrictEqual(failures, ['COUNT_MISMATCH entries loaded 100 table 99']);
});

test('red control: sealed documents short of what was loaded fail, hot rows alone are not enough', () => {
  const { failures } = summarize(input({ counts: { ...input().counts, devicestatus: { hot: 0, sealed: 150 } } }));
  assert.deepStrictEqual(failures, ['COUNT_MISMATCH devicestatus loaded 200 table 150']);
});

test('a missing table fails; a missing sealed table is fine before J4', () => {
  let r = summarize(input({ counts: { ...input().counts, treatments: null } }));
  assert.deepStrictEqual(r.failures, ['MISSING_TABLE treatments']);
  r = summarize(input({ counts: { ...input().counts, devicestatus: { hot: null, sealed: null } } }));
  assert.ok(r.failures.includes('MISSING_TABLE devicestatus_rows'));
  r = summarize(input({ counts: { ...input().counts, devicestatus: { hot: 200, sealed: null } } }));
  assert.deepStrictEqual(r.failures, []);
  assert.strictEqual(r.tables.devicestatus.split.sealed.table, false);
});

test('delta against a named baseline, whatever its direction', () => {
  const now = summarize(input()).tables;
  const baseline = { tables: { entries: { bytesPerRow: 380, indexPerRow: 90, mbPerTenantDay: 0.002 }, treatments: { bytesPerRow: 700, indexPerRow: 1, mbPerTenantDay: null } } };
  const d = delta(now, baseline, 'abc123', 'b.json');
  assert.strictEqual(d.commit, 'abc123');
  assert.deepStrictEqual(d.tables.entries.bytesPerRow, { was: 380, now: 400, delta: 20 });
  assert.strictEqual(d.tables.treatments.bytesPerRow.delta, -100);
  assert.strictEqual(d.tables.treatments.mbPerTenantDay, null);
  assert.strictEqual(d.tables.devicestatus, null);
});
