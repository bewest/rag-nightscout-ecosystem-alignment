'use strict';
/*
 * _modules.js — one node_modules per cgm-remote-monitor lockfile, shared by
 * every gate that loads a ref's lib/ from a git archive.
 *
 * A gate that borrows the product checkout's node_modules measures against
 * whatever was last installed there, and one that borrows another lane's
 * worktree breaks when that lane cleans up. Instead each ref's modules come
 * from a cache entry keyed on the ref's package-lock.json and the Node major
 * version, the way CI caches are keyed on the lockfile:
 *
 *   $GATE_MODULES_ROOT/<lock sha256 12>-node<major>/node_modules
 *
 * Gates only read the cache. A missing entry is reported with the command that
 * fills it, and the gate stops as CONTROL-INVALID: nothing was measured.
 *
 *   node tools/queue/gates/_modules.js fill <ref>...   install entries (npm ci --ignore-scripts)
 *   node tools/queue/gates/_modules.js path <ref>      print the entry's node_modules
 *   node tools/queue/gates/_modules.js list            entries with size and last fill
 *   make gate-modules REFS="official/dev v15.0.9"
 *
 * --ignore-scripts skips the client bundle build: gates that need the browser
 * bundle built from their own source tree keep using their own worktree.
 */
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { CRM } = require('./_gate');

const ROOT = process.env.GATE_MODULES_ROOT || '/mnt/data/nightscout-workspace/cache/node_modules';
const NODE_MAJOR = process.versions.node.split('.')[0];

function lockOf (ref) {
  try {
    return execFileSync('git', ['-C', CRM, 'show', ref + ':package-lock.json'],
      { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'ignore'] });
  } catch (e) {
    throw new Error(ref + ' has no package-lock.json in ' + CRM);
  }
}

function keyOf (ref) {
  return crypto.createHash('sha256').update(lockOf(ref)).digest('hex').slice(0, 12) + '-node' + NODE_MAJOR;
}

/* The ref's node_modules; throws when the entry has not been filled. */
function modulesFor (ref) {
  const entry = path.join(ROOT, keyOf(ref));
  if (!fs.existsSync(path.join(entry, '.complete'))) {
    throw new Error('no gate modules for ' + ref + ' (' + entry + '); run: make gate-modules REFS="' + ref + '"');
  }
  return path.join(entry, 'node_modules');
}

function fill (ref) {
  const key = keyOf(ref);
  const entry = path.join(ROOT, key);
  if (fs.existsSync(path.join(entry, '.complete'))) {
    console.log('ok    ' + ref + ' -> ' + entry + ' (cached)');
    return;
  }
  fs.mkdirSync(ROOT, { recursive: true });
  const tmp = entry + '.tmp-' + process.pid;
  fs.rmSync(tmp, { recursive: true, force: true });
  fs.mkdirSync(tmp);
  try {
    fs.writeFileSync(path.join(tmp, 'package-lock.json'), lockOf(ref));
    fs.writeFileSync(path.join(tmp, 'package.json'),
      execFileSync('git', ['-C', CRM, 'show', ref + ':package.json'], { encoding: 'utf8' }));
    execFileSync('npm', ['ci', '--ignore-scripts', '--prefer-offline', '--no-audit', '--no-fund'],
      { cwd: tmp, stdio: 'inherit' });
    const rev = execFileSync('git', ['-C', CRM, 'rev-parse', ref + '^{commit}'], { encoding: 'utf8' }).trim();
    fs.writeFileSync(path.join(tmp, '.complete'), JSON.stringify({ ref, rev, node: process.versions.node,
      filled: new Date().toISOString() }) + '\n');
    fs.rmSync(entry, { recursive: true, force: true });
    fs.renameSync(tmp, entry);
    console.log('ok    ' + ref + ' -> ' + entry);
  } catch (e) {
    fs.rmSync(tmp, { recursive: true, force: true });
    throw e;
  }
}

function list () {
  if (!fs.existsSync(ROOT)) return console.log('(empty) ' + ROOT);
  for (const name of fs.readdirSync(ROOT).sort()) {
    const stamp = path.join(ROOT, name, '.complete');
    const meta = fs.existsSync(stamp) ? JSON.parse(fs.readFileSync(stamp, 'utf8')) : null;
    const size = execFileSync('du', ['-sh', path.join(ROOT, name)], { encoding: 'utf8' }).split('\t')[0];
    console.log([name, size, meta ? meta.ref + '@' + meta.rev.slice(0, 9) + ' ' + meta.filled : 'INCOMPLETE'].join('\t'));
  }
}

module.exports = { ROOT, keyOf, modulesFor };

if (require.main === module) {
  const [cmd, ...refs] = process.argv.slice(2);
  try {
    if (cmd === 'fill' && refs.length) refs.forEach(fill);
    else if (cmd === 'path' && refs.length === 1) console.log(modulesFor(refs[0]));
    else if (cmd === 'list') list();
    else { console.error('usage: _modules.js fill <ref>... | path <ref> | list'); process.exitCode = 2; }
  } catch (e) {
    console.error('CONTROL-INVALID: ' + e.message);
    process.exitCode = 2;
  }
}
