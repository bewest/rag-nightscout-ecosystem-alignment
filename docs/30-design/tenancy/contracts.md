# Multitenant component contracts

*Under [component-contracts](multitenancy-decisions.md#component-contracts) (maintainer, 2026-11-29). Each contract
restates the rulings in force for one component as numbered clauses. Cite a contract and clause, for example **C2(5)**.
Do not cite the rows it consolidates; they are kept in [multitenancy-decisions.md](multitenancy-decisions.md) as
history. A finding that the contract does not cover goes to the contracts owner, named in the round coordinator's
handoff, and becomes an amendment to a clause. A lane never edits this file.*

*Status: **C1 ratified** 2026-11-29 (text in [devicestatus-stream-contract](multitenancy-decisions.md#devicestatus-stream-contract),
restated here). **C2–C8 consolidated** 2026-11-29 under `component-contracts`: they restate rulings in force, checked clause by clause
against their source rows by an independent review; the clauses marked **(new)** were approved by the maintainer the
same day. A clause that misstates its source rows is a defect: report it to the contracts owner. Multitenant only unless a clause says otherwise;
single-site MongoDB behaviour is unchanged.*

*Labels: **measured** or **reproduced** means a run; **read-derived** means from code or records.*

| contract | component | lanes that read it |
|---|---|---|
| [C1](#c1-devicestatus-stream) | device-status stream | S4a, S4c, EV4 |
| [C2](#c2-evaluator-realtime) | evaluator output and realtime delivery | RT4, EV4, WV, S4a (role clause) |
| [C3](#c3-storage-catalogue) | storage catalogue invariants | S4a, S4b, S4c, WV |
| [C4](#c4-record-identity-writes) | record identity and the write contract | S4b, S4c, EV4 |
| [C5](#c5-capacity-latency) | capacity, latency and sizing | H4/K4, WV, RT4, EV4 |
| [C6](#c6-isolation) | tenancy security and isolation | S4a, S4b, RT4 |
| [C7](#c7-round-process) | round process | every lane, coordinator |
| [C8](#c8-evaluator-memory) | evaluator memory and residency | EV4, H4/K4 |

---

## <a id="c1-devicestatus-stream"></a>C1 — Device-status stream

1. **Writes** append through v1, v3 and the socket, with `created_at` in canonical form and an ObjectId `_id` minted
   when absent. A device-status array is one transaction; it is not chunked. `PREDICTIONS_MAX_SIZE` applies as on a
   single site. The legacy move also stores canonical `created_at`; `event_ms`, the follower partial index and the
   `'infinity'` day are removed.
2. **Hot tier:** one row per document for at least max(72 h, the evaluator window, the realtime display window), so
   window reads never decode a sealed day. Edits and deletes apply in place.
3. **Sealed tier:** one immutable compressed row per tenant-day. Any change to a sealed day (edit, delete, late arrival,
   restore) rewrites that whole tenant-day row; nothing is updated in place. Retention stays "keep everything" in both
   modes: no age-based trimming is built (if one is ruled later, it removes whole days).
   *Amended 2026-11-30 (maintainer, round-6 ruling D2; effective at the round-6 catalogue cut):* routine folds of days past the horizon run in the
   scheduled seal job, not in the write path; a write rewrites only the sealed days it changes. The job runs hourly
   (Kubernetes `CronJob`, `concurrencyPolicy: Forbid`, at a minute offset other than :00; Compose, one looping service).
   Partitions are premade by `CREATE` then `ATTACH`; an emptied day is dropped under a bounded `lock_timeout` (about
   200 ms), retried with jitter. The DEFAULT partition stays. Hot identity probes (C1(4)) still visit every attached hot
   partition; the job keeps that count constant. *Clarified 2026-11-30 (contracts owner, from a peer review of D2;
   within the ruling):* daily work is split across runs by tenant phase (`hash(tenant) mod 24`, C7(9)). A missing
   future partition sends rows to the DEFAULT partition and degrades maintenance health; it does not fail serving
   readiness (C2(7)). An emptied day is dropped only after an emptiness check in the same transaction that holds the
   lock. Lock waits seen by tenant lifecycle operations (suspend, restore, delete) are a reported signal of the D2 lane
   and its soak; a measured impact that matters comes back for a ruling.
   *Amended 2026-11-30 (maintainer, R6-LOCK ruling):* partitions are premade about 7 days ahead, pg_partman style: the
   child is built empty outside any parent lock (`LIKE … INCLUDING INDEXES` with a bound `CHECK`), then attached alone
   under `lock_timeout` about 200 ms, retried with jitter on every hourly run (no single long retry loop).
   `CREATE TABLE … PARTITION OF` is not used. Rows in the DEFAULT partition are moved into the unattached child before
   the attach (repair only). The child's foreign key to `storage_tenant_keys` stays (D4 unchanged); the tenant-key
   function looks the key up before inserting, so a tenant that already has a key takes no write lock on the key table.
   Basis (measured, R6-LOCK, signals): the frozen form deadlocks with ordinary writers (`40P01`, ~1 s stalls); the attach
   form returned no writer errors, stalls ≤ ~215 ms per attempt at 1–3 days ahead and ≤ 41 ms with no timeouts at
   8 days ahead; each empty premade partition adds about 0.1 page per insert.
4. **Identity:** on insert, `_id` and `identifier` are unique against the hot rows and the sealed day of the document's
   `created_at` only; there is no uniqueness across other days. *(Corrected 2026-11-29: an earlier text added the
   ObjectId-timestamp day, which `devicestatus-identity-day-bound` (2026-11-28) removed; the write trigger checks
   `created_at` only.)* *Clarified 2026-11-30 (maintainer, GF review F49):* a device-status `_id` and its `created_at`
   are a fixed pair. A resend that keeps the `_id` but moves `created_at` to another day is outside the corpus (C4(8);
   connectors copy both together): it is stored as written, and no cross-day lookup is added to detect or refuse it.
5. **Bounded reads:** every read is bounded by time or by a cursor. Window reads come from the hot tier, range reads
   serve reports, and v3 `/history` reads changed days only.
   *Amended 2026-12-04 (maintainer, DS-WALK ruling "both"; catalogue migration `0104_devicestatus_days_devices`,
   core `35224e7c0`):* each sealed tenant-day row also holds `devices text[]`. It contains the distinct string `device`
   values of the day's members, including the string elements of an array `device`, and it is written whenever the day
   is sealed or rewritten (the seal job, a write fold or a tenant import). A read whose filter has a top-level `device`
   equality or `$in` on strings reads only the days whose `devices` overlap the operands, plus every day whose `devices`
   is NULL. A NULL day was sealed before the migration: it cannot be pruned and is read, and a rewrite fills it; there is
   no reseal. Any other `device` operand, and an ObjectId day lookup, prunes nothing. The overlap is a filter after the
   `(tenant, day)` key, as for `ids` and `identifiers`; there is no index (C1(6)). For a filter that cannot be pruned, a
   created_at-first read whose two consecutive steps each match fewer than half of what they decode reads whole 7-day
   batches. Such a read skips parsing a day whose text holds no JSON form of an equality operand. It serves
   nightscout-connect's Glooko checkpoint load and save (`find[device]` with an epoch `created_at` bound, on every
   sync). Basis (measured, workstation, 364 sealed days, 104,832 members): checkpoint load 730 statements and 1,288 ms
   becomes 3 statements and 28 ms; `count=1` and the 14-day report are unchanged. The pruned read still examines one
   metadata row per sealed day (14 buffers at 364 days), a reported signal under (7). Single site is unchanged.
6. **By-id access:** a by-`_id` or by-`identifier` access tries the ObjectId's timestamp day first. A miss or a
   non-ObjectId id falls back to a scan, counted by reason, and optimized only if wave-1 counts show it matters. There
   is no GIN or `btree_gin` index on the sealed ids; a lane stops and reports before adding one.
7. **Read cost** is bounded by the rows a request examines (about one heap page per examined row, levelling off as
   unrelated tenants grow); there is no locality machinery. Growth beyond that bound stops the lane for a ruling.
8. **Qualifying the seal (round 4):** the integrated head behaves as (1)–(7) and no other device-status layout is
   reachable; then the other layout is deleted under C3(3).

- **Motivation:** loop controllers (AAPS, Loop, Trio) append about every 5 minutes. The evaluator and the display read a
  recent window, reports read ranges, and v3 clients read history. Operators get bounded bytes per tenant-day.
- **Basis:**
  - Unsealed 0.885 MB per tenant-day against 0.0556 MB sealed (measured).
  - zstd-3 at 118 B per document (measured).
  - Hour chunks cut bytes by 82 % but failed window read and write hold (measured, lane D2).
  - The corpus: no client edits device status or reads it by id. nightscout-connect's Glooko checkpoint deletes
    in-window (read-derived).
- **Consolidates:** `devicestatus-stream-contract` (the ratified text), `devicestatus-tenant-day-seal`,
  `devicestatus-identity-day-bound`, `devicestatus-id-lookup-not-built`, `devicestatus-row-locality-bounded`,
  `devicestatus-created-at-canonical`; the device-status clauses of `d11`, `batch-partial-commit` and
  `one-multitenant-layout`; `predictions-max-size-single-tenant-parity`.
- **Open:**
  - `MT-R4-DS-HISTORY` (S4c): history from the epoch and after a restore.
  - The fallback-scan reasons.
  - `tenant-devicestatus-status-parity` assumes full frames; re-check it after RT4.

## <a id="c2-evaluator-realtime"></a>C2 — Evaluator output and realtime delivery

1. **Writer:** the api is the only writer of tenant data. It sets the pending mark in the write transaction and,
   after commit, hints the owning evaluator; a slow sweep recovers missed hints. For v3 `/storage` socket events it also
   sends the stored rows to the owning realtime (best-effort). *Amended 2026-11-30 (maintainer, round-5 delta):* every
   commit that moves a tenant's write clock also sends a best-effort `changed` hint naming the tenant to the owning
   realtime, from the same post-commit sender (no ACK, retry or durable state; hint fields never applied as data);
   the evaluator's tenant wake stays as a second trigger and the 5 s level pass as the fallback *(round 4 had no
   general api→realtime hint; corrected 2026-11-29)*. A non-api writer calls the post-commit helper or ends with a per-tenant re-sweep; raw SQL
   writes are unsupported. Notifications are never emitted from a write trigger. Evaluator and realtime ownership is
   static: `slice(hash(tenant), K)`, with matching proxy routes; running processes pick up a newly provisioned tenant
   without a restart.
2. **Evaluator checkpoint:** each tenant's checkpoint holds the work ledger (observed and completed versions, due time,
   pending mark, M1 lag), the delivery anchors (content digest, output revision, restore generation) and the computed
   results realtime still needs. It does not hold the browser frame or window rows, and the frame leaves the content
   digest. *Amended 2026-11-30 (maintainer, round-6 ruling D3; effective at the round-6 catalogue cut):* completions are HOT updates: the due time has no index,
   the table sets a `fillfactor`, and the durable state stays exact.
   *Amended 2026-12-07 (maintainer, SCHEMA-REDUCE rulings; lands with its phase B):* Realtime keeps no checkpoint row (the realtime checkpoint schema is removed), and the evaluator checkpoint carries only the columns the evaluator reads; the delivery and harness-lag columns and their index go.
3. **Completion** is one conditional `UPDATE … WHERE` against the versions read, with no row lock held across client
   work; zero rows means re-read and recompute. A failed cycle retries with bounded backoff inside the clinical
   deadline, logging once on entering failure and once on recovery, with a failure metric by reason and a gauge of
   failing tenants. Versioned output (conditional writes without an owner connection) is deferred; xdripjs keeps its
   shipped state-notification behaviour in both modes.
4. **Realtime writes nothing.** Socket mutations and alarm acks and snoozes are forwarded unchanged, with the socket's
   authorization, to the api. Realtime relays the api's actual result; a failed forward yields no acknowledgement, and
   success is never synthesized.
5. **Realtime builds the frame itself** *(amended 2026-11-30, maintainer, for round 5)*. Realtime keeps each watched
   tenant's display window resident and, when the tenant's write clock moves, reads through its window role (C6(3))
   only the rows whose `srvModified` is above the clock floor its window was read at (C4(6)'s history guarantee). It
   reads the window in full on first load, a restore generation change, a settings identity change (settings version
   and policy generation), a delete stamp (C4(6)), a row above the snapshot's floor, and a periodic self-check;
   full-read reasons are counted (C3(9)). It builds the frame with the shared `ddata` module and sends deltas with
   `calcDelta`. Reads are debounced per tenant (leading edge, 250 ms wait, 5 s maximum; *amended 2026-11-30, maintainer,
   round-5 delta:* single site's data reload keeps 1 s, a timing-only difference), at most
   one is in flight per tenant per replica, and changes during a read coalesce into one follow-up. Rebuilding the
   whole frame and running the plugin pass per read is accepted for round 5 as a reported signal (realtime CPU per
   write); a frame-only build is the next step if realtime CPU binds. Round 4's code re-reads the whole window. *(Clarified 2026-11-29 after review finding F1: a
   settings-only change must also produce a fresh frame.)*
6. **Ordering (amended 2026-11-29):** frames and alarms are independent. Realtime sends a frame once the committed write
   is read; it does not wait for the evaluator. Alarms reach the socket through the evaluator's notification handoff
   within the clinical deadline (C2(10)). At nominal load the alarm usually arrives first, by tens of milliseconds;
   under evaluator saturation the frame leads by the evaluator's queueing time (read-derived; the stored-frame design
   had the same race). Hint fields are never applied as data: realtime reads committed rows only. *Maintainer: "If it's
   milliseconds and it doesn't matter … can we simplify?"; chose to drop the completed-clock wait. Single site orders the
   alarm first within one process; this is a known difference.*
7. **Readiness and connections:** a role is ready once its own dependencies are up; tenants warm in the background
   with bounded concurrency, and a misconfigured tenant fails alone and alerts. Realtime loads a tenant only while it
   has sockets, parks a socket for an unloaded tenant instead of refusing it, drops the tenant after a grace period, and
   accepts the evaluator's alarm handoff for a tenant without loading it. The api builds its storage ports, v3
   collections and legacy graph once per process; every storage call takes its tenant from the tenant-scope context at
   query time, and a call with no tenant bound is refused (`TENANT_SCOPE_UNBOUND`) before any SQL. Its only per-tenant
   state is the tenant's registry record (label keys, C3(4), and the last display environment), bounded by
   `maxTenants`; an evicted record is re-read, never refused. Reconnects do not replay alarms; they return on
   the heartbeat. There is no per-process socket cap; each disconnect carries a cause code and a counter, sockets have
   an authorization deadline, and flood control belongs at the edge.
8. **Alarms** are idempotent by content (digest, input checkpoint, identity) and repeat on the single-site heartbeat
   clock. An ack or snooze suppresses tenant-wide and keeps the original absolute expiry: repeats are ignored, not used
   to extend it. Notification requests are durable and retried.
9. **Restore:** a change of restore generation empties the realtime cell and forces a full window re-read (current
   code kept, read-derived: `lib/server/realtime/runtime.js:248-252` on core `38be3da67e`).
10. **Clinical deadline:** an accepted input has durable evaluator output within 120 s of acceptance (C5(1)).
11. **Credential expiry:** realtime sends no frame on a credential past its `exp`. At the next recheck sweep it closes
    the socket's transport (cause `REALTIME_CREDENTIAL_EXPIRED`), not the namespace, so the stock client reconnects and
    authorizes with the token it renewed; revocation and a lost read still end the client. Single site checks the
    credential only at `authorize` and keeps sending past `exp`; multitenant keeps the expiry check and relies on the
    reconnect, a gap of at most one sweep plus the client's reconnect back-off, after which the full frame is sent.

- **Motivation:**
  - The display and AID-controller feedback; AAPS v4 follows controller progress over the websocket and v3.
  - Alarm ordering and the 120 s deadline are clinical properties.
  - Write cost should follow watched tenants, not all tenants.
- **Basis:**
  - The whole frame (median about 139 KB uncompressed) is rewritten for every tenant on content change (read-derived,
    core `38be3da67e` `lib/pgstream/typed-checkpoint.js:71-118`).
  - Single-site ordering (read-derived, `lib/server/bootevent.js:397-405`).
  - Stage latency at 8 tenants: evaluator about 70 ms, realtime about 118 ms (measured).
  - Credential expiry (11): with 120 s tokens and the stock client (n = 1 per arm), namespace disconnect framed 23 of
    65 writes and never reconnected; closing the transport framed 65 of 65, each of three closes reconnected in
    0.6–1.5 s, and no frame was sent more than 1 s past `exp` (measured, local `HANDOFF-REALTIME-EXPIRY-20261204.md`);
    single-site behaviour read-derived (`lib/server/websocket.js:207-255`). Core `c2a2e0dbc`, merged at `b192e8152`.
- **Consolidates:** `realtime-window-read-ordered`, `no-realtime-fast-path`, `d23`, `writer-driven-transport-direction`,
  `realtime-connection-driven`, `realtime-move-alarm-parity`, `realtime-no-socket-cap`, `readiness-serve-then-warm`,
  `alarm-output-idempotent-by-content`, `alarm-repeat-clock`, `tenant-wide-alarm-suppression`,
  `durable-notification-requests-and-retries`, `checkpoint-completion-no-row-lock-across-client-work`,
  `evaluator-failed-cycle-backoff`, `versioned-output-deferred`, `versioned-output-not-owner-lock` (proposed, deferred),
  `static-hash-ownership`, `tenant-live-add`, `api-tenant-cache-bounded-lru`, `boot-independent-of-tenants`; item (2) of
  `storage-machinery-removal`; `d6` (its transport is superseded).
- **Open:**
  - The exact field lists for delivery anchors and computed results (RT4 and EV4).
  - The window role's name and declaration (S4a step 1).
  - The jitter bound for reconnect storms: accepted 2026-11-29 as a constant, 0–1000 ms on a tenant's cold first read,
    only while every refresh slot is busy.
  - ~~A general api→realtime `changed` hint, deferred to K5~~ *Approved 2026-11-30 (maintainer), built in the round-5
    delta before K5; now in C2(1).* K5 reports frame-lag p95 beside evaluator p95 per slice.
  - *Candidate, recorded (maintainer, 2026-11-30):* an authority-changed hint from the same post-commit helper to
    `realtime[slice(t)]`, which then rechecks that tenant's sockets at once, so the periodic socket recheck becomes a
    slower resync (no version column, no change capture: the hint carries no data). It would make socket revocation
    prompt (today ≤ 45 s; single site never rechecks) and remove most socket credential rechecks (about 49 of 143
    verification reads per second at K4's 2,690, measured). Judged on K5's numbers beside the `changed` hint. HTTP keeps
    reading authority per request (option A of the round-5 authority question; `authority-recheck-deferred` stands),
    on the basis of parity with single site's next-request revocation and correctness across api replicas.
  - *Candidate, recorded (maintainer, 2026-11-30):* an authorization cache in the api, versioned or with a time limit,
    judged on K5's share of PostgreSQL pages spent in authority statements and PostgreSQL CPU.
  - The three candidates above are K5 signals, not gates: realtime frame-lag p95 at realtime K ≥ 2 (`changed` hint);
    socket-recheck credential reads per second (authority hint); authority statements' page share and PostgreSQL CPU
    (authorization cache).
  - *Approved for round 5 (maintainer, 2026-11-30; now in C2(5)):* window re-reads are debounced per tenant as single site coalesces
    its data reload (leading edge, 5 s maximum wait; `lib/server/bootevent.js:361-385` at official `ca1652d60`), beside
    the existing one-in-flight guard of (5). *Amended 2026-11-30 (maintainer):* the wait is 250 ms in multitenant
    (single site 1 s), so T1 delivery (C5(2)) is sub-second once the `changed` hint removes the evaluator from the
    frame path.

## <a id="c3-storage-catalogue"></a>C3 — Storage catalogue invariants

1. **Leakproof lookups:** every serving lookup under row-level security is (form 1) a plain b-tree predicate on
   leakproof operators, or (form 2) a definer lookup that takes the tenant from the binding and returns keys only.
   Form 2 has no current user and stays proposed. Anything else is a named exception with a counter. A new index or
   column states its operator and that it is leakproof. The catalogue leakproof lint reports findings; it does not rule
   them. *Clarified (maintainer, 2026-11-30):* a partial index's `WHERE` predicate need not be leakproof when its keys
   are leakproof operators and its plan is measured under row-level security (FORCE RLS, a NOBYPASSRLS login); the
   predicate filters rows the policy already admits and is not a lookup key.
   *Amended 2026-11-30 (maintainer, round-6 ruling D1/D5; effective at the round-6 catalogue cut):* this clause governs statements run under a tenant-bound policy. A
   trusted worker's statements on an operational table under its role-scoped `USING (true)` policy (C6(3)) are not
   lookups under row-level security for this clause; their index keys need not be leakproof (for example the slice key
   `substr(sha256(tenant_id::text::bytea),1,8)`), and their plans are measured under the deployed policies.
2. **Cohort independence:** a serving statement's pages do not grow with history depth or with the number of unrelated
   tenants, unless the maintainer has ruled a named, counted exception (C1(7) is one). Page counts and times are
   reported signals. *Standing rule (maintainer, 2026-11-29):* growth found during a round is fixed in the round when
   the fix is code only; otherwise it becomes a named, counted exception, fixed the next round, without a new index
   after the round's catalogue cut. The coordinator applies this without a ruling and the contracts owner logs each case.
   Where an index might be justified, the case joins the index candidates in C3 Open, to be decided under C3(5).
3. **One layout per collection.** Entries and treatments use typed columns for queried fields and hot scalars, plus
   one `extras` jsonb for the rest, with an integer tenant key. Documents round-trip at the API and are rebuilt in
   Node, not in SQL views. Device status follows C1. *Named gap until round 5 (maintainer, 2026-11-29): serving uses one
   layout, but the catalogue set still holds `postgres-entries-v1` and `postgres-treatments-v1`, with their restore paths and
   tests, until storage keys become mandatory everywhere.* Dropped as unjustified: `received_ms` on every clinical table;
   the treatment fallback-key unique index with `NS_TREATMENT_KEY_UPSERT` and `key_exempt`; `resend_order` on entries
   (treatments, profile and device status keep it, C4(3)). The integer tenant key stays internal: export carries the
   uuid and restore maps it. The `number` id kind is gone; profile, food, activity and settings keep their string kind
   and document layout until their own round.
4. **The label dictionary** is tenant-scoped, with a unique b-tree `(tenant_id, kind, value)` and plain predicates
   (P1). Labels decode in Node (P3). A shared tenant-agnostic dictionary is rejected. A label longer than one b-tree
   entry (about 2.7 kB) is refused with a stable, documented 4xx under C4(8); single-site MongoDB accepts it, and no
   corpus client sends one (maintainer, 2026-11-29).
5. **Indexes** come from the queries clients send, in idiomatic PostgreSQL form. Per clinical collection:
   `(tenant, _id)` primary key, `(tenant, clinical time)`, `(tenant, srvModified)` and partial unique
   `(tenant, identifier)`; treatments add `(tenant, eventType, created time)`; entries add the partial
   `(tenant, sysTime text)` index for rows whose `sysTime` does not derive from `date`. Another index needs a query plan
   and `idx_scan` evidence from a capacity run. An index that duplicates a column or another index does not qualify.
   The storage volume budget (1.2–2× MongoDB, indexes included) is a planning signal, not a gate. Storage is measured
   on long-history tenants against single-site MongoDB Snappy for the same documents; short-history tenants and the
   MongoDB zstd comparison are reported separately.
   *Amended 2026-12-07 (maintainer, SCHEMA-REDUCE rulings; lands with its phase B):* The document collections (profile, food, activity, settings) keep the indexes their compiled queries reach; the identifier-array indexes are removed (`declared-types-trusted`).
6. **Machinery admission (both modes, product code and harness):** a new table, column, index, trigger, lock, role
   or parameter names the client or operator behaviour it serves; an addition of more than a few lines is put to the
   maintainer first. Retired machinery is not restored to make a test pass.
   *Amended 2026-12-07 (maintainer, SCHEMA-REDUCE rulings; lands with its phase B):* The database enforces keys, relations and NOT NULL. Value validation lives in the API (C4(4)) and is not repeated as CHECK constraints; structural CHECKs stay (key shape such as `octet_length(object_id)=12`, generation > 0, seal-day invariants). Tables, views, functions and indexes with no behaviour found are removed: the lifecycle operations and clearance tables, `subject_policy` and its audit, the entries and treatments SQL views, `window_time_text`, and 13 unreached indexes (list in local `HANDOFF-SCHEMA-REDUCE-20261207.md` §5). The pushnotify outbox columns and the connector source history table go if phase B confirms no reader.
7. **One catalogue owner per round** (S4a in round 4); the catalogue freezes once per round, after which only a
   measured correctness or bounded-work defect changes it. Schema changes are made in place until the first production
   tenant (staff wave); from then on every change ships as a forward-only migration tested from the previously released
   catalogue, on a baseline squashed once.
   *Amended 2026-12-07 (maintainer, SCHEMA-REDUCE rulings; lands with its phase B):* The squashed baseline is one schema and one ledger: numbered plain SQL files, one transaction each, including group roles and grants. No per-domain namespaces, catalogue digest pins or JS-rendered migrations.
8. **Fixtures** are rebuilt per catalogue, not migrated.
9. **Per-write work (new, approved 2026-11-30, maintainer):** a serving role's work for one write (pages read, rows
   decoded, output rebuilt) is bounded by the rows the write changed plus a constant, except for named full reads:
   first load, restore generation change, settings identity change, and a change the writer could not describe
   exactly. Full-read reasons are counted. The cost table reports pages per write for a dense looping tenant written
   while other tenants write (time-major heap), not only for sparse, bulk-loaded tenants. Page counts are signals; the
   per-write bound is checked by a targeted test. Basis (measured, local `DIAG-round4-postfreeze-statements-20261130.md`):
   realtime re-read its whole display window on every write, 948–1,111 pages at K4's shake-out, against 108–135 in a
   lab of sparse tenants; round 5 applies it to realtime (A4, debounce) and the evaluator's due lookup (B2).

- **Motivation:** isolation under row-level security, together with a predictable cost per request for every corpus
  client (v1, v3, socket). Operators need a fixture rebuild only once per round.
- **Basis:**
  - 46 of 99 audited operations exceed `2x + 50` pages on the 3k fixture (reproduced, KL).
  - P1 seek: 9 pages flat from 1k to 10k tenants (measured, S4 phase 0).
  - P3: 18–23 pages, against 3.5k–6.5k through the view (measured).
  - Entries 1,273 → 381 B per row, treatments 1,606 → 459 (measured).
- **Consolidates:** `leakproof-btree-lookups`, `label-dictionary-tenant-btree`, `cohort-independent-statements`,
  `one-multitenant-layout`, `typed-core-extras`, `unjustified-storage-columns-dropped`, `storage-index-set-from-use-cases`,
  `storage-volume-budget`, `integer-tenant-key`, `machinery-admission`, `invariants-ratified-by-maintainer`,
  `freeze-machinery-review`, `schema-freeze-per-round`, `prerelease-schema-in-place`, `forward-migration-baseline`,
  `forward-migrations-from-first-tenant`, `retired-layout-test-arms-deleted`, `id-kind-number-removed`,
  `entries-systime-text-index`, `long-history-storage-acceptance`, `d2`; the catalogue clauses of `round4-storage-scope` and `round4-storage-split`.
- **Open:**
  - **(new, approved)** The check in `typed-core-extras` and `round4-storage-scope` that v1/v3 p95 and the evaluator
    window stay at or under round 3's is a reported signal, not a gate (as `display-latency-levels` and
    `cohort-independent-statements` make times signals); C3(2) page counts are the check.
  - *Closed 2026-11-29 (maintainer, before dispatch):* lane M's declarations. Round 4 needs none: the legacy move's
    control tables are their own catalogue (`lib/legacy-move/postgres-candidate.json`), its import staging tables are
    session-local, canonical `created_at` is C1(1) and identity is C4. Lane M is track 2; a catalogue need it finds
    goes into a later round's catalogue (`prerelease-schema-in-place`).
  - *Admitted for round 6 (maintainer, 2026-11-30, round-6 rulings D1, D3, D5):* the slice rule `sha256-range-v1`
    (a range of the 8-byte sha256 prefix of the tenant id, independent of K) with expression indexes on
    `substr(sha256(tenant_id::text::bytea),1,8)` on the evaluator checkpoint and the two notification tables; no stored
    column. Node and SQL compute the same slice. The rule changes only at a planned restart, all roles together, and a
    role refuses to run against a different running rule; tenants re-home once at the round-6 restart. The evaluator's
    slice-scoped scans stop growing with K × N, which closes that growth item at the round-6 cut. The due-time index is
    dropped (C2(2)). Label integrity (foreign key or the api writer alone) is ruled after the round-6 lane measures µs,
    WAL and multixacts per row.
  - **Index candidates** (decided at a freeze under C3(5): query plan, `idx_scan` evidence, a client that sends the
    query):
    - *Admitted for round 5 (maintainer, 2026-11-30):* partial `treatments_tenant_untimed` on treatments rows with no
      usable `created_at` (`WHERE created_ms IS NULL`), for the v1 default-sort reads that read them (round-4 named
      exception 5). Lookup key `tenant`, `int4eq`, leakproof; the remaining keys (the `created_at` type ranks single
      site's sort gives such rows, then `object_id`) only order rows the policy admits and are never a qualifier.
      Measured at core `6935dd75a`: the v1 arm reads 15 / 54 pages at 3,000 such rows (limit 10 / 50), 45 without
      the index. *Corrected 2026-11-30:* the index does not serve the v3 no-sort search, whose order puts `identifier`
      before `_id` (2,795 pages at 3,000 such rows, measured); that arm stays named exception 5, counted, under C3(2)'s
      standing rule, because no corpus client sends the query (see the `(tenant, date, identifier, _id)` entry
      below). `idx_scan` evidence is owed from the round-5 campaign.
    - *Admitted for round 5 (maintainer, 2026-11-30):* partial `(tenant, created_ms) WHERE extras ? 'mills'` on lean
      treatments rows, for the follower window's `mills` arm (every header-authenticated v1 treatments read; clients
      that store `mills`: Nightguard, AndroidAPS). Without it the arm examines every in-window row (575 at count 1,
      reproduced); with it 0 rows and 6 buffers, planned under row-level security. Keys `int4eq`, `int8ge`/`int8le`,
      leakproof; predicate `jsonb_exists` admitted by the C3(1) clarification. It replaces, on the lean layout, the
      `mills` half of the document layout's follower-exception index deleted with that layout. `idx_scan` evidence is
      owed from the round-5 campaign.
    - `(tenant, date, identifier, _id)` on entries and treatments, for the v3 search with no sort (C4(7) order).
      Measured in round 4 before the code fix: entries 28 / 81 / 10,837 pages and treatments 19 / 37 / 2,738 at
      2 / 14 / 2,190 days. No corpus client sends it (census for `v3-default-sort-date-field`, read-derived).
      *Not needed (2026-11-29):* the in-round code fix reads the existing date indexes with `FETCH FIRST … WITH TIES`
      and orders the ties in SQL on the bounded set: entries 23 / 22 / 22 pages, treatments 40 / 42 / 36 (measured,
      core `9738a5ba3`). Kept here as a record; reopen only if a client sends the query and pages grow.
    - *Admitted for round 5 (maintainer, 2026-11-30):* partial `(tenant_id) WHERE activated` on
      `tenant_lifecycle_recommission`, for the per-request credential verification's previous-profile check
      (`lib/secrets/legacy-postgres.js:19-20`), which otherwise scans every tenant's recommission rows: 16 / 22 / 190
      pages at 0 / 300 / 9,000 rows of other tenants, 18 with the index (measured, FORCE RLS, NOBYPASSRLS login). Key
      `uuid_eq`, leakproof; predicate a boolean column (C3(1) clarification); read policy unchanged. One entry per
      activated recommission. `idx_scan` evidence is owed from the round-5 campaign.

## <a id="c4-record-identity-writes"></a>C4 — Record identity and the write contract

1. **`_id`** is always an ObjectId, with primary key `(tenant, oid)`. A bad `_id` gets single site's handling per
   collection (`lib/server/object-id-forms.js`).
2. **`identifier`** is unique where present (partial unique). No client-id column is derived from other fields.
3. **Resends** are matched as single site matches them, per path, on a declared typed key; a resend match never goes
   through the general Mongo-filter compiler, and each key has one plan test. Among duplicates the earliest insertion
   wins (`resend_order`). Entries are unique on `(date, type)`; a resend de-duplicates, and an edit onto another
   record's key answers 409, a known difference from single site. Treatments match through the non-unique event-type
   index and stay distinct. `NSCLIENT_ID` is not a client-id field for resend matching on any path, the profile
   socket match included.
4. **Normalization:** one rule set in both modes (strict clinical dates, fractional epoch `date` stored exactly,
   canonical date text, numeric strings converted, empty numbers absent, declared types trusted). `date` and
   `dateString` must agree within 1 s. In multitenant, an entry's `date` is always present (derived, or the server's
   receive time), and a dated entry's `sysTime` derives from `date` within ±1 day. Imports refuse with a per-document
   report.
5. **Batches:** entries and treatments arrays commit in ascending-time chunks under their own deadline; device status
   follows C1(1). A commit whose reply is lost answers 503 `STORAGE_COMMIT_UNKNOWN`. The server does not retry, and a
   client resend is safe under (3).
6. **The write clock** is required (an api without it is refused at startup) and stays the v3 history mechanism until
   a capacity run shows waiting on the clock row as a leading write-path cost. The per-tenant lock is held for the
   minimum the protected step needs; its hold time is a reported signal (C5(2)). *Amended 2026-11-30 (maintainer):*
   a transaction that physically removes a row from a display-window domain (v1 DELETE, v3 permanent DELETE, socket
   `dbRemove`, prune) stamps the clock once at its end, advancing `last_stamp` and `last_delete_stamp`, so realtime's
   tail read (C2(5)) sees the delete and the display drops the record at once, as single site does. Appends and edits
   are unchanged. This narrows, not reverses, `write-clock-history-arms`: no lock is held across inserts. Cost: +80–88 B
   of WAL and a short per-tenant lock per delete transaction (measured, local
   `DESIGN-R5-realtime-incremental-window-20261130.md`); deletes are rare.
7. **Sort (both modes):** a v3 search with no sort orders by the collection's date field ascending, then `identifier`,
   then the existing tie keys (`(id_kind, _id)`). `settings` keeps today's order.
8. **Outside the corpus:** behaviour inside the client corpus matches single site in both modes; outside it,
   multitenant uses its general translation or a stable, documented 4xx, and no machinery is built to emulate MongoDB.
   API v3's closed operator set is the query contract.
   *Amended 2026-11-30 (maintainer), one named case:* an unbounded non-id device-status delete (no `_id`, no lower date
   bound; the shape the core admin tool `cleanstatusdb` sends) is served with a server-side limit: the oldest matching
   records by `created_at`, up to the existing resolve cap, and the reply carries the true deleted count. Under the cap it
   matches single site; over it the delete is partial and visible in the count, and running it again continues. Basis
   (read-derived): the tool displays the count; no corpus client sends this shape.
9. **Write age:** ordinary uploads and connector writes with clinical events up to 48 hours old are the nominal
   workload; older history arrives through bulk backlog, import or restore as a recovery workload.

- **Motivation:** what xDrip+, Loop, Trio and AAPS send and rely on: safe resends, no duplicates, v3 history.
  Compatibility means what clients send and rely on (`client-corpus-reference`).
- **Basis:**
  - Mostly read-derived from the client corpus.
  - Day bounds and `NSCLIENT_ID` misses (reproduced, lane WD).
  - Late-stamp hold cut from about 1 s to 65–88 ms (measured, before chunking).
- **Consolidates:** `record-identity-parity`, `d8`, `d20`, `client-corpus-reference`, `resend-match-declared-typed-key`,
  `no-duplicate-records`, `entries-key-collision-replies`, `resend-duplicate-winner`, `nsclient-id-resend-removed`,
  `nsclient-id-out-of-client-ids`, `v3-default-sort-date-field`, `tied-sort-key-permutation`, `id-tie-break`,
  `strict-clinical-dates`, `fractional-epoch-date`, `strict-scalar-fields`, `numeric-strings-converted`,
  `canonical-date-text`, `empty-number-absent`, `declared-types-trusted`, `entries-date-always-present`,
  `batch-partial-commit`, `batch-write-deadline-separate`, `commit-unknown-503`, `write-clock-history-arms`,
  `multitenant-requires-write-clock`, `per-tenant-lock-bounded-hold`, `write-clock-kept-until-measured`,
  `sys-time-offset-integer`, `entries-systime-text-index`, `nominal-clinical-write-age`.
- **Open:**
  - The `NS_CLOCK_LATE_STAMP` outcome (EV4).
  - `v3-default-sort-parity` stands until S4c lands the multitenant half.
  - Some clauses here (normalization, identity parity) apply to both modes; the rows say which.

## <a id="c5-capacity-latency"></a>C5 — Capacity, latency and sizing

*This section states the current rule. The ruling behind each clause, with its date and evidence, is in the
[execution log](execution-log.md); it was rewritten to the current rule on 2026-12-02 (execution log "Ruling,
restore and node loss leave the capacity run").*

1. **Gates.** Only these fail a run:
   - an accepted write not stored, or uncertain;
   - a clinical output later than 120 s after acceptance in the steady window, or missing at the end of drain;
   - wrong, foreign-scope or stale clinical output;
   - cross-tenant access or an authorization breach;
   - an unhealthy datastore;
   - a failed completion whose reason is untyped or one of authority or scope, in any window. Every other reason is
     reported: its effect on users is judged by the clinical-output deadline above, not by its code. *(Amended
     2026-12-05, maintainer: the steady window no longer keeps its own list of declared transients. A refusal that
     recovered with on-time output, such as a tenant meeting its own import lock, is not a failure.)*

   Capacity and latency are judged on the nominal (steady) window only; operational events (a planned restart, a K
   change, a restore and its catch-up) are T4 and reported. The correctness gates (stored writes, output scope,
   isolation, datastore health, and safety-class failure reasons) apply in every window.

   The 120 s deadline applies to each enabled follower path on its own:
   - for a pushed path (a socket frame, or an alarm handed to a notification provider), the clock stops at delivery
     or handoff;
   - for a pulled path (REST polling), it stops when a fresh request would return the output, not at the client's
     next poll;
   - catch-up after a restore, like the restore itself, is T4 (C5(2)): alarms and outputs during it are timed from
     max(alarm due, catch-up start) and reported, not gated;
   - delivery after handoff to an outside provider is reported, not gated.

   Latency percentiles are not gates. Everything else is a reported figure, and a missing signal is `UNMEASURED`,
   never green.
2. **Signals** are reported, not gated:
   - latency per stage (accepted → evaluator output → delivered frame) and per request class, against the
     **latency tiers** (a nominal / planned-peak pair for each). Common hot paths are fast, as a single site delivers
     in about a second, and rarer use may take longer:
     - **T1 hot:** uploads (entries, device status, treatments) → delivered frame and → evaluator output; socket
       updates to followers. p95 ≤ 1 s / ≤ 2 s.
     - **T2 common reads:** v1 recent entries and treatments, profile, status, v3 `lastModified` sync. ≤ 1 s / ≤ 2 s.
     - **T3 occasional:** range reads over days or weeks, reports, edits and deletes, catch-up bursts. ≤ 5 s / ≤ 10 s.
     - **T4 rare:** deep history, restore and the catch-up after it, rebuild, cold load after restart, a planned
       rolling restart, K change, a cold start of the whole system. Bounded and reported; the C5(1) deadline does
       not gate these segments.
   - WAL per tenant-day; bytes per tenant-day at rest; pages per statement; 5xx; CPU and memory per role against
     prediction; convergence signals (C7(6)).
3. **K sizing.**
   - **Tenants per slice**, for the evaluator and realtime alike, is the smallest of three limits, each measured on the
     slowest planned node class (Xeon 8168 on DigitalOcean, where the CPU cannot be chosen):
     - **CPU:** 0.8 × the largest measured density that meets T1 at planned peak (p95 ≤ 2 s) for both T1 stages.
     - **Memory:** live heap after a major GC stays at or below about two thirds of the heap ceiling. Both roles use
       one rule: request = a fitted intercept + a measured per-tenant figure × the slice's sizing count (evaluator: its
       resident maximum, sized to the busiest slice, C8(4); realtime: its watched tenants, C5(6)); the heap ceiling is
       max(V8 default, ceil(1.26 × request)), set as a node flag (`--max-old-space-size`), never by `NODE_OPTIONS`.
     - **Restart (realtime only):** the busiest slice primes within the priming bound (C5(6)): 20 s + N × c_full ≤
       90 s, where N is the tenants the busiest slice primes and c_full is the wall time of one full window read at
       realtime's refresh concurrency on the slowest node class. K moves; the bound does not. Until the watched share at
       restart is measured, N counts every tenant of the busiest slice. The evaluator's reload after a restart is a T4
       signal and does not limit K.
   - K per tier is tenants ÷ that density, rounded up, and checked on the busiest slice by the binding's resident
     skew rule. Once memory has headroom a slice is a CPU-bound event loop: it scales out by slices, not by
     role-specific garbage-collector tuning or code rewrites (windows held off-heap and per-tenant read coalescing are
     not pursued).
   - Recovery from a planned restart or a K change is otherwise a T4 signal, reported per slice with a soft target of
     5 minutes that never fails a run. Service may be briefly unavailable during these rare planned events (clients
     retry); acknowledged data, one writer per tenant and isolation are never traded for it.
   - The tier defaults are provisional: they are refitted from the first operator's observed per-slice use, not from a
     new campaign.
   - *Amended 2026-12-02 (maintainer):* each slice role (evaluator, realtime) runs at least 2 slices in the tier
     defaults and operator deployments, so a rolling update or the loss of one pod affects part of the tenants, never all
     of them at once. Labs may run K 1; the binding does not refuse it.
   - Each role's density comes from the capacity model's per-operation costs and the workload mix, refitted from
     every campaign. A join that lowers cost per cycle re-measures it.
   - **PostgreSQL node** (*ratified 2026-12-04, maintainer*): the tier's database node holds the tier's tenants when
     the predicted PostgreSQL CPU at planned peak (1.5 × steady) is at most 0.8 of the node's vCPU on the slowest
     planned node class.
     - **Steady figure:** tenants × the measured per-tenant PostgreSQL cost for the workload mix, at that class's cost
       per statement.
     - **Basis:** about-linear growth in tenants (PG-SCALE 2B/2C).
     - **The 0.8 is a planning margin, as for slices, not a measured knee:** no run has yet found the PostgreSQL CPU
       at which client latency degrades. Lock-manager contention near saturation is a reported signal.
     - **Memory** does not size the node at fixture scale; at production age it is open.
     - Like K, this sets provisioning only, never fails a run, and is refitted from every campaign and from the first
       operator's observed use.
     - *Basis:* PG-SCALE 2B/2C (10k on Xeon 8168: 6.5–8.5 cores steady, 9.7–12.7 at planned peak, 0.61–0.80 of 16
       vCPU; 8 vCPU fails 10k and holds 5k). Common practice is consistent and less conservative: managed-database
       guidance alarms on, or upsizes at, sustained CPU above about 80 % and ties sustained 70–90 % to degradation.
       This rule keeps steady load at or below about 53 % so spikes (checkpoints, cohort loads) have room.
   - The level sets provisioning only and never fails a run.
   - K changes only by a planned restart.
4. **Readiness and the run sequence.**
   - **Readiness bar:** 3,000 tenants on paid dedicated nodes, measuring the round-6 freeze candidate, so one
     campaign qualifies the end state, including the performance and data-volume closure (`perf-volume-closure`).
   - **Before any spend:** one prepaid full-stack shake-out of 200–500 tenants on a fixture without the deep slice
     (depth is not its question). Every new harness path runs there once, where the prepaid cluster can express it.
   - **The paid run for a candidate:** one capacity run that restores its own fixture fresh. *Amended 2026-12-02
     (maintainer):* once LOADED it captures its PostgreSQL volume; a rerun of the same candidate within the fixture's 24 h
     window may restore from that capture, and its restore stage is reported as from-snapshot (T4).
     - *Restore stage, scored on its own.* A fresh restore under the paid settings, on a PostgreSQL volume sized from
       the restore's measured peak disk use with margin. It reports restore time, peak disk by component (WAL, base,
       temp) and size at LOADED; these are T4 and volume signals.
     - *Capacity window.* Nominal load, a migrating cohort loading history, the follower pool polling, an unprimed
       catch-up and a rolling restart.
     - A miss is fixed and checked by a targeted lab (C7(3)), and the run is repeated only when the lab cannot show
       the fix. Volume snapshots are built only if repeated runs make restores the cost that matters.
     - Prerequisites before spend: a workstation measurement of the restore's peak disk use under the paid settings,
       the prepaid shake-out of the candidate's image passing C5(1), and a paid dry run.
     - *Shake-out venue* (*ratified 2026-12-04, maintainer, launching the migration-at-scale run*): the candidate's shake-out may run on kind when, since
       the last candidate whose shake-out passed C5(1) on prepaid, only product code changed. Changes to the harness
       (controller, launcher, runner), the deploy binding, the case shape or the storage and restore path count as
       more than product code. A schema migration counts as product code; the paid run's restore stage is where it
       first meets DigitalOcean storage.
       - The kind shake-out uses the candidate's own image and the scorer's C5(1) gates.
       - Kind latency figures are not compared with prepaid or paid ones: kind shares the workstation's CPU.
       - The paid dry run is still required.
     There is no node-loss run: node loss is reported, not gated (C5(6)).
   - **Sizing inputs, not separate qualification:** the round-5 labs (L-DEEP, L-COH, L-RTPROF, L-RTK6, L-EVD) and
     the K5 rerun.
   - **Budget:** the paid readiness sequence is approved up to $20, stopping to report at $15
     (`MT-R4-PAID-3K-APPROVAL`), with cost reported before each launch. Spending needs an approved plan and budget.
   - **Benchmark:** one 5k → 10k case per freeze, deferred until after the first operator (who needs 1k–3k). It
     doubles K at a planned restart between its points, so it measures scaling across slices and the K-change
     restart. It blocks no migration wave. If 10k does not fit, the 5k point stands. It returns with its own budget.
5. **Fixtures and materialization.**
   - One fixture per catalogue, with a deep slice of 100 tenants at 365 days. Followers are 10 % (an assumption,
     until a census).
   - The product sealer runs once per candidate as its own qualification, and seal time is reported from it.
   - The restore seals with the product's own `encode()` from the fixture files (the restore shifts history onto the
     current grid, so sealed bytes cannot be built ahead). Equivalence with the product sealer is checked once per
     sealer identity (sealer code, catalogue, encoder, Node version, restore script).
   - The first paid run of a candidate materializes its database by its own fresh restore (C5(4)); only a rerun of
     that candidate within 24 h may restore from the first run's capture (amended 2026-12-02).
   - The device-status seal stays: plain rows in daily lz4 partitions take 13.7× the bytes per tenant-day, indexes
     included.
6. **Deployment shape.**
   - **PostgreSQL:**
     - Resource requests follow typical use, and the scheduler decides placement.
     - One PostgreSQL primary on its own node, grown vertically, with a 1 GiB memory-backed `/dev/shm`.
     - Its volume, for operators: max(P12 + 1.5 × WAL peak, (P0 + 1.5 × WAL peak) / 0.70), rounded up to 10 GiB, where
       P0 and P12 are the projected bytes at rest now and at 12 months; an alert at 70 % used, with online growth.
       The deploy's tier defaults follow it with no migrated history (3k = 300 GiB, 1k = 110 GiB); operators who
       migrate history size up from the projection table. A test run sizes its volume from its own measured restore
       peak instead.
     - Capacity load starts after autovacuum on the large tables and a warm volume.
     - api connections are not added until read latency is within target.
     - `max_connections` comes from the declared connection budget.
   - **Slices:** evaluator K and realtime K are each 1–32.
   - **api:**
     - A `RollingUpdate` Deployment of two or more replicas, with `maxUnavailable: 0` and a PodDisruptionBudget.
     - The app drains on SIGTERM: it closes its listener, finishes in-flight requests, closes idle keep-alives and
       exits by its deadline.
     - The manifest carries a `preStop` sleep of about 5 s, while endpoints update, and
       `terminationGracePeriodSeconds` above sleep plus drain.
     - Kubernetes timing lives in the manifest, not the app.
     - Availability during a rollout (502/504, uncertain writes) is a reported signal.
   - **Realtime and evaluator StatefulSets:**
     - Each carries a PodDisruptionBudget (`maxUnavailable: 1`) and a default topology spread across hostnames
       (maxSkew 1).
     - The spread evens slice counts across nodes and still lets several slices share a node; density stays C5(3)'s.
   - **Realtime sizing:**
     - Sized by watched tenants (it holds a tenant only while it has sockets, C2(7)), by heap per watched tenant and
       by CPU per window read and per watched socket, all fitted from campaigns, under C5(3)'s three limits.
     - It scales vertically by its requests, and horizontally by raising realtime K with a planned restart (static
       hash ownership), with no new parameter.
   - **Realtime restart:**
     - socket-edge routes a tenant to its slice by ordinal, to the slice's pod whether or not it is ready (the
       `realtime-peers` service publishes not-ready addresses).
     - A serving slice admits every owned tenant's socket, including while it primes; admission still checks
       ownership and registry membership, and C6 authorization is unchanged. A slice that is not serving answers 503
       `REALTIME_NOT_READY` with a jittered `Retry-After` (a constant bound).
     - A restarted slice primes only the tenants whose sockets reconnect to it; a tenant with no socket is not read.
       It reports ready once a settle window of 10 s (twice the stock client's 5 s reconnect ceiling) has passed since
       it began listening and every such tenant holds a settled first read (a current frame, or a read that failed),
       or at the 90 s priming bound, whichever is first. A StatefulSet rolling update therefore restarts slices one
       after another, each once the previous holds current frames for its viewers.
     - A tenant whose sockets close is released under C2(7).
     - Realtime's full-read concurrency (`REFRESH_CONCURRENCY`, `lib/server/serve/preview-realtime.js`) is the
       measured value that fits realtime's database pool (`pool-config.js`).
   - **Owed before the first operator tenant** (not blocking the paid readiness sequence):
     - priming without per-tenant api authorization (each socket is still authorized at admission);
     - a typed `REALTIME_NOT_READY`;
     - a restore, generation or datastore invalidation closes the tenant's sockets by transport, so the client
       reconnects and receives a full frame, as `STORAGE_CONTINUITY` does. Revocation and tenant removal keep the
       namespace disconnect, which ends the client's reconnect.
   - **Node loss is the platform's concern and is reported, not gated.** Kubernetes and the cloud controller replace
     a lost node's pods with their defaults; the application adds no eviction, force-delete or lease machinery. A
     StatefulSet pod is not recreated while its Node object exists, which is what keeps one evaluator writer per
     slice. Recovery is reported as the measured platform timeline (one-node pool, n = 1: NotReady 51 s, Node
     deleted 61 s, replacement Ready 114 s after the droplet was deleted) plus the slice's priming time from the
     capacity run. A cold start of the whole system is T4: bounded and reported, not gated.
   - **Basis (measured, n = 1):**
     - Realtime restart (R6-RTREADY, 3k, K = 6): a rolling restart passes, with the last current frame 63–95 s per
       slice; all six slices at once fail at 204 s.
     - Realtime heap: 3.1 MiB per watched tenant on the round-6 read path (snapshot, 100 tenants; local
       `HANDOFF-RT-GC-DENSITY-20261203.md`), against L-RTPROF's 1.95 MiB on an earlier read path. Run d's realtime heap
       at about 900 watched per slice reached 81–84 % of V8's 4,288 MiB default (read-derived from the run's samples).
7. **The utilization curve.** Capacity campaigns report p95 against slice utilization for both T1 stages. For 3k they
   also report the evaluator slices needed at levels of 1, 2, 5, 15 and 30 s, from runs already planned.
8. **Density experiments.** When a point is cheap and repeatable (local or already-paid capacity, a materialization
   already made), campaigns measure denser packing:
   - the evaluator resident limit below the tenants a slice owns (for example 100 %, about 60 % and about 40 %);
   - more tenants per slice on smaller memory requests.

   Each point is one run, repeated only if it disagrees with the prediction. It reports memory per role, evaluator
   CPU, rebuild (eviction) counts and both stage latencies. Capacity is measured on active tenants: with every tenant
   active, a lower resident limit trades memory for rebuild CPU on each evicted tenant's next upload. Each point
   gives that exchange rate and shows whether a slice is bound by memory or by CPU. These points are signals that
   inform C5(3), C8(4)'s resident limit and the node shapes. They never block the readiness sequence.

- **Motivation:**
  - Operators size for 1k–3k tenants; 10k is 2× the largest known provider.
  - Users notice display latency.
  - Runs fail only on product properties.
  - A run that must pass every stage at once loses all its measurements to one failure: paid launch 1 stopped on a
    full disk in its restore.
- **Basis (measured):**
  - Sizing rule (C5(3), 2026-12-03), all n = 1:
    - Memory limit: at 900 watched per realtime slice, a heap ceiling of 1.5 × request against V8's default cut
      main-thread time per read from 158 to 91 ms, event-loop utilization from 0.98 to 0.55 and frame lag p50 from
      25 s to 273 ms (local `HANDOFF-RT-GC-DENSITY-20261203.md` §7). Evaluator live heap is linear at 3.63 MiB per
      resident, 0.43 of the ceiling at 900 residents (local `HANDOFF-EV-GC-DENSITY-20261203.md`).
    - Restart limit: on paid run d, slices of about 1,000 tenants primed every tenant one after another in 220–355 s,
      past the 90 s bound; every late frame fell in its own slice's priming (R6-CONFIRM-SCORE). c_full is 0.216–0.225 s
      on the 8168 (read-derived from RT-PRIME-COST, local `HANDOFF-RENDER-FIT-10K-20261203.md`).
    - Watched-only priming: core `6c4a362fd`, merged to the round-6 integration branch at `4c94e9387`. Workstation
      shakeout (core `4c94e9387`, deploy `21af1c1`, K 1, 500 tenants, 250 watched; local
      `HANDOFF-PRIME-WATCHED-SHAKEOUT-20261203.md`): ready 30.5 s after listening with 250 watched tenants primed, no
      unwatched tenant read, no socket refused by the restarted process, every watched viewer framed (first frame p95
      31.6 s from the restart); 101 ms CPU per priming read with the reconnect handshakes included.
  - At 1,000 served, p95 was 2.65–2.88 s with 3 slices and 14.35–15.63 s with 2.
  - About 250 per slice gave 5.7 s (Xeon 8168).
  - Restart segments ran 10.1–82.6 s.
  - WAL grew by 789–951 B/s per served tenant (KL, KP).
  - K5 rerun at 3k: T1 at peak held (evaluator output p95 0.90 s, delivered frame p95 1.7 s); WAL 10.1 MB per active
    tenant-day; restored database 14.5 GiB.
- **Consolidates:** `display-latency-levels`, `latency-objectives`, `k-sized-for-nominal-at-3k`,
  `evaluator-capacity-headroom`, `performance-signals-not-gates`, `capacity-characterize-not-gate`,
  `outcome-evaluator-gate`, `four-product-failures`, `deadline-from-acceptance`, `k-restart-correctness-gates`,
  `readiness-bar-3k-nominal`, `benchmark-5k-10k`, `readiness-venue-split`, `k-ladder-before-paid`,
  `round3-paid-run-skipped`, `perf-volume-closure`, `write-volume-before-round4-freeze`, `follower-share-assumed`,
  `round4-fixture-deep-slice`, `fixture-files-per-catalogue`, `requests-typical-scheduler-decides`,
  `evaluator-k-planned-restart`, `evaluator-k-bound`, `statefulset-ordinal-scaling`, `one-large-postgresql-primary`,
  `run-profiles-by-question`, `capacity-test-tiers`, `api-rolling-update`, `pg-connection-budget`; and, for their
  p95 gate only (superseded), `round3-evidence-pruned`.
- **Open:**
  - The watched share at restart, which sets realtime N in C5(3)'s restart limit. At 10k the restart limit gives
    realtime K 42 with every tenant counted and 37 at 88 % watched, above the 1–32 slice bound (read-derived); it fits
    the bound at or below about 77 % watched. 10k carries no realtime tier default until the share is known.
  - Evaluator density past 1,000 residents per slice: at 900 residents on one workstation core, output p95 was about
    3.6 s at event-loop utilization 0.46 (stalls up to 2.4 s, cause not profiled; n = 1). 10k's evaluator K comes from
    the CPU limit on the best paid point (about 1,000 per slice), not from that lab.
  - `k-ladder-before-paid` still places the 3k case on the prepaid pair; C5(4) (`readiness-venue-split`) supersedes it.
  - The follower census, which sets the production mix.
  - Inputs to the volume rule that are not yet measured, each of which can change an operator's volume:
    - dead space over months (the projection assumes 10 %, read-derived); closes from the first operator's
      monthly table statistics;
    - the density of migrated history (the projection is an upper bound for a Loop-only roster, +40 % against
      L-DEEP); closes from the first migration wave's bytes per migrated tenant-day;
    - the product's own restore peak from a backup (the fixture tool's peak is a harness figure); closes by
      recording peak disk use in the existing restore drill.

## <a id="c6-isolation"></a>C6 — Tenancy security and isolation

1. **Serving roles** never own tables or bypass row-level security. *Boot and readiness (maintainer, 2026-12-01):* a
   serving role checks only what it needs to serve safely now: it connects, the migration ledger is at the head its
   code expects, and its own login is not a superuser and has no `BYPASSRLS`. It runs no catalogue-structure or
   database-wide privilege audit, at boot, on a startup probe or during recovery. Catalogue and privilege verification
   runs once per deployment in admin or the deploy's pre-start step
   ([catalogue-verification-admin-owned](multitenancy-decisions.md#catalogue-verification-admin-owned),
   [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal)). It ignores objects the
   catalogue does not own (extensions, operator monitoring objects), except one narrow check: no function that a
   serving login can execute runs as `SECURITY DEFINER` under an owner that can bypass row-level security. Code at
   round-6 integration `951c4b1ca` does not conform yet. With an extension installed, tenant-admin, ui and admin each
   refuse at start because each runs its own database-wide sweep of the login's reach (measured, DIAG-PGSS); api,
   realtime and evaluator start. The serving roles' isolation check is a catalogue audit on the Kubernetes startup
   probe (read-derived). Lane FIX-BOOT brings the code to this clause on the round-6 integration branch.
2. **Tenant binding:** the binding is transaction-local, and a session without a binding sees nothing. A token for
   tenant A fails on tenant B.
3. **Grants per role:**
   - api: read and write;
   - evaluator: trusted worker. *Amended 2026-11-30 (maintainer, round-6 ruling D1/D5; effective at the round-6 catalogue cut):* its operational tables (the work
     checkpoint; the notification requests and producer state for discovery; the lifecycle windows, activity, write
     clock, settings and operator policy, read-only) keep ENABLE and FORCE row-level security and their tenant policy
     for every other role. The evaluator's own logins get one role-scoped permissive policy `USING (true)`: SELECT and
     the granted UPDATE columns on the checkpoint; SELECT only elsewhere. Writes to notification requests, heads and
     producer state keep the tenant policy (binding on the write). Its clinical reads stay tenant-bound (C6(2)). An
     evaluator write to an operational table is keyed by the tenant bound during the read that produced it; a
     statement over several tenants joins each record by that tenant and refuses unless every record is written. A
     privilege test fails if a `USING (true)` policy names any role other than the trusted logins, or if a trusted
     login holds more than SELECT on a clinical table;
   - realtime: the write clock and checkpoint metadata, plus a read-only, tenant-bound role with SELECT on everything
     building the frame reads: the clinical collections the frame carries, and the tenant's settings and profile
     (C2(5)). Its row-level-security policy binds the tenant; the window is bounded by realtime's own queries (C3(2)),
     not by a policy predicate. Predicates stay in the leakproof forms of C3(1). No write grant (C2(4)). *Amended
     2026-11-29 (maintainer: "give realtime whatever permissions it needs for optimal performance given this updated
     design decision at least temporarily"); reviewed at the round-4 freeze against RT4's measured needs.*
     The realtime login holds no direct clinical grants of its own; it reads only through the inherited role, so
     leftover direct grants (for example on a restored fixture) are revoked.
   - migration (legacy move): the maintenance operator grants with the native selection, plus the recommission
     readiness grants (SELECT, INSERT, UPDATE(`activated`) on `tenant_lifecycle_recommission`; SELECT(`artifact_digest`)
     on `tenant_lifecycle_key_retention`), so its restore window is admitted through the one path every window uses. It
     holds no UPDATE on `tenant_activity` (round-3 O7). Restore authority: C6(5). *(Ruled 2026-12-01, FIX-LMGEN option B;
     basis and history in the execution log.)*
     The cohort's history load runs on the product path: the legacy-move controller in admin starts the loader as its
     child process (`lib/legacy-move/tools.js:84-88`), as the migration login read from admin's existing credential
     file (no connection string rendered), holding the load grant set only: reads and column inserts on the tables the
     load writes, plus the row locks it takes (seal lock `UPDATE(tenant_id)`, clock floor `UPDATE(last_stamp)`, the
     resend-order sequence); no UPDATE or DELETE of rows and no view writes (core `insertionGrants` mode `load`, deploy
     `migration.js`, which revokes the rest on bootstrap). A window repair, which deletes rows, is refused for this
     login. The cohort Job runs
     only `move.js`, holds no database credential, and the output directory is a scratch volume. *(Ruled 2026-12-01,
     maintainer, M1 (a) as corrected after reading the load path.)*
   - admin (deployment admin API): *Ruled 2026-12-01 (maintainer):* besides its provisioning grants, its database login
     holds SELECT, INSERT and UPDATE(`active`) on `tenant_lifecycle_restore_authority`, under row-security policies
     for that login only, so the admin API can revoke or restore one tenant's operator access for one role (C6(5)).
     Nothing else is widened.
   - device-status seal job: *Ruled 2026-12-01 (maintainer, R6-D2 deploy stop at C6(7); effective at the round-6
     cut):* the hourly seal job (C1(3)) has dedicated logins of its own. The job uses them and no other identity holds
     them. (a) The seal owner is a login that is a member of the table-owner role. Its only purpose is the device-status
     day-partition DDL (create, attach, detach, drop) and the emptiness reads that precede a drop. (b) The seal
     operator is a tenant-bound login with the device-status serving grants plus the lifecycle operator grants it
     needs to run under the generation fence, as the restore test's restorer does. Both credentials are per-deployment
     Secrets mounted only into the seal CronJob (Compose: the seal service), seeded by provisioning beside the other
     role credentials; neither is on a multitenant interface (C6(7)). The seal job is not a serving role. C6(1)'s
     refusal of owners and `BYPASSRLS` still applies to every serving login, and a privilege test fails if a serving
     login or the migration login is a member of the table-owner role. Whether the seal owner needs `BYPASSRLS`, or
     whether table ownership with `row_security = off` is enough, is measured by the deploy lane's privilege test,
     not assumed. Basis (read-derived, R6-D2 deploy lane): the table owner is created `NOLOGIN`
     (`bindings/compose/multitenant/bootstrap.js:149`). In Kubernetes only the provisioning superuser can run the
     partition DDL. The alternatives were rejected: superuser in an hourly job, or widening the legacy-move migration
     login to table ownership. *Amended 2026-12-01 (maintainer, after R6-D2-DEPLOY measured that the seal owner needs
     `BYPASSRLS`):* the seal owner's reach is narrowed to device-status. The device-status tables get their own
     NOLOGIN owner role (`<prefix>_devicestatus_owner`, no `BYPASSRLS`), which owns the whole device-status catalogue
     (rows, days, view, seal lock, functions, partitions) and nothing outside it. The seal owner is a member of that role
     only (INHERIT, SET) and keeps `BYPASSRLS`. The job builds a partition as its own login and hands it to the parent's
     owner before attaching it. It does not run the DDL under that role, because ATTACH's foreign-key check fails under a
     role without `BYPASSRLS` (measured, R6-PARTOWN). Deploy provisioning sets the ownership on fresh and existing
     deployments; no migration changes. Built on core `57f9c49a5` and deploy `0566829` (GRANTS-NARROW); in effect from
     the image built after the paid launch-1 head.
   - No role gains a grant that a ruling has not named.
   *Amended 2026-12-07 (maintainer, SCHEMA-REDUCE rulings; lands with its phase B):* Grants go to one NOLOGIN group role per process, written in the baseline SQL; the deploy only creates logins and grants them membership. About 33 roles become about 14: the `lifetime_*` roles fold into their process role, `owner_reader` into `owner_writer`, `suppression` and `activity_reader` into the evaluator, `display_reader` into each reader. The seal pair, migration and the NOLOGIN owners stay.
4. **Definer functions** take the tenant from the binding and return keys only. *Amended 2026-11-30 (maintainer, round-6 ruling D5; effective at the round-6 catalogue cut):* `tenant_notification_schedule` is retired: discovery is a plain statement under the outbox login's role-scoped read
   policy. `tenant_notification_mark_ack` (alarm, serving) is unchanged.
5. **Restore** is suspend, drain, replace, activate, under a tenant generation fence. A write takes the tenant lock,
   reads the generation and compares it again before commit. A read skips the lock only inside a read-only
   REPEATABLE READ transaction that reads the generation in the same snapshot. Restore keeps the tenant id; a clone
   gets a new id and new secrets. While a site is suspended, refused requests (uploads included) return 423
   `TENANT_SUSPENDED`; paused reads return 423 `TENANT_PAUSED`.
   **Restore authority.** Through round 5 a window needs an active per-tenant authority row for its role
   (`maintenance-window.js:84`), and the deploy's move command grants it per cohort after enroll. *Ruled 2026-12-01
   (maintainer, D7 item 1; effective at the round-6 cut):* authority is per deployment and per operator role. A role that
   holds the operator grants of C6(3) is admitted unless the tenant has an inactive authority row for that role, which acts
   as a revocation. Per-cohort granting is removed. Serving identities still hold no operator grant; the generation
   fence and suspend, drain, replace, activate are unchanged. Basis: the row added an operator step, not a barrier,
   because only the deploy's bootstrap identity, which can already do anything, writes it (D7 design note).
   The deployment admin API revokes and restores it (`PUT /v1/tenants/{id}/restore-authority/{role}`, body
   `{"active": false|true}`; ruled 2026-12-01). Deactivating a tenant's site is a separate question, not ruled.
   *Amended 2026-12-07 (maintainer, SCHEMA-REDUCE rulings; lands with its phase B):* The lifecycle operations and clearance tables are removed (no writer). Replacing restore claims keyed on backend pid and start time with session advisory locks, and the trigger-maintained registry change log with a revision column, are deferred to follow-up PRs. *Amended 2026-12-08 (maintainer, [tenant-deletion-irreversible](multitenancy-decisions.md#tenant-deletion-irreversible)):* deletion confirmation suspends, drains under this fence, erases the tenant's rows and destroys its keys, with no undo afterwards; recommission, its `tenant_lifecycle_recommission` table, index and grants, and post-deletion key retention are retired.
6. **Operational catalogues** stay out of per-tenant export, restore and delete. The pre-restore census of connected
   writers is retired (`unclear-rows-resolved`, 2026-11-18); a role's write privileges are checked by a privilege test.
   A tenant's defect is handled as that tenant's, not the deployment's. *(Corrected 2026-11-29.)*
7. **Credentials and the operator plane:** no deployment-wide secret on any multitenant interface. Each tenant keeps
   its own root credential, and derived tokens are tenant-scoped. Platform administration has its own entrypoint and
   is secured by unreachability; tenant administration is authenticated and tenant-bound on its own listener.

- **Motivation:** one tenant's data is never visible to another. This is a product property and a gate (C5(1)).
- **Basis:**
  - Cross-tenant and unbound controls pass in every P1 and P3 arm (measured, S4 phase 0).
  - A shared dictionary fails them (measured).
  - Realtime's earlier clinical revokes came from the stream era's output-only realtime (read-derived, `0faa356e9`).
- **Consolidates:** `d3`, `d7`, `d13`, `d14`, `exclusive-application-postgres-ownership`,
  `trusted-worker-performance-boundary`, `census-operational-list`, `restore-identity-and-cloning`,
  `restore-fence-generation`, `restore-fence-read-path`, `restore-suspend-drain-replace`, `unclear-rows-resolved` (census retirement),
  `tenant-defect-tenant-scoped`, `platform-application-boundary`, `suspended-refusal-423`; the role clause of
  `realtime-window-read-ordered`.
- **Open:**
  - The isolation witness for the realtime window role at the round-4 freeze.
  - A privilege test for that role (read-only; no write lands).

## <a id="c7-round-process"></a>C7 — Round process

1. **One integrator per round** owns the catalogue and merges the lanes in a stated order. In round 4 that is S4a:
   PR-code and PT (pool-topology retirement) → EV4 → S4c → S4b → RT4 + EV4-projection → WV routings (order from the round-4 coordinator handoff). One
   freeze, then one independent review (given the diff, not the conclusions) before the fixture rebuild and the
   campaign (coordinator handoff).
2. **End-state candidate:** every input in flight joins once and is qualified once. Bisect only if acceptance is red.
3. **Evidence by predictability:** a change whose effect the code predicts is evidenced by a targeted test with a red
   control (when that test is a new kept gate, C7(4)), and nothing more. Measurement is kept for answers the code
   cannot predict: nominal service at scale, deep history under memory pressure, lock behaviour under load after a
   concurrency change, and legacy-move capacity. *Amended 2026-11-30 (maintainer):* a predicted performance or volume change ships
   with a targeted effect test that measures the predicted quantity (pages, rows, calls, bytes) in a lab, on the shape
   that showed the cost, plus an equivalence oracle where output could change. The integrated candidate is qualified
   once, together: one review, one full suite, one campaign. A read-derived prediction triggers at most the smallest lab
   that can confirm it, never a fix; a fix waits for the measurement (maintainer, 2026-12-02).
4. **Testing (round 4; ruled in the round-4 regroup, recorded here — new, approved):**
   - Affected tests only per lane, and the full suite once at the freeze. *Amended 2026-12-02 (maintainer):* once a
     candidate's full suite has run, operations and recovery work (deploy binding, drills, harness, configuration and
     small core changes to boot, restart or scheduling paths) merges on its affected tests plus the targeted drill or
     lab for the behaviour it changes; the full suite is not re-run for it, and runs again at the next product freeze.
   - **Venue (maintainer, 2026-12-01):** the workstation runs targeted labs that test a prediction or verify a fix
     (one component or path, its own containers, pinned cores). Whole-system behaviour (multi-node rollouts, cloud
     block storage, the full workload mix at scale) runs on Kubernetes nodes, prepaid or paid as the case needs. No
     whole-system campaign runs on the workstation: shared cores and host memory make it flaky (K5's host-memory
     exhaustion).
   - Code not yet in production (multitenant has no operator yet) is verified by its affected tests and by the one
     campaign per candidate. A red control is needed only for a new kept gate that protects isolation,
     authorization, one writer per tenant, restore fencing or the 120 s clinical deadline, once, in its cheapest
     form. Harness, setup-cost, configuration and reporting changes need none, and neither do signals, re-runs or
     probes. Briefs do not ask for red controls by default.
   - None for removals, **except** removing a mechanism that protects restore fencing, one writer per tenant, the
     clinical deadline, isolation or authorization: that removal keeps a break-it control
     (`architecture-justified-removal`).
   - *Clarified 2026-11-29 (maintainer):* deleting a retired branch that a protected path no longer takes is an ordinary
     removal, not the removal of a protecting mechanism. Example: the retired `intakeProfile` configuration and its pool
     branch of catalogue selection (`lib/tenant-operations/selected-platform.js:85-117` at core `624dc5852`; deploy
     `restore.js` still accepts it as an alternative to `nativeSelection`). The generation fence stays (the native
     branch takes its constraint from `generation-domain`), and the existing restore tests, run as affected tests,
     are the check.
5. **Removal is part of the round.** Retired code, tests, catalogues, harness paths, worktrees and images are pruned.
   A retired-names smoke check keeps them out, listing *paths* where a word is still live (for example
   `lib/pgstream/typed-checkpoint.js` is live).
6. **Convergence signals,** reported at every freeze; these are signals with no thresholds:
   - decision rows and contract amendments since the previous freeze, by kind;
   - layouts per collection;
   - named counted exceptions;
   - unruled lint findings;
   - `lib/` and harness line counts;
   - switches and parameters;
   - suite size;
   - retired-names entries;
   - K4's prediction error per role.
7. **Rulings between rounds:** during a round, rulings are made only to fix correctness or safety or to unblock a
   stopped lane; everything else is batched to the freeze. A mid-round ruling names the briefs it changes, and the
   contracts owner updates them in the same change. A brief cites contracts and clauses, with the brief rules of
   `AGENTS.md` §4: stop and report a mismatch, and confirm the head and that the task is still open.
8. **Fresh context per phase.** A lane may change model at a phase boundary from its handoff. Model choice by phase is
   guidance in the coordinator handoff.
9. **Spread load, never synchronize it** *(new, approved 2026-11-30, maintainer: "apply predictable engineering
   principles, e.g. avoid thundering herd at midnight")*. Product, deploy and harness work follows these; a brief cites
   this clause:
   - no per-tenant work becomes due at one wall-clock instant (midnight, :00, a 5-minute grid); a global horizon is
     fine, the work it releases is spread;
   - per-tenant phase comes from the tenant hash, `hash(tenant) mod period`: stable across restarts, no stored state
     (in-tree example `lib/tenant-connector/runtime.js:39`);
   - retries use capped exponential backoff with equal or full jitter, capped inside the clinical deadline;
   - a timer every pod starts at boot gets a random first phase, and a renewal or recheck inherits no phase from a
     reconnect storm;
   - cold loads pass bounded admission, and rollouts are paced by warm time, not only readiness;
   - scheduled jobs run off :00 and off multiples of 5 minutes, with `concurrencyPolicy: Forbid`, tenants sequential,
     daily work split across runs by tenant phase;
   - server-advised delays (`Retry-After`) are randomized;
   - burstiness is measured as a per-second series folded on its period (wall clock, restore anchor, restart instant);
     it is a reported signal, never a gate (C5(1));
   - the harness defaults to realistic per-tenant phase, and a synchronized scenario is labelled as a worst case.
10. **Idiomatic first** *(new, approved 2026-11-30, maintainer: "velocity of delivery, simplicity and predictable
    cloud-native idiomatic design that mirrors what other projects do"; drafted by session -9c, loosened by the
    contracts owner where the draft prescribed more than the rulings do)*. Where a platform feature or a common pattern
    solves the problem, prefer it to application logic. This is guidance for choosing, not a gate: a design note that
    departs from it names the pattern it passes over and why, and nothing is refused for departing.
    - **Platform before application:** rollout, restart, readiness, scheduling and resource limits use Kubernetes as
      designed (for example the api restart in C5(6): app drain on SIGTERM plus a manifest `preStop` sleep); application
      code does not re-implement them. Its own timers (debounce, level pass, drain deadline) follow C7(9). Partitioning,
      locking, retention and backup use PostgreSQL features where they fit.
    - **Work shape suggests ownership:** per-tenant work with resident state runs on owned slices (fixed hash ranges,
      one writer per tenant, durable rows as the truth, memory a cache rebuilt on assignment), as Kafka consumer groups
      and Temporal shards do; a stateless job that needs a durable queue uses the common `FOR UPDATE SKIP LOCKED`
      claim pattern (Graphile Worker, River, Oban). K changes by a planned restart (C5(3)).
    - **Data that grows with time and is read by time** is partitioned by time and maintained by a scheduled job (C1(3)),
      not by per-request code.
    - **Scale order:** application roles scale horizontally; PostgreSQL scales vertically first, then read replicas for
      heavy reads; sharding only when a measured single primary cannot carry the load.
    - **A standard pattern with a predictable effect is ruled on its basis** and confirmed by the next campaign's signals
      (C7(3)); no separate lab arm compares it with a custom alternative.
    - **Support paths stay simple:** a narrow-tier or admin feature keeps single-site behaviour by the cheapest bounded
      means, with no kept gate or red control of its own.
    - **Test setup prefers existing paths:** a harness shortcut builds on what the product or platform already provides;
      lab-only machinery is added when it clearly saves more machine time than it costs to keep.
    - **Out-of-contract shapes are not emulated:** a shape no corpus client sends gets the general behaviour or a stable
      4xx (C4(8)); no lookup, index or machinery is added only to detect it.

11. **Design and implementation exit** *(new, approved 2026-12-05, maintainer)*. The multitenant design and
    implementation phase closes, and cutting the work into reviewable commits for `official/dev` begins, when all of
    these hold:
    - **E1 frozen candidate:** one core and one deploy commit are named. After it, only fixes for failures found under
      E2–E4 join, and no new migration. A significant performance regression against the previous qualified run on the
      same load and the same data shape counts as such a failure (maintainer, 2026-12-13); roughly the same is fine, and a
      difference that comes from the data shape (full windows against mostly empty ones) is not a regression.
    - **E2 upgrade confirm:** the 3k confirm (a retained snapshot restored into the candidate, a steady window, then a
      rolling restart) passes C5(1).
    - **E3 suite:** the full suite and prcheck pass once on the candidate.
    - **E4 single-site parity:** a differential against `official/dev` on the candidate shows that a single-site
      MongoDB install behaves as before.
    - **E5 soak:** the SOAK on an earlier candidate counts for this one, together with each later merge's targeted
      test; it is not rerun.
    - **E6 ratification:** the maintainer ratifies C1–C8 as the frozen design. Each open item is closed or deferred,
      and a deferral becomes a stated limit of the PR.

    The 10k repeat is the public benchmark, not an exit criterion. Bursts, refusal codes and other signals are
    reported, not gated (C5(1)).

12. **Cut method** *(new, approved 2026-12-05, maintainer)*. After the exit (C7(11)), the work reaches `official/dev`
    as a series of PRs. Each PR is rebuilt from the pile's final state, not by replaying its history.
    - **#8898 is the pile:** working code and its evidence, not merged. It is updated at the exit and after the
      cross-cutting refactors. It is closed with links when the series reaches equivalence.
    - **Order:** the PRs that add nothing multitenant come first. These are single-tenant fixes and backfixes, features
      and enhancements, security, test infrastructure, and the architecture a single site runs. **One multitenant
      PR** follows and adds the tenancy pieces on that base, changing single-site behaviour little or not at all. A
      piece goes before the multitenant PR when a single site runs it; otherwise it is in the multitenant PR. Parts
      that are only reviewable together land together; the cut plan says which.
    - **Refactor timing:**
      - A cross-cutting refactor changes an interface or a construction pattern that several PRs use, or the order the
        PRs can stack in. It is done on the pile before the cut, and all of them are requalified once together.
      - A refactor local to one PR is done while that PR is cut.
      - Everything else goes in follow-up PRs.
    - **Each PR** is green on `official/dev` plus the PRs before it, and it passes the single-site differential
      (Gate 1 `--single-site`). Its body names any change a single site notices. Once a piece is cut, its fixes go to
      its PR, not the pile.
    - **Equivalence:** the series' final tree equals the pile's, excluding harness and tooling that stay out of core,
      and every remaining difference is explained. Then one requalification (a kind shake-out and a 3k confirm) runs
      on that tree, and the pile's evidence carries over to it.

- **Motivation:** velocity without reintroducing retired machinery, and agents of any model reading only what their
  phase needs.
- **Basis:** process; read-derived from the 2026-11-28 and 2026-11-29 rulings.
- **Consolidates:** `round4-storage-split`, `round4-storage-scope` (process), `end-state-candidate`,
  `evidence-by-predictability`, `predictable-fixes-then-test`, `architecture-justified-removal`,
  `serial-machinery-retirement`, `harness-merge-then-prune`, `fresh-context-phase-ownership`, `component-contracts`,
  `rulings-between-rounds`; the removal half of `evaluator-switches-adopted`. Historical, not consolidated:
  `three-lane-coordination`, `round4-storage-before-track2`, `performance-track-first`.
- **Open:** none.

## <a id="c8-evaluator-memory"></a>C8 — Evaluator memory and residency

1. **Residency:** each slice keeps every owned tenant's window resident. Its output is byte-identical to a bounded full
   rebuild, with the browser frame excluded (C2(2)). A restore-generation change, a settings change or an unbounded
   change re-reads in full; changes come from the pending mark, never from hint payloads.
2. **Mechanisms:** resident working set, encode delta, window levers and canonical prepass are the only path; their
   switches are deleted. `NS_EVALUATOR_RESIDENT_MAX` is the memory bound.
3. **Device status:** one copy per row in the resident window. The fitted-status variant is not built, because the
   Glooko checkpoint deletes inside the window.
4. **Memory plan:** requests are refitted from median use; the heap ceiling is set at a measured growth factor over
   the live set. Every owned tenant stays resident; the resident maximum is sized to the busiest slice. No active-tenant
   limit is proposed: EV4 measured the non-resident cost (Open) and eviction would save about 3.8 MiB per resident
   while every cycle of an evicted tenant pays that cost. The memory bound is a size-bounded LRU that already works in
   serve mode: `NS_EVALUATOR_RESIDENT_MAX` drives `trimResidents()`, which evicts the least recently evaluated tenant,
   never one mid-evaluation, and keeps its published output and due-time timer, so time-driven alarms still fire
   (read-derived, core `e0faa2301` `evaluator-runtime.js:144-146,260-274`). Setting the limit below the tenants a slice
   owns caps memory without new machinery; that is a sizing choice, made from measurement. The separate idle timer
   (`evictAfterMs`) has no effect in serve mode (`:307`) and is not needed.
5. **No worker threads.** The evaluator scales by slices and by cost per cycle; plugins run unchanged, and incremental
   evaluation inside plugins is not pursued. Multitenant offers no `dbsize`.
6. **Settings:** a slow safety-net re-read of every tenant's settings, plus change-driven reads.

- **Motivation:** an operator memory plan that is predictable per resident; the evaluator's main thread is the binding
  resource.
- **Basis:**
  - Live heap per resident fell from 4.38 to 3.71 MiB (measured, local `HANDOFF-EV4-evaluator-memory-20261129.md`).
  - Requests were 1.49× mean use at 5k (measured).
  - The memory fit is 1,483 MiB + 4.97 MiB per resident (quoted from KL2's handoff, not re-measured).
- **Consolidates:** `stateful-evaluator-resident-window`, `evaluator-memory-round4`,
  `evaluator-residency-measure-then-cap`, `evaluator-switches-adopted` (mechanism half), `evaluator-scaling-strategy`,
  `dbsize-out-of-multitenant-initial`, `evaluator-settings-safety-net`.
- **Closed 2026-11-29:** the non-resident cost, measured once by EV4 on `e0faa2301` (warm cache, local): +44–121 ms
  Node CPU and +46–58 ms PostgreSQL CPU per evaluation, 11–74× the pages and 3.7–4.7× the time to output of a resident
  cycle, identical output; history depth adds little (the full read is bounded by the 2-day window). Live heap
  3.757 MiB per resident at 256 residents, flat against 128.
