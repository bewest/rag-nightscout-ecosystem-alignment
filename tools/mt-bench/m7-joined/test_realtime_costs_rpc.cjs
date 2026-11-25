'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
const source = fs.readFileSync(process.env.M7_REALTIME_RPC_SOURCE || path.join(__dirname, 'realtime-costs.cjs'), 'utf8');

async function inspect(current, listener, stats) {
  const calls = [], lines = [];
  const mock = {
    process: {
      env: current ? { ...listener, UNRELATED_PRIVATE_SETTING: 'hidden' } : {},
      stdout: { write: text => lines.push(text) },
      stderr: { write: () => {} },
      exit: () => { throw Error('TIMEOUT'); }
    },
    Buffer, setTimeout, clearTimeout,
    require(name) {
      if (name === 'node:fs') return {
        existsSync(file) {
          assert.equal(file, './lib/server/serve/deployment-settings.js');
          return current;
        }
      };
      if (name === './deploy/multitenant/service-environment') return {
        read() {
          assert.equal(current, false, 'current Compose selects the container environment');
          return { ...listener, UNRELATED_PRIVATE_SETTING: 'hidden' };
        }
      };
      if (name === './lib/server/internal-api/listener-config') return {
        resolve(roles, env) {
          assert.deepEqual(Array.from(roles), ['realtime']);
          assert.deepEqual({ ...env }, listener);
          return { peer(role, options) {
            assert.equal(role, 'realtime');
            assert.equal(options.timeoutMs, 5000);
            return options;
          } };
        }
      };
      if (name === './lib/server/internal-api/clients') return {
        realtimeInspection: () => ({
          async inspectRealtime(...args) {
            calls.push('inspectRealtime');
            assert.equal(args.length, 1);
            assert.equal(JSON.stringify(args[0]), '{}');
            return { kind: 'realtime', processIncarnation: 'synthetic', phase: 'booted', ownerAvailable: true,
              stats, placement: { private: 'excluded' } };
          }
        })
      };
      throw Error('UNEXPECTED_SURFACE:' + name);
    }
  };
  await vm.runInNewContext(source, mock);
  assert.deepEqual(calls, ['inspectRealtime']);
  const packet = JSON.parse(lines[0]);
  assert.equal(packet.placement, undefined);
  assert.deepEqual(packet.stats, stats);
}

(async () => {
  await inspect(false, { XDG_RUNTIME_DIR: '/synthetic' }, { version: 1, delivery: {
    received: 3, completed: 2, retries: 1, workQueries: 4, metadataUpdates: 2, metadataRows: 16, maxMetadataBatch: 16
  } });
  await inspect(true, { NS_SERVE_INTERNAL_HOST: '0.0.0.0', NS_SERVE_INTERNAL_PORT: '19003' }, {
    version: 1, progress: {
      entered: { fetch: 2, prepare: 2, send: 1 }, inflight: { fetch: 0, prepare: 0, send: 0 },
      deadlines: 0, skippedPasses: 0, queued: 0
    }
  });
  process.stdout.write('Legacy and current listener sources: one cached inspection RPC each\n');
})().catch(error => { console.error(error); process.exitCode = 1; });
