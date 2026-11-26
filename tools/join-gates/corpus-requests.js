'use strict';
// Turns conformance/client-corpus/corpus.json (corpus.yaml as JSON) into concrete HTTP requests.
// Every use whose endpoint names a METHOD and an /api/v1 or /api/v3 path gets one request per
// METHOD+path it names, with query and body built from the use's filter, sort, limit and
// write_fields. Values are synthetic and relative to one anchor so both servers see the same
// requests. Uses with no HTTP request shape (socket, internal, census-only) are listed as skipped.

const crypto = require('node:crypto');
const hex24 = s => crypto.createHash('sha1').update(String(s)).digest('hex').slice(0, 24);
const enc = encodeURIComponent;

function seedData (anchor) {
  const iso = ms => new Date(ms).toISOString();
  const types = ['Meal Bolus', 'Temp Basal', 'Site Change', 'Profile Switch', 'Exercise', 'Correction Bolus', 'Note'];
  const by = ['Trio', 'openaps://oref0', 'loop', 'xdrip'];
  const entries = [];
  for (let i = 0; i < 30; i++) {
    const date = anchor - i * 300000;
    entries.push({ type: 'sgv', sgv: 90 + (i * 7) % 80, date, dateString: iso(date), direction: 'Flat', device: 'xdrip' });
  }
  for (let i = 0; i < 3; i++) {
    const date = anchor - 150000 - i * 3600000;
    entries.push({ type: i ? 'mbg' : 'cal', mbg: 100 + i, slope: 1, intercept: 0, scale: 1, date, dateString: iso(date), device: 'xdrip' });
  }
  const treatments = [];
  for (let i = 0; i < 40; i++) {
    const at = anchor - i * 20 * 60000;
    const t = { _id: hex24('tr' + i), identifier: 'jg-tr-' + i, eventType: types[i % types.length], created_at: iso(at),
      enteredBy: by[i % by.length], notes: 'meal ' + i, utcOffset: 0 };
    if (i % 3 === 0) t.carbs = 10 + i;
    if (i % 2 === 0) t.insulin = 0.5 + i / 10;
    if (t.eventType === 'Temp Basal' || t.eventType === 'Exercise') t.duration = 30;
    if (i % 4 === 0) t.id = ('00000000-0000-4000-8000-' + String(i).padStart(12, '0')).toUpperCase();
    if (i % 5 === 0) t.uuid = '11111111-0000-4000-8000-' + String(i).padStart(12, '0');
    if (i % 6 === 0) t.glookoGuid = 'guid-' + i;
    if (i % 7 === 0) t.boluscalc = { foods: [{ _id: 'f1', name: 'toast' }] };
    treatments.push(t);
  }
  const devicestatus = [];
  for (let i = 0; i < 10; i++) {
    devicestatus.push({ device: 'loop://synthetic', created_at: iso(anchor - i * 300000),
      pump: { reservoir: 100 - i, battery: { percent: 80 } }, uploader: { battery: 90 - i },
      loop: { name: 'Loop', predicted: { startDate: iso(anchor), values: [100, 101, 102] } } });
  }
  const profile = [];
  for (let i = 0; i < 3; i++) {
    const at = anchor - (i + 1) * 86400000;
    profile.push({ defaultProfile: 'Default', startDate: iso(at), mills: at, units: 'mg/dl',
      created_at: iso(at), store: { Default: { dia: 4, timezone: 'UTC', units: 'mg/dl', carbratio: [{ time: '00:00', value: 10 }],
        sens: [{ time: '00:00', value: 50 }], basal: [{ time: '00:00', value: 0.5 + i }], target_low: [{ time: '00:00', value: 100 }],
        target_high: [{ time: '00:00', value: 110 }] } } });
  }
  return { entries, treatments, devicestatus, profile };
}

function timeValue (vt, ms) {
  vt = vt || '';
  if (/epoch/.test(vt)) return String(ms);
  const d = new Date(ms).toISOString();
  if (/no-zone/.test(vt)) return d.replace('Z', '').replace(/\.\d+$/, '');
  if (/offset/.test(vt)) return d.replace('Z', '+00:00');
  if (/iso8601-Z|iso8601-utc/.test(vt) && !/fractional/.test(vt)) return d.replace(/\.\d+Z$/, 'Z');
  return d;
}
const TIME_FIELDS = new Set(['date', 'dateString', 'created_at', 'startDate', 'mills', 'srvModified']);

function filterValue (f, anchor, own) {
  const { field, op, value_type: vt = '' } = f;
  const o = op.replace(/^eq.*/, 'eq');
  if (/\$exists/.test(o) || /^bool/.test(vt) || /boolean/.test(vt)) return { values: [/false/.test(vt) ? 'false' : 'true'] };
  if (field === 'date' && /\$in/.test(o)) return { values: [0, 1, 2].map(i => String(anchor - i * 300000)) };
  if (field === 'type' && /\$in/.test(o)) return { values: ['sgv', 'mbg'] };
  if (field === 'eventType' && /\$in/.test(o)) return { values: ['Meal Bolus', 'Temp Basal', 'Site Change', 'Exercise'] };
  if (field === 'glookoGuid') return { values: ['guid-0', 'guid-6', 'guid-12'] };
  if (field === 'identifier') return { values: ['jg-tr-1', 'jg-tr-2'] };
  if (field === '_id') return { values: [hex24('tr1'), hex24('tr2')] };
  if (/regex/.test(vt)) return { values: [field === 'enteredBy' ? '/openaps:\\/\\//' : '/meal/i'] };
  if (TIME_FIELDS.has(field)) {
    const ms = /\$(lt|lte)/.test(o) ? anchor : /\$eq|eq/.test(o) && own ? anchor - 20 * 60000 : anchor - 2 * 3600000;
    return { values: [timeValue(vt, ms)] };
  }
  if (field === 'type') return { values: [/\$ne/.test(o) ? 'cal' : 'sgv'] };
  if (field === 'eventType') {
    const t = /Profile Switch/.test(vt) ? 'Profile Switch' : /Exercise/.test(vt) ? 'Exercise' : /Temp/.test(vt) ? 'Temp Basal'
      : /Site Change/.test(vt) ? 'Site Change' : 'Meal Bolus';
    return { values: [t] };
  }
  if (field === 'enteredBy') return { values: [/\$ne/.test(o) ? 'loop' : 'Trio'] };
  if (field === 'id') return { values: ['00000000-0000-4000-8000-000000000004'.toUpperCase()] };
  if (field === 'uuid') return { values: ['11111111-0000-4000-8000-000000000005'] };
  if (field === 'notes') return { values: ['meal 1'] };
  if (field === 'profilePlugin') return { values: ['x'] };
  if (field === 'boluscalc.foods._id') return { values: ['f1'] };
  if (field === 'duration') return { values: ['30'] };
  return { values: ['x'] };
}

function buildQuery (use, version, anchor, own) {
  const parts = [];
  for (const f of use.filter || []) {
    const ops = f.op.split('/').map(s => (s.startsWith('$') ? s : '$' + s));
    const bare = /^eq/.test(f.op);
    for (const opx of bare ? [null] : ops) {
      const { values } = filterValue({ ...f, op: opx || 'eq' }, anchor, own);
      if (version === 1) {
        if (!opx) parts.push('find[' + f.field + ']=' + enc(values[0]));
        else if (opx === '$in') values.forEach(v => parts.push('find[' + f.field + '][$in][]=' + enc(v)));
        else parts.push('find[' + f.field + '][' + opx + ']=' + enc(values[0]));
      } else if (!opx) parts.push(f.field + '=' + enc(values[0]));
      else if (opx === '$in') parts.push(f.field + '$in=' + values.map(enc).join('%7C'));
      else parts.push(f.field + '$' + opx.slice(1) + '=' + enc(values[0]));
    }
  }
  for (const s of use.sort || []) {
    const desc = /desc|-1/.test(s.dir);
    parts.push(version === 1 ? 'sort[' + s.field + ']=' + (desc ? '-1' : '1') : 'sort' + (desc ? '$desc' : '') + '=' + s.field);
  }
  const lim = use.limit && /^\s*(\d+)/.exec(String(use.limit.value));
  if (lim) parts.push((version === 1 ? 'count=' : 'limit=') + Math.min(Number(lim[1]), 1000));
  return parts.join('&');
}

function typeValue (field, text, anchor, n, useId) {
  const t = String(text || '');
  if (/^integer-ms|^number-ms|^epoch/.test(t) || (/^integer-ms/.test(t))) return anchor + 60000 * n;
  if (/timestamp-iso|iso8601/.test(t)) return new Date(anchor + 60000 * n).toISOString();
  if (/numeric text/.test(t)) return String(anchor - 86400000 * 5 - n);
  if (/^uuid-string/.test(t)) return ('00000000-0000-4000-9000-' + String(n).padStart(12, '0')).toUpperCase();
  if (/hex24/.test(t)) return hex24(useId + n);
  if (/24 random alphanumeric/.test(t)) return hex24(useId + n).replace(/[a-f]/g, c => c.toUpperCase());
  if (/^boolean/.test(t)) return true;
  if (/^integer/.test(t)) return 5 + n;
  if (/^number/.test(t)) return 1.5 + n;
  if (/^object/.test(t)) return field === 'store' ? seedData(anchor).profile[0].store : { synthetic: true, n };
  if (/^string/.test(t)) {
    return { eventType: 'Meal Bolus', type: 'sgv', device: 'synthetic://' + useId, direction: 'Flat', units: 'mg/dl', enteredBy: 'jg',
      defaultProfile: 'Default', notes: 'note ' + n, glucose: '110', app: 'jg', identifier: 'jg-' + useId + '-' + n, glookoGuid: 'g' + n }[field] || 'v' + n;
  }
  return 'v' + n;
}

function writeBody (use, anchor, n) {
  const doc = {};
  for (const [field, text] of Object.entries(use.write_fields || {})) {
    if (/^\(/.test(field)) continue;
    for (const f of field.split('/')) doc[f] = typeValue(f, text, anchor, n, use.id);
  }
  const at = anchor + 60000 * n, iso = new Date(at).toISOString();
  const defaults = {
    entries: { type: 'sgv', sgv: 100 + n, date: at, dateString: iso },
    treatments: { eventType: 'Meal Bolus', created_at: iso },
    devicestatus: { device: 'synthetic://' + use.id, created_at: iso },
    profile: { defaultProfile: 'Default', startDate: iso, store: seedData(anchor).profile[0].store, mills: at }
  }[use.collection] || {};
  for (const [k, v] of Object.entries(defaults)) if (doc[k] === undefined) doc[k] = v;
  return doc;
}

function expandPath (p, anchor, startMs) {
  const brace = /\{([^}]*,[^}]*)\}/.exec(p);
  if (brace) return brace[1].split(',').flatMap(x => expandPath(p.replace(brace[0], x), anchor, startMs));
  return [p.replace(/\{srvModified\}|\{from\}/g, String(startMs)).replace(/\{_id\}/g, hex24('tr39'))
    .replace(/\{identifier\}/g, 'jg-tr-38').replace(/\{entity\}/g, 'treatments')];
}

function tokens (endpoint) {
  const out = [];
  const re = /\b((?:GET|POST|PUT|PATCH|DELETE)(?:\/(?:GET|POST|PUT|PATCH|DELETE))*)\s+(\/api\/v[13]\/(?:\{[^}]*\}|[^\s,;(){])*)/g;
  let m;
  while ((m = re.exec(endpoint))) for (const method of m[1].split('/')) out.push({ method, path: m[2] });
  const fb = /fallback\s+(\/api\/v1\/[^\s,;()]*)/.exec(endpoint);
  if (fb) out.push({ method: 'GET', path: fb[1] });
  return out;
}

function build (corpus, anchor) {
  const startMs = anchor - 86400000;
  const phases = { read: [], write: [], delete: [] }, skipped = [];
  let n = 0;
  for (const use of corpus.uses) {
    const toks = tokens(use.endpoint || '').filter(t => /^\/api\/v[13]\//.test(t.path));
    if (!toks.length) { skipped.push({ use: use.id, transport: use.transport, reason: use.endpoint ? 'no METHOD /api path in endpoint' : 'no endpoint (census-only)' }); continue; }
    for (const tok of toks) for (const raw of expandPath(tok.path, anchor, startMs)) {
      const version = /\/api\/v3\//.test(raw) ? 3 : 1;
      const [pathOnly] = raw.split('?');
      const path = pathOnly.replace(/\/+$/, '');
      n++;
      const id = use.id + '#' + n + ' ' + tok.method + ' ' + path;
      if (tok.method === 'GET') {
        const q = buildQuery(use, version, anchor, false);
        phases.read.push({ use: use.id, id, method: 'GET', version, path: path + (q ? '?' + q : '') });
      } else if (tok.method === 'DELETE') {
        const hasId = /\/(treatments|entries)\/[^/?]+$/.test(path) && !/\.json$/.test(path);
        const q = hasId ? '' : buildQuery({ ...use, limit: null, sort: null }, version, anchor, true);
        phases.delete.push({ use: use.id, id, method: 'DELETE', version, path: path + (q ? '?' + q : '') });
      } else {
        const coll = (/\/api\/v[13]\/(entries|treatments|devicestatus|profile|food|activity|settings)/.exec(path) || [])[1] || use.collection;
        const doc = writeBody({ ...use, collection: coll }, anchor, n);
        let body = version === 1 && tok.method === 'POST' ? [doc, writeBody({ ...use, collection: coll }, anchor, n + 500)] : doc;
        if (tok.method === 'PUT' && version === 1 && coll === 'treatments' && !doc._id) doc._id = hex24('put' + use.id);
        phases.write.push({ use: use.id, id, method: tok.method, version, path, body, collection: coll });
      }
    }
  }
  return { phases, skipped, seed: seedData(anchor), requests: n };
}
module.exports = { build, seedData, hex24 };
