'use strict';
// node --test sealed-row.test.cjs, in the tool image (/opt/app is the application image's core; pg and pg-copy-streams
// resolve there): the staged restore's devicestatus_days row equals the product seal's row for the same members, column for
// column, devices included (0104_devicestatus_days_devices; C5(5) sealer equivalence).
const test = require('node:test');
const assert = require('node:assert');
const c = require('./common.cjs');
const { SEALED_COLUMNS, sealedRow } = require('./restore.cjs');

const enc = c.encoder();
const days = c.app('lib/storage/devicestatus-days');
const TYPES = { body: 'bytea', ids: 'bytea[]', identifiers: 'text[]', devices: 'text[]' };

// The product's row: the catalogue encoder's devicestatus_days layout and values, as COPY csv text.
function productRow (members, ctx) {
  const values = enc.heaps.devicestatus_days.encode(members, ctx);
  const columns = enc.heaps.devicestatus_days.columns;
  return { columns: [...columns], row: c.csv(columns.map((col, i) => c.csvValue(values[i], TYPES[col]))),
    devices: values[columns.indexOf('devices')] };
}

// The restore's row: encode() over the members' stored texts, as the staged seal does.
function restoredRow (members, ctx) {
  const texts = members.map(m => ({ text: JSON.stringify(enc.heaps.devicestatus.encode(m.doc, ctx)[1]), resend_order: m.resend_order }));
  return sealedRow(ctx.tenantKey, ctx.day, days.encode(texts));
}

const at = minute => '2026-03-01T00:' + String(minute).padStart(2, '0') + ':00.000Z';
const status = (n, device) => ({ doc: { _id: (n + 1).toString(16).padStart(24, 'a'), created_at: at(n), ...(device === undefined ? {} : { device }),
  openaps: { iob: { iob: 0.1 * n } } }, resend_order: n + 1 });

test('the staged seal copies every product column, devices included', () => {
  assert.deepStrictEqual([...SEALED_COLUMNS], [...enc.heaps.devicestatus_days.columns]);
});

test('a restored day carries the product seal\'s devices and row', () => {
  const ctx = { tenantKey: 7, day: '2026-03-01' };
  const members = [status(0, 'openaps://synthetic-phone'), status(1, ['loop://iPhone', 'openaps://synthetic-phone']),
    status(2, 'nightscout-connect-glooko-sync'), status(3), status(4, 42)];
  const product = productRow(members, ctx);
  assert.deepStrictEqual(product.devices, ['loop://iPhone', 'nightscout-connect-glooko-sync', 'openaps://synthetic-phone']);
  const restored = restoredRow(members, ctx);
  assert.ok(restored.includes('"{""loop://iPhone"",""nightscout-connect-glooko-sync"",""openaps://synthetic-phone""}"'), restored);
  assert.strictEqual(restored, product.row);
});

test('a day with no device string seals an empty devices array, as the product does', () => {
  const ctx = { tenantKey: 7, day: '2026-03-01' };
  const members = [status(0), status(1, 7)];
  const product = productRow(members, ctx);
  assert.deepStrictEqual(product.devices, []);
  assert.strictEqual(restoredRow(members, ctx), product.row);
});
