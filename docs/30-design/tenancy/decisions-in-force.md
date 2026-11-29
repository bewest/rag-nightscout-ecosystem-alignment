# Multitenant decisions in force

The original November 18 review indexed the anchored rows at `a0a8c3956d`. Subsequent programme decisions and amendments extend that index. This is a **read-derived** guide. Each linked [decision row](multitenancy-decisions.md) owns its policy and evidence. The [execution log](execution-log.md#candidate-5-qualification-and-nominal-discovery) identifies the candidate and what has been measured.

## In force

Rows marked **deferred** or **proposed** record a direction that is not yet adopted behavior.

### Programme

- [readiness-bar-3k-nominal](multitenancy-decisions.md#readiness-bar-3k-nominal) — *amended 2026-11-29 by benchmark-5k-10k and round4-fixture-deep-slice; venue amended by readiness-venue-split (paid dedicated nodes; the prepaid pair runs split cases).* **2026-11-28**: readiness is a 3k nominal run on the prepaid pair with cohort load and followers, plus depth at production memory; 10k is a headroom signal.
- [schema-freeze-per-round](multitenancy-decisions.md#schema-freeze-per-round) — **2026-11-28**: one storage lane owns every catalogue change in a round; after the freeze, only measured defects change it.
- [wave1-clean-sources-only](multitenancy-decisions.md#wave1-clean-sources-only) — **2026-11-28**: first staff wave moves clean, complete sources only; the platform refuses delivery and routing on a red load.
- [migration-translation-bounded](multitenancy-decisions.md#migration-translation-bounded) — **2026-11-28**: B1, translate what writers and clients produce, refuse and list the rest; numeric `_id` stays refused.
- [batch-write-deadline-separate](multitenancy-decisions.md#batch-write-deadline-separate) — **2026-11-28**: batch writes commit in bounded chunks under their own deadline; interactive writes keep 1 s.
- [fixture-template-clone](multitenancy-decisions.md#fixture-template-clone) — **2026-11-28**: runs reset by cloning a per-catalogue template database; smaller scales restore a tenant prefix (after lane H measures it). *Deferred 2026-11-28 by round3-evidence-pruned.*
- [forward-migrations-from-first-tenant](multitenancy-decisions.md#forward-migrations-from-first-tenant) — **2026-11-28**: from the first production tenant, catalogue changes ship as forward-only migrations.
- [resend-match-declared-typed-key](multitenancy-decisions.md#resend-match-declared-typed-key) — **2026-11-28, ratified (Q-S1)**: entries unique `(tenant, date, type)` replacing the time index; treatments match through the non-unique event-type index and keep both indexes; never through the filter compiler.
- [no-duplicate-records](multitenancy-decisions.md#no-duplicate-records) — **2026-11-28, narrowed**: one record per `_id`, `identifier` and entries `(date, type)`; same-time treatments stay distinct (BF-121).
- [partitioning-after-depth-measurement](multitenancy-decisions.md#partitioning-after-depth-measurement) — *superseded 2026-11-28 by round3-evidence-pruned.* **2026-11-28**: no partitioning in round 3; lane W's report and cold-read figures decide hash-by-tenant partitions in round 4.
- [record-identity-parity](multitenancy-decisions.md#record-identity-parity) — **2026-11-28**: identity as single site 16.0.0: ObjectId `_id` only, partial unique `identifier` adopted by clients, no derived client-id column, single site's bad-`_id` handling per collection; resend matches through typed indexes; supersedes `tie-order-strings-first` for multitenant.
- [nsclient-id-resend-removed](multitenancy-decisions.md#nsclient-id-resend-removed) — **2026-11-28, ratified**: `NSCLIENT_ID` resend matching goes (AAPS 2.8 and older only); multitenant in round 3, single site in a later release; supersedes both NSCLIENT_ID day bounds for multitenant.
- [end-state-candidate](multitenancy-decisions.md#end-state-candidate) — **2026-11-28**: one end-state candidate joins every in-flight input and the predictable fixes; qualified once, bisect only if red.
- [evidence-by-predictability](multitenancy-decisions.md#evidence-by-predictability) — **2026-11-28**: predictable changes need a targeted test with a red control; measurement only for what the code cannot predict.
- [retired-layout-test-arms-deleted](multitenancy-decisions.md#retired-layout-test-arms-deleted) — **2026-11-28**: test arms against a retired layout are deleted, not repaired.
- [round3-evidence-pruned](multitenancy-decisions.md#round3-evidence-pruned) — *amended 2026-11-28 by performance-track-first: the combined run splits into a 3k nominal run (served + followers, track 1) and a cohort-load run on the same fixture (track 2).* **2026-11-28**: readiness is measured at 3k with served load, followers (10 %) and a cohort at P = 2; bytes and depth from lane S's audit and lane D; no lane W, no 10k run, no partitioning, no template clone this round.
- [follower-share-assumed](multitenancy-decisions.md#follower-share-assumed) — **2026-11-28**: followers are a disjoint 10 % of tenants, a stated assumption until a census exists.
- [entries-key-collision-replies](multitenancy-decisions.md#entries-key-collision-replies) — **2026-11-28**: an entries write on another record's `(date, type)` is a resend (v3 200 dedup, socket v1 merge); an edit onto another key is 409.
- [devicestatus-identity-day-bound](multitenancy-decisions.md#devicestatus-identity-day-bound) — *Consolidated into `devicestatus-stream-contract`.* **2026-11-28**: device-status identity checked within the record's own day; by-id misses keep the fallback scan.
- [v3-default-sort-date-field](multitenancy-decisions.md#v3-default-sort-date-field) — **2026-11-28**: v3 search without a sort orders by the collection's date field in both modes (supersedes v3-default-sort-parity); `identifier` stays the first tie key, `settings` keeps today's order (census done).
- [leakproof-btree-lookups](multitenancy-decisions.md#leakproof-btree-lookups) — **2026-11-28, ratified 2026-11-29**: serving lookups under row-level security use a leakproof b-tree, or a narrow definer lookup that reads the tenant from the binding and returns keys only; anything else is a named, counted exception.
- [batch-partial-commit](multitenancy-decisions.md#batch-partial-commit) — **2026-11-28**: entries and treatments arrays chunk; device status stays one transaction; partial commit answers `STORAGE_COMMIT_UNKNOWN`.
- [nsclient-id-out-of-client-ids](multitenancy-decisions.md#nsclient-id-out-of-client-ids) — **2026-11-28**: `NSCLIENT_ID` leaves the multitenant treatment client-id fields, profile socket included.
- [legacy-move-identity-rules](multitenancy-decisions.md#legacy-move-identity-rules) — **2026-11-28**: derived stable ObjectIds, merge in staging, refuse missing clinical collections, list missing others.
- [id-kind-number-removed](multitenancy-decisions.md#id-kind-number-removed) — **2026-11-28**: no numeric id kind in any multitenant catalogue; other collections' string kind waits for round 4.
- [forward-migration-baseline](multitenancy-decisions.md#forward-migration-baseline) — **2026-11-28**: freeze builders and squash once at the first staff wave; later changes are new migrations under a prefix test.
- [performance-track-first](multitenancy-decisions.md#performance-track-first) — *amended 2026-11-28 by round4-storage-before-track2: after K, round-4 storage runs before track 2.* **2026-11-28**: track 1 (storage, operational fixes, freeze, 3k nominal run with followers and a rolling restart, volume report, sizing model) before track 2 (migration, cohort load, operations).
- [devicestatus-created-at-canonical](multitenancy-decisions.md#devicestatus-created-at-canonical) — *Consolidated into `devicestatus-stream-contract`.* **2026-11-28**: canonical device-status `created_at` on every write and in the move; `event_ms`, the follower-exception index and the infinity day go.
- [entries-date-always-present](multitenancy-decisions.md#entries-date-always-present) — **2026-11-28**: every entries row has a `date` (derived from `sysTime`/`dateString`, else server time as v1, socket included); the explicit-sysTime index and the dateless compiler path go.
- [k-1k-segment-built](multitenancy-decisions.md#k-1k-segment-built) — **2026-11-28**: K opens with the 1k served segment on the 3k restore; H lifts the fresh-copy `nextPoints` refusal before K.
- [api-rolling-update](multitenancy-decisions.md#api-rolling-update) — **2026-11-28**: Kubernetes api uses `RollingUpdate`, replicas from the binding input (two or more), a PodDisruptionBudget; no custom drain machinery; tenant-admin stays `Recreate`.
- [k-restart-correctness-gates](multitenancy-decisions.md#k-restart-correctness-gates) — **2026-11-28**: through K's rolling restart, isolation, accepted-write storage and the acceptance deadline stay gates; 5xx, uncertain writes and segment p95 are per-role signals; no "uninterrupted service" claim.
- [connector-nightscout-source-single-site-parity](multitenancy-decisions.md#connector-nightscout-source-single-site-parity) — **2026-11-28**: a Nightscout source in a tenant's settings runs in the connector pool as on a single site, its API secret in the tenant's Vault (not started).
- [k-1k-shakeout-first](multitenancy-decisions.md#k-1k-shakeout-first) — *amended 2026-11-29 by k-ladder-before-paid: the 3k prepaid case waits for the ladder.* **2026-11-28**: K is a fresh agent with a rebuilt brief; a 1k-only shake-out on the same 3k restore confirms restore, import tail, followers and every sizing-signal producer before the full case.
- [harness-merge-then-prune](multitenancy-decisions.md#harness-merge-then-prune) — **2026-11-28**: the round-3 harness branch merges to main at K's pin; after K one lane prunes the harness toward one K profile.
- [round4-storage-before-track2](multitenancy-decisions.md#round4-storage-before-track2) — *amended 2026-11-29 by round4-storage-scope and devicestatus-id-lookup-not-built.* **2026-11-28**: after K, round-4 storage (device-status id lookup, v3 date sort, `/history`, the not-started storage removals) precedes lane M and the cohort load; Codex DI retired.
- [perf-volume-closure](multitenancy-decisions.md#perf-volume-closure) — **2026-11-29**: performance and data-volume design closes after round 4 if its campaign shows scalable behaviour, acceptable volume and the gates; afterwards wave-1 counters drive storage work.
- [round4-storage-scope](multitenancy-decisions.md#round4-storage-scope) — *amended 2026-11-29 by cohort-independent-statements and round4-storage-split.* **2026-11-29**: one layout per collection, documents rebuilt in Node, v3 default sort, bounded device-status `/history`, scan counter, pool-topology catalogue removal; lane M declares its catalogue needs before the freeze.
- [cohort-independent-statements](multitenancy-decisions.md#cohort-independent-statements) — **2026-11-29**: round-4 acceptance: every ordinary serving statement's pages are independent of the tenant's history depth and of unrelated tenant count, or a named, counted exception; page counts are signals.
- [evaluator-switches-adopted](multitenancy-decisions.md#evaluator-switches-adopted) — **2026-11-29**: round 4 makes the resident working set, encode-delta, window levers and canonical prepass the only path (off-paths and differentials deleted; `NS_EVALUATOR_RESIDENT_MAX` stays as the memory bound); `NS_CLOCK_LATE_STAMP` is deleted if chunked batches already bound the clock hold, else adopted.
- [devicestatus-id-lookup-not-built](multitenancy-decisions.md#devicestatus-id-lookup-not-built) — *Consolidated into `devicestatus-stream-contract`.* **2026-11-29**: `MT-R4-DS-ID-LOOKUP` is not built; the ruled fallback stands and the scan counter decides from wave-1 counts.
- [benchmark-5k-10k](multitenancy-decisions.md#benchmark-5k-10k) — **2026-11-29**: one fixed-shape headroom case per freeze, 5k then 10k on one restore, correctness strict and the rest signals; paid capacity only under k-ladder-before-paid.
- [round4-fixture-deep-slice](multitenancy-decisions.md#round4-fixture-deep-slice) — **2026-11-29**: the round-4 3k fixture includes 100 tenants × 365 days built through the write and seal path.
- [evaluator-memory-round4](multitenancy-decisions.md#evaluator-memory-round4) — *Frame hash retires, [realtime-window-read-ordered](multitenancy-decisions.md#realtime-window-read-ordered).* **2026-11-29**: round 4 takes EM's C1 (no frame kept after commit), C2 (one device-status copy in the resident window; part (b) not built: the Glooko checkpoint delete is routine) and C3 (memory plan from median use), in lane EV4 beside storage; output byte-identical.
- [label-dictionary-tenant-btree](multitenancy-decisions.md#label-dictionary-tenant-btree) — **2026-11-29**: keep the per-tenant label dictionary; a unique b-tree `(tenant_id, kind, value)` replaces the hash exclusion and intern uses plain predicates (P1); serving reads bind the integer tenant key, load the tenant's label map once and decode in Node (P3).
- [round4-storage-split](multitenancy-decisions.md#round4-storage-split) — **2026-11-29**: S4a owns the catalogue and integrates round 4; S4b the Node rebuild; S4c bounded reads and the scan counter; one freeze; pruning and a retired-names smoke check are part of the round.
- [round3-paid-run-skipped](multitenancy-decisions.md#round3-paid-run-skipped) — **2026-11-29**: no paid run on the round-3 freeze; the first paid run is round 4's 3k case and 5k → 10k benchmark.
- [write-volume-before-round4-freeze](multitenancy-decisions.md#write-volume-before-round4-freeze) — **2026-11-29**: lane WV attributes WAL per request and tenant-day and checks a statement-cost model before the round-4 freeze; WAL is a signal.
- [devicestatus-row-locality-bounded](multitenancy-decisions.md#devicestatus-row-locality-bounded) — *Consolidated into `devicestatus-stream-contract`.* **2026-11-29**: S4a sweeps device status early, beside P1; reads bounded by examined rows (about one page per row at most) are a counted exception; only growth beyond that stops the lane; no locality machinery in round 4.
- [evaluator-residency-measure-then-cap](multitenancy-decisions.md#evaluator-residency-measure-then-cap) — **2026-11-29**: round 4 keeps every owned tenant resident; EV4 measures one non-resident evaluation on S4b's head; if the data supports it, the resident limit is set from active tenants through existing eviction (deploy defaults, with the numbers).
- [readiness-venue-split](multitenancy-decisions.md#readiness-venue-split) — **2026-11-29**: the 3k readiness case and the 5k → 10k benchmark run on paid dedicated nodes; the prepaid pair runs two split cases first (storage at scale without the evaluator; a 200–500-tenant full-stack shake-out), with the driver off the pair where possible.
- [devicestatus-stream-contract](multitenancy-decisions.md#devicestatus-stream-contract) — **2026-11-29, ratified**: device status is a two-tier per-tenant stream: hot rows (edits in place), immutable sealed tenant-days (whole-day rewrite), identity per day, time- or cursor-bounded reads, hinted by-id access with a counted fallback; consolidates five device-status rows.
- [k-ladder-before-paid](multitenancy-decisions.md#k-ladder-before-paid) — **2026-11-29**: no paid run yet; a minimum ladder on workstation kind (KL) and the prepaid pair (KP) plus read-only evaluator memory (EM) shows repeatable scaling first, then a paid plan with a budget. The 1k shake-out did not fit: rendered requests are 7.2 cores and 18.7 GiB against 4.4 cores and 7.5 GiB free.

### Data model, storage and isolation

- [d1](multitenancy-decisions.md#d1) — Multitenant service is the design target; self-hosted single-tenant stays first-class permanently.
- [d2](multitenancy-decisions.md#d2) — Shared logical storage with a tenant discriminator, not a database per tenant.
- [d3](multitenancy-decisions.md#d3) — PostgreSQL with RLS; serving connections never own tables or bypass RLS; binding is transaction-local.
- [d4](multitenancy-decisions.md#d4) — MongoDB stays permanent for single-tenant sites; adapter changes preserve single-tenant behavior.
- [d8](multitenancy-decisions.md#d8) — API v3's closed operator set is the query contract; `mingo` is a differential check inside the client corpus ([client-corpus-reference](multitenancy-decisions.md#client-corpus-reference)).
- [d11](multitenancy-decisions.md#d11) — Devicestatus: generated columns for indexed fields only; body kept as JSONB.
- [d18](multitenancy-decisions.md#d18) — Well-known and controller-owned typed declarations; the hub records and observes, never derives dosing state.
- [d19](multitenancy-decisions.md#d19) — Content-addressed definitions separate from leased instances; one device source of record per channel role.
- [d20](multitenancy-decisions.md#d20) — `identifier` is client sync identity; `_id` is the hub key; quirks are version-scoped.
- [exclusive-application-postgres-ownership](multitenancy-decisions.md#exclusive-application-postgres-ownership) — Nightscout owns its PostgreSQL namespaces; other direct database writers are unsupported.
- [view-reads-total-order](multitenancy-decisions.md#view-reads-total-order) — Explicit total order, one rule in SQL and in process; the tie key is now `_id` ([id-tie-break](multitenancy-decisions.md#id-tie-break)).
- [id-tie-break](multitenancy-decisions.md#id-tie-break) — Read ties break on `(id_kind, _id)`; first-match writes keep earliest insertion via `resend_order`; counter, trigger and ordinal indexes removed (on branch `codex/storage-lean-20261125`).
- [tie-order-strings-first](multitenancy-decisions.md#tie-order-strings-first) — *Superseded for multitenant by record-identity-parity.* String `_id`s sort before ObjectIds (MongoDB order); a binary `_id` encoding tags both kinds (not started).
- [resend-duplicate-winner](multitenancy-decisions.md#resend-duplicate-winner) — Keep distinct treatments sharing a fallback key. A v1 resend updates the single-site winner, the earlier insertion when identifier and date also tie.
- [strict-clinical-dates](multitenancy-decisions.md#strict-clinical-dates) — From 16.0.0, both modes store `date` as epoch milliseconds. API v3 keeps its documented input conversions and offset handling. Invalid time fields are refused, allowing storage to drop type bracketing.
- [fractional-epoch-date](multitenancy-decisions.md#fractional-epoch-date) — **2026-11-28**: a fractional entry `date` (NightscoutKit/Loop) is accepted and stored exactly in both modes; multitenant column `double precision` (not started).
- [storage-volume-budget](multitenancy-decisions.md#storage-volume-budget) — **2026-11-28**: multitenant bytes about 1.2–2x MongoDB, indexes included; indexes for core fields and real queries, no duplicates (a signal, not a gate).
- [storage-index-set-from-use-cases](multitenancy-decisions.md#storage-index-set-from-use-cases) — Indexes chosen from real queries, not MongoDB's list; four per collection plus treatments' eventType (not started).
- [typed-core-extras](multitenancy-decisions.md#typed-core-extras) — Entries and treatments: typed columns plus an `extras` jsonb; whole-document jsonb goes (not started).
- [integer-tenant-key](multitenancy-decisions.md#integer-tenant-key) — 4-byte tenant key inside an installation, mapped from the registry uuid (not started).
- [devicestatus-tenant-day-seal](multitenancy-decisions.md#devicestatus-tenant-day-seal) — *Consolidated into `devicestatus-stream-contract`.* Device status hot rows for 72 h, then one compressed row per tenant-day; replaces hour chunks and the 0103 seal (not started).
- [strict-scalar-fields](multitenancy-decisions.md#strict-scalar-fields) — Both modes from 16.0.0: arrays and objects refused in single-value fields, `identifier` included (not started).
- [write-clock-kept-until-measured](multitenancy-decisions.md#write-clock-kept-until-measured) — Write clock stays for v3 history; settle ceiling reopened only on a capacity measurement of clock wait.
- [numeric-strings-converted](multitenancy-decisions.md#numeric-strings-converted) — Both modes from 16.0.0: plain decimal strings in number fields become numbers at write; other strings refused (not started).
- [canonical-date-text](multitenancy-decisions.md#canonical-date-text) — Both modes: `dateString`, `sysTime`, `created_at` stored as canonical UTC ISO, offset in `utcOffset`; `dateString` within 1 s of `date` or refused (not started).
- [empty-number-absent](multitenancy-decisions.md#empty-number-absent) — Both modes: `""`, `false` or `null` in a number field is absent and not stored, never a 400 (not started).
- [client-corpus-reference](multitenancy-decisions.md#client-corpus-reference) — Compatibility means what clients send and rely on (the client corpus); outside it single site answers natively and multitenant answers or returns a stable 4xx, never emulates. Amends d8.
- [machinery-admission](multitenancy-decisions.md#machinery-admission) — New tables, columns, indexes, triggers, locks, roles or parameters name their consumer and evidence; bigger additions ask first; handoffs list added/removed.
- [invariants-ratified-by-maintainer](multitenancy-decisions.md#invariants-ratified-by-maintainer) — Agent-written invariants stay *proposed* until ratified with a named consumer.
- [freeze-machinery-review](multitenancy-decisions.md#freeze-machinery-review) — One fresh-context machinery review at the lean storage freeze; advisory.
- [declared-types-trusted](multitenancy-decisions.md#declared-types-trusted) — Schema-declared single-value fields refuse arrays/objects by one rule; storage, filters, matching and restore assume the declared type, no array branches (not started).
- [one-multitenant-layout](multitenancy-decisions.md#one-multitenant-layout) — Delete the multitenant document-layout catalogues once the lean freeze qualifies; one layout per collection (not started).
- [unjustified-storage-columns-dropped](multitenancy-decisions.md#unjustified-storage-columns-dropped) — Drop `received_ms`, the treatment key index with `key_exempt` and its retry, and entries `resend_order` (not started).
- [write-clock-history-arms](multitenancy-decisions.md#write-clock-history-arms) — The write clock serves only v3 history no-missed-write (arms settled by [multitenant-requires-write-clock](multitenancy-decisions.md#multitenant-requires-write-clock)).
- [multitenant-requires-write-clock](multitenancy-decisions.md#multitenant-requires-write-clock) — Arm (a) per-tenant clock row is kept; multitenant requires `writeClock`; floor checks move to `admin` (narrowed by [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal): floors are operation postconditions).

### Roles, listeners and horizontal shape

- [statefulset-ordinal-scaling](multitenancy-decisions.md#statefulset-ordinal-scaling) — Evaluator and realtime are StatefulSets, ordinal from the hostname, K = replicas (one env value), one headless Service; api is a Deployment; cohort and participant manifest deleted. Evaluator K is bound at seed only under pgstream; writer-driven fixtures are K-free, one seed serves any K (amended 2026-11-20).
- [d5](multitenancy-decisions.md#d5) — One core; stateless `api`, change-driven `evaluator`, fan-out `realtime`, connector `vcpool`; `single` keeps its server.
- [d16](multitenancy-decisions.md#d16) — Separate data, owner and operator sockets, multiplexed by tenant, not duplicated per tenant.
- [d21](multitenancy-decisions.md#d21) — One executable: `single`, `multitenant <role>[,<role>…]` and operator tools.
- [d23](multitenancy-decisions.md#d23) — Realtime is a reader; every socket write and alarm ack is forwarded to `api`.
- [d7](multitenancy-decisions.md#d7) — Operator plane is credential-free and secured by unreachability (narrowed by [admin-plane-same-address-different-port](multitenancy-decisions.md#admin-plane-same-address-different-port)).
- [admin-plane-same-address-different-port](multitenancy-decisions.md#admin-plane-same-address-different-port) — Admin listener may share the API address on another port; never all interfaces.
- [internal-service-contracts](multitenancy-decisions.md#internal-service-contracts) — Internal APIs: separate service contracts per listener; no new bearer authentication (narrowed by [internal-listener-ory-pattern](multitenancy-decisions.md#internal-listener-ory-pattern)).
- [internal-listener-ory-pattern](multitenancy-decisions.md#internal-listener-ory-pattern) — One private `serve.internal` listener per role, Ory-style (narrowed by [k1-per-role-deployments](multitenancy-decisions.md#k1-per-role-deployments)).
- [internal-listener-graceful-shutdown](multitenancy-decisions.md#internal-listener-graceful-shutdown) — On SIGTERM the internal listener drains in-flight calls up to a deadline.
- [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership) — Evaluator and realtime processes own `slice(hash(tenant), K)`; proxy routes match; changing K is a restart.
- [legacy-topology-retirement](multitenancy-decisions.md#legacy-topology-retirement) — Legacy pools and leases retire. [Writer-driven transport](multitenancy-decisions.md#writer-driven-transport-direction) replaces the native stream input.
- [pool-primitive-shared](multitenancy-decisions.md#pool-primitive-shared) — One pool-membership primitive, kinds kept separate (narrowed by [legacy-topology-retirement](multitenancy-decisions.md#legacy-topology-retirement): kept for connectors).
- [census-operational-list](multitenancy-decisions.md#census-operational-list) — Operational catalogues are listed explicitly and excluded from per-tenant restore, export and deletion.
- [pool-member-hygiene](multitenancy-decisions.md#pool-member-hygiene) — Pool members reclaim stale sockets and wait-and-alert instead of exiting.
- [cohort-pod-not-scaled](multitenancy-decisions.md#cohort-pod-not-scaled) — Never scale the all-roles monolith horizontally (narrowed by [k1-per-role-deployments](multitenancy-decisions.md#k1-per-role-deployments)).
- [vcpool-egress-capacity](multitenancy-decisions.md#vcpool-egress-capacity) — Connector pools are sized against upstream quotas; core reports upstream refusals per member.
- [evaluator-scale-direction](multitenancy-decisions.md#evaluator-scale-direction) — Profile first, then K evaluator processes; no coalescing window (narrowed by [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership): not urgent).

### Platform/application boundary, startup and simplification

- [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal) — No configuration-digest certificate and no per-tenant verified floor; migration Job plus schema check; a range of single-concern health endpoints.
- [config-few-dozen-env](multitenancy-decisions.md#config-few-dozen-env) — A few dozen environment settings (about 74 is fine) plus minimal PostgreSQL bookkeeping; per-role JSON documents retire.
- [predictable-fixes-then-test](multitenancy-decisions.md#predictable-fixes-then-test) — Predictable simplifications run affected tests only, no per-item break-it control; qualify the joined candidate once.
- [provisioning-secrets-in](multitenancy-decisions.md#provisioning-secrets-in) — Secrets flow into Jobs and roles, never out of a Pod; one apply converges.
- [prometheus-metrics-narrow](multitenancy-decisions.md#prometheus-metrics-narrow) — official Prometheus Node client (`@prometheus-io/client`), `/metrics` on an internal port, opt-in, multitenant roles only (not the classic server); no tenant-id labels; one Prometheus Pod plus `postgres_exporter` per lab run, TSDB snapshot retained; per-input events still decide verdicts; no OTel tracing now. Supersedes metrics-endpoint-deferred.
- [storage-events-single-tenant-parity](multitenancy-decisions.md#storage-events-single-tenant-parity) — `/storage` socket events fire for exactly the write paths a single site uses.
- [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) — **Adopted 2026-11-21**: the api is the only writer; post-commit hints to the owning evaluator and realtime; level-triggered recompute plus sweep; pgstream, its slot and the storage-event journal retire.
- [stateful-evaluator-resident-window](multitenancy-decisions.md#stateful-evaluator-resident-window) — *Frame leaves the compared output, [realtime-window-read-ordered](multitenancy-decisions.md#realtime-window-read-ordered).* **Adopted 2026-11-21**: each evaluator slice keeps its tenants' windows resident and updates them from the pending mark; memory is planned per resident; output byte-identical to the full rebuild.
- [evaluator-k-planned-restart](multitenancy-decisions.md#evaluator-k-planned-restart) — K changes by planned restart with headroom; no logical-shard map, live K change or hash change.
- [prerelease-schema-in-place](multitenancy-decisions.md#prerelease-schema-in-place) — No operator databases yet: multitenant schema and migrations change in place or are squashed to a baseline; no data migrations; fixtures are rebuilt; two-step migrations start at the first operator release.
- [platform-application-boundary](multitenancy-decisions.md#platform-application-boundary) — Application assumes a verified platform and fails closed; it never re-verifies the platform while serving.
- [brittle-check-removal](multitenancy-decisions.md#brittle-check-removal) — Checks that refuse for anything other than a product property are removed; run identity is image digest plus run configuration.
- [unclear-rows-resolved](multitenancy-decisions.md#unclear-rows-resolved) — The six Unclear questions resolved toward removal (desired count, writer census, revision wake, cost step A, idle witness, move readiness).
- [architecture-justified-removal](multitenancy-decisions.md#architecture-justified-removal) — Machinery from an obsolete design is removed on architecture grounds with correctness controls, no measurement.
- [serial-machinery-retirement](multitenancy-decisions.md#serial-machinery-retirement) — Remove serial machinery the streaming design no longer needs, rather than tune it.
- [operable-architecture-first](multitenancy-decisions.md#operable-architecture-first) — Simplified, runnable, operable architecture first; performance work is lower priority meanwhile.
- [boot-independent-of-tenants](multitenancy-decisions.md#boot-independent-of-tenants) — Serving boot is independent of tenant count; expensive platform verification runs on `admin` (narrowed by [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal): no verification record or proof).
- [catalogue-verification-admin-owned](multitenancy-decisions.md#catalogue-verification-admin-owned) — Admin verifies the catalogue once per deployment; serving keeps one cheap fail-closed check (narrowed by [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal): migration Job plus schema-version check).
- [stable-evaluator-runtime](multitenancy-decisions.md#stable-evaluator-runtime) — Evaluator runs on a stable schema; relevant DDL after startup stops it with a typed code.
- [migration-rehearsal-separate](multitenancy-decisions.md#migration-rehearsal-separate) — Migrations are rehearsed as scheduled maintenance, separate from performance and acceptance runs.
- [multitenant-upgrade-shape](multitenancy-decisions.md#multitenant-upgrade-shape) — Platform rolls processes; core supplies two-step migrations and checks (narrowed by [stable-evaluator-runtime](multitenancy-decisions.md#stable-evaluator-runtime)).
- [tenant-local-startup-admission](multitenancy-decisions.md#tenant-local-startup-admission) — A suspended tenant never prevents other tenants becoming ready after a restart.
- [tenant-defect-tenant-scoped](multitenancy-decisions.md#tenant-defect-tenant-scoped) — A defect in one tenant's state refuses that tenant only; deployment defects refuse startup.
- [readiness-serve-then-warm](multitenancy-decisions.md#readiness-serve-then-warm) — A role is ready when its own dependencies are up; tenants warm in the background (narrowed for the api by [api-tenant-cache-bounded-lru](multitenancy-decisions.md#api-tenant-cache-bounded-lru)).
- [api-tenant-cache-bounded-lru](multitenancy-decisions.md#api-tenant-cache-bounded-lru) — The api's per-tenant state is a bounded LRU optimization; a miss builds inline; restart cost is independent of tenant count.
- [datastore-loss-recover-in-place](multitenancy-decisions.md#datastore-loss-recover-in-place) — On PostgreSQL loss a role reports unhealthy, reconnects and rebuilds; exits only past a bound.
- [datastore-loss-before-window-retirement](multitenancy-decisions.md#datastore-loss-before-window-retirement) — Move datastore-loss recovery to a connection probe before retiring the operation window.
- [lane-failure-recover-in-place](multitenancy-decisions.md#lane-failure-recover-in-place) — A failed session lane is replaced in place, never hiding an uncertain completion.
- [compose-restart-on-failure](multitenancy-decisions.md#compose-restart-on-failure) — Compose production default is `restart: on-failure`; tests may disable restart.
- [pg-connection-budget](multitenancy-decisions.md#pg-connection-budget) — Deploy sizes `max_connections` from the declared per-role connection budget.
- [pg-connection-pooler-allowed](multitenancy-decisions.md#pg-connection-pooler-allowed) — PgBouncer and/or a larger `max_connections` meet the budget as K grows; check session state before transaction pooling.

### Deployment repository and Kubernetes

- [d12](multitenancy-decisions.md#d12) — Alignment holds tooling and evidence; shipping code and tests live in `cgm-remote-monitor`.
- [platform-home-nightscout-deploy](multitenancy-decisions.md#platform-home-nightscout-deploy) — Platform concerns without a core home move to `nightscout-deploy`.
- [deploy-tree-home-now](multitenancy-decisions.md#deploy-tree-home-now) — `nightscout-deploy` holds the Compose tree now (narrowed by [deployment-plan-contract](multitenancy-decisions.md#deployment-plan-contract)).
- [deployment-plan-contract](multitenancy-decisions.md#deployment-plan-contract) — One deployment plan in deploy, checked against a contract core publishes.
- [core-static-plan-retired](multitenancy-decisions.md#core-static-plan-retired) — Core's static Compose plan retires; core tests use a small registry-mode fixture plan.
- [deploy-repo-readme](multitenancy-decisions.md#deploy-repo-readme) — The deploy README addresses operators: what runs, how to run it, the pinned core commit.
- [k1-per-role-deployments](multitenancy-decisions.md#k1-per-role-deployments) — *api amended 2026-11-28 by [api-rolling-update](multitenancy-decisions.md#api-rolling-update).* Kubernetes: one Deployment per role, `Recreate`, per-role Services; migrations as Jobs before serving (narrowed by [statefulset-ordinal-scaling](multitenancy-decisions.md#statefulset-ordinal-scaling): evaluator and realtime are StatefulSets).
- [kubernetes-idiomatic-operations](multitenancy-decisions.md#kubernetes-idiomatic-operations) — Use Kubernetes ordering, digests, quotas, probes and in-cluster Jobs instead of re-proving guarantees.
- [k8s-platform-proofs-to-deploy](multitenancy-decisions.md#k8s-platform-proofs-to-deploy) — Kubernetes runs stop selecting opt-in platform proofs; one fit check and image publication move to deploy.
- [tanka-binding-parallel](multitenancy-decisions.md#tanka-binding-parallel) — The Kubernetes binding is a Tanka-style Jsonnet environment in `nightscout-deploy`.

### Tenant registry, resolution, ingress and provisioning

- [d10](multitenancy-decisions.md#d10) — Slug is a unique host label; trusted resolution maps host to label to stable tenant id.
- [d15](multitenancy-decisions.md#d15) — `single` reads the environment; multitenant per-tenant values come from storage under policy.
- [tenant-registry](multitenancy-decisions.md#tenant-registry) — Tenants and aliases live in a PostgreSQL registry (narrowed by [event-driven-reset](multitenancy-decisions.md#event-driven-reset): refresh signal).
- [provisioning-split](multitenancy-decisions.md#provisioning-split) — Provisioning is an `admin` operation every caller uses; no caller writes provisioning rows directly.
- [operator-rest-api](multitenancy-decisions.md#operator-rest-api) — Operator operations are a versioned REST API on `admin`; reachability, not core, controls callers.
- [static-mode-lab-flag](multitenancy-decisions.md#static-mode-lab-flag) — A role refuses a `tenants` list unless `MULTITENANT_STATIC_TENANTS=lab`; static mode then retires.
- [tenant-live-add](multitenancy-decisions.md#tenant-live-add) — Running evaluator and realtime pick up newly provisioned tenants without restart (separate lane).
- [registry-connector-definitions](multitenancy-decisions.md#registry-connector-definitions) — Connector definitions are durable tenant configuration; endpoint and credential values stay in tenant secrets.
- [operator-repair-scope](multitenancy-decisions.md#operator-repair-scope) — Use provision for creation, inspect for diagnosis and known-good backups for exceptional recovery. Factory reset preserves clinical data and credentials.
- [deployment-signing-secret](multitenancy-decisions.md#deployment-signing-secret) — Vault keeps only the per-tenant `data` key; tenant signing keys derive in process from one deployment secret (file via Vault Agent or Secret); no signing key in PostgreSQL; issuance never calls Vault; one Kubernetes Secret delivers the signing secret; the api `ns-access+jwt` data verifier, `verifyLegacyCredential` and the api `access` namespace retire (2026-11-20).
- [one-call-usable-provisioning](multitenancy-decisions.md#one-call-usable-provisioning) — One bulk admin call returns usable tenants (owner, subject, credential in the provisioning transaction); the harness prefers an exact key and verifies a bootstrap migration receipt when restoring a compatible writer-driven Kubernetes fixture from an ancestor (amended 2026-11-21).
- [deployment-ingress-peer-list-trust](multitenancy-decisions.md#deployment-ingress-peer-list-trust) — One explicit peer list serves tenant selection and `TRUST_PROXY`; empty refuses startup.
- [edge-forwarded-headers-left](multitenancy-decisions.md#edge-forwarded-headers-left) — The edge keeps forwarding its headers; core's selector refusal is the control.
- [failed-login-delay-core](multitenancy-decisions.md#failed-login-delay-core) — Failed authentication delays the next request as on a single site, keyed on the real client address.
- [deployment-admission-probes-and-trust-record](multitenancy-decisions.md#deployment-admission-probes-and-trust-record) — Production admission needs a written trust record plus spoof, conflict and outage probes.

### Identity, credentials and secrets

- [d13](multitenancy-decisions.md#d13) — No deployment-wide secret on any multitenant interface; each tenant keeps its own root credential.
- [d14](multitenancy-decisions.md#d14) — Per-tenant signing authority; resolve the tenant before examining a credential.
- [d17](multitenancy-decisions.md#d17) — Devices keep native tenant credentials; humans use shared optional OIDC (narrowed by [deployment-identity-generic-adapter-authentik-reference](multitenancy-decisions.md#deployment-identity-generic-adapter-authentik-reference)).
- [d22](multitenancy-decisions.md#d22) — Effective settings layer code, operator, owner and pins under project floors; secrets are a separate component.
- [shared-oidc-provider-renewal](multitenancy-decisions.md#shared-oidc-provider-renewal) — One optional OIDC integration for both modes, provider-backed renewal first, `ENABLE=oidc`.
- [oidc-provider-outage-existing-access](multitenancy-decisions.md#oidc-provider-outage-existing-access) — During provider outage, existing access lasts until expiry; no new login or renewal.
- [human-session-outage-and-logout](multitenancy-decisions.md#human-session-outage-and-logout) — Pointer anchor; the policy lives in the provider-outage row above.
- [human-session-idle-scope-management-only](multitenancy-decisions.md#human-session-idle-scope-management-only) — Idle and absolute lifetimes apply to management sessions only; data viewing is unchanged.
- [human-session-logout-local-first](multitenancy-decisions.md#human-session-logout-local-first) — Logout invalidates the Nightscout session first, then the browser credential, then the provider.
- [human-session-renewal-fenced](multitenancy-decisions.md#human-session-renewal-fenced) — Concurrent renewal is fenced and idempotent per session; never resurrects revoked state.
- [human-session-transport-cookie-default](multitenancy-decisions.md#human-session-transport-cookie-default) — HttpOnly cookie is the default browser transport under OIDC; direct-token mode remains.
- [deployment-identity-generic-adapter-authentik-reference](multitenancy-decisions.md#deployment-identity-generic-adapter-authentik-reference) — Generic OIDC adapter; Authentik intended reference if it passes the proof; Kratos fallback.
- [oidc-browser-discovery-opt-in](multitenancy-decisions.md#oidc-browser-discovery-opt-in) — The browser looks for a human session only on pages marked OIDC-enabled.
- [single-site-oidc-identity-list](multitenancy-decisions.md#single-site-oidc-identity-list) — Single-site OIDC: an operator list maps identities to existing roles, with a fallback role.
- [single-site-oidc-list-authoritative](multitenancy-decisions.md#single-site-oidc-list-authoritative) — The single-site identity list is re-applied at each start and removes delisted people.
- [registry-oidc-origins](multitenancy-decisions.md#registry-oidc-origins) — In registry mode OIDC derives each tenant's origin from its resolved alias.
- [deployment-secrets-ladder-vault-all-stages](multitenancy-decisions.md#deployment-secrets-ladder-vault-all-stages) — Vault Transit at every stage (narrowed by [vault-agent-sidecar](multitenancy-decisions.md#vault-agent-sidecar): no login adapter in core).
- [vault-agent-sidecar](multitenancy-decisions.md#vault-agent-sidecar) — Vault Agent sidecar handles auth and renewal; the app reads the token file at call time.
- [vault-one-approle-per-deployment](multitenancy-decisions.md#vault-one-approle-per-deployment) — One AppRole per deployment; tenant separation comes from application authority and RLS.
- [vault-approle-lockout-off](multitenancy-decisions.md#vault-approle-lockout-off) — Vault user lockout is disabled for the deployment's single AppRole login.
- [vault-readiness-honest](multitenancy-decisions.md#vault-readiness-honest) — Vault is Ready only when it can serve; a sealed restart stops the run; unseal automation is staged toward production.
- [integration-credential-parts](multitenancy-decisions.md#integration-credential-parts) — Integration credentials split into operator-owned and owner-owned parts; neither reads the other's.
- [tenant-root-secret-owner-control](multitenancy-decisions.md#tenant-root-secret-owner-control) — Owners can reveal (after re-authentication), audit, rotate and set the tenant root secret.
- [authorize-cost-first](multitenancy-decisions.md#authorize-cost-first) — Cut per-authorization cost before API scale-out (narrowed by [authority-recheck-deferred](multitenancy-decisions.md#authority-recheck-deferred)).
- [legacy-decision-reuse-60s](multitenancy-decisions.md#legacy-decision-reuse-60s) — Optional legacy-credential decision reuse, 60 s default, off by default (narrowed by [authority-recheck-deferred](multitenancy-decisions.md#authority-recheck-deferred)).
- [authority-recheck-deferred](multitenancy-decisions.md#authority-recheck-deferred) — **Deferred**: no authority cache or epoch machinery this round; revocation stays immediate.

### Owner, root and subject authority

- [authority-split-diagram](multitenancy-decisions.md#authority-split-diagram) — Figure: root, owner and operator authorities as decided 2026-11-10.
- [tenant-root-single-site-parity](multitenancy-decisions.md#tenant-root-single-site-parity) — Tenant `API_SECRET` has single-site authority; never owner or operator authority.
- [root-may-edit-owner-subjects](multitenancy-decisions.md#root-may-edit-owner-subjects) — Root may edit or delete any subject; removing the last usable owner is refused.
- [root-role-edit-delete](multitenancy-decisions.md#root-role-edit-delete) — Root may edit role permissions; renaming, or deleting a held role, is refused.
- [root-grant-ceiling-default-all](multitenancy-decisions.md#root-grant-ceiling-default-all) — Root may grant any tenant data permission unless the operator narrows the list.
- [admin-role-subjects-use-admin-tools](multitenancy-decisions.md#admin-role-subjects-use-admin-tools) — Subjects granted `admin:api:subjects:*` use the admin tools with their own token.
- [owner-credentials-single-tenant-equivalent](multitenancy-decisions.md#owner-credentials-single-tenant-equivalent) — Owners manage subjects and roles with any single-tenant Shiro string, wildcards included.
- [permission-tightening-applies-to-both](multitenancy-decisions.md#permission-tightening-applies-to-both) — Any permission tightening is a separate proposal applying to single and multitenant alike.
- [owner-may-revoke-subjects](multitenancy-decisions.md#owner-may-revoke-subjects) — An owner may revoke subjects on their own site.
- [preview-operator-assisted-ownership](multitenancy-decisions.md#preview-operator-assisted-ownership) — First-preview ownership changes are operator-assisted; self-service comes later.
- [owner-settings-projected-catalogue](multitenancy-decisions.md#owner-settings-projected-catalogue) — Owner-writable settings are the projected display catalogue plus plugin `enable`; others refuse.
- [owner-alarm-thresholds](multitenancy-decisions.md#owner-alarm-thresholds) — Glucose thresholds and alarm enables are owner-writable, bounded 30–600 mg/dL.
- [owner-integrations-none-first-preview](multitenancy-decisions.md#owner-integrations-none-first-preview) — No owner-configurable integrations in the first preview.

### Tenant activity and deletion lifecycle

- [tenant-activity-states-diagram](multitenancy-decisions.md#tenant-activity-states-diagram) — Figure: active, paused and suspended states as decided 2026-11-10.
- [activity-is-pause-suspend](multitenancy-decisions.md#activity-is-pause-suspend) — Activity is pause or suspend only; paused sites store uploads but compute no alarms.
- [activity-adopted-semantics-wiring](multitenancy-decisions.md#activity-adopted-semantics-wiring) — Suspend refuses ingest and reads; pause blocks reads and UI while uploads continue.
- [owner-may-pause](multitenancy-decisions.md#owner-may-pause) — Owners may pause their own site; only the operator suspends and deletes.
- [activity-row-always-provisioned](multitenancy-decisions.md#activity-row-always-provisioned) — Every tenant has an activity row; an unreadable row stops that tenant's evaluator only.
- [suspended-refusal-423](multitenancy-decisions.md#suspended-refusal-423) — Suspended and paused refusals return 423 (narrowed by [restore-fence-generation](multitenancy-decisions.md#restore-fence-generation): retryable during restore).
- [d6-activity-control-path](multitenancy-decisions.md#d6-activity-control-path) — Paused or suspended tenants do no evaluator or realtime data work; detection needs no data write.
- [connector-pause-gap-accepted](multitenancy-decisions.md#connector-pause-gap-accepted) — A connector started while paused waits for unpause; no data is lost.
- [deletion-request-auto-pauses](multitenancy-decisions.md#deletion-request-auto-pauses) — An owner's deletion request pauses the site; cancelling restores the earlier state.
- [preview-deletion-confirmation](multitenancy-decisions.md#preview-deletion-confirmation) — Deletion needs an explicit request and operator confirmation; no mandatory waiting period.
- [platform-backup-and-test-fixtures](multitenancy-decisions.md#platform-backup-and-test-fixtures) — The deployment manages PostgreSQL and Vault backup, rollback and seeded fixture copies.
- [tenant-copy-export](multitenancy-decisions.md#tenant-copy-export) — Core exports per-tenant COPY data with a digest manifest and restores it under the tenant fence.
- [tenant-deletion-key-retention](multitenancy-decisions.md#tenant-deletion-key-retention) — Deletion keeps Transit keys and export artifact 30 days, then the operator destroys keys.
- [key-destruction-removes-export](multitenancy-decisions.md#key-destruction-removes-export) — Key destruction also removes the export artifact file, in the same audit entry.
- [export-removal-no-retry](multitenancy-decisions.md#export-removal-no-retry) — A repeat destruction reports the recorded removal outcome; it does not retry.

### Restore and recovery

- [legacy-move-archive-contract](multitenancy-decisions.md#legacy-move-archive-contract) — **2026-11-27**: per-tenant archive contract owned by core; streaming COPY into staging, applied through product keys; initial import never deletes; fenced atomic window repair; closed device-status days written sealed; the harness shares only the format.
- [restore-identity-and-cloning](multitenancy-decisions.md#restore-identity-and-cloning) — Restore keeps the original tenant id; cloning is a separate operation with new secrets.
- [deleted-tenant-exact-artifact-first](multitenancy-decisions.md#deleted-tenant-exact-artifact-first) — Deleted-tenant recovery first uses the exact confirmed deletion artifact within retention.
- [m5-bounded-snapshot-reconciliation](multitenancy-decisions.md#m5-bounded-snapshot-reconciliation) — Current-state recovery reconciles a bounded consistent snapshot (narrowed by [stream-fed-clinical-materializer](multitenancy-decisions.md#stream-fed-clinical-materializer)).
- [tenant-local-insertion-semantics](multitenancy-decisions.md#tenant-local-insertion-semantics) — Insertion order is required only within a tenant and collection; pursue tenant-local insertion state.
- [tenant-local-restore-existing-allocator](multitenancy-decisions.md#tenant-local-restore-existing-allocator) — Original-tenant restore preserves other tenants (narrowed by [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace)).
- [restore-history-forward-correction](multitenancy-decisions.md#restore-history-forward-correction) — Restore publishes normal history updates and deletions so clients converge.
- [restore-service-processes](multitenancy-decisions.md#restore-service-processes) — Restore works across separately deployed roles (narrowed by [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace): no cohort invalidate).
- [restore-fence-generation](multitenancy-decisions.md#restore-fence-generation) — Tenant generation fencing replaces the operation window (narrowed by [restore-fence-read-path](multitenancy-decisions.md#restore-fence-read-path) and [catalogue-verification-admin-owned](multitenancy-decisions.md#catalogue-verification-admin-owned)).
- [restore-fence-read-path](multitenancy-decisions.md#restore-fence-read-path) — Read-only port skips the final generation compare; writes keep lock then generation read.
- [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace) — Restore is suspend, drain in-flight transactions, replace, activate.
- [restore-census-and-ownership-phase](multitenancy-decisions.md#restore-census-and-ownership-phase) — Ownership operations respect tenant activity. The later [unclear-rows resolution](multitenancy-decisions.md#unclear-rows-resolved) retired the pre-restore writer census.
- [restore-resume-and-precheck](multitenancy-decisions.md#restore-resume-and-precheck) — Interrupted restore reopens by audited `resume` (narrowed by [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace): operation-record precheck).

### Event feed, evaluator and realtime

- [checkpoint-completion-no-row-lock-across-client-work](multitenancy-decisions.md#checkpoint-completion-no-row-lock-across-client-work) — **2026-11-28**: evaluator completion writes with one conditional UPDATE; no checkpoint row lock across client work (not started).
- [commit-unknown-503](multitenancy-decisions.md#commit-unknown-503) — **2026-11-28**: a lost COMMIT reply answers 503 `STORAGE_COMMIT_UNKNOWN`; no server retry; resend matching makes the client resend safe (not started).
- [evaluator-failed-cycle-backoff](multitenancy-decisions.md#evaluator-failed-cycle-backoff) — **2026-11-27**: a failed evaluation cycle retries with bounded backoff that still recovers inside the 120 s deadline; one log line on entering and leaving failure, a failure metric by reason and a gauge of failing tenants.
- [dbsize-out-of-multitenant-initial](multitenancy-decisions.md#dbsize-out-of-multitenant-initial) — **2026-11-27**: multitenant does not offer `dbsize`; the evaluator never runs the whole-history statistic (reproduced 10.6 s on one 90-day tenant).
- [d6](multitenancy-decisions.md#d6) — Clinical writes remain independent of notification delivery. [Writer-driven transport](multitenancy-decisions.md#writer-driven-transport-direction) supersedes the replication slot.
- [single-host-streaming-first](multitenancy-decisions.md#single-host-streaming-first) — The November 16 UDS baseline and pgstream qualification retain their source scope. See the [current campaign](execution-log.md#candidate-5-qualification-and-nominal-discovery).
- [single-evaluator-efficiency-priority](multitenancy-decisions.md#single-evaluator-efficiency-priority) — One evaluator's efficiency first (narrowed by [operable-architecture-first](multitenancy-decisions.md#operable-architecture-first): lower priority).
- [trusted-worker-performance-boundary](multitenancy-decisions.md#trusted-worker-performance-boundary) — Trusted evaluator and feed workers skip per-tenant impersonation and repeated integrity screens.
- [tenant-version-batch-read](multitenancy-decisions.md#tenant-version-batch-read) — One batched version read per pass (narrowed by [trusted-worker-performance-boundary](multitenancy-decisions.md#trusted-worker-performance-boundary)).
- [version-batch-shared-login-bound](multitenancy-decisions.md#version-batch-shared-login-bound) — Shared pool login bound accepted (narrowed by [event-driven-reset](multitenancy-decisions.md#event-driven-reset): idle feed checkpoint part).
- [evaluator-settings-safety-net](multitenancy-decisions.md#evaluator-settings-safety-net) — The evaluator re-reads every tenant's full settings on a slow timer, 10 minutes default.
- [evaluator-settings-error-shape](multitenancy-decisions.md#evaluator-settings-error-shape) — Settings-read failures reach the evaluator as `SETTINGS_POLICY_UNAVAILABLE` with a cause code.
- [alarm-output-idempotent-by-content](multitenancy-decisions.md#alarm-output-idempotent-by-content) — Alarm output freshness and origins derive from content, so overlapping evaluators produce one request.
- [alarm-repeat-clock](multitenancy-decisions.md#alarm-repeat-clock) — Active alarms repeat on the single-site heartbeat clock, independent of evaluator revisions.
- [versioned-output-not-owner-lock](multitenancy-decisions.md#versioned-output-not-owner-lock) — **Proposed, deferred** by [versioned-output-deferred](multitenancy-decisions.md#versioned-output-deferred): versioned conditional output commits.
- [versioned-output-deferred](multitenancy-decisions.md#versioned-output-deferred) — W not joined; xdripjs keeps its in-memory notification interval in both modes, documented.
- [realtime-window-read-ordered](multitenancy-decisions.md#realtime-window-read-ordered) — **2026-11-29**: realtime builds the frame from its own window-bounded read, sent once the evaluator's completed clock covers it; the evaluator stops storing the frame.
- [realtime-connection-driven](multitenancy-decisions.md#realtime-connection-driven) — Realtime loads a tenant only while it has sockets (narrowed by [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership): placement).
- [realtime-move-alarm-parity](multitenancy-decisions.md#realtime-move-alarm-parity) — Reconnects do not replay alarms; they return on the heartbeat (narrowed by [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership): no dynamic moves).
- [realtime-no-socket-cap](multitenancy-decisions.md#realtime-no-socket-cap) — No per-process socket cap; disconnects carry cause codes; flood control belongs to the edge.
- [tenant-devicestatus-status-parity](multitenancy-decisions.md#tenant-devicestatus-status-parity) — Tenant status reports `devicestatus: {advanced: true, days: 1}` as a single site does.

### Alarms and external delivery

- [tenant-wide-alarm-suppression](multitenancy-decisions.md#tenant-wide-alarm-suppression) — Ack and snooze suppress tenant-wide, keeping the original absolute expiry across restart.
- [durable-notification-requests-and-retries](multitenancy-decisions.md#durable-notification-requests-and-retries) — Persist a stable notification request before dispatch; retry the same identity after ambiguity.
- [first-preview-no-push-provider](multitenancy-decisions.md#first-preview-no-push-provider) — No live push provider; in-app alarms; Nightscout-to-Nightscout sync is the first external channel.
- [notification-bounds-single-tenant-constants](multitenancy-decisions.md#notification-bounds-single-tenant-constants) — Initial notification and connector bounds are the single-tenant constants.
- [external-delivery-admission-by-probe](multitenancy-decisions.md#external-delivery-admission-by-probe) — External delivery is admitted by channel-appropriate probes, not a human-observed device.

### Testing, capacity and process

- [component-contracts](multitenancy-decisions.md#component-contracts) — **2026-11-29**: decisions held as numbered component contracts; findings amend a clause; briefs cite contract and clause; one contracts owner.
- [rulings-between-rounds](multitenancy-decisions.md#rulings-between-rounds) — **2026-11-29**: mid-round rulings only for correctness, safety or a stopped lane; the rest batch to the freeze.

- [performance-signals-not-gates](multitenancy-decisions.md#performance-signals-not-gates) — Performance results are signals; correctness and safety gates stay strict.
- [capacity-characterize-not-gate](multitenancy-decisions.md#capacity-characterize-not-gate) — Capacity runs characterize; they stop only on incorrect behavior or an unmeasurable harness.
- [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) — Smoke, discovery and acceptance tiers with a target ladder (narrowed by [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing): environments).
- [outcome-evaluator-gate](multitenancy-decisions.md#outcome-evaluator-gate) — The evaluator gate judges outcomes against the 120 s clinical deadline; typed transient retries are counted.
- [nominal-clinical-write-age](multitenancy-decisions.md#nominal-clinical-write-age) — Qualify recent direct and connector writes on sites with retained history. Measure bulk historical recovery separately.
- [fixture-attestation-witness](multitenancy-decisions.md#fixture-attestation-witness) — Restored or continued fixtures rely on their creation attestation plus indexed witnesses; any full digest runs after load.
- [fixture-data-checksums](multitenancy-decisions.md#fixture-data-checksums) — Fixture PostgreSQL clusters are created with data checksums; production is a separate decision.
- [fixture-files-per-catalogue](multitenancy-decisions.md#fixture-files-per-catalogue) — Build the fixture once per catalogue as checksummed CSV files and restore them with `COPY` per campaign; rebuild on a catalogue change, never migrate; no volume snapshots for now. Supersedes fresh-fixture-per-campaign.
- [drain-ends-on-condition](multitenancy-decisions.md#drain-ends-on-condition) — Drain ends 120 s plus a margin after the last accepted write, not a fixed 300 s.
- [run-profiles-by-question](multitenancy-decisions.md#run-profiles-by-question) — An unprimed storage-and-latency profile and a primed service-envelope profile; the smallest scale that answers the question.
- [p95-matched-cloud-dropped](multitenancy-decisions.md#p95-matched-cloud-dropped) — The matched 1k p95 cloud comparison is dropped; read latency is answered on the workstation, hardware by the 10k run.
- [catchup-gate-short-confirmation](multitenancy-decisions.md#catchup-gate-short-confirmation) — The catch-up gate confirms over 30 s and keeps reporting backlog through the load.
- [deadline-from-acceptance](multitenancy-decisions.md#deadline-from-acceptance) — The clinical deadline runs from acceptance; catch-up is per accepted input; no warm evidence in any gate.
- [k-sized-for-nominal-at-3k](multitenancy-decisions.md#k-sized-for-nominal-at-3k) — **2026-11-29**: the 3k readiness case sizes K to p95 within 5 s; the 10k benchmark keeps 30 s.
- [display-latency-levels](multitenancy-decisions.md#display-latency-levels) — **2026-11-29**: nominal p95 2–5 s write to delivered frame, 30 s heavy-load marker, 120 s rejected (the clinical gate); amends `latency-objectives`.
- [latency-objectives](multitenancy-decisions.md#latency-objectives) — *Normal level amended 2026-11-29 by [display-latency-levels](multitenancy-decisions.md#display-latency-levels).* p95 within 30 s at expected load is the planning objective; about 1 s the stretch; 120 s the clinical gate under overload.
- [plannable-scale-campaign](multitenancy-decisions.md#plannable-scale-campaign) — Every fix built at once behind switches, joined by a cutoff, end state on the looping-shape fixture tested all on and all off, back down one switch at a time from failing evidence; $40, teardown 09:00 PST 2026-11-22.
- [evaluator-scaling-strategy](multitenancy-decisions.md#evaluator-scaling-strategy) — The evaluator scales by K and by cutting cost per cycle. Worker threads are rejected. Incremental plugins are not pursued; prepared data kept resident below the plugins is allowed.
- [evaluator-k-bound](multitenancy-decisions.md#evaluator-k-bound) — Evaluator K is 1..32 and realtime K is 1..8, and the two may differ on Compose. PostgreSQL gets 1 GiB `/dev/shm`. Joins the #8898 line; the 10k K=20 result tests the join.
- [evaluator-capacity-headroom](multitenancy-decisions.md#evaluator-capacity-headroom) — *3k case sized to 5 s, [k-sized-for-nominal-at-3k](multitenancy-decisions.md#k-sized-for-nominal-at-3k).* K comes from planned tenants per slice: 0.8 × the measured density that meets p95 ≤ 30 s and recovers from a restart within 120 s. Each join re-measures it, and K shrinks at a release.
- [per-tenant-lock-bounded-hold](multitenancy-decisions.md#per-tenant-lock-bounded-hold) — Cut per-tenant lock hold time (write clock, outbox, checkpoint) to the minimum: a fixed number of statements independent of batch size, never across other pools or waits outside the database; the clock contract is unchanged and lock-free stays unadopted.
- [multitenant-write-settings-at-defaults](multitenancy-decisions.md#multitenant-write-settings-at-defaults) — The multitenant api runs `WRITE_*` at the 16.0.0 defaults; per-tenant values only through D22 if a need is measured.
- [one-large-postgresql-primary](multitenancy-decisions.md#one-large-postgresql-primary) — One PostgreSQL primary on its own node, grown vertically; cells are a later fleet option; load starts after autovacuum and warm-up.
- [no-realtime-fast-path](multitenancy-decisions.md#no-realtime-fast-path) — *Amended by [realtime-window-read-ordered](multitenancy-decisions.md#realtime-window-read-ordered).* No rows to browsers ahead of the evaluator; realtime sends delta frames computed from evaluator output.
- [storage-machinery-removal](multitenancy-decisions.md#storage-machinery-removal) — *Item (2) amended by [realtime-window-read-ordered](multitenancy-decisions.md#realtime-window-read-ordered).* Remove `storage_bytes` and its trigger and the duplicate and prefix indexes (done on branch, −17.1 %); the stored output frame stays (the counter clause is superseded by [id-tie-break](multitenancy-decisions.md#id-tie-break)); pgstream-era checkpoint leftovers go with the pool-era modules; other index cuts wait for `idx_scan`.
- [tied-sort-key-permutation](multitenancy-decisions.md#tied-sort-key-permutation) — Ties order by `_id` (amended by [id-tie-break](multitenancy-decisions.md#id-tie-break)); the [treatment resend decision](multitenancy-decisions.md#resend-duplicate-winner) defines the write winner; parity means same records, values and client-visible winners, not MongoDB's cache-dependent order.
- [predictions-max-size-single-tenant-parity](multitenancy-decisions.md#predictions-max-size-single-tenant-parity) — `PREDICTIONS_MAX_SIZE` read and applied exactly as on a single site; device-status retention keeps everything.
- [devicestatus-hour-chunks](multitenancy-decisions.md#devicestatus-hour-chunks) — **Parked 2026-11-24**: chunks passed the contract and cut devicestatus bytes 82 %, but failed the window-read and write-hold gates.
- [connector-secret-entry-admin](multitenancy-decisions.md#connector-secret-entry-admin) — Connector secrets enter through a write-only admin resource that writes record and audit row; no other writer.
- [preload-is-a-signal](multitenancy-decisions.md#preload-is-a-signal) — Whole-roster preload convergence is a signal; traffic starts when roles are ready.
- [m7-envelope-measured-not-declared](multitenancy-decisions.md#m7-envelope-measured-not-declared) — Measure the operating envelope on the selected profile under the [current test tiers](multitenancy-decisions.md#capacity-test-tiers).
- [local-10k-release](multitenancy-decisions.md#local-10k-release) — Dated authorization for the a72 discovery point. See the [current campaign](execution-log.md#candidate-5-qualification-and-nominal-discovery) for subsequent experiments.
- [latency-lane-held](multitenancy-decisions.md#latency-lane-held) — The latency-observer lane does not start this cycle (narrowed by [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing)).
- [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing) — The existing cluster runs concurrent scenarios per namespace; largest points on the workstation; droplets stop.
- [reserved-k8s-worker](multitenancy-decisions.md#reserved-k8s-worker) — A worker may be reserved by taint, never evicting (narrowed by [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing): clean-number points only).
- [workload-acceleration-local-only](multitenancy-decisions.md#workload-acceleration-local-only) — Remote and capacity runs use real time; only local harness checks accelerate.
- [concurrent-branch-experiments](multitenancy-decisions.md#concurrent-branch-experiments) — Isolated synthetic branch experiments may run before full acceptance.
- [flexible-experiment-limits](multitenancy-decisions.md#flexible-experiment-limits) — Reference sizes are configurable; identify a restriction's source before adding it.
- [generous-run-resources](multitenancy-decisions.md#generous-run-resources) — Test fixtures set requests only; no per-role limits; setup sizes unbounded or progress-based; bound a run only for a scenario that needs it (narrowed by [requests-typical-scheduler-decides](multitenancy-decisions.md#requests-typical-scheduler-decides)).
- [start-roles-before-priming](multitenancy-decisions.md#start-roles-before-priming) — Every role starts before provisioning and priming; no remaining-roles stage.
- [requests-typical-scheduler-decides](multitenancy-decisions.md#requests-typical-scheduler-decides) — Requests near typical use; the scheduler places; Pending is the fit result; no harness fit solver or Compose allocation accounting.
- [repeated-standard-point](multitenancy-decisions.md#repeated-standard-point) — A result is one scenario run three times on one freeze; only product properties fail a run.
- [routine-diagnostic-image-delivery](multitenancy-decisions.md#routine-diagnostic-image-delivery) — Routine low-cost diagnostic image pushes and pulls need no per-image approval.
- [disposable-native-harness](multitenancy-decisions.md#disposable-native-harness) — Native acceptance uses a disposable harness (narrowed by [simple-run-cleanup](multitenancy-decisions.md#simple-run-cleanup)).
- [simple-run-cleanup](multitenancy-decisions.md#simple-run-cleanup) — Cleanup is one owned delete plus one absence check.
- [m6-split-and-queue-collapse](multitenancy-decisions.md#m6-split-and-queue-collapse) — Milestones M6a–M6d for the preview; M7 before any production cohort.
- [restore-candidate-frozen](multitenancy-decisions.md#restore-candidate-frozen) — Historical freeze of the restore branch, K1 deploy profile and helper. Later candidates have their own [execution records](execution-log.md).
- [8898-continue-adding](multitenancy-decisions.md#8898-continue-adding) — #8898 stays draft and keeps receiving batches; merge before 16.0.0 is undecided.
- [three-lane-coordination](multitenancy-decisions.md#three-lane-coordination) — One coordinator and three lanes: source, gate/instrument, operations; optional capabilities paused.
- [fresh-context-phase-ownership](multitenancy-decisions.md#fresh-context-phase-ownership) — Fresh chats at phase boundaries; explicit custody transfer (refined by [three-lane-coordination](multitenancy-decisions.md#three-lane-coordination)).

## Superseded or retired

The [November 18 archive](../../archive/tenancy/multitenancy-decisions-superseded-2026-11-18.md) holds rows retired in the original review. Later amendments are recorded on their decision rows.

| row | replaced by | reason |
|---|---|---|
| [stream-native-coverage-direction](multitenancy-decisions.md#stream-native-coverage-direction) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [evaluator-platform-restart](multitenancy-decisions.md#evaluator-platform-restart) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [stream-fed-clinical-materializer](multitenancy-decisions.md#stream-fed-clinical-materializer) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [stream-source-identity-in-data](multitenancy-decisions.md#stream-source-identity-in-data) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [ack-path-tenant-independent](multitenancy-decisions.md#ack-path-tenant-independent) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [vcpool-proof-role](multitenancy-decisions.md#vcpool-proof-role) | [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal) | Startup certificate retired for serving roles |
| [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | stream-fed evaluator and realtime replaced by writer-driven hints (2026-11-21) |
| [pgstream-operating-constraints](multitenancy-decisions.md#pgstream-operating-constraints) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | pgstream retired (2026-11-21) |
| [private-stream-router](multitenancy-decisions.md#private-stream-router) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | no stream to route (2026-11-21) |
| [clinical-deadline-from-warm](multitenancy-decisions.md#clinical-deadline-from-warm) | [deadline-from-acceptance](multitenancy-decisions.md#deadline-from-acceptance) | warm evidence rebuilt per-tenant warm-up machinery; work follows input (row kept in place, not archived) |
| [d9](multitenancy-decisions.md#d9) | its own text | historical base; the current-dev delivery plan supersedes it |
| [allocator-preserving-restore-first](multitenancy-decisions.md#allocator-preserving-restore-first) | [tenant-local-insertion-semantics](multitenancy-decisions.md#tenant-local-insertion-semantics), [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace) | shared allocator and shared pause not the target |
| [deploy-tree-lives-in-nightscout-deploy](multitenancy-decisions.md#deploy-tree-lives-in-nightscout-deploy) | [deploy-tree-home-now](multitenancy-decisions.md#deploy-tree-home-now), [core-static-plan-retired](multitenancy-decisions.md#core-static-plan-retired) | move timing and core copy replaced |
| [evaluator-static-partition](multitenancy-decisions.md#evaluator-static-partition) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership), [alarm-output-idempotent-by-content](multitenancy-decisions.md#alarm-output-idempotent-by-content) | heartbeat agreement replaced; idempotence premise refuted |
| [evaluator-partition-now](multitenancy-decisions.md#evaluator-partition-now) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership), [legacy-topology-retirement](multitenancy-decisions.md#legacy-topology-retirement) | pool partition flag topology retires |
| [8898-review-after-batch](multitenancy-decisions.md#8898-review-after-batch) | [8898-continue-adding](multitenancy-decisions.md#8898-continue-adding) | batch joined; draft continues |
| [push-m7-join-9db](multitenancy-decisions.md#push-m7-join-9db) | [restore-candidate-frozen](multitenancy-decisions.md#restore-candidate-frozen) | completed one-time join instruction |
| [bench-first-on-workstation](multitenancy-decisions.md#bench-first-on-workstation) | [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers), [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing) | run environments now set by tiers and fan-out |
| [m7-capacity-gate](multitenancy-decisions.md#m7-capacity-gate) | [performance-signals-not-gates](multitenancy-decisions.md#performance-signals-not-gates), [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | fixed tenant gate replaced by signals and target ladder |
| [m7-baseline-discovery](multitenancy-decisions.md#m7-baseline-discovery) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset), [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | polling-architecture baseline stopped |
| [m7-parallel-unaccepted-measurement](multitenancy-decisions.md#m7-parallel-unaccepted-measurement) | [concurrent-branch-experiments](multitenancy-decisions.md#concurrent-branch-experiments), [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | generalized into discovery tier |
| [capacity-ab-1000-two-machines](multitenancy-decisions.md#capacity-ab-1000-two-machines) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset), [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing) | polling-era remote comparison; droplets stop |
| [cost-proportional-to-activity](multitenancy-decisions.md#cost-proportional-to-activity) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | polling, epoch and roster mechanisms replaced by CDC |
| [d6-paged-backstop](multitenancy-decisions.md#d6-paged-backstop) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | named as superseded there |
| [d6-sql-reader-transport](multitenancy-decisions.md#d6-sql-reader-transport) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | SQL polling reader replaced by pgstream |
| [feed-slot-advance-idle](multitenancy-decisions.md#feed-slot-advance-idle) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | named as superseded there |
| [feed-healthy-sweep-default](multitenancy-decisions.md#feed-healthy-sweep-default) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset), [pgstream-operating-constraints](multitenancy-decisions.md#pgstream-operating-constraints) | polling-era feed sweep |
| [change-stamp-definer-function](multitenancy-decisions.md#change-stamp-definer-function) | [write-clock-history-arms](multitenancy-decisions.md#write-clock-history-arms) | clock no longer serves change detection |
| [write-clock-complete](multitenancy-decisions.md#write-clock-complete) | [write-clock-history-arms](multitenancy-decisions.md#write-clock-history-arms) | rationale retired; history requirement moved |
| [incremental-refresh](multitenancy-decisions.md#incremental-refresh) | [incremental-refresh-realtime-only](multitenancy-decisions.md#incremental-refresh-realtime-only), [stream-fed-clinical-materializer](multitenancy-decisions.md#stream-fed-clinical-materializer) | checkpoint re-reads replaced by streamed rows |
| [incremental-refresh-realtime-only](multitenancy-decisions.md#incremental-refresh-realtime-only) | [stream-fed-clinical-materializer](multitenancy-decisions.md#stream-fed-clinical-materializer), [realtime-connection-driven](multitenancy-decisions.md#realtime-connection-driven) | evaluator streams input; realtime consumes output |
| [admission-epoch-everywhere](multitenancy-decisions.md#admission-epoch-everywhere) | [restore-fence-generation](multitenancy-decisions.md#restore-fence-generation), [catalogue-verification-admin-owned](multitenancy-decisions.md#catalogue-verification-admin-owned) | per-transaction catalogue epoch replaced |
| [root-writer-fenced](multitenancy-decisions.md#root-writer-fenced) | [restore-fence-generation](multitenancy-decisions.md#restore-fence-generation) | operation window replaced by generation fencing |
| [settings-screen-evaluator-only](multitenancy-decisions.md#settings-screen-evaluator-only) | [trusted-worker-performance-boundary](multitenancy-decisions.md#trusted-worker-performance-boundary) | evaluator per-read screen named as superseded |
| [legacy-decision-reuse-window](multitenancy-decisions.md#legacy-decision-reuse-window) | [legacy-decision-reuse-60s](multitenancy-decisions.md#legacy-decision-reuse-60s) | amended window default and scope |
| [realtime-controlled-moves](multitenancy-decisions.md#realtime-controlled-moves) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership) | dynamic placement and map moves retire |
| [realtime-shard-rule](multitenancy-decisions.md#realtime-shard-rule) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership) | shard map replaced by per-process slice |
| [realtime-automatic-recovery](multitenancy-decisions.md#realtime-automatic-recovery) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership), [k1-per-role-deployments](multitenancy-decisions.md#k1-per-role-deployments) | peer takeover and map revisions retire; platform restarts |

## Unclear

None open. The six questions listed here on 2026-11-18 were resolved by [unclear-rows-resolved](multitenancy-decisions.md#unclear-rows-resolved): the in-table desired count, the pre-restore writer census, the revision-driven wake and stale-selection retry, evaluation-cost step A, the idle-safety witness in the run verdict and the shard-move readiness contract retire.
