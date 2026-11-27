'use strict';
// Restore-time clock move for one fixture file: CSV rows in, the same rows out with every clinical time moved by a whole
// number of 5-minute cycles (shiftMs) and every server stamp by srvShiftMs.
//   node shift.cjs '<json: {columns, shiftMs, srvShiftMs, buildAnchorUnixMs}>'  < rows.csv > rows.csv
// Clinical times: every canonical ISO-8601 UTC text inside the build's window (any key), the numeric keys in NUMERIC
// inside the window, and the lean time columns. The build refuses any other in-window number (worker.cjs audit), so the
// set is complete for what the files hold. Device status `day` is recomputed from the moved created_at.
const { createInterface } = require('node:readline');
const dayOf = require('./day.cjs');

const DAY_MS = 86400000;
const ISO = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.([0-9]{1,3}))?Z$/;
const NUMERIC = new Set(['date', 'mills']);
const SERVER = new Set(['srvCreated', 'srvModified']);
const COLUMNS = { date: 'time', created_ms: 'time', srv_modified: 'server', srv_created: 'server', doc: 'json', extras: 'json', day: 'day' };
// The window the build audits against: the deepest history (400 days) to the furthest forward time it writes (90 days).
const window = anchor => [anchor - 401 * DAY_MS, anchor + 101 * DAY_MS];

function moveIso (text, ms, shift) {
  const out = new Date(ms + shift).toISOString();
  const fraction = ISO.exec(text)[1];
  return out.slice(0, 19) + (fraction ? '.' + out.slice(20, 20 + fraction.length) : '') + 'Z';
}

function mover ({ shiftMs, srvShiftMs, buildAnchorUnixMs }) {
  const [lo, hi] = window(buildAnchorUnixMs);
  const inside = ms => ms >= lo && ms <= hi;
  function walk (value, key) {
    if (Array.isArray(value)) {
      for (let i = 0; i < value.length; i++) value[i] = walk(value[i], null);
      return value;
    }
    if (value !== null && typeof value === 'object') {
      for (const k of Object.keys(value)) value[k] = walk(value[k], k);
      return value;
    }
    if (typeof value === 'number') {
      if (SERVER.has(key) && Number.isSafeInteger(value) && inside(value)) return value + srvShiftMs;
      if (NUMERIC.has(key) && Number.isSafeInteger(value) && inside(value)) return value + shiftMs;
      return value;
    }
    if (typeof value === 'string' && value.length >= 20 && value.length <= 24 && ISO.test(value)) {
      const ms = Date.parse(value);
      if (Number.isFinite(ms) && inside(ms)) return moveIso(value, ms, shiftMs);
    }
    return value;
  }
  return { walk, inside };
}

// One CSV record (PostgreSQL CSV: quoted fields double their quotes; an unquoted empty field is NULL).
function parse (line) {
  const fields = [];
  let i = 0;
  const n = line.length;
  while (i <= n) {
    if (line.charCodeAt(i) === 34) {
      let j = i + 1, text = '';
      for (;;) {
        const k = line.indexOf('"', j);
        if (k < 0) throw new Error('FIXTURE_FILES_CSV');
        if (line.charCodeAt(k + 1) === 34) { text += line.slice(j, k + 1); j = k + 2; continue; }
        text += line.slice(j, k);
        i = k + 2;
        break;
      }
      fields.push({ text, quoted: true });
    } else {
      let k = line.indexOf(',', i);
      if (k < 0) k = n;
      fields.push({ text: line.slice(i, k), quoted: false });
      i = k + 1;
    }
  }
  return fields;
}

const emit = field => field.quoted ? '"' + field.text.replaceAll('"', '""') + '"' : field.text;

function transformer (options) {
  const { walk, inside } = mover(options);
  const roles = options.columns.map(col => COLUMNS[col] || null);
  const docAt = options.columns.indexOf('doc');
  return function row (line) {
    const fields = parse(line);
    if (fields.length !== roles.length) throw new Error('FIXTURE_FILES_CSV_COLUMNS');
    let created;
    for (let i = 0; i < fields.length; i++) {
      const role = roles[i], field = fields[i];
      if (!role || role === 'day' || (!field.quoted && field.text === '')) continue;
      if (role === 'json') {
        const doc = walk(JSON.parse(field.text), null);
        if (i === docAt) created = doc.created_at;
        field.text = JSON.stringify(doc);
      } else {
        const value = Number(field.text);
        if (!Number.isSafeInteger(value) || !inside(value)) throw new Error('FIXTURE_FILES_TIME_COLUMN');
        field.text = String(value + (role === 'server' ? options.srvShiftMs : options.shiftMs));
      }
    }
    const day = roles.indexOf('day');
    if (day >= 0) fields[day] = { text: dayOf(created), quoted: true };
    return fields.map(emit).join(',') + '\n';
  };
}

async function main () {
  const options = JSON.parse(process.argv[2]);
  if (!Array.isArray(options.columns) || !Number.isSafeInteger(options.shiftMs) || options.shiftMs < 0 ||
      options.shiftMs % 300000 !== 0 || !Number.isSafeInteger(options.srvShiftMs) || options.srvShiftMs < options.shiftMs ||
      !Number.isSafeInteger(options.buildAnchorUnixMs)) throw new Error('FIXTURE_FILES_SHIFT_OPTIONS');
  const row = transformer(options);
  let pending = '', out = '';
  for await (const line of createInterface({ input: process.stdin, crlfDelay: Infinity })) {
    // A quoted field may hold a newline: keep reading until the record's quotes balance.
    pending = pending ? pending + '\n' + line : line;
    if ((pending.split('"').length - 1) % 2) continue;
    out += row(pending);
    pending = '';
    if (out.length > 1 << 20) {
      if (!process.stdout.write(out)) await new Promise(resolve => process.stdout.once('drain', resolve));
      out = '';
    }
  }
  if (pending) throw new Error('FIXTURE_FILES_CSV');
  process.stdout.write(out);
}

if (require.main === module) {
  main().catch(error => {
    console.error(JSON.stringify({ status: 'FAILED', code: /^FIXTURE_FILES_/.test(error.message) ? error.message : (error.code || error.name) }));
    process.exitCode = 1;
  });
}

module.exports = { transformer, mover, parse, window, NUMERIC, SERVER, ISO };
