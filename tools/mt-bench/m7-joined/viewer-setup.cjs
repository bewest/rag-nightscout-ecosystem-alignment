// Inlined into the generated local and Kubernetes probes. The same stock
// Socket.IO callbacks and authorization exchange remain responsible for frames.
async function primeViewers(out, selection) {
  const { opensPerSecond, stallSeconds, transport, scenario } = selection;
  if (!(Number.isFinite(opensPerSecond) && opensPerSecond > 0 &&
        Number.isSafeInteger(stallSeconds) && stallSeconds > 0 &&
        ['websocket-first', 'polling'].includes(transport) &&
        ['ordinary', 'simultaneous-reconnect'].includes(scenario)))
    throw Error('M7_VIEWER_SETUP_CONFIGURATION');
  delete out.args.open;  // Only the legacy actor uses the --open millisecond interval.
  const start = performance.now();
  let lastProgress = start, stopped = false, timer;
  const progress = out.viewerSetup = {
    ...selection, requested: TOTAL, exchanged: 0, opened: 0,
    initial: { connected: 0, firstFrames: 0, transports: {} },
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
  function observe(slot, counters, tenant, socket) {
    let connected = false, received = false;
    slot.once('connect', () => {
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
        jwts[index] = await exchange(tenants[index]);
        if (!advanced()) throw Error('M7_VIEWER_SETUP_STALLED');
        progress.exchanged++;
      }
    }));
    out.exchangeMs = performance.now() - x0;
    let nextOpen = performance.now();
    for (let i = 0; i < tenants.length; i++) {
      for (let n = 0; n < viewers[i]; n++) {
        while (performance.now() < nextOpen) {
          check();
          await sleep(Math.min(2147483647, Math.ceil(nextOpen - performance.now())));
        }
        check();
        open(i, jwts[i]);
        observe(sockets.at(-1).socket, epoch, i, sockets.length - 1);
        progress.opened++;
        // Never catch up a delayed scheduler by opening a burst.
        nextOpen = performance.now() + 1000 / opensPerSecond;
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
      epoch = progress.reconnect = { connected: 0, firstFrames: 0, transports: {} };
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
