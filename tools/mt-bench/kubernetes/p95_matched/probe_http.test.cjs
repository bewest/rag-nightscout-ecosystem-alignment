'use strict';
// Offline: the probe against a local stand-in edge (synthetic rows), plus the digest rules.
const test = require('node:test'), assert = require('node:assert/strict');
const http = require('node:http'), fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { execFileSync, execFile } = require('node:child_process');
const { digests } = require('./probe_http.cjs');

test('digests ignore per-installation fields and keep content and order', () => {
  const a = [{ _id: 'x1', srvModified: 1, date: 2, sgv: 100 }, { _id: 'x2', srvModified: 2, date: 1, sgv: 90 }];
  const b = [{ _id: 'y1', srvModified: 9, date: 2, sgv: 100 }, { _id: 'y2', srvModified: 8, date: 1, sgv: 90 }];
  assert.deepEqual(digests(a, 'date'), digests(b, 'date'));
  assert.notEqual(digests(a, 'date').content, digests([a[0], { ...a[1], sgv: 91 }], 'date').content);
  assert.notEqual(digests(a, 'date').order, digests([a[1], a[0]], 'date').order);
  assert.equal(digests(a, 'date').content, digests([a[1], a[0]], 'date').content);
});

test('reads and write run end to end against a stand-in edge', async () => {
  const seen = [];
  const server = http.createServer((req, res) => {
    seen.push({ url: req.url, host: req.headers.host, auth: req.headers.authorization || null, method: req.method });
    if (req.method === 'POST') { let n = 0; req.on('data', c => { n += c.length; }); req.on('end', () => { res.writeHead(200); res.end(JSON.stringify(Array(288).fill({}))); }); return; }
    if (req.url.startsWith('/api/v3/')) {
      if (!req.headers.authorization) { res.writeHead(401); return res.end('{}'); }
      res.writeHead(200); return res.end(JSON.stringify({ status: 200, result: [{ srvModified: 5, _id: 'a', date: 1 }] }));
    }
    res.writeHead(200); res.end(JSON.stringify([{ _id: 'q', date: 1, created_at: '2026-01-01T00:00:00.000Z' }]));
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'p95-probe-'));
  try {
    const roster = [0, 1, 2, 3].map(i => ({ id: '00000000-0000-4000-8000-00000000000' + i, host: 't' + i + '.example', token: 'tok-' + i }));
    fs.writeFileSync(path.join(dir, 'roster.json'), JSON.stringify(roster));
    const env = { ...process.env, P95_EDGE: 'http://127.0.0.1:' + server.address().port };
    const run = args => new Promise((resolve, reject) => execFile(process.execPath, [path.join(__dirname, 'probe_http.cjs'), ...args], { env },
      (error, stdout, stderr) => error ? reject(new Error(stderr)) : resolve(stdout)));
    await run(['reads', path.join(dir, 'roster.json'), '1795651200000', '2', path.join(dir, 'out.json')]);
    const out = JSON.parse(fs.readFileSync(path.join(dir, 'out.json')));
    assert.equal(out.times.v1_entries_48h.length, 2);
    assert.equal(out.times.v1_entries_48h[0].length, 4);
    assert.deepEqual(Object.keys(out.statuses.v3_entries_history_p2), ['200']);
    assert.equal(Object.keys(out.content.v1_treatments_48h).length, 4);
    assert.ok(seen.some(s => s.url.startsWith('/api/v3/entries/history/5?')), 'page 2 continues from page 1 srvModified');
    assert.ok(seen.filter(s => s.url.startsWith('/api/v1/entries.json')).every(s => s.url.includes('find%5Bdate%5D%5B%24gte%5D=1795478400000')));
    const w = JSON.parse((await run(['write', path.join(dir, 'roster.json'), '1795651200000', '1', '0', 'resend'])).trim());
    assert.equal(w.status, 200);
    assert.equal(w.acknowledged, 288);
  } finally { server.close(); fs.rmSync(dir, { recursive: true, force: true }); }
});
