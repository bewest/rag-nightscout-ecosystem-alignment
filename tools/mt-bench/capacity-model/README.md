# Capacity model as data (multitenant, round 5), 2026-11-30

Local and untracked. Capacity, density, K and cost questions are answered by editing inputs, not code. Nothing here is a
gate. Every output is a predicted signal (C5(1)–(2)). The only gate remains the 120 s clinical deadline, which the model
can represent only as saturation (utilisation ≥ 1 means the backlog grows without bound).

**Heads confirmed (`git rev-parse`, 2026-11-30):**
- alignment `5f3bffdec1` (contains `583b2a12ec`);
- harness `claude/round5-setup-20261130` = `824ec1d37e`.

**Measuring:** no container was started, no PostgreSQL ran and the local mongod was not touched. All inputs are retained
output, read-only.

## Layout

| path | what |
|---|---|
| `inputs/cost-table.yaml` | Cost per operation class × role: CPU ms, PG pages and calls, WAL bytes, memory per resident/watched/active tenant, connections per process, latency parameters, sizing targets. Every entry carries its source and confidence. |
| `inputs/fitted-k4r2.json` | Measured coefficients. `scripts/fit_k4.py` regenerates them from a receipt; they are merged over the cost table. |
| `inputs/statement-map.yaml` | Rules that map a `pg_stat_statements` row (role + text) to an operation class. Used to refit. |
| `inputs/overlays/*.yaml` | Read-derived deltas per lane: `round5-freeze` (A4, B2, E2, A3, the recommission index, the follower arm), `ev`, `n1-debounce`, `gf`, `do-checkpoint30`. Drop an overlay to get the "without \<lane\>" row. |
| `inputs/mixes/*.yaml` | Per-tenant rates per operation class per client family, plus the tier of each class (from `operations`). `k4-looping-v2` holds the realized K4 rates (measured). `provisional-production` holds **assumed** rates and is the slot for WM's sourced file. |
| `inputs/nodes-do.yaml` | Node types, $/h and platform class. Three prices are measured (`doctl`, 2026-11-29). The others are assumed linear in vCPU. |
| `scenarios/*.yaml` | Questions. Each one is a list of `include` files, a `topology`, a `question` and an optional `sweep`. |
| `scripts/capmodel.py` | The evaluator: `predict`, `k-for-n`, `density`, `db-bind`, and `sweep` (with `double-from-previous`). |
| `scripts/extract_k4.py`, `stmt_window.py` | Build a receipt: in-window driver rates and per-class statement costs per point. |
| `scripts/fit_k4.py`, `backtest.py` | Refit the coefficients, and run the leave-one-point-out back-test. |
| `observations/` | The K4 receipt: `k4r2-drivers.json` and `k4r2-statements-inwindow.json`. |
| `out/` | Every scenario as `.txt` and `.json`, the back-test, and the K5 table. |

Run, for example:
- `python3 scripts/capmodel.py scenarios/q-3k-paid.yaml`
- add `--set topology.tenants=4000 --set mix.peakFactor=2` to override inputs
- add `--json` for machine output.

## Model, and what it assumes

**Stage 1: mix to drivers** (fleet rates per second).
- For each family: its tenants × its rate per hour ÷ 3600 × the peak factor. These are summed into `writes`, `reads` and
  `http`.
- `authChecks` = http + rechecks, where rechecks = watched ÷ 30 s (`protocol.js:28`).
- Evaluator cycles = writes × 0.92 + time-only cycles. The time-only rate is fitted as 9.6/h per resident plus 6.5/h per
  active tenant. Time-only cycles do not scale with the peak factor.
- Self-checks = residents ÷ 3600. After A4, realtime also runs a self-check per watched tenant.
- Realtime reads = writes of watched tenants × reads per write: 0.91 in K4, 1.0 with N1 at 250 ms.
- Every owned tenant is resident (C8(1)). Shard imbalance is 1.04 (K4: 1,036/1,000).

**Stage 2: drivers to resources.**
- Role cores = base × processes + Σ(rate × ms) × the platform factor.
- PG pages = Σ(rate × pages per class) × 1.23. The 1.23 is blks_hit over attributed statement pages: autovacuum,
  catalog, and statements outside the sampler's top 400.
- PG cores = 26 µs/page + 177 µs/call.
- WAL = Σ class WAL × 1.09, the ratio of LSN bytes to statement bytes.
- Scheduler scans grow with K × active tenants (review C G1).
- A saturated realtime slice does only as much work as ELU 0.9 allows. Its reads and rechecks coalesce, as K4 measured.

**Latency.**
- Each Node process is one server, its event loop: u = cores ÷ (CPU per ELU), with 1.48 for the evaluator and 1.18 for
  realtime (both measured) and 1.2 for the api (assumed).
- Base formula, M/M/1: p95 = ln 20 · S / (1 − u).
- **Evaluator, round 4 (FIFO and oldest-first waves):** p95 = a · (R/1000)^b / (1 − u)^n, with a = 0.24 s and n = 4.6
  fitted on 12 K4 slices, and b = 0.64 (K4 M4, round 3, assumed to transfer). The exponent n stands in for the waves of
  time-only cycles. It is not a queueing law.
- **Evaluator with EV:** an M/G/1 non-preemptive priority queue for write-driven cycles:
  p95 = s95 + 3 · u · S̄ · (1 + cs²)/2 ÷ (1 − u_writes), with s95 = 0.25 s and S̄ = 85 ms (review B §2a, measured) and
  cs² = 2 (assumed).
- **Frame:** p95 = [evaluator mean, if the evaluator sends the hint] + flush 0.1 + debounce × burst share
  + ln 20 · S_read / (1 − u_rt) + delivery 0.05 (assumed).
- **PostgreSQL:** the M/M/c wait (Sakasegawa), Wq = S ρ^(√(2(c+1))−1) / (c(1−ρ)) per statement, added to T2.
- Assumptions throughout: Poisson arrivals, except where the calibrated exponent absorbs burstiness; one hash-uniform
  slice; no GC stall term, except as measured in s95; CPU ∝ work at a fixed platform factor.

**Sizing.**
- T1 holds at planned peak (nominal × peak factor) with ELU ≤ 0.8, T1 p95 ≤ 2 s at peak and ≤ 1 s at nominal. T2 is the
  same, and T3 is ≤ 5 s / 10 s.
- `k-for-n` finds the smallest K per role and api replica count that keeps every ratio of that role ≤ 1.
- The binding report lists each resource as a fraction of its limit. The largest is the first to bind.
- Cost:
  - pods are packed first-fit decreasing at peak CPU (within 0.8) and memory × 1.15 into the chosen app node;
  - at least 2 app nodes;
  - PostgreSQL gets the smallest candidate node (C5(6): its own node).

## 1. Back-test on K4 (leave one point out; core `e0faa2301`, kind 16 cores; `out/backtest-k4.txt`)

For each held-out point, the coefficients are refitted on the other two points. Attempt 2's slices join the latency fit,
except when the 1,000 point is held out. Two modes are reported:
- **A**: the held-out point's measured driver rates. This tests the cost table.
- **B**: the K4 mix × the held-out topology. This tests the model end to end.

| role | quantities | median abs. error A / B | max A / B |
|---|---|---|---|
| api | CPU, working set | 7 % / 9 % | 17 % / 17 % |
| evaluator resources | CPU, ELU, memory | 6 % / 2 % | 14 % / 7 % |
| **evaluator latency** | write → output p95 | **112 % / 82 %** | 175 % / 119 % (−23 % to +119 % in B) |
| postgres | pages, CPU, WAL | 4 % / 6 % | 8 % / 13 % |
| realtime resources | CPU, working set | 9 % / 12 % | 28 % / 28 % |
| realtime saturation | saturated or not (B only) | 2 of 3 correct | 1,000 point is a false alarm |

Realtime, point by point:
- Held out 1,000: the model, fitted on the two saturated points, predicts demand ELU just above 0.9; measured was 0.81.
- Held out 2,000 and 2,690: saturation is predicted correctly.
- From K4 the per-read and per-socket split is not identifiable: at two of three points realtime was saturated, and
  review C A3 makes the same point.

Readings:
- The resource side converges: within ±15 %, except the realtime working set.
- Evaluator p95 does not converge. The latency is set by waves of due work (review B), not by utilisation, and three
  ELU levels cannot pin the exponent. EV replaces that mechanism, so K5 refits the latency model from scratch.

Cross-round check (K4 step 4, already recorded): the round-3 fit predicted round-4 evaluator ELU and CPU within 10 %, and
missed PG ×2.5–4.7, api +27–93 % and realtime ×1.7–3.7. The per-class cost table here replaces those per-role slopes.

## 2. Pre-registered K5 predictions (READ-DERIVED; signals, not gates)

Setup:
- delta topology: evaluator K = 4, realtime K = 2, api 2; kind with 16 cores;
- the K4 mix plus R5-X's 1.5 % edits;
- overlays: round-5 freeze + EV + N1 / 250 ms + GF + DO.

The load is the run's own (no peak factor). Source: `scenarios/k5-predictions.yaml`, `out/k5-predictions-table.md`.

| point | eval cores/pod | eval ELU | write→output p95 s | eval GiB/pod | rt cores/pod | rt ELU | frame p95 s | rt GiB/pod | api cores | PG pages/s | PG cores | WAL MB/active tenant-day |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1,000 + 300 | 0.31 | 0.21 | 0.34 | 4.3 | 0.19 | 0.16 | 0.20 | 2.2 | 0.42 | 16.9k | 1.01 | 11.0 |
| 2,000 + 300 | 0.44 | 0.30 | 0.39 | 4.3 | 0.32 | 0.27 | 0.21 | 4.0 | 0.54 | 24.4k | 1.44 | 10.1 |
| **2,690 + 300** | **0.53** | **0.36** | **0.43** | **4.3** | **0.41** | **0.35** | **0.22** | **5.3** | **0.62** | **29.6k** | **1.73** | **9.8** |
| L3: half topology (K 2 / 1 / api 1), half load (1,345 + 150), 3k fixture | 0.63 | 0.42 | 0.46 | 7.1 | 0.41 | 0.35 | 0.22 | 5.3 | 0.31 | 15.9k | 0.94 | 10.7 |
| L3 on a 1.5k-provisioned fixture | 0.53 | 0.36 | 0.43 | 4.3 | 0.41 | 0.35 | 0.22 | 5.3 | 0.31 | 14.7k | 0.87 | 9.9 |
| 2,690 without EV | same | same | **1.77** | | | | | | | | | |
| 2,690 without N1 / 250 ms | | | 0.43 | | 0.40 | 0.34 | **0.36** | | | | | |
| 2,690 with WM classes at provisional rates | | | | | | | | | 0.64 | 30.2k | 1.76 | |

**Weak scaling (L3/L2, per-slice evaluator ELU, L2 ÷ L3):**
- **0.86** on the same 3k fixture. All 3,000 tenants stay resident on half the slices, so time-only cycles per slice
  double.
- **1.00** on a 1.5k fixture.

**Against the K5 draft brief:**
- Evaluator memory matches (4.3 against 4.4 GiB).
- Realtime CPU is higher: 0.41 per slice, against ≤ 0.25. The reason is that the K4 per-socket term (36 µs/s per socket,
  fitted) is carried over.
- PG is higher: 29.6k against 23k pages/s, and 1.73 against 1.3 cores.
- WAL is lower: 9.8 against 13 MB, because the DO overlay halves clinical FPIs (read-derived).

**What would change the paid sizing:**
- realtime CPU per socket;
- the evaluator p95 law under EV;
- the platform factor, which no measurement covers.

## 3. Answers (round-5 delta costs, read-derived; DOKS g- nodes at an ASSUMED platform factor of 1.5; peak 1.5 assumed)

| question | answer (scenario) |
|---|---|
| **3k paid readiness run** (K5 mix, 2,990 active, at peak) | K_eval 4, K_rt 2, api 2.<br>The first to bind is evaluator ELU at peak, 0.87 of its 0.8 limit.<br>PG: 3.5 cores at peak on a g-8.<br>Cost: 2 × g-8 app + g-8 PG = **$1.125/h**, plus the s-8 driver = $1.27/h; on g-16 app nodes, $1.875/h. (`q-3k-paid`) |
| **3k production** (provisional mix, all active) | K_eval 3 (1,040 residents/slice), K_rt 1, api 2.<br>Evaluator ELU at peak 0.68 (0.85 of limit).<br>PG 2.9 cores at peak, which fits a g-4 at 0.91 of limit.<br>Cost: 2 × g-8 + g-4 = **$0.94/h, $684/month, $0.23 per tenant-month**. |
| **Max density per slice for T1 at peak** | Evaluator: **1,198 tenants/slice** with EV, bound by ELU at peak, at both 3k and 10k. Without EV: 526, bound by p95 at nominal.<br>Realtime: ≥ 3,000 tenants/slice at 3k; **7,470** at 10k, bound by ELU (0.3 watched share assumed). (`q-density`) |
| **K needed for N** | 3k: K_eval 3, K_rt 1.<br>5k: K_eval 5, K_rt 1, api 2.<br>10k: K_eval 9, K_rt 2, api 4. (`q-5k-10k`, `k-for-n`) |
| **Where the database binds** | PG CPU at peak is the first PG limit; connections stay below the 400 assumed.<br>g-8 PG: binds at **~7k tenants** (6.8 cores).<br>g-16 PG: binds at **~14k** (13.8 cores; 282 connections). (`q-db-bind`) |
| **5k → 10k with K doubled** | 10k at K_eval 10, K_rt 2, api 4 fits: evaluator ELU 0.68 and T1 1.07 s at peak.<br>PG must move from g-8 to g-16: 9.8 cores at peak, 0.61 of the node.<br>PG 112k pages/s at peak; WAL 93.5 GB/day at peak.<br>Cost: 2 × g-16 + g-16 PG = $2.25/h, $0.16 per tenant-month. |

**First binding resource:**
- **At 3k:** the evaluator slice's event loop at peak, ELU 0.8. PostgreSQL holds 3–4× headroom on a g-8.
- **At 10k:** still the evaluator slice, at 1,198 tenants/slice, which K absorbs. The vertical limit is PostgreSQL CPU
  (g-8 binds at ~7k).
- Realtime memory (4 MiB per watched tenant, read-derived) reaches 6.5 GiB per pod at 10k with K_rt 2. Within the g-16
  node it does not bind.

## 4. Composability: what needs config today, what needs code

**Config only (today):**
- N, active share, residents, K per role, api replicas, node types and prices, the platform factor;
- mix rates, families, peak factor, watched share, sockets, burst share;
- lane overlays on or off, every unit cost, the targets and headroom;
- sweeps, including "N and K doubled";
- every question in §3.

**Code needed:**
1. **Refit from any K receipt.** `extract_k4.py` hard-codes K4's paths. The harness `statement_sampler.py` lacks
   `wal_bytes`, `wal_fpi` and `rows` (WV's sampler has them), so WAL per class cannot be refitted from a harness receipt.
2. **Resident limit and eviction (C8(4)/(5)).** There is no rebuild-per-miss term. Add `residentShare` and a full-read
   cost per evicted upload. This is small: one driver and one class.
3. **Evaluator latency under EV.** Refitting s95, S̄ and cs² needs M1 split by dispatch kind and the queue wait (EV
   metrics) in the receipt.
4. **Realtime per-read and per-socket split.** This needs K5's realtime CPU-per-read signal together with sockets per
   slice. It is config once measured.
5. **Platform factor.** Only a paid point measures it. It stays assumed until then.
6. **Per-route costs.** The model averages reads and writes per class. Splitting them, for example the
   3,574-page generic select (G9), needs a finer statement map: data only.

**Smallest harness change (proposal):**
- **Land** `tools/mt-bench/capacity-model/` holding:
  - `inputs/` and `scenarios/` as here;
  - `capmodel.py`;
  - `fit.py`, generalised from `fit_k4.py`;
  - `statement-map.yaml`.
- **Mixes:** WM's workload file under `tools/mt-bench/kubernetes/workloads/`, read through a key map (family →
  `mix.families`, class → `operations`). The `perHour` and `label` fields here are WM's sourced/assumed labels.
- **Add `receipt_drivers.py`**, modelled on `extract_k4.py`. Per point it reads:
  - `statement_window` output;
  - the lab TSDB, through `case_observer.LocalPrometheus`;
  - cAdvisor (`cluster-tsdb.tar`);
  - `wal-lsn.jsonl`.

  It writes `drivers.json` into the K receipt.
- **One SQL edit:** add `s.wal_bytes, s.wal_fpi, s.rows` to `statement_sampler.QUERY`.
- **One case field:** `capacityModel: {scenario, overlays}`. Render writes the pre-registered prediction; scoring writes
  the prediction error per role as a convergence signal (C7(6)). It is never a gate.

A Sonnet follow-up can implement this as specified.

## Limitations

- **Every round-5 figure is read-derived.** Each overlay row names its lane lab.
- **The provisional mix is assumed in full.**
- **The platform factor (1.5 for DOKS g-) and the peak factor (1.5) are assumed.** The 3k and 10k dollars scale with
  both.
- **K4 is one head, one host and three points**, with realtime saturated at two of them.
- **WAL is at `wal_level` minimal.** Replica WAL is not modelled.
- **PG memory is held at 5.2 GiB.** That is K4's 1k-tier working set; deep-history buffer needs are not modelled.
- **Evaluator CPU has no per-resident GC term.** Base CPU is fitted at ~1,000 residents per slice. The L3 3k-fixture row
  (1,560 per slice) is an extrapolation.
- **Statement attribution:**
  - the `postgres` role is the instrument and is excluded;
  - the class map is by text prefix (see `statement-map.yaml`);
  - the G1 sweep and the B2-removed `min(work_due_at)` are separate classes.
