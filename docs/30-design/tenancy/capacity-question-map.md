# Capacity question map

*2026-11-27, reviewed by the maintainer. One row per question the multitenant capacity work must answer,
the goal it serves, whether it is answered, and the smallest test that answers it. Built from the lane A
preparation audit (local `HANDOFF-prep-audit-20261127.md`, section 5) and the decisions in force. Figures
are quoted from the sources named; nothing here was re-measured.*

## How to use it

- **Pick the smallest test that answers the question.** A run that answers no open row is not scheduled.
  ([run-profiles-by-question](multitenancy-decisions.md#run-profiles-by-question))
- **An answered row is not re-run** unless a change named in its *reopens on* column lands. That is the
  rule that stops churn: say which change moved the answer, or leave it closed.
- **Rows in the same group run concurrently.** Group W runs on the workstation now, K on kind or the
  prepaid workers, P on the paid cluster once per frozen candidate.
- Results are signals, not gates, except correctness and safety
  ([performance-signals-not-gates](multitenancy-decisions.md#performance-signals-not-gates),
  no invented gates). Status words: **answered** (measured, source given), **open**, **in a lane**.

## Goals

| id | goal | decision |
|---|---|---|
| G1 | Correctness and safety stay strict: tenant isolation, authorization, the 120 s clinical deadline from acceptance | [outcome-evaluator-gate](multitenancy-decisions.md#outcome-evaluator-gate), [deadline-from-acceptance](multitenancy-decisions.md#deadline-from-acceptance) |
| G2 | Write-to-output latency: p95 within 30 s at expected load; about 1 s stretch | [latency-objectives](multitenancy-decisions.md#latency-objectives) |
| G3 | Target ladder: headroom ratio, then 1,000–3,000 tenants per host, then 10,000 per host | [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) |
| G4 | Storage cost per tenant-day, reported as a signal; one lean multitenant layout | [one-multitenant-layout](multitenancy-decisions.md#one-multitenant-layout) |
| G5 | Recovery: restore, backlog and catch-up behave as a recovery workload | [nominal-clinical-write-age](multitenancy-decisions.md#nominal-clinical-write-age) |
| G6 | Testing velocity: preparation in minutes, not hours | [fixture-files-per-catalogue](multitenancy-decisions.md#fixture-files-per-catalogue) |

## Questions

| # | question | goal | status | smallest test | sockets / catch-up / 10k | group | reopens on |
|---|---|---|---|---|---|---|---|
| 1 | Lean vs document read latency (REST, v3, evaluator window) | G2, G4 | **answered** on the lean freeze `22642341a`: treatments window 7.1/13.1 ms p50/p95 typed vs 315/533 ms via the view (execution-log 2026-11-26) | 100 tenants × 14 d, one PostgreSQL 16 container | no / no / no | W | a storage layout or read-path change |
| 2 | Bytes per tenant-day | G4 | **answered**: 1.575 MB per tenant-day current; lean entries 386 B/row, treatments 554 (execution-log 2026-11-25, 2026-11-26) | same seed, `bytes-on-seed.sh` | no / no / no | W | a storage layout change |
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

## Priority for the legacy move (2026-11-27)

The goal is moving tenant-per-pod sites to multitenant ([legacy migration roadmap](legacy-migration-roadmap-2026-11-27.md)). Open rows in order: **11** (history depth), **5** (catch-up under backlog), **15** (cohort load under ordinary load), **16** (follower fan-out), then **8** (the paid 10k), which measures headroom at 2× and never holds up a migration wave. Rows 4, 6, 7, 12 and 14 follow as capacity work.

## Concurrency plan

| group | rows | where | can start |
|---|---|---|---|
| W | 1, 2, 11, 13 (and 3 in lane F) | workstation PostgreSQL containers; each run owns its container | now; only 11 is open |
| K | 4, 5 (per slice), 6, 7, 9, 10, 14, 15, 16 | kind (200–1k) or the prepaid workers (1k–3k); one owner per worker pair | 4 in lane B now; 6, 14 after lane B's open loop; 5 after lane F's restore |
| P | 3 (one restore), 8, 12, 5 (scaling) | one paid campaign per frozen candidate, every stage rehearsed on kind first | after lanes F and B join and a candidate freezes |

## Maintainer rulings (2026-11-27)

- **Matched 1k p95 cloud run: dropped.** Row 1 is answered on the workstation; hardware effects come from
  row 8's 10k run. ([p95-matched-cloud-dropped](multitenancy-decisions.md#p95-matched-cloud-dropped))
- **Row 12's 0.50 ms block-read figure stays a planning target and a signal, not a gate.**

## Open points for the maintainer

- None at the moment. Row 11 carries the history-depth planning input.
