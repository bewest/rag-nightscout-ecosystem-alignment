'use strict';
// Unit test of the k6 write-outcome classifier (capacity/k6/workload.js, the classifier:begin/end block), synthetic responses only.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../capacity/k6/workload.js'), 'utf8');
const block = source.slice(source.indexOf('// classifier:begin'), source.indexOf('// classifier:end'));
assert.ok(block.includes('function classifyHttp'), 'classifier block not found');
const { classifyHttp } = new Function(block + '\nreturn { classifyHttp };')();
const post = (status, body, extra = {}) => ({ status, body, ...extra });

test('2xx is accepted, 4xx refused', () => {
  assert.deepEqual(classifyHttp(post(200, '{}'), [200], true), { status: 200, category: 'http_expected', writeOutcome: 'accepted' });
  assert.equal(classifyHttp(post(401, ''), [200], true).writeOutcome, 'refused');
});

test('503 STORAGE_TIMEOUT (typed, uncommitted) is refused', () => {
  const r = classifyHttp(post(503, '{"error":"STORAGE_TIMEOUT"}'), [200], true);
  assert.deepEqual(r, { status: 503, category: 'http_typed_refused', writeOutcome: 'refused' });
});

test('503 STORAGE_BUSY (typed, pool checkout timeout, nothing written) is refused', () => {
  const r = classifyHttp(post(503, '{"error":"STORAGE_BUSY"}'), [200], true);
  assert.deepEqual(r, { status: 503, category: 'http_typed_refused', writeOutcome: 'refused' });
});

test('503 STORAGE_COMMIT_UNKNOWN stays uncertain', () => {
  const r = classifyHttp(post(503, '{"error":"STORAGE_COMMIT_UNKNOWN"}'), [200], true);
  assert.deepEqual(r, { status: 503, category: 'http_unexpected', writeOutcome: 'uncertain' });
});

test('other 5xx, untyped 503, unreadable bodies, timeouts and transport failures stay uncertain', () => {
  for (const response of [post(503, '{"error":"STORAGE_UNAVAILABLE"}'), post(503, ''),
    post(503, 'not json'), post(503, null), post(502, '{"error":"STORAGE_TIMEOUT"}'), post(504, ''),
    post(0, null, { error_code: 1050 }), post(0, null, { error_code: 1000 })])
    assert.equal(classifyHttp(response, [200], true).writeOutcome, 'uncertain', JSON.stringify(response));
});

test('a read is never classified as a write outcome', () => {
  assert.equal(classifyHttp(post(503, '{"error":"STORAGE_TIMEOUT"}'), [200], false).writeOutcome, null);
});
