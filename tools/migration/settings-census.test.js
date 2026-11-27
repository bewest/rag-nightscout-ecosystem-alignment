'use strict';
// node --test tools/migration/settings-census.test.js  (synthetic data only)
const test = require('node:test');
const assert = require('node:assert');
const { census } = require('./settings-census');

const SECRET = 'synthetic-secret-value-0001';
const list = { kind: 'List', items: [
  { metadata: { name: 'tenant-a' }, data: { API_SECRET: SECRET, ENABLE: 'careportal bridge pushover', BRIDGE_PASSWORD: SECRET, PUSHOVER_USER_KEY: SECRET, BG_HIGH: '250' } },
  { metadata: { name: 'tenant-b' }, data: { API_SECRET: SECRET, ENABLE: 'connect loop', CONNECT_SOURCE: 'librelinkup', LOOP_APNS_KEY: SECRET, AUTH_DEFAULT_ROLES: 'denied' } },
  { metadata: { name: 'tenant-c' }, data: { API_SECRET: SECRET, FRAME_URL_1: 'https://example.invalid' } }
] };

test('aggregate counts sources, delivery and enable tokens', () => {
  const { aggregate } = census(require('./settings-census').tenantsFrom(list));
  assert.equal(aggregate.tenants, 3);
  assert.equal(aggregate.sources['dexcom-share (bridge)'], 1);
  assert.equal(aggregate.sources.librelinkup, 1);
  assert.equal(aggregate.sources['(none: uploader writes directly)'], 1);
  assert.equal(aggregate.signals.delivery_pushover, 1);
  assert.equal(aggregate.signals.delivery_loop_apns, 1);
  assert.equal(aggregate.signals.custom_thresholds, 1);
  assert.equal(aggregate.enable_tokens.careportal, 1);
  assert.equal(aggregate.by_group.frames, 1);
});

test('no secret value and no tenant name reaches the aggregate', () => {
  const { aggregate } = census(require('./settings-census').tenantsFrom(list));
  const text = JSON.stringify(aggregate);
  assert.ok(!text.includes(SECRET), 'secret value leaked');
  assert.ok(!/tenant-[abc]/.test(text), 'tenant name leaked');
});

test('per-tenant signals name tenants but carry no secret', () => {
  const { rows } = census(require('./settings-census').tenantsFrom(list));
  assert.deepEqual(rows.map(r => r.tenant), ['tenant-a', 'tenant-b', 'tenant-c']);
  assert.ok(!JSON.stringify(rows).includes(SECRET));
  assert.equal(rows[1].anonymous, 'denied');
});
