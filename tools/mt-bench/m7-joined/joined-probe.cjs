#!/usr/bin/env node
'use strict';
// Capacity-campaign socket and latency probe (Node; socket.io-client from a core checkout via NODE_PATH).
// Synthetic data only. Built from tools/mt-bench/realtime-perf/measure.js and perf-db's eval-gap.js.
//
// 1. Exchanges each tenant's data token for a JWT and opens PER stock-browser sockets per tenant
//    (polling, `authorize` with the JWT, no reconnect after a server-initiated disconnect),
//    staggered OPEN ms apart; waits for every socket's first frame (prime), then touches --signal.
//    JWT renewal: realtime stops a socket's frames at its JWT's exp (8 h). The probe renews each
//    tenant's JWT when it is due by the stock web client's rule (lib/client/index.js refreshAuthIfNeeded: exp - 15 min,
//    skew-corrected; here min(15 min, lifetime / 4)) and re-sends `authorize` with it on each connected socket of
//    the tenant (the message lib/client/hashauth.js updateSocketAuth sends; the stock client renews its JWT but sends
//    no new `authorize` until it reconnects); a reconnect authorizes with the current JWT.
//    Counted in out.jwtRenewal {renewed, failed, reauthorized}.
// 2. Window (until <signal dir>/.restart exists): one probe sgv every PROBE ms, round robin over the
//    tenants (device <runid>-probe, counted by the stored-count oracle). For each probe write:
//      write->frame: POST sent to a dataUpdate frame carrying that sgv, per socket of the tenant;
//      write->evaluation: POST sent to the first 1 s poll (superuser psql in the postgres container)
//        where the evaluator's checkpoint for the tenant has reached the write clock's stamp read
//        after the POST was acknowledged. Resolution about 1 s.
// 3. Full restart: `docker compose restart api realtime evaluator tenant-admin` (timed), then
//      per role time to healthy; first served request for three tenants (250 ms);
//      evaluation gap (eval-gap.js definition): per tenant, the first evaluator window operation
//        by a post-restart evaluator backend that appears after the evaluator is healthy;
//      stock socket recovery: sockets connected again with a frame after the restart, within STOCK_MS;
//        then every dark socket reconnects at once (retry flood) until all recover or RECOVERY_MS.
//
//   probe.js --base URL --tenants FILE --compose SPEC --runid ID --per 2 --open 5 --window S
//            --probeEvery 3000 --restart 1 --evalTimeout 900 --out FILE --signal FILE
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const { execFile } = require('node:child_process');
const { io } = require(process.env.M7_GENERATOR_ROOT?path.join(process.env.M7_GENERATOR_ROOT,'node_modules/socket.io-client'):'socket.io-client');

const args = Object.fromEntries(process.argv.slice(2).reduce((a, v, i, all) => (i % 2 ? a : [...a, [v.replace(/^--/, ''), all[i + 1]]]), []));
const witnessSql = args.witnessSql ?? 'on';
if (!['off', 'on'].includes(witnessSql) || (witnessSql === 'off' && args.restart !== '0'))
  throw Error('M7_PROBE_WITNESS_SQL_MODE');
const base = new URL(args.base);
const tenants = JSON.parse(fs.readFileSync(args.tenants, 'utf8'));
const PER = Number(args.per ?? 2), OPEN = Number(args.open ?? 5), PROBE = Number(args.probeEvery ?? 3000);
// Optional viewerSetup.mix: per-tenant socket counts by hashed rank (mirrors viewer_plan.mix_counts; test_viewer_mix.py pins agreement).
function mixCounts(mix,n){const rank=[...Array(n).keys()].map(i=>[require('node:crypto').createHash('sha256').update(`${mix.seed}:${i}:viewers`).digest('hex'),i]).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0).map(r=>r[1]);const out=Array(n).fill(0);let start=0,done=0;mix.shares.forEach(([sockets,percent],k)=>{done+=percent;const end=k===mix.shares.length-1?n:Math.floor((n*done+50)/100);for(const i of rank.slice(start,end))out[i]=sockets;start=end;});return out;}
const MIX=(args.viewerSetup?JSON.parse(args.viewerSetup):{}).mix;
if(!tenants.length||new Set(tenants.map(t=>t.id)).size!==tenants.length)throw Error('M7_VIEWER_TOTAL_RANGE');
const mixed=MIX===undefined?null:mixCounts(MIX,tenants.length);
const TOTAL=mixed?mixed.reduce((a,b)=>a+b,0):Number(args.clients??tenants.length*PER);if(!Number.isSafeInteger(TOTAL)||TOTAL<0||TOTAL>0xffffffff)throw Error('M7_VIEWER_TOTAL_RANGE');const viewers=mixed||tenants.map((_,i)=>Math.floor(TOTAL/tenants.length)+(i<TOTAL%tenants.length?1:0));
// Probe tenants (probe-cover.cjs): with the harness's viewer owners (K and each tenant's slice), every realtime slice that
// owns a followed tenant is in the rotation by construction, refused before any socket opens when a slice owns none.
// Without owners: --probeTenants N rotates over the first N followed tenants; default the whole roster.
// Each probed tenant gets one reading every (rotation) x probeEvery ms (a CGM-like cadence) and every mark has a follower.
const probed = args.viewerOwners
  ? require('./probe-cover.cjs').select({tenants, viewers, owners: JSON.parse(fs.readFileSync(args.viewerOwners, 'utf8')), probeTenants: args.probeTenants})
  : args.probeTenants === undefined ? tenants.map((_, i) => i)
  : tenants.map((_, i) => i).filter(i => viewers[i] > 0).slice(0, Number(args.probeTenants));
if (!probed.length || args.probeTenants !== undefined && !(Number(args.probeTenants) >= 1)) throw Error('M7_PROBE_TENANTS');
const EVAL_TIMEOUT = Number(args.evalTimeout ?? 900) * 1000;
// Decision drain-ends-on-condition: the viewer drain ends this long after the last accepted probe write.
const DRAIN_AFTER_ACCEPT = args.drainAfterAcceptMs === undefined ? null : Number(args.drainAfterAcceptMs);
if (DRAIN_AFTER_ACCEPT !== null && !(Number.isSafeInteger(DRAIN_AFTER_ACCEPT) && DRAIN_AFTER_ACCEPT > 0)) throw Error('M7_PROBE_DRAIN_DEADLINE');
const STOCK = Number(process.env.STOCK_MS || 300000), RECOVERY = Number(process.env.RECOVERY_MS || 120000);
const completionSource=process.env.M7_COMPLETION_SOURCE?JSON.parse(process.env.M7_COMPLETION_SOURCE):null;
const completionOracle=completionSource?require('./completed-oracle.cjs'):null;const lag=require('./durable-lag.cjs');const timing=completionSource?require('./clinical-timing.cjs'):null;const oracleCost={queries:0,bytes:0,elapsedMs:0,missing:0,durablePendingPeak:0};
const signalDir = path.dirname(args.signal);
const discovery=process.env.M7_RUN_PURPOSE==='discovery';
const budget=discovery&&process.env.M7_PROBE_LEDGER!==undefined?JSON.parse(process.env.M7_PROBE_LEDGER):undefined;
const writeEvidence=(name,value)=>{
  const file=path.join(signalDir,name),data=JSON.stringify(value)+'\n';
  if(budget){
    if(Buffer.byteLength(data)>budget.maxBytes)throw Error('M7_PROBE_LEDGER_BYTE_BUDGET');
    fs.writeFileSync(file+'.new',data,{mode:0o600});fs.renameSync(file+'.new',file);
  }else fs.writeFileSync(file,data);
};
let retainedOut;
const hardProgress=value=>value?.verdict==='FAIL'&&!['M7_EVALUATOR_PROGRESS_ERROR','M7_EVALUATOR_PROGRESS_HIDDEN_FAILURE'].includes(value.code);
const typedCode=e=>/^M7_[A-Z_]+$/.test(e?.message||'')?e.message:'M7_PROBE_OBSERVATION_UNAVAILABLE';
const savePartial=()=>{if(discovery&&retainedOut)fs.writeFileSync(args.out,JSON.stringify(retainedOut)+'\n');};
const transport = require('./probe-transport.cjs')({args,fs,path,signalDir,execFile,process,discovery,completionSource});
const {psqlAsync,composeArgs} = transport;
const sleep = ms => new Promise(r => setTimeout(r, ms));
// M3 (offline latency oracle, opt-in --frameLedger FILE): one JSON line per received
// dataUpdate with the receipt time and the exact keys of this run's writes it
// carries. tools/mt-bench/m7-joined/latency_oracle.py joins it to the driver's
// m7-input-accepted lines after the run. No database is read.
// Synchronous appends: the probe ends with process.exit, which would drop a stream's buffer.
const frameLedgerFd = args.frameLedger ? fs.openSync(args.frameLedger, 'wx', 0o600) : null;
const frameLedger = frameLedgerFd === null ? null : { write: line => fs.writeSync(frameLedgerFd, line) };
let viewerDrainEnd = Infinity;
function writeKeys(rows, marker, dateField) {
  const keys = new Set();
  for (const row of Array.isArray(rows) ? rows : []) {
    if (row?.[marker] !== args.runid || row.action === 'remove') continue;
    const raw = row[dateField];
    const key = Number.isSafeInteger(raw) ? raw : typeof raw === 'string' ? Date.parse(raw) : row.mills;
    if (Number.isSafeInteger(key)) keys.add(key);
  }
  return [...keys];
}
const lookup = (hostname, options, cb) => (options && options.all) ? cb(null, [{ address: base.hostname, family: 4 }]) : cb(null, base.hostname, 4);
const agent = new http.Agent({ keepAlive: true, lookup, maxSockets: Infinity });
const plainAgent = new http.Agent({ keepAlive: false });
const pct = (arr, p) => { if (!arr.length) return null; const s = [...arr].sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.ceil(p / 100 * s.length) - 1)]; };
const stats = arr => ({ n: arr.length, p50: pct(arr, 50), p95: pct(arr, 95), p99: pct(arr, 99), max: arr.length ? Math.max(...arr) : null });
const log = (k, v) => console.log(new Date().toISOString() + ' ' + k + ' ' + JSON.stringify(v));

function request (method, t, p, body, timeout = 30000) {
  return new Promise(resolve => {
    const data = body ? JSON.stringify(body) : null;
    const requestStart=performance.now(); const req = http.request({ host: base.hostname, port: base.port, method, path: p, agent,
      headers: { host: t.host, accept: 'application/json', ...(data ? { 'content-type': 'application/json', 'content-length': Buffer.byteLength(data) } : {}) }, timeout },
    res => { const responseMono=performance.now(),responseAt=Date.now(); let b = ''; res.on('data', d => { b += d; }); res.on('end', () => resolve({ status: res.statusCode, body: b, responseMono, responseAt, requestStart })); });
    req.on('error', () => resolve({ status: 0 })); req.on('timeout', () => { req.destroy(); resolve({ status: 0 }); });
    req.end(data || undefined);
  });
}
// JWT renewal (header). heldJwt: tenant index -> { jwt, renewAt, retryAt }.
const heldJwt = new Map(), jwtRenewal = { renewed: 0, failed: 0, reauthorized: 0 };
function jwtRenewAt (jwt, receivedAt) {
  let c = null;
  try { c = JSON.parse(Buffer.from(String(jwt).split('.')[1], 'base64url').toString('utf8')); } catch { c = null; }
  if (!c || !Number.isSafeInteger(c.exp)) return Infinity;
  const life = Number.isSafeInteger(c.iat) ? c.exp - c.iat : 28800;
  const skew = Number.isSafeInteger(c.iat) ? c.iat * 1000 - receivedAt : 0;
  return c.exp * 1000 - skew - Math.min(900, life / 4) * 1000;
}
async function credential (index) {
  const jwt = await exchange(tenants[index]);
  heldJwt.set(index, { jwt, renewAt: jwtRenewAt(jwt, Date.now()), retryAt: 0 });
  armRenewal();
  return jwt;
}
const jwtOf = (index, fallback) => heldJwt.get(index)?.jwt ?? fallback;
let jwtRenewing = false;
async function renewDue () {
  if (jwtRenewing) return;
  jwtRenewing = true;
  try {
    for (const [index, held] of heldJwt) {
      const now = Date.now();
      if (now < held.renewAt || now < held.retryAt) continue;
      let jwt;
      try { jwt = await credential(index); jwtRenewal.renewed++; }
      catch { held.retryAt = Date.now() + 30000; jwtRenewal.failed++; continue; }
      for (const s of sockets) if (s.index === index && s.connected) {
        s.socket.emit('authorize', { client: 'web', token: jwt, history: 1, status: true }, () => {});
        jwtRenewal.reauthorized++;
      }
    }
  } finally { jwtRenewing = false; }
}
// One timer, at the earliest due renewal (none while no held token is a JWT), re-armed after each pass.
let renewTimer = null;
function armRenewal () {
  if (renewTimer !== null) return;
  let due = Infinity;
  for (const held of heldJwt.values()) due = Math.min(due, Math.max(held.renewAt, held.retryAt));
  if (!Number.isFinite(due)) return;
  renewTimer = setTimeout(() => { renewTimer = null; renewDue().catch(() => {}).finally(armRenewal); }, Math.max(1000, due - Date.now()));
  renewTimer?.unref?.();
}

async function exchange (t) {
  for (let k = 0; k < 5; k++) {
    const r = await request('GET', t, '/api/v2/authorization/request/' + encodeURIComponent(t.token), null, 60000);
    if (r.status === 200) return JSON.parse(r.body).token;
    await sleep(1000 * (k + 1));
  }
  throw new Error('exchange refused');
}

// Inlined into the generated local and Kubernetes probes. The same stock
// Socket.IO callbacks and authorization exchange remain responsible for frames.
async function primeViewers(out, selection) {
  const { inFlight, stallSeconds, transport, scenario } = selection;
  if (!(Number.isSafeInteger(inFlight) && inFlight > 0 &&
        Number.isSafeInteger(stallSeconds) && stallSeconds > 0 &&
        ['websocket-first', 'polling'].includes(transport) &&
        ['ordinary', 'simultaneous-reconnect'].includes(scenario)))
    throw Error('M7_VIEWER_SETUP_CONFIGURATION');
  delete out.args.open;  // Only the legacy actor uses the --open millisecond interval.
  const start = performance.now();
  let lastProgress = start, stopped = false, timer;
  const progress = out.viewerSetup = {
    ...selection, requested: TOTAL, exchanged: 0, opened: 0, inFlightPeak: 0,
    initial: { connected: 0, firstFrames: 0, transports: {}, handshakeErrors: 0, retriedSockets: 0 },
    reconnect: null, elapsedMs: 0, status: 'RUNNING'
  };
  // One row per tenant binds viewer offsets to the original roster, including unopened sockets.
  // Only synthetic IDs and elapsed receive times leave the private roster.
  const owners = args.viewerOwners ? JSON.parse(fs.readFileSync(args.viewerOwners, 'utf8')) : null;
  let firstSocket = 0;
  const planned = discovery ? tenants.map((tenant, index) => {
    const count = viewers[index];
    const owner = owners ? owners.byTenant[tenant.id] : null;
    if (owners && (!Number.isInteger(owner) || owner < 0 || owner >= owners.members))
      throw Error('M7_VIEWER_OWNER_BINDING');
    const row = {tenant: tenant.id, owner, firstSocket, initialFirstFrameMs: Array(count).fill(null)};
    firstSocket += count;
    return row;
  }) : null;
  if (planned) progress.firstFrameEvidence = 'viewer-prime.json';
  let epoch = progress.initial;
  const stallMs = stallSeconds * 1000;
  function check() {
    if (stopped || performance.now() - lastProgress >= stallMs)
      throw Error('M7_VIEWER_SETUP_STALLED');
  }
  function advanced() {
    const now = performance.now();
    if (stopped || now - lastProgress >= stallMs) return false;
    lastProgress = now;
    return true;
  }
  // A refused handshake (SOCKET_ADMISSION_UNAVAILABLE and other allowRequest refusals) reaches the stock
  // client as connect_error; the client retries with its own backoff. Each is counted, never a stop.
  function observe(slot, counters, tenant, socket, settled) {
    let connected = false, received = false, errors = 0;
    const refused = () => { if (!connected) { errors++; counters.handshakeErrors++; if (errors === 1) counters.retriedSockets++; } };
    slot.on('connect_error', refused);
    slot.once('connect', () => {
      slot.off('connect_error', refused);
      if (!advanced()) return;
      connected = true;
      counters.connected++;
    });
    slot.on('dataUpdate', function firstFrame() {
      if (received || !connected || !slot.connected || !advanced()) return;
      received = true;
      counters.firstFrames++;
      if (planned) {
        const row = planned[tenant];
        const times = counters === progress.initial ? row.initialFirstFrameMs : row.reconnectFirstFrameMs;
        times[socket - row.firstSocket] = Math.round(performance.now() - start);
      }
      const name = slot.io.engine.transport.name;
      counters.transports[name] = (counters.transports[name] || 0) + 1;
      slot.off('dataUpdate', firstFrame);
      if (settled) settled();
    });
  }
  async function work() {
    const jwts = new Array(tenants.length);
    let nextTenant = 0;
    const x0 = performance.now();
    // Bound concurrent exchanges independently of the connection ramp.
    await Promise.all(Array.from({ length: Math.min(16, tenants.length) }, async () => {
      while (nextTenant < tenants.length) {
        check();
        const index = nextTenant++;
        if (viewers[index] === 0) continue;
        jwts[index] = await credential(index);
        if (!advanced()) throw Error('M7_VIEWER_SETUP_STALLED');
        progress.exchanged++;
      }
    }));
    out.exchangeMs = performance.now() - x0;
    // Closed loop: at most `inFlight` sockets opened and still waiting for their first frame; the next
    // opens as one completes. No fixed rate; a socket that never completes ends the prime as a stall.
    let waiting = 0, wake = null;
    const settled = () => { waiting--; if (wake) { const resume = wake; wake = null; resume(); } };
    for (let i = 0; i < tenants.length; i++) {
      for (let n = 0; n < viewers[i]; n++) {
        while (waiting >= inFlight) {
          check();
          await new Promise(resume => { wake = resume; setTimeout(resume, Math.min(1000, stallMs)); });
        }
        check();
        waiting++;
        progress.inFlightPeak = Math.max(progress.inFlightPeak, waiting);
        open(i, jwts[i]);
        observe(sockets.at(-1).socket, epoch, i, sockets.length - 1, settled);
        progress.opened++;
      }
    }
    async function waitForFrames() {
      while (epoch.firstFrames !== TOTAL || sockets.some(s => !s.connected)) {
        check();
        await sleep(Math.min(100, stallMs));
      }
      check();
    }
    await waitForFrames();
    if (scenario === 'simultaneous-reconnect') {
      if (!TOTAL) throw Error('M7_VIEWER_RECONNECT_EMPTY');
      epoch = progress.reconnect = { connected: 0, firstFrames: 0, transports: {}, handshakeErrors: 0, retriedSockets: 0 };
      for (const s of sockets) s.socket.disconnect();
      if (planned) for (const row of planned) row.reconnectFirstFrameMs = Array(row.initialFirstFrameMs.length).fill(null);
      sockets.forEach((s, socket) => observe(s.socket, epoch, s.index, socket));
      for (const s of sockets) s.socket.connect();
      await waitForFrames();
    }
  }
  // Detect a stall even while the actor is waiting for a pending HTTP response.
  const expiry = new Promise((_, reject) => {
    function arm() {
      const left = lastProgress + stallMs - performance.now();
      if (left <= 0) reject(Error('M7_VIEWER_SETUP_STALLED'));
      else timer = setTimeout(arm, Math.min(2147483647, Math.ceil(left)));
    }
    arm();
  });
  function recordIncomplete(code) {
    progress.status = 'INCOMPLETE';
    progress.code = code;
    progress.connectedAtStop = sockets.reduce((count, slot) => count + Number(slot.connected), 0);
    progress.reasons = { ...reasons };
  }
  function saveProgress() {
    progress.elapsedMs = performance.now() - start;
    progress.lastProgressElapsedMs = lastProgress - start;
    if (planned) {
      const byOwner = owners ? Array.from({length: owners.members}, (_, ordinal) =>
        ({ordinal, requested: 0, initialFirstFrames: 0, reconnectFirstFrames: 0})) : null;
      if (byOwner) for (const row of planned) {
        const totals = byOwner[row.owner];
        totals.requested += row.initialFirstFrameMs.length;
        totals.initialFirstFrames += row.initialFirstFrameMs.filter(time => time !== null).length;
        totals.reconnectFirstFrames += row.reconnectFirstFrameMs?.filter(time => time !== null).length || 0;
      }
      const file = path.join(signalDir, progress.firstFrameEvidence);
      const scratch = file + '.private.json';
      fs.writeFileSync(scratch, JSON.stringify({status: progress.status, code: progress.code,
        elapsedMs: progress.elapsedMs, opened: progress.opened, ownerRule: owners?.rule, byOwner, tenants: planned}) + '\n', {mode: 0o600});
      fs.renameSync(scratch, file);
    }
    savePartial();
  }
  // The controller can end discovery while the stock sockets are still opening.
  // Capture their state before closing sockets and preserve signal termination.
  function interrupted() {
    try {
      recordIncomplete('M7_VIEWER_SETUP_INTERRUPTED');
      saveProgress();
    } catch {
      console.error('M7_VIEWER_SETUP_RECEIPT_UNAVAILABLE');
    } finally {
      process.kill(process.pid, 'SIGTERM');
    }
  }
  // Publish during a long prime so the campaign's progressive uploader can seal the latest sample
  // even when a controller is lost without delivering SIGTERM to this process.
  let checkpoint;
  function checkpointAfterDelay() {
    const previous = lastProgress;
    checkpoint = setTimeout(() => {
      if (lastProgress !== previous) saveProgress();
      checkpointAfterDelay();
    }, 5000);
  }
  if (discovery) {
    saveProgress();
    checkpointAfterDelay();
    process.once('SIGTERM', interrupted);
  }
  try {
    await Promise.race([work(), expiry]);
    progress.status = 'COMPLETE';
  } catch (error) {
    recordIncomplete(error.message === 'M7_VIEWER_SETUP_STALLED'
      ? error.message : 'M7_VIEWER_SETUP_INCOMPLETE');
    for (const s of sockets) s.socket.close();
    throw Error(progress.code);
  } finally {
    stopped = true;
    clearTimeout(timer);
    clearTimeout(checkpoint);
    if (discovery) process.off('SIGTERM', interrupted);
    saveProgress();
  }
}

const viewerSetup = args.viewerSetup ? JSON.parse(args.viewerSetup) : null;
const sockets = [], reasons = {}, pending = new Map();
let retrying = false;
const serverDisconnectAt = []; // client-observed server-initiated disconnects (all phases), for the timeline
function open (index, jwt) {
  const t = tenants[index];
  const socketIndex = sockets.length;
  const s = { index, frames: [], connected: false, connects: 0, serverDisconnects: 0 };
  s.socket = io('http://' + t.host + ':' + base.port, { transports: viewerSetup?.transport === 'websocket-first' ? ['websocket','polling'] : ['polling'], tryAllTransports: true, agent, reconnection: true, reconnectionDelay: 500, reconnectionDelayMax: 5000, timeout: 20000 });
  s.socket.on('connect', () => { s.connected = true; s.connects++; s.socket.emit('authorize', { client: 'web', token: jwtOf(index, jwt), history: 1, status: true }, () => {}); });
  s.socket.on('disconnect', reason => {
    s.connected = false; reasons[reason] = (reasons[reason] || 0) + 1;
    if (reason === 'io server disconnect') { s.serverDisconnects++; serverDisconnectAt.push(Date.now()); if (retrying) setTimeout(() => s.socket.connect(), 1000 + Math.random() * 4000); }
  });
  s.socket.on('connect_error', e => { reasons['connect_error:' + e.message] = (reasons['connect_error:' + e.message] || 0) + 1; });
  s.socket.on('dataUpdate', frame => {
    const at = Date.now();
    if (at > viewerDrainEnd) return;
    s.frames.push(at);
    if (frameLedger) {
      const keys = {entries: writeKeys(frame?.sgvs, 'device', 'date'),
        devicestatus: writeKeys(frame?.devicestatus, 'device', 'created_at'),
        treatments: writeKeys(frame?.treatments, 'enteredBy', 'date')};
      const extra = {};
      for (const [domain, rows, marker, timeField] of [
        ['profile',frame?.profiles,'enteredBy','mills'], ['treatments',frame?.treatments,'enteredBy','date'],
        ['probe',frame?.sgvs,'device','date']]) {
        const matches = [];
        for (const row of Array.isArray(rows) ? rows : []) {
          if (row?.[marker] !== args.runid + (domain === 'probe' ? '-probe' : '') || row.action === 'remove') continue;
          const key = row[timeField] ?? row.mills ?? Date.parse(row.created_at);
          if (Number.isSafeInteger(key)) matches.push([key,domain === 'treatments' ? row.eventType : '']);
        }
        if (matches.length) extra[domain] = matches;
      }
      frameLedger.write(JSON.stringify({event: 'viewer-frame', version: 2, run: args.runid, tenant: t.id,
        socket: socketIndex, atMs: at, delta: frame?.delta === true, keys, ...(Object.keys(extra).length ? {documents:extra} : {})}) + '\n');
    }
    if (transport.frames) {
      const rows = frame?.sgvs || [], evidence = transport.frames;
      if (evidence.rows.length < 4096) {
        const ids = rows.slice(0,1024).map(value => String(value._id));
        evidence.rows.push({tenant:t.id,socket:socketIndex,ids,at});
        if (ids.length !== rows.length) evidence.overflow = true;
      } else evidence.overflow = true;
    }
    for (const sgv of frame?.sgvs || []) { const proof=pending.get(t.id+':'+sgv.mills);if(proof&&completionSource){proof.clientFrames??=new Map();if(!proof.clientFrames.has(s))proof.clientFrames.set(s,{atMono:performance.now(),socket:socketIndex,connects:s.connects,transportId:s.socket.id,sgv:{_id:String(sgv._id),mills:sgv.mills,mgdl:sgv.mgdl}});} const p = pending.get(t.id + ':' + sgv.mills); if (p && !p.seen.has(s)) { p.seen.add(s); p.latencies.push(at - p.sent); } }
  });
  sockets.push(s);
}

(async () => {
  const out = { args: { per: PER, open: OPEN, probeEveryMs: PROBE, witnessSql, tenants: tenants.length, stockMs: STOCK, recoveryMs: RECOVERY, evalTimeoutMs: EVAL_TIMEOUT } };
  out.jwtRenewal = jwtRenewal;
  retainedOut=out; if(discovery){out.runPurpose='discovery';savePartial();}
  const setupSeconds=Number(args.setupSeconds??300),setupStartedMono=performance.now();
  if(!Number.isSafeInteger(setupSeconds)||!Number.isSafeInteger(setupSeconds*1000)||setupSeconds<=0)throw Error('M7_PHASE_WINDOW_INVALID:setupSeconds');
  let t0 = Date.now();
  if (viewerSetup && TOTAL === 0) { out.viewerSetup = { ...viewerSetup, requested: 0, status: 'NOT_PLANNED' }; }
  else if (viewerSetup) { await primeViewers(out,viewerSetup); } else {
  const jwts = new Array(tenants.length);
  let next = 0; const x0 = Date.now();
  await Promise.all(Array.from({ length: 16 }, async () => { while (next < tenants.length) { const i = next++; try{jwts[i] = viewers[i]?await credential(i):null;}catch(error){if(!discovery)throw error; (out.exchangeUnavailable||=[]).push({tenantIndex:i,code:'M7_EXCHANGE_UNAVAILABLE'});savePartial();} } }));
  out.exchangeMs = Date.now() - x0;
  t0 = Date.now();
  for (let i = 0; i < tenants.length; i++) for (let k = 0; k < viewers[i]; k++) { if(!discovery||jwts[i])open(i, jwts[i]); if (OPEN) await sleep(OPEN); }
  while ((args.setupSeconds===undefined ? Date.now() - t0 < 300000 : performance.now()-setupStartedMono<setupSeconds*1000) && sockets.some(s => !s.frames.length && s.serverDisconnects === 0)) await sleep(250);
  }
  out.prime = { sockets: sockets.length, primed: sockets.filter(s => s.frames.length).length, dark: sockets.filter(s => !s.frames.length).length,
    serverDisconnected: sockets.filter(s => s.serverDisconnects).length, ms: Date.now() - t0, reasons: { ...reasons } };
  out.viewerBindings=sockets.map((s,socket)=>({socket,tenant:tenants[s.index].id}));
  log('prime', out.prime);savePartial();
  fs.writeFileSync(path.join(signalDir,'prime.json'),JSON.stringify(out.prime)); if(!discovery&&out.prime.primed!==TOTAL)throw new Error('M7_ESTABLISHED_SOCKETS_INCOMPLETE');
  const writerBaseline = witnessSql === 'on' && completionSource?.writerDriven ? JSON.parse(await psqlAsync(completionOracle.writerBaseline(completionSource))) : null;
  fs.writeFileSync(args.signal, String(Date.now()));

  // Window: probe writes, write->frame and write->evaluation.
  const w0 = Date.now(); const evalPending = []; const evalLatencies = [], evalMissed = [];
  const byTenant = {}; const writes = { ok: 0, failed: 0 };
  const accounting=(discovery||process.env.M7_INPUT_ACCOUNTING==='1')?require('./probe-accounting.cjs').create({ids:tenants.map(t=>t.id),runId:args.runid,budget,persist:value=>writeEvidence('probe-accounting.json',value)}):null;
  let polling = true;
  const poller = (async () => {
    if (witnessSql === 'off') return;
    for (;;) {
      const open=evalPending.filter(e=>e.evaluatedAt===null &&
        (completionSource?timing.shouldPoll(e):Date.now()-e.sent<120000));
      if(!polling&&(!open.length||args.viewerDrainUntil))break;
      if(open.length && completionSource){
        const ids=[...new Set(open.map(e=>e.tenant))];
        oracleCost.durablePendingPeak=Math.max(oracleCost.durablePendingPeak,open.filter(e=>e.acked!==null&&!e.durableObservation).length);
        const queryStart=performance.now();
        const query=completionOracle.query(completionSource,ids,args.runid);
        let raw;
        try { raw=await psqlAsync(query); }
        catch(error) {
          if(!discovery || error.message!=='M7_PROBE_SQL_OBSERVATION_UNAVAILABLE')throw error;
          out.sqlObserverFailure={verdict:'UNMEASURED',code:error.message};
          timing.checkpoint(signalDir,evalPending,pending);
          return;
        }
        const queryEnd=performance.now();oracleCost.queries++;oracleCost.bytes+=Buffer.byteLength(raw);oracleCost.elapsedMs+=queryEnd-queryStart;if(!raw)oracleCost.missing++;
        const rows=new Map(raw.split('\n').filter(Boolean).map(line=>{const row=JSON.parse(line);return [row.tenant,row];}));
        const foreign=[...rows.keys()].some(id=>!ids.includes(id));
        for(const e of open){
          if(foreign){e.hardClinical='M7_COMPLETION_FOREIGN_TENANT';continue;}
          e.lastQueryStartMono=queryStart;
          const row=rows.get(e.tenant);if(!row)continue;
          if(e.stamp===null)e.stamp=row.stamp;
          if(e.writerTarget && e.writerTarget.work===undefined && row.writer?.generation===e.writerTarget.generation &&
             row.writer.phase==='active' && JSON.stringify(row.writer.identity)===JSON.stringify(e.writerTarget.identity)){
            const docs=row.stored?.filter(doc=>doc.date===e.date);
            if(docs?.length===1 && Number.isSafeInteger(docs[0].srvModified) && row.state?.observed?.clock!==undefined){
              e.writerTarget.stamp=docs[0].srvModified;
              e.writerTarget.work=row.state.observed.clock;
            }
          }
          if(completionSource.native&&!e.nativeTarget){try{e.nativeTarget=require('./native-observation.cjs').snapshot(row,completionSource);}catch{}}
          const proof=pending.get(e.tenant+':'+e.date);
          const durable=completionOracle.assessDurable(row,e,completionSource);
          lag.observe(e,durable,queryStart,queryEnd);
          const result=completionOracle.assess(row,e,[...(proof?.clientFrames?.values()||[])],viewers[tenants.findIndex(t=>t.id===e.tenant)],completionSource);
          e.completion=result; if (transport.frames) e.rawRow=row;
          timing.observe(e,result,queryStart);
          if(e.completion.ready){e.evaluatedAt=Date.now();evalLatencies.push(e.evaluatedAt-e.sent);}
        }
        timing.checkpoint(signalDir,evalPending,pending);
      }else if (open.length) {
        const ids = [...new Set(open.map(e => e.tenant))].map(id => "'" + id + "'").join(',');
        const rows = await psqlAsync(`SELECT w.tenant_id, w.last_stamp, coalesce(c.checkpoint, -1) FROM nsdemo_clock.tenant_write_clock w LEFT JOIN nsdemo_eval_checkpoint.tenant_consumer_checkpoint c ON c.tenant_id = w.tenant_id AND c.consumer = 'evaluator-compose-demo' WHERE w.tenant_id IN (${ids})`);
        const now = Date.now(); const seen = new Map();
        for (const line of rows.split('\n').filter(Boolean)) { const [id, stamp, cp] = line.split('\t'); seen.set(id, { stamp: Number(stamp), cp: Number(cp) }); }
        for (const e of open) {
          const v = seen.get(e.tenant); if (!v || e.acked === null) continue;
          if (e.stamp === null) { if (now >= e.acked) e.stamp = v.stamp; else continue; }
          if (v.cp >= e.stamp) { e.evaluatedAt = now; evalLatencies.push(now - e.sent); }
        }
      }
      await sleep(1000);
    }
    for (const e of evalPending) if (e.evaluatedAt === null) evalMissed.push(e.tenant);
  })();
  // The probe rotation (`probed`) is selected before any socket opens (top of file; probe-cover.cjs).
  if (args.probeTenants !== undefined) out.args.probeTenants = probed.length;
  // HTTP follower (--httpFollowerEvery MS, with the frame ledger): after each accepted mark, poll the public v1 entries
  // API for it with the tenant's own token until it appears or the 120 s clinical deadline passes; the first sight is
  // one line in <signal dir>/http-reads.jsonl on this process's clock (kubernetes/probe_latency.py).
  const HTTP_EVERY = args.httpFollowerEvery !== undefined ? Number(args.httpFollowerEvery) : 0;
  if (HTTP_EVERY && (!(HTTP_EVERY >= 100) || !frameLedger)) throw Error('M7_HTTP_FOLLOWER_EVERY');
  if (HTTP_EVERY) out.args.httpFollowerEveryMs = HTTP_EVERY;
  const httpFollow = async (t, date, acceptedAt) => {
    const marker = args.runid + '-probe', until = acceptedAt + 120000 + HTTP_EVERY;
    // The newest few probe readings (v1 sorts by date, newest first); a probed tenant gets one mark per rotation.
    const query = '/api/v1/entries.json?find%5Bdevice%5D=' + encodeURIComponent(marker) + '&count=5&token=' + encodeURIComponent(t.token);
    while (Date.now() <= until && Date.now() <= viewerDrainEnd) {
      const r = await request('GET', t, query, null, HTTP_EVERY * 5);
      let rows = null; try { rows = JSON.parse(r.body); } catch {}
      if (r.status === 200 && Array.isArray(rows) && rows.some(row => row?.device === marker && row?.date === date)) {
        fs.appendFileSync(path.join(signalDir, 'http-reads.jsonl'), JSON.stringify({event: 'http-read', version: 1, run: args.runid,
          tenant: t.id, atMs: r.responseAt, documents: {probe: [[date, '']]}}) + '\n', {mode: 0o600});
        return;
      }
      await sleep(HTTP_EVERY);
    }
  };
  const writers = []; let k = 0; const stride = probed.length > 7 ? 7919 % probed.length || 1 : 1;
  while ((!out.sqlObserverFailure || args.viewerDrainUntil) && !fs.existsSync(path.join(signalDir, '.restart')) && (args.maxWrites===undefined || k<Number(args.maxWrites))) {
    const i = probed[(k * stride) % probed.length]; k++;
    const t = tenants[i]; const date = Date.now() - 60000 + (k % 1000);
    const p = { sentMono:performance.now(), sent: Date.now(), seen: new Set(), latencies: [], expected: viewers[i] };
    pending.set(t.id + ':' + date, p);
    const e = { clientProofVersion:3, expectedSockets:sockets.flatMap((s,i)=>s.index===tenants.indexOf(t)?[i]:[]), date, sentMono:p.sentMono, tenant: t.id, sent: p.sent, acked: null, stamp: null, evaluatedAt: null }; p.record = e;
    if(writerBaseline){
      const [generation,before]=writerBaseline.tenants[t.id]||[];
      e.writerTarget={identity:writerBaseline.identity,generation,before};
    }
    evalPending.push(e);
    const attempt=accounting?accounting.begin(t.id):null;
    const identity = {run:args.runid, tenant:t.id, domain:'probe', key:String(date), startedAtMs:p.sent};
    const evidence = row => {
      if (frameLedger) fs.appendFileSync(path.join(signalDir,'probe-writes.jsonl'),JSON.stringify({...identity,...row})+'\n',{mode:0o600});
    };
    evidence({outcome:'pending'});
    writers.push(request('POST', t, '/api/v1/entries?token=' + encodeURIComponent(t.token),
      [{ type: 'sgv', sgv: 100 + (date % 50), date, dateString: new Date(date).toISOString(), direction: 'Flat', device: args.runid + '-probe' }]).then(r => {
      if(accounting)accounting.settle(attempt,r.status);
      evidence({outcome:r.status===200?'accepted':r.status===0||r.status>=500?'uncertain':'refused',status:r.status,responseAtMs:r.responseAt??Date.now()});
      if (r.status === 200) { writes.ok++; byTenant[t.id] = (byTenant[t.id] || 0) + 1; e.acked = r.responseAt; e.acceptedMono=r.responseMono; e.sentMono=r.requestStart; } else { writes.failed++; e.evaluatedAt = -1; }
      if (r.status === 200 && HTTP_EVERY) writers.push(httpFollow(t, date, r.responseAt));
    }));
    if(completionSource){const until=Date.now()+PROBE;while(Date.now()<until&&!fs.existsSync(path.join(signalDir,'.restart')))await sleep(Math.min(1000,until-Date.now()));}else await sleep(PROBE);
  }
  if(accounting)accounting.close();
  // A capacity run closes admissions and publishes the absolute viewer deadline atomically.
  // Both arms capture through the same drain even if every SQL witness settles immediately.
  if (args.viewerDrainUntil) {
    viewerDrainEnd = Number(fs.readFileSync(args.viewerDrainUntil, 'utf8'));
    if (!Number.isSafeInteger(viewerDrainEnd) || viewerDrainEnd <= 0) throw Error('M7_PROBE_DRAIN_DEADLINE');
    out.viewerDrainEndMs = viewerDrainEnd;
  }
  await Promise.all(writers);
  if (args.viewerDrainUntil) {
    // A probe write accepted after the controller's drain started moves the end out by the same rule.
    const lastAccepted = evalPending.reduce((latest, e) => e.acked !== null && e.acked > latest ? e.acked : latest, 0);
    if (DRAIN_AFTER_ACCEPT !== null && lastAccepted) viewerDrainEnd = Math.max(viewerDrainEnd, lastAccepted + DRAIN_AFTER_ACCEPT);
    out.viewerDrainEndMs = viewerDrainEnd;
    out.drain = { lastAcceptedMs: lastAccepted || null, endMs: viewerDrainEnd };
  }
  await sleep(args.viewerDrainUntil ? Math.max(0, viewerDrainEnd - Date.now()) : 10000);
  polling = false; await poller;
  const w1 = Date.now();
  // Viewer delivery is scored over accepted writes. A refused write (HTTP 503) is the HTTP stage's finding; frames a
  // refused write nevertheless produced are reported apart and never count as delivered or expected.
  const accepted = [...pending.values()].filter(p => p.record.acked !== null), unaccepted = [...pending.values()].filter(p => p.record.acked === null);
  const latencies = accepted.flatMap(p => p.latencies);
  const firstSocket = accepted.filter(p => p.latencies.length).map(p => Math.min(...p.latencies));
  out.window = { hotTenantWriteToFrameMs: stats([...pending].filter(([key])=>key.startsWith(tenants[0].id+':')).flatMap(([,value])=>value.latencies)), coldTenantWriteToFrameMs: stats([...pending].filter(([key])=>!key.startsWith(tenants[0].id+':')).flatMap(([,value])=>value.latencies)), ms: w1 - w0, writes, sockets: sockets.length, connectedAtEnd: sockets.filter(s => s.connected).length,
    serverDisconnectsInWindow: sockets.filter(s => s.serverDisconnects).length,
    writeToFrameMs: stats(latencies), writeToFirstFrameMs: stats(firstSocket), deliveredFrames: latencies.length,
    expectedFrames: accepted.reduce((n,p)=>n+p.expected,0),
    unacceptedWrites: { count: unaccepted.length, expectedFrames: unaccepted.reduce((n,p)=>n+p.expected,0), deliveredFrames: unaccepted.reduce((n,p)=>n+p.latencies.length,0) },
    writeToEvaluationMs: stats(evalLatencies), evaluationMissedWithin120s: evalMissed.length, reasons: { ...reasons } };
  if (witnessSql === 'off') {
    out.window.writeToEvaluationMs = null;
    out.window.evaluationMissedWithin120s = null;
  } else if (out.sqlObserverFailure) out.window.evaluationMissedWithin120s = null;
  savePartial();
  log('window', { w2f: out.window.writeToFrameMs, w2e: out.window.writeToEvaluationMs, delivered: out.window.deliveredFrames, expected: out.window.expectedFrames, writes });
  writeEvidence('fanout.json',{probeWrites:{byTenant}});

  if (args.restart === '1') {
    if(out.sqlObserverFailure){out.failure=out.sqlObserverFailure;} else {
    const evaluatorServices=JSON.parse(process.env.M7_EVALUATOR_SERVICES||'null');
    if(!Array.isArray(evaluatorServices)||!evaluatorServices.length||evaluatorServices.length>8)throw Error('M7_EVALUATOR_PROGRESS_INSTANCE_BOUND');
    const recoveryObserve=spec=>new Promise((resolve,reject)=>{
      const child=execFile(process.env.M7_PROGRESS_PYTHON, [path.join(__dirname,'evaluator_recovery.py')], {encoding:'utf8',timeout:920000,maxBuffer:1048576},(error,stdout)=>{
        let value;try{value=JSON.parse(stdout);}catch{return reject(Error('M7_EVALUATOR_RECOVERY_UNAVAILABLE'));}
        if(error||!value){if(discovery&&!hardProgress(value))return resolve(value||{verdict:'UNMEASURED',code:'M7_EVALUATOR_RECOVERY_UNAVAILABLE'});return reject(Object.assign(Error(value?.code||'M7_EVALUATOR_RECOVERY_UNAVAILABLE'),{clinicalFailure:hardProgress(value)}));}if(discovery&&hardProgress(value))return reject(Object.assign(Error(value.code||'M7_EVALUATOR_PROGRESS_ERROR'),{clinicalFailure:true}));resolve(value);
      });
      child.stdin.end(JSON.stringify({...spec,attribution:JSON.parse(process.env.M7_PROGRESS_ATTRIBUTION),composeArgs,services:evaluatorServices,ids:tenants.map(t=>t.id)}));
    });
    const recoveryBaseline=path.join(signalDir,'evaluator-recovery-baseline.private.json');
    const baselineObservation=await recoveryObserve({mode:'baseline',path:recoveryBaseline});
    const restartIso = new Date().toISOString(); const r0 = Date.now();
    fs.writeFileSync(path.join(signalDir, '.restart-at'), String(r0));
    const roles = JSON.parse(process.env.M7_RESTART_ROLES); if (!Array.isArray(roles) || !roles.length) throw new Error('M7_RESTART_ROLES_REQUIRED');
    const restartDone = require('./restart.cjs').restart({composeArgs,roles,at:r0}).then(value=>{restart.containerStarts=value.starts;return value.commandMs;});
    if(discovery)restartDone.catch(error=>{out.hardFailure={stage:'restart-custody',code:typedCode(error)};savePartial();});
    const restart = { restartIso, healthyMs: {}, firstServedMs: {} };if(discovery){out.restart=restart;savePartial();}
    let restartCommandMs = null; restartDone.then(ms => { restartCommandMs = ms; },error=>{if(discovery){out.hardFailure={stage:'restart',code:typedCode(error)};savePartial();}});
    // First served (3 tenants), every 250 ms, from the restart command's start.
    const pick = [...new Set([0, Math.floor(tenants.length / 2), tenants.length - 1])];
    const served = Promise.all(pick.map(async i => {
      await sleep(500); const seen = {};
      for (;;) {
        const at = Date.now();
        const r = await new Promise(resolve => { const req = http.get({ host: base.hostname, port: base.port, path: '/api/v1/entries.json?count=1&token=' + encodeURIComponent(tenants[i].token), headers: { host: tenants[i].host }, agent: plainAgent, timeout: 5000 }, res => { res.resume(); res.on('end', () => resolve(res.statusCode)); }); req.on('timeout', () => req.destroy()); req.on('error', () => resolve(0)); });
        seen[r] = (seen[r] || 0) + 1;
        if (r === 200 && restartCommandMs !== null) { restart.firstServedMs[i] = { ms: at - r0, statuses: seen }; return; }
        if (at - r0 > 900000) { restart.firstServedMs[i] = { ms: null, statuses: seen }; return; }
        await sleep(250);
      }
    }));
    // Role health and the evaluation gap (eval-gap.js), polled every second.
    const backends = new Set(), atReady = new Map(), first = new Map(); let evalReadyMs = null;
    // Role health: its own loop (250 ms), so the database polls below cannot delay it. Also records the
    // Docker healthcheck's own first passing run after the restart (Health.Log Start), the reference time.
    // (Before 2026-11-11 23:30Z this was polled inside the evaluation loop, one database round per pass.)
    restart.healthCheckPassMs = {}; const loopMs = [];
    const execAsync = argv => new Promise(resolve => transport.docker(argv, { encoding: 'utf8' }, (e, out) => resolve(e ? '' : out.trim())));
    const health = (async () => {
      const ids = {};
      while (Date.now() - r0 < EVAL_TIMEOUT && roles.some(role => restart.healthyMs[role] == null)) {
        const now = Date.now() - r0;
        if (restartCommandMs !== null) await Promise.all(roles.filter(role => restart.healthyMs[role] == null).map(async role => {
          ids[role] ||= await execAsync([...composeArgs, 'ps', '-q', role]);
          const raw = ids[role] ? await execAsync(['inspect', '--format', '{{.State.Status}} {{if .State.Health}}{{json .State.Health}}{{end}}', ids[role]]) : '';
          const sp = raw.indexOf(' '), status = sp < 0 ? raw : raw.slice(0, sp); let h = null; try { h = JSON.parse(raw.slice(sp + 1)); } catch {}
          if (status === 'running' && h && h.Status === 'healthy') {
            restart.healthyMs[role] = now;
            const pass = (h.Log || []).filter(e => e.ExitCode === 0 && Date.parse(e.Start) > r0).map(e => Date.parse(e.End) - r0).sort((a, b) => a - b)[0];
            restart.healthCheckPassMs[role] = pass ?? null;
          }
        }));
        await sleep(250);
      }
    })();
    const gap = (async () => {
      await restartDone;
      while(Date.now()-r0<EVAL_TIMEOUT && evaluatorServices.some(role=>restart.healthyMs[role]==null))await sleep(1000);
      restart.runtimeAcquisitionObservation=await recoveryObserve({mode:'recovery',baseline:recoveryBaseline,path:path.join(signalDir,'evaluator-recovery.private.json'),deadlineMs:r0+EVAL_TIMEOUT});
      restart.runtimeAcquisitionObservation.baselineObservation=baselineObservation;
      log('runtimeAcquisitionObservation',restart.runtimeAcquisitionObservation);savePartial();
    })();
    if(discovery)gap.catch(error=>{restart.runtimeAcquisitionObservation={verdict:error.clinicalFailure?'FAIL':'UNMEASURED',code:typedCode(error)};if(error.clinicalFailure)out.hardFailure={stage:'runtime-recovery',code:typedCode(error)};savePartial();});
    // Edge after the role restart: nginx resolves its upstreams once (deploy nginx.conf), and the
    // restarted roles may hold different backend addresses. Record what the edge answers, then,
    // with CAP_RESTART_EDGE=1 (labelled variant), restart nginx too.
    await restartDone;
    const edgeCodes = [];
    for (let k = 0; k < 3; k++) {
      await sleep(2000);
      edgeCodes.push(await new Promise(resolve => { const req = http.get({ host: base.hostname, port: base.port, path: '/api/v1/status.json', headers: { host: tenants[0].host }, agent: plainAgent, timeout: 5000 }, res => { res.resume(); res.on('end', () => resolve(res.statusCode)); }); req.on('timeout', () => req.destroy()); req.on('error', () => resolve(0)); }));
    }
    restart.edgeAfterRoleRestart = edgeCodes;
    if (process.env.CAP_RESTART_EDGE === '1') {
      // Asynchronous since 2026-11-11 23:35Z: a synchronous restart blocked this process's event loop for the
      // command's duration (about 11 s when nginx waits out open connections), delaying every other measurement.
      const e0 = Date.now(); await new Promise(resolve => transport.docker([...composeArgs, 'restart', 'nginx'], () => resolve()));
      restart.edgeRestarted = { atMs: e0 - r0, commandMs: Date.now() - e0, async: true };
    }
    log('edge', { codes: edgeCodes, restarted: restart.edgeRestarted || null });
    const recovered = () => sockets.filter(s => s.connected && s.frames.some(at => at > r0)).length;
    while (Date.now() < r0 + STOCK && recovered() < sockets.length) await sleep(250);
    restart.stockRecovered = recovered(); restart.stockAllRecoveredMs = restart.stockRecovered === sockets.length ? Date.now() - r0 : null;
    const r1 = Date.now(); retrying = !viewerSetup;
    if(viewerSetup) restart.retryPolicy = {inFlight:viewerSetup.inFlight};
    // The same closed loop as the prime: at most inFlight reconnects outstanding at once.
    const trying = new Set();
    for (const s of sockets) {
      if (s.connected) continue;
      if (viewerSetup && Date.now() - r1 >= RECOVERY) break;
      s.socket.connect();
      if (!viewerSetup) continue;
      trying.add(s);
      while (Date.now() - r1 < RECOVERY && [...trying].filter(x => !x.connected).length >= viewerSetup.inFlight) await sleep(50);
      for (const x of trying) if (x.connected) trying.delete(x);
    }
    restart.retryAllRecoveredMs = null;
    while (Date.now() < r1 + RECOVERY) { if (recovered() === sockets.length) { restart.retryAllRecoveredMs = Date.now() - r1; break; } await sleep(250); }
    restart.retryRecovered = recovered(); restart.sockets = sockets.length; restart.restartCommandMs = restartCommandMs;
    restart.reasons = { ...reasons };
    // Server-initiated disconnects after the restart command, counted per 5 s from it.
    const sd = {}; for (const at of serverDisconnectAt) if (at >= r0) { const b = Math.floor((at - r0) / 5000) * 5; sd[b] = (sd[b] || 0) + 1; }
    restart.serverDisconnectsBy5s = sd; restart.serverDisconnectsBeforeRestart = serverDisconnectAt.filter(at => at < r0).length;
    log('sockets', { restartCommandMs, stock: restart.stockRecovered + '/' + sockets.length, stockAllMs: restart.stockAllRecoveredMs, retry: restart.retryRecovered, retryAllMs: restart.retryAllRecoveredMs });
    for (const s of sockets) s.socket.close();
    await served; await gap; await health;
    out.restart = restart;
    }
  }
  if (transport.frames && completionSource) out.kubernetesFrames=transport.frames;
  if (witnessSql === 'off') {
    out.durableOutputObservation = {status: 'NOT_COLLECTED', collector: oracleCost};
  } else if(completionSource){
    oracleCost.observationEndMono=performance.now();
    for(const e of evalPending){
      const frames=[...(pending.get(e.tenant+':'+e.date)?.clientFrames?.values()||[])];
      e.clinicalTiming=timing.assess(e,frames);
      e.completion={...e.completion,ready:e.clinicalTiming.delivered,
        code:e.clinicalTiming.observationProblem,assessedCode:e.semantic?.code,clinicalTiming:e.clinicalTiming};
    }
    out.durableOutputObservation=lag.summary(evalPending,pending,oracleCost,timing);
    const clinicalTiming=timing.summary(evalPending);
    out.completedOutput={clientFrames:{verdict:out.window.expectedFrames===0?'NOT_EXERCISED':evalPending.every(e=>e.completion?.ready)?'PASS':'UNMEASURED'},rosterTenants:tenants.length,witnessTenants:[...new Set(evalPending.map(e=>e.tenant))],
      clinicalTiming,witnessTenantCount:new Set(evalPending.map(e=>e.tenant)).size,
      ...(out.sqlObserverFailure?{observerFailure:out.sqlObserverFailure}:{}),
      witnesses:evalPending.map(e=>({tenant:e.tenant,date:e.date,stamp:e.stamp,...(e.writerTarget?{writerTarget:e.writerTarget}:{}),acceptedAt:e.acked,requestToAcceptanceMs:e.clinicalTiming.requestToAcceptanceMs,requestStartedAt:e.sent,
        ...(transport.frames ? {clientProofVersion:e.clientProofVersion,expectedSockets:e.expectedSockets,sentMono:e.sentMono,
          rawRow:e.rawRow,clientObservations:[...(pending.get(e.tenant+':'+e.date)?.clientFrames?.values()||[])]} : {}),...e.completion})),
      probeCadenceMs:PROBE,scope:'sampled stored/output/client witnesses and selected BG-now mean; witnessTenants is the exercised subset, not all-roster clinical equivalence; uploader separate from ordinary k6 workload; any planned restart is qualified by its separate receipt'};
  }
  if (completionSource) for (const s of sockets) s.socket.close();
  fs.writeFileSync(args.out, JSON.stringify(out, null, 2) + '\n');
  process.exit(out.sqlObserverFailure && args.restart==='1' ? 1 : 0);
})().catch(e => {if(discovery){retainedOut=retainedOut||{};if(e.clinicalFailure)retainedOut.hardFailure={stage:'runtime-recovery',code:typedCode(e)};retainedOut.failure={code:typedCode(e),verdict:e.clinicalFailure?'FAIL':'UNMEASURED'};savePartial();} console.error('probe failed', discovery?typedCode(e):e && e.stack); process.exit(1); });
