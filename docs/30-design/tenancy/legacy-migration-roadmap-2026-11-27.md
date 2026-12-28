# From tenant-per-pod to multitenant: the adoption roadmap

> **Retired in part (2026-12-18):** the REST loader adapter and source-Nightscout importer, `event_ms` and the view layer, #8898 as a merge target, the 5k pass on the critical path and the section 6 critical path and lanes are history. Current rules: [legacy-move-archive-contract](multitenancy-decisions.md#legacy-move-archive-contract), [migration-translation-bounded](multitenancy-decisions.md#migration-translation-bounded), [legacy-move-identity-rules](multitenancy-decisions.md#legacy-move-identity-rules), the migration login in [C6(3)](contracts.md#c6-isolation), sealed device-status days in [C1](contracts.md#c1-devicestatus-stream), the readiness bar in [C5(4)](contracts.md#c5-capacity-latency), and the cut series in [C7(11)/(12)](contracts.md#c7-round-process). Sections 4.7–4.10 keep the adopted step, control, settings and vendor-source design.

*Design record, 2026-11-27. Maintainer rulings are marked in each section; the rest is proposed.
Figures are labelled **measured** (with their evidence) or **read-derived**.*

**Read this first: the current design.** Sections were added in decision order, and later ones
supersede earlier ones:
- **Steps and runbook:** section 4.10 (independent steps composed by the platform). Its "Rulings
  after LM-K2" give the flip and rollback order.
- **Controls:** section 4.7 (activity, legacy worker and route are independent).
- **Settings:** section 4.8 (per-tenant environment, census signals).
- **Vendor sources:** section 4.9 (jitter and telemetry).
- **Credentials:** section 3.
- **Superseded:** the state list and invariant 1 in section 4, section 4.3 (continuous reverse
  follow), the pause steps in 4.6, and the example flip and rollback early in 4.10.
- **Lane branches and results:** the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) entry "Legacy move lanes
  joined and rehearsed" and the queue items `LMOVE-*` and `BFQ-CAP02`.

## 1. The objective

A provider running one Nightscout pod and one MongoDB per family moves those families onto the
multitenant deployment **without the family changing anything**. Uploaders, followers, watches and
alarms continue to use the same URL and the same secret or token. Each family can be moved forward or
back, one at a time, and with evidence that the new copy matches the old one before it serves.

Capacity is a means, not the goal. The [5k nominal pass](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) (2026-11-25) already covers
the largest provider we know of. The 10k point measures headroom at 2× that size. It is a stretch
benchmark and not on the adoption path.

**Earlier plan:** [MongoDB to PostgreSQL, the hosted migration (2026-09-15)](../../40-migration/mongodb-to-postgres-hosted-2026-09-15.md).
Its read-only window and credential re-issue are superseded here. Its transform finding (§4.3) and its
verification checks with deliberate breaks (§6) carry over to the loader and the comparator.

**Working method:** predict the end state, build it as one join, qualify it once, then back down and
bisect only where the evidence disagrees ([predictable-fixes-then-test](multitenancy-decisions.md#predictable-fixes-then-test)).
Velocity comes from components that do not need to know about each other. Each one can then be tested
alone and replaced without coordinating with the others.

## 2. Data volume: where the lean join leaves us

Device status was the largest consumer: **58 % of today's bytes**, 2,396 B per document, 0.916 MB per
tenant-day ([storage-volume brief §2](../../archive/tenancy/storage-volume-from-scratch-brief-2026-11-25.md#2-where-todays-bytes-go-measured)).
The lean join addresses it in step **J4, the tenant-day seal**. Device status stays in ordinary rows for
72 hours, then each tenant-day is sealed into one zstd-compressed row.

| per tenant-day | current layout | lean join | single-site MongoDB |
|---|---:|---:|---:|
| entries | ≈0.37 MB | **0.111 MB** (386 B/row, measured on `22642341a`) | |
| treatments | ≈0.29 MB | **0.101 MB** (554 B/row, measured) | |
| device status, after the seal | 0.916 MB | **0.054 MB** (150.8 B/doc, measured on `611317e48`) | |
| **total** | **≈1.57 MB** | **≈0.27 MB**, plus 72 h of unsealed device status | 0.24 (zstd) – 0.38 (snappy) |

The current-layout entries and treatments figures are read-derived from the brief's per-row rates.

**What remains uncertain, and how each item is settled:**

1. **The documents are synthetic.** Looping documents repeat more than real ones, so these compressed
   figures are a best case. *Settled by:* bytes per uploader type (Loop, AAPS, Trio, xDrip+, CGM only)
   measured on real-shaped documents. Real data stays outside Git; only aggregates are committed.
2. **Imported history makes string-id lookups slower.** A lookup by a string `_id` scans the tenant's
   sealed days. That took 15 days at 11 ms p95, and is about 24× more arrays for a year (read-derived).
   Legacy device status is mostly ObjectId-keyed, which looks up by its creation day. *Settled by:* the
   same lookup on a tenant with a year of imported history.
3. **Treatments view trap.** Filtering through the view's computed `event_ms` takes 315/533 ms p50/p95,
   against 7/13 ms on typed columns with the document rebuilt in Node ([brief §9.1](../../archive/tenancy/storage-volume-from-scratch-brief-2026-11-25.md#91-measured-on-the-freeze-2026-11-26)).
   *Settled by:* the matched 1k p95 comparison already prepared for the join.
4. **The 72-hour hot window** is not yet in the bytes. At today's rate it adds roughly 3 × 0.916 MB per
   active tenant, a fixed amount that does not grow with history (read-derived).

After these four, volume is at single-site MongoDB parity. Further cuts, such as sealing entries and
treatments past 90 days or tiering by age, are deferred and are not adoption gates.

## 3. Credential continuity: feasible, one path missing

**Read-derived** from the lean join worktree at `57ce4490f`.

The shipping single-site token is `abbrev(name) + '-' + sha1(sha1(API_SECRET) + subject._id)[0..16]`
(`lib/authorization/storage.js:289-290`). Multitenant already reproduces it exactly:

- `lib/secrets/legacy-verifiers.js` `prepare()` stores fingerprints of the root secret's SHA-1 and
  SHA-512 (the `api-secret` header forms). For each subject, it stores fingerprints of the same digest
  and token at every prefix length from 16 to 40. `subjectToken()` derives the shipping token from the
  root secret and the subject id.
- Provisioning encrypts the root secret in the secrets component (`lib/tenant-registry/provision.js:399-413`).
  *Corrected 2026-11-27:* at `57ce4490f` it generates that secret (`randomBytes`, `provision.js:401`)
  and does not accept the operator's value. Lane LM-C added an optional `rootSecret` (reproduced; see
  below). The token prefix uses the shipping rule (`provision.js:115`).

**The gap:** subject ids are always generated. Provisioning uses
`randomUUID().replaceAll('-', '')` (`provision.js:485-486`), and so does subject admin
(`lib/subject-admin/postgres.js:131`). Legacy subjects have 24-hex ObjectId `_id`s. The verifier
accepts them (`NAME = /^[A-Za-z0-9_-]{1,128}$/`), but nothing writes a supplied id.

**What carrying over unchanged needs:**

| piece | work |
|---|---|
| Root `API_SECRET` | an optional `rootSecret` on provisioning (added by lane LM-C); the provider has the value in the pod's environment |
| Subjects with their legacy `_id`, name and notes | one trusted **credential import** step: supplied ids, legacy roles, verifiers prepared from the root, one audit row per subject |
| Custom roles and Shiro permissions | imported as they are ([owner roles accept wildcards](multitenancy-decisions.md)) |
| Issued JWTs (8 h) | not carried: they are signed with the tenant's derived key. Clients exchange the unchanged access token again, as they do when a JWT expires. Short-lived web sessions sign in again once |
| `api-secret` header and socket secret forms | none: the SHA-1 and SHA-512 root verifiers cover them |

**Decided 2026-11-27:** [legacy-move-credentials](multitenancy-decisions.md#legacy-move-credentials)
amends [restore-identity-and-cloning](multitenancy-decisions.md#restore-identity-and-cloning). A
legacy move carries the root secret, subject ids and roles unchanged. Cloning keeps its rule. The
credential import is one trusted step with a gate that can fail: an access token from the legacy pod
authenticates on the migrated tenant as the same subject with the same permissions. Red controls are
a changed subject id and a changed root secret.

**Built 2026-11-27 (lane LM-C, core `claude/lmove-cred-20261127` @ `79eb45131`; that commit is not an ancestor of `official/dev`, but the import it built is merged in recut form at `8921ebaa2`: `lib/tenant-registry/rest.js:198`, `tests/legacy-move-credential-import.integration.test.js`):**
`POST /v1/tenants/{id}/credential-import`, one transaction, rerun-safe.
- **Reproduced on PostgreSQL 16.15 with the real api role:** tokens derived by the shipping code
  authenticate as the same subject with the same permissions through the token exchange, the `?token=`
  query, the `api-secret` header (root SHA-1 and SHA-512) and the socket `secret`.
- **Both red controls refuse:** a changed subject id and a changed root secret.
- **Two constraints on enroll:** it must provision with `rootSecret`, and it must supply the site's
  roles (see section 7, question 8).

## 4. Shadow migration: components and the one shared record

*The component split below stands. The per-tenant state list and invariant 1's follower sequencing are
superseded by section 4.10. There is no controller state machine; steps are independent, and the record
shows state for `status`.*

The aim is loose coupling. Each concern is one component with one verb set, and the components share
only a **per-tenant migration record** and the **edge route**. None of them calls another.

```mermaid
flowchart LR
  subgraph Legacy pod
    L[(MongoDB)] --- LP[Nightscout single-site]
  end
  subgraph Multitenant
    MT[(PostgreSQL lean)] --- API[api / evaluator / realtime]
  end
  E[Edge: hostname → active side] --> LP
  E --> API
  LD[Loader: one-time bulk] -->|COPY| MT
  L -.export.-> LD
  F[Follower: vcpool connector] -->|pull, write via API| API
  LP -.read.-> F
  C[Comparator: read-only diff] -.-> LP
  C -.-> API
  R[(Migration record per tenant)]
  LD --- R
  F --- R
  C --- R
  E --- R
```

| component | one job | reuses | knows nothing about |
|---|---|---|---|
| **Loader** | one-time bulk population: a legacy source → the catalogue's CSV files → plain `COPY` | [fixture-files-per-catalogue](multitenancy-decisions.md#fixture-files-per-catalogue): capacity fixtures are already checksummed CSV files per layout restored with `COPY`. The loader is that restore with a different producer (a legacy source instead of the generator), so every capacity run exercises the migration load path | routing, follow-up sync |
| **Credential import** | root secret, subjects, roles (section 3) | provisioning, legacy verifiers | data |
| **Follower** | keep the inactive side current | the tenant connector (`lib/tenant-connector/frame.js`): nightscout-connect's Nightscout source joined to its Nightscout REST output. Both ends are just Nightscout URLs, so the same pairing runs legacy → multitenant (shadow) and multitenant → legacy (reverse, for rollback) | the loader; which side is active |
| **Comparator** | replay the client corpus reads against both sides and diff, including evaluator outputs (pills, alarm states) | [client-corpus-reference](multitenancy-decisions.md#client-corpus-reference) and the HTTP differential | how either side stores data |
| **Edge route** | send a tenant's hostname to exactly one active side | deployment ingress ([peer-list trust](multitenancy-decisions.md#deployment-ingress-peer-list-trust)) | data, credentials |
| **Controller** | apply one verb to one tenant's record; every verb is idempotent and re-runnable | none: a thin state machine | component internals |

**Per-tenant states.** Each transition is one verb and one record update:

```
enrolled → loaded → shadow (route to legacy; MT tenant reachable only internally, no notification
                            delivery settings; its vcpool connector following legacy)
        → verified (a clean comparison; the clean period is a setting, default 24 h, no minimum)
        → flipped (route to MT, legacy Deployment scaled to 0, notification settings applied, connector cleared)
        → retired (legacy Deployment, ConfigMap and database removed after the rollback window)
suspend: from any state, stop the connector and the comparator; the active side is unchanged
rollback: from flipped, remove MT notification settings, scale legacy to 1, one catch-up MT → legacy,
          compare, route back
Activity state (active / paused / suspended) is the operator's business control. It is carried over
from the legacy site and never toggled by these verbs.
```

**Invariants the design depends on (product properties, not process):**

1. **One active side per tenant, by route.** Clients reach a tenant only through the edge, which routes
   each hostname to one side. The flip is a route change, as in a blue/green cutover, and no write fence
   is built. Writes still in flight finish on the old side. The controller's ordering keeps them:
   - the forward follower keeps running for a drain period after the flip, then its configuration
     is cleared;
   - there is no continuous reverse follow (revised 2026-11-27, section 4.6). A one-time catch-up
     runs only during a rollback.

   Copying in one direction at a time also prevents echoes. A v1 device-status POST always inserts,
   so a record copied both ways would be stored twice.
2. **One notifier per tenant, by data (revised again 2026-11-27).** Only the active side holds
   notification delivery settings (Pushover, APNs, IFTTT and similar). The shadow tenant gets clinical
   settings at enroll and delivery settings only at the flip. Its evaluator may run (the comparator can
   use its alarm state), but it has nothing to deliver through. At the flip the legacy Deployment is
   scaled to 0. Rollback removes the delivery settings before legacy is scaled back up.
   *An earlier revision used pause for shadow; withdrawn, see section 4.7.*
3. **The record is the only shared state.** Components read it and the controller writes it. A
   component crash leaves the tenant in a named state, and re-running the verb continues from there.

### 4.1 Loader sources: one producer interface, three adapters

The loader takes one input, a per-tenant stream of documents by collection. Where that stream comes
from is an adapter, and the privilege choice is operator configuration, not design. Predictions are
read-derived.

| adapter | what it reads | completeness | speed and cost | privilege | predicted use |
|---|---|---|---|---|---|
| **MongoDB, per-tenant credentials** | the tenant's own database | complete: every stored field, `auth_subjects`/`auth_roles`, food, activity, settings | fast (server-side cursor) | least: one database | **default** for a provider moving its own fleet one tenant at a time |
| **MongoDB, cluster-wide read role** | every tenant database | complete | fastest for a wave: one connection, many tenants | broad read; run only by the operator, from a short-lived Job | **bulk waves**; the same adapter as above with a different credential |
| **Legacy REST** | API v1/v3 with the site's secret | API projections, no hard deletes; auth subjects only through the admin API | slowest for years of history | the site's own secret | sites without database access (self-hosted families moving in) and the **follower** |

All three feed the same `COPY` files and the same comparator. A tenant loaded from MongoDB and
compared through REST is the strongest check, because the two paths fail differently.

### 4.2 The follower's blind spots, and why the comparator is needed

The Nightscout source polls API v1 by date (`find[date][$gt]`, `externals/nightscout-connect/lib/sources/nightscout.js`).
It therefore does **not** see edits or deletes of records older than its bookmark (read-derived). API v3
`/history` by `srvModified` would see them. But legacy pods run v15.0.9, where BF-248 (a history reader
can miss records at a page boundary, **reproduced**) is live. Prediction: the follower keeps new data
current, and the comparator finds what it misses. A **repair** verb (a re-export of one tenant's
differing window through the loader) closes the gap. No follower is trusted alone for the flip.

### 4.3 Rollback: two mechanisms that reuse the same tools

*Superseded 2026-11-27 by section 4.6: no continuous reverse follow. The table is kept as the reasoning
that led there.*

| | reverse follow | export replay |
|---|---|---|
| mechanism | after the flip, the follower runs multitenant → legacy | export the tenant's changes since the flip from multitenant, load into the legacy MongoDB |
| new machinery | none: the same follower, pointed the other way | an export → MongoDB writer (the only piece not already built) |
| rollback time | a route flip, once the follower has caught up (minutes) | export plus load (minutes to an hour per tenant, predicted) |
| blind spots | the same as 4.2: edits and deletes of old records | none within the window; the export is complete |
| operator confidence | the comparator runs in the reverse direction and shows "legacy is current" before rollback is offered | one command, one receipt |

**Recommendation:** reverse follow is the rollback, and export replay is its repair, as in 4.2.
Together they are one tool set used both ways. Rollback is offered only while the comparator reports
the legacy side current. The rollback window is a few days, after which the legacy pod is retired.

### 4.6 Flip, rollback and follow, as decided (maintainer, 2026-11-27)

Each step is an ordinary operation with one owner. Nothing new is coordinated between the two sides.

| step | owner | operation |
|---|---|---|
| shadow | controller | provision, import credentials and clinical settings, carry the activity state, set the tenant's `vcpool` connector configuration (source = legacy URL and secret) |
| flip | controller, provider adapters | final comparison runs and must be clean → route the hostname to multitenant → scale the legacy Deployment to 0, keeping its ConfigMap and database → apply notification delivery settings → after the drain, clear the connector |
| rollback | controller, provider adapters | remove notification delivery settings → scale legacy to 1 → one catch-up multitenant → legacy (a one-shot command or Job) → compare → route back |
| retire | provider adapter | after the 24–72 h window, delete the legacy Deployment and ConfigMap and drop its database |

- **Follow runs in the connector pool.** Forward follow is the existing `vcpool` tenant connector,
  which pulls an existing Nightscout site into its tenant (`MT-CONNECTOR-REVERSE`). The controller only
  sets and clears its configuration. No follower loop runs in the admin process, so admin needs no
  replica limit.
- **Roles and subjects come from the legacy site's API v2,** the one path that works with or without
  database access.
- **The clean period is a setting** (default 24 h, no minimum; 0 means flip on the first clean
  comparison after catch-up). The receipt states the period used. The flip step runs one final
  comparison itself, and no age cutoff is configured.
- **Follower subject:** nightscout-connect reuses one `nightscout-connect-reader` subject per source
  site, creating it once if needed (`externals/nightscout-connect/lib/sources/nightscout.js:147-180`).
  The comparator does not compare auth subjects.
- *Withdrawn by section 4.7:* the open item about admitting reads to a paused shadow tenant. Shadow
  no longer uses pause.

### 4.7 Three independent controls (maintainer, 2026-11-27; supersedes the pause steps in 4.6)

| control | used by | for | effect |
|---|---|---|---|
| activity: active, paused, suspended | operator (owner may pause) | business policy: subscription, quota, terms of use | unchanged ([activity-is-pause-suspend](multitenancy-decisions.md#activity-is-pause-suspend), [suspended-refusal-423](multitenancy-decisions.md#suspended-refusal-423)) |
| legacy worker: Deployment replicas | provider adapter | migration | 0 means the legacy side does no work |
| route: hostname → backend | edge (provider or reference) | migration, rarely changed | which side clients reach |

- **Migration never toggles activity state.** It carries the legacy site's state over: a suspended site
  stays suspended through load and flip, and a flip never unpauses. An operator can stop a tenant on
  either side at any time (suspend on multitenant, scale to 0 on legacy) without touching the route or
  the migration record.
- **Shadow needs no refusal of client writes or reads.** The route keeps clients on legacy, so nothing
  but the connector and the comparator reaches the multitenant tenant, on the internal address.
- **Pause is not amended.** The read-admission exception discussed for shadow is not needed.
- **Cost accepted:** shadow tenants' evaluators run for the clean period, at the ordinary per-tenant cost.
- **Known edge:** a legacy site that is paused at migration time gives a paused multitenant tenant,
  whose connector cannot read its resume point
  ([connector-pause-gap-accepted](multitenancy-decisions.md#connector-pause-gap-accepted)). Load it,
  then flip; it accepts no new writes worth following beyond uploads.
- **Settings split:** clinical settings at enroll, notification delivery settings at the flip (lane LM-S).
- **The legacy adapter's scale can be any idempotent provider operation.** For example, where a
  controller reconciles tenant Deployments from labelled configuration objects, moving the object out of
  the watch removes the Deployment, and restoring it recreates the Deployment, while the data stays.
  Rollback and retire then use only the provider's existing controls.

### 4.8 Settings, cohorts and signals (maintainer, 2026-11-27)

The settings lane's map (local `HANDOFF-lmove-settings-20261127.md`, read-derived; extended settings
empty in registry mode reproduced) found the following:

| group | settings | multitenant home today |
|---|---:|---|
| clinical settings | 41 | has a home, but no writer during migration |
| access | 2 | same |
| plugin extended settings | 72 | none: registry mode passes `{}` |
| notification delivery | 15 | none |
| data sources other than Nightscout | 38 | none |
| other | 28 | none |
| deployment-level, not carried | 61 | — |

- **One per-tenant environment (decided).** Each tenant stores what its legacy environment held, minus
  deployment-level settings, with secrets in the secrets component. The api and evaluator run the
  **single-site settings parser** on it per tenant. Provisioning accepts it at enroll. Anonymous access
  stays within the d22 floor. This answers the writer, extended-settings, anonymous-access and
  other-settings questions at once, and applies the rule that multitenant behaves as a single site once instead of per setting.
  - **Storage:** one row per tenant holding the document. Settings are sparse (a few dozen keys of
    roughly 230 names) and change rarely. They are read when a tenant loads or its settings change,
    never per request. At about 1,600 tenants this is megabytes, so typed columns would add schema
    churn for every plugin setting and save nothing measurable. Typed columns are added only for a
    setting that is queried across tenants, which has no consumer today (machinery-admission). Clinical
    rows keep typed columns because their volume matters.
- **Signals, not refusals (decided).** No verb refuses a tenant for what it uses. The census
  (`tools/migration/settings-census.js`) writes per-tenant signals: delivery in use (Pushover, IFTTT,
  webhook, Loop APNs), data sources, custom thresholds and anonymous access. The operator builds each
  cohort by filtering on them. Tenants whose needs are not yet served wait in the list.
- **The migration list is a query.** It is generated from the provider's active tenant configuration,
  so it contains only active sites. No enroll check is needed.
- **Default alarms (resolved 2026-12-18 by [per-tenant-environment](decisions-in-force.md#per-tenant-environment): alarm parity).** A default multitenant tenant has neither `ar2` nor `simplealarms`
  enabled, so it raises no BG high or low alarm. A single site derives one from `ALARM_TYPES`
  (`lib/settings.js:247-275`: `simple` when a threshold is set, else `predict`). The gap comes from
  multitenant not running the single-site parser. The per-tenant environment closes it, and its gate
  includes "a default tenant's alarms equal a default single site's". No separate machinery.
- **Ordering by fleet use (maintainer input).** Few sites use Pushover or IFTTT. Many use vendor
  connectors (Dexcom Share, Glooko, LibreLinkUp), and many Loop users depend on Loop APNs. So the
  connector pool gaining nightscout-connect's other sources (it accepts only `nightscout` today,
  `lib/tenant-connector/config.js:109-119`) is on the critical path. Loop APNs is next, and needs its
  own discussion. Read-derived: it is request-driven (`POST /api/v2/notifications/loop`,
  `lib/api2/notifications-v2.js`, `lib/server/loop.js`), so it belongs to the api role with
  per-tenant APNs secrets, not to the evaluator.
  **Decided (maintainer, 2026-11-27):** Loop APNs is an api action with per-tenant APNs secrets.
  Key handling, connection pooling across tenants and BF-134 (an APNs connection left open per remote
  command) come with its lane.

### 4.9 Vendor sources at fleet scale (maintainer, 2026-11-27)

- **Accepted:**
  - CareLink tenants run on a direct route (until 2026-12-27: on pool members with direct egress) until
    nightscout-connect can take a proxy agent (`CONNECTOR_SOURCE_PROXY_UNSUPPORTED` behind a proxy, reproduced with a synthetic proxy).
  - Per-source poll intervals and back-off settings wait for evidence of throttling.
- **Jitter is required.** Read-derived: the pool schedules each tenant's next poll at a fixed
  `now + pollIntervalMs` and each retry at `now + retryMs` (`lib/tenant-connector/runtime.js:80,91`),
  so tenants that start together poll together. The fix:
  - a stable per-tenant phase offset (hashed tenant id);
  - random jitter on every poll;
  - back-off with jitter after a 429 or 5xx.
  This is the same lesson as staggering restarts on shared egress IPs.
- **Telemetry, so throttling is visible rather than guessed:** per named route (one proxy, normally one egress
  address), count outcomes by source kind and class (`ok`, `429`, auth refused, `5xx`, timeout) in the existing
  connector inspection read and metrics. A rising 429 share for one vendor on one route is the signal to act on.
  *(Superseded 2026-12-27: "per pool member".)*
- **Spreading load across IP addresses is deployment.** One `vcpool` process sends through several named routes, and
  each tenant is hashed to one, so more routes spread a vendor's requests. *(Superseded 2026-12-27: "each pool member
  already sends through its own egress proxy, so more members spread a vendor's requests".)* Replacing a proxy that fails is
  deployment too ([vcpool-failover-in-deployment](multitenancy-decisions.md#vcpool-failover-in-deployment)). Building a
  rotating IP proxy pool is out of scope until the telemetry shows a need.
- **Finding, 2026-12-28: sessions and IPs** (read-derived; UNMEASURED with real vendors). In the vendored projects no
  code, comment or document was found that ties a vendor token to a client IP. Follower apps keep a session over many
  reads (xDrip's Dexcom Share follower: 8 h), and none was found to sign in again on a network change. This is indirect:
  it says nothing about data-centre IPs, many accounts on one IP, or one token from several IPs at once. `vcpool`
  keeps a session through a proxy failure and drops it on a 401, a 403 or the vendor's unknown-session code
  (`lib/tenant-connector/frame.js:352-361` at core `bfe6d49f9`). Sessions are in memory, so a restart signs every account
  in, whatever the IP. A sign-in of several linked steps (CareLink, Glooko web) could break if the steps leave by
  different IPs (inferred).
- **Parked, 2026-12-28, not built: slices over ordered IP pairs.** *The maintainer chose [vcpool-slices-on-nodes](multitenancy-decisions.md#vcpool-slices-on-nodes) instead.* Hash each tenant to one of a
  fixed number of slices; core's named routes can serve as slices, with fixed names. The deployment maps each slice to an
  ordered pair of IPs, first choice and backup, and uses every ordered pair evenly. Adding an IP repoints some slices, and
  only their tenants move.
  - Reproduced in simulation (synthetic ids, 60 slices, 200 accounts per IP, one IP down, mean of 300 runs), accounts on
    the fullest IP: about 400 when each IP's backup is the next one in a ring; with all ordered pairs 309 on 3 IPs, 279 on 4, 266 on 5.
  - Open (read-derived): core counts its limits per route, not per IP, so several slices on one IP multiply the polls, sign-ins and
    account target that IP gets. Its check for one address on two routes compares proxy host and port, so it does not see
    this. Core also allows at most 32 routes, and all ordered pairs of 7 IPs are 42.
- **Migration adds no connector on/off machinery.** Inbound client traffic follows the route; the legacy
  side's own bridge or connect stops when its Deployment is scaled to 0. The vendor-source settings travel
  in the delivery part of the tenant environment, so they are written by the same `applyDelivery` call at
  the flip and removed by `removeDelivery` at rollback. Routing alone cannot do this, because vendor
  polling is outbound. Pause cannot either, because a paused tenant's connectors keep polling
  ([activity-is-pause-suspend](multitenancy-decisions.md#activity-is-pause-suspend)). Without that one
  call, the family's vendor account would be polled from both sides for the whole shadow period.

### 4.10 Independent steps, composed by the platform (maintainer, 2026-11-27; supersedes the bundled sequences)

The rehearsal (execution log, 2026-11-27) showed that bundled flip and rollback sequences add
ordering rules the platform already handles. Each step is one idempotent call with a receipt, and the
platform's orchestration chains them: a script, a Job, a workflow, or an SRE running curl.

| step | one call | owner |
|---|---|---|
| enroll | provision, import credentials and clinical settings | multitenant admin |
| load | bulk history (`--window` replaces) | loader |
| follow on or off | set or clear the tenant's Nightscout-source connector | multitenant admin |
| compare | receipt: clean, or the differences | comparator |
| route | hostname → legacy or multitenant | edge |
| legacy active or inactive | provider operation (for example a ConfigMap moved in or out of a controller's watch) | provider |
| delivery on or off | apply or remove notification and vendor-source settings | multitenant admin |
| catch-up | copy multitenant writes to legacy once | connector, one-shot |
| retire | remove legacy configuration and data | provider |

- **Ordering is the runbook's job, not the code's.** The controller's guards (flip only from a
  verified state, catch-up only inside rollback, clean-period streaks) become signals in `status` and
  in the receipts. `status` shows the active side, whether delivery is on for each side, follower lag
  and the last comparison, so a query can catch problems such as "delivery on both sides".
- **Example flip:** *superseded by the order in "Rulings after LM-K2" below.*
- **Example rollback:** *superseded by the order in "Rulings after LM-K2" below.* For a vendor-source
  tenant, legacy pulls the vendor's readings again; a comparison is a signal, not a gate.
- **The comparator covers clinical data and settings only.** Delivery settings are never compared,
  because shadow deliberately has none.
- **Vendor sources are read from the tenant environment by the connector pool**, as a single site's
  connect plugin reads its own environment. One source of truth, and "delivery on" also starts vendor
  polling.
- **Refusal code first for 5xx only**, as built.
- **Loader rulings (maintainer, 2026-11-27, relayed by the candidate coordinator):**
  - **Old MongoDB:** a source below MongoDB 4.4 moves over the REST adapter. Most sites are expected
    to be at 4.4 or newer. The REST limit stands: a record without a readable time is not fetched. In a
    fleet that shares one MongoDB server, one `db.version()` answers for every tenant; only fleets with
    a server per tenant need a per-site count.
  - **Partial imports:** a partial import is acceptable. Refused values are listed and the receipt
    says `ok:false`. The list persists in the stored `load` receipt in the migration record, served by
    `status` over HTTP (section 4.4a), not only in a file inside a pod.
  - **Generation:** `load` also makes the loaded data's generation usable, through the restore
    maintenance window (`lib/tenant-lifecycle/maintenance-window.js`), verified before relying on it.
- **Operator workflow: bash pipelines over lists (maintainer, 2026-11-27).** Collect tenants or
  settings into a newline or TSV file, run one batch of steps per tenant, inspect and validate, then
  move to the next batch. So:
  - every step takes one tenant and exits non-zero when refused;
  - it prints its receipt as one JSON line, so jq works;
  - `status --tsv` reads a cohort or a tenant list from stdin and prints the columns tenant, state,
    active side, follower lag, comparator result and age, and whether the last receipt was ok;
  - a batch is `xargs -P N` over the list.
  The runbook shows this pattern.
- **Rulings after LM-K2 (maintainer, 2026-11-27):**
  - **Connectors write as a per-tenant connector subject** holding read and create, never the root
    secret. This is the single-site pattern: nightscout-connect uses the API secret once to create or
    reuse its own subject, then works with that subject's token
    (`externals/nightscout-connect/lib/sources/nightscout.js:147-180`).
  - **Retire has no route check.** Whether a hostname routes to legacy is the edge's concern. `status`
    already flags "routed to an inactive legacy", and the runbook checks it before `retire`.
  - **Flip order: make the new side active, switch the route, then deactivate the old side.**
    1. `compare`
    2. `delivery-on` (multitenant active; nothing is routed to it yet)
    3. `route-multitenant`, then check the hostname answers from multitenant
    4. `legacy-inactive`
    5. `follow-off`
    
    Both sides may alarm between steps 2 and 4: a duplicate alarm for minutes, never a missing one.
    Rollback mirrors it: `legacy-active`, `catch-up`, `route-legacy` with its check, `delivery-off`.
  - **Rollback ends at `delivery-off`.** To shadow again for a later flip, the operator runs the
    ordinary `follow-on` step from the shadow section; rollback does not include it.
- **Timing:** the candidate being frozen in session 1f carries the bundled controller unchanged. The
  migration tooling is opt-in and changes no existing tenant. A follow-up lane (LM-K2) makes the steps
  independent.

### 4.4 Operator ergonomics

One command per verb, per tenant or per cohort: `enroll`, `load`, `follow`, `compare`, `flip`,
`suspend`, `rollback`, `retire`, `status`. Each prints one receipt: state before and after, what it
checked, and what to run next. `status` shows the whole cohort as a table: state, follower lag,
comparator result and age, and active side. Confidence comes from the comparator's receipts, not
from logs.

### 4.4a Operable by an SRE from a debug pod

Site reliability engineers expect to attach a debug pod in the namespace (`kubectl debug`, or a
toolbox Deployment), `curl` each service, and use internal APIs to inspect or adjust state with
confidence. This is idiomatic for cloud-native systems. Proposed consequences:

- **Every migration verb is an internal HTTP operation first**, and the CLI is a thin client over it.
  `curl` against the controller does what the CLI does and returns the same receipt as JSON.
- **Each component answers `status` over HTTP.** That covers follower lag and bookmark, comparator
  result and age, and the tenant's state and active side.
- **The network-exposed internal listener is the Kubernetes setting.** The internal listener defaults to
  a unix socket and trusts its network
  ([internal-listener-ory-pattern](multitenancy-decisions.md#internal-listener-ory-pattern)). A debug
  pod cannot reach a socket inside another pod. So the Kubernetes binding sets `host`/`port`, and access
  is governed by NetworkPolicy plus the RBAC right to create pods in the namespace. A debug label
  admits the toolbox; nothing else gains access.
- **Out of scope (maintainer, 2026-11-27):** recording which operator made a change from a debug pod.
  Access is governed by the cluster: NetworkPolicy and RBAC.

### 4.5 The route: a contract, a reference implementation, a provider facade

The controller never talks to an edge. It writes the desired **active side per hostname** to the
migration record. An edge adapter reads that record and applies it. The reference adapter lives in
nightscout-deploy, for labs and small operators. A provider replaces it with an adapter on its existing
front end: an nginx upstream lookup, a backend-selection service or a Kubernetes Service. The
contract, its tests and the reference are public. Provider-specific adapters are not.

Properties the contract must keep (proposed; ratification is [Q-DI-2](decisions-in-force.md#q-legacy-route-contract)):

- **Per-hostname, atomic:** a flip changes one tenant and never touches another tenant's route.
- **Sockets:** existing socket.io connections to the old side are closed at the flip, so clients
  reconnect to the new side. They already reconnect after a restart.
- **The same public name and TLS:** the hostname, certificate and URL stay the same. Only the upstream
  changes.
- **A cheap lookup:** edges that pick a backend with a per-request sub-request (for example nginx
  `auth_request`) run it on every request, socket.io polling included. The route lookup must answer
  from memory or a short cache.
- **Tenant from the host:** multitenant resolves the tenant from `Host`, or from a header the edge sets,
  trusted by [peer list](multitenancy-decisions.md#deployment-ingress-peer-list-trust).
- **Socket stickiness:** a single legacy pod needs none. With several api or realtime replicas, a
  socket.io session needs a host or cookie hash at the edge, or a websocket-only transport.

Read-derived from a survey of one provider's front end and operations records. The details stay in the
local handoff:

- **The seam:** the narrowest place is the provider's existing hostname → backend lookup, which gains
  one field per hostname. Its per-tenant process manager does not change.
- **The route to multitenant must not depend on per-tenant service-discovery registration.** In the
  surveyed fleet, routine node replacement drops tenant registrations and nothing restores them, which
  causes recurring outages. A route pointing at one multitenant Service has no per-tenant registration
  to lose.
- **Edges may rewrite `Host`.** An edge that rewrites the public host to an internal backend id must
  send the public host, or a tenant id, in a header the multitenant deployment trusts by peer list.
- **Client IP may already be lost** at a TLS-passthrough load balancer without the PROXY protocol.
  Multitenant features keyed on client IP would see the edge, not the client.
- **Pin images by digest.** Legacy fleets on floating tags upgrade silently on restart. The multitenant
  deployment and the migration tools reference images by digest.
- **Bring health and alerting along.** A fleet without metrics history or uptime checks learns of
  outages from people. The migration's `status` endpoints, comparator receipts and the per-tenant
  outage signal (`A7A-4`) are what tell operators a migrated tenant is healthy.
- **The export may be the provider's first tested per-tenant restore.** Where backups are volume
  snapshots with no tested restore, the loader's MongoDB export, loaded and compared, is also a
  restore test. Keep its receipt.

**Prior art in the surveyed fleet:** an earlier move from shared runners to one Deployment per tenant
ran in batches of 10 with a pause between them, waited for each tenant to answer before relabelling,
and had a rollback function. The controller's cohort verbs follow the same shape.

## 5. Tests that admit a migration wave, end state first

The full target runs in one pass. If it is red, back down to the failing component; a green pass needs
no step-by-step evidence.

1. **Migrated-tenant equivalence.** Load a legacy export, import credentials, run the comparator over
   the client corpus, and check that the unchanged uploader and follower credentials authenticate. Red
   controls: a value the BSON transform is known to mangle (Long, Decimal128), a subject with a wrong id,
   and a planted extra record on one side.
2. **Matched 1k p95, lean against current** (prepared; settles the view trap in section 2).
3. **Real-shaped bytes per uploader type** (section 2, item 1).
4. **A 5k nominal run with migration-shaped history** on the lean join: 30–90 days across the roster, a
   tail of multi-year tenants, a migration cohort loading backlog while the rest are served, and an
   evaluator restart during traffic.
5. **The flip and the rollback under load.** Flip a cohort at the 5k point, then roll one back. Pass
   means no accepted write lost or duplicated, and no alarm missed or sent twice.
6. **Isolation and authorization under load**, plus the clinical [alarms-on gate](../../../queue/README.md)
   (`A7A-GATE`): a migrated family keeps every alarm it has today.

The 10k benchmark runs on whatever candidate has passed 1–4. It never holds up a migration wave.

## 6. What this changes in current plans

- **Critical path (current):**
  1. The candidate integration freeze (session 1f, lane I) takes the legacy-move join
     `claude/lmove-join-20261127` @ `b7b7c3123`.
  2. The next join adds LM-K2 (`claude/lmove-steps-20261127`: independent steps, connector subject,
     runbook) and LM-L (`claude/lmove-loader-20261127` @ `cd5958ccd`).
  3. A container rehearsal follows the runbook with the real loader, then a staff cohort.
  
  The 10k run is off the critical path.
- **Queue:** `LMOVE-CRED-IMPORT`, `LMOVE-CONTROLLER`, `LMOVE-COMPARATOR`, `LMOVE-EDGE-REF`,
  `LMOVE-SETTINGS`, `LMOVE-VENDOR-SOURCES` and `BFQ-CAP02` (the loader).
- **Coordination:** one owner per component. The interfaces are the receipt, the routes contract, the
  tool flags and the settings port (local brief, "Shared contracts" and "Coordinator rulings").
- **Not yet planned:**
  - Loop APNs as an api action with per-tenant secrets (section 4.8);
  - notification delivery for Pushover, IFTTT and webhook (few sites);
  - CareLink behind an egress proxy (section 4.9).

## 7. Questions for the maintainer

Asked 2026-11-27.

| # | question | answer |
|---|---|---|
| 1 | Carry the root secret, subject ids and roles unchanged? | **Yes**, [legacy-move-credentials](multitenancy-decisions.md#legacy-move-credentials) |
| 2 | Loader source? | **Resolved 2026-11-27** by [legacy-move-archive-contract](multitenancy-decisions.md#legacy-move-archive-contract) (a portable per-tenant archive; the REST adapter retired). *Asked as:* a provider can grant a cluster-wide role, per-tenant database credentials or REST. Section 4.1 proposes all three as adapters behind one producer interface, with per-tenant credentials as the default |
| 3 | Rollback mechanism? | **Resolved 2026-11-27** by section 4.6 (one catch-up, then route back; no continuous reverse follow), ordered by [switchover-duplicate-not-missing](decisions-in-force.md#switchover-duplicate-not-missing) (2026-12-18). *Asked as:* it must be easy to operate and build confidence, and reverse sync and export replay are both acceptable. Section 4.3 proposes reverse follow as the rollback and export replay as its repair |
| 4 | Who owns the per-tenant route? | **The controller's route step is merged; the adapter properties of section 4.5 await ratification** ([Q-DI-2](decisions-in-force.md#q-legacy-route-contract), 2026-12-18). *Asked as:* it depends on how a provider's existing edge selects a tenant's backend. Section 4.5 proposes a contract with a simple reference implementation in nightscout-deploy, which a provider can replace with its own layers behind the same facade. Provider-specific findings stay in local handoffs, outside this public repository |

Next questions, one at a time, after the routing research:

5. ~~Write fence?~~ Maintainer, 2026-11-27: **route only** is the idiomatic and simpler choice, and
   in-flight writes finishing on the old side do no harm. The controller's ordering covers them
   (section 4, invariant 1).
6. ~~First cohort and rollback window?~~ Maintainer, 2026-11-27: **staff-picked sites first, then
   waves; a rollback window of 24–72 hours.** Once the evidence shows the design suits bulk multitenant
   use, legacy resources are retired promptly, because keeping them costs resources and buys little. So
   reverse follow only has to run for the window, and `retire` follows it by default.
7. ~~Comparator clean window?~~ Maintainer, 2026-11-27: **a fixed 24 hours** after the load, given a
   healthy operational state: every collection reconciled, alarm states matching and follower lag low
   throughout. A red comparison or an unhealthy component restarts the 24 hours; it does not extend them.

8. ~~Default roles on import?~~ Maintainer, 2026-11-27: **seed the shipping defaults; supplied roles
   win.** Background: Single site keeps its seven shipping default roles (`admin`,
   `denied`, `status-only`, `readable`, `careportal`, `devicestatus-upload`, `activity`;
   `lib/authorization/default-roles.js`) and seeds them at boot (`lib/authorization/storage.js:266`).
   A site's `auth_roles` may therefore hold them, or may hold edited copies. The import refuses a subject
   whose role was not supplied. The import now seeds any shipping default role the site did not
   supply, and a supplied role always wins, as on single site.
9. **Keep or rotate the secret (answered by design).** The operator's tooling chooses per tenant:
   - **Keep:** pass the legacy `API_SECRET` as `rootSecret` to provisioning and to the import. Every
     secret, token and token URL keeps working.
   - **Rotate:** the tooling generates a fresh random value and passes it the same way. Subject ids,
     names and roles are kept, but every access token changes, because a token is derived from the root
     secret and the subject id. Every uploader and follower is reconfigured once.
   - **Not supported:** letting provisioning generate the secret and then importing. Provisioning stores
     only the encrypted form and cannot return it, so the import would refuse on a root mismatch. The
     tooling always supplies the value.