// Capacity workload (k6), shared by the Compose and Kubernetes harnesses and compose-baseline/bench.sh.
// Synthetic data only. Every option is a plain environment parameter; nothing patches this file.
//
// One "cycle" is the 5-minute CGM cadence compressed by ACCEL (default 60: one cycle per 5 s).
// Per tenant per cycle, pinned to the shapes of shipping clients:
//   uploader (xDrip+/cgmsim)  POST /api/v1/entries          1 sgv          token= query
//   loop/oref0 uploader       POST /api/v1/devicestatus     1 loop status  token= query
//   AAPS-style uploader       POST /api/v3/treatments       1 temp basal   Bearer JWT
//   follower apps (polling)   GET  /api/v1/entries/sgv.json?count=1   x5 (one per real minute)
//                             GET  /api/v1/devicestatus.json?count=1  x1
//                             GET  /api/v1/treatments.json?count=10   x1
//                             GET  /api/v1/status.json                x1
// The hot tenant (index 0) carries HOT_FACTOR times every shape. SHAPES selects the shapes
// (default: no v3 treatments). v1 POST /api/v1/treatments is not used: the reference tenants
// do not enable careportal, so it answers 401 exactly as a single-tenant site without careportal does.
//
// The tenants file carries each tenant's JWT (`jwt`), exchanged once before k6 starts by
// tools/mt-bench/m7-joined/jwt_tenants.py. k6 loads the file once into a SharedArray and setup()
// returns nothing, so driver memory does not grow with roster x VUs.
// JWT renewal: a data JWT lives 8 h. Each VU renews a tenant's JWT before its exp, with the stock web client's rule
// (lib/client/index.js refreshAuthIfNeeded: exp - 15 min, corrected for clock skew; here min(15 min, lifetime / 4)),
// and after a Bearer 401 (as AAPS re-authorizes), by the same exchange GET /api/v2/authorization/request/<token>. The
// 401 request is counted as refused, never retried. A VU keeps only the JWTs it renewed (about 0.5 KB per tenant it
// renewed), so nothing is held before the first renewal. Counted in m7_jwt_renewal_requests and m7_jwt_renewals (renewed).
//
// Environment: BASE_URL, TENANTS_FILE, RUN_ID, RUN_START, DURATION, ACCEL, HOT_FACTOR, SHAPES,
// OFFERED_RPS (optional total arrival rate), M7_WORKLOAD_MIX=realistic-v1 and M7_WORKLOAD_SCALE
// (optional sensor-cadence mix), DRIVER_HEADROOM (VU headroom factor H, default 1.5 for local
// Compose; harnesses pass 2 for Kubernetes and 3 for a remote generator), and M7_DRIVER_PLAN
// (optional scheduling plan read by m7-joined/k6-vu-driver.js).
//
// M7_EDIT_DELETE_PERCENT (optional, 0..10, default 0; the Kubernetes harness defaults it to 1.5 for looping-v2): about that
// share of w_sgv and w_treatments_v3 iterations also runs one client-corpus edit/delete sequence on a throwaway row
// (v1 DELETE entries by date, v1 DELETE treatments by id, v3 PATCH and DELETE treatments by identifier). The throwaway rows
// carry the marker RUN_ID + '-ed', which no readback or frame oracle reads, so an edited or deleted row is never a missing
// or wrong frame. Counted in m7_edit_delete{op,status_class}; reported signals only, never a gate.
//
// M7_CLIENT_MIX (optional, looping-v2 only; kubernetes/workloads/client_mix.py builds it from client-mix-v1.json): extra client
// classes ride on existing scenarios' iterations by deterministic moduli, the seven scenarios unchanged. (1) v3 chain
// (status, lastModified, three history reads) after an AAPS tenant's devicestatus post 0, for the polling share by a hash of the
// roster index; (2) range reads on r_status iterations, aimed at M7_CLIENT_MIX_TARGETS (roster indices; absent or empty: the
// iteration's tenant); (3) a Loop network-restored backlog on w_treatments_v3 iterations, rows marked RUN_ID + '-bl'.
// Counted in m7_mix_requests{mix_class,op,status_class}, m7_mix_http_requests, m7_mix_events{mix_class},
// m7_mix_documents{mix_class} (documents in 2xx backlog requests); never in scenario_* or m7_http_*. No retry, no body kept.
//
// Every write carries RUN_ID (entries/devicestatus `device`, treatments `enteredBy`) and a
// timestamp unique within the run; each accepted write logs one `m7-input-accepted` event.
import http from 'k6/http';
import exec from 'k6/execution';
import { Counter } from 'k6/metrics';
import { SharedArray } from 'k6/data';
import encoding from 'k6/encoding';

const BASE = __ENV.BASE_URL;
const RUN_ID = __ENV.RUN_ID;
const DURATION = Number(__ENV.DURATION || 120);
const ACCEL = Number(__ENV.ACCEL || 60);
const HOT = Number(__ENV.HOT_FACTOR || 10);
const TENANTS = new SharedArray('tenants', () => JSON.parse(open(__ENV.TENANTS_FILE)));
const CYCLE = 300 / ACCEL; // seconds per compressed 5-minute cycle
// One fixed origin for the whole run (every VU evaluates init code separately, so Date.now() here would
// differ per VU and let two VUs' timestamps collide, which the server's dedup then merges).
const START = Number(__ENV.RUN_START);

const writesOk = new Counter('writes_ok');
const jwtRenewalRequests = new Counter('m7_jwt_renewal_requests'), jwtRenewals = new Counter('m7_jwt_renewals');
const writesUncertain = new Counter('writes_uncertain');
const writesRefused = new Counter('writes_refused');
// Documents, not requests: a looping-v2 v1 treatments POST carries an array (the stored-row oracle counts rows).
const writesOkDocuments = new Counter('writes_ok_documents');
const writesUncertainDocuments = new Counter('writes_uncertain_documents');
const responsesRefused = new Counter('responses_refused');
const scenarioAttempts = new Counter('scenario_request_attempts'), scenarioResponses = new Counter('scenario_http_responses'), scenarioTransport = new Counter('scenario_transport_failures');
// looping-v2 request shapes (bounded tag values; no tenant tag)
const LOOPING_REQUEST_SHAPES = ['ds_loop', 'ds_loop_extra', 'ds_trio_suggested', 'ds_trio_enacted', 'ds_aaps', 'ds_cgm_battery',
  'tx_loop_v1', 'tx_trio_v1', 'tx_aaps_v3', 'profile_loop_v1'];
const LOOPING_IDENTITIES = ['syncIdentifier', 'id', 'uuid', 'NSCLIENT_ID', 'identifier', '_id'];
const loopingRequests = new Counter('m7_looping_requests'), loopingDocuments = new Counter('m7_looping_documents'),
  loopingIdentityless = new Counter('m7_looping_identityless');
const editDelete = new Counter('m7_edit_delete'), editDeleteRequests = new Counter('m7_edit_delete_requests');
const ED_PERCENT = __ENV.M7_EDIT_DELETE_PERCENT === undefined ? 0 : Number(__ENV.M7_EDIT_DELETE_PERCENT);
if (!Number.isFinite(ED_PERCENT) || ED_PERCENT < 0 || ED_PERCENT > 10) throw Error('M7_EDIT_DELETE_PERCENT_RANGE');
const ED_EVERY = ED_PERCENT > 0 ? Math.max(1, Math.round(100 / ED_PERCENT)) : 0;
const ED_OPS = ['v1_entry_create', 'v1_entry_delete', 'v3_tx_create', 'v3_tx_patch', 'v3_tx_delete', 'v1_tx_delete'];
const ED_CLASSES = ['2xx', '4xx', '5xx', 'transport'];
const MIX = __ENV.M7_CLIENT_MIX === undefined ? null : JSON.parse(__ENV.M7_CLIENT_MIX);
// Created only with a mix: an absent mix adds no metric object.
const mixRequests = MIX && new Counter('m7_mix_requests'), mixHttp = MIX && new Counter('m7_mix_http_requests'),
  mixEvents = MIX && new Counter('m7_mix_events'), mixDocuments = MIX && new Counter('m7_mix_documents');
const httpAttempts = new Counter('m7_http_attempts'), httpCompleted = new Counter('m7_http_completed'), httpWriteOutcome = new Counter('m7_http_write_outcome');

if (!Number.isSafeInteger(HOT) || HOT < 1 || !TENANTS.length ||
    TENANTS.length - 1 + HOT > 0xffffffff) throw Error('M7_WORKLOAD_POPULATION_ARRAY_LIMIT');
if (!Number.isSafeInteger(DURATION) || DURATION < 1 || DURATION > 9223372036) {
  throw Error('M7_WORKLOAD_DURATION_TIME_UNIT');
}
// Weighted tenant wheel: slots 0..HOT-1 are tenant 0, then one slot per other tenant.
const weight = TENANTS.length - 1 + HOT;

const ALL_SHAPES = {
  w_sgv: 1, w_devicestatus: 1, w_treatments_v3: 1,
  r_sgv: 5, r_devicestatus: 1, r_treatments: 1, r_status: 1,
};
const SELECTED = (__ENV.SHAPES || 'w_sgv,w_devicestatus,r_sgv,r_devicestatus,r_treatments,r_status').split(',');
const shapes = Object.fromEntries(Object.entries(ALL_SHAPES).filter(([name]) => SELECTED.includes(name)));
const offered = __ENV.OFFERED_RPS === undefined ? null : Number(__ENV.OFFERED_RPS);
if (offered !== null && (!Number.isFinite(offered) || offered <= 0)) throw Error('M7_OFFERED_RPS_RANGE');
const ARRIVAL_CYCLE_MS = offered === null ? Math.round(CYCLE * 1000) : Math.round(Object.values(shapes).reduce((a, b) => a + b, 0) * weight * 1000 / offered);

const mix = __ENV.M7_WORKLOAD_MIX;
const workloadScale = __ENV.M7_WORKLOAD_SCALE === undefined ? 1 : Number(__ENV.M7_WORKLOAD_SCALE);
if (!Number.isFinite(workloadScale) || workloadScale <= 0 ||
    (__ENV.M7_WORKLOAD_SCALE !== undefined && mix !== 'realistic-v1')) throw Error('M7_WORKLOAD_SCALE_CONFIGURATION');
const driverPlan = __ENV.M7_DRIVER_PLAN ? JSON.parse(__ENV.M7_DRIVER_PLAN) : {};
const writeScale = driverPlan.writeRateScale === undefined ? 1 : driverPlan.writeRateScale;
if (!Number.isFinite(writeScale) || writeScale <= 0 ||
    (driverPlan.writeRateScale !== undefined && mix !== 'realistic-v1')) throw Error('M7_WORKLOAD_SCALE_CONFIGURATION');
// Sensor cadence of each shape for realistic-v1 (mirrors m7-joined/workload.py REALISTIC_CADENCE_MS).
const realisticCadenceMs = {"w_sgv": 300000, "w_devicestatus": 300000, "w_treatments_v3": 1800000, "r_sgv": 300000, "r_devicestatus": 900000, "r_treatments": 900000, "r_status": 900000};
if (mix !== undefined &&
    (mix !== 'realistic-v1' || offered !== null || ACCEL !== 1 || HOT !== 1 ||
     Object.keys(realisticCadenceMs).some(name => !shapes[name]))) {
  throw Error('M7_REALISTIC_MIX_CONFIGURATION');
}
// Driver shape looping-v1 (m7-joined/looping_driver.py, lane mt-plannable-scale-20261121 E3): writes
// shaped like the E1 looping fixture. Each tenant row carries loopKind from the seed's own role hash
// (null: CGM-only, SGV only); devicestatus bodies are the generator's documents; treatments post once
// per looping tenant every M7_LOOPING_TREATMENT_CYCLE_MS.
// Driver shape looping-v2 (the AID client model, m7-joined/looping_driver.py): per-controller devicestatus
// (Loop 1.35, Trio 2, AAPS 1 per cycle) and a battery status for CGM-only tenants, walked as a 20-cycle wheel
// of one request per iteration; treatments once per looping tenant per 400 s on the controllers' routes
// (Loop/Trio v1 arrays with syncIdentifier/id, AAPS v3 single documents); a Loop profile in 1 of 648 rounds.
const shape = __ENV.M7_DRIVER_SHAPE;
const looping = shape === 'looping-v1' || shape === 'looping-v2';
const v2 = shape === 'looping-v2';
if (shape !== undefined && (!looping || mix !== 'realistic-v1')) throw Error('M7_DRIVER_SHAPE_CONFIGURATION');
const LOOP = looping ? JSON.parse(__ENV.M7_LOOPING_TEMPLATES) : null;
const RULES = v2 ? JSON.parse(__ENV.M7_LOOPING_V2_RULES) : null;
const V2_KINDS = ['loop', 'aaps', 'trio'];
const LOOPERS = [];
if (looping) for (let i = 0; i < TENANTS.length; i++) {
  const kind = TENANTS[i].loopKind;
  if (kind === null) continue;
  if (typeof kind !== 'string' || !(v2 ? V2_KINDS.includes(kind) : Object.hasOwn(LOOP.documents, kind))) throw Error('M7_DRIVER_SHAPE_CONFIGURATION');
  LOOPERS.push(i);
}
const LOOP_TX_MS = looping ? Number(__ENV.M7_LOOPING_TREATMENT_CYCLE_MS) : null;
if (looping && (!LOOPERS.length || !Number.isSafeInteger(LOOP_TX_MS) || LOOP_TX_MS < 60000)) throw Error('M7_DRIVER_SHAPE_CONFIGURATION');
if (v2 && !(Number.isSafeInteger(RULES.dsPeriod) && RULES.dsPeriod >= 1 && RULES.loopExtra[1] === RULES.dsPeriod)) throw Error('M7_DRIVER_SHAPE_CONFIGURATION');
// looping-v2 devicestatus wheel: DS_PERIOD cycles, cycle-major, each tenant's posts adjacent in tenant order.
// An entry is tenant * 4 + post (Loop: 0 and, in 7 of 20 cycles, 1; Trio: 0 suggested, 1 enacted).
const loopExtra = (i, c) => (c * RULES.loopExtra[0] + i) % RULES.loopExtra[1] < RULES.loopExtra[0];
const DS_WHEEL = v2 ? new SharedArray('looping-v2-devicestatus-wheel', () => {
  const out = [];
  for (let c = 0; c < RULES.dsPeriod; c++) for (let i = 0; i < TENANTS.length; i++) {
    const kind = TENANTS[i].loopKind;
    const posts = kind === 'trio' ? 2 : kind === 'loop' && loopExtra(i, c) ? 2 : 1;
    for (let j = 0; j < posts; j++) out.push(i * 4 + j);
  }
  return out;
}) : null;
const LOOP_SHAPES = new Set(['w_devicestatus', 'w_treatments_v3']);
// Tenants a write shape addresses: every tenant, or the looping ones under looping-v1; under looping-v2
// devicestatus iterates the wheel's slots (every tenant) and treatments the looping tenants.
const population = name => (v2 && name === 'w_devicestatus' ? DS_WHEEL.length :
  looping && LOOP_SHAPES.has(name) ? LOOPERS.length : weight);
function cycleMs(name) {
  if (mix === undefined) return ARRIVAL_CYCLE_MS;
  if (looping && name === 'w_treatments_v3') return Math.round(LOOP_TX_MS / workloadScale / writeScale);
  if (v2 && name === 'w_devicestatus') return RULES.dsPeriod * Math.round(realisticCadenceMs[name] / workloadScale / writeScale);
  const interval = realisticCadenceMs[name] * shapes[name] / workloadScale;
  return Math.round(name.startsWith('w_') ? interval / writeScale : interval);
}
// k6 durations are Go int64 nanoseconds.
if (Object.keys(shapes).some(name => !Number.isSafeInteger(cycleMs(name)) || cycleMs(name) < 1 || cycleMs(name) > 9223372036854)) {
  throw Error('M7_OFFERED_RPS_TIME_UNIT');
}
// Decision driver-sized-from-offer: the only k6 VU sizing, used by every k6 path (Compose,
// the Kubernetes native driver and k6-vu-driver.js, which imports these scenarios).
// perSecond is one operation's offered requests/s; H is the platform headroom factor. A drop
// occurs only when server latency exceeds about 5 s x H at that rate. maxVUs are created
// only when latency requires them.
export function driverVUs (perSecond, headroom) {
  return { preAllocatedVUs: Math.max(2, Math.ceil(perSecond * 0.25 * headroom)),
           maxVUs: Math.max(4, Math.ceil(perSecond * 5 * headroom)) };
}
export const DRIVER_HEADROOM = __ENV.DRIVER_HEADROOM === undefined ? 1.5 : Number(__ENV.DRIVER_HEADROOM);
if (!Number.isFinite(DRIVER_HEADROOM) || DRIVER_HEADROOM <= 0 || DRIVER_HEADROOM > 100) throw Error('M7_DRIVER_HEADROOM_RANGE');
const scenarios = {};
for (const [name, perCycle] of Object.entries(shapes)) {
  const rate = perCycle * population(name); // iterations per cycle
  scenarios[name] = {
    executor: 'constant-arrival-rate', exec: name, rate, timeUnit: cycleMs(name) + 'ms',
    duration: DURATION + 's', ...driverVUs(rate * 1000 / cycleMs(name), DRIVER_HEADROOM),
    tags: { shape: name },
  };
}
// Client mix configuration (see the header). Classes and ops are bounded: tag values come from the configuration.
const MIX_OPS = [];  // [mix_class, op]
let MIX_RANGE = [], MIX_TARGETS = [], MIX_BL_EVERY = 0, MIX_BL_LOOPS = [];
if (MIX !== null) {
  if (!v2 || MIX.v !== 1) throw Error('M7_CLIENT_MIX_CONFIGURATION');
  const finite = x => typeof x === 'number' && Number.isFinite(x) && x >= 0;
  if (MIX.v3) {
    if (!shapes.w_devicestatus || !(MIX.v3.share >= 0 && MIX.v3.share <= 1)) throw Error('M7_CLIENT_MIX_CONFIGURATION');
    for (const [op] of MIX.v3.status) MIX_OPS.push(['v3_last_modified', op]);
    for (const [op] of MIX.v3.history) MIX_OPS.push(['v3_history', op]);
  }
  if (MIX.range) {
    if (!shapes.r_status) throw Error('M7_CLIENT_MIX_CONFIGURATION');
    // Per-tenant host cadence: r_status iterations per tenant-day. An op rate above it cannot be issued by a modulus.
    const host = 86400000 / cycleMs('r_status');
    MIX_RANGE = MIX.range.map(r => {
      if (!finite(r.perDay) || !Number.isSafeInteger(r.spanDays) || !Number.isSafeInteger(r.chunks) || r.chunks < 1) throw Error('M7_CLIENT_MIX_CONFIGURATION');
      if (r.perDay > host) throw Error('M7_CLIENT_MIX_RATE');
      MIX_OPS.push(['range_read', r.op]);
      return Object.assign({}, r, {every: r.perDay === 0 ? 0 : Math.max(1, Math.round(host / r.perDay))});
    });
    if (__ENV.M7_CLIENT_MIX_TARGETS !== undefined) {
      MIX_TARGETS = JSON.parse(__ENV.M7_CLIENT_MIX_TARGETS);
      if (!Array.isArray(MIX_TARGETS) || MIX_TARGETS.some(i => !Number.isSafeInteger(i) || i < 0 || i >= TENANTS.length)) throw Error('M7_CLIENT_MIX_TARGETS');
    }
  }
  if (MIX.backlog) {
    if (!shapes.w_treatments_v3 || !finite(MIX.backlog.everySeconds) || !Number.isSafeInteger(MIX.backlog.gapCycles) || MIX.backlog.gapCycles < 1) throw Error('M7_CLIENT_MIX_CONFIGURATION');
    for (const op of ['bl_entries', 'bl_treatments', 'bl_devicestatus']) MIX_OPS.push(['backlog', op]);
    MIX_BL_LOOPS = LOOPERS.filter(i => TENANTS[i].loopKind === 'loop');
    // w_treatments_v3 runs LOOPERS.length iterations per cycleMs; one event per everySeconds.
    MIX_BL_EVERY = Math.max(1, Math.round(MIX.backlog.everySeconds * 1000 * LOOPERS.length / cycleMs('w_treatments_v3')));
  }
}
// Zero-valued thresholds make every counter appear in the summary export, including zeros.
// No per-tenant tag or threshold: per-tenant figures come from the stored rows.
const thresholds = {writes_ok:['count>=0'],writes_uncertain:['count>=0'],writes_ok_documents:['count>=0'],writes_uncertain_documents:['count>=0'],writes_refused:['count>=0'],responses_refused:['count>=0'],
  scenario_request_attempts:['count>=0'],scenario_http_responses:['count>=0'],scenario_transport_failures:['count>=0'],dropped_iterations:['count>=0']};
// k6 reads options in its initial context; other VUs skip the threshold metadata.
// Undefined __VU supports the standalone payload fixtures.
if (typeof __VU === 'undefined' || __VU === 0) {
  httpAccountingThresholds(thresholds, Object.keys(shapes));
  thresholds.m7_edit_delete_requests = ['count>=0'];
  thresholds.m7_jwt_renewal_requests = ['count>=0']; thresholds.m7_jwt_renewals = ['count>=0'];
  for (const op of ED_OPS) for (const c of ED_CLASSES) thresholds[`m7_edit_delete{op:${op},status_class:${c}}`] = ['count>=0'];
  if (MIX !== null) {
    thresholds.m7_mix_http_requests = ['count>=0'];
    for (const cls of new Set(MIX_OPS.map(([c]) => c))) {
      thresholds[`m7_mix_events{mix_class:${cls}}`] = ['count>=0']; thresholds[`m7_mix_documents{mix_class:${cls}}`] = ['count>=0'];
    }
    for (const [cls, op] of MIX_OPS) for (const c of ED_CLASSES) thresholds[`m7_mix_requests{mix_class:${cls},op:${op},status_class:${c}}`] = ['count>=0'];
  }
  for (const k of ['entries', 'devicestatus', 'treatments', ...(v2 ? ['profile'] : [])]) {
    thresholds[`writes_ok{kind:${k}}`] = ['count>=0']; thresholds[`writes_ok_documents{kind:${k}}`] = ['count>=0'];
  }
  if (v2) for (const name of LOOPING_REQUEST_SHAPES) for (const metric of ['m7_looping_requests', 'm7_looping_documents', 'm7_looping_identityless'])
    thresholds[`${metric}{request_shape:${name}}`] = ['count>=0'];
  for (const name of Object.keys(shapes)) thresholds[`http_req_duration{shape:${name}}`] = ['max>=0'];
  for (const name of Object.keys(shapes)) thresholds[`http_req_failed{shape:${name}}`] = ['rate>=0'];
}

export const options = {
  scenarios, thresholds, discardResponseBodies: true, noConnectionReuse: false,
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max', 'count'],
};

function pick () {
  if (exec.scenario.iterationInTest === 0) {
    console.log(JSON.stringify({ event: 'scenario-first-iteration', shape: exec.scenario.name, atMs: Date.now() }));
  }
  if (v2 && exec.scenario.name === 'w_devicestatus') {
    const e = DS_WHEEL[exec.scenario.iterationInTest % DS_WHEEL.length];
    const i = Math.floor(e / 4);
    return { i, t: TENANTS[i], post: e % 4 };
  }
  if (looping && LOOP_SHAPES.has(exec.scenario.name)) {
    const i = LOOPERS[exec.scenario.iterationInTest % LOOPERS.length];
    return { i, t: TENANTS[i] };
  }
  const r = exec.scenario.iterationInTest % weight;
  const i = r < HOT ? 0 : r - HOT + 1;
  return { i, t: TENANTS[i] };
}
const q = t => (t ? '&' : '?');
function get (t, path, name, responseType) {
  const httpShape = ({'GET v1 sgv count=1':'r_sgv','GET v1 devicestatus count=1':'r_devicestatus','GET v1 treatments count=10':'r_treatments','GET v1 status':'r_status'})[name];
  httpAttempts.add(1, {http_shape:httpShape});
  scenarioAttempts.add(1);
  const response = http.get(BASE + path + q(path.includes('?')) + 'token=' + t.token,
    { headers: { Host: t.host }, tags: { name }, timeout: '30s', ...(responseType === undefined ? {} : {responseType}) });
  recordHttp(httpShape, response, [200], false);
  (response.status > 0 ? scenarioResponses : scenarioTransport).add(1);
  if (response.status >= 400 && response.status < 500) responsesRefused.add(1);
  return response;
}
function write (t, kind, url, body, headers, okStatuses, name, requestShape) {
  const httpShape = ({entries:'w_sgv',devicestatus:'w_devicestatus',treatments:'w_treatments_v3',profile:'w_treatments_v3'})[kind];
  if (requestShape !== undefined) {
    const docs = Array.isArray(body) ? body : [body];
    loopingRequests.add(1, {request_shape: requestShape});
    loopingDocuments.add(docs.length, {request_shape: requestShape});
    // v1 treatments only: an API v3 create carries no identifier by design (the server computes it).
    const idless = requestShape === 'tx_loop_v1' || requestShape === 'tx_trio_v1' ?
      docs.filter(d => !LOOPING_IDENTITIES.some(k => d[k] !== undefined && d[k] !== null && d[k] !== '')).length : 0;
    loopingIdentityless.add(idless, {request_shape: requestShape});
  }
  httpAttempts.add(1, {http_shape:httpShape});
  scenarioAttempts.add(1);
  // The row becomes visible between this request starting and HTTP acceptance; the
  // collector uses this duration without comparing clocks across machines. One
  // millisecond covers the emitter clock's timestamp quantization.
  const inputStartedAt = Date.now();
  const res = http.post(url, JSON.stringify(body), { headers: Object.assign({ Host: t.host, 'Content-Type': 'application/json' }, headers),
    tags: { name }, timeout: '30s', responseType: 'text', responseCallback: http.expectedStatuses(...okStatuses) });
  recordHttp(httpShape, res, okStatuses, true);
  (res.status > 0 ? scenarioResponses : scenarioTransport).add(1);
  const tags = { kind };
  // Keep request accounting and every member of a batch. Loop and Trio can
  // send two different treatments with the same timestamp in one request.
  const documents = (Array.isArray(body) ? body : [body]).map(doc => {
    const key = kind === 'devicestatus' ? doc.created_at : kind === 'profile' ? doc.mills :
      doc.date !== undefined ? doc.date : Date.parse(doc.created_at);
    return [String(key), kind === 'treatments' ? doc.eventType : ''];
  });
  const result = classifyHttp(res, okStatuses, true);
  const at = Date.now();
  const event = {event:(kind === 'profile' ? 'm7-profile-' : 'm7-input-') + result.writeOutcome, run:RUN_ID, tenant:t.id, domain:kind,
    key:documents[0][0], documents, status:result.status, responseAtMs:at, requestToAcceptanceMs:at-inputStartedAt+1};
  if (result.writeOutcome === 'accepted') event.acceptedAtMs = at;
  console.log(JSON.stringify(event));
  if (result.writeOutcome === 'accepted') {
    writesOk.add(1, tags);
    writesOkDocuments.add(Array.isArray(body) ? body.length : 1, tags);
  }
  else if (result.writeOutcome === 'uncertain') { // may have committed
    writesUncertain.add(1, tags); writesUncertainDocuments.add(Array.isArray(body) ? body.length : 1, tags);
  }
  else writesRefused.add(1, tags);
  return res;
}

// JWT renewal (header). JWT_HELD: this VU's renewed JWTs by tenant id.
const JWT_HELD = new Map();
function jwtClaims (jwt) {
  try { return JSON.parse(encoding.b64decode(String(jwt).split('.')[1], 'rawurl', 's')); } catch (e) { return null; }
}
// When to renew: the web client's rule. A token that is not a JWT (synthetic fixtures) is never renewed.
function jwtRenewAt (jwt, receivedAt) {
  const c = jwtClaims(jwt);
  if (!c || !Number.isSafeInteger(c.exp)) return Infinity;
  const life = Number.isSafeInteger(c.iat) ? c.exp - c.iat : 28800;
  const skew = receivedAt !== undefined && Number.isSafeInteger(c.iat) ? c.iat * 1000 - receivedAt : 0;
  return c.exp * 1000 - skew - Math.min(900, life / 4) * 1000;
}
function jwtRenew (t) {
  const now = Date.now(), held = JWT_HELD.get(t.id);
  if (held && now < held.retryAt) return held.jwt;
  jwtRenewalRequests.add(1);
  const res = http.get(BASE + '/api/v2/authorization/request/' + encodeURIComponent(t.token),
    { headers: { Host: t.host, Accept: 'application/json' }, tags: { name: 'JWT renew', shape: 'jwt' }, timeout: '30s',
      responseType: 'text', responseCallback: http.expectedStatuses(200) });
  let jwt = null;
  if (res.status === 200) { try { jwt = JSON.parse(res.body).token; } catch (e) { jwt = null; } }
  if (typeof jwt !== 'string' || !jwt) { // keep what it has; try again in 30 s
    const kept = held ? held.jwt : t.jwt;
    JWT_HELD.set(t.id, { jwt: kept, renewAt: 0, receivedAt: held ? held.receivedAt : 0, retryAt: now + 30000 });
    return kept;
  }
  jwtRenewals.add(1);
  const at = Date.now();
  JWT_HELD.set(t.id, { jwt, renewAt: jwtRenewAt(jwt, at), receivedAt: at, retryAt: 0 });
  return jwt;
}
function jwtOf (t) {
  const held = JWT_HELD.get(t.id);
  return Date.now() < (held ? held.renewAt : jwtRenewAt(t.jwt)) ? (held ? held.jwt : t.jwt) : jwtRenew(t);
}
// A Bearer request refused 401: renew before the tenant's next request, at most once a minute per tenant.
function jwtRefused (t, res) {
  if (!res || res.status !== 401) return;
  const held = JWT_HELD.get(t.id);
  if (held && Date.now() - held.receivedAt < 60000) return;
  JWT_HELD.set(t.id, { jwt: held ? held.jwt : t.jwt, renewAt: 0, receivedAt: held ? held.receivedAt : 0, retryAt: held ? held.retryAt : 0 });
}
const bearer = t => ({ Authorization: 'Bearer ' + jwtOf(t) });

// The JWT exchange happened before k6 started; the markers keep the existing phase boundaries.
export function setup () {
  const atMs = Date.now();
  console.log(JSON.stringify({ event: 'jwt-setup-start', atMs, tenants: TENANTS.length, exchanges: 0 }));
  console.log(JSON.stringify({ event: 'jwt-setup-end', atMs: Date.now(), startedAtMs: atMs, tenants: TENANTS.length, exchanges: 0 }));
}

export function teardown () {
  console.log(JSON.stringify({ event: 'scenario-phase-end', atMs: Date.now() }));
}

// Current nominal arrival time, unique per scenario iteration.
const stamp = () => START + Math.floor(exec.scenario.iterationInTest * cycleMs(exec.scenario.name) / population(exec.scenario.name));
const iso = ms => new Date(ms).toISOString();

// Edit/delete share (see the header). Each call is one sequence on a throwaway row whose marker is RUN_ID + '-ed'.
// No retry and no body is read; the status class of every request is counted.
const ED_MARK = RUN_ID + '-ed';
function edRequest (t, op, method, url, body, headers) {
  const res = http.request(method, url, body === null ? null : JSON.stringify(body),
    { headers: Object.assign({ Host: t.host, 'Content-Type': 'application/json' }, headers), timeout: '30s',
      tags: { name: 'ED ' + op, shape: 'ed' }, responseCallback: http.expectedStatuses({ min: 200, max: 499 }) });
  const s = res.status, c = s === 0 ? 'transport' : s < 300 ? '2xx' : s < 500 ? '4xx' : '5xx';
  if (headers.Authorization) jwtRefused(t, res);
  editDeleteRequests.add(1);
  editDelete.add(1, { op, status_class: c });
  return s >= 200 && s < 300;
}
function editDeleteDue () { return ED_EVERY > 0 && exec.scenario.iterationInTest % ED_EVERY === ED_EVERY - 1; }
function editDeleteEntry (t, ms) {
  const d = ms + 1; // an mbg entry never shares (date, type) with the run's sgv rows
  const ok = edRequest(t, 'v1_entry_create', 'POST', BASE + '/api/v1/entries?token=' + t.token,
    [{ type: 'mbg', mbg: 100, date: d, dateString: iso(d), device: ED_MARK }], {});
  if (ok) edRequest(t, 'v1_entry_delete', 'DELETE',
    BASE + '/api/v1/entries.json?token=' + t.token + '&find[date][$in][]=' + d + '&find[type]=mbg', null, {});
}
function editDeleteTreatment (t, ms) {
  const n = Math.floor(exec.scenario.iterationInTest / ED_EVERY), d = ms + 1;
  const id = ED_MARK + '.' + t.id.slice(0, 8) + '.' + n;
  const auth = bearer(t);
  const ok = edRequest(t, 'v3_tx_create', 'POST', BASE + '/api/v3/treatments',
    { identifier: id, id, eventType: 'Note', notes: 'synthetic', date: d, created_at: iso(d), utcOffset: 0, app: 'bench', enteredBy: ED_MARK }, auth);
  if (!ok) return;
  if (n % 2 === 0) { // AAPS: PATCH then DELETE by identifier
    edRequest(t, 'v3_tx_patch', 'PATCH', BASE + '/api/v3/treatments/' + id, { notes: 'synthetic edit' }, auth);
    edRequest(t, 'v3_tx_delete', 'DELETE', BASE + '/api/v3/treatments/' + id, null, auth);
  } else { // Trio: filter-delete by the client id
    edRequest(t, 'v1_tx_delete', 'DELETE', BASE + '/api/v1/treatments.json?token=' + t.token + '&find[id][$eq]=' + id, null, {});
  }
}

// Client mix requests (header). Expected statuses cover 2xx-4xx so k6's own failure metrics stay with the scenarios.
// Never touches scenario_* or m7_http_*; no retry; k6 discards the body.
const mixClass = s => s === 0 ? 'transport' : s < 300 ? '2xx' : s < 500 ? '4xx' : '5xx';
const mixUrl = (t, path, auth) => BASE + path + (auth === 'v1-token' ? (path.includes('?') ? '&' : '?') + 'token=' + t.token : '');
const mixParams = (t, op, auth, json) => ({
  headers: Object.assign({ Host: t.host }, json ? { 'Content-Type': 'application/json' } : {}, auth === 'v3-jwt' ? bearer(t) : {}),
  timeout: '60s', tags: { name: 'MIX ' + op, shape: 'mix' }, responseCallback: http.expectedStatuses({ min: 200, max: 499 }) });
const mixCount = (cls, op, res, documents) => {
  const s = res.status;
  mixHttp.add(1);
  mixRequests.add(1, { mix_class: cls, op, status_class: mixClass(s) });
  if (documents && s >= 200 && s < 300) mixDocuments.add(documents, { mix_class: cls });
};
const mixExpand = (path, vars) => path.replace(/\{([A-Za-z]+)\}/g, (_, name) => String(vars[name]));
function mixGet (t, cls, op, path, auth, vars) {
  const res = http.request('GET', mixUrl(t, mixExpand(path, vars), auth), null, mixParams(t, op, auth, false));
  if (auth === 'v3-jwt') jwtRefused(t, res);
  mixCount(cls, op, res, 0);
}
// AAPS polling chain; the polling share is a hash of the roster index (deterministic, no per-run state).
function v3Polls (i) { return ((i * 2654435761) >>> 0) % 1000 < MIX.v3.share * 1000; }
function v3Chain (t, ms) {
  const vars = { sinceMs: ms - MIX.v3.sinceMs, limit: MIX.v3.limit };
  mixEvents.add(1, { mix_class: 'v3_last_modified' });
  for (const [op, path] of MIX.v3.status) mixGet(t, 'v3_last_modified', op, path, 'v3-jwt', vars);
  mixEvents.add(1, { mix_class: 'v3_history' });
  for (const [op, path] of MIX.v3.history) mixGet(t, 'v3_history', op, path, 'v3-jwt', vars);
}
// Range reads: op k is due on r_status iteration n when (n + 7k) % every_k == every_k - 1; event e = floor((n + 7k) / every_k)
// goes to the e-th target (the iteration's own tenant when no targets are given) and, for chunked ops, to chunk e % chunks.
function rangeReads (i) {
  const n = exec.scenario.iterationInTest, now = stamp();
  MIX_RANGE.forEach((r, k) => {
    if (r.every === 0 || (n + 7 * k) % r.every !== r.every - 1) return;
    const e = Math.floor((n + 7 * k) / r.every), t = TENANTS[MIX_TARGETS.length ? MIX_TARGETS[e % MIX_TARGETS.length] : i];
    const span = r.spanDays * 86400000, toMs = now - (e % r.chunks) * span, fromMs = toMs - span;
    mixEvents.add(1, { mix_class: 'range_read' });
    mixGet(t, 'range_read', r.op, r.path, 'v1-token', { fromMs, toMs, fromIso: iso(fromMs), toIso: iso(toMs), count: r.count });
  });
}
// Loop network-restored backlog (shapes ported from m7-joined/looping-backlog.js, Loop branch): one SGV array, one dose array
// and the first status chunk fired together, then the remaining status chunks in order. Rows carry RUN_ID + '-bl'.
function backlogBurst (i, round) {
  const t = TENANTS[i], B = MIX.backlog, mark = RUN_ID + '-bl', end = stamp(), STEP = 300000;
  const ts = Array.from({ length: B.gapCycles }, (_, k) => end - (B.gapCycles - 1 - k) * STEP + 1000 + ((i + 31 * round) % 250) * 7);
  const fill = (text, ms, id) => text.split(LOOP.placeholder).join(iso(ms)).split(LOOP.idPlaceholder).join(id);
  const sgv = (ms, k) => ({ type: 'sgv', sgv: 90 + (k * 7) % 120, date: ms, dateString: iso(ms), direction: 'Flat', device: mark,
    noise: 1, filtered: 150000, unfiltered: 150000, rssi: 100, utcOffset: 0 });
  const status = (set, ms, k) => {
    const docs = LOOP.devicestatus[set], doc = JSON.parse(fill(docs[k % docs.length], ms, ''));
    doc.device = mark; return doc;
  };
  const tx = [];
  ts.forEach((ms, k) => {
    if (((k * 2654435761 + i * 97) >>> 0) % 288 < 226) {
      const doc = JSON.parse(fill(LOOP.treatments.loop_temp_basal, ms, mark + '.' + i + '.' + round + '.' + tx.length));
      doc.enteredBy = mark; tx.push(doc);
    }
  });
  const statuses = [];
  ts.forEach((ms, k) => {
    statuses.push(status('loop', ms, k));
    if ((k * 7 + i) % 20 < 7) statuses.push(status('loop_extra', ms + 1000, k));
  });
  const request = (op, path, docs) => ({ op, docs: docs.length, req: { method: 'POST', url: mixUrl(t, path, 'v1-token'), body: JSON.stringify(docs),
    params: mixParams(t, op, 'v1-token', true) } });
  const send = reqs => {
    const out = reqs.length === 1 ? [http.request(reqs[0].req.method, reqs[0].req.url, reqs[0].req.body, reqs[0].req.params)] : http.batch(reqs.map(r => r.req));
    out.forEach((res, k) => mixCount('backlog', reqs[k].op, res, reqs[k].docs));
  };
  const parts = Array.from({ length: Math.ceil(statuses.length / B.statusChunk) }, (_, k) => statuses.slice(k * B.statusChunk, (k + 1) * B.statusChunk));
  mixEvents.add(1, { mix_class: 'backlog' });
  send([request('bl_entries', B.entries, ts.map(sgv)), request('bl_treatments', B.treatments, tx), request('bl_devicestatus', B.devicestatus, parts[0])]);
  parts.slice(1).forEach(p => send([request('bl_devicestatus', B.devicestatus, p)]));
}
function backlogDue () {
  const n = exec.scenario.iterationInTest;
  if (!MIX_BL_LOOPS.length || n % MIX_BL_EVERY !== MIX_BL_EVERY - 1) return;
  const e = Math.floor(n / MIX_BL_EVERY);
  backlogBurst(MIX_BL_LOOPS[e % MIX_BL_LOOPS.length], Math.floor(e / MIX_BL_LOOPS.length));
}

export function w_sgv () {
  const { t } = pick(); const ms = stamp();
  write(t, 'entries', BASE + '/api/v1/entries?token=' + t.token,
    [{ type: 'sgv', sgv: 80 + (ms % 120), date: ms, dateString: iso(ms), direction: 'Flat', delta: 1.2, filtered: 180000, unfiltered: 180000, rssi: 100, noise: 1, device: RUN_ID }],
    {}, [200], 'POST v1 entries');
  if (editDeleteDue()) editDeleteEntry(t, ms);
}
export function w_devicestatus () {
  const { i, t, post } = pick(); const ms = stamp(); const at = iso(ms);
  if (v2) {
    const kind = t.loopKind === null ? 'cgm' : t.loopKind;
    const set = kind === 'loop' ? (post ? 'loop_extra' : 'loop') : kind === 'trio' ? (post ? 'trio_enacted' : 'trio_suggested') : kind;
    const docs = LOOP.devicestatus[set];
    const doc = JSON.parse(docs[Math.floor(exec.scenario.iterationInTest / TENANTS.length) % docs.length].split(LOOP.placeholder).join(at));
    doc.device = RUN_ID;
    const res = write(t, 'devicestatus', BASE + '/api/v1/devicestatus?token=' + t.token, [doc], {}, [200], 'POST v1 devicestatus',
      kind === 'cgm' ? 'ds_cgm_battery' : 'ds_' + set);
    if (MIX !== null && MIX.v3 && kind === 'aaps' && post === 0 && v3Polls(i)) v3Chain(t, ms);
    return res;
  }
  if (looping) {
    const docs = LOOP.documents[t.loopKind];
    const doc = JSON.parse(docs[Math.floor(exec.scenario.iterationInTest / LOOPERS.length) % docs.length].split(LOOP.placeholder).join(at));
    doc.device = RUN_ID;
    return write(t, 'devicestatus', BASE + '/api/v1/devicestatus?token=' + t.token, [doc], {}, [200], 'POST v1 devicestatus');
  }
  write(t, 'devicestatus', BASE + '/api/v1/devicestatus?token=' + t.token,
    [{ device: RUN_ID, created_at: at, uploader: { battery: 88 },
      loop: { name: 'Loop', version: '3.4', timestamp: at, iob: { timestamp: at, iob: 1.234 }, cob: { timestamp: at, cob: 12 },
        predicted: { startDate: at, values: Array.from({ length: 72 }, (_, k) => 120 + (k % 7)) }, recommendedBolus: 0,
        enacted: { rate: 0.75, duration: 30, timestamp: at, received: true } } }],
    {}, [200], 'POST v1 devicestatus');
}
// looping-v2 treatment slot k of tenant i (round = k / looping tenants): the controller's request.
function loopingTreatment (t, i, round, ms) {
  const at = iso(ms), R = RULES;
  const id = n => RUN_ID + '.' + i + '.' + round + '.' + n;
  const make = (name, n) => {
    const doc = JSON.parse(LOOP.treatments[name].split(LOOP.placeholder).join(at).split(LOOP.idPlaceholder).join(id(n)));
    doc.enteredBy = RUN_ID;
    return doc;
  };
  if (t.loopKind === 'loop') {
    if ((round + i * 37) % R.profileEvery === 0) {
      const doc = JSON.parse(LOOP.profile.loop.split(LOOP.placeholder).join(at));
      doc.mills = ms; doc.enteredBy = RUN_ID;
      return write(t, 'profile', BASE + '/api/v1/profile?token=' + t.token, doc, {}, [200], 'POST v1 profile', 'profile_loop_v1');
    }
    const docs = [make((round * 13 + i) % R.loopIdless === 0 ? 'loop_site_change' : 'loop_temp_basal', 0)];
    if ((round * 7 + i) % R.loopTwo === 0) docs.push(make('loop_bolus', 1));
    return write(t, 'treatments', BASE + '/api/v1/treatments?token=' + t.token, docs, {}, [200], 'POST v1 treatments', 'tx_loop_v1');
  }
  if (t.loopKind === 'trio') {
    const idless = ['trio_exercise', 'trio_temp_target', 'trio_note'][(round + i) % 3];
    const docs = [make((round * 13 + i) % R.trioIdless === 0 ? idless : 'trio_temp_basal', 0)];
    if ((round * 7 + i) % R.trioTwo === 0) docs.push(make('trio_smb', 1));
    return write(t, 'treatments', BASE + '/api/v1/treatments?token=' + t.token, docs, {}, [200], 'POST v1 treatments', 'tx_trio_v1');
  }
  const doc = make((round + i) % R.aapsSmb[1] < R.aapsSmb[0] ? 'aaps_smb' : 'aaps_temp_basal', 0);
  doc.date = ms; doc.pumpId = ms;
  const res = write(t, 'treatments', BASE + '/api/v3/treatments', doc, bearer(t), [200, 201], 'POST v3 treatments', 'tx_aaps_v3');
  jwtRefused(t, res);
  return res;
}
export function w_treatments_v3 () {
  const { i, t } = pick(); const ms = stamp();
  if (v2) {
    loopingTreatment(t, i, Math.floor(exec.scenario.iterationInTest / LOOPERS.length), ms);
    if (editDeleteDue() && t.jwt) editDeleteTreatment(t, ms);
    if (MIX !== null && MIX.backlog) backlogDue();
    return;
  }
  jwtRefused(t, write(t, 'treatments', BASE + '/api/v3/treatments',
    { eventType: 'Temp Basal', duration: 30, absolute: 0.8, rate: 0.8, date: ms, created_at: iso(ms), utcOffset: 0, app: 'bench', enteredBy: RUN_ID },
    bearer(t), [200, 201], 'POST v3 treatments'));
  if (editDeleteDue()) editDeleteTreatment(t, ms);
}
export function r_sgv () { const { t } = pick(); get(t, '/api/v1/entries/sgv.json?count=1', 'GET v1 sgv count=1'); }
export function r_devicestatus () { const { t } = pick(); get(t, '/api/v1/devicestatus.json?count=1', 'GET v1 devicestatus count=1'); }
export function r_treatments () { const { t } = pick(); get(t, '/api/v1/treatments.json?count=10', 'GET v1 treatments count=10'); }
export function r_status () {
  const { i, t } = pick(); get(t, '/api/v1/status.json', 'GET v1 status');
  if (MIX !== null && MIX.range) rangeReads(i);
}

// Bounded per-shape HTTP status and outcome counters. Never retain body, URL or error text.
// classifier:begin (unit-tested by m7-joined/write-classifier.test.cjs, which evaluates this block)
// A typed storage refusal that committed nothing: HTTP 503 whose JSON body is {"error":"STORAGE_TIMEOUT"} (the PostgreSQL
// statement missed its local deadline) or {"error":"STORAGE_BUSY"} (no pooled client came free; core lib/storage/failures.js
// lists both as "PostgreSQL connection refusals that committed nothing", answered by lib/server/tenant-app/storage-unavailable.js). STORAGE_COMMIT_UNKNOWN (a lost COMMIT reply) and every other 5xx stay uncertain.
// Only the code is read from the body, nothing else is retained. The write-outcome readback (kubernetes/write_outcomes.py)
// stays the check: a refused write whose row is present is `refused-document-stored`.
const UNCOMMITTED_REFUSALS = ['STORAGE_TIMEOUT', 'STORAGE_BUSY'];
function uncommittedRefusal(response) {
  if (!response || response.status !== 503 || typeof response.body !== 'string' || response.body.length > 512) return false;
  try { const v = JSON.parse(response.body); return UNCOMMITTED_REFUSALS.includes(v && (v.error || v.code)); } catch (e) { return false; }
}
function classifyHttp(response, expected, mutation) {
  const observed = response && response.status;
  const status = Number.isInteger(observed) && (observed === 0 || observed >= 100 && observed <= 599) ? observed : 0;
  // k6 error code 1050 is its request timeout observation. Other transport causes
  // remain unknown; status 5xx says nothing about whether a mutation committed, except a typed uncommitted refusal.
  const category = status === 0 ? (response && response.error_code === 1050 ? 'timeout' : 'transport') :
    expected.includes(status) ? 'http_expected' : status >= 400 && status < 500 ? 'http_refused' :
    mutation && uncommittedRefusal(response) ? 'http_typed_refused' : 'http_unexpected';
  const writeOutcome = !mutation ? null : category === 'http_expected' ? 'accepted' :
    category === 'http_refused' || category === 'http_typed_refused' ? 'refused' : 'uncertain';
  return {status, category, writeOutcome};
}
// classifier:end
function recordHttp(shape, response, expected, mutation) {
  const value = classifyHttp(response, expected, mutation);
  httpCompleted.add(1, {http_shape:shape, status:String(value.status), category:value.category});
  if (value.writeOutcome) httpWriteOutcome.add(1, {http_shape:shape, outcome:value.writeOutcome});
  return value;
}
function httpAccountingThresholds(thresholds, selected) {
  // Only called by the existing main-context metadata guard. One bounded metric,
  // no tenant cross product, no per-VU histogram/map, no per-request log.
  for (const shape of selected) {
    thresholds[`m7_http_attempts{http_shape:${shape}}`] = ['count>=0'];
    thresholds[`m7_http_completed{http_shape:${shape}}`] = ['count>=0'];
    for (const status of [0, ...Array.from({length:500}, (_, i) => i + 100)])
      thresholds[`m7_http_completed{http_shape:${shape},status:${status}}`] = ['count>=0'];
    for (const category of ['http_expected','http_refused','http_typed_refused','http_unexpected','timeout','transport'])
      thresholds[`m7_http_completed{http_shape:${shape},category:${category}}`] = ['count>=0'];
    if (shape.startsWith('w_')) for (const outcome of ['accepted','refused','uncertain'])
      thresholds[`m7_http_write_outcome{http_shape:${shape},outcome:${outcome}}`] = ['count>=0'];
  }
}
