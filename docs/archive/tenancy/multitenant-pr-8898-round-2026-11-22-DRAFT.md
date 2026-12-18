# DRAFT: #8898 description update, evaluator round of 2026-11-22

*Contributor-facing draft of an addition to the #8898 pull request description (the draft multitenant PR).
It stays a draft until a maintainer sends it. Written 2026-11-22 against round core
`claude/round-8898-core-20261122` at `2dee799c8` (44 commits, 34 of them non-merge, and 68 files above
`458539d99`, read from `git rev-list --count` and `git diff --shortstat`). Every figure is labelled measured,
reproduced or read-derived as its source labels it. The text below the rule is the proposed PR text.*

---

## Round of 2026-11-22: re-send parity, evaluator cost per cycle, scheduler fairness, write-clock hold

**Status.** Everything here is **fixed on a branch** and joined to the local round line at `2dee799c8`.
Nothing is pushed to this PR yet, nothing is merged, nothing is released. All of it is multitenant
(PostgreSQL) code except the dataloader merge (BF-246), which is shared with single tenant and changes no
output. Full record: [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/execution-log.md), the three updates of 2026-11-22 ("#8898 evaluator round",
"INC-H confirmed under load", "#8898 round close").

### What changed, by capability

| capability | change | evidence | status |
|---|---|---|---|
| **Re-send parity with `official/dev`** (`24588d3a2` treatments, `c84ed3bf2` entries, no switch) | Three v1 outcomes now match `official/dev`. (E1) A treatments or entries re-send whose key reaches two live rows replaces or updates the earliest stored row (lowest `insertion_ordinal`) instead of answering 500. (E2) A re-send reaching a soft-deleted record no longer answers 500; the deleted probe reads in insertion order. A `$ne` clause in an upsert filter adds nothing to the inserted document. Device status and profile already matched. | **Measured by differential** against `official/dev` `79144cbd0` on MongoDB 8.0.34, candidate on PostgreSQL 16.15: the treatments differential fails 9 of 13 scenarios on base, the entries/device-status/profile one 4 of 6; both pass on the fix. | fixed, joined |
| **`WRITE_*` settings** | The multitenant api runs every `WRITE_*` setting at its 16.0.0 default; no operator-wide or per-tenant wiring. Decision [multitenant-write-settings-at-defaults](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenancy-decisions.md#multitenant-write-settings-at-defaults). | **Measured** by the same differential: under `WRITE_DELETED_RESEND=revive`, `official/dev` revives a deleted re-send and the candidate leaves it deleted. That difference is recorded, not closed. | decided |
| **Treatment key index** (INC-U/U2: `dfde9869e`, `3e40077df`; switch `NS_TREATMENT_KEY_UPSERT`) | Partial unique indexes over the v1 treatment fallback key move the duplicate check out of the write clock for re-sent batches. A row whose key collides is marked `key_exempt` and left out of the indexes, so nothing is refused or merged that `official/dev` would store. No migration: the operator tool `tools/treatment-key-index.js ensure` builds the column and indexes, `drop` removes them. | **Measured**: outcome differential against `official/dev` green, controls red (500 where `official/dev` answers 200 with the marker predicate removed). Documents byte-identical before marking, after marking and after `drop`. Clock hold for a 288-batch with re-sends, local: 77–206 ms on, 677–984 ms off. | fixed, joined, off by default |
| **Dataloader merge** (BF-246, `76e2ec0df`, no switch) | `mergeProcessSort` was quadratic in the window's records; it is now linear where every id is a string. In released single-tenant code since 14.0.2. | **Measured**: 14–20% of evaluator busy time (one profile per arm); one load's merges take 118–123 ms at 2,000 treatments. Output hashes equal before and after. | fixed, joined; also on `claude/bf-246-dataloader-merge-linear` for 16.0.0 (`BFQ-246`) |
| **Scheduler fairness** (`lib/pgstream/activity-scheduler.js`, `e0006951f`, no switch) | Three faults combined under saturation: a set-aside tenant waited for the whole dispatch pass instead of one retry interval; a failed run was re-queued behind newer writes; recovery marked a tenant whose cycle was in flight. A tenant could go unevaluated until the backlog cleared. The defect exists only on this line and was never in a release. | **Reproduced** locally: control `tests/pgstream-scheduler-stall.test.js` 4 red on base, 4 green. **Measured** on Kubernetes (K=1, 2,000 tenants, two runs per arm): largest window lag 134–157 s, against 934–1,786 s before the fix. That the earlier cluster stalls had this cause is **read-derived**. | fixed, joined |
| **Sweep re-arm** (same file, `368f932b7`, no switch) | The periodic pending sweep armed its next run only after the running dispatch pass ended; a saturated pass does not end. It now re-arms once the pending rows are read. | **Reproduced** locally with an injected clock: a write with no hint waited 63.8 s behind a 60 s pass; two controls red on `6b16d603a`. It is in the T2 image; no paired run isolates its effect under load. | fixed, joined |
| **Short write clock** (`lib/storage/late-stamp.js`, `02739a65f`, switch `NS_CLOCK_LATE_STAMP`) | v1 and in-process creates of treatments and device statuses do their lookups first, take the tenant write clock last, and reserve stamps, validate and insert the batch in a fixed number of statements. Decision [per-tenant-lock-bounded-hold](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenancy-decisions.md#per-tenant-lock-bounded-hold). | **Measured** locally (PostgreSQL 16.15), clock hold off → on: 288 documents 995–1,034 → 65–88 ms; 1,000 documents 4,417–4,571 → 255–267 ms; 4 statements held at any batch size. 8 concurrent 288-batches to one tenant: `STORAGE_TIMEOUT` 6–7 of 8 → 1–2 of 8. The no-missed-write and duplicate-identity controls each went red, then green. No cluster figure. | fixed, joined, off by default |
| **Refusal counter** (`7cecd4315`, on with `NS_METRICS`) | `nightscout_storage_refusals_total{role, code, route_class, phase}` counts each storage 503 answer. `phase=clock` separates write-clock waits from other timeouts. Label sets are closed; no path or tenant id appears. | Red then green per code and per phase. Used to split the 10,000-tenant refusals below. | fixed, joined |
| **Statement reductions** | Evaluator fence statements in fewer round trips (`NS_EVAL_FEWER_ROUNDTRIPS`); one select per consumer pass (`NS_CONSUMER_ONE_SELECT`); lower-bound reads on a window column use an index range (`77939c37f`, no switch). | **Measured** locally: round trips per write 18 → 11 (evaluator pool) and 9 → 3 (lifetime pool). **Reproduced** locally: a 90-day tenant's `count=1` device-status read about 290 → 16 ms, 503 on base → 200. **Measured** on Kubernetes: statements per completion 37.5–37.7 with the round's switches on against 60.5–62.0 off (K=2, T2). | fixed, joined |
| **Digest prepass** (`76e2ec0df`, switch `NS_EVAL_CANONICAL_PREPASS`) | The completion digest sorts keys only where they are out of order. | **Measured** locally: digest per cycle 6.3 → 3.8–4.0 ms; output hash equal. No cluster figure. | fixed, joined, off by default |
| **K above 8** | Slice ownership tests at K = 9, 16, 20 and 32 (`69ed220f4`). Decision [evaluator-k-bound](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenancy-decisions.md#evaluator-k-bound). | **Measured** offline: ownership complete and disjoint at each K, with red controls. | fixed, joined |

Also joined: two instruments, `nightscout_notification_delivery_lag_seconds` and
`nightscout_alarm_time_lag_seconds`, and a database clock-offset gauge.

### Suite

**Measured at `2dee799c8`:** unit 4,608; integration 3,859; harness 103; opt-in multitenant corpus 1,147;
0 failing in every tier. The failures that predated the round were all test defects (grants written by hand,
the retired HS256 signing, `-0`, a timeout race, a corpus connection leak) and are fixed on the line.
`official/dev` `79144cbd0` is an ancestor of the line, so there is nothing to merge. `prcheck` answered `OK`
at the earlier head `de18633b5` (measured) and has not been re-run at `2dee799c8`.

### Switches and defaults

Every remaining switch is off (unset) by default, and with it unset the behaviour is the base behaviour.

| switch | role | state on the line |
|---|---|---|
| `NS_CLOCK_LATE_STAMP=1` | api | kept, off; stays a switch until a cluster on/off pair is scored |
| `NS_TREATMENT_KEY_UPSERT=1` (with `NS_CLOCK_LATE_STAMP`, after `ensure`) | api | kept, off; waits for a census on populated data |
| `NS_EVAL_FEWER_ROUNDTRIPS=1` | evaluator | kept, off |
| `NS_CONSUMER_ONE_SELECT=true` | evaluator | kept, off |
| `NS_EVAL_RESIDENT_WORKING_SET=1` with `NS_EVAL_ENCODE_DELTA=1` (needs `NS_EVALUATOR_RESIDENT_WINDOW`) | evaluator | kept, off (T2 below) |
| `NS_EVAL_CANONICAL_PREPASS=1` | evaluator | kept, off |
| `NS_OUTBOX_POOL`, `NS_EVAL_PRIORITY` | evaluator | **removed** (`eb791faef`) |
| `NS_EVAL_TIME_ONLY_COALESCE` | evaluator | **removed** (`5b2de0ca0`) |
| `NS_EVAL_CACHE_ADOPT` | evaluator | **removed** (`2dee799c8`) |
| `NS_EVAL_VIEW_READS_RESIDENT` | evaluator | **removed** (`20b774484`) |
| `NS_PG_JIT_EVALUATOR`, `NS_PG_JIT_REALTIME` | evaluator, realtime | **removed** (`66e550d22`) |

A removed variable is ignored if set, not refused. `git grep` at `2dee799c8` finds none of the removed names
in `lib/` or `tools/` (measured).

**Basis for the removals.** The rule: a switch leaves the line if removing it loses nothing in a paired run
and a CPU profile shows its target is not a material share of busy time.

- **T2, measured, two runs per arm, direction only** (Kubernetes, K=2, 2,000 tenants, 1×, image from
  `368f932b7`, unsaturated; arms all-on, all-off and each group left out). Leaving out the outbox pool with
  evaluation-first, or time-only coalescing, loses nothing: completions 45.4k–45.9k without coalescing
  against 44.6k–44.7k all-on. Leaving out the resident working set with encode-delta returns evaluator CPU,
  event-loop utilisation and acquisition time to the all-off level (acquisition 56–58 ms against 48–52 ms
  all-on and 56–60 ms all-off), so that pair is kept. Its size, 8–18%, is **read-derived**: arms and nodes
  were confounded. Three T2 cases were lost to a network outage and a control-plane restart and are excluded.
- **Measured, one profile per arm:** the scheduler is 1–2% of evaluator busy time, so the outbox pool and
  evaluation-first had no material target; time-only cycles were not fewer with coalescing on.
- `NS_EVAL_CACHE_ADOPT`: **measured** flat locally (23.30 against 23.48 ms per acquisition).
  `NS_EVAL_VIEW_READS_RESIDENT`: **measured** flat locally. `NS_PG_JIT_*`: no frequent statement reaches the
  JIT cost threshold (**measured** by EXPLAIN on one synthetic tenant).
- Evaluator differentials are byte-identical before and after each removal (102 cycles and a 1,201-minute
  replay, measured).

### What to look at first

1. The two parity tests, `tests/treatment-key-official-parity.integration.test.js` and
   `tests/v1-resend-official-parity.integration.test.js`: they run `official/dev` on MongoDB beside the
   candidate and are the statement of what "same as single tenant" means for a re-send.
2. `lib/pgstream/activity-scheduler.js` with `tests/pgstream-scheduler-stall.test.js`: both scheduler
   fixes are small and carry no switch, so they change behaviour for every multitenant deployment.
3. `lib/storage/late-stamp.js` and `tests/tenant-clock-late-stamp.integration.test.js`, against the
   decision row. The points to check: inserts stay under the clock (the insertion-ordinal trigger row and
   the lock order), duplicate checks stay under the clock unless the key index is on, and an overlap falls
   back to the per-document path. The contract is unchanged: a v3 `srvModified` cursor never skips a write
   that commits late.
4. `lib/storage/treatment-key-index.js` and the operator tool: the `key_exempt` marker is sticky, and
   `ensure` marks all but the earliest row of each group of equal keys stored before the index.
5. The `mergeProcessSort` change in the dataloader: it is the one change here that single tenant also runs.
6. The counter's `phase` classification in `lib/storage/postgres-connection.js`. A storage refusal wrapped
   in another error is answered `AUTHORITY_UNAVAILABLE` and is not counted (read-derived).

### Results that bound the round

- **10,000 tenants at K=20: the load completed and the case is UNMEASURED.** The driver trace (6.35M rows)
  exceeded the harness limit of 5M rows, a limit sized for 1,000 tenants. Image from `6b16d603a`,
  `NS_CLOCK_LATE_STAMP` unset. Figures from the retained packet over a reconstructed window, not a scored
  result: iterations 97.0% of plan; durable over 120 s 6.2%, 97% of those in the first 10 minutes after
  restore; M1 p50/p95 4.05/136 s; api 5xx 16.4%. Refusals by cause: 29,197 pool checkout, 15,205 statement
  timeout, 42 write clock. PostgreSQL mean active backends 72; hot evaluator slices shared the PostgreSQL
  node. At 10,000 tenants PostgreSQL and the api connection pool limit throughput, not the evaluator and not
  the write clock.
- **Measured:** at K=2 and 2,000 tenants (1,000 per slice) no input was over 120 s in any run. M1 p95 was
  33.7–40.9 s in wave 2b and 23.8–45.8 s across the T2 arms, so the p95 ≤ 30 s objective of
  [evaluator-capacity-headroom](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenancy-decisions.md#evaluator-capacity-headroom) is not met at that density.
- **Measured:** a planned restart of both evaluator slices at K=2 was Ready in 9.2 s, put no input over
  120 s, and returned the backlog to baseline about 228 s later.
- **Measured:** consumer refusals were higher with the switches on in wave 2b (210–215 against 2–5) and
  lower in T2 (18–31 against 59–116); the direction is not established. Two T2 cases failed the run's HTTP
  gate on one or two 503 writes; the api settings were identical in every arm.
- **Read-derived:** in the 2,000-tenant fixture nearly every tenant shares one due instant every five
  minutes, because its history timestamps are shared. K=1 inputs over 120 s all complete as that burst
  ends (measured). Lateness from this fixture is not a capacity figure.

### Not yet measured

- **A scored 10,000-tenant case:** needs the trace limit raised to at least 8M rows, PostgreSQL on its own
  node, and steady state scored apart from the warm-up after restore. Planned tenants per slice stay at
  400 (read-derived) until then.
- **Short write clock over HTTP (T1):** on/off pairs with concurrent uploaders were launched; nothing is
  scored. No cluster figure exists for `NS_CLOCK_LATE_STAMP` or `NS_TREATMENT_KEY_UPSERT`.
- **Treatment duplicate census on populated data:** UNMEASURED. With `key_exempt` marking it no longer
  decides whether the indexes can be built; it decides how many rows stay on the per-document path.
- **Notification delivery lag:** the series recorded 0 observations in all ten T2 cases, so the effect of
  consumer refusals on delivery is unmeasured.
- **The linear merge, the digest prepass and the parity fixes under cluster load:** no image carries them.
- **`prcheck` at `2dee799c8`.**
- **Resource census after the temporary node pool is retired:** not taken.
- The statement behind start-up errors on a deep-history tenant (a 5 s statement deadline on the
  evaluator's preview pool, read-derived) is not determined.

### Deliberately out of this PR

- **Per-tenant `WRITE_*` values:** not built; if a measured need appears they go through the per-setting
  policy without changing the default.
- **Per-row trigger cost in the remaining clock hold** (about 0.25 ms per row, read-derived): cutting it
  needs a migration.
- **PostgreSQL capacity and api connection budget at 10,000 tenants:** the next campaign, not this round.
- **Worker threads in the evaluator and incremental evaluation inside plugins:** rejected by
  [evaluator-scaling-strategy](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenancy-decisions.md#evaluator-scaling-strategy). A lock-free write clock is not adopted.
- **The private-cache copy on insert** (8% of evaluator busy time in the on arm, measured, one profile; not
  reproduced locally): its switch was removed as flat, and the cause is not found.

How this round is run:
[plannable-scale-campaign](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenancy-decisions.md#plannable-scale-campaign)
and
[kubernetes-idiomatic-operations](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenancy-decisions.md#kubernetes-idiomatic-operations).
