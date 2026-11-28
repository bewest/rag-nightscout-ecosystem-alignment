'use strict';
// node --test sets.test.cjs   (FIXTURE_APP_ROOT is not needed: checkSets reads nothing from the application)
const test = require('node:test');
const assert = require('node:assert');
process.env.FIXTURE_APP_ROOT ||= __dirname;
const { checkSets } = require('./common.cjs');

const code = fn => { try { fn(); } catch (e) { return e.message; } return null; };

test('served and follower are seeded, the import set is exactly the unseeded tail, and none overlap', () => {
  assert.strictEqual(code(() => checkSets({ served: [[0, 150]], follower: [[150, 180]], import: [[180, 200]] }, 200, 20)), null);
  assert.strictEqual(code(() => checkSets({ served: [[0, 150]], follower: [[150, 200]] }, 200, 0)), null);
});

test('an unseeded set outside its range is refused', () => {
  assert.strictEqual(code(() => checkSets({ served: [[0, 150]], follower: [[150, 180]], import: [[170, 190]] }, 200, 20)), 'FIXTURE_FILES_SETS_UNSEEDED_RANGE_IMPORT');
  assert.strictEqual(code(() => checkSets({ served: [[0, 190]], follower: [], import: [[180, 200]] }, 200, 20)), 'FIXTURE_FILES_SETS_UNSEEDED_RANGE_SERVED');
  assert.strictEqual(code(() => checkSets({ served: [[0, 150]], follower: [[150, 180]], import: [[180, 190]] }, 200, 20)), 'FIXTURE_FILES_SETS_UNSEEDED_RANGE_IMPORT');
  assert.strictEqual(code(() => checkSets({ served: [[0, 150]], follower: [[149, 180]], import: [[180, 200]] }, 200, 20)), 'FIXTURE_FILES_SETS_OVERLAP');
  assert.strictEqual(code(() => checkSets({ served: [[0, 150]], follower: [[150, 201]] }, 200, 0)), 'FIXTURE_FILES_SETS_RANGE_FOLLOWER');
});
