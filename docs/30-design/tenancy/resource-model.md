# Multitenant resource model: sizing and cost from the 3k, 5k and 10k runs

*Living operator- and contributor-facing reference sheet, not a contract (maintainer, 2026-12-18). Written 2026-12-04 by
lane RESOURCE-MODEL from evidence already collected; no run was made for it. Its figures predate the cut series and the
stock image ([C7(12)](contracts.md#c7-12-serving-image)); it is refreshed from the stock-image paid 3k confirm and the
series soak once both report. Contract rules it applies are
[C5(3)](contracts.md#c5-capacity-latency) (sizing rule, PostgreSQL node clause) and C5(6) (deployment shape). Every
figure carries a label: **M** measured (run and n given), **R** read-derived (computed from measured figures or read
from a source), **E** extrapolated beyond the measured points.*

## 1. What an operator plans with

One PostgreSQL primary on its own node, application roles on `g-8vcpu-32gb` nodes (the deploy's `appNodeSize`), the
deploy's tier K, and C5(3)'s headroom: planned peak = 1.5 × steady, at most 0.8 of the node's vCPU. Application nodes
are the most of four counts: CPU at planned peak within 0.8 of allocatable, measured working set within 0.8, and the
deploy's memory and CPU requests within 0.9 of allocatable (a packing allowance, **assumption**).
Prices are `doctl compute size list` on 2026-12-04 (monthly price, the provider's cap of 672 h). The volume is the
deploy's C5(6) claim at $0.10/GiB-month, plus one load balancer at $12/month (both **R**, public prices).

| tier (roster) | load assumed | app nodes | app memory GiB, working set / requests | K evaluator / realtime, api pods | PostgreSQL node | PG cores steady / planned peak, share of vCPU | PG memory need | volume | $/h | $/month | $ per tenant-month | tightest resource |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1k (**E**) | 900 served, 11 writes/s, 2.3k sockets | 2 | 12.5 / 19.9 | 2 / 5, 2 | g-4vcpu-16gb | 1.7 / 2.5, 0.63 | 3–6 GiB | 110 GiB | 0.97 | 653 | 0.65 | PostgreSQL CPU, 0.79 of the margin |
| 3k (**R**, at a measured point) | 2,700 served, 32 writes/s, 7.0k sockets | 3 | 34.3 / 55.9 | 6 / 13, 3 | g-8vcpu-32gb | 3.0 / 4.5, 0.57 | 4–13 GiB | 300 GiB | 1.56 | 1,050 | 0.35 | app memory requests, 0.73 |
| 5k (**R**) | 4,500 served, 53 writes/s, 11.7k sockets | 4 | 56.2 / 91.4 | 9 / 21, 4 | m-8vcpu-64gb | 4.0–4.4 / 5.9–6.6, **0.74–0.82** | 6–21 GiB | 490 GiB | 2.08 | 1,405 | 0.28 | **PostgreSQL CPU, 0.93–1.03 of the margin** |
| 10k (**R**) | 9,000 served, 106 writes/s, 23.4k sockets | 8 | 114.5 / 182.7 | 17 / 42, 7 | m-16vcpu-128gb | 7.0–7.8 / 10.5–11.6, 0.65–0.73 | 9–39 GiB | 980 GiB | 4.15 | 2,798 | 0.28 | PostgreSQL CPU, 0.91 of the margin; app memory requests 0.89 |
| 20k (**E**) | 18,000 served, 212 writes/s, 46.8k sockets | 15 | 244.4 / 377.8 | 34 / 83, 13 | g-32vcpu-128gb | 14.5 / 21.8, 0.68 | 16–75 GiB | 1,850 GiB | 7.39 | 4,985 | 0.25 | app memory requests, 0.98 |

How to read it:

- **api memory follows the roster, on every api pod** (recomputed 2026-12-05, lane API-MEMORY-SIZING): 245 + 0.148 MiB
  per tenant (§3), because each pod caches a service for every tenant it meets and the edge sends every tenant to every
  pod. Planned per pod: 393 MiB (1k), 689 (3k), 985 (5k), 1,725 (10k), 3,205 (20k); it was a fixed 1,011 MiB working
  set and 1,408 Mi request (as authored in the runs). The deploy request now follows the same line (branch
  `claude/api-memory-sizing-20261205`, in nightscout-deploy `main` at `3b11335`, read 2026-12-18). Node counts are unchanged from 1k to 10k; 20k needs one more node.
  The 20k row is also above core's api tenant cache cap (10,000 per pod, `NS_POOL_API_TENANT_CACHE_MAX`): at the
  default the cache evicts and rebuilds instead of growing, so that row assumes the cap is raised (**R**).
- **Load per tenant** is the runs' nominal mix, taken at its highest across the three points (**M**): 11.8 writes/s and
  33.8 api requests/s per 1,000 served, 2.60 sockets and 0.867 watched tenants per served tenant, 10 % followers
  (C5(5)). An operator whose clients upload more often scales writes and evaluator CPU with it.
- **PostgreSQL CPU** uses an envelope that lies above every measured point: 1.0 + 0.75 cores per 1,000 served.
  The 5k and 10k runs alone give 0.93 + 0.673 per 1,000 (Xeon 6248, n = 1 each); where the two differ the table gives
  both. PG-SCALE 2C's 10k replay on the slow class (Xeon 8168) gave 6.5–8.5 cores steady, inside the envelope.
- **PostgreSQL memory need** is a range, not a measurement: shared buffers for the recent window clients read (2 days
  low, 14 days high, at C5(6)'s 263.8 kB per tenant-day), 3 MiB per backend and 2 GiB fixed (**R**). Memory never
  sized a node in any run (§4).
- **The 3k, 5k and 10k rows sit at measured points** but are not measured deployments of those tiers: the 5k point ran
  on the 10k fleet and roster (K 17/42, 7 api pods, 32 GB shared buffers), and the 3k run had 2 api pods on 4 nodes.
  The 1k and 20k rows are extrapolations.
- **Cheaper, if the binding's requests followed the measured fits** (§3) at 1.25 × the working set: 2 / 2 / 3 / 6 / 12
  application nodes. That saves one node at 3k and 5k, two at 10k and three at 20k, about $0.04–0.08 per
  tenant-month. A `g-16vcpu-64gb` PostgreSQL node ($504 against $672/month) also holds 10k's measured working set and
  the 14-day memory bound if shared_buffers drops to 16 GB, but production-age memory is unmeasured (§5 gap 2).

## 2. Per-role figures, steady window (measured)

Sources: `kubectl top pods --containers` samples every 15 s (metrics-server working set and CPU, summed per role per
sample), and the in-cluster Prometheus snapshot of each run (process RSS of the Node roles, `postgres_exporter`,
`pg_stat_io`). Socket-edge, connector, edge and PostgreSQL are not scraped for RSS. All n = 1 per point.

| point | run | window | served / roster | candidate |
|---|---|---|---|---|
| 3k | r6c3k fixed candidate, rescored | 590 s, cut at the rolling restart, cohort load inside; 40 samples | 2,690 / 3,010 | core `f23a03408` |
| 5k | ladder r2, point `active-4500` | 720 s; 48 samples | 4,500 / 10,000 | core `f23a03408`, deploy `0f00ddd` |
| 10k | ladder 10k rerun | 600 s; 40 samples | 8,990 / 9,990 | as 5k |
| 3k d | paid run d (earlier candidate, realtime K 3) | 589 s; 39 samples | 2,690 / 3,010 | earlier |

| role | point | pods | CPU cores p50 / p95 / max | working set GiB p95 / max | RSS GiB p95 / max | per pod WS MiB mean / max |
|---|---|---|---|---|---|---|
| api | 3k | 2 | 0.78 / 3.02 / 3.27 | 1.38 / 1.39 | 1.44 / 1.55 | 595 / 782 |
| api | 5k | 7 | 1.67 / 2.08 / 2.48 | 4.30 / 4.41 | 4.59 / 4.68 | 523 / 735 |
| api | 10k | 7 | 2.76 / 3.22 / 3.80 | 6.05 / 6.21 | 6.25 / 6.46 | 708 / 1011 |
| realtime | 3k | 13 | 2.27 / 2.78 / 3.00 | 16.73 / 16.96 | 16.82 / 17.11 | 1250 / 1598 |
| realtime | 5k | 42 | 4.34 / 4.84 / 5.36 | 32.24 / 32.40 | 33.58 / 33.81 | 775 / 1041 |
| realtime | 10k | 42 | 7.26 / 8.89 / 12.44 | 51.15 / 52.83 | 51.77 / 53.25 | 1207 / 1581 |
| realtime | 3k d | 3 | 3.81 / 4.77 / 5.10 | 11.83 / 11.92 | 11.58 / 11.64 | 3983 / 4126 |
| evaluator | 3k | 6 | 2.90 / 3.32 / 3.67 | 15.17 / 15.20 | 15.04 / 15.06 | 2574 / 2643 |
| evaluator | 5k | 17 | 5.90 / 6.86 / 7.69 | 49.71 / 49.73 | 49.16 / 49.18 | 2979 / 3248 |
| evaluator | 10k | 17 | 8.72 / 9.67 / 9.89 | 48.76 / 48.77 | 48.22 / 48.23 | 2920 / 3169 |
| socket-edge | 3k | 13 | 0.09 / 0.10 / 0.12 | 0.48 / 0.48 | not scraped | 37 / 43 |
| socket-edge | 5k | 16 | 0.14 / 0.15 / 0.17 | 0.65 / 0.66 | not scraped | 41 / 47 |
| socket-edge | 10k | 16 | 0.25 / 0.30 / 0.30 | 0.86 / 0.87 | not scraped | 54 / 58 |
| connector | 3k | 1 | 0.04 / 0.11 / 0.21 | 0.19 / 0.19 | not scraped | 174 / 198 |
| connector | 5k | 1 | 0.09 / 0.21 / 0.23 | 0.23 / 0.23 | not scraped | 226 / 235 |
| connector | 10k | 1 | 0.08 / 0.14 / 0.15 | 0.27 / 0.28 | not scraped | 256 / 282 |
| edge (nginx) | 3k | 1 | 0.04 / 0.05 / 0.10 | 0.25 / 0.25 | not scraped | 252 / 253 |
| edge (nginx) | 5k | 1 | 0.08 / 0.08 / 0.08 | 0.37 / 0.37 | not scraped | 382 / 383 |
| edge (nginx) | 10k | 1 | 0.17 / 0.18 / 0.18 | 0.69 / 0.69 | not scraped | 703 / 704 |
| postgres | 3k | 1 | 2.94 / 3.58 / 3.88 | 6.35 / 6.39 | not scraped | 6347 / 6539 |
| postgres | 5k | 1 | 3.96 / 4.63 / 4.92 | 38.40 / 38.42 | not scraped | 38999 / 39343 |
| postgres | 10k | 1 | 6.98 / 7.64 / 7.72 | 28.78 / 28.83 | not scraped | 28832 / 29522 |
| postgres | 3k d | 1 | 1.71 / 2.41 / 2.52 | 6.03 / 6.11 | not scraped | 5957 / 6257 |

| PostgreSQL, steady window | 3k | 5k | 10k | 3k d |
|---|---|---|---|---|
| node, CPU | g-8vcpu-32gb, Xeon 8168 | m-16vcpu-128gb, Xeon 6248 | m-16vcpu-128gb, Xeon 6248 | g-8vcpu-32gb, Xeon 8358 |
| shared_buffers / max_connections | 4 GB / 1,072 | 32 GB / 2,154 | 32 GB / 2,154 | 4 GB / 588 |
| database size GiB | 14.6 | 26.1 | 26.2 | 14.6 |
| shared_buffers hit ratio | 0.99508 | 0.99984 | 0.99977 | 0.99411 |
| block hits / s | 50,023 | 96,430 | 153,526 | 45,768 |
| block reads / s from the OS | 247.2 | 15.7 | 35.2 | 271.0 |
| mean read time, client backends (ms, `pg_stat_io`) | 0.091 | 0.458 | 0.919 | 0.059 |
| buffer evictions by client backends, in window | 150,992 | 0 | 0 | 161,932 |
| buffers written by the checkpointer, in window | 15,044 | 167,633 | 0 | 4,955 |
| WAL bytes / s (LSN difference) | 408,728 | 793,449 | 2,192,262 | 327,607 |
| temp bytes | 0 | 0 | 0 | 0 |
| connections total p50 / max | 279 / 303 | 734 / 780 | 861 / 893 | 188 / 213 |
| connections active p50 / p95 / max | 4 / 8 / 10 | 6 / 11 / 13 | 7 / 11 / 14 | 2 / 5 / 6 |
| transactions / s | 1,465 | 2,685 | 4,454 | 1,387 |
| statements / s (client counters) | 3,947 | 7,081 | 12,132 | 3,803 |

The api rows are not warm: each window starts within about 10 minutes of load on fresh pods, and an api pod's tenant
cache takes about an hour to fill (§3). In the 10k rolling-restart run the same 7 pods reached 1,576 MiB mean (largest
1,712) after an hour (**M**).

Requests against use (signals, not gates): at 10k the evaluator used at most 3,169 MiB of a 4,938 Mi request and
realtime 1,581 of 2,100 Mi; V8 heap peaked at 2,762 MiB (evaluator, 0.44 of its 6,222 MiB ceiling) and 1,372 MiB
(realtime, 0.32 of 4,288). Three small roles run above their requests: socket-edge 54–58 MiB against 26 Mi, the
connector pool 256–282 MiB against 128 Mi, and the edge nginx 0.17 cores and 703 MiB against 1 m and 3 Mi (**M**).

## 3. Fitted relationships

Least squares over the measured points; n is points, not repeats (each point is n = 1).

| quantity | driver | fit | n, fit quality | shape |
|---|---|---|---|---|
| realtime working set per pod | watched tenants per pod | 365 + 4.66 MiB × watched | 4 (93–777 per pod), r² 0.9995 | **linear** over an 8× range (the binding plans 400 + 5.7) |
| evaluator working set per pod | residents per pod | 481 + 4.28 MiB × residents | 5 (206–588), r² 0.978 | **linear** (the binding plans 1,483 + 4.97) |
| evaluator CPU | residents R and writes/s W | 0.244 mcores × R + 0.065 cores × W | 3, two drivers, residuals −6 %, 0, +1 % | **linear in two drivers**: at 5k the evaluator held the 10k roster and used 5.9 cores for 53 writes/s |
| realtime CPU | watched (equivalently sockets) | 0.47 + 0.90 mcores × watched | 3, r² 0.988 | about linear; per-slice and per-tenant cost cannot be separated (K changed with load) |
| api CPU | api requests/s | 0.17 + 11.1 ms × requests/s | 3, r² 0.967 | about linear; 11–14 ms CPU per request |
| api working set per pod, once warm | tenants on the roster (every pod meets every active tenant) | 245 + 0.148 MiB × tenants | 2 warmed points, n = 1 each (see below) | **linear** (two points); fills over about 1 h of load |
| socket-edge CPU, memory | sockets | 0.03 + 9.4 µcores per socket; 27 + 0.018 MiB per socket per pod | 3, r² 0.999 | linear, small |
| edge nginx CPU, memory | sockets | 7.7 µcores and 28 KiB per socket, + 59 MiB | 3, r² 1.000 | linear; one pod carries every socket |
| connector | — | 0.08–0.15 cores, 0.19–0.28 GiB | 3 | flat: its load is the connector fixture, not the roster |
| PostgreSQL CPU | served tenants | 0.93 + 0.673 cores per 1,000 (6248 pair); 1.13 + 0.648 (all three, mixed classes) | 2–3 | **about linear**, as PG-SCALE 2C found on the 8168 (3.13 → 6.48 for 2×). CPU per statement differs by class: 0.75 ms (8168, 3k), 0.56–0.58 (6248), 0.45 (8358, run d) |
| PostgreSQL backends | api + realtime + evaluator pods | 55 + 11.2 per pod | 4, r² 0.975 | follows the pod count, not tenants; 7–14 active of 860 at 10k |
| PostgreSQL transactions/s | served tenants | 392 + 0.46 per tenant | 3, r² 0.982 | linear |
| PostgreSQL WAL per served tenant-day | — | 13.1 (3k), 15.2 (5k), 21.1 MB (10k) | 3 | **the data cannot tell** whether it rises: 10k restored from a snapshot, so its window carried the first-write full-page images after the restore's checkpoint (195k in 600 s) |

**api working set (lane API-MEMORY-SIZING, 2026-12-05).** The §2 windows found no driver (r² 0.07) because they caught
api pods 10 minutes into load, before their tenant caches filled. Each api pod keeps one service per tenant it meets
(core `lib/server/serve/api-tenant-cache.js`), built part by part as routes reach the tenant; the edge has one api
upstream with no affinity, so every pod meets every active tenant (**R**, lane API-HEAP). Two warmed points, n = 1 each:
bm10kd2's 7 api pods at 8,990 tenants met, metrics-server working set 1,576 MiB mean over 22:10–22:27Z after about 1 h of
steady load (476 samples, largest 1,712; old space levelled at about 1,066 MiB) (**M**), and soak s6's 2 pods at 200
tenants after 20 h, process RSS 275 MiB, used for the working set, which was not scraped (**M**, RSS for working set
**R**). The line through them is 245 + 0.148 MiB per tenant, about 155 kB. Old space alone grows 122 kB per tenant
under the runs' route mix; a tenant with every storage port and collection built costs 193–194 kB (lab, **M**), so a
mix that reaches every route for every tenant would plan about 1.9 GB of old space per pod at 10k (**R**). Two points
cannot separate the load's share of the base from the tenants' share.

**api p99, 80 → 224 ms from 5k to 10k (read-derived, not diagnosed).** On the same 7 api pods, requests per pod rose
1.47× and event-loop utilization from 0.18–0.22 to 0.27–0.42. The client-measured mean statement time for the api
role rose from 1.38 to 2.12 ms, with 23 → 27 statements per request, about +25 ms per request before any queueing;
PostgreSQL ran 4.0 → 7.0 cores of 16. Event-loop lag p99 stayed at or below 67 ms and GC below 1 % of time. The
tail rose on every route and every pod; the busiest pod (25.5k requests, 1.66× the least) had the highest p99 (372 ms).
The rise is consistent with statement latency times statements per request, plus per-pod queueing under uneven
balancing, and not with one saturated resource. The data cannot separate the two. p99 here falls in a 100–250 ms
histogram bucket, so it is interpolated. At 3k the api p99 was 2.9 s in the steady window, on two api pods: the per-minute p99 reached 2.1–4.6 s in four
of nine minutes, three of them during or just after the cohort load (read-derived from the per-minute series).

## 4. PostgreSQL memory

- **At 10k the working set stayed inside the request without the page cache:** 28.8 GiB p95 of the 64 GiB request
  (0.45) and 0.23 of the node. The whole database (26.2 GiB) fitted in 32 GB of shared buffers: hit ratio 0.99977,
  no evictions, no temp bytes (**M**). The 5k point's 38.4 GiB is the same server after a fresh restore, with the
  restore's pages still resident; it is not a need.
- **At 3k the page cache carried part of the reads:** 6.35–6.54 GiB of an 8 GiB request (0.79–0.82). The 14.6 GiB
  database did not fit the 4 GB shared buffers: about 151k evictions in 590 s and 247 block reads/s at 0.09 ms mean,
  which is page-cache speed. The node's 32 GB held the database, so about 0.5 % of block accesses were served by the
  page cache and none, by latency, from the volume (**R**).
- **Reads at 10k mostly did not go to disk:** 35 block reads/s (about 0.28 MB/s) at 0.92 ms mean, 0.023 % of
  accesses. Their latency says they came from the volume: pages not yet read since the snapshot restore. No node disk
  metrics were collected, so this is read-derived from `pg_stat_io` timing.
- **Predicted need under C5(3) headroom:** at fixture scale, 10k needs about 36 GiB (28.8 / 0.8) and 20k about 72 GiB
  (database and backends doubled; **E**). At production age the database grows to about 0.96 TB at 10k after
  12 months (C5(6) projection). Memory then depends on how many recent days clients read: 9–39 GiB at 10k and
  16–75 GiB at 20k for 2–14 days (**R**). The 10k node (128 GB) holds either end; the 20k row's 128 GB node holds
  the 14-day bound inside 0.8.
- **Memory clause:** the data supports keeping memory out of node sizing at fixture scale, now measured at 10k. It
  does not support a production-age clause: the hot set at production age is unmeasured (§5 gap 2). Proposed
  amendment to C5(3)'s PostgreSQL clause (basis only, the rule is unchanged): replace "Memory does not size the node
  at fixture scale" with "Memory does not size the node at fixture scale (10k: working set 0.45 of the request, all
  of the database in shared buffers; 3k: 0.79–0.82 of the request, page cache serving 0.5 % of block accesses); at
  production age it is open." Deploy refit, not a contract change: `postgresPerConnectionMiB` 2 → 3, the 10k
  residual (28.8 GiB working set − 26.2 GiB database) over about 870 backends (**R**).

## 5. What the model cannot say, and the smallest test for each

Ranked by effect on an operator's sizing decision.

1. **PostgreSQL CPU on the slow class at 5k.** The 5k tier's node (8 vCPU) is at 0.74 (measured line) to 0.82
   (envelope) at planned peak; PostgreSQL ran on a Xeon 6248 at 5k and 10k, and on an 8168 only at 3k with a cohort
   load inside the window. This decides `m-8vcpu-64gb` ($336/month) against `g-16vcpu-64gb` ($504). Smallest test:
   read the PostgreSQL CPU and statement rate from the running 10k day-2 case, and its node's CPU model
   (no spend); if that node is not an 8168, one PG-SCALE replay at 5k on an 8168 node (about 1 h, paid).
2. **Production-age hot set.** Every run's database fitted in RAM. This decides the PostgreSQL family (m- or g-) at
   10k and 20k, about $168/month at 10k. Smallest test: one `pg_buffercache` read by relation and partition age
   during the next paid steady window, or a workstation lab on the L-DEEP fixture with shared buffers below the
   projected 14-day set (no spend).
3. **Application requests versus use.** The binding's realtime and evaluator memory rules plan 1.6× the measured
   working set, and app memory requests are the tightest app resource at every tier from 3k (1k: CPU requests). Refitting to measured × 1.25
   saves one to three nodes per tier. Smallest step: a deploy refit from §3 and one kind check (no run).
4. **20k connections.** About 1,500 backends at the 20k tier, and twice that at its K-change ceiling. PG-SCALE saw
   lock-manager contention only near saturation. Smallest test: a PG-SCALE replay at 20k on a 32-vCPU node (paid,
   about 1 h), when 20k is planned.
5. **CPU fits rest on three points with K and roster changing between them,** and the 5k watched count is
   derived from its sockets. CPU never binds the app tier. Smallest test: the 10k day-2 case as a fourth point
   (no spend).
6. **api p99 cause** (§3). Smallest test: the day-2 case read per pod; if p99 follows requests per pod, a 10k point
   with 10 api pods decides the api count.
7. **Steady WAL at 10k** (FPI-inflated after the restore). It sizes the WAL term of the volume and backup egress.
   Smallest test: WAL per tenant-day after the day-2 case's first checkpoint (no spend).
8. **api per-tenant cost** (§3): every api pod pays 0.148 MiB for every tenant on the roster. The coefficient
   shrinks if api stops building storage ports per tenant: ports differ between tenants only in environment and
   bus, and they carry about 168 of the 193 kB of a fully built tenant (lab, **M**). That is a separate maintainer
   decision, not in this model. Smallest step after it: the same warmed-pod reading in the next 10k run.
9. **Small roles above their requests** (socket-edge, connector, edge nginx). They do not change node counts. Smallest step: deploy
   request refit.

## 6. Method

- Steady windows from each run's k-receipt (`signals.window`) or, for the 5k point, its `window.json`; per-role
  sums per 15 s sample from `observer/samples.jsonl`; a local, network-less Prometheus (the binding's image) on each
  `metrics-tsdb.tar`; WAL from the receipt's LSN difference (5k: `wal-lsn.jsonl`, 70 samples).
- Raw outputs and the scripts stay outside Git (retained evidence: lane RESOURCE-MODEL, 2026-12-04).
- The api working-set line and the recomputed tier rows (app memory, nodes, cost, tightest resource) come from lane
  API-MEMORY-SIZING (2026-12-05): the 10k rolling-restart run's observer samples, the soak s6 heap series, and the
  RESOURCE-MODEL sizing script with only the api terms changed (retained evidence: lane API-MEMORY-SIZING).
