# E6 ratification packet: open items in C1–C8 at the frozen candidate

> **Ratified 2026-12-15 as recommended (E6).** The §3 amendments and §5 limits are now in [contracts.md](contracts.md); the §1 states and §7 questions below are as of 2026-12-14.

*Contributor-facing packet for the maintainer, 2026-12-14. Lane EXIT-PACKET, under [C7(11)](contracts.md#c7-round-process) E6:
"the maintainer ratifies C1–C8 as the frozen design. Each open item is closed or deferred, and a deferral becomes a
stated limit of the PR." Every row is a recommendation; nothing here is decided. Contract text is unchanged: amendments
go to the contracts owner (§3).*

*Sources: candidate core `claude/freeze-20261205` @ `79a96ca3a` (deploy `d6428e4`), read with `git show`/`git grep`
only; `official/dev` @ `79144cbd0` (`git ls-remote`, 2026-12-14); #8898 head `efc6b883b` (`git ls-remote`). Labels:
**measured** means a run I name (mine or one the execution log records); **read-derived** means from code or records.
Line numbers are at `79a96ca3a`.*

## 1. Exit criteria at the candidate

| criterion | state | evidence (execution log unless marked) |
|---|---|---|
| E1 frozen candidate | holds | core `79a96ca3a` = `efc6b883b` + `e87db52b0` (EVAL-SHUTDOWN, a fix for an E2 failure) + `79a96ca3a` (fit curve, joined under the 2026-12-13 regression ruling); deploy `d6428e4`. Latency lab: no significant like-for-like regression, so no further fix lanes. |
| E2 upgrade confirm | **paid 3k on `79a96ca3a` approved, not yet run** | Maintainer, 2026-12-14 (execution log "Full requalification of `79a96ca3a` approved"): one paid 3k on the exact candidate, ceiling $15 (lane REQUAL-79A96, after E3/E4). Before it: the 2026-12-10 relaunch on `efc6b883b` passed every outcome gate; failedCompletions failed on 2 untyped OTHER lines from the evaluator's own shutdown, fixed by `e87db52b0` (red on `efc6b883b`, green on `e87db52b0`). |
| E3 suite | PASS on `efc6b883b`; rerun on `79a96ca3a` running | 2026-12-10 row: single-site tiers 0 failing; multitenant corpus 1,130 passing, 0 failing; prcheck OK. Lane EXIT-E3E4-79A96 reruns on the candidate. |
| E4 single-site parity | PASS on `efc6b883b`; rerun running | 111 identical, 3 differ, all the known profile `mills` conversion (C4(4)). |
| E5 soak | **counts by the 2026-12-05 ruling; see Q2** | The soak that ran is s6 (core `f23a03408`, deploy `c897dd8`, 2026-12-04 to 12-06): stopped at collect after the controller was evicted for node memory; most of C5(1) UNMEASURED; probeDelivered and failedCompletions FAIL (59 late probe sockets of 31,610, max 410 s; 659 failedCompletions lines). Causes were node memory starvation and a vault left sealed; DAY2-RESILIENCE fixed both in deploy (shake-out C5(1) PASS, self-heal PASS, vault self-unseal PASS, 2026-12-06). |
| E6 ratification | this packet | — |

## 2. Open items by contract

"Closes" says whether the exit evidence closes the item. "Effect" is single site / multitenant. Every item is
multitenant-only unless the row says otherwise; "none" for single site means no single-site code path changes.

### C1 Device-status stream

| # | item | where | closes? | recommendation | effect |
|---|---|---|---|---|---|
| C1.1 | `MT-R4-DS-HISTORY`: v3 `/history` from the epoch and after a restore | C1(5); commit `23a5c5299` (2026-11-29, an ancestor of `79a96ca3a`, checked); `tests/devicestatus-sealing.integration.test.js:670` (at most 2 sealed days per history page from the epoch, after a restore, and 4 across rewritten days) and `:709` (pages flat across 2 / 14 / 2,190 days; its recorded red control read 2,292 pages) | yes: both tests are in the multitenant corpus that passed under E3 | **close.** The queue item `MT-R4-DS-HISTORY` still says `not-started`; correct it when the queue is next edited | single: none. multi: AAPS incremental sync reads bounded pages |
| C1.2 | the fallback-scan reasons | C1(6); counter `nightscout_devicestatus_fallback_scans_total` by `hint-miss`, `absent`, `identifier` (`lib/metrics/index.js:53,360-367`), counted at `lib/storage/devicestatus-days.js:285` | no: the clause waits for operator counts, and the retained relaunch evidence holds no such counter (my grep) | **defer.** Limit: *"A device-status lookup by an id that is not an ObjectId, or whose ObjectId time misses the stored day, scans that tenant's sealed days. It is counted by reason and not optimized until operator counts show it matters."* | single: none. multi: rare by-id reads cost more |
| C1.3 | `tenant-devicestatus-status-parity` assumed full frames; re-check after RT4 | decision row (advanced `true`); frames are now deltas (C2(5)); `lib/server/realtime/protocol.js:89-101`: a removed SGV, MBG or calibration forces a full frame, and device status is left to the single-site merge | yes (read-derived): the decision names this case: with incremental frames, `advanced:true` keeps a deleted status in a connected client until its next full frame, **as on a single site** | **close**; ask the contracts owner to replace the decision's "while frames stay full" condition with that sentence | single: none (it is the reference). multi: same as single |

### C2 Evaluator output and realtime delivery

| # | item | where | closes? | recommendation | effect |
|---|---|---|---|---|---|
| C2.1 | field lists for delivery anchors and computed results | `migrations/postgres/0005_evaluator.sql:7-32`: computed results `projection` (`:12`); anchors `output_identity`, `output_digest`, `output_revision`, `output_restore_generation` (`:22-25`); realtime keeps no row (C2(2) 2026-12-07) | yes: the baseline fixes them, and C3(7) makes later changes forward-only | **close** | none for either: internal |
| C2.2 | the window role's name and declaration | `nightscout_realtime_window`, `0001_tenancy.sql:16,54` (`INHERIT TRUE, SET FALSE`); grants `0008_grants.sql:107-121` | yes | **close** | single: none |
| C2.3 | reconnect-storm jitter bound | `lib/server/realtime/runtime.js:29-32,183-186`: `COLD_JITTER_MS = 1000`, only while every refresh slot is busy | yes: accepted 2026-11-29, built as accepted | **close** | single: none |
| C2.4 | the api→realtime `changed` hint | struck in the Open list; built, now C2(1) | yes | **close** (remove from Open). Frame-lag p95 beside evaluator p95 stays a reported signal | single: none |
| C2.5 | *candidate:* authority-changed hint, so socket revocation is prompt | not built; seam comment at `protocol.js:740` | no | **defer.** Limit: *"A revoked credential's open socket is closed at the next authorization recheck, within 45 s (recheck every 30 s, authorization valid for 1.5 times that: `protocol.js:28,144`). HTTP requests see a revocation at once. A single site never rechecks an open socket."* | single: none. multi: revocation on sockets lags by up to 45 s |
| C2.6 | *candidate:* an authorization cache in the api | not built | no: judged on authority statements' page share, which no exit run isolated | **defer.** Limit: *"Every HTTP request reads its credential's authority from PostgreSQL; there is no cache."* (a cost, not a behaviour) | none visible |
| C2.7 | the three candidates are signals, not gates | Open list note | — | **close** into C2.5 and C2.6 | — |
| C2.8 | per-tenant debounce of window re-reads | approved, now C2(5) | yes | **close** (remove from Open) | single keeps its 1 s reload; multi 250 ms |

### C3 Storage catalogue invariants

| # | item | where | closes? | recommendation | effect |
|---|---|---|---|---|---|
| C3.1 | v1/v3 p95 and the evaluator window compared with round 3 are a reported signal | Open note (new, approved) | yes: it states a rule, and the latency lab reports the comparison (no like-for-like code regression; full windows cost 2.6–3.3 times stale ones) | **close**; the sentence can move into C3(2) | none |
| C3.2 | lane M's declarations | closed 2026-11-29 | yes | **close** (remove from Open) | none |
| C3.3 | slice rule `sha256-range-v1` with expression indexes; label integrity (foreign key or api writer) to be ruled after the round-6 measurement | slice indexes `0005_evaluator.sql:157-173`. Labels: R6-D1 measured (2026-12-01) about 324 B WAL per device-status row with the labels function or no check, about 493 B with a composite foreign key, multixacts 0, both refuse a foreign label; **never ruled** (unruled at the round-6 regroup). The baseline enforces labels with the function in each policy's `WITH CHECK` (`0002_clinical.sql:79-83,99`; policies `:194`, `:210`) | slice rule yes; labels no ruling | **close the slice rule. Rule label integrity as built (the function form)** (Q3). Note for the ruling: C3(6) says the database enforces relations; the function is a database-side relation check, cheaper in WAL than the foreign key | single: none. multi: a write naming another tenant's label is refused |
| C3.4 | index `treatments_tenant_untimed`: `idx_scan` evidence owed | `0002_clinical.sql:175` | yes, **measured by me** from the relaunch's retained `pgstats.jsonl` (30 samples, 21:44:57Z to 23:31:27Z, 2026-12-10): 48,714 scans at the last sample, 0 tuples read (the fixture holds no untimed rows; the plan reaches the index) | **close** | single: none |
| C3.5 | partial index on lean treatments carrying `mills`: `idx_scan` evidence owed | `0002_clinical.sql:171` (`treatments_tenant_mills_time`) | yes, same source: 1,200 scans, 0 tuples read | **close** | single: none |
| C3.6 | `(tenant, date, identifier, _id)` | not needed (2026-11-29); kept as a record | yes | **close** (remove). The clause cites core `9738a5ba3` for the `WITH TIES` fix, but `git show 9738a5ba3` is "Revoke direct clinical grants from the realtime login"; the code is `lib/storage/postgres-entries-read.js:238-347`. Citation defect for the contracts owner | none |
| C3.7 | partial `(tenant_id) WHERE activated` on `tenant_lifecycle_recommission` | the table is gone (no match in `migrations/postgres`) | yes: retired with recommission ([tenant-deletion-irreversible](multitenancy-decisions.md#tenant-deletion-irreversible), 2026-12-08) | **close as retired** | none |

Not in the Open list, closed by the same source: SCHEMA-REDUCE kept the evaluator `pending` indexes pending a 3k plan
check. Relaunch, last sample: `pgstream_evaluator_pending` 6,608 scans, `pgstream_evaluator_notification_pending`
203,382, `pgstream_evaluator_slice` 1,834 (measured, same file). Signal only: 43 of 153 indexes show 0 scans at the last
sample, mostly primary and unique keys that enforce rather than serve lookups, plus profile and activity time indexes the
3k workload does not read. No gate follows (C3(5) governs additions).

### C4 Record identity and the write contract

| # | item | where | closes? | recommendation | effect |
|---|---|---|---|---|---|
| C4.1 | the `NS_CLOCK_LATE_STAMP` outcome | deleted by `37f3ddcb8` (2026-11-29, "chunked batches already bound the write-clock hold"), an ancestor of `79a96ca3a`; no match in `lib/` | yes | **close** | single: none |
| C4.2 | `v3-default-sort-parity` until S4c lands the multitenant half | multitenant half built: `lib/server/tenant-app/domain-catalogue.js:7`, `lib/api3/generic/search/input.js:173`, `lib/storage/postgres-entries-read.js:238,306`; `tests/api3-default-sort.test.js:3-20` (in E3) | multitenant half yes. **The single-site half is not built**: the test header says "Single site keeps the shared chain until its upstream proposal lands", while C4(7) is headed "(both modes)" | **close the multitenant half; defer the single-site half** to its own prep-PR proposal (Q4). Limit: *"A v3 search that names no sort orders by the collection's date field, then `identifier`, then `_id` in multitenant; a single site keeps its existing order."* | single: none now; the proposal would change v3 order. multi: date order |
| C4.3 | some clauses apply to both modes | Open note | — | **close**; the both-mode clauses (C4(4) normalization, C4(7) once Q4 is settled) ship as prep PR-D under M-3 | single: C4(4) per the cut plan §6 |

### C5 Capacity, latency and sizing

| # | item | where | closes? | recommendation | effect |
|---|---|---|---|---|---|
| C5.1 | the watched share at restart (realtime N at 10k) | C5(3) restart limit | no: 10k is the benchmark, not an exit criterion | **defer.** Limit: *"10k tenants has no realtime tier default: realtime K at 10k depends on the share of tenants watched at a restart, which has not been measured."* | multi only |
| C5.2 | evaluator density past 1,000 residents per slice | C5(3) CPU limit | no | **defer.** Limit: *"Evaluator slices are sized at about 1,000 tenants or fewer; denser slices are not characterized."* | multi only |
| C5.3 | `k-ladder-before-paid` still names the prepaid pair | superseded by C5(4) | yes | **close** (remove) | none |
| C5.4 | the follower census | C5(5) | no | **defer.** Limit: *"The follower share (10 % of tenants) is an assumption until a census."* | multi only |
| C5.5 | unmeasured volume-rule inputs: dead space, migrated-history density, the product's restore peak | C5(6) volume formula | no: each closes from the first operator or the first migration wave | **defer.** Limit: *"The PostgreSQL volume projection assumes 10 % dead space, an upper-bound density for migrated history, and the fixture tool's restore peak; each is refitted from the first operator."* | multi only |

### C6 Tenancy security and isolation

| # | item | where | closes? | recommendation | effect |
|---|---|---|---|---|---|
| C6.1 | isolation witness for the realtime window role | `tests/realtime-window-role.integration.test.js:79` (the bound tenant's rows of every frame collection, nothing unbound or cross-tenant) and `:116` (break-it: without the tenant policy an unbound read sees rows); tiered at `tests/tiers.json:40` | yes: in the E3 corpus; the relaunch's access witness PASS | **close** | single: none |
| C6.2 | a read-only privilege test for that role | same file `:87` (sealed days, food and activity unreadable; every write fails) and `:116` (with a write grant a write lands) | yes | **close** | single: none |

### C7 Round process, C8 Evaluator memory

No open items (C7 "Open: none"; C8's one item closed 2026-11-29).

## 3. Clause text that no longer matches the candidate (for the contracts owner)

These are not Open-list items, but ratifying text that misstates the code would ratify a defect. Read-derived unless
marked.

| clause | text | candidate | amendment |
|---|---|---|---|
| C3(3) | "Named gap until round 5": the catalogue set still holds `postgres-entries-v1`/`-treatments-v1` | the catalogues are gone with SCHEMA-REDUCE; only `tests/retired-names.test.js` names them, and the cut drops it (D-1, M-7) | delete the gap sentence |
| C6(1) | "Code at round-6 integration `951c4b1ca` does not conform yet … Lane FIX-BOOT brings the code to this clause" | FIX-BOOT and FIX-BOOT2 merged (execution log, 2026-12-01); X-1 deleted the two tests encoding the retired startup refusals (`de6c52f8b`) | delete the non-conformance sentences |
| C6(3) migration | grants "the recommission readiness grants (… `tenant_lifecycle_recommission`; SELECT(`artifact_digest`) on `tenant_lifecycle_key_retention`)" | recommission, key retention and `artifact_digest` are retired (2026-12-08; DELETION-REST `c37ee7bb5`) | drop those grants from the clause |
| C5(6) | "Owed before the first operator tenant": three realtime items | built: restore, role and datastore invalidation close by transport (`protocol.js:56,232`); typed 503 `REALTIME_NOT_READY` (`socket-server.js:17,24`); priming without a per-tenant authorization call (the 2026-12-03 #8898 body, read from the record) | move to the clause body as current behaviour, drop "owed" |
| C3 Open | `WITH TIES` fix cited as core `9738a5ba3` | wrong commit (C3.6) | correct the citation |
| header | "C1 ratified … C2–C8 consolidated" | — | after E6: "C1–C8 ratified 2026-12-xx as the frozen design" |

## 4. Deferrals the maintainer already ruled (2026-12-05), refreshed

From the execution-log row "Ruling, design and implementation exit; retention joins the freeze".

| deferral | state at `79a96ca3a` |
|---|---|
| realtime rolling restart length (2,852 s at 10k, frame p99 about 8.3 s during the roll) | stands. 3k relaunch: realtime settle 871.3 s (measured, 2026-12-10) |
| the stock web client and `socket.io-client` ignore `Retry-After` | stands (read-derived) |
| every api pod caches every tenant, about 122 KB per tenant, no edge affinity | **closed by X-1** (STATELESS-API-PORTS: per-process ports, the tenant cache removed; rq3k api memory about 0.43 times c3kup, measured 2026-12-07). Relaunch api working set median/max 277/312 MiB |
| 10k is n = 1 | stands; 10k is the benchmark, not an exit criterion |
| before the first operator (operational): metrics and alerts at the C5(3) thresholds; provisioning throughput; connector share; a backup and restore drill on the provider and a Vault runbook | stand. DAY2-RESILIENCE added vault self-unseal (PASS, 2026-12-06); the runbook item remains |
| after launch: the hot set, edge affinity, a typed per-collection query profile (CLIENT-READ-SHAPES) | stand |

## 5. Stated limits for the PR body

Collected from §2 and §4, plus three limits recorded since 2026-12-05.

1. Device-status lookups by a non-ObjectId id, or one whose time misses its stored day, scan that tenant's sealed days; counted, not optimized (C1.2).
2. Socket revocation takes up to 45 s; HTTP sees it at once; a single site never rechecks sockets (C2.5).
3. No authorization cache: each HTTP request reads authority from PostgreSQL (C2.6).
4. v3 search with no sort: date order in multitenant, the existing order on a single site (C4.2).
5. 10k has no realtime tier default; evaluator slices are sized at about 1,000 tenants or fewer; the 10k result is one run (C5.1, C5.2, §4).
6. The follower share and the volume-projection inputs are assumptions refitted from the first operator (C5.4, C5.5).
7. A realtime rolling restart is long at scale (871 s at 3k, 2,852 s at 10k); sockets of a restarting slice wait while HTTP stays current; stock clients ignore `Retry-After` (§4).
8. Before the first operator: metrics and alerts, provisioning throughput, connector share, a provider backup and restore drill, a Vault runbook (§4).
9. A genuine failure in an evaluator cycle that ends after its process began closing is reported by the next owner, not by the closing process (EVAL-SHUTDOWN limitation, 2026-12-10).
10. A confirmed tenant deletion cannot be undone; an export taken before confirmation is the only copy ([tenant-deletion-irreversible](multitenancy-decisions.md#tenant-deletion-irreversible)).
11. Deferred to follow-up PRs by the 2026-12-07 schema ruling: restore claims on session advisory locks, and a registry revision column in place of the trigger-maintained change log (C6(5)).
12. Soak: per Q2.

## 6. Ratification, one line per contract

- **C1:** ratify as the frozen design; close C1.1 and C1.3, defer C1.2 as limit 1.
- **C2:** ratify; close C2.1–C2.4, C2.7, C2.8; defer C2.5 and C2.6 as limits 2 and 3.
- **C3:** ratify with label integrity ruled as built (Q3); close C3.1–C3.7; amend C3(3) and the C3.6 citation.
- **C4:** ratify; close C4.1, C4.3 and the multitenant half of C4.2; the single-site half per Q4 (limit 4).
- **C5:** ratify; close C5.3; defer C5.1, C5.2, C5.4, C5.5 as limits 5 and 6; move the C5(6) "owed" list into the body.
- **C6:** ratify; close C6.1 and C6.2; amend C6(1) and C6(3) per §3.
- **C7:** ratify; no open items.
- **C8:** ratify; no open items.

## 7. Questions for the maintainer

- **Q1 (E2).** Settled 2026-12-14: a paid 3k on `79a96ca3a` (REQUAL-79A96). Ratification can proceed in parallel; the E2 row of the PR body takes that run's figures.
- **Q2 (E5).** The soak that counts under E5 (s6) recorded probeDelivered and failedCompletions FAIL and left most of C5(1) UNMEASURED, after node memory starvation that DAY2-RESILIENCE fixed in deploy. Recommend: the PR body reports it as "a multi-day soak on an earlier candidate found two day-2 faults, fixed and checked by targeted drills", with the limit *"No multi-day soak has passed on this candidate line"*, rather than calling it a passing soak. Single site: none.
- **Q3 (C3.3).** Rule label integrity as the labels function in each clinical policy's `WITH CHECK` (as built; about 324 B against 493 B WAL per row for the foreign key, both refuse a foreign label, measured R6-D1)? Recommend yes. Single site: none.
- **Q4 (C4.2).** The single-site half of C4(7) (date-first v3 order on MongoDB) is not built. Recommend: defer it to its own proposal after the series, and amend C4(7) to say multitenant now. Building it in PR-D would change a single site's v3 order and break E4's parity baseline. Single site: none if deferred.
