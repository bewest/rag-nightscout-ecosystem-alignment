# Bounded work: what each operation should cost, and what changes

*Brief, 2026-11-24. Multitenant candidate only; the single-site MongoDB implementation is the
compatibility reference and is unchanged. Source heads: core `37f18c6ee` (next join, descends from the
five-fix successor `2643ca01b` and Candidate 5 `eae3b2056`), deploy `963fe08e6`, alignment `2b79be1abb`.
Evidence comes from the paid Candidate 5 ladder (3k, 5k, 10k), its bounded-work attribution and three audits
of the code at these heads. Labels: **reproduced** means a sealed run or a local control. **read-derived** means
it was read from code and not yet measured.*

## 1. Where the candidate stands

| Point | Measured outcome | What constrained the run |
|---|---|---|
| 1k local kind, 100 connector tenants | All 2,640 eligible live and 8,042 backfill records arrived within 360 s. Zero ordinary HTTP errors. Stage OBSERVED, case UNMEASURED. | Durable and viewer timing were measured. Independent clinical and wrong-host isolation evidence remained incomplete. |
| 3k paid, C5 | Fifteen latest-device-status reads returned 503. Steady status GET p95 was 1.765 s and 73 first-viewer deliveries took over 120 s. | The busiest API data pool averaged 4.30 of eight seats (53.8%). Device-status statement timeouts were reproduced. |
| 3k paid, five-fix successor | All 118,968 responses succeeded at 49.566/s, zero drops, HTTP p95 54.30 ms. All 72,386 acknowledged clinical documents reconciled. | Steady API pool usage fell to 1.79 of 48 seats across the fleet. All 138,203 expected steady write/socket pairs matched within 2.753 s of the corresponding acknowledgement. |
| 5k paid, C5 | 17.52% of completed responses were 5xx. Whole-run HTTP p95 was 10.249 s. About 67.4 successful responses/s at 82.6 scheduled/s. | API data pools averaged 96.56% busy. PostgreSQL read blocks in 0.569 ms on average with 99.9703% buffer hits. |
| 10k paid, C5 | 20,609 of 26,000 viewers received a first frame by the last start time, 22,360 by termination. Ordinary throughput is UNMEASURED. | Four realtime pods lost ownership before the cutoff, a fifth restarted later, and a surviving owner accounted for 2,405 missing first frames. The source reached 32,338 of 32,768 ports. |

**Reproduced.** The paid points had 48 or 52 hours of ordinary history plus five 90-day tenant histories. The API pool bound work at 5k. At 10k a ready owner retained 142 owed tenants while its frame stream stopped. The initiating datastore fault and the first stalled publication stage are open. A separate 14–30-day workload can test how retained history changes these results. [Sealed workload evidence](execution-log.md#candidate-5-qualification-and-nominal-discovery)

## 2. Classes of excess work

Each class is fixed once and applied to every instance found. An instance found later goes into its class.

| Class | Pattern | Instances (file:line at `37f18c6ee`) | Change | Predicted impact |
|---|---|---|---|---|
| **C1 Invariant re-verified per operation** | A property that cannot change for a connection, request or revision is checked on every statement or transaction | • Settings read forces a fresh backend-identity probe (`lib/storage/postgres-connection.js:316`). It is left over from `2bff10a0b`. The screen it served moved to open and recovery in `6f1d38977` ([trusted-worker-performance-boundary](multitenancy-decisions.md#trusted-worker-performance-boundary)). • Status authenticates twice, reads the subject twice, reads the signing key separately and makes two sequential audit appends (`tenant-app/status-authorization.js:9-19`, `local-exchange.js:12-29`). • 40 permission checks per discovery request (`tenant-app/data-access.js:236-248`). • Realtime ownership runs a whole-cluster `pg_locks` query every second (`postgres-connection.js:713`). • Harness `observe()` twice around every SQL read. | Verify per connection, with the existing invalidation on error, end and process-id change. Close the one gap: the settings facade admits any `SELECT`; restrict it to its value query. Memoise principal and subject per request. Fold the signing key into the verifier read and write one audit append. Compute permissions lazily. Check the ownership lock session for liveness. | Identity was **30.9% of exported SQL time and 1.34M probes** at 3k (reproduced). Removing it per read should return most of that (read-derived). Status goes from about 7 transactions to 3–4 (read-derived). |
| **C2 Materialize, then limit** | A window or cache over every qualifying row, then one row or one page returned | Already fixed: latest device status, SGV `count=1` (575 rows to 2), ten treatments (575 to 11). Remaining: • v3 `findMany` search and history: `bool_or(...) OVER ()` over the whole history (`postgres-entries-read.js:148-150,220-255`). • `jsonb_typeof` over every window row in the latest-probe guard (`:179-182`). • Profile working set (`clinical-working-set-policy.js:118`). • `dbstats` sums `pg_column_size` over every row on each frame load (`postgres-tenant-stats.js:18-20`). • Header-authenticated follower count-only requests preload 24–60 h with no `LIMIT` (`lib/data/private-acquisition.js`). • Harness `stored()`, the fixture digest and history censuses | Probe for exceptional rows with `LIMIT 1` on a partial index, then a plain ordered `LIMIT`. Use the generic reader only when the probe hits. Cache `dbstats` per write-clock stamp. Route header-authenticated followers through the bounded readers. Harness reads use indexed per-tenant witnesses. | Per request, O(history) becomes O(page). The benchmark sends query tokens, so the **header path is unmeasured and likely what real followers use** (read-derived). AAPS history polls stop scaling with history (read-derived). |
| **C3 Work for unrelated tenants, viewers or subjects** | Cost grows with the slice, the roster or the subject count instead of the request | • Every evaluator output for any slice tenant runs receipt work, check and an update even with no viewer (`lib/pgstream/realtime-receipt.js:165`, `realtime-output.js:28-29`). • A single global realtime `tick` (`runtime.js:111-113`). • Per-socket registry and settings reads at priming (`protocol.js:222,265,422`). • Credential checks load every subject × 50 verifiers (`secrets/legacy-postgres.js:79-101`). • Evaluator due query visits 875 index entries for 32 minima. • Watcher copies (fixed in `37f18c6ee`: 540,000 keys became 200 lookups). | Do realtime work only for watched tenants. Make reads per tenant, not per socket. Match credentials in SQL by digest. Use an owner-aware due index after its churn is measured. | Removes realtime database writes entirely (D23 holds structurally). Priming cost grows with tenants, not sockets (read-derived). |
| **C4 Round trips and held transactions** | A transaction stays open across extra round trips or non-query work | • API transactions send BEGIN, `set_config`, the shared lock and the window read separately. The commit fence runs on transactions that wrote nothing (`generation-scope.js:357-385`). The merged path exists but serves only the evaluator, behind a switch. • The settings snapshot checks out a second connection while the first is idle in transaction (`generation-scope.js:333-340`). • The follower frame is built inside the authentication transaction (`data-access.js:221-229`). | Use the merged open for every role and delete the switch. Skip the commit fence when nothing was written; the shared lock already excludes replacement. Bind the settings snapshot in one statement. Process after COMMIT. | About 4 of 9 round trips per read transaction (read-derived). A likely source of the **78–123 idle-in-transaction sessions** at 10k (read-derived). This and C1 are the main levers on the 5k pool saturation, which needed ≥48% less hold time. |
| **C5 Fixed budgets that should scale** | A constant sized at 1k or two days fails at 10k or 30 days | • Bootstrap migration statement timeout of 10 s: a 13 GB partial index took 59.6 s (attempt 8, reproduced). • Provision deadline 900 s. • `/dev/shm` 64 MiB, then 1 GiB, both failed. • Native work grant = setup 310 s + load. Viewer priming at 50 opens/s is not in it (10k cutoff, reproduced). • JWT setup concurrency 1. • Catch-up gate (300 s window, 3,600 s deadline) not in the grant. • 20 s, 145 s and 900 s history reads. • Trace rows, store volume size, log caps. | Indexes: the migration runner uses `CREATE INDEX CONCURRENTLY` outside a transaction, recording the ledger row once the index is valid. Deploy runs migrations as their own job, sized from relation sizes. Derive each budget from the plan and refuse at render when it does not fit the fixture eligibility or the controller window. | Attempts 3, 5 (10k) and 8 become offline refusals instead of paid losses (read-derived until replayed). At 30 days the devicestatus heap is about 15× today. Nothing in-transaction scales to that. |
| **C6 Checks that protect no product property** | A harness or test assertion turns a measured outcome into a stop or a misleading label | • 503s and +36 surplus rows became `M7_VIEWER_WRITE_COUNTS` FAIL at 5k (`viewer_plan.py:89-93`). • Fatal pre-load access witnesses (5 s HTTP, 60 s step). • The policy check required refusal by timeout specifically. • No retry on idempotent reads (attempt 1). • Seed census. | Score HTTP failures in the HTTP stage. Viewers score accepted writes, and a lost accepted write still fails. Witness timeouts are reported UNMEASURED and rerun after drain. Retry idempotent reads inside their deadline. Delete the rest under [architecture-justified-removal](multitenancy-decisions.md#architecture-justified-removal). | One paid attempt reaches a scored window. The 5k result is read by its real failure, pool saturation. |
| **C7 Edge-triggered state patched by more state** | Marks, receipts and owed indexes that need further states to recover lost edges | Realtime: durable receipts and their triggers; `availableAt`/`publishingAt`; pending deferral plus `owesPendingPublication`; warming, `TENANT_WARMING`, `parked`; held, `missed` and `resend`; a sweep that re-arms after its walk; ownership loss leading to `process.exit(1)` | Level-triggered delivery. Per tenant: `{revision, identity, frame, generation, inflight}`. Per socket: `{rights, authorizedAt, sentRevision}`. Send when the socket's sent revision is older than the tenant's durable revision and its authorization is fresh. Per-tenant single flight with a deadline. Errors withhold frames and never disconnect. One fixed-rate sweep. On ownership session loss, quiesce and re-acquire, exiting only on a definitive conflict. | Predicted benefits include more reliable delivery of owed revisions, fewer duplicate sweeps and recovery from temporary ownership loss. The sealed C5 ramp counted 249,610 warming refusals. Failed detection and failed or blocked acquisition each produced an aging notice in local controls. Attribution of ordinal 6 and the four earlier ownership exits remains open. A sampled stage trace can distinguish a recurrence. |

Kept deliberately: the write clock and activity gate inside write transactions (one writer per tenant),
time-only evaluator cycles (alarms without uploads), and the revocation bound.

## 3. Lanes

| Lane | Classes | Branch | Local handoff |
|---|---|---|---|
| Storage and API | C1–C5 (product) | `claude/bounded-api-20261124` from `37f18c6ee` | `HANDOFF-bounded-api-20261124.md` |
| Realtime | C7 and its C1, C3 instances; joins start-up fix `ca877562d` | `claude/realtime-level-20261124` from `37f18c6ee` | `HANDOFF-realtime-level-20261124.md` |
| Harness and deploy | C5, C6 (harness), C2 harness reads | `claude/harness-budgets-20261124`, deploy `claude/deploy-budgets-20261124` from `963fe08e6` | `HANDOFF-harness-budgets-20261124.md` |

**Testing:**
- Changes whose need is established are made without new tests. Tests that assert removed mechanisms are deleted.
- Red/green controls only where a product property is touched: restore fencing for C4, revocation for C1, parity for C2.
- Each lane runs its affected tests. The full suite runs once on the joined candidate, followed by one acceptance campaign.
- A result that does not support a prediction is diagnosed backwards from the failure, not routed around.

## 4. Experimental churn

The campaign through `c5nom-10` included C5, fixture preparation and the five-fix successor. Reproduced setup failures included witness timeouts, incomplete 10k priming with real service failures, and a migration timeout on the first successor restore. The proposed joined harness runs an offline `preflight`. The proposal checks a grant
that ends after fixture eligibility, viewer source-port use over 60%, an image missing from the private
registry, a migration whose estimated build time exceeds its budget, and host `TMPDIR` or disk shortfalls. It
is checked by replaying the retained manifests of the lost attempts. Observers move into the cluster, so a
workstation outage no longer ends a run.

## 5. Data volume

- **Volume.** About 1.6–1.94 MB per tenant-day against 0.24–0.38 MB on MongoDB. At 30 days that is about 243 GB at 5k and 486 GB at 10k before WAL and free space ([storage proposal](storage-tiering-proposal-2026-11-24.md)).
- **Untested risk.** The 52-hour run had high buffer hit rates. At 30 days, index selectivity, the fraction of history actively read and cache residency need measurement. One deeper sample reported a 0.952 hit ratio.
- **Proposed measurement.** One 5k point at 14–30 days of history before claiming readiness. C2 and C5 must land first: both scale with history.
- **Partitioning.** It currently comes after the first production boundary, and moves earlier if that point fails on buffer hits or vacuum.

## 6. What a reader should expect next

The joined candidate (`37f18c6ee` + the three lanes) is qualified once, then run 3k → 5k → 10k in one campaign.
Measure statements per request type and per-role SQL time at every point, and keep the realtime per-stage
counter. The predictions above are confirmed or refuted by those figures. Neither this brief nor any lane
grants capacity.
