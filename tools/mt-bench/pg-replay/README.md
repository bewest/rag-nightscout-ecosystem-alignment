# pg-replay: PostgreSQL alone at 5k and 10k tenants (PG-SCALE lab)

*Contributor-facing. Tooling for lane PG-SCALE step 2 (design note: local handoff `HANDOFF-PG-SCALE-20261203.md`). It
answers "what database node does 10k need" without running the evaluator, realtime or api: a driver replays the
statements those roles send, at the measured per-tenant rates, against a restored fixture. Synthetic data only.*

## Method

| part | file | what it does |
|---|---|---|
| capture | `capture.cjs`, `capture/` | A Compose lab of the real roles at the core head (run d's app image), every app process preloading `capture.cjs`: each statement node-postgres sends, with its parameters, timing, backend, login and first result row. `capture/apiwork.js` drives every api request shape of looping-v2 and client-mix-v1; `capture/sockets.js` keeps every tenant watched (realtime reads). |
| templates | `templates.py` | Groups the capture into units (one transaction, or one statement outside a transaction) and kinds (same login, same statement texts). Types each parameter: tenant id, storage key, a cell of an earlier statement's first row in the same unit (the optimistic guards), a time (moved to now), or a sample value (tenant ids replaced, embedded ISO times moved, identifiers in INSERTs made fresh). A simple-protocol string ('BEGIN ...;WITH ...;COMMIT', no parameters) is split into its statements for unit edges and class matching and replayed as one string. Lean row label ids become markers resolved per target tenant. The capture stack's `nsdemo_storage_keys` schema is renamed to run d's `nsdemo_storagekeys`. Fits the kinds' rates by weighted non-negative least squares to run d's per-statement calls/s over its steady pieces, so counts per statement class and transaction shape follow the measured run. Reports coverage (share of run d's calls and exec time the kinds reproduce). |
| converge | `converge-db.cjs` | Runs the deploy bootstrap's database step (`ensureDatabase`: grants, column grants, role-scoped pgstream policies, trusted-policy check, deployment verification) once on the restored fixture, as run d's stack did at start. Without it the evaluator's checkpoint writes are refused (commission-local grants only what the restore needs). |
| driver | `driver.cjs`, `resolve.cjs` | Interns the templates' labels for every roster tenant at setup (a running stack's cached label ids), then opens one pool per login (sized from the fitted occupancy, at least the run-d share of 62 backends per 1,000 tenants), pre-warms them, and replays the kinds open loop (Poisson per kind, tenant uniform within the sample's tenant class: deep, looping, cgm-only). Never slows down: a unit that waits for a connection is backlog (start delay). `workers` processes split the tenants. Follow-up statements change rows the replay owns (`resolve.cjs`, tested by `resolve.test.cjs`): a claim, heartbeat or accept of a notification request takes a request this worker inserted (and its tenant) from its own pools, not a sampled captured id; sampled WHERE guards of an UPDATE take the value of the row an earlier statement of the unit read; a notification cycle key is made fresh with the request ids and a later statement of the unit names the same new identifier; the producer's state row is created once per tenant at setup. `zero-rows.py` lists UPDATE and DELETE statements that change rows in run d and none in a replay. Per 10 s and worker: counts, rows, errors by SQLSTATE, client latency histograms per class, start-delay p95, queue, host CPU. |
| observer | `sampler.cjs`, `pgcpu.sh` | Sampler (superuser, one connection): database, WAL, checkpointer, `pg_stat_io`, backends by login/state/wait, ungranted locks every 10 s; all of `pg_stat_statements` every 30 s. `pgcpu.sh` beside postgres: the container's cgroup CPU and the node's `/proc/stat` every 5 s. |
| report | `report.py` | Per point: PostgreSQL cores (mean/p50/p90/max), node busy, WAL and FPI/s, checkpoints timed/requested, block reads/s and ms per read, buffer hit ratio, lock-wait samples, connections, statements per class (calls/s, ms/call, blocks/call, WAL/call) against the reference mix, client p95 per class, start delay, backlog. |
| venue | `k8s/` | One PostgreSQL StatefulSet alone on its node (do-block-storage volume, as run d), a restore Job (fixture image: `commission-local.cjs` + `restore.cjs`, as `fixture-files/restore-local.sh`), and the driver pod with the sampler on the load node. `render.sh` resolves images and the two PostgreSQL settings sets. |

Limits (read-derived): the replay issues the roles' statements, not their client CPU; a kind's inter-statement gaps
are its captured medians (capped at 200 ms); per-tenant rows that only the full product provisioning creates
(settings, activity, authorization) are absent from a `commission-local` database, so those lookups
return no row (the calibration's ms/call for those classes is low partly for this reason); a unit naming several
tenants (a sweep) is replayed with its captured tenant list, so sweep cost does not grow with the roster as it does in
the product; the discovery sweep's rate follows the roster, the product's follows evaluator processes and wakes (`pollIntervalMs` 1000); `notification_work_pending=false` (k660, run d 0.043 rows/call) still changes no row, because its guards name the evaluator's in-memory output and no statement of its unit reads the row; Poisson arrivals, not the upload phase alignment.

## Runbook for phase 2B

The step-by-step runbook (exact commands, case values, images, cost, teardown and stop rules) is
[`RUNBOOK-2B.md`](RUNBOOK-2B.md).
