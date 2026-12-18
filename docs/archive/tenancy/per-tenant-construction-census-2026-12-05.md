# Per-tenant construction census

*Contributor-facing census, 2026-12-05. Lane PER-TENANT-CENSUS (session -a8), read-only. It feeds the cross-cutting
list of the cut plan under [C7(12)](../../30-design/tenancy/contracts.md#c7-round-process). Source: core pile `claude/freeze-20261205` @
`0918c35bc`, read with `git archive`. Deploy rows: `nightscout-deploy` @ `d862379`. This is a census, not a ruling:
each classification is a proposal to the contracts owner.*

*Labels on every row: **measured** = a lab I ran (n = 1 per object, Node v22.23.5, container `ptc-bytes`, cores
12-15, 1,000 and 4,000 objects, `gc()` before each reading; figures agree within 1 %); **quoted** = measured by another
lane and named; **read-derived** = from reading the code. Nothing here is reproduced.*

## Scope and method

Every per-tenant, per-slice or per-socket object graph, cache, map, LRU, queue, cap, knob, timer and refusal code in
`lib/`, for the roles api, evaluator, realtime, vcpool (tenant-connector), tenant-admin and admin, plus the deploy-owned
socket-edge. The sweep grepped `lib/` for `new Map/Set/WeakMap`, LRU and eviction code, `maxTenants`, `capacity`,
`NS_*` settings, timers and refusal codes. Each hit that lives longer than a request was read. Per-request objects
appear only where their construction follows from a per-tenant choice.

The classes follow the brief:
- **needed**: state that differs between tenants and that a contract clause requires;
- **artefact**: exists because a graph is built per tenant, although its content is the same for every tenant;
- **leftover**: kept after the decision that needed it was retired.

**Cut scope.** Under C7(12), multitenant-only serve code is in the single multitenant PR, so changing it is
**local** to that PR. A change is **cross-cutting** when it changes an interface that an earlier PR in the series
carries (the storage-port seam `ctx.storagePorts.resolve` in the shipping handlers `lib/api/*` and `lib/server/*.js`,
the shared write rules in `lib/storage/write-intent.js`) or an interface that the deploy companion binds to.

**Sizes** are rough. They count lines deleted plus lines rewritten in `lib/` and their direct tests, read from the
files.

## Input for STATELESS-API-PORTS phase A (read-derived)

Phase A's stop condition is that the request-scoped tenant context does not reach a port call site without new
machinery. The pile already has that context in three places:
- `lib/storage/tenant-scope.js` (AsyncLocalStorage). It is bound for every data request at
  `lib/server/serve/preview-domains.js:76`, and for socket writes at `lib/server/tenant-socket-write-executor.js:20`
  and `lib/server/realtime/private-api.js:86`.
- `lib/server/tenant-app/shared-legacy-routes.js:17-72`. One process-wide v1/v2 route graph for each careportal
  variant (two in all) reads the tenant's `env` and `ctx` from a request AsyncLocalStorage, through a Proxy.
- `lib/server/tenant-app/shared-rest-context.js:100-111` (`forContext`, the same pattern).

So the HTTP route trees are already per process. The ports are not. Each port captures only `env`, `bus` and the
tenant's label keys (`preview-domains.js:93-116`). In registry mode `env` is the same for every tenant:
`environment({})` from `preview-api.js:56`, `registry-tenants.js:70`.

## Census

Bytes are per tenant unless the row says otherwise. Row ids are used in the ranking below.

### api

| id | `file:line` | held per tenant | bound / cap | bytes | breaks without it | class | cut scope, size | label |
|---|---|---|---|---|---|---|---|---|
| A1 | `lib/server/serve/preview-domains.js:89-209` (`build`), `:97` `portFor`, `:98-142` port factories, `:152-169` v3 `Collection`s | Up to 11 storage ports (one per `domain:source`) and the socket ports. Each captures `env`, `bus` and label keys. The table name is `config.namespaces[logical]`, the same for every tenant. Also one v3 `Collection` per v3 domain. | The api tenant LRU (A2) | about 168 KB of ports, 1-2 KB per `Collection`; 193-194 KB fully built, about 122 KB at the 10k route mix (quoted, `../../30-design/tenancy/HANDOFF-API-HEAP-20261205.md`) | Nothing that differs per tenant. Row-level security and the transaction-local binding (C6(2)) separate tenants. The port emits post-write events on its tenant's `bus` (`:96` storage hint), and the stateless shape must carry that per call. | **artefact** | **cross-cutting**: the port factory signature (`{connection, table, bus, env, source, lean}`) and the `storagePorts.resolve` seam in the shipping handlers. About 300-500 lines. Owned by STATELESS-API-PORTS. | quoted / read-derived |
| A2 | `lib/server/serve/api-tenant-cache.js:11-123`; `pool-config.js:18-21,34,72-85`; `preview-api.js:28-29` | One LRU record per tenant (registry metadata plus service); a build queue with `concurrency`, `pendingLimit`, `waitMs` and a timer for each waiting job | `NS_POOL_API_TENANT_CACHE_MAX` (default 10,000 = `NS_REGISTRY_MAX_TENANTS`); `NS_POOL_API_TENANT_BUILD_CONCURRENCY` 4, `_QUEUE` 64, `_WAIT_MS` 1000; refusals `API_TENANT_BUILD_OVERLOADED`, `API_TENANT_CACHE_CLOSED` (`tenant-app/index.js:26-27`) | 150 B record shell (measured); the service is A1 | Only the cost of rebuilding A1. Nothing correct depends on the cache (C2(7), "only an optimization"). | **artefact** of A1 | Cross-cutting with A1 (same change). 125 + 224 test lines deleted; about 25 in `pool-config.js` and `preview-api.js`. **C2(7) names this cache and its typed overload refusal, so the contracts owner must amend C2(7).** | read-derived |
| A3 | `lib/server/serve/preview-domains.js:170-197` (`legacy()`), `:198-201` `contextFor`, `:333` `presentationState` | One legacy v1 graph per tenant (`createLegacy`: wrappers, `wares`, lazy v1/v2), the snapshot frame service and the REST metadata context | The tenant LRU | about 13 KB (`legacy()` 20.4-20.9 KB minus 7.2-7.5 KB for `prepareTenant`, quoted from API-HEAP) | Snapshot ports, the warm frame service and the socket contexts read through it. The HTTP trees already come from `shared-legacy-routes`. | **artefact** | Cross-cutting with A1: it holds `storagePorts`. About 40-80 lines to move it onto the `shared-legacy-routes` request context. | quoted / read-derived |
| A4 | `lib/server/serve/registry-tenants.js:66-71`; `preview-api.js:56` | Per tenant: an `environment({})` built from the same empty input; a `createVaultTransit` provider whose key name is `rules.vaultKey(tenant,'data')`; the registry entry and its keys | Shared with the api LRU (A2) | `environment({})` 5.0 KB; transit provider 0.78 KB (measured) | The env is the same for every tenant, and display settings are applied per request (`presentation.forRequest`). Each transit provider holds one key name; the comment at `vault-transit.js:28` says instances are bound by provisioning, never by a request path. | env: **artefact**. Provider: **artefact**, but it keeps an isolation property (key name from trusted provisioning, C6). The shared shape must derive the key from the bound tenant, never from the request. | Local. env: about 5 lines (one frozen default). Provider: about 10 lines; optional. | measured / read-derived |
| A5 | `lib/tenant-authorization/postgres.js:43-63` | Compiled Shiro tries keyed by permission list, shared across tenants | Its size limit reads `apiTenantCache().capacity` (`:60`), the A2 setting | small | Already the shared shape. Its only tie to tenants is that it borrows A2's setting. | needed (shared) | Must be done with A2: give it its own constant. About 3 lines. | read-derived |
| A6 | `lib/storage/lean-label-keys.js:10-32`; created at `preview-domains.js:93` | Interned label ids for each tenant's lifecycle generation | 1,000 labels per tenant, then cleared | not measured | Without it every write with a label pays an intern round-trip. The ids differ per tenant (C3(4), a tenant-scoped dictionary). | **needed** cache (C3(4)) | Lives inside A1's service today. A1 must give it a home keyed by (tenant, generation). | read-derived |
| A7 | `lib/tenant-lifecycle/generation-scope.js:92,209,214` (`generations`) | Each tenant's last seen restore generation (api, tenant-admin, evaluator, realtime) | **none**; cleared only at `close` (`:409`) | not measured (a uuid and a generation per entry) | Restore fencing: a write in an old generation must be refused (C6(5), C2(9)) | **needed** (C2(9), C6(5)); unbounded, so it grows with every tenant a pod sees | Local; any bound is a sizing choice, not a removal | read-derived |
| A8 | `lib/tenant-registry/resolver.js:25-47,96-108,172-176`; `registry-config.js:24`; `deployment-settings.js:25,68,168` | Host to tenant, unknown hosts and registry entries | `maxTenants` (`NS_REGISTRY_MAX_TENANTS`, default 10,000; upper bound `MAX_TENANTS` 100,000) | not measured | Host resolution and per-tenant attributes on every request (decision `tenant-registry`; C6(2)) | **needed** | none | read-derived |
| A9 | `lib/human-session/registry-access.js:27-49` | Human access per tenant: derived signing keys and the verifier | `registry.maxTenants` | not measured | Tenant-specific keys; a token for tenant A fails on B (C6(2)). Only with `ENABLE=oidc`. | **needed** | none | read-derived |
| A10 | `lib/internal-hints/sender.js:48,70,128-140` | Waiting post-commit hints, keyed by kind and tenant, for each peer | `maxWaiting` 10,000 per peer, then dropped and counted | not measured | Merging hints without durable state (C2(1)) | **needed** | none | read-derived |
| A11 | `lib/server/serve/preview-domains.js:324` | Per request (not retained): a new `createLegacy` graph for legacy routes that are neither raw nor metadata | per request | not measured | Built because the per-tenant env can differ per request (display settings). `shared-legacy-routes` already serves these trees from a request context. | **artefact** (cost per request, not per tenant) | Local; folds into A3. About 10 lines. | read-derived |

### evaluator

| id | `file:line` | held per tenant | bound / cap | bytes | breaks without it | class | cut scope, size | label |
|---|---|---|---|---|---|---|---|---|
| E1 | `lib/server/serve/evaluator-runtime.js:231-238` (`states`, `residents`) | The owned tenant's work state and its resident clinical model | `NS_EVALUATOR_RESIDENT_MAX` (default 256), `trimResidents()` | 3.71 MiB per resident (quoted, C8 basis) | Residency and byte-identical output (C8(1)); the memory bound (C8(4)) | **needed** (C8(1), C8(4)) | none | quoted / read-derived |
| E2 | `evaluator-runtime.js:144-146,186,301-319`; `evaluator-config.js:37-38` (`evictAfterMs`) | An idle-eviction timer reason for each tenant | an optional config field, set by no deployment setting (`deployment-settings.js`) and by no deploy binding; one test sets it | 0 | Nothing: C8(4) says the idle timer has no effect in serve mode and is not needed | **leftover** (C8(4)) | Local. About 20 lines deleted. | read-derived |
| E3 | `lib/server/serve/evaluator-consumers.js:93-95,259` | Notification delivery state per tenant | `maxTenants` (default 10,000) | not measured | Durable, retried notification delivery (C2(8)) | **needed** (C2(8)); the cap is F1 | none | read-derived |
| E4 | `lib/server/serve/registry-demand.js:14,56-60,113`; `evaluator-config.js:17-27` (`registryEntry`) | The working set of admitted tenants; each entry is `entryOf({id, settings:{}})`, an `environment` built from the same empty input plus its identity hash | `maxTenants` (`DEFAULT_WORKING_SET_LIMIT` 10,000); over the bound, `TENANT_REGISTRY_OVER_BOUND` and the role reports not ready (`registry-demand.js:113`, `evaluator-preview.js` `ready`) | 5.2 KB per entry (measured) | Admission is needed (C2(1), live add). The per-tenant copy of the default env is not: the tenant's real env is built from its settings on each read (`withSettings`). | map: **needed** (C2(1)). Default-env copy: **artefact**. Cap: F1. | Local. About 10 lines to share one frozen default entry per id. | measured / read-derived |
| E5 | `lib/server/serve/evaluator-preview.js:213-214` | A `language()` instance per tenant model, built without translations (no `fs`), so it differs only in `lang` and `speechCode` | one per resident | 2.9 KB (measured) | Nothing per tenant: one instance per language code gives the same strings | **artefact** | Local. About 6 lines (memoize by code). | measured / read-derived |
| E6 | `lib/server/serve/tenant-startup.js:61-229`; used at `evaluator-preview.js:191-193,209` and `evaluator-runtime.js:389-396` | A startup cell per tenant; its initializer is a one-row check that the checkpoint and clock rows exist (`evaluator-readiness.js:44-46`) | `maxTenants`; `NS_TENANT_STARTUP_CONCURRENCY` (4); `NS_TENANT_COLD_ALERT_MS` (120 s) with an interval timer; `failureRetryMs` 30 s | 352 B per cell (measured) | A tenant without provisioning rows fails at this check instead of at its first acquisition, which reads the same rows (read-derived; not verified that the acquisition's refusal is equally clear). `TENANT_WARMING` is set while the check runs. | **artefact** of the warm design (`readiness-serve-then-warm`, narrowed by `api-tenant-cache-bounded-lru`); see F2 for its dead half | Local to the multitenant PR, across evaluator and realtime. About 231 + 531 test lines; callers change about 20 lines. | measured / read-derived |
| E7 | `lib/storage/postgres-durable-replay.js:175,499,534,610` (`verified`) | The last verified change signature and checkpoint per tenant (evaluator cost lane, candidate E) | owned tenants; forgotten on removal | not measured | The saved projection would be read back and compared on every cycle | **needed** (C8(2), a residency mechanism) | none | read-derived |
| E8 | `lib/pgstream/activity-scheduler.js:182,278` (`failing`, `queued`, `prepared`, `since`, `deferred`) | Scheduling and backoff state per tenant | owned tenants | not measured | Capped backoff with jitter and failure gauges (C2(3), C7(9)) | **needed** (C2(3)) | none | read-derived |
| E9 | `lib/pgstream/output-wake.js:9-39` | Tenants with a pending completed-output wake | `maxTenants`; drops above it and counts them | not measured | Merging wakes; a lost wake is recovered by the level pass (C2(6)) | **needed**; the cap is F1 | none | read-derived |
| E10 | `lib/trusted-worker/postgres.js:52,134` (`metadata`, `settingsCache`, `revisions`) | Activity, clock and settings rows per tenant (evaluator and realtime) | scans of at most 20,000 tenants | not measured | Pause and suspend checks; settings identity (C2(5), C8(6)) | **needed** (C8(6), C2(5)) | none | read-derived |
| E11 | `lib/pgstream/static-gate.js:16` | Owned roster | owned tenants | small | Static hash ownership (C2(1)) | **needed** | none | read-derived |
| E12 | `lib/tenant-notifications/component.js:20` | In-flight delivery tasks and aborts | in-flight only | small | Durable notification retry and cancellation (C2(8)) | **needed** | none | read-derived |

### realtime

| id | `file:line` | held per tenant | bound / cap | bytes | breaks without it | class | cut scope, size | label |
|---|---|---|---|---|---|---|---|---|
| R1 | `lib/server/realtime/runtime.js:85,94-114` (`cells`) | One cell per watched tenant, holding its resident window component and debounce timer | `maxTenants`; above it `REALTIME_DYNAMIC_TENANT_REFUSED` | not measured (window size depends on history; RT lanes own this figure) | The frame is built from the resident window (C2(5)); loaded only while sockets exist (C2(7)) | **needed** (C2(5), C2(7)); the cap is F1 | none | read-derived |
| R2 | `lib/server/realtime/protocol.js:154,329` (`tenantStates`, `interests`, `storageInterests`, `queues`) | Socket rosters, interests and forward queues per tenant | sockets present | not measured | Fan-out, authorization recheck and forwarding (C2(4), C2(7), C2(11)) | **needed** | none | read-derived |
| R3 | `lib/server/serve/preview-realtime.js:29-44` (`entries`) | The tenant's settings-applied config entry (its own env) | registry membership; dropped on removal | not measured (the env part is about 5 KB) | Settings identity and the frame's env (C2(5)) | **needed** (C2(5)) | none | read-derived |
| R4 | `preview-realtime.js:22-26` → `registry-demand.js` (as E4) | Admitted working set, with the default-env entry copy (`registryEntry`) | `config.maxTenants` (= registry `maxTenants`, 10,000); `TENANT_REGISTRY_OVER_BOUND` makes the slice not ready (`preview-realtime.js:249`) | 5.2 KB per entry (measured, as E4) | as E4 | map **needed**; default-env copy **artefact**; cap F1 | Local, shared with E4 | measured / read-derived |
| R5 | `preview-realtime.js:202-203` | `language()` per projection | one per loaded tenant | 2.9 KB (measured) | as E5 | **artefact** | Local, with E5 | measured / read-derived |
| R6 | `preview-realtime.js:166-174` → `tenant-startup.js` | Startup cell; initializer = provisioning check plus checkpoint scope check | `maxTenants`; cold alert off (`coldAlertMs: null`) | 352 B (measured) | as E6 | **artefact** (as E6) | Local, with E6 | measured / read-derived |
| R7 | `lib/server/realtime/private-config.js:10-11,28`; `deployment-settings.js:191` (`socketForwarding.maxTenants: 10000`) | nothing: the field is required and parsed but no code in `lib/` reads it | the field is the cap | 0 | Nothing (no reader in `lib/`) | **leftover**; no decision row names it, so the contracts owner should confirm | Local. About 4 lines. | read-derived |

### vcpool (tenant-connector)

| id | `file:line` | held per tenant | bound / cap | bytes | breaks without it | class | cut scope, size | label |
|---|---|---|---|---|---|---|---|---|
| V1 | `lib/tenant-connector/runtime.js:53-58,87-120` | Each connector source's state: a built `frame` (source session, decrypted references, bookmark), backoff and refusal counts | sources in the member's slice | not measured | Re-authenticating against the upstream on every poll; capped backoff with jitter (C7(9)); egress quotas (decision `vcpool-egress-capacity`) | **needed** (C7(9); decisions `first-preview-no-push-provider`, `vcpool-egress-capacity`) | none | read-derived |
| V2 | `lib/tenant-connector/registry-view.js:18-66`; `config.js:89-90` | **Every** tenant's connector definitions, alias, registry entry and a `createVaultTransit` provider, read on every member whenever the registry revision moves, before the slice filter (`runtime.js:194`) | `maxTenants` (registry `maxTenants`, 10,000) and `maxSources`. Above either, `CONNECTOR_CONFIGURATION_UNAVAILABLE` and the whole member works no tenant. | provider 0.78 KB per tenant (measured); reads are about 4 statements per tenant per revision (read-derived) | Only the member's own slice needs definitions. The whole-population read and the population cap follow from the member holding a snapshot of the whole registry. | **artefact** | Local. About 60-100 lines to read only the member's slice. | measured / read-derived |

### tenant-admin and admin

| id | `file:line` | held per tenant | bound / cap | bytes | breaks without it | class | cut scope, size | label |
|---|---|---|---|---|---|---|---|---|
| T1 | `lib/server/serve/owner-preview.js:75-82` → `registry-tenants.js` | Registry records (management keys, transit provider); no environment (`environment` defaults to `() => ({})`) | `settings.maxTenants` | provider 0.78 KB (measured) | Management-key verification (C6(2)) | keys **needed**; per-tenant provider as A4 | Local, with A4 | measured / read-derived |
| T2 | `owner-preview.js:181-187` | Nothing else per tenant: authority and settings stores read current rows per operation | none | 0 | none | (no state) | none | read-derived |
| D1 | `lib/server/serve/admin-preview.js:49-63` | Nothing per tenant: registry lookups per operation | none | 0 | none | (no state) | none | read-derived |
| D2 | `lib/legacy-move/controller.js:106` (`locks`, `running`) | One lock and running move per tenant | moves in flight | small | One writer per tenant during a move (C6(3)) | **needed** | none | read-derived |

### socket-edge (deploy `d862379`)

| id | `file:line` | held per tenant | bound / cap | bytes | breaks without it | class | cut scope, size | label |
|---|---|---|---|---|---|---|---|---|
| S1 | `bindings/compose/multitenant/socket-edge.js:34-54` | Nothing per tenant: one destination and agent per slice; `maxConnections` 65,536 per process | per slice | 0 | none | (no per-tenant state) | none | read-derived |

### Cross-role

| id | `file:line` | held per tenant | bound / cap | bytes | breaks without it | class | cut scope, size | label |
|---|---|---|---|---|---|---|---|---|
| F1 | `registry-config.js:24`, `deployment-settings.js:25,68,168` (`NS_REGISTRY_MAX_TENANTS`), `evaluator-config.js:17`, `realtime/runtime.js:111`, `tenant-startup.js:166`, `registry-demand.js:56-58`, `output-wake.js:35`, `evaluator-consumers.js:259`, `tenant-connector/config.js:89`, `pool-config.js:34` | One constant, 10,000, used in two ways. As a cache size (api LRU, resolver, human-session) its overflow is only a miss. As a **hard cap** on needed working sets it refuses (`REALTIME_DYNAMIC_TENANT_REFUSED`, `TENANT_REGISTRY_OVER_BOUND` and so not ready, `CONNECTOR_CONFIGURATION_UNAVAILABLE` for the whole member) or drops (output wake). | 10,000 per process, or per member for vcpool's whole population | 0 | A cap protects memory. Where the state is needed (E1, R1), C8(4) already gives a memory bound by size (`NS_EVALUATOR_RESIDENT_MAX`), and ownership by K sets the share per slice. | **artefact**: a cache bound reused as a refusal | Local to the multitenant PR; also the deploy compose bindings that set `maxTenants` (`prime.js:121-122`, `ui-registry.js`). About 40 lines in 8 files. | read-derived |
| F2 | `tenant-startup.js:52-62,119-151,155-163,172-186,187-193`; `pool-config.js:14-17,61-66` | The `readiness: 'all'` mode (the default parameter), the background warm queue (`warmOnStart: true`), `admit()` with its `TENANT_WARMING` and `TENANT_UNAVAILABLE` refusals, and `NS_TENANT_READINESS` | none | 0 | Nothing in `lib/`: both callers pass `readiness: 'serve', warmOnStart: false`; `admit()` and `tenantReadiness()` have no `lib/` caller; only tests set `NS_TENANT_READINESS` | **leftover** (`readiness-serve-then-warm` narrowed by `api-tenant-cache-bounded-lru`; `realtime-connection-driven`). C2(7)'s phrase "tenants warm in the background with bounded concurrency" describes code no role runs. | Local. About 110 lines plus their tests; no caller changes. | read-derived |

## Artefacts ranked by machinery removed per line changed

Machinery is counted as knobs, refusal codes, caps, queues, timers and per-tenant bytes. The order is a judgment from
the rough sizes above, not a measurement.

| rank | id | removes | lines changed (rough) | scope |
|---|---|---|---|---|
| 1 | R7 | 1 required setting with no reader | about 4 | local |
| 2 | F2 | 1 knob (`NS_TENANT_READINESS`), 2 refusals (`TENANT_WARMING`, `TENANT_UNAVAILABLE` from `admit`), the warm queue, the `all` mode | about 110 deleted, no caller change | local |
| 3 | E2 | 1 config field (`evictAfterMs`) and a timer reason | about 20 deleted | local |
| 4 | E5 + R5 | 2.9 KB for each resident (evaluator) and each loaded tenant (realtime) | about 6 | local |
| 5 | E4 + R4 (and A4's env) | 5.0-5.2 KB per admitted tenant in evaluator, realtime and api | about 10-15 | local |
| 6 | A1 + A2 + A3 + A5 (+ A11) | about 168-190 KB per tenant on every api pod; 4 knobs (`NS_POOL_API_TENANT_CACHE_MAX`, `_BUILD_CONCURRENCY`, `_BUILD_QUEUE`, `_BUILD_WAIT_MS`); 2 refusals (`API_TENANT_BUILD_OVERLOADED`, `API_TENANT_CACHE_CLOSED`); the build queue and its timers; the api's 10,000 cap; about 1 h of warm-up after a pod starts; one per-request graph build | about 300-500 | **cross-cutting** |
| 7 | E6 + R6 (after F2) | cells, 2 knobs (`NS_TENANT_STARTUP_CONCURRENCY`, `NS_TENANT_COLD_ALERT_MS`), the cold-alert timer, `TENANT_WARMING` in the evaluator runtime, a `maxTenants` cap; 352 B per tenant | about 120 remaining in `tenant-startup.js` plus about 20 in callers and tests | local |
| 8 | F1 | 3 refusal-by-cap paths (`REALTIME_DYNAMIC_TENANT_REFUSED`, `TENANT_REGISTRY_OVER_BOUND` making a role not ready, vcpool's whole-member `CONNECTOR_CONFIGURATION_UNAVAILABLE`), 1 drop path | about 40 across 8 files, plus deploy compose | local (core) + deploy |
| 9 | V2 | the whole-population read on each revision on every member, the population cap that fails the member closed, 0.78 KB per tenant | about 60-100 | local |
| 10 | A4 (transit provider) | 0.78 KB per tenant | about 10, and it must keep the trusted-provisioning property | local |

**Cross-cutting subset:** A1 with A2, A3, A5 and A11, as one change. It is the only artefact that changes an interface
an earlier PR carries: the port factory signature and the `storagePorts.resolve` seam used by the shipping handlers.
STATELESS-API-PORTS already owns it. A6 (label keys) must move with it. Everything else is local to the multitenant PR
and can be done while that PR is cut (C7(12)). F1 also touches the deploy compose bindings' `maxTenants`.

## Needed-state rows and their clauses

| id | state | clause |
|---|---|---|
| E1 | evaluator residents and work state | C8(1), C8(4) |
| E3, E12 | notification delivery state and tasks | C2(8) |
| E4, R4 (map) | admitted working set | C2(1) (live add) |
| E7 | verified projection signatures | C8(2) |
| E8 | scheduling and backoff | C2(3), C7(9) |
| E9, A10 | merged wakes and hints | C2(1), C2(6) |
| E10 | trusted metadata and settings | C2(5), C8(6) |
| E11 | owned roster | C2(1) |
| R1 | resident windows of watched tenants | C2(5), C2(7) |
| R2 | socket rosters and forwards | C2(4), C2(7), C2(11) |
| R3 | settings-applied entries | C2(5) |
| A6 | label key cache | C3(4) |
| A7 | restore generations (no bound) | C2(9), C6(5) |
| A8, A9, T1 (keys) | registry caches, human and management keys | C6(2) |
| V1 | connector sessions, bookmarks, backoff | C7(9); decisions `first-preview-no-push-provider`, `vcpool-egress-capacity` (no C clause covers vcpool) |
| D2 | move locks | C6(3) |

## For the contracts owner

- **C2(7)** states "the api's per-tenant state is a bounded LRU cache" and, through `api-tenant-cache-bounded-lru`,
  "only for overload with a typed refusal". Removing A1 and A2 needs this clause amended.
- **C2(7)** also says "tenants warm in the background with bounded concurrency". No role runs that path at the pile
  (F2).
- **R7** has no decision row; please confirm it is a leftover.
- **A7** (restore generations) has no bound. It grows with every tenant a pod sees. That is small per entry, but it is
  the only unbounded per-tenant map found.
- **V1** is covered by no C clause.

## Limits

- Bytes were measured for the small objects only (`artefacts/per-tenant-census-20261205/lab/`, local). The port and
  graph figures are API-HEAP's. Windows, residents and connector frames are not re-measured.
- "Breaks without it" is read-derived throughout. E6's claim that the first acquisition fails as clearly as the
  startup check does is not verified.
- Sizes are rough line counts from reading, not diffs.
- The sweep covered `lib/` at `0918c35bc` and the deploy socket-edge. The harness and `tools/` are out of scope.
