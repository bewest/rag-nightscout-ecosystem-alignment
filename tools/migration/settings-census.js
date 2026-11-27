#!/usr/bin/env node
'use strict';

// Settings census for a fleet of single-site Nightscout environments (legacy move planning).
//
// Input: a Kubernetes List of ConfigMaps as JSON (for example the output of
// `kubectl get configmaps -n <namespace> -l <selector> -o json`), or a JSON array of
// { "name": "...", "env": { "KEY": "value" } } objects. Read from a file or stdin.
//
// Output:
//   aggregate (stdout, or --out FILE): counts only. No tenant names, no values except a
//     short allow-list of non-secret enumerations (ENABLE tokens, CONNECT_SOURCE, ALARM_TYPES,
//     AUTH_DEFAULT_ROLES, DISPLAY_UNITS). Safe to share as an aggregate.
//   signals (--signals FILE, optional): one JSON line per tenant with boolean and enumerated
//     signals used to filter a migration list. It names tenants, so it stays private and local.
//
// Never prints a secret value. Groups follow the legacy move settings map
// (local HANDOFF-lmove-settings-20261127.md, groups A-H).

const fs = require('node:fs');

const ENUM_KEYS = new Set(['CONNECT_SOURCE', 'ALARM_TYPES', 'AUTH_DEFAULT_ROLES', 'DISPLAY_UNITS']);
const THRESHOLDS = ['BG_HIGH', 'BG_TARGET_TOP', 'BG_TARGET_BOTTOM', 'BG_LOW'];
const GROUPS = [
  ['root-secret', k => k === 'API_SECRET' || k === 'API_SECRET_FILE'],
  ['delivery:pushover', k => k.startsWith('PUSHOVER_')],
  ['delivery:maker', k => k.startsWith('MAKER_')],
  ['delivery:webhook', k => k.startsWith('WEBHOOK_')],
  ['delivery:loop-apns', k => k.startsWith('LOOP_APNS_') || k === 'LOOP_DEVELOPER_TEAM_ID' || k === 'LOOP_PUSH_SERVER_ENVIRONMENT'],
  ['source:bridge', k => k.startsWith('BRIDGE_')],
  ['source:mmconnect', k => k.startsWith('MMCONNECT_')],
  ['source:connect', k => k.startsWith('CONNECT_')],
  ['access', k => k === 'AUTH_DEFAULT_ROLES' || k === 'TREATMENTS_AUTH'],
  ['features', k => k === 'ENABLE' || k === 'DISABLE' || k === 'ALARM_TYPES'],
  ['thresholds', k => THRESHOLDS.includes(k)],
  ['frames', k => /^FRAME_(URL|NAME)_\d+$/.test(k)]
];
const groupOf = key => (GROUPS.find(([, test]) => test(key)) || ['other'])[0];
const tokens = value => String(value || '').split(/[\s,]+/).map(t => t.trim().toLowerCase()).filter(Boolean);

function tenantsFrom (doc) {
  if (Array.isArray(doc)) return doc.map(t => ({ name: String(t.name), env: t.env || {} }));
  if (doc && Array.isArray(doc.items)) return doc.items.map(cm => ({ name: String(cm.metadata?.name), env: cm.data || {} }));
  throw new TypeError('expected a Kubernetes List of ConfigMaps or an array of {name, env}');
}

function signalsOf ({ name, env }) {
  const keys = Object.keys(env);
  const has = group => keys.some(k => groupOf(k) === group);
  const enable = tokens(env.ENABLE);
  const sources = new Set();
  if (has('source:bridge') || enable.includes('bridge')) sources.add('dexcom-share (bridge)');
  if (has('source:mmconnect') || enable.includes('mmconnect')) sources.add('carelink (mmconnect)');
  if (env.CONNECT_SOURCE || enable.includes('connect')) sources.add(String(env.CONNECT_SOURCE || 'connect (unspecified)').toLowerCase());
  return {
    tenant: name,
    delivery_pushover: has('delivery:pushover') || enable.includes('pushover'),
    delivery_maker: has('delivery:maker') || enable.includes('maker'),
    delivery_webhook: has('delivery:webhook'),
    delivery_loop_apns: has('delivery:loop-apns'),
    sources: [...sources].sort(),
    custom_thresholds: THRESHOLDS.some(k => k in env),
    anonymous: env.AUTH_DEFAULT_ROLES ? tokens(env.AUTH_DEFAULT_ROLES).sort().join(' ') : '(default readable)',
    enable_count: enable.length,
    other_keys: keys.filter(k => groupOf(k) === 'other').length
  };
}

function census (tenants) {
  const bump = (map, key, by = 1) => { map[key] = (map[key] || 0) + by; };
  const out = { tenants: tenants.length, by_group: {}, by_key: {}, enable_tokens: {}, enums: {}, signals: {}, sources: {} };
  const rows = [];
  for (const t of tenants) {
    const groups = new Set();
    for (const key of Object.keys(t.env)) {
      bump(out.by_key, key);
      groups.add(groupOf(key));
      if (ENUM_KEYS.has(key)) {
        out.enums[key] = out.enums[key] || {};
        bump(out.enums[key], tokens(t.env[key]).sort().join(' ') || '(empty)');
      }
    }
    for (const g of groups) bump(out.by_group, g);
    for (const tok of new Set(tokens(t.env.ENABLE))) bump(out.enable_tokens, tok);
    const s = signalsOf(t);
    rows.push(s);
    for (const [k, v] of Object.entries(s)) if (v === true) bump(out.signals, k);
    for (const src of s.sources) bump(out.sources, src);
    if (!s.sources.length) bump(out.sources, '(none: uploader writes directly)');
  }
  out.by_key = Object.fromEntries(Object.entries(out.by_key).sort((a, b) => b[1] - a[1]));
  return { aggregate: out, rows };
}

function main (argv) {
  const args = { in: null, out: null, signals: null };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--out') args.out = argv[++i];
    else if (argv[i] === '--signals') args.signals = argv[++i];
    else if (!args.in) args.in = argv[i];
    else throw new Error('usage: settings-census.js [input.json|-] [--out aggregate.json] [--signals signals.jsonl]');
  }
  const text = !args.in || args.in === '-' ? fs.readFileSync(0, 'utf8') : fs.readFileSync(args.in, 'utf8');
  const { aggregate, rows } = census(tenantsFrom(JSON.parse(text)));
  const json = JSON.stringify(aggregate, null, 2) + '\n';
  if (args.out) fs.writeFileSync(args.out, json); else process.stdout.write(json);
  if (args.signals) fs.writeFileSync(args.signals, rows.map(r => JSON.stringify(r)).join('\n') + '\n', { mode: 0o600 });
}

module.exports = { census, signalsOf, groupOf, tenantsFrom };
if (require.main === module) main(process.argv.slice(2));
