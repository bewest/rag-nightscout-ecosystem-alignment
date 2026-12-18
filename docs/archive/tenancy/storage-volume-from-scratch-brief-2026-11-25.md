# Multitenant storage volume: would we build it the same way again?

*Brief for the maintainer and contributors, 2026-11-25. **Proposed except where a row says decided.** It asks
whether the 3–5× volume gap to MongoDB is a cost of the architecture or of choices we can now reverse, given
that no production database exists ([prerelease-schema-in-place](../../30-design/tenancy/multitenancy-decisions.md#prerelease-schema-in-place)).
It builds on the [layout proposal](storage-layout-proposal-2026-11-23.md), the
[tiering proposal](storage-tiering-proposal-2026-11-24.md) and the
[boundary comparison](storage-boundary-alternatives-2026-11-24.md), and restates only what the argument needs. Labels:
**measured** (a run we did, evidence named), **read-derived** (code, records or arithmetic). Raw evidence stays
local: `artifacts/lean-layout-bytes-20261125/` (scratch layouts, this brief's measurements) and the three lane
reports summarised in section 6.*

## 1. Answer

**No, we would not make the same storage choices again.** The gap is not caused by PostgreSQL, by row-level
security or by multitenancy. It comes from one assumption applied everywhere: *the multitenant store must
reproduce MongoDB's behaviour for any field, of any type, in any order.* That assumption produced:

- the whole document stored as jsonb **plus** about 11 generated columns copied out of it;
- MongoDB's index list re-created with a tenant prefix (15 indexes on entries, 12 on treatments);
- a 16-byte uuid tenant key leading every index entry;
- type-bracketing branches, sparse "exception" indexes and array indexes for values no client sends;
- a per-tenant insertion ordinal, its trigger, counter and unique index, to order ties MongoDB never orders;
- one uncompressed row per device-status document forever, because PostgreSQL never compresses rows under
  about 2 KB.

A lean design that keeps every document lossless, keeps PostgreSQL and keeps row-level security measures
**3.3× smaller for entries, 3.5× for treatments** and, with device status sealed per tenant-day after a short hot
window, about **0.25 MB per tenant-day against 1.57 today**: at or below single-site MongoDB with snappy
(0.38) and close to zstd (0.24). Insert throughput rose about 15× in the same scratch run, and window reads stayed
within noise (section 3).

**What stays as it is:** PostgreSQL, shared tables with row-level security ([d3](../../30-design/tenancy/multitenancy-decisions.md#d3)),
one primary ([one-large-postgresql-primary](../../30-design/tenancy/multitenancy-decisions.md#one-large-postgresql-primary)), the
writer-driven design, and single-site MongoDB ([d4](../../30-design/tenancy/multitenancy-decisions.md#d4)).

## 2. Where today's bytes go (measured)

Scratch rebuild of the serving catalogues at core `ea2ea0a52` (the 5k candidate head), 100 synthetic tenants ×
14 days loaded in arrival order, the same 1.19 M documents as lane S. Bytes per row after `VACUUM (ANALYZE)`.

| collection | heap | toast | indexes | **total** | MB per tenant-day |
|---|---:|---:|---:|---:|---:|
| entries | 631 | 0 | 642 | **1,273** | 0.367 |
| treatments | 709 | 0 | 897 | **1,606** | 0.292 |
| devicestatus | 1,346 | 320 | 729 | **2,396** | 0.916 |
| **all** | | | | | **1.575** |

Single-site MongoDB 8 on the same documents grows by 0.38 MB per tenant-day with snappy and 0.24 with zstd
(measured, [layout proposal §1](storage-layout-proposal-2026-11-23.md#1-summary)). Earlier figures of 1,788 and
1,824 B per row predate the trigger and index removals in
[storage-machinery-removal](../../30-design/tenancy/multitenancy-decisions.md#storage-machinery-removal).

- **Indexes are half the bytes** of entries and treatments (50 % and 56 %).
- **Duplicated generated columns** add 69–111 B per row, plus about 25 B for `id_kind`, the ordinal and `received_ms`.
- **The uuid tenant key** costs 60–75 B per row over a 4-byte integer, almost all of it in indexes.
- **Row-level security costs nothing in bytes** (identical sizes on and off) and nothing measurable in read time
  (p50 0.72–0.90 ms either way; the plan pushes the policy into the index condition). The
  [boundary comparison](storage-boundary-alternatives-2026-11-24.md#what-the-measurements-establish) found the same.
- **Device status is 58 % of the total** and is stored uncompressed: its 1–2 KB rows sit under PostgreSQL's
  compression threshold.

## 3. The lean layout, measured

Variant B: tenant `int4`; `_id` as 12 bytes; typed columns for the fields clients query; an `extras` jsonb holding
only the fields that have no column (NULL when empty); four indexes per collection: `(tenant, _id)` primary key,
`(tenant, clinical time)`, `(tenant, srv_modified)`, partial unique `(tenant, identifier)`. Before insertion, the
loader rebuilt each in-memory row using the original ID and compared it with the source document. It found
0 mismatches over 1.19 M rows. Dropping one flag produced 2,016 of 2,016 mismatches. Section 8's HTTP
differential covers reconstruction from persisted values, including the stored ID and dictionary.

| collection | layout | heap | indexes | **total B/row** | MB per tenant-day |
|---|---|---:|---:|---:|---:|
| entries | B, int4 tenant | 216 | 165 | **381** | 0.110 |
| entries | C, uuid tenant | 221 | 231 | **453** | 0.131 |
| treatments | B | 263 | 195 | **459** | 0.083 |
| devicestatus | typed decomposition (D2) | 1,634 | 164 | **1,798** | 0.688 |
| devicestatus | one zstd-3 blob per tenant-day | | | **118** (+~8 % table) | 0.045 |
| devicestatus | TimescaleDB compressed chunk | | | **228** | 0.087 |
| devicestatus | Parquet, zstd | | | **126** | 0.048 |
| entries / treatments | one zstd-3 blob per tenant-day | | | **36 / 61** | 0.010 / 0.011 |

**Speed, rough** (the host was shared with a live capacity run at load average ~19):
- Inserts per second, current vs lean: entries 1,351 vs 20,346; treatments 2,392 vs 18,859; device status 1,606
  vs 5,223. The current layout pays the ordinal trigger, generated columns and 12–15 index updates per row.
- 48-hour single-tenant window, server execution p50: entries 1.17 vs 1.03 ms; treatments 0.98 vs 0.68 ms.
  End to end through node-pg: entries 5.07 vs 5.38 ms; treatments 3.82 vs 4.32 ms. **Rebuilding documents from
  lean rows was not timed.** It was the cost that sank the first typed attempt (465 ms, later 22 ms, for 576
  entries; [layout proposal §10](storage-layout-proposal-2026-11-23.md#10-typed-entries-and-treatments-on-candidate-2)).

**Why the earlier typed attempt saved only 24.7 % and this one 70 %.** Stage 1 kept every index, the uuid key
and the ordinal; indexes were 72 % of its result. The saving comes from the index set and key, not from typing
alone.

**Device status cannot be fixed by row layout.** Decomposing it into typed columns saved 25 %, all from indexes:
the leftover jsonb (openaps `iob`, `reason`, pump and uploader metadata) is still 1.1–1.3 KB and still
uncompressed. Decomposed reads were also slower (40.8 vs 26.5 ms end to end). Only compression across documents
gives the 10–30× gains, which is what MongoDB's block compression does.

**The existing day-seal (migration 0103) makes things worse before it makes them better.** It updates every row in
place: after ordinary vacuum device status grew to 2,864 B per row; only `VACUUM FULL`, which locks the table,
brings it to 1,050. A seal that writes a new blob row and drops the hot partition avoids both.

## 4. Proposed design

### 4.1 Entries and treatments: typed core, lossless extras

- **Typed columns** for the fields the client survey found in filters and sorts: `date`, `created_at` as
  milliseconds, `srvModified`, `srvCreated`, `type`, `eventType`, `identifier`, `_id`, plus the hot scalars
  (`sgv`, `direction`, `insulin`, `carbs`, `duration`, `rate`, `absolute`, `enteredBy`, `device`), with repeated strings in a
  small per-deployment dictionary.
- **`extras` jsonb** holds every other field, so every document round-trips. Filters on fields that are not
  columns (Trio's `id`, xDrip+'s `uuid`, `notes`, `boluscalc.foods._id`) evaluate on `extras`: correct, unindexed,
  slower, as unindexed filters are today.
- **Strict time fields** ([strict-clinical-dates](../../30-design/tenancy/multitenancy-decisions.md#strict-clinical-dates), decided)
  allow canonical `dateString` and `sysTime` values to be rebuilt from `date` while retaining field presence.
  Preserve other accepted text exactly, including offsets and fractional precision. Use the numeric date index
  for a text range only when the bound and the selected rows have equivalent lexical and numeric ordering.
  Compare exceptions against their original text.
- **Indexes from client evidence, not from MongoDB's list.** Four per collection, plus `(tenant, eventType,
  created_ms)` on treatments for the server's 372-day Profile Switch and 62-day latest-of-type loads and
  LoopFollow's age lookups (read-derived; its bytes are not measured, estimated at ~40 B per row). Add another
  only with a query plan and `idx_scan` from a capacity run.
- **Rebuild documents in Node** from the columns plus `extras`, not in SQL. This is the main performance gate.

### 4.2 Tenant key

Each installation maps the registry’s tenant UUID to a 4-byte integer in one shared storage-key namespace.
Deployment bootstrap and standalone migrations must explicitly name that namespace for lean entries and treatments.
Each clinical domain retains its own table namespace.
Saves 60–75 B per row (−16 % on lean rows). Row-level security is unchanged. Export and restore carry the uuid and
remap to the target installation's integer.

### 4.3 Device status: hot rows, then one compressed blob per tenant-day

- **Hot:** today's jsonb row per document for the last 72 hours (the evaluator reads ~60 hours), in daily
  partitions.
- **Sealed:** once a day has passed the hot window, a job writes one zstd blob per tenant-day into a sealed table
  `(tenant, day, body, ids, max_srv_modified, count)`, verifies it, then **drops the day's hot partition**. No
  update in place, no bloat, no `VACUUM FULL`. Sealed rows carry the tenant column, so row-level security covers
  them unchanged; this is why TimescaleDB, whose compressed chunks do not support it, is not needed.
- **Edits and deletes to a sealed day rewrite that one blob** (~45 KB). That keeps every client working, including
  AndroidAPS, which edits without an age limit (read-derived), so no edit window is required for this.
- **v3 history** finds changed sealed days through an index on `(tenant, max_srv_modified)`, one entry per
  tenant-day, not per document.
- **Identity:** a hub ObjectId carries its creation second, which names the day; a client `identifier` is found in
  the blob's `ids` column. No per-document identity table (stage 2's cost 172 B per document, more than the blob).
  Late arrivals for a sealed day land in the hot table and are folded in at the next seal.
- **Replaces** the parked [hour chunks](../../30-design/tenancy/multitenancy-decisions.md#devicestatus-hour-chunks), whose rewrite of the
  *open* hour regressed the evaluator and the write lock, and the 0103 in-place seal.

### 4.4 Old entries and treatments (later, when multi-year history dominates)

The same seal applies to entries and treatments past 90 days (36 and 61 B per document, measured). Reports
read up to 186 days and AndroidAPS loads 100 days (read-derived), so 90 days of lean rows serve every routine
read at today's latency. This is the [tiering proposal's](storage-tiering-proposal-2026-11-24.md) cold tier,
simplified: blob-per-tenant-day in PostgreSQL, rewrite on edit, no edit window.

### 4.5 Projected database size (read-derived)

From section 3's measured rates: lean entries and treatments, an eventType index estimate, device status hot for
3 days at today's rate and sealed thereafter at 0.049 MB per tenant-day. Data and indexes only, before WAL,
free space and backups. Synthetic looping documents repeat more than real ones, so the compressed figures are a
best case until the real-shaped corpus runs ([layout gate 2](storage-layout-proposal-2026-11-23.md#6-gates-before-adoption-per-stage)).

| tenants × days | today | **proposed** | MongoDB snappy | MongoDB zstd |
|---|---:|---:|---:|---:|
| 10,000 × 30 | 472 GB | **101 GB** | 114 GB | 72 GB |
| 10,000 × 90 | 1,417 GB | **250 GB** | 342 GB | 216 GB |
| 10,000 × 365 | 5,747 GB | **933 GB** | 1,387 GB | 876 GB |
| 1,600 × 3 years | 2,759 GB | **440 GB** | 666 GB | 420 GB |

Sealing entries and treatments past 90 days (4.4) would bring the three-year case to roughly 160 GB.

## 5. Ordering: what was decided and what is left

Read ties break on the [tagged document ID](../../30-design/tenancy/multitenancy-decisions.md#id-tie-break). For a treatment write,
preserve the [measured single-site resend winner](../../30-design/tenancy/multitenancy-decisions.md#resend-duplicate-winner) when
retiring the insertion ordinal. Distinct live treatments can share a fallback key. The counter row also orders
device-status sealing against edits. Section 5.1 covers that lock and the replacement's storage cost.

### 5.1 Ordinal removal: what the lane replaces

Read from core `ea2ea0a52` (the frozen 5k candidate) unless marked. The ordinal is more than a sort key. The
lane owns `(id_kind, _id)` ordering, the resend winner, removal of the ordinal and its restore floor, and the
joined core candidate for these changes. The v3 write clock stays in force ([write-clock-kept-until-measured](../../30-design/tenancy/multitenancy-decisions.md#write-clock-kept-until-measured)).

| What uses the ordinal today | Where | What the lane does |
|---|---|---|
| Allocation: a BEFORE trigger upserts `tenant_insertion_ordinal` on every insert and holds that row to COMMIT | `lib/tenant-lifecycle/tenant-insertion-sql.js:36-67`; unique index `<domain>_tenant_ordinal_unique` on `(tenant_id, insertion_ordinal)` (`:43`) | Remove the column, the trigger, the counter upsert and the unique indexes |
| **Seal/edit ordering.** The sealer takes `FOR UPDATE` on the tenant's counter row. A device-status edit or delete first takes `FOR KEY SHARE` on the same row, in a separate statement, so a waiting READ COMMITTED write reads the newly published day block in its next statement | `lib/storage/devicestatus-sealing.js:86-88`; `lib/storage/postgres-entries-write.js:146-152` | Keep a per-tenant lock row with the same two lock modes and drop only its counter. Do not substitute an advisory lock or a weaker mode unless the race test below passes with it. Under the [integer tenant key](#42-tenant-key), the tenant's row in the tenant map can be that row |
| **Lock order.** The write clock row is taken first, then the ordinal row, on every path. That order is the no-deadlock argument | `lib/storage/late-stamp.js:28-31` | Keep the order: write clock first, then the per-tenant lock row |
| Sealed block members are keyed by ordinal: block body `->` `insertion_ordinal::text`, and the device-status view triggers update and delete by ordinal. The unsealed index is `(tenant_id, event_ms, insertion_ordinal)` | `lib/storage/devicestatus-sealing.js:30,34,47-51,65,99` | Key members by `(id_kind, _id)`. No data migration: under [prerelease-schema-in-place](../../30-design/tenancy/multitenancy-decisions.md#prerelease-schema-in-place) the catalogue changes in place and fixtures are rebuilt |
| Read ties and first-match writes | `lib/storage/postgres-entries-read.js`, `lib/storage/treatment-key-order.js`, `lib/storage/postgres-collection-intent.js` | Ordinary SQL and in-process reads break ties by tagged ID. For v1 and socket treatment writes matching a fallback key, select the greatest identifier, then the latest date, then the earliest insertion. Keep relative insertion order for v1 entries and socket profile and device-status first matches, including sealed members. Logical restore preserves this relative order. |
| Durable replay carries the ordinal into the evaluator's view reads | `lib/storage/postgres-durable-replay.js:81-110` | Carry `(id_kind, _id)` |
| Restore floor and grants: restores insert explicit ordinals and raise the counter. Readiness checks the counter, the column privilege and the unique order | `lib/tenant-lifecycle/insertion-inventory.js:52-61`; `lib/tenant-lifecycle/recommission-grants.js:32`; `lib/storage/postgres-insertion-readiness.js` | Remove them. Restore keeps the original `_id` |
| Harness and gates outside core | `tools/mt-bench/m7-joined/{history_loader,history_parity}.py`, `tools/tenancy/evaluator-partition/run.cjs`, `tools/queue/gates/m6-ops-recorded.js` and `_m6-ops-recorded/` | Update in the same join. A changed migration tree changes the fixture key, so the next capacity fixture is rebuilt on it |

**Order across id kinds (must be fixed before code).** The decision says "`(id_kind, _id)`" but does not say which
kind sorts first, and the two layouts disagree:

- Today `id_kind` is the text `'objectid'` or `'string'` (`lib/storage/postgres-identity.js:18-23`). Under `COLLATE "C"`,
  ObjectIds sort before strings.
- The lean scratch layout (`artifacts/lean-layout-bytes-20261125/scripts/lean-schema.sql`) has no `id_kind`. It
  stores `_id` as `bytea`: 12 bytes for an ObjectId, `0x01` followed by UTF-8 for anything else. A current ObjectId
  starts with its timestamp byte (`0x69` in 2026), so strings sort before ObjectIds.
- MongoDB's comparison order puts strings before ObjectIds, so the lean order matches single-site MongoDB.

Decided ([tie-order-strings-first](../../30-design/tenancy/multitenancy-decisions.md#tie-order-strings-first)): strings before ObjectIds, the
same in SQL, in process and in both layouts. Within a kind, ObjectId hex under `COLLATE "C"` and the raw 12 bytes
order identically, and so do UTF-8 strings. The lean encoding as written is not one-to-one (read-derived): an
ObjectId whose first byte is `0x01` (a 1970–71 timestamp) and an 11-byte string `_id` have the same 12-byte
encoding and would collide on the primary key. Prefix both kinds with a tag byte before the layout is adopted.

**Tests.** About 20 core test files reference the ordinal (`grep -l insertion_ordinal tests`). Classify each one
against the requirement it protects. Do not port the counter's own tests.

- **Equal-time rows** across SQL and in-process reads, v1, v3 search and history, the follower window and replay.
  For client-supplied ids and for ids minted by two processes in the same second, assert the documented
  `(id_kind, _id)` order, not arrival order. The decision accepts that difference.
- **Treatment resend winner** with live and restored duplicates (`tests/treatment-key-official-parity.integration.test.js`).
  Exercise each insert order with independently assigned IDs. For equal identifier and date fields, the reply
  names the earlier insertion, the write changes that row, and the sibling keeps its contents.
- **Replay and restore** of a tenant with tied rows reproduce the same order and the same documents.
- **Concurrent seal and edit**: `tests/devicestatus-sealing.integration.test.js:107` ("keeps fields when a
  correction waits for publication of its day") observes the edit blocked on the shared row, then checks that the
  correction survives. This test must fail at least once against the replacement: drop the edit's
  `FOR KEY SHARE`, see the correction lost or the wait absent, then restore it. The record says an earlier
  implementation lost a racing correction. The KEY SHARE step arrived in the same commit as sealing (`1009d5ed6`),
  so git does not show that loss. Treat it as unverified.

**Owed before adoption** ([resend-duplicate-winner](../../30-design/tenancy/multitenancy-decisions.md#resend-duplicate-winner)):
a count of duplicate groups in real imported sites, run on retained data with only aggregates in this repository,
and the byte size of the treatment key index.

**Integration boundary.** [strict-clinical-dates](../../30-design/tenancy/multitenancy-decisions.md#strict-clinical-dates) and the section 4
layout decisions change the same entries, treatments and device-status tables. One lane owns the multitenant
storage candidate and lands them as increments: ordering first, then the lean layout with the strict-date columns,
then the tenant-day seal. Under [prerelease-schema-in-place](../../30-design/tenancy/multitenancy-decisions.md#prerelease-schema-in-place)
each increment edits or squashes the catalogue, with no data migration. A fixture is regenerated by the bulk
builder ([fresh-fixture-per-campaign](../../30-design/tenancy/multitenancy-decisions.md#fresh-fixture-per-campaign)). Under the
tenant-day seal, the hot day partition is dropped only after every tenant's blob for that day is verified. An edit
that arrives between blob publication and the drop must go to the blob, so the race test carries over unchanged.
None of this enters the 5k candidate (`ea2ea0a52`), its fixture or its migration tree. Plan: local
`../../30-design/tenancy/BRIEF-storage-delivery-20261125.md`.

**Decided 2026-11-25: keep the write clock for v3 history's "never skip a late commit"** ([write-clock-kept-until-measured](../../30-design/tenancy/multitenancy-decisions.md#write-clock-kept-until-measured)); the comparison is kept for when a capacity run reopens it. An agent first wrote this invariant on 2026-11-06 and it was
ratified three times, but single-site MongoDB does not provide it: it stamps `srvModified` before an
asynchronous write, so two in-flight writes can commit out of order (read-derived, `lib/server/srv-dates.js`).
The defect that started it was two writes sharing a stamp, not a late commit.

| option | mechanism | cost |
|---|---|---|
| (a) keep the per-tenant write clock | row lock to COMMIT on every write | 28.5 % of SQL time at 180 req/s before shrinking (measured by earlier lanes). Measured hold was 65–88 ms per 288-document batch. |
| (b) settle ceiling with a commit-age guard | history serves changes through a settled timestamp | clients see changes L seconds later. The held-writer and empty-page counterexamples from 2026-11-18 apply. |

See [the current recommendation](#71-v3-history-recommendation) for the proposed condition for revisiting the clock.

## 6. Evidence the design rests on (read-derived unless marked)

- **What clients filter on** (client survey, citing `docs/60-research/tenancy/v1-operator-census-2026-09-14.md`
  and client sources): `date`, `dateString`, `created_at`, `startDate`, `srvModified`, `type`, `eventType`,
  `identifier`, `_id`. 105 of 157 v1 `find` uses are time ranges. Only AndroidAPS and nightguard use v3 search.
- **History depth:** AndroidAPS first load 100 days then `srvModified` history; Nightscout's own data loader 2–2.5
  days, with 372 days for Profile Switch; reports ≤186 days; xdripswift's optional import up to 365 days.
- **Odd-typed values:** no surveyed client sends an array or non-ISO `date`, `sysTime`, `dateString` or
  `identifier`; the requirement came from mingo/MongoDB parity and synthetic tests. The 11-site, 1.97 M-document
  export has numeric `entries.date` and string `treatments.created_at` throughout.
- **Who edits old records:** admin cleanup tools (range deletes), the reports editor (≤186 days), AndroidAPS (no age
  bound found), oref0 dedupe (any age). Most others edit only the last 7 days.
- **Scratch measurements** (measured): `artifacts/lean-layout-bytes-20261125/`, PostgreSQL 16.15 and
  TimescaleDB 2.17.2 on PostgreSQL 16.6, `../../30-design/tenancy/out/summary.md` for every figure.

## 7. Decisions

Decided 2026-11-25 (maintainer; all not started):
[storage-index-set-from-use-cases](../../30-design/tenancy/multitenancy-decisions.md#storage-index-set-from-use-cases),
[typed-core-extras](../../30-design/tenancy/multitenancy-decisions.md#typed-core-extras),
[integer-tenant-key](../../30-design/tenancy/multitenancy-decisions.md#integer-tenant-key),
[devicestatus-tenant-day-seal](../../30-design/tenancy/multitenancy-decisions.md#devicestatus-tenant-day-seal) and
[strict-scalar-fields](../../30-design/tenancy/multitenancy-decisions.md#strict-scalar-fields), in addition to the ordering and strict-date
rows of section 5, and
[tie-order-strings-first](../../30-design/tenancy/multitenancy-decisions.md#tie-order-strings-first) and
[fresh-fixture-per-campaign](../../30-design/tenancy/multitenancy-decisions.md#fresh-fixture-per-campaign); [prerelease-schema-in-place](../../30-design/tenancy/multitenancy-decisions.md#prerelease-schema-in-place)
was reaffirmed for squashing.

**Decided after this brief's first draft:** [write-clock-kept-until-measured](../../30-design/tenancy/multitenancy-decisions.md#write-clock-kept-until-measured) (7.1) and [numeric-strings-converted](../../30-design/tenancy/multitenancy-decisions.md#numeric-strings-converted), from the findings below.

1. **v3 history mechanism**: keep the write clock (7.1).
2. **A numeric string in a numeric field** (for example `"insulin": "1.5"`): converted. Read-derived
   findings, 2026-11-25:
   - **Nightscout's own careportal is the main sender.** It posts form values as strings
     (`lib/client/careportal.js:299-326` on `official/dev` `79144cbd0`), drops empty ones
     (`lib/client-core/careportal/normalize-treatment.js`), and converts only `preBolus`, `absolute` and mmol targets.
     The server stores the strings unchanged.
   - **v1 already returns numbers for two fields.** `GET /api/v1/treatments` applies `Number()` to `carbs` and
     `insulin` on every read (`lib/api/treatments/index.js:47-48`). `glucose`, `protein`, `fat`, `percent`,
     `duration` and mg/dL targets stay strings, and v3 returns every original string.
   - **Strict readers need numbers.** NightscoutKit and LoopFollow read these fields with `as? Double` or
     `as? Int`, which does not accept a string. NightscoutKit's `BGCheckNightscoutTreatment.swift:26` drops a
     careportal BG check with a string `glucose`. LoopFollow's `StatsDataFetcher.swift:214,311` skips string
     `insulin` and `carbs` from v3. AndroidAPS, xDrip+ and nightscout-reporter parse either form. No surveyed
     client reads these fields only as strings.
   - **Proposal.** Convert at write, in both modes, a trimmed string that is a plain finite decimal
     (`-?digits[.digits]`) in a field defined as a number. Refuse any other string in such a field (a comma,
     units, `NaN`). Rounding is not applied, though trailing zeros are not kept (`"1.50"` becomes `1.5`). Keep
     v1's existing read-time `Number()` as it is.

### 7.1 v3 history: recommendation

**Revised 2026-11-25: keep the [write clock](../../30-design/tenancy/multitenancy-decisions.md#multitenant-requires-write-clock) and close
the question.** The mechanism has been rewritten or re-argued five times since 2026-11-06 (proof plan, arms,
arm (a) adopted, late stamping, the bounded hold). It is built and qualified, and its hold is already bounded
([per-tenant-lock-bounded-hold](../../30-design/tenancy/multitenancy-decisions.md#per-tenant-lock-bounded-hold)). The decided
[id-tie-break](../../30-design/tenancy/multitenancy-decisions.md#id-tie-break) removes the per-insert counter lock; the per-tenant row
that orders sealing against edits stays, taken after the clock (5.1).

- **Reopen only on a measurement:** a capacity run on the joined candidate where waiting on the clock row is a
  leading cost of the write path. A settle ceiling with a commit-age guard (history serves `srvModified <= now −
  L`; a transaction older than L/2 is rolled back at commit) is the prepared alternative. AndroidAPS takes its
  cursor from the history `ETag` (`LoadTreatmentsRunner.kt:55-58`), so it would be compatible.
- **BF-248 is tracked separately.** A page can omit siblings that share a modification stamp. Read-derived:
  withholding the trailing group can return an empty page when the entire page shares one stamp. The existing
  `BFQ-248` gate checks complete delivery, cursor progress, termination and the requested page limit.
  [Backfix register](../../30-design/remedial/nightscout-backfix-register.md) · [Queue](../../../queue/work-queue.yaml)

## 8. Gates before adoption

On one branch, joined once ([predictable-fixes-then-test](../../30-design/tenancy/multitenancy-decisions.md#predictable-fixes-then-test)):

- **Contract differential** against `official/dev` on the HTTP corpus and a round-trip over unknown and nested
  fields; red when a field is lost or retyped.
- **Evaluator window, v1 and v3 reads, resend and batch-write lock hold** at 1k tenants, p50 and p95 against the
  current layout, including document rebuild time.
- **Seal job:** an interrupted seal leaves every document readable exactly once; an edit to a sealed day, a
  late arrival and a v3 history page across the hot/sealed boundary return the same documents as the hot layout.
- **Restore and export** round-trip a tenant equal at the API, including the integer key remap.
- **Real-shaped corpus** bytes per uploader, replacing the synthetic rates in 4.5.

## 9. Status and plan adjustments (2026-11-26)

**Where the implementation stands (read from the lane handoffs; local `../../30-design/tenancy/HANDOFF-storage-lean-20261125.md`).**
Increment 1 (read ties on tagged `_id`, first-match writes, restore) and increment 2 (typed rows, `extras`,
integer tenant keys, the decided index set, nested-filter parity) are frozen at core `22642341a` on
`codex/storage-lean-20261125`; the joined full suite, browsers and prcheck are running or pending. Strict writes are
joined from `fa22f35c7`. The device-status tenant-day seal (4.3) has not started.

**Adjustments to the plan.**

1. **Measure bytes on the freeze before quoting a saving.** The candidate keeps columns the scratch layout did not:
   `resend_order` (first-match writes keep earliest insertion), `received_ms`, `flags`, `created_at_text` and
   `key_exempt`, plus a per-tenant label dictionary. The byte measurement on the freeze reuses section 3's documents.
2. **Device status is the next increment.** It is 58 % of today's bytes. Without it the total falls from about 1.57
   to about 1.1 MB per tenant-day (read-derived from section 3's rates), not to 0.25. A socket device-status
   first-match write that can reach a sealed day carries `resend_order` into the sealed row, or a test shows sealed
   days are never a first-match target.
3. **Canonical date text removes the text-date machinery.** Under [canonical-date-text](../../30-design/tenancy/multitenancy-decisions.md#canonical-date-text)
   every stored `dateString`, `sysTime` and `created_at` is canonical UTC, so `created_at_text`, the text flags and
   the exception-aware time index go; the sub-second `dateString` difference is a small integer.
4. **Keep the label dictionary only if it pays.** `type` and `direction` are 3–5-byte strings; the dictionary adds a
   join per label per row in the public views and a concurrency case. Keep it where the freeze measurement shows a
   saving of about 10 B per row or more (likely `device`, `enteredBy`), store the rest as text.
5. **Rebuild documents where it is cheapest, decided by the p95 comparison.** The public views rebuild the document
   in SQL; some readers already select the typed columns. [typed-core-extras](../../30-design/tenancy/multitenancy-decisions.md#typed-core-extras)
   asked for Node rebuild; the matched 1k comparison decides per path.
6. **Matched 1k p95 in Kubernetes**, both candidates seeded identically through the API (the fixture builder cannot
   load the lean layout yet), arms in successive slots on the prepaid workers after the fixture lane releases them.
   It is prepared offline in `artifacts/p95-1k-matched-20261126/` (local).
7. **Fixture builder for the lean layout and the 45-minute target.** The builder fills the tenant key map and label
   dictionary as the trusted role. For the disposable build database, run `wal_level=minimal` and create each table
   in the same transaction as its `COPY` (with `FREEZE`), so PostgreSQL writes no WAL for the load and needs no
   freeze vacuum; try more than four streams. At 1k the evaluator catch-up, not `COPY`, was still running after
   20 minutes; profile it before the paid run.
8. **Empty strings.** [empty-number-absent](../../30-design/tenancy/multitenancy-decisions.md#empty-number-absent) closes the socket
   conflict lane A reported.

### 9.1 Measured on the freeze (2026-11-26)

**Measured** on core `22642341a` (catalogues unchanged at `5eefc00a4`), installed with the product CLI and written
through the product's lean writer and codec, same 100-tenant × 14-day documents as section 3, after
`VACUUM (ANALYZE)`. Evidence `artifacts/lean-freeze-bytes-20261126/` (local).

| | bytes per row | MB per tenant-day | current layout | scratch variant B |
|---|---:|---:|---:|---:|
| entries | 386 | 0.111 | 1,273 | 381 |
| treatments | 554 | 0.101 | 1,606 | 459 |

- **The saving holds:** 3.3× for entries and 2.9× for treatments. Treatments carry 94 B more than the scratch layout:
  the event-time index (36 B), the identifier index (31 B), `key_exempt` alignment (8 B) and `flags` (6 B).
  `resend_order` and `received_ms` cost 14–23 B together.
- **The label dictionary pays** (corrects item 4 above): plain text labels would cost 35–45 B per row more, and the
  dictionary itself is 0.45 B per row. Keep it.
- **Canonical date text saves no bytes** (corrects item 3): the text column was NULL for every row, and NULL columns
  are free. Its gain is the code and the exception-aware index logic it retires.
- **The SQL-side document rebuild is the performance risk.** Warm 48-hour single-tenant window, 100 tenants, under
  RLS, p50/p95 end to end:

  | read | entries | treatments |
  |---|---|---|
  | public view, filtered on its computed `event_ms` | 33.0 / 38.7 ms | **315 / 533 ms** |
  | public view, filtered on the typed time column | 33.4 / 43.8 ms | 26.5 / 49.0 ms |
  | typed columns, document rebuilt in Node | 7.4 / 9.0 ms | 7.1 / 13.1 ms |

  A filter on the view's `event_ms` reads the rebuilt document and cannot use the time index. Read-derived: the
  follower window (`lib/storage/postgres-follower-window.js:81-109`) and the treatment time filter
  (`lib/storage/postgres-filter.js:345`) use `event_ms`. Route lean reads to the typed columns with Node rebuild, as
  [typed-core-extras](../../30-design/tenancy/multitenancy-decisions.md#typed-core-extras) decided; the matched 1k comparison confirms it on
  the product paths.
