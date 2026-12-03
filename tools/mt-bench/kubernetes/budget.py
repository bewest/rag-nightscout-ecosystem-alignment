"""Every time and size budget of a capacity point, derived from the plan and checked before anything is paid for.

A point's native work grant is the sum of what its plan asks the harness to do:

    attach + catch-up deadline + viewer prime + JWT setup + load + drain + export

and a case that seeds its own history adds the seed's writes and its verification (`seed(profile)`).

`point(profile)` returns each component with the input it came from, `grant(...)` sums the points and the
platform setup allowance, and `refusals(...)` names every way the grant cannot be honoured (a point's load would
start after the fixture stops being eligible; it is longer than the controller's window; the authored JWT window is shorter
than the exchange needs; one viewer source cannot hold the sockets). Nothing here reads a cluster.

The measured inputs below came from the paid Candidate 5 ladder of 2026-11-24 (reproduced there, read here);
each is a planning rate, not a product limit. A plan may override the catch-up deadline and windows, the
JWT concurrency and the export allowance; the 24 h fixture staleness bound and the
catch-up gate's 30 s confirmation window (decision catchup-gate-short-confirmation, 2026-11-25; 300 s before)
are product-semantics inputs (populated_history.MAX_STALE_4W_MS, catchup_gate.DEFAULTS) and are only read here.
The grant carries the gate's whole deadline; the window and poll interval are recorded beside it as its input.
"""
import math
import os
import shutil

# 5,000 exchanges took 152.45 s at concurrency 16: 0.488 s of one slot per exchange. Nothing above 16 is measured,
# so a higher setting is budgeted as 16.
JWT_EXCHANGE_SLOT_SECONDS = 0.488
JWT_MEASURED_CONCURRENCY = 16
JWT_TARGET_SECONDS = 150
# Planning rate for the viewer prime grant: the slowest measured prime, 26,000 sockets in 838.9 s on the local 10k
# rehearsal (2026-11-25, under the retired 50 opens/s pacing). The probe now keeps a bounded number of handshakes in
# flight (viewer_plan.HANDSHAKES_IN_FLIGHT) and has no rate; a grant is a ceiling, not a wait.
VIEWER_PRIME_SOCKETS_PER_SECOND = 26000 / 838.9
MARGIN = 1.25
# prepare + observe, the bounded SQL capture (120 s) and the access witness (65 s): attach.py's steps before load.
ATTACH_SECONDS = 240
# Storage capture, write reconciliation, scoring and the artifact export after the drain. Not measured apart from
# the rest of a point; an explicit `phases.exportSeconds` replaces it.
EXPORT_SECONDS = 300
# One Linux source address reaches one destination address:port over at most its ephemeral port range; closing
# sockets linger in TIME_WAIT (5,834 beside 26,508 established at 10k), so a source is planned to 60% of the range.
DEFAULT_PORT_RANGE = (32768, 60999)
PORT_FRACTION = 0.6
VIEWER_SOCKETS_PER_SOURCE = 15000
# AF_UNIX socket paths are limited to 108 bytes; the tools append names under TMPDIR.
TMPDIR_MAX = 60
# A case that seeds its own history. One run, storage case sp-cand-60d-b (2026-11-24, 8 tenants, 60 days,
# reproduced from its retained file times): 405,181 documents replayed through the API in 3,659 s, with four
# cohort sealing Jobs and nine allocation captures inside that time; the full logical census of the same rows
# then took 334 s. Planning rates of that corpus on that cluster, not product limits.
SEED_REPLAY_DOCUMENTS_PER_SECOND = 405181 / 3659
SEED_CENSUS_DOCUMENTS_PER_SECOND = 405181 / 334
# Two passes (before and after the writes) of four statements, each a per-tenant range on an existing index.
# An allowance: both passes took 1.0 s on a 405,168-row local PostgreSQL 16 copy with the same time indexes
# (reproduced, 2026-11-25); not yet timed through kubectl exec on the product schema.
SEED_WITNESS_SECONDS = 60
SEED_REPLAY_WRITER = 'api-replay-v1'


class Refused(ValueError):
    pass


def jwt_concurrency(tenants):
    """The bounded default: enough slots to finish in JWT_TARGET_SECONDS, never above the measured ceiling."""
    return max(1, min(JWT_MEASURED_CONCURRENCY, math.ceil(tenants * JWT_EXCHANGE_SLOT_SECONDS / JWT_TARGET_SECONDS)))


def jwt_seconds(tenants, concurrency):
    return math.ceil(MARGIN * tenants * JWT_EXCHANGE_SLOT_SECONDS / min(concurrency, JWT_MEASURED_CONCURRENCY))


def viewer_sockets(workload, tenants):
    import viewer_plan
    return viewer_plan.total({'cadence': workload, 'tenants': tenants})


def viewer_prime_seconds(sockets):
    return math.ceil(sockets / VIEWER_PRIME_SOCKETS_PER_SECOND)


def viewer_shards(sockets):
    return max(1, math.ceil(sockets / VIEWER_SOCKETS_PER_SOURCE))


def effective(workload, tenants):
    """The workload with its derived defaults filled in: JWT concurrency and the JWT setup window."""
    value = dict(workload)
    value.setdefault('jwtSetupConcurrency', jwt_concurrency(tenants))
    value.setdefault('setupSeconds', jwt_seconds(tenants, value['jwtSetupConcurrency']))
    return value


def point(profile):
    """One point's components in seconds, each beside the plan input it was derived from."""
    import catchup_gate
    import workload_runtime
    workload = profile['workload']
    phases = profile.get('phases', {})
    tenants = profile['population'].get('ordinaryRosterTenants', profile['population']['provisionedTenants'])
    filled = effective(workload, tenants)
    gate = catchup_gate.settings(workload.get('catchupGate'))
    sockets = viewer_sockets(workload, tenants)
    prime = {'seconds': viewer_prime_seconds(sockets),
             'from': {'sockets': sockets, 'planningSocketsPerSecond': round(VIEWER_PRIME_SOCKETS_PER_SECOND, 3)}}
    if 'viewerPrimeMeasuredMs' in phases and sockets:
        measured = phases['viewerPrimeMeasuredMs']
        if type(measured) is not int or measured <= 0:
            raise Refused('K8S_VIEWER_PRIME_MEASUREMENT')
        prime['seconds'] = max(prime['seconds'], math.ceil(MARGIN * measured / 1000))
        prime['from'].update(measuredMs=measured, margin=MARGIN)
    grace = max([row.get('gracefulStopSeconds', 30) for row in (workload.get('driverPlan') or {}).get('scenarios', {}).values()]
                or [30])
    parts = {
        'attach': {'seconds': ATTACH_SECONDS + phases.get('accessSetupSeconds', 0)},
        'catchup': {'seconds': gate['deadlineSeconds'] if gate else 0,
                    'from': {'deadlineSeconds': gate['deadlineSeconds'], 'windowSeconds': gate['windowSeconds'],
                             'pollSeconds': gate['pollSeconds'], 'afterAdmission': 'sampled through load and drain'}
                            if gate else None},
        'viewerPrime': prime,
        'jwtSetup': {'seconds': filled['setupSeconds'],
                     'from': {'tenants': tenants, 'concurrency': filled['jwtSetupConcurrency'],
                              'neededSeconds': jwt_seconds(tenants, filled['jwtSetupConcurrency']),
                              'authored': 'setupSeconds' in workload}},
        'load': {'seconds': workload.get('loadSeconds', 0) + grace + 5},
        'drain': {'seconds': workload_runtime.drain_bound_seconds(),
                  'from': {'afterLastAcceptSeconds': workload_runtime.DRAIN_AFTER_ACCEPT_SECONDS,
                           'probeWriteTimeoutSeconds': workload_runtime.PROBE_WRITE_TIMEOUT_SECONDS}},
        'export': {'seconds': phases.get('exportSeconds', EXPORT_SECONDS)},
    }
    return {'pointId': workload.get('pointId'), 'tenants': tenants, 'sockets': sockets,
            'viewerShards': viewer_shards(sockets), 'components': parts,
            'seconds': sum(part['seconds'] for part in parts.values())}


def eligibility_through(history):
    """Epoch seconds after which a restored fixture is outside its clinical window, or None for a history
    without an anchor. The bound itself is populated_history's."""
    import populated_history as h
    if not isinstance(history, dict) or type(history.get('anchorUnixMs')) is not int:
        return None
    return h.eligible_through_ms(history) / 1000


def seed_documents(history, tenants):
    """Documents a fresh case writes before load, exact for the looping-v2 generator (its counts do not depend
    on the seed) and a looping tenant's count times the roster otherwise. None for a history that seeds nothing."""
    import populated_history as h
    if not isinstance(history, dict) or history == h.BASELINE or 'mode' not in history:
        return None
    if history['mode'] == h.MODE_LOOPING_V2:
        import looping_history_v2 as g
        roles = g.seed_roles(history, tenants)
        roles = roles[:len(roles) - history.get('unseededTailTenants', 0)]
        return sum(sum(g.rows_per_tenant(history, role, None if role.startswith('cgm-only') else g.kind(history, i)).values())
                   for i, role in enumerate(roles))
    return math.ceil(sum(h.rows_per_tenant(history).values()) * tenants)


def seed(profile, *, restored=False, writer=None, census_on_critical_path=None):
    """What a case's own seed adds to its work grant, or None when it seeds nothing (baseline or restored).

    `phases.seedWriter: api-replay-v1` (storage_parity.replay_postgres) writes the corpus one request at a time,
    verifies it before load with the indexed witness and reads every row only after the load. Any other fresh
    history is seeded by populated_history.run, whose census of every row runs before the load; its write time
    is not measured here and stays in the platform allowance. `phases.seedWriteSeconds` and
    `phases.seedCensusSeconds` replace the derived figures."""
    if restored:
        return None
    phases = profile.get('phases', {})
    documents = seed_documents(profile.get('history'), profile['population']['provisionedTenants'])
    if not documents:
        return None
    writer = writer or phases.get('seedWriter')
    replay = writer == SEED_REPLAY_WRITER
    if census_on_critical_path is None:
        census_on_critical_path = not replay
    census = phases.get('seedCensusSeconds', math.ceil(MARGIN * documents / SEED_CENSUS_DOCUMENTS_PER_SECOND))
    parts = {}
    if replay:
        parts['write'] = {'seconds': phases.get('seedWriteSeconds', math.ceil(MARGIN * documents / SEED_REPLAY_DOCUMENTS_PER_SECOND)),
                          'from': {'documentsPerSecond': round(SEED_REPLAY_DOCUMENTS_PER_SECOND, 1), 'authored': 'seedWriteSeconds' in phases}}
        if not census_on_critical_path:
            parts['witness'] = {'seconds': SEED_WITNESS_SECONDS}
    else:
        parts['write'] = {'seconds': phases.get('seedWriteSeconds', 0),
                          'from': {'authored': 'seedWriteSeconds' in phases,
                                   'basis': 'populated_history.run write rate is UNMEASURED; carried by the platform allowance'}}
    parts['census'] = {'seconds': census, 'when': 'before load' if census_on_critical_path else 'after load',
                       'from': {'documentsPerSecond': round(SEED_CENSUS_DOCUMENTS_PER_SECOND, 1), 'authored': 'seedCensusSeconds' in phases}}
    before = sum(part['seconds'] for part in parts.values() if part.get('when') != 'after load')
    return {'documents': documents, 'writer': writer or 'populated-history', 'components': parts,
            'beforeLoadSeconds': before, 'seconds': sum(part['seconds'] for part in parts.values())}


# A point's components before its load starts, in the order attach.py runs them.
BEFORE_LOAD = ('attach', 'catchup', 'viewerPrime', 'jwtSetup')


def load_entry(points, start):
    """Epoch seconds by which the last of POINTS starts its load, the points run in order from START. The
    fixture's clinical-window bound is judged here, not at the grant's end (maintainer ruling 2026-12-04)."""
    entry = start
    for row in points:
        entry = start + sum(row['components'][name]['seconds'] for name in BEFORE_LOAD)
        start += row['seconds']
    return entry


def grant(profiles, platform_seconds, *, at, history=None, window_seconds=None, startup_seconds=0, cleanup_seconds=None,
          seed=None):
    """The native work grant for PROFILES started at AT (epoch seconds), and the reasons it cannot be honoured.
    SEED (from `seed`) is the first profile's own seeding, added to the platform allowance and the points.
    HISTORY's clinical window is judged at the last point's load entry: the startup, the platform allowance and
    the seed's part before load, every earlier point, then that point's components before load."""
    points = [point(profile) for profile in profiles]
    work = sum(row['seconds'] for row in points) + platform_seconds + (seed['seconds'] if seed else 0)
    cleanup = max(profile.get('phases', {}).get('cleanupSeconds', 600) for profile in profiles) if cleanup_seconds is None else cleanup_seconds
    ends = at + startup_seconds + work
    value = {'points': points, 'platformSeconds': platform_seconds, 'workSeconds': work, 'cleanupSeconds': cleanup,
             'startsAt': at, 'workUntil': ends, 'refusals': []}
    if seed:
        value['seed'] = seed
    through = eligibility_through(history if history is not None else profiles[0].get('history'))
    if through is not None:
        before = seed.get('beforeLoadSeconds', seed['seconds']) if seed else 0
        entry = load_entry(points, at + startup_seconds + platform_seconds + before)
        value.update(fixtureEligibleThrough=through, loadEntryBy=entry)
        if entry > through:
            value['refusals'].append({'code': 'K8S_GRANT_AFTER_FIXTURE_ELIGIBILITY',
                                      'loadEntryAfterEligibilitySeconds': round(entry - through, 3)})
    if window_seconds is not None:
        value['controllerWindowSeconds'] = window_seconds
        if startup_seconds + work + cleanup > window_seconds:
            value['refusals'].append({'code': 'K8S_GRANT_EXCEEDS_CONTROLLER_WINDOW',
                                      'neededSeconds': startup_seconds + work + cleanup, 'windowSeconds': window_seconds})
    for row in points:
        jwt = row['components']['jwtSetup']
        if jwt['seconds'] < jwt['from']['neededSeconds']:
            value['refusals'].append({'code': 'K8S_JWT_SETUP_WINDOW_TOO_SHORT', 'pointId': row['pointId'],
                                      'setupSeconds': jwt['seconds'], 'neededSeconds': jwt['from']['neededSeconds']})
    return value


def ports(sockets, sources=1, destinations=1, port_range=None):
    """Sockets one (source address, destination address:port) pair carries, against 60% of the port range."""
    low, high = port_range or DEFAULT_PORT_RANGE
    available = high - low + 1
    per_pair = math.ceil(sockets / (sources * destinations))
    limit = math.floor(PORT_FRACTION * available)
    value = {'sockets': sockets, 'sources': sources, 'destinations': destinations, 'portRange': [low, high],
             'socketsPerPair': per_pair, 'limitPerPair': limit}
    if per_pair > limit:
        value['refusal'] = {'code': 'K8S_VIEWER_SOURCE_PORTS', 'socketsPerPair': per_pair, 'limitPerPair': limit,
                            'sourcesNeeded': math.ceil(sockets / (limit * destinations))}
    return value


def evidence_bytes(profiles, *, preallocation_bytes=0, attempts=1, observer_bytes=0):
    """The evidence store's volume: each point's trace, event-log and file bounds, twice (the store keeps a
    sealed copy while the progressive one is still present), plus what the store preallocates."""
    import native_files
    total = 0
    rows = []
    for profile in profiles:
        workload = profile['workload']
        plan = workload.get('driverPlan') or {}
        shards = workload.get('driverShards', 1)
        trace = plan.get('maxTraceBytes', 0) * shards
        files = sum(size for name, size in native_files.FILES.items() if name != 'k6.log')
        # The accepted-event log is limited to the larger of the trace bound and k6.log's own (native_files.py).
        events = max(native_files.FILES['k6.log'], plan.get('maxTraceBytes', 0))
        ledger = (workload.get('probeLedger') or {}).get('maxBytes', 0)
        tenants = profile['population'].get('ordinaryRosterTenants', profile['population']['provisionedTenants'])
        # Includes owner roster and per-tenant records, two first-frame arrays for reconnect, and envelope.
        prime = 4096 + 384 * tenants + 34 * viewer_sockets(workload, tenants)
        size = trace + files + events + ledger + prime
        rows.append({'pointId': workload.get('pointId'), 'traceBytes': trace, 'fileBytes': files,
                     'eventLogBytes': events, 'probeLedgerBytes': ledger, 'viewerPrimeBytes': prime, 'bytes': size})
        total += size
    need = math.ceil(MARGIN * (2 * (total + observer_bytes) * attempts + preallocation_bytes))
    return {'points': rows, 'preallocationBytes': preallocation_bytes, 'attempts': attempts, 'observerLogBytes': observer_bytes,
            'bytes': need,
            'gibibytes': math.ceil(need / 1024**3)}


def host(tmpdir, need_bytes, store=None, store_bytes=0, usage=shutil.disk_usage):
    """Workstation preflight: TMPDIR short enough for Unix socket paths, and both filesystems large enough."""
    found = []
    value = {'tmpdir': tmpdir, 'tmpdirLength': len(tmpdir), 'refusals': found}
    if len(tmpdir) > TMPDIR_MAX:
        found.append({'code': 'K8S_HOST_TMPDIR_TOO_LONG', 'length': len(tmpdir), 'limit': TMPDIR_MAX})
    for name, path, wanted in (('tmpdir', tmpdir, need_bytes), ('store', store, store_bytes)):
        if path is None:
            continue
        if not os.path.isdir(path):
            found.append({'code': 'K8S_HOST_PATH_MISSING', 'path': name})
            continue
        free = usage(path).free
        value[name + 'FreeBytes'] = free
        value[name + 'NeededBytes'] = wanted
        if free < wanted:
            found.append({'code': 'K8S_HOST_DISK', 'path': name, 'freeBytes': free, 'neededBytes': wanted})
    return value
