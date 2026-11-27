'use strict';
// node --test shift.test.cjs: the restore's clock move on CSV rows (no database, no application tree).
const test = require('node:test');
const assert = require('node:assert');
const { transformer, parse } = require('./shift.cjs');

const anchor = Date.UTC(2026, 10, 27, 18, 0, 0);
const shiftMs = 3 * 86400000 + 7 * 3600000;          // 3 days 7 hours: whole 5-minute cycles, crosses UTC days
const srvShiftMs = shiftMs + 123457;
const iso = ms => new Date(ms).toISOString();
const csv = fields => fields.map(f => f === null ? '' : typeof f === 'number' ? f : '"' + f.replaceAll('"', '""') + '"').join(',') + '\n';

test('device status documents move every in-window time, keep the rest and recompute the day', () => {
  const created = anchor - 3600000;
  const doc = { device: 'loop://x', created_at: iso(created), utcOffset: 0, srvCreated: anchor + 5, srvModified: anchor + 5,
    openaps: { iob: { time: iso(created), lastTemp: { date: created, rate: 0.5 } } }, pump: { clock: iso(created).replace('.000Z', 'Z') },
    store: { startDate: '1970-01-01T00:00:00.000Z' }, note: 'say "hi", ok', pumpId: anchor - 1000 };
  const row = transformer({ columns: ['tenant_id', 'id_kind', 'doc', 'day'], shiftMs, srvShiftMs, buildAnchorUnixMs: anchor });
  const out = parse(row(csv(['11111111-1111-4111-8111-111111111111', 'objectid', JSON.stringify(doc), iso(created).slice(0, 10)]).trimEnd()));
  const moved = JSON.parse(out[2].text);
  assert.strictEqual(moved.created_at, iso(created + shiftMs));
  assert.strictEqual(moved.openaps.iob.time, iso(created + shiftMs));
  assert.strictEqual(moved.openaps.iob.lastTemp.date, created + shiftMs);
  assert.strictEqual(moved.pump.clock, iso(created + shiftMs).replace('.000Z', 'Z'), 'second-precision text keeps its form');
  assert.strictEqual(moved.srvCreated, anchor + 5 + srvShiftMs);
  assert.strictEqual(moved.store.startDate, '1970-01-01T00:00:00.000Z', 'outside the window: not a history time');
  assert.strictEqual(moved.pumpId, anchor - 1000, 'an in-window number under a non-time key stays');
  assert.strictEqual(moved.note, 'say "hi", ok');
  assert.strictEqual(out[3].text, iso(created + shiftMs).slice(0, 10));
});

test('lean rows move their time columns and extras; NULL and empty text stay distinct', () => {
  const columns = ['tenant', 'tagged_id', 'identifier', 'srv_modified', 'srv_created', 'utc_offset', 'date', 'sgv', 'flags', 'extras'];
  const row = transformer({ columns, shiftMs, srvShiftMs, buildAnchorUnixMs: anchor });
  const line = csv([7, '\\x01aa', '', anchor + 9, null, 0, anchor - 300000, 120, 11, JSON.stringify({ timestamp: iso(anchor - 300000), delta: 2 })]).trimEnd();
  const out = parse(row(line).trimEnd());
  assert.deepStrictEqual(out.map(f => f.text), ['7', '\\x01aa', '', String(anchor + 9 + srvShiftMs), '', '0',
    String(anchor - 300000 + shiftMs), '120', '11', JSON.stringify({ timestamp: iso(anchor - 300000 + shiftMs), delta: 2 })]);
  assert.strictEqual(out[2].quoted, true, 'empty text');
  assert.strictEqual(out[4].quoted, false, 'NULL');
});

test('a zero shift leaves clinical times and moves only server stamps', () => {
  const row = transformer({ columns: ['tenant_id', 'id_kind', 'doc'], shiftMs: 0, srvShiftMs: 1000, buildAnchorUnixMs: anchor });
  const doc = { created_at: iso(anchor), mills: anchor, srvModified: anchor + 1 };
  const moved = JSON.parse(parse(row(csv(['t', 'objectid', JSON.stringify(doc)]).trimEnd()).trimEnd())[2].text);
  assert.deepStrictEqual(moved, { created_at: iso(anchor), mills: anchor, srvModified: anchor + 1001 });
});

test('a lean time column outside the window is refused', () => {
  const row = transformer({ columns: ['tenant', 'date'], shiftMs, srvShiftMs, buildAnchorUnixMs: anchor });
  assert.throws(() => row('1,5'), /FIXTURE_FILES_TIME_COLUMN/);
});
