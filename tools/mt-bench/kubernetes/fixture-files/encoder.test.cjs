'use strict';
// node --test encoder.test.cjs   (pure parts of the encoder adapter; the live build is measured with the application image)
const test = require('node:test');
const assert = require('node:assert');
process.env.FIXTURE_APP_ROOT ||= __dirname;
const c = require('./common.cjs');

const code = fn => { try { fn(); } catch (e) { return e.message; } return null; };

test('a heap column the encoder does not write is refused before any file is built', () => {
  const wanted = ['tenant', 'object_id', 'date'];
  assert.strictEqual(code(() => c.checkEncoderColumns(['tenant', 'object_id', 'date'], wanted, 'entries')), null);
  assert.strictEqual(code(() => c.checkEncoderColumns(['tenant', 'object_id', 'date', 'added'], wanted, 'entries')), 'FIXTURE_FILES_ENCODER_COLUMNS_ENTRIES');
  assert.strictEqual(code(() => c.checkEncoderColumns(['tenant', 'date', 'object_id'], wanted, 'entries')), 'FIXTURE_FILES_ENCODER_COLUMNS_ENTRIES');
  assert.strictEqual(code(() => c.checkEncoderColumns(['tenant', 'object_id'], wanted, 'entries')), 'FIXTURE_FILES_ENCODER_COLUMNS_ENTRIES');
});

test('values become COPY csv text by column type', () => {
  assert.strictEqual(c.csvValue(Buffer.from('0a0b', 'hex'), 'bytea'), '\\x0a0b');
  assert.strictEqual(c.csvValue([Buffer.from('0a', 'hex')], 'bytea[]'), '{"\\\\x0a"}');
  assert.strictEqual(c.csvValue(['a"b'], 'text[]'), '{"a\\"b"}');
  assert.strictEqual(c.csvValue({ a: 1 }, 'jsonb'), '{"a":1}');
  assert.strictEqual(c.csvValue(null, 'integer'), null);
  assert.strictEqual(c.csv([1, c.csvValue(Buffer.from('ff', 'hex'), 'bytea'), null, 'x']), '1,"\\xff",,"x"\n');
});

test('a duplicate of a declared unique key is refused, and partial and null-distinct keys skip what they do not cover', () => {
  const columns = ['tenant', 'object_id', 'date', 'type', 'identifier'];
  const keys = [{ name: 'k', columns: ['tenant', 'date', 'type'], nullsDistinct: true },
    { name: 'i', columns: ['tenant', 'identifier'], where: "identifier IS NOT NULL AND identifier<>''" }];
  const row = (id, date, type, identifier) => ({ doc: { _id: id }, values: [1, Buffer.from(id, 'hex'), date, type, identifier] });
  const a = row('aa', 1, 'sgv', null), b = row('bb', 2, 'sgv', ''), n1 = row('cc', 3, null, null), n2 = row('dd', 3, null, null);
  assert.strictEqual(code(() => c.checkUnique('entries_rows', columns, keys, [a, b, n1, n2])), null);
  assert.strictEqual(code(() => c.checkUnique('entries_rows', columns, keys, [a, row('ee', 1, 'sgv', null)])), 'FIXTURE_FILES_UNIQUE_ENTRIES_ROWS');
  assert.strictEqual(code(() => c.checkUnique('entries_rows', columns, keys, [row('aa', 1, 'sgv', 'x'), row('bb', 2, 'sgv', 'x')])), 'FIXTURE_FILES_UNIQUE_ENTRIES_ROWS');
});

test('an identifier key that is not the last column skips an absent identifier', () => {
  const columns = ['tenant', 'doc', 'day'];
  const keys = [{ name: 'd', columns: ['tenant', 'identifier', 'day'], where: "identifier IS NOT NULL AND identifier <> ''" }];
  const row = (id, identifier) => ({ doc: { _id: id, identifier }, values: [1, {}, '2026-01-01'] });
  assert.strictEqual(code(() => c.checkUnique('devicestatus_rows', columns, keys, [row('a', undefined), row('b', undefined), row('c', 'x')])), null);
  assert.strictEqual(code(() => c.checkUnique('devicestatus_rows', columns, keys, [row('a', 'x'), row('b', 'x')])), 'FIXTURE_FILES_UNIQUE_DEVICESTATUS_ROWS');
});

test('a tenant written in parts is checked whole: the seen keys carry across parts', () => {
  const columns = ['tenant', 'doc', 'day'];
  const keys = [{ name: 'd', columns: ['tenant', 'identifier', 'day'], where: "identifier IS NOT NULL AND identifier <> ''" }];
  const row = (id, identifier) => ({ doc: { _id: id, identifier }, values: [1, {}, '2026-01-01'] });
  const seen = new Map();
  assert.strictEqual(code(() => c.checkUnique('devicestatus_rows', columns, keys, [row('a', 'x')], seen)), null);
  assert.strictEqual(code(() => c.checkUnique('devicestatus_rows', columns, keys, [row('b', 'x')], seen)), 'FIXTURE_FILES_UNIQUE_DEVICESTATUS_ROWS');
  assert.strictEqual(code(() => c.checkUnique('devicestatus_rows', columns, keys, [row('b', 'x')])), null);
});
