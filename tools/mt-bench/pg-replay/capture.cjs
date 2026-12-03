'use strict';
// Lab-only preload (NODE_OPTIONS=--require /lab/capture.cjs): records every statement a serving process sends through
// node-postgres, with its parameters, timing, backend, login and the first result row, as JSON lines under
// PGREPLAY_CAPTURE_DIR. The replay builder (templates.py) turns these into transaction templates, so the driver replays
// the statements the core's own builders emit (exact text, parameters, transaction shape), not normalized or cut text.
// Synthetic tenants only. It changes no query, result or error.
const fs = require('node:fs');
const path = require('node:path');

const dir = process.env.PGREPLAY_CAPTURE_DIR;
const role = process.env.PGREPLAY_CAPTURE_ROLE || 'unknown';
const VALUE_MAX = Number(process.env.PGREPLAY_VALUE_MAX || 1048576);
const CELL_MAX = 512;

function resolvePg () {
  for (const base of [process.cwd(), '/opt/app', __dirname]) {
    try { return require.resolve('pg/lib/client.js', { paths: [base] }); } catch { /* next */ }
  }
  return null;
}

if (dir) {
  const file = path.join(dir, 'capture-' + role + '-' + process.pid + '-' + Date.now() + '.jsonl');
  const fd = fs.openSync(file, 'a', 0o600);
  let buffer = [];
  const flush = () => { if (buffer.length) { fs.writeSync(fd, buffer.join('')); buffer = []; } };
  setInterval(flush, 200).unref();
  process.on('exit', flush);
  const epochUs = () => Number(process.hrtime.bigint() / 1000n) + offsetUs;
  const offsetUs = Date.now() * 1000 - Number(process.hrtime.bigint() / 1000n);

  const value = v => {
    if (v === null || v === undefined) return null;
    if (Buffer.isBuffer(v)) return { buffer: v.length };
    if (v instanceof Date) return { date: v.toISOString() };
    if (typeof v === 'bigint') return { bigint: v.toString() };
    if (typeof v === 'object') {
      const text = JSON.stringify(v);
      return { json: text.length > VALUE_MAX ? text.slice(0, VALUE_MAX) : text, length: text.length, array: Array.isArray(v) };
    }
    if (typeof v === 'string' && v.length > VALUE_MAX) return { text: v.slice(0, VALUE_MAX), length: v.length };
    return v;
  };
  const cell = v => {
    if (v === null || v === undefined) return null;
    if (typeof v === 'object' && !(v instanceof Date)) return { object: true };
    const s = v instanceof Date ? v.toISOString() : String(v);
    return s.length > CELL_MAX ? { long: s.length } : s;
  };
  const firstRow = result => {
    const row = result && Array.isArray(result.rows) ? result.rows[0] : null;
    if (!row || typeof row !== 'object') return null;
    const out = {};
    for (const [k, v] of Object.entries(row)) out[k] = cell(v);
    return out;
  };

  const clientPath = resolvePg();
  if (clientPath) {
    const Client = require(clientPath);
    const original = Client.prototype.query;
    let clients = 0;
    Client.prototype.query = function capturedQuery (config, values, callback) {
      const text = typeof config === 'string' ? config : (config && typeof config.text === 'string' ? config.text : null);
      if (text === null || (config && typeof config.submit === 'function')) return original.apply(this, arguments);
      const params = typeof config === 'string' ? (Array.isArray(values) ? values : undefined)
        : (Array.isArray(config.values) ? config.values : (Array.isArray(values) ? values : undefined));
      if (!this.__pgreplayId) this.__pgreplayId = ++clients;
      const record = { t0: epochUs(), role, proc: process.pid, client: this.__pgreplayId, be: this.processID || null,
        user: (this.connectionParameters && this.connectionParameters.user) || this.user || null,
        text, params: params ? params.map(value) : [] };
      const done = (error, result) => {
        record.t1 = epochUs();
        if (error) record.error = error.code || String(error.message || error).slice(0, 120);
        else { record.rows = result && typeof result.rowCount === 'number' ? result.rowCount : null; record.cmd = result && result.command; record.first = firstRow(result); }
        buffer.push(JSON.stringify(record) + '\n');
        if (buffer.length > 500) flush();
      };
      const cb = typeof values === 'function' ? values : (typeof callback === 'function' ? callback : (config && typeof config.callback === 'function' ? config.callback : null));
      if (cb) {
        const wrapped = function (error, result) { done(error, result); return cb.apply(this, arguments); };
        if (typeof values === 'function') return original.call(this, config, wrapped);
        if (typeof callback === 'function') return original.call(this, config, values, wrapped);
        config.callback = wrapped;
        return original.call(this, config, values);
      }
      const returned = original.apply(this, arguments);
      if (returned && typeof returned.then === 'function') {
        returned.then(result => done(null, result), error => done(error));
      }
      return returned;
    };
  }
}
