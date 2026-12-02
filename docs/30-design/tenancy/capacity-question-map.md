# Capacity question map

*Contributor-facing living question map. Reviewed against the November 30 [capacity contract](contracts.md#c5-capacity-latency). [Programme status](../../00-overview/PROGRAMME-STATUS.md) links current qualification and work. Earlier numerical results below are quoted from their source records.*

## How to use it

Select the smallest measurement that can distinguish the alternatives. A lab can count changed rows, statements or bytes and check output equivalence. A frozen deployment with the expected mix and recovery workload is needed to learn contention, service density and end-to-end delivery. Keep the original workload and instrument attached to each result. [C7(2–4)](contracts.md#c7-round-process)

For the dedicated readiness case, measure nominal service while a cohort loads history, the connector pool polls upstream and the evaluator catches up unprimed. The separate 5k-to-10k benchmark doubles K at a planned restart and measures scaling headroom. Venue and test sizes are defined in [C5(3–5)](contracts.md#c5-capacity-latency).

## Goals

| id | goal | decision |
|---|---|---|
| G1 | Correct stored writes, tenant isolation and authorization, datastore health and the 120 s clinical deadline for each accepted input on each enabled follower path | [C5(1)](contracts.md#c5-capacity-latency) |
| G2 | T1–T4 responsiveness by stage and request class, reported as sizing signals | [C5(2)](contracts.md#c5-capacity-latency) |
| G3 | Active density by role at the workload mix, with restart recovery and headroom. Readiness and weak scaling answer separate questions. | [C5(3–4,6)](contracts.md#c5-capacity-latency) |
| G4 | Measure index-inclusive retained bytes and WAL per tenant-day for matched documents and history depth. | [C3(5)](contracts.md#c3-storage-catalogue) · [C5(2)](contracts.md#c5-capacity-latency) |
| G5 | Recovery: restore, backlog and catch-up behave as a recovery workload | [nominal-clinical-write-age](multitenancy-decisions.md#nominal-clinical-write-age) |
| G6 | Compare equivalent fixtures and separate restore time from sealer qualification | [C5(5)](contracts.md#c5-capacity-latency) |

## Questions

The numbered questions and measurements below identify the November 27 work. Lane names, group letters, status and proposed test sizes in that table belong to that review. Use the contract above to select today’s readiness and benchmark cases. Row 16’s quoted population counts tenant environments. Its connector share and source mix were assumptions. A result on an earlier catalogue has its measured scope. For example, the 569 ms socket percentile in row 7 describes one earlier workload. It gives no deadline evidence for REST or alarms on a later candidate.

| # | November 27 question | goal | status at that review | proposed test at that review | sockets / catch-up / 10k | group | reopens on |
|---|---|---|---|---|---|---|---|
| 1 | Lean vs document read latency (REST, v3, evaluator window) | G2, G4 | **answered** on the lean freeze `22642341a`: treatments window 7.1/13.1 ms p50/p95 typed vs 315/533 ms via the view (execution-log 2026-11-26) | 100 tenants × 14 d, one PostgreSQL 16 container | no / no / no | W | a storage layout or read-path change |
| 2 | Bytes per tenant-day | G4 | **answered on the round-6 catalogue** (2026-12-02). Measured: the 3k fixture at LOADED is 14.43 GiB, 366.5 KB per tenant-day at rest on that fixture, with device status 6.94 GB, entries 4.38 GB and treatments 4.14 GB (R6-PGSIZE, `wal_level` `replica`); device-status sealed 38,943 B per tenant-day against 532,200 B as lz4 rows (R6-SEALCMP). Projected growth is 263.8 kB per tenant-day including a 10 % dead-space allowance (read-derived): about 8 GB a month at 1k and 24 GB at 3k; lane S's round-3 cross-check is 0.260 MB. The volume rule and tier defaults are in [C5](contracts.md#c5-capacity-latency)(6); unmeasured inputs are in C5's Open list | the paid run's restore stage for the cloud figure | no / no / no | P | a storage layout change |
| 3 | Fixture build and restore time at 10k | G6 | **in lane F** | 1k local, projected; one paid restore to settle per-core speed | no / no / once | W, then P | a catalogue change (rebuild only) |
| 4 | Commissioning throughput; the concurrency-16 failure | G3, G6 | **in lane B** (1k at 4 took 78.8 s; 10k at 4 took 674.8 s) | 1k tenants at 4, 8, 16 with exit capture | no / no / no | K | a provisioning or Vault change |
| 5 | Catch-up time after load or restore | G5 | 5k 246.2 s measured; 10k **open** | one evaluator slice at its 10k share; cross-slice contention needs 5k | **must be unprimed** / it is the question / only for 5k→10k scaling | K, then P | an evaluator change |
| 6 | Realtime per-shard memory, ports, admission, first-frame tail | G3 | local 10k priming run exists (839 s, 352 MiB); the admission refusals in its tail are **open** | one shard at its share (about 1,250 tenants) | yes / no / no | K | a realtime change; lane B's open loop |
| 7 | Write-to-frame latency under ordinary load | G2 | **answered at 5k**: last-socket p95 569 ms (5k findings) | 1k–3k tenants with proportional shards | yes / yes / no | K | a realtime or write-path change |
| 8 | Nominal ordinary service at 10k | G3 | **open** | the full 10k case, once per frozen candidate | yes / yes / yes | P | each candidate freeze |
| 9 | Isolation and authorization under load | G1 | **answered on kind**: access witness passes before and after load | 200 tenants | no / no / no | K | an authorization or isolation change |
| 10 | Recovery of a role during ordinary traffic | G1, G5 | **answered on kind**: container kill passed twice | 200 tenants | realtime kill only / evaluator kill only / no | K | a lifecycle or ownership change |
| 11 | History depth: do per-request work and the hot memory set stay fixed as history grows to 3–6 years? | G2, G4, G5 | **open** (lane D); the whole-history `dbsize` statistic is removed by [dbsize-out-of-multitenant-initial](multitenancy-decisions.md#dbsize-out-of-multitenant-initial), not measured; maintainer planning input 2026-11-27: 30–50 % of sites carry 3–6 years and are expected to migrate and perform well | 100 tenants, 30–50 % deep; buffers touched per operation at 2 days vs 6 years; memory-limited PostgreSQL at the production data-to-RAM ratio | no / evaluator rows only / no | W | a storage, read-path or import change |
| 12 | PostgreSQL WAL, checkpoints and block-read time at 10k | G3 | 5k measured: WAL peak 12.34 GiB; block read 0.823 ms vs the 0.50 ms planning target (a signal, not a gate); 10k **open** | ordinary load at 5k, extrapolate; 10k inside row 8 | yes / yes / with row 8 | P | a write-path or storage change |
| 13 | Device-status seal cost | G4 | **answered**: 100 tenants, 32–37 s | the bytes seed | no / no / no | W | a seal change |
| 14 | Simultaneous reconnect | G1, G3 | **open** | one shard share, `simultaneous-reconnect` scenario | yes / no / no | K | a realtime change |
| 15 | A migrating cohort loads its history while the rest of the roster is served: do served tenants keep G1 and G2? | G1, G2, G5 | **open** | 200–1k served tenants with ordinary load; a cohort of 3–6 year sites loaded through the move loader; served-tenant latency and deadline misses during the load | no / yes / no | K | a loader, import or storage change |
| 16 | Follower fan-out: about 1,600 tenant connectors (`lib/tenant-connector`) polling legacy sites and writing through v1 REST | G1, G3, G5 | **open** | connectors against synthetic legacy sources at their share; API, evaluator and PostgreSQL cost per connector | no / yes / no | K | a connector or write-path change |

## Applying the evidence

For a migration, measure uploader cadence and connector polling separately. The 10% connector share in C5(5) is an explicit fixture assumption. A count of provisioned tenant environments cannot establish the number of active connectors or the source mix. For a cost estimate, apply the measured per-operation costs to the assumed mix and compare the prediction to the campaign result. Report the miss and refit. [C5(2–5)](contracts.md#c5-capacity-latency) · [Production planning](production-critical-path.md#where-provider-experience-changes-the-decisions)

The [November 27 question map and scheduling notes](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/454705a16c/docs/30-design/tenancy/capacity-question-map.md) retain the original test venues, group assignments, 0.50 ms block-read planning signal and matched-cloud comparison ruling. For current sequencing see [Programme status](../../00-overview/PROGRAMME-STATUS.md).
