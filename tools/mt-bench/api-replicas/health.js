'use strict';

// Bench copy of nightscout-deploy bindings/compose/multitenant/health.js (d1c7aca) for api replicas.
// Change: an api replica's serve.internal is a network listener (0.0.0.0:7001), and its participant
// id is its own (operation.json participantId, e.g. api-2), not the role name. Other roles unchanged.
const fs = require('node:fs');
const net = require('node:net');
const role = process.argv[2];
const roles = {api: {port: 1337}, realtime: {port: 1339}, evaluator: {}, 'tenant-admin': {port: 1341}};
const internalSocket = name => '/run/ns-ipc/' + name + '.sock';
async function main () {
  if (role === 'ui') {
    const response = await fetch('http://127.0.0.1:1340/healthz', {signal: AbortSignal.timeout(1500)});
    if (!response.ok || await response.text() !== 'ok\n') throw new Error();
    return;
  }
  if (!Object.hasOwn(roles, role)) throw new Error();
  const spec = roles[role];
  const network = role === 'api' && process.env.NS_SERVE_INTERNAL_PORT === undefined
    ? JSON.parse(fs.readFileSync('/run/ns-config/env.json', 'utf8')).NS_SERVE_INTERNAL_PORT : process.env.NS_SERVE_INTERNAL_PORT;
  const endpoint = role === 'api' && network ? {url: 'http://127.0.0.1:' + network + '/', trust: 'network', maxBytes: 1048576, timeoutMs: 1500}
    : {socketPath: internalSocket(role), maxBytes: 1048576, timeoutMs: 1500};
  if (endpoint.socketPath && !fs.lstatSync(endpoint.socketPath).isSocket()) throw new Error();
  if (spec.port) await new Promise((resolve, reject) => {
    const socket = net.connect({host: '127.0.0.1', port: spec.port});
    socket.setTimeout(1500);
    socket.once('connect', () => { socket.end(); resolve(); });
    socket.once('timeout', () => { socket.destroy(); reject(new Error()); });
    socket.once('error', reject);
  });
  const self = JSON.parse(fs.readFileSync('/run/ns-config/operation.json', 'utf8')).participantId;
  const request = require('node:crypto').randomUUID();
  const reply = await require('../../lib/server/internal-api/clients').lifecycleParticipant(endpoint).getStatus({request});
  if (reply.request !== request || reply.participant !== self || JSON.stringify(reply.roles) !== JSON.stringify([role])) throw new Error();
}
main().catch(() => { process.exitCode = 1; });
