#!/usr/bin/env node
'use strict';

// Bench transform (2026-11-12, MT-API-FIXED-ROSTER): turn a bootstrapped one-api Compose state
// (nightscout-deploy bindings/compose/multitenant, d1c7aca) into N equal api replicas behind one
// service address, with a fixed participant roster. Synthetic state only; run after bootstrap and
// before the roles start. It is the bench's stand-in for the nightscout-deploy change listed in
// reports/tenancy/api-replicas-2026-11-12/README.md; it edits no deploy file.
//
//   replicate.js <state dir> <N> <deploy multitenant dir> <out dir> [--pin api-1] [--omit api-N] [--alias-roster api-N]
//
// Writes, per replica i (1..N): <state>/api-i/{env,config,operation,...}.json (replica 1 keeps <state>/api
// so the base service is unchanged), and in <out>: compose.replicas.yaml and nginx.replicas.conf.
//   - every api replica listens on serve.internal 0.0.0.0:7001 (network; UDS cannot be a shared
//     service destination) and carries Compose network alias `api-internal`;
//   - every role calls api on the service address http://api-internal:7001 (NS_API_INTERNAL_URL);
//   - every role's operation.json lists the N api participants, each with its own address
//     http://<service>:7001 (core: participant `address`, fixed roster);
//   - the restore operator's roster (ops/config.json control.participants) names each replica;
//   - nginx's public api upstream is the alias, re-resolved through Docker DNS.
// Controls: --pin <id> points every caller's NS_API_INTERNAL_URL at one replica (the load-spread
// control); --omit <id> leaves a replica out of the operator roster (census control);
// --alias-roster <id> addresses that roster entry by the service address (service-aliased control);
// --no-drain <id> sets that replica's internal drain deadline to 0 (drain control).
const fs = require('node:fs');
const path = require('node:path');

const [state, count, deployDir, out, ...flags] = process.argv.slice(2);
const N = Number(count);
if (!state || !Number.isSafeInteger(N) || N < 1 || N > 16 || !deployDir || !out) {
  console.error('usage: replicate.js <state> <N> <deploy multitenant dir> <out> [--pin id] [--omit id] [--alias-roster id]'); process.exit(64);
}
const opt = name => { const i = flags.indexOf(name); return i >= 0 ? flags[i + 1] : null; };
const pin = opt('--pin'), omit = opt('--omit'), aliasRoster = opt('--alias-roster'), noDrain = opt('--no-drain');
const PORT = 7001, SERVICE = 'http://api-internal:' + PORT;
const ids = Array.from({ length: N }, (_, i) => 'api-' + (i + 1));
const host = id => id === 'api-1' ? 'api' : id; // Compose service (and DNS) name of each replica
const dirOf = id => path.join(state, id === 'api-1' ? 'api' : id);
// Idempotent: the bootstrap's one-api files are kept beside each as *.one-api.json on the first run
// and every run derives from them, so a control can be applied or removed by running again.
const read = file => {
  const kept = file.replace(/\.json$/, '.one-api.json');
  if (!fs.existsSync(kept)) { fs.copyFileSync(file, kept); fs.chmodSync(kept, 0o600); }
  return JSON.parse(fs.readFileSync(kept, 'utf8'));
};
const write = (file, value) => { fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 }); fs.writeFileSync(file, JSON.stringify(value), { mode: 0o600 }); fs.chmodSync(file, 0o600); };
for (const id of [pin, omit, aliasRoster, noDrain]) if (id && !ids.includes(id)) { console.error('unknown replica ' + id); process.exit(64); }

const roles = ['api', 'realtime', 'evaluator', 'tenant-admin'];
const base = Object.fromEntries(roles.map(role => [role, {
  env: read(path.join(state, role, 'env.json')), operation: read(path.join(state, role, 'operation.json')) }]));
const apiRow = base.api.operation.participants.find(row => row.id === 'api');
if (!apiRow || base.api.operation.participantId !== 'api') throw new Error('expected the one-api plan (participant id api)');
const apiRows = ids.map(id => ({ ...apiRow, id, address: { url: 'http://' + host(id) + ':' + PORT } }));
const participants = [...apiRows, ...base.api.operation.participants.filter(row => row.id !== 'api')];
const target = pin ? 'http://' + host(pin) + ':' + PORT : SERVICE;
const callerEnv = env => { const next = { ...env }; delete next.NS_API_INTERNAL_SOCKET; next.NS_API_INTERNAL_URL = target; return next; };

for (const role of roles.filter(role => role !== 'api')) {
  write(path.join(state, role, 'env.json'), callerEnv(base[role].env));
  write(path.join(state, role, 'operation.json'), { ...base[role].operation, participants });
}
const apiFiles = fs.readdirSync(path.join(state, 'api')).filter(name => !['env.json', 'operation.json'].includes(name) && !name.endsWith('.one-api.json'));
for (const id of ids) {
  const dir = dirOf(id);
  if (id !== 'api-1') for (const name of apiFiles) { fs.mkdirSync(dir, { recursive: true, mode: 0o700 }); fs.copyFileSync(path.join(state, 'api', name), path.join(dir, name)); fs.chmodSync(path.join(dir, name), 0o600); }
  const env = callerEnv(base.api.env);
  delete env.NS_SERVE_INTERNAL_SOCKET;
  // A replica reaches its own role on its own listener; the service address must name the same port.
  env.NS_API_INTERNAL_URL = SERVICE;
  Object.assign(env, { NS_SERVE_INTERNAL_HOST: '0.0.0.0', NS_SERVE_INTERNAL_PORT: String(PORT) });
  // Drain control: this replica's serve.internal force-closes at once on SIGTERM (deadline 0).
  if (id === noDrain) env.NS_SERVE_INTERNAL_SHUTDOWN_TIMEOUT_MS = '0';
  write(path.join(dir, 'env.json'), env);
  write(path.join(dir, 'operation.json'), { ...base.api.operation, participantId: id, participants });
}

const ops = read(path.join(state, 'ops', 'config.json'));
const apiPeer = ops.control.participants.find(row => row.id === 'api');
if (!apiPeer) throw new Error('operator roster has no api participant');
const endpoint = id => ({ url: (id === aliasRoster ? SERVICE : 'http://' + host(id) + ':' + PORT) + '/', trust: 'network',
  maxBytes: apiPeer.endpoint.maxBytes, timeoutMs: apiPeer.endpoint.timeoutMs });
ops.control.participants = [...ids.filter(id => id !== omit).map(id => ({ id, roles: apiPeer.roles, namespaces: apiPeer.namespaces, endpoint: endpoint(id) })),
  ...ops.control.participants.filter(row => row.id !== 'api')];
write(path.join(state, 'ops', 'config.json'), ops);

// Compose: replica 1 is the existing `api` service; replicas 2..N extend it with their own state.
const here = __dirname;
const compose = ['# Generated by tools/mt-bench/api-replicas/replicate.js; bench only.', 'services:'];
const replica = (id, extend) => {
  compose.push('  ' + host(id) + ':');
  if (extend) compose.push('    extends: {file: ' + JSON.stringify(path.join(deployDir, 'compose.yaml')) + ', service: api}',
    '    depends_on: {postgres: {condition: service_healthy}, vault: {condition: service_healthy}}');
  compose.push('    networks: {backend: {aliases: [api-internal]}}',
    '    environment: {NODE_OPTIONS: "-r /opt/bench/diag.js", NS_BENCH_REPLICA: ' + id + '}',
    '    volumes:',
    ...(extend ? ['      - ${NS_DEMO_STATE}/' + id + ':/run/ns-config:ro', '      - ${NS_DEMO_STATE}/ipc:/run/ns-ipc', '      - ${NS_DEMO_STATE}/tls/ca.crt:/run/ns-ca/ca.crt:ro'] : []),
    '      - ' + path.join(here, 'health.js') + ':/opt/app/deploy/multitenant/health.js:ro',
    '      - ' + here + ':/opt/bench:ro');
};
ids.forEach((id, i) => replica(id, i > 0));
for (const role of ['realtime', 'evaluator', 'tenant-admin']) {
  compose.push('  ' + role + ':', '    volumes:', '      - ' + path.join(here, 'health.js') + ':/opt/app/deploy/multitenant/health.js:ro');
}
compose.push('  nginx:', '    volumes:', '      - ' + path.join(out, 'nginx.replicas.conf') + ':/etc/nginx/nginx.conf:ro');
fs.mkdirSync(out, { recursive: true });
fs.writeFileSync(path.join(out, 'compose.replicas.yaml'), compose.join('\n') + '\n');
const nginx = fs.readFileSync(path.join(deployDir, 'nginx.compose.conf'), 'utf8');
const line = '  upstream api { zone upstream_api 64k; server api:1337 resolve; }';
if (!nginx.includes(line)) throw new Error('deploy nginx.compose.conf api upstream changed');
fs.writeFileSync(path.join(out, 'nginx.replicas.conf'), nginx.replace(line, '  upstream api { zone upstream_api 64k; server ' + (pin ? host(pin) : 'api-internal') + ':1337 resolve; }'));
console.log(JSON.stringify({ replicas: ids.map(host), service: target, roster: ops.control.participants.map(row => row.id + '=' + (row.endpoint.url || row.endpoint.socketPath)), pin, omit, aliasRoster, noDrain }));
