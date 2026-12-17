#!/usr/bin/env node
'use strict';
/*
 * display-settings/lab.js — screenshot matrix of Nightscout's display settings.
 *
 * Run through lab.sh, which owns the MongoDB container. Two modes:
 *
 *   matrix: node lab.js --mongo <uri> --out <dir> --matrix <file.json> --tree key=/path [--tree key=/path ...]
 *     For each combination in the matrix whose tree was given: start that tree's server with the
 *     combination's env on the shared test database, capture the main page at a desktop and a
 *     phone viewport and the Day to day report at desktop, stop the server. The data is seeded once
 *     (REST, as a client uploads) with timestamps relative to the run's start, and every page's clock
 *     is fixed at that start, so all combinations show the same chart. Writes run.json and
 *     index.html (contact sheet) into --out.
 *
 *   serve: node lab.js --mongo <uri> --out <dir> --matrix <file.json> --tree key=/path --serve <combo-id> [--port N]
 *     Seeds the data, starts the one combination's server and keeps it running until signalled.
 *
 * Synthetic data only. Exit 0 ran (failures are recorded per shot in run.json), 2 could not run.
 */
const path = require('path');
const fs = require('fs');
const net = require('net');
const crypto = require('crypto');
const { spawn, execFileSync } = require('child_process');

const argv = process.argv.slice(2);
const arg = (k, d) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : d; };
const args = (k) => argv.flatMap((v, i) => (v === k ? [argv[i + 1]] : []));
const MONGO = arg('--mongo'), OUT = arg('--out'), MATRIX = arg('--matrix'), SERVE = arg('--serve');
const NODE_BIN = process.env.NODE_BIN || process.execPath;
if (!MONGO || !OUT || !MATRIX) { console.error('need --mongo --out --matrix --tree key=/path'); process.exit(2); }
const TREES = Object.fromEntries(args('--tree').map((s) => { const i = s.indexOf('='); return [s.slice(0, i), path.resolve(s.slice(i + 1))]; }));
if (!Object.keys(TREES).length) { console.error('need at least one --tree key=/path'); process.exit(2); }

const MIN = 60000;
const SECRET = crypto.randomBytes(16).toString('hex');       // never written to disk
const SHA1 = crypto.createHash('sha1').update(SECRET).digest('hex');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const iso = (t) => new Date(t).toISOString();
const matrix = JSON.parse(fs.readFileSync(MATRIX, 'utf8'));
fs.mkdirSync(OUT, { recursive: true });

// Fixed anchor: the run's start rounded down to 5 minutes. Readings end here; pages' clocks sit 2 min after.
const T0 = Math.floor(Date.now() / (5 * MIN)) * 5 * MIN;
const PAGE_NOW = T0 + 2 * MIN;
let pageNow = PAGE_NOW;   // moved only for alarm shots (see ALARM below)

function freePort () {
  return new Promise((res, rej) => { const s = net.createServer().listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)); }); s.on('error', rej); });
}
function treeInfo (dir) {
  const git = (...a) => { try { return execFileSync('git', ['-C', dir, ...a], { encoding: 'utf8' }).trim(); } catch { return null; } };
  const bundle = path.join(dir, 'node_modules/.cache/_ns_cache/public/js/bundle.app.js');
  return { dir, head: git('rev-parse', '--short=9', 'HEAD'), branch: git('rev-parse', '--abbrev-ref', 'HEAD'),
    dirty: (git('status', '--porcelain', '--untracked-files=no') || '') !== '',
    bundleBuilt: fs.existsSync(bundle) ? fs.statSync(bundle).mtime.toISOString() : null };
}

// ---- synthetic data: 24 h of 5-minute readings ending at T0 (minutes-ago m)
function prng (seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
// Shaped readings inside the default 3 h focus window (minutes ago -> mg/dL). Each extreme is one
// reading; MARKERS names them for the line measurement.
const SHAPED = {
  170: 140, 165: 112, 160: 85, 155: 112, 150: 140,               // (a) in-range dip to 85, every reading green (80-180)
  135: 190, 130: 212, 125: 235, 120: 212, 115: 190,              // (b) high to 235, every reading yellow (180-260)
  110: 98, 105: 82, 100: 62, 95: 82, 90: 98                      // (c) low to 62, crossing from green into yellow
};
const MARKERS = [
  { id: 'a-dip-in-range', m: 160, mgdl: 85, note: 'extreme inside one colour run' },
  { id: 'b-high-warning', m: 125, mgdl: 235, note: 'extreme inside one colour run' },
  { id: 'c-low-crossing', m: 100, mgdl: 62, note: 'colour changes at this reading: run end point, exact by construction' }
];
function glucoseAt (m, rnd) {
  if (SHAPED[m] !== undefined) return SHAPED[m];
  if (m <= 40) return Math.round(112 + 6 * Math.sin(m / 9));     // in-range stretch to now
  let v = 115 + 12 * Math.sin(m / 70);
  v += 165 * Math.exp(-Math.pow((m - 14 * 60) / 45, 2));         // high, peak about 280 near 14 h ago
  v -= 68 * Math.exp(-Math.pow((m - 6 * 60) / 28, 2));          // urgent low, about 45-50 near 6 h ago
  return Math.round(v + (rnd() - 0.5) * 6);
}
function direction (d) {
  const r = d / 5; // mg/dL per minute
  if (r > 3) return 'DoubleUp'; if (r > 2) return 'SingleUp'; if (r > 1) return 'FortyFiveUp';
  if (r < -3) return 'DoubleDown'; if (r < -2) return 'SingleDown'; if (r < -1) return 'FortyFiveDown'; return 'Flat';
}
function readings () {
  const rnd = prng(20261215); const out = []; let prev = null;
  for (let m = 24 * 60; m >= 0; m -= 5) {
    const v = glucoseAt(m, rnd);
    if (m > 40 && m < 60) { prev = null; continue; }               // 20-minute gap: readings at 60 and 40 minutes ago only
    const t = T0 - m * MIN;
    out.push({ type: 'sgv', sgv: v, direction: prev === null ? 'NONE' : direction(v - prev), date: t, dateString: iso(t), device: 'synthetic://display-settings-lab' });
    prev = v;
  }
  return out;
}
// A meter (finger-stick) reading uploaded as an entry of type mbg, as a CGM uploader sends a
// calibration check: the dashboard draws it as the finger-stick marker (client.entries type 'mbg').
// The BG Check treatment below is a different object, drawn as a treatment marker.
function meterReadings () {
  const t = T0 - 80 * MIN;
  return [{ type: 'mbg', mbg: 118, date: t, dateString: iso(t), device: 'synthetic://display-settings-lab' }];
}
function treatments () {
  const at = (m) => iso(T0 - m * MIN);
  return [
    { eventType: 'Meal Bolus', created_at: at(14 * 60 + 50), carbs: 45, insulin: 4.5, enteredBy: 'synthetic-lab' },
    { eventType: 'Correction Bolus', created_at: at(14 * 60), insulin: 2, enteredBy: 'synthetic-lab' },
    { eventType: 'Carb Correction', created_at: at(6 * 60 - 10), carbs: 15, enteredBy: 'synthetic-lab' },
    { eventType: 'Meal Bolus', created_at: at(150), carbs: 30, insulin: 3, enteredBy: 'synthetic-lab' },
    { eventType: 'BG Check', created_at: at(30), glucose: 114, glucoseType: 'Finger', units: 'mg/dl', enteredBy: 'synthetic-lab' },
    { eventType: 'Note', created_at: at(20), notes: 'synthetic lab note', enteredBy: 'synthetic-lab' }
  ];
}
const profile = () => ({ defaultProfile: 'Default', startDate: '2026-01-01T00:00:00.000Z', mills: 0, units: 'mg/dl',
  store: { Default: { dia: 4, carbratio: [{ time: '00:00', value: 10, timeAsSeconds: 0 }], sens: [{ time: '00:00', value: 50, timeAsSeconds: 0 }],
    basal: [{ time: '00:00', value: 1.0, timeAsSeconds: 0 }], target_low: [{ time: '00:00', value: 100, timeAsSeconds: 0 }],
    target_high: [{ time: '00:00', value: 120, timeAsSeconds: 0 }], units: 'mg/dl', timezone: 'UTC', carbs_hr: 20, delay: 20 } } });

async function api (base, method, p, body) {
  const r = await fetch(base + p, { method, headers: { 'content-type': 'application/json', 'api-secret': SHA1 }, body: body === undefined ? undefined : JSON.stringify(body) });
  const t = await r.text();
  if (r.status >= 300) throw new Error(method + ' ' + p + ' -> ' + r.status + ' ' + t.slice(0, 200));
  try { return JSON.parse(t); } catch { return t; }
}
async function seed (base) {
  const have = await api(base, 'GET', '/api/v1/entries.json?count=1');
  if (Array.isArray(have) && have.length) return { seeded: false };
  const r = readings();
  await api(base, 'POST', '/api/v1/profile', profile());
  await api(base, 'POST', '/api/v1/entries', r.concat(meterReadings()));
  await api(base, 'POST', '/api/v1/treatments', treatments());
  return { seeded: true, readings: r.length, meterReadings: meterReadings().length, treatments: treatments().length };
}

// ---- one server per combination
const running = new Set();
function stopAll () { for (const p of running) { try { process.kill(-p.pid, 'SIGTERM'); } catch { /* gone */ } } running.clear(); }
process.on('exit', stopAll);
for (const s of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(s, () => { stopAll(); process.exit(130); });

async function startServer (combo, port, logf) {
  const dir = TREES[combo.tree];
  const env = { PATH: path.dirname(NODE_BIN) + ':' + process.env.PATH, HOME: process.env.HOME,
    MONGODB_URI: MONGO, API_SECRET: SECRET, PORT: String(port), HOSTNAME: '127.0.0.1', INSECURE_USE_HTTP: 'true',
    AUTH_DEFAULT_ROLES: 'readable', DISPLAY_UNITS: 'mg/dl', TZ: 'UTC', ENABLE: 'careportal', ...(matrix.env || {}), ...(combo.env || {}) };
  const fd = fs.openSync(logf, 'w');
  const p = spawn(NODE_BIN, ['lib/server/server.js'], { cwd: dir, env, detached: true, stdio: ['ignore', fd, fd] });
  running.add(p);
  const base = 'http://127.0.0.1:' + port;
  let exited = null; p.on('exit', (c) => { exited = c; running.delete(p); });
  for (let i = 0; i < 360; i++) {
    if (exited !== null) throw new Error('server exited ' + exited + '; see ' + logf);
    try { if ((await fetch(base + '/api/v1/status.json')).ok) return { p, base }; } catch { /* starting */ }
    await sleep(500);
  }
  throw new Error('server did not answer in 180 s; see ' + logf);
}
async function stopServer (p) {
  try { process.kill(-p.pid, 'SIGTERM'); } catch { return; }
  for (let i = 0; i < 40 && running.has(p); i++) await sleep(250);
  if (running.has(p)) { try { process.kill(-p.pid, 'SIGKILL'); } catch { /* gone */ } running.delete(p); }
}

// Seed through a boot of its own: a server that starts on an empty database serves the readings
// only after its next data reload, so every captured server starts on the seeded database.
async function seedOnce (combo, port) {
  const { p, base } = await startServer(combo, port, path.join(OUT, 'seed.server.log'));
  try { const s = await seed(base); console.log('seed', JSON.stringify(s)); return s; } finally { await stopServer(p); }
}

// ---- capture
const VIEWPORTS = {
  desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
  phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
};
const ymd = (t) => new Date(t).toISOString().slice(0, 10);

async function withPage (browser, vp, fn) {
  const ctx = await browser.newContext({ ...VIEWPORTS[vp], timezoneId: 'UTC', locale: 'en-US', serviceWorkers: 'block' });
  const page = await ctx.newPage();
  const errors = []; page.on('pageerror', (e) => errors.push(String(e).slice(0, 300)));
  await page.clock.setFixedTime(new Date(pageNow));
  try { return { ...(await fn(page)), errors }; } finally { await ctx.close(); }
}
async function shotMain (browser, base, vp, file, rangeHours) {
  return withPage(browser, vp, async (page) => {
    await page.goto(base + '/', { waitUntil: 'load' });
    await page.waitForFunction(() => {
      const dots = document.querySelectorAll('circle.entry-dot').length, trace = document.querySelectorAll('path.modern-trace').length;
      const bg = document.querySelector('.bgStatus .currentBG, .currentBG');
      return (dots + trace) > 0 && bg && /\d/.test(bg.textContent);
    }, null, { timeout: 60000 });
    let rangeHow = null;
    if (rangeHours) {
      // as a user would: click the page's own "Hours" control (ul.focus-range li[data-hours=N])
      const li = page.locator('.focus-range li[data-hours="' + rangeHours + '"]').first();
      await li.click();
      rangeHow = 'clicked .focus-range li[data-hours=' + rangeHours + ']';
    }
    await page.waitForTimeout(2500);  // transitions settle
    const seen = await page.evaluate(() => ({
      dots: document.querySelectorAll('circle.entry-dot').length,
      selectedRange: (document.querySelector('.focus-range li.selected') || {}).textContent || null,
      // fill colours of every sensor-reading dot that is drawn (non-zero opacity and radius, not transparent),
      // over all readings, not only those inside the visible window: {colour: count}
      dotFills: Array.from(document.querySelectorAll('circle.entry-dot')).filter((c) => c.__data__ && c.__data__.type === 'sgv').reduce((acc, c) => {
        const st = getComputedStyle(c);
        if (Number(st.opacity) * Number(st.fillOpacity) === 0 || Number(c.getAttribute('r')) === 0 || st.display === 'none' || st.fill === 'none' || st.fill === 'rgba(0, 0, 0, 0)') return acc;
        acc[st.fill] = (acc[st.fill] || 0) + 1; return acc;
      }, {}),
      // urgent readings drawn as dots, and the rings (circle.urgent-cue) drawn around urgent readings: {stroke: count}
      urgentReadings: Array.from(document.querySelectorAll('circle.entry-dot')).filter((c) => c.__data__ && c.__data__.type === 'sgv' && c.__data__.range === 'urgent').length,
      rings: Array.from(document.querySelectorAll('circle.urgent-cue')).reduce((acc, c) => {
        const st = getComputedStyle(c);
        if (Number(st.opacity) === 0 || st.display === 'none' || st.stroke === 'none' || Number(c.getAttribute('r')) === 0) return acc;
        acc[st.stroke] = (acc[st.stroke] || 0) + 1; return acc;
      }, {}),
      // the finger-stick BG check marker(s): fill, stroke, radius
      mbg: Array.from(document.querySelectorAll('circle.entry-dot')).filter((c) => c.__data__ && c.__data__.type === 'mbg')
        .map((c) => { const st = getComputedStyle(c); return { fill: st.fill, stroke: st.stroke, r: Number(c.getAttribute('r')) }; }),
      // the BG Check treatment marker(s) (circle.treatment-dot with glucose): fill, stroke
      bgCheckTreatment: Array.from(document.querySelectorAll('circle.treatment-dot')).filter((c) => c.__data__ && c.__data__.glucose)
        .map((c) => { const st = getComputedStyle(c); return { fill: st.fill, stroke: st.stroke, r: Number(c.getAttribute('r')) }; }),
      traces: document.querySelectorAll('path.modern-trace').length,
      traceLabel: (document.querySelector('.modern-trace-label') || {}).textContent || null,
      htmlClass: document.documentElement.className,
      currentBG: (document.querySelector('.currentBG') || {}).textContent || null
    }));
    const lineFit = await page.evaluate(measureLine, MARKERS.map((k) => ({ ...k, mills: T0 - k.m * MIN })));
    const dotSize = await page.evaluate(measureDots);
    dotSize.rangeHow = rangeHow;
    Object.assign(dotSize, expectedDots(dotSize));
    await page.screenshot({ path: file });
    const warnPill = await page.evaluate(measureWarnPill);   // after the shot: it may add a class
    return { seen, lineFit, dotSize, warnPill };
  });
}

// For each marker reading: its dot's centre and the drawn line's y at the same x, both in screen
// pixels (getScreenCTM), from paths sampled every 0.25 px of length. distancePx = |line y - reading y|.
// null when the page draws no line (path.modern-trace).
function measureLine (markers) {
  const paths = Array.from(document.querySelectorAll('path.modern-trace'));
  if (!paths.length) return null;
  const dots = Array.from(document.querySelectorAll('circle.entry-dot'));
  // The context chart draws path.modern-trace too, at the same screen x: sample only the paths
  // drawn in the dot's own chart (the group holding both the dot and g.modern-lines).
  const sample = (ps) => {
    const out = [];
    for (const p of ps) {
      const len = p.getTotalLength(), ctm = p.getScreenCTM();
      for (let l = 0; l <= len; l += 0.25) { const q = p.getPointAtLength(l); out.push({ x: ctm.a * q.x + ctm.c * q.y + ctm.e, y: ctm.b * q.x + ctm.d * q.y + ctm.f }); }
    }
    return out;
  };
  return markers.map((k) => {
    const c = dots.find((d) => d.__data__ && d.__data__.mills === k.mills);
    if (!c) return { id: k.id, mgdl: k.mgdl, error: 'no dot for reading' };
    const samples = sample(paths.filter((p) => { const g = p.closest('g.modern-lines'); return g && g.parentNode.contains(c); }));
    const ctm = c.getScreenCTM(), cx = Number(c.getAttribute('cx')), cy = Number(c.getAttribute('cy'));
    const x = ctm.a * cx + ctm.c * cy + ctm.e, y = ctm.b * cx + ctm.d * cy + ctm.f;
    let best = null;
    for (const q of samples) { const dx = Math.abs(q.x - x); if (!best || dx < best.dx) best = { dx, y: q.y }; }
    const r = (v) => Math.round(v * 100) / 100;
    return { id: k.id, mgdl: k.mgdl, readingY: r(y), lineY: best ? r(best.y) : null, xOffsetPx: best ? r(best.dx) : null,
      distancePx: best && best.dx <= 1 ? r(Math.abs(best.y - y)) : null };
  });
}
// Rendered reading-dot sizes. The chart width is #chartContainer's width less 24 px on the
// responsive page (lib/client/chart.js), the focus range is the selected range, and the screen
// diameter is 2 r times the dot's screen scale (getScreenCTM). Ordinary readings exclude the
// latest one, which is drawn larger.
function measureDots () {
  const html = document.documentElement.classList;
  const responsive = !html.contains('theme-2014');
  const cont = document.getElementById('chartContainer');
  const chartWidth = cont ? Math.max(0, cont.getBoundingClientRect().width - (responsive ? 24 : 0)) : null;
  const sel = document.querySelector('.focus-range li.selected');
  const rangeHours = sel ? Number(sel.getAttribute('data-hours')) : null;
  const sgv = Array.from(document.querySelectorAll('circle.entry-dot')).filter((c) => c.__data__ && c.__data__.type === 'sgv' && c.__data__.color !== 'transparent');
  const latestMills = Math.max(...sgv.map((c) => c.__data__.mills));
  const r2 = (v) => Math.round(v * 100) / 100;
  const diam = (c) => r2(2 * Number(c.getAttribute('r')) * c.getScreenCTM().a);
  const hist = {};
  for (const c of sgv) if (c.__data__.mills !== latestMills) { const d = diam(c); hist[d] = (hist[d] || 0) + 1; }
  const latest = sgv.find((c) => c.__data__.mills === latestMills);
  const readings = html.contains('readings-line') ? 'line' : html.contains('readings-both') ? 'both' : 'dots';
  return { responsive, readings, chartWidth: chartWidth === null ? null : r2(chartWidth), rangeHours, diametersPx: hist, latestDiameterPx: latest ? diam(latest) : null };
}
// The rule as specified (lib/client/reading-dots.js header), computed here independently:
// pitch = chartWidth x 5 min / range; diameter = clamp(6.5 + 0.3 (pitch - 10), 6.5, 13), tapering
// linearly to 4.5 at pitch 2.5 from 6.5 at 4.5; both = 0.6x; latest = full + 3 px (radius + 1.5).
function expectedDots (m) {
  if (!m.responsive || !m.chartWidth || !m.rangeHours) return { pitchPx: null, expectedDiameterPx: null, expectedLatestPx: null };
  const pitch = m.chartWidth * 5 / (m.rangeHours * 60);
  let d;
  if (pitch <= 2.5) d = 4.5;
  else if (pitch < 4.5) d = 4.5 + (pitch - 2.5) / 2 * 2;
  else d = Math.min(13, Math.max(6.5, 6.5 + 0.3 * (pitch - 10)));
  const ord = m.readings === 'line' ? 2.6 : m.readings === 'both' ? 0.6 * d : d;
  const r2 = (v) => Math.round(v * 100) / 100;
  const measured = Object.keys(m.diametersPx).map(Number);
  return { pitchPx: r2(pitch), fullDiameterPx: r2(d), expectedDiameterPx: r2(ord), expectedLatestPx: r2(Math.max(9, d + 3)),
    diameterMatches: measured.length === 1 && Math.abs(measured[0] - ord) < 0.02 && Math.abs(m.latestDiameterPx - Math.max(9, d + 3)) < 0.02 };
}
// Warning pill border on the responsive page. A real .pill.warn if the page has one; otherwise
// the class is added to the first ordinary pill (not direction or rawbg) to read what the CSS
// gives it. Expected: the palette's warning colour under high-contrast, #5b4c20 otherwise.
function measureWarnPill () {
  const sel = '.modern-dashboard .pill.warn:not(.direction):not(.rawbg)';
  const real = Array.from(document.querySelectorAll(sel));
  if (real.length) return { source: 'page', count: real.length, borderColor: getComputedStyle(real[0]).borderTopColor };
  const p = document.querySelector('.modern-dashboard .pill:not(.direction):not(.rawbg)');
  if (!p) return { source: 'none' };
  const before = getComputedStyle(p).borderTopColor;
  p.classList.add('warn');
  const after = getComputedStyle(p).borderTopColor;
  p.classList.remove('warn');
  return { source: 'class added to one pill after the shot', pill: (p.className || '').replace(/\s+/g, ' '), borderBefore: before, borderColor: after };
}
// The settings drawer, scrolled to the display-setting groups (Theme, Palette, Show readings as).
async function shotDrawer (browser, base, file) {
  return withPage(browser, 'desktop', async (page) => {
    await page.goto(base + '/', { waitUntil: 'load' });
    await page.waitForFunction(() => document.querySelectorAll('circle.entry-dot, path.modern-trace').length > 0, null, { timeout: 60000 });
    await page.locator('#drawerToggle').click();
    await page.locator('#drawer').waitFor({ state: 'visible', timeout: 15000 });
    const group = page.locator('#drawer dt', { hasText: /^Theme$/ });
    await group.waitFor({ timeout: 15000 });
    await page.waitForTimeout(800);
    // scroll the group to the top of the drawer's scrolling area, leaving room under its sticky title
    await group.evaluate((el) => {
      el.scrollIntoView({ block: 'start' });
      let p = el.parentElement; while (p && !(p.scrollHeight > p.clientHeight && /auto|scroll/.test(getComputedStyle(p).overflowY))) p = p.parentElement;
      if (p) p.scrollTop = Math.max(0, p.scrollTop - 90);
    });
    await page.waitForTimeout(500);
    const seen = await page.evaluate(() => ({ checked: Array.from(document.querySelectorAll('#drawer input[type=radio]:checked'))
      .filter((i) => /^(theme|palette|readings)-browser$/.test(i.name)).map((i) => i.name.replace('-browser', '') + '=' + i.value) }));
    await page.screenshot({ path: file });
    return { seen };
  });
}

// ALARM: the alarm shots need the latest reading to be urgent and fresh to the server (simplealarms
// only alarms on a reading less than 10 minutes old by server time), so one urgent-low reading is
// uploaded at the real time once, before the first alarm combination, and those pages' clocks sit
// one minute after it. The alarm combinations run last; their chart is shifted by the run's length.
const ALARM_MGDL = 48;
let alarmMills = null;
async function addAlarmReading (base) {
  if (alarmMills) return;
  alarmMills = Math.floor((Date.now() - 30000) / 1000) * 1000;
  await api(base, 'POST', '/api/v1/entries', [{ type: 'sgv', sgv: ALARM_MGDL, direction: 'SingleDown', date: alarmMills, dateString: iso(alarmMills), device: 'synthetic://display-settings-lab' }]);
  pageNow = alarmMills + MIN;
}
async function shotAlarm (browser, base, vp, file) {
  return withPage(browser, vp, async (page) => {
    await page.goto(base + '/', { waitUntil: 'load' });
    await page.waitForFunction(() => document.querySelector('.alarming.urgent'), null, { timeout: 90000 });
    await page.waitForTimeout(2500);
    const seen = await page.evaluate(() => {
      const bg = document.querySelector('.currentBG'); const cs = bg && getComputedStyle(bg);
      const rings = Array.from(document.querySelectorAll('circle.urgent-cue')).reduce((acc, c) => { const s = getComputedStyle(c); acc[s.stroke] = (acc[s.stroke] || 0) + 1; return acc; }, {});
      return { currentBG: bg && bg.textContent, currentBGColor: cs && cs.color, alarmClass: (document.querySelector('.alarming') || {}).className || null, htmlClass: document.documentElement.className, rings };
    });
    await page.screenshot({ path: file });
    return { seen };
  });
}

async function shotReport (browser, base, file) {
  return withPage(browser, 'desktop', async (page) => {
    await page.goto(base + '/report/', { waitUntil: 'load' });
    await page.waitForFunction(() => window.$ && window.$('#rp_show').is(':visible') && window.$.active === 0, null, { timeout: 60000 });
    await page.locator('#daytoday').click();
    await page.locator('#rp_from').fill(ymd(PAGE_NOW - 24 * 3600000));
    await page.locator('#rp_to').fill(ymd(PAGE_NOW));
    await page.locator('#rp_show').click();
    await page.locator('#daytodaycharts svg').first().waitFor({ timeout: 60000 });
    await page.waitForFunction(() => window.$.active === 0 && window.$('#rp_show').is(':visible'), null, { timeout: 60000 });
    await page.waitForTimeout(1500);
    const seen = await page.evaluate(() => ({ charts: document.querySelectorAll('#daytodaycharts svg').length,
      traceLabel: (document.querySelector('.daytoday-trace-label') || {}).textContent || null, htmlClass: document.documentElement.className }));
    await page.screenshot({ path: file, fullPage: true });
    return { seen };
  });
}

// Per combination and shot, the measured values only (run.json keeps everything).
function measurements (run) {
  const pick = (sh) => {
    if (!sh || sh.error) return sh ? { error: sh.error } : undefined;
    const s = sh.seen || {}; const out = {};
    for (const k of ['dotFills', 'urgentReadings', 'rings', 'mbg', 'bgCheckTreatment', 'traces', 'htmlClass', 'currentBG', 'currentBGColor', 'alarmClass', 'checked', 'selectedRange']) if (s[k] !== undefined) out[k] = s[k];
    if (sh.lineFit !== undefined) out.lineFit = sh.lineFit && Object.fromEntries(sh.lineFit.map((f) => [f.id, f.distancePx]));
    if (sh.dotSize) out.dotSize = sh.dotSize;
    if (sh.warnPill) out.warnPill = sh.warnPill;
    return out;
  };
  return { runId: run.runId, trees: run.trees, mongo: run.mongoVersion, node: run.node, playwright: run.playwright,
    combos: run.combos.map((c) => ({ id: c.id, env: c.env, rangeHours: c.rangeHours, ...Object.fromEntries(Object.entries(c.shots).map(([k, sh]) => [k, pick(sh)])) })) };
}

function contactSheet (run) {
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const rows = run.combos.map((c) => {
    const env = Object.entries(c.env || {}).map(([k, v]) => k + '=' + v).join(' ') || '(defaults)';
    const t = run.trees[c.tree] || {};
    const cell = (s) => s && s.file ? `<a href="${esc(s.file)}"><img src="${esc(s.file)}" loading="lazy"></a>${s.error ? '<div class="err">' + esc(s.error) + '</div>' : ''}${s.lineFit ? '<div class="fit">line to reading, px: ' + s.lineFit.map((f) => esc(f.id) + ' (' + f.mgdl + ') <b>' + (f.distancePx === null ? esc(f.error || 'no line at x') : f.distancePx) + '</b>').join('; ') + '</div>' : ''}${s.dotSize && s.dotSize.expectedDiameterPx !== null ? '<div class="fit">dot Ø px: measured ' + esc(Object.keys(s.dotSize.diametersPx).join('/')) + ' (latest ' + s.dotSize.latestDiameterPx + '), expected ' + s.dotSize.expectedDiameterPx + ' (latest ' + s.dotSize.expectedLatestPx + '); width ' + s.dotSize.chartWidth + ', ' + s.dotSize.rangeHours + ' h, pitch ' + s.dotSize.pitchPx + '</div>' : ''}${s.seen ? '<div class="seen">' + esc(JSON.stringify(s.seen)) + '</div>' : ''}`
      : `<div class="err">${esc((s && s.error) || 'not run')}</div>`;
    return `<tr><th><div class="id">${esc(c.id)}</div><div class="env">${esc(env)}</div><div class="tree">${esc(c.tree)}: ${esc(t.branch || '')} ${esc(t.head || '')}</div>${c.note ? '<div class="note">' + esc(c.note) + '</div>' : ''}</th>
<td>${cell(c.shots.desktop || c.shots.drawer)}</td><td>${c.shots.phone ? cell(c.shots.phone) : ''}</td><td>${c.shots.report ? cell(c.shots.report) : ''}</td></tr>`;
  }).join('\n');
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><title>Display settings lab ${esc(run.runId)}</title>
<style>body{font:14px system-ui,sans-serif;margin:16px;background:#f4f4f4}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:6px;vertical-align:top;background:#fff}
th{text-align:left;width:220px}.id{font-weight:700}.env{font-family:monospace;margin:4px 0}.tree,.note{color:#555;font-weight:400}.seen{font:11px monospace;color:#666;max-width:420px;word-break:break-all}
.fit{font:12px monospace;margin:4px 0;max-width:420px}.err{color:#b00020;font-weight:700}img{max-width:420px;max-height:420px;display:block}</style></head><body>
<h1>Display settings lab — ${esc(run.matrix)}</h1>
<p>Run <code>${esc(run.runId)}</code>. Synthetic data, 24 h of 5-minute readings ending ${esc(iso(run.t0))}; every page's clock fixed at ${esc(iso(run.pageNow))} (UTC).
${run.alarmMills ? 'Alarm rows: one ' + ALARM_MGDL + ' mg/dL reading uploaded at ' + esc(iso(run.alarmMills)) + ', those pages\' clocks one minute later. ' : ''}Drawer rows: the settings drawer (desktop column). MongoDB ${esc(run.mongoVersion || '?')}, Node ${esc(run.node)}, Playwright ${esc(run.playwright)}. Columns: main page at 1440×900, main page at 390×844 (phone), Day to day report (desktop, full page).</p>
<p>Data: high near 14 h ago, urgent low near 6 h ago; in the 3 h window (a) an in-range dip to 85 mg/dL at 160 min ago, (b) a high to 235 at 125 min ago, both inside one colour run, (c) a low to 62 at 100 min ago where the colour changes; a 20-minute gap from 60 to 40 min ago, in range since. "line to reading" is the vertical distance in screen pixels between each extreme reading and the drawn line at its x. Thresholds are the defaults (55/80/180/260).</p>
<table><tr><th>combination</th><th>desktop</th><th>phone</th><th>Day to day</th></tr>
${rows}</table></body></html>`;
}

async function main () {
  const trees = Object.fromEntries(Object.entries(TREES).map(([k, d]) => [k, treeInfo(d)]));
  const only = process.env.LAB_ONLY ? process.env.LAB_ONLY.split(',') : null;   // run a subset by id
  const combos = (matrix.combos || []).filter((c) => TREES[c.tree] && (!only || only.includes(c.id)))
    .sort((a, b) => (a.scenario === 'alarm') - (b.scenario === 'alarm'));   // alarm combinations last
  const skipped = (matrix.combos || []).filter((c) => !TREES[c.tree]).map((c) => c.id);
  const pwFrom = process.env.PLAYWRIGHT_FROM || TREES[combos[0] ? combos[0].tree : Object.keys(TREES)[0]];
  const pw = require(require.resolve('playwright-core', { paths: [pwFrom] }));
  const pwVersion = require(require.resolve('playwright-core/package.json', { paths: [pwFrom] })).version;
  const nodeVersion = execFileSync(NODE_BIN, ['-v'], { encoding: 'utf8' }).trim();
  console.log('node', nodeVersion, 'playwright-core', pwVersion, 'from', pwFrom);
  for (const [k, t] of Object.entries(trees)) console.log('tree', k, t.branch, t.head, t.dirty ? '(dirty)' : '', 'bundle built', t.bundleBuilt);

  if (SERVE) {
    const combo = (matrix.combos || []).find((c) => c.id === SERVE);
    if (!combo || !TREES[combo.tree]) { console.error('no combination ' + SERVE + ' with a given tree'); process.exit(2); }
    const port = Number(arg('--port', 0)) || await freePort();
    await seedOnce(combo, port);
    const { p } = await startServer(combo, port, path.join(OUT, 'live-' + combo.id + '.server.log'));
    console.log('LIVE ' + combo.id + ' http://localhost:' + port + ' server pid ' + p.pid + ' (lab.js pid ' + process.pid + ')');
    await new Promise((res) => p.on('exit', res));
    console.error('server exited'); process.exit(1);
  }

  const run = { runId: path.basename(OUT), matrix: matrix.name || path.basename(MATRIX), t0: T0, pageNow: PAGE_NOW,
    mongoVersion: process.env.MONGO_VERSION || null, node: nodeVersion, playwright: pwVersion, trees, skipped, combos: [] };
  if (skipped.length) console.log('skipped (tree not given):', skipped.join(' '));
  if (combos.length) run.seed = await seedOnce(combos[0], await freePort());
  const browser = await pw.chromium.launch();
  try {
    for (const combo of combos) {
      const rec = { ...combo, shotKinds: combo.shots || null, shots: {} }; run.combos.push(rec);
      console.log('==', combo.id, JSON.stringify(combo.env || {}));
      let srv = null;
      try {
        srv = await startServer(combo, await freePort(), path.join(OUT, combo.id + '.server.log'));
        if (combo.scenario === 'alarm') await addAlarmReading(srv.base);
        const kinds = combo.scenario === 'alarm'
          ? { desktop: (f) => shotAlarm(browser, srv.base, 'desktop', f), phone: (f) => shotAlarm(browser, srv.base, 'phone', f) }
          : { desktop: (f) => shotMain(browser, srv.base, 'desktop', f, combo.rangeHours), phone: (f) => shotMain(browser, srv.base, 'phone', f, combo.rangeHours),
            report: (f) => shotReport(browser, srv.base, f), drawer: (f) => shotDrawer(browser, srv.base, f) };
        for (const [k, fn] of Object.entries(kinds).filter(([k]) => (combo.shots || Object.keys(kinds)).includes(k) && (combo.shots || k !== 'drawer'))) {
          const file = combo.id + '-' + k + '.png';
          try { rec.shots[k] = { file, ...(await fn(path.join(OUT, file))) }; console.log('  ', k, 'ok', JSON.stringify(rec.shots[k].seen)); } catch (e) {
            rec.shots[k] = { error: String(e.message || e).split('\n')[0].slice(0, 300) }; console.log('  ', k, 'FAILED', rec.shots[k].error);
          }
        }
      } catch (e) {
        rec.error = String(e.message || e); console.log('  could not run:', rec.error);
        for (const k of combo.shots || ['desktop', 'phone', 'report']) rec.shots[k] = rec.shots[k] || { error: rec.error };
      } finally { if (srv) await stopServer(srv.p); }
      for (const k of ['desktop', 'phone']) { const f = rec.shots[k] && rec.shots[k].lineFit; if (f) console.log('  ', k, 'line to reading px:', f.map((x) => x.id + '=' + x.distancePx).join(' ')); }
    }
  } finally { await browser.close(); }
  run.alarmMills = alarmMills;
  fs.writeFileSync(path.join(OUT, 'run.json'), JSON.stringify(run, null, 2));
  fs.writeFileSync(path.join(OUT, 'index.html'), contactSheet(run));
  fs.writeFileSync(path.join(OUT, 'measurements.json'), JSON.stringify(measurements(run), null, 1));
  // the numbered set named in the matrix ("numbered": [[name, combo id, shot kind], ...]) into OUT/numbered/
  if (matrix.numbered) {
    const dir = path.join(OUT, 'numbered'); fs.mkdirSync(dir, { recursive: true });
    for (const [name, id, kind] of matrix.numbered) {
      const c = run.combos.find((x) => x.id === id); const sh = c && c.shots[kind];
      if (sh && sh.file && !sh.error) fs.copyFileSync(path.join(OUT, sh.file), path.join(dir, name + '.png'));
      else console.log('numbered: missing', name, id, kind);
    }
  }
  const failed = run.combos.flatMap((c) => Object.entries(c.shots).filter(([, s]) => s.error).map(([k]) => c.id + ':' + k));
  console.log('contact sheet', path.join(OUT, 'index.html'), failed.length ? 'FAILED: ' + failed.join(' ') : 'all shots taken');
}
main().catch((e) => { console.error(e); process.exit(2); });
