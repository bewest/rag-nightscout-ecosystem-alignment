'use strict';
// Gate 1: replay the client corpus against a single-site reference (MongoDB) and a multitenant
// candidate (PostgreSQL) and compare responses.
//   node http-differential.js --candidate <core tree> --reference <core tree> --corpus <corpus.json> --out <dir>
//        [--control drop-seed|reorder-candidate] [--mongo-image mongo:8.0.34]
//        [--candidate-mode multitenant|single-site]
// Both trees are plain source directories with node_modules (see prepare-tree.sh).
// The candidate is started by its own tests/fixtures/multitenant-preview-replicas.js (the shipping
// `nightscout multitenant api` CLI, PostgreSQL and Vault in containers owned by that fixture), or with
// --candidate-mode single-site exactly as the reference is (server.js, default env, MongoDB; C7(11) E4).
// Comparison: status, JSON content-type, and body after removing server-assigned fields.
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const crypto = require('node:crypto');
const { spawn, execFileSync } = require('node:child_process');
const { build } = require('./corpus-requests');

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; };
const candTree = path.resolve(arg('candidate')), refTree = path.resolve(arg('reference'));
const corpus = JSON.parse(fs.readFileSync(arg('corpus'), 'utf8'));
const out = path.resolve(arg('out')); fs.mkdirSync(out, { recursive: true });
const control = arg('control', '');
const mongoImage = arg('mongo-image', 'mongo:8.0.34');
const candidateMode = arg('candidate-mode', 'multitenant');
if (!['multitenant', 'single-site'].includes(candidateMode)) throw new Error('--candidate-mode multitenant|single-site');
const anchor = Math.floor(Date.now() / 3600000) * 3600000 + 1800000 - 3600000; // fixed within the hour, in the past
const SECRET = 'synthetic-api-secret-' + crypto.randomBytes(6).toString('hex');
const sha1 = s => crypto.createHash('sha1').update(s).digest('hex');
const sh = (cmd, args) => execFileSync(cmd, args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();

function raw (target, method, p, body, headers) {
  return new Promise((resolve, reject) => {
    const data = body === undefined ? undefined : JSON.stringify(body);
    const req = http.request({ hostname: '127.0.0.1', port: target.port, path: p, method, agent: false,
      headers: { Accept: 'application/json', ...(target.host ? { Host: target.host } : {}), ...(data ? { 'Content-Type': 'application/json' } : {}), ...headers },
      signal: AbortSignal.timeout(20000) }, res => {
      let text = ''; res.setEncoding('utf8'); res.on('data', c => { text += c; });
      res.on('end', () => { let json; try { json = JSON.parse(text); } catch { json = undefined; }
        resolve({ status: res.statusCode, type: String(res.headers['content-type'] || '').split(';')[0], text, json }); });
    });
    req.on('error', reject); req.end(data);
  });
}

const DROP = new Set(['_id', 'srvCreated', 'srvModified', 'sysTime_unused']);
function norm (v) {
  if (Array.isArray(v)) return v.map(norm);
  if (!v || typeof v !== 'object') return v;
  const o = {};
  for (const k of Object.keys(v).sort()) {
    if (DROP.has(k)) continue;
    if (k === 'identifier' && !/^jg-/.test(String(v[k]))) continue;
    o[k] = norm(v[k]);
  }
  return o;
}
// first differing JSON path, for the report
function firstDiff (a, b, at = '$') {
  if (JSON.stringify(a) === JSON.stringify(b)) return null;
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return at + ' length ' + a.length + ' vs ' + b.length;
    for (let i = 0; i < a.length; i++) { const d = firstDiff(a[i], b[i], at + '[' + i + ']'); if (d) return d; }
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) {
      const d = firstDiff(a[k], b[k], at + '.' + k); if (d) return d;
    }
  }
  return at + ' ' + String(JSON.stringify(a)).slice(0, 60) + ' vs ' + String(JSON.stringify(b)).slice(0, 60);
}
// server-assigned stamps in write replies (the server's clock, not a stored difference)
function stampless (v) {
  if (Array.isArray(v)) return v.map(stampless);
  if (!v || typeof v !== 'object') return v;
  const o = {}; for (const k of Object.keys(v)) if (!['lastModified', 'created_at'].includes(k) || k === 'created_at' && typeof v[k] !== 'string') o[k] = stampless(v[k]);
  return o;
}
const view = r => ({ status: r.status, type: r.type, body: r.json === undefined ? r.text.replace(/[0-9a-f]{24}/g, '<id>').slice(0, 300) : norm(r.json) });

async function main () {
  const cleanup = [];
  const mongoName = 'jg-ref-mongo-' + crypto.randomBytes(4).toString('hex');
  let lab, worker;
  try {
    sh('docker', ['run', '-d', '--rm', '--name', mongoName, '--tmpfs', '/data/db', '-p', '127.0.0.1::27017', mongoImage]);
    cleanup.push(() => sh('docker', ['rm', '-f', mongoName]));
    const mongoPort = sh('docker', ['port', mongoName, '27017/tcp']).split('\n')[0].split(':').pop();
    const mongoVersion = (() => { for (let i = 0; i < 30; i++) { try { return sh('docker', ['exec', mongoName, 'mongosh', '--quiet', '--eval', 'db.version()']); } catch { sh('sleep', ['1']); } } return 'unknown'; })();
    // one single-site server per tree, each on its own database in the same container
    async function singleSite (tree, db) {
      const port = await new Promise(r => { const s = require('node:net').createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => r(p)); }); });
      const child = spawn(process.execPath, ['server.js'], { cwd: tree, stdio: ['ignore', 'pipe', 'pipe'],
        env: { PATH: process.env.PATH, HOME: process.env.HOME, TZ: 'UTC', NODE_ENV: 'production', API_SECRET: SECRET, PORT: String(port),
          HOSTNAME: '127.0.0.1', INSECURE_USE_HTTP: 'true', CUSTOMCONNSTR_mongo: 'mongodb://127.0.0.1:' + mongoPort + '/' + db, MONGO_COLLECTION: 'entries' } });
      let log = ''; child.stdout.on('data', b => { log += b; }); child.stderr.on('data', b => { log += b; });
      cleanup.push(() => child.kill('SIGTERM'));
      for (let i = 0; i < 90 && !/Listening on port/.test(log); i++) await new Promise(r => setTimeout(r, 500));
      if (!/Listening on port/.test(log)) throw new Error(db + ' did not start: ' + log.slice(-500));
      const target = { port };
      const auth = { 'api-secret': sha1(SECRET) };
      await raw(target, 'POST', '/api/v2/authorization/subjects', { name: 'Synthetic Viewer 0', roles: ['admin'] }, auth);
      const subj = (await raw(target, 'GET', '/api/v2/authorization/subjects', undefined, auth)).json.find(s => s.name === 'Synthetic Viewer 0');
      const jwt = (await raw(target, 'GET', '/api/v2/authorization/request/' + subj.accessToken)).json.token;
      return { target, headers: v => v === 3 ? { Authorization: 'Bearer ' + jwt } : auth };
    }
    const { target: ref, headers: refHeaders } = await singleSite(refTree, 'jg');

    let cand, candHeaders;
    if (candidateMode === 'single-site') ({ target: cand, headers: candHeaders } = await singleSite(candTree, 'jgc'));
    else {
    lab = require(path.join(candTree, 'tests/fixtures/multitenant-preview-replicas.js'))();
    cleanup.push(() => lab.cleanup());
    await lab.setup();
    const perms = ['entries', 'treatments', 'devicestatus', 'profile', 'food', 'activity', 'settings']
      .flatMap(d => ['read', 'create', 'update', 'delete'].map(a => 'api:' + d + ':' + a));
    await lab.admin.query("UPDATE preview_authorization.tenant_authorization_roles SET permissions=$1 WHERE name='viewer'", [perms]);
    worker = lab.start(); await lab.ready(worker);
    const [A] = lab.tenants;
    const candJwt = await lab.localToken(A);
    candHeaders = v => v === 3 ? { Authorization: 'Bearer ' + candJwt } : { 'api-secret': lab.rootCredential(A) };
    cand = { port: worker.port, host: lab.hosts[0] };
    }

    const plan = build(corpus, anchor);
    const results = [];
    async function both (label, version, method, p, body, opts = {}) {
      const [r, c] = [
        await raw(ref, method, p, body, refHeaders(version)),
        opts.candidateBody !== undefined ? await raw(cand, method, p, opts.candidateBody, candHeaders(version))
          : await raw(cand, method, p, body, candHeaders(version))];
      const a = view(r), b = view(c);
      if (opts.write || /\/profile/.test(p)) { // profile created_at is stamped by the server when the client sends none
        const strip = x => opts.write ? stampless(x) : JSON.parse(JSON.stringify(x, (k, v) => k === 'created_at' && /\/profile/.test(p) ? undefined : v));
        a.body = strip(a.body); b.body = strip(b.body);
      }
      const same = JSON.stringify(a) === JSON.stringify(b);
      results.push({ id: label, method, path: p, same, firstDiff: same ? undefined : firstDiff(a.body, b.body) || ('status/type ' + a.status + '/' + a.type + ' vs ' + b.status + '/' + b.type), reference: a, candidate: b, raw: { referenceBytes: r.text.length, candidateBytes: c.text.length } });
    }
    const seed = plan.seed;
    const seedControlled = control === 'drop-seed' ? { ...seed, entries: seed.entries.slice(1) } : seed;
    for (const coll of ['entries', 'treatments', 'devicestatus', 'profile']) {
      await both('seed ' + coll, 1, 'POST', '/api/v1/' + coll, seed[coll], { candidateBody: seedControlled[coll], write: true });
    }
    for (const r of plan.phases.read) await both(r.id, r.version, 'GET', r.path);
    for (const w of plan.phases.write) await both(w.id, w.version, w.method, w.path, w.body, { write: true });
    // end state of each collection after the writes, through v1 and v3
    for (const coll of ['entries', 'treatments', 'devicestatus', 'profile']) {
      await both('state ' + coll + ' v1', 1, 'GET', '/api/v1/' + coll + '.json?count=1000&find[' + (coll === 'entries' ? 'date' : coll === 'profile' ? 'startDate' : 'created_at') + '][$gte]=' + (coll === 'entries' ? 0 : '1970-01-01'));
      await both('state ' + coll + ' v3', 3, 'GET', '/api/v3/' + coll + '?limit=1000&sort=' + (coll === 'entries' ? 'date' : coll === 'profile' ? 'startDate' : 'created_at'));
    }
    for (const d of plan.phases.delete) await both(d.id, d.version, 'DELETE', d.path);
    for (const coll of ['entries', 'treatments']) await both('state-after-delete ' + coll, 1, 'GET', '/api/v1/' + coll + '.json?count=1000&find[' + (coll === 'entries' ? 'date' : 'created_at') + '][$gte]=' + (coll === 'entries' ? 0 : '1970-01-01'));

    const diffs = results.filter(r => !r.same);
    const summary = { gate: 'http-differential', control: control || null, candidateMode, anchor, candidateTree: candTree, referenceTree: refTree,
      mongoVersion, postgresImage: candidateMode === 'multitenant' ? 'postgres@sha256:9e2cf628… (PG 16.15, fixture-owned)' : null, uses: corpus.uses.length, usesWithRequest: corpus.uses.length - plan.skipped.length,
      skippedUses: plan.skipped.length, requests: results.length, same: results.length - diffs.length, differ: diffs.length };
    fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify({ summary, skipped: plan.skipped, results }, null, 1));
    const byStatus = {}; for (const d of diffs) { const k = d.reference.status + '->' + d.candidate.status; byStatus[k] = (byStatus[k] || 0) + 1; }
    summary.differByStatusPair = byStatus;
    fs.writeFileSync(path.join(out, 'summary.json'), JSON.stringify(summary, null, 1));
    console.log(JSON.stringify(summary));
    for (const d of diffs.slice(0, 80)) console.log('DIFF', d.id, '| ref', d.reference.status, '| cand', d.candidate.status, '|', d.firstDiff);
    process.exitCode = diffs.length ? 1 : 0;
  } finally {
    if (worker) try { await lab.stop(worker); } catch {}
    for (const f of cleanup.reverse()) { try { await f(); } catch (e) { console.error('cleanup', String(e).slice(0, 200)); } }
  }
}
main().catch(e => { console.error('GATE_ERROR', e && e.stack || e); process.exit(2); });
