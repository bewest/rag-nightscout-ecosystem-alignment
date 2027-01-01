# Multitenant operations runbook, warm-up plan and migration-rule transition

*Living contributor- and operator-facing draft. Procedures are read-derived from the [component contracts](contracts.md). The November 23 synthetic recovery drill retains its original scope. The alert names below come from deploy `claude/deploy-readiness-20261215` (`observability/alerts/multitenant.rules.yml`, checked against core `79a96ca3a`). [Programme status](../../00-overview/PROGRAMME-STATUS.md) links the accepted deployment evidence.*

Operator-facing safety note: Nightscout is a secondary display. Operators must tell people who rely on
alarms that during any restart, failover or restore on this page alarms and displayed values can be late
or missing, and that their own device alarms remain the primary protection. This page gives no advice on
an individual's treatment.

## Reading the signals

| Question | Metric (core `lib/metrics/index.js`, `NS_METRICS=true`) |
|---|---|
| How long from an accepted write to a durable evaluator completion? | `nightscout_evaluator_completion_lag_seconds` (histogram, per slice) |
| Is work waiting? | `nightscout_evaluator_pending_oldest_age_seconds`, `nightscout_evaluator_pending_tenants`, `nightscout_evaluator_queued_cycles` |
| Is the evaluator warm? | `nightscout_evaluator_resident_tenants` against `nightscout_evaluator_tenants` (warm when resident reaches the owned count, or `NS_EVALUATOR_RESIDENT_MAX` when that bounds it) |
| Is realtime keeping up? | `nightscout_realtime_frame_lag_seconds`, `nightscout_realtime_pending_oldest_age_seconds` |
| Is the api refusing? | `nightscout_storage_refusals_total` by `code` (`STORAGE_BUSY`, `STORAGE_TIMEOUT`, `STORAGE_UNAVAILABLE`) |
| Is a process saturated? | `nodejs_eventloop_utilization_histogram`; live heap against the C5(3) two-thirds margin (`NightscoutHeapAboveSizingMargin`, `nodejs_heap_size_used_bytes`) |
| Does the PostgreSQL node still hold its tenants? | PostgreSQL CPU against 0.8 of the node's vCPU (`PostgresCpuAbovePlanningMargin`, cAdvisor) |
| Are process clocks trustworthy? | `nightscout_db_clock_offset_seconds`, `nightscout_stage_lag_negative_total` |

Health endpoints on each role's private listener: `/healthz/live`, `/healthz/ready`, plus
`/healthz/datastore`, `/healthz/schema` and `/healthz/isolation`. A role is ready when its own
dependencies are up and tenants warm afterwards ([readiness-serve-then-warm](multitenancy-decisions.md#readiness-serve-then-warm)).
"Ready" therefore does not mean "every tenant is warm" for the evaluator and realtime. The api holds no per-tenant
state (C7(12) X-1 removed its tenant cache), so a ready api serves every tenant alike.

## Planned restart and K change

API replicas handle equivalent requests. For API rollouts use a RollingUpdate Deployment, at least two replicas and a PodDisruptionBudget. With `maxUnavailable: 0`, the manifest gives the pod a short serving interval in `preStop` for endpoint propagation. On SIGTERM the API closes its listener, finishes in-flight requests, closes idle keep-alives and exits by its deadline. The termination grace covers both intervals. Report refused requests and uncertain writes through the rollout. [C5(1,6)](contracts.md#c5-capacity-latency)

Evaluator and realtime have independent slice counts, K. For a K change, restart the affected role with all ordinals and routes using the same assignment. A same-K replacement can proceed one ordinal at a time, paced by warm-up. A change of slice *rule* (`sha256-range-v1` today) requires all roles to adopt the new rule together at a planned restart; a role refuses to run against a different running rule. [C2(1,7)](contracts.md#c2-evaluator-realtime) · [C3, slice rule](contracts.md#c3-storage-catalogue) · [C7(9)](contracts.md#c7-round-process)

1. Schedule the maintenance window and tell affected people that displayed values and alarms can be late or missing.
2. Record pending age, tenant residency, refusals and the follower paths enabled for the deployment.
3. Restart the role and check readiness. Follow [warm-up after restart](#warm-up-after-restart).
4. Observe evaluator completion, each enabled follower path and the return to the usual backlog and stage latency. Report the restart as its own segment. C5(1) applies during recovery as well as steady service.

**Measured** (K=2 evaluator, 1,000 tenants under load, execution log 2026-11-22): both pods deleted at
once were Ready 9.2 s later, nothing completed over 120 s, the largest window lag was 80 s, and the
backlog returned to baseline about 228 s after the delete; about 1.3% of completions were lost against
an unrestarted control. That run establishes recovery behavior on its recorded inputs. Size a different workload from its own restart evidence.

## Realtime rolling restart

Operator-facing caveat: during a realtime rolling restart the followers of the slice that is restarting get no new
readings and no alarms from Nightscout until their connection is back, for a minute or more per slice; tell people to
rely on their own device's display and alarms while it runs. HTTP reads and uploads stay current.

A StatefulSet rolling update replaces one slice at a time and moves on when the new pod is ready (settle 10 s after
listening once every reconnecting tenant holds a first read, or the 90 s priming bound). Expected length is about
realtime K × 65–90 s. **Measured:** 850.7 s at 3k with K 13 (E2 run, core `79a96ca3a`, 2026-12-14; frame max 48.1 s,
606 probes, 0 late); 2,852.5 s at 10k with K 42 (2026-12-04; step median 67.9 s, max 86.6 s; frame p99 about 8.3 s).
Neither run delivered a frame past 120 s. Procedure: deploy `operator/runbooks/realtime-rolling-restart.md`. Never
restart all slices at once (all six at 3k failed C5(1) at 204 s, R6-RTREADY). [C5(3,6)](contracts.md#c5-capacity-latency)

## Node loss

Node loss is the platform's concern and is reported, not gated ([C5(6)](contracts.md#c5-capacity-latency)).
A node hosting an api or realtime pod: Kubernetes reschedules; the api holds no tenant state, so a replacement
serves every tenant at once. An evaluator ordinal (StatefulSet pod) returns with the same ordinal and so the same
tenants; its tenants have no evaluator until it is Ready and then warm lazily. Measured platform timeline (one-node
pool, n = 1, C5(6)): NotReady 51 s, Node deleted 61 s, replacement Ready 114 s after the droplet was deleted, plus
the slice's priming. The alert is `NightscoutRoleDown`.

1. Identify the lost role from the alert (`workload`, `pod`). Check whether the node also hosted PostgreSQL;
   if so, go to [PostgreSQL restart and failover](#postgresql-restart-and-failover) first.
2. Do not force-delete an evaluator or realtime pod to "speed it up" while its Node object exists: a
   StatefulSet pod is not recreated while its Node exists, which is what keeps one evaluator writer per slice
   (C5(6)). Delete the Node object only once the machine is confirmed gone.
3. Wait for Ready, then follow the warm-up steps. If the node will not return, cordon it, and let the
   StatefulSet reschedule.
4. Record the incident window: `increase(nightscout_evaluator_completion_unobserved_total[...])` should
   be 0 afterwards. A non-zero value means a completion's commit was uncertain and needs a look at that
   slice before it is called recovered.

Node loss of a role is a restart of that role from a clinical point of view; its recovery is reported as the
platform timeline above plus priming, not bounded.

## PostgreSQL restart and failover

[One large PostgreSQL primary on its own node](multitenancy-decisions.md#one-large-postgresql-primary) is the current shape; there is no
automatic failover in the supported shape. Alerts: `PostgresDown`, `PostgresExporterDown`,
`NightscoutStorageUnavailable`, `PostgresRestarted`.

**Planned restart (configuration change, minor upgrade).**
1. Confirm a recent backup exists and was test-restored (see [Restore](#restore)).
2. Restart PostgreSQL. Roles keep running and reconnect in place; the api answers `STORAGE_UNAVAILABLE` /
   `STORAGE_TIMEOUT` (503) and writers retry. Each evaluator loses the session lock that makes it its slice's one
   writer, exits once and is restarted by the platform (decision `datastore-loss-recover-in-place`, amended
   2026-12-02).
3. When `pg_up` returns, watch the refusal rate fall to zero, then the pending age. Expect the warm-up
   pattern in the next section even though no application pod restarted, because caches reload from a
   cold PostgreSQL buffer cache.

**Unplanned loss or failover to a restored copy.**
1. Treat any writes after the last backup or replicated position as possibly lost. Say so to the
   affected people: readings uploaded in that window may need to be uploaded again by the source app.
2. Bring PostgreSQL up from the backup ([Restore](#restore)) or promote a replica, then point the
   roles at it by the platform's usual mechanism.
3. Keep replacement processes from clearing an unresolved operation. Inspect durable lifecycle state before reopening service. If a tenant has an interrupted operation, keep its suspension and use the audited resume/precheck procedure. [Restore and recovery decisions](decisions-in-force.md#restore-and-recovery)

Whether replication lag is bounded is not measured here; `PostgresReplicationLagHigh` exists in the
rules but no replica topology is part of the supported shape yet.

## Restore

Two different operations share the word. **Tenant-local restore** (one tenant's history, through the
lifecycle controller, with other tenants continuing) is specified by
[C6(5–6)](contracts.md#c6-isolation). Suspend the tenant, drain admitted work, replace clinical data under its generation fence, and activate it through the lifecycle controller. Use the supported restore interface for the entire operation. Direct SQL replacement bypasses its protections. Rebuild affected windows on the new generation and advance public history so clients can see corrections and deletions. [Restore and recovery decisions](decisions-in-force.md#restore-and-recovery). **Whole-database restore** (the primary is lost or corrupt) is below.

Whole-installation rollback requires a PostgreSQL backup and the matching Vault state. The
read-derived procedure below follows the [platform backup decision](multitenancy-decisions.md#platform-backup-and-test-fixtures).

1. Close admission and stop all writers, including connectors and admin jobs, before restoring either store. Keep serving roles offline. Tell people alarms are unavailable during recovery.
2. Restore either a physical base backup (`pg_basebackup`, plus WAL if point-in-time recovery is
   wanted) or a logical dump (`pg_restore -j`). A physical backup restores identical bytes, including
   the tenant write clock rows; prefer it for the primary. A logical dump is for moves between
   versions, and requires running `ANALYZE` afterwards.
3. Restore the matching Vault state and verify access to tenant key material. Run the schema check (`/healthz/schema` on a role, or `nightscout migrate check` in the stock image) before
   starting roles.
4. Start the roles after the datastore and schema are ready. Each role checks its own dependencies and warms tenants in the background. [C2(7)](contracts.md#c2-evaluator-realtime)
5. Check isolation, the tenant census and client readback across the rollback point. History-forward correction applies to same-ID logical tenant restore. Physical rollback has no demonstrated guarantee for clients whose saved cursors are ahead of the backup.
6. Follow [Warm-up after restart](#warm-up-after-restart). Verify accepted writes, durable evaluator output and the configured follower paths on the recovered deployment, and report any gap since the backup.

Vault and platform secrets are backed up with the database as one unit; a database restore without its key
material cannot serve tenants whose secrets are encrypted ([upgrade precondition](#migration-rule-transition) also
requires a Vault backup). The Kubernetes binding's cold backup takes the PostgreSQL, Vault and provision-state claims
and the deployment Secrets together (deploy `bindings/kubernetes/scripts/cold-backup.js`); the drill is deploy
`operator/drills/k8s-backup-restore.sh` (rehearsed on kind on core `79a96ca3a`, 2026-12-15; a provider run is
proposed) and the Vault steps are deploy `operator/runbooks/vault.md`.

A confirmed tenant deletion is not restored by either operation: its rows are erased and its Vault key destroyed
([tenant-deletion-irreversible](multitenancy-decisions.md#tenant-deletion-irreversible)). A whole-installation
rollback to a backup taken before the deletion brings the tenant back with everyone else's state at that instant.

### Drill, 2026-11-23 (measured, local, synthetic)

PostgreSQL 16.15 in Docker (`lane6-pg`, host port 54160), NVMe workstation disk, nothing else measured
at the same time. **Not the Nightscout schema**: a synthetic table pair (`entries`, `treatments`) keyed by a
tenant id, 1,000 synthetic tenants, 2,000 entries and 200 treatments each (2,000,000 + 200,000 rows,
502 MB database). "Serving" means one range-scan read of each tenant's newest 288 entries returned 288 rows
for all 1,000 tenants; it does not start the application roles, so it excludes role start and warm-up.
Script and output are local: `/mnt/data/nightscout-workspace/artifacts/ops-readiness-20261123/drill/`.

| Step | Logical (`pg_dump -Fd -j4` / `pg_restore -j4`) | Physical (`pg_basebackup -X stream` / start on copy) |
|---|---|---|
| Backup | 1.8 s, 10.6 MB (synthetic filler compresses far better than clinical data) | 1.9 s, 540 MB |
| Restore | 4.6 s, plus `ANALYZE` 0.3 s, plus an empty server start of about 2.3 s | server ready 1.3 s after start (includes a 1 s fixed sleep in the script) |
| All 1,000 tenants answer a read | 0.2 s for the first full pass | 0.2 s for the first full pass |
| Content check | md5 of all entries equal to the source | md5 of all entries equal to the source |

Limits: one run each; sizes are about three orders of magnitude below a 10,000-tenant realistic-history
database; the disk was warm; the readiness poll can answer during the container's first-start
initialisation, so the logical start time is indicative only. These figures show the
procedure works end to end and that the database part is small at this size. They say nothing about
restore time at production size, which should be re-measured on the real node class with a realistic
database before an operator relies on a recovery-time figure.

## Warm-up after restart

A replacement role can be ready while its tenants are warming. The API has no tenant state to warm, the evaluator reloads its owned windows with bounded concurrency, and realtime loads watched tenants. After a database restart, a cold database cache can slow those reads. [C2(7)](contracts.md#c2-evaluator-realtime) · [C8(1–4)](contracts.md#c8-evaluator-memory)

1. Watch resident count per evaluator slice, pending age, datastore health and storage refusals.
2. Observe accepted inputs during recovery. Trace any approaching or missed deadline through durable evaluation and each enabled follower path. A percentile or a ready pod can hide an individual late input. [C5(1–2)](contracts.md#c5-capacity-latency)
3. If pending age keeps rising after residency stabilizes, inspect database waits, per-role CPU and refusals. Repeated restarts repeat the cold work.

### Evaluator lag

Inspect queue depth and cycle cost on the busiest evaluator slice. Compare event-loop utilisation, database waits and the resident count with the model for that workload. Resize K by planned restart when the measured load and recovery evidence support it. [C5(3)](contracts.md#c5-capacity-latency)

### Realtime lag

If frames are late while evaluator completions are timely, inspect the realtime owner for the affected sockets. Measure window-read CPU, watched tenants, sockets, and first-load or recovery reads. Size realtime K independently. Check the API-to-realtime clock hint, the evaluator wake and the five-second fallback with a marked write. [C2(1,5–7)](contracts.md#c2-evaluator-realtime) · [C5(6)](contracts.md#c5-capacity-latency)

### Storage refusals

`STORAGE_BUSY` (checkout: no pooled client): the pool is exhausted; do not add api replicas without
first checking PostgreSQL connection headroom (`PostgresConnectionsNearLimit`). `STORAGE_TIMEOUT`
(statement or clock row lock): look for a long transaction. `STORAGE_UNAVAILABLE`: the database is
suspended or unreachable; go to [PostgreSQL restart and failover](#postgresql-restart-and-failover).

## Warm-up plan

Basis (**measured**, 10k K=20 run, execution log 2026-11-22): durable completions over 120 s were 6.2%
of the run, and 97% of those fell in the first 10 minutes after the restore. The run's case verdict was
UNMEASURED by a harness limit, and the 10,000-tenant figure comes from a reconstructed window, so treat the
97% as indicative. The [November 23 warm-up options](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/454705a16c/docs/30-design/tenancy/operations-runbook.md#warm-up-plan) preserve the assumptions of that comparison. The [synthetic backup/restore drill](#drill-2026-11-23-measured-local-synthetic) describes database readback separately. For a new profile, measure earliest pending work, recovery time and delivery on each enabled path in its own restart segment. The accepted-input deadline continues through warm-up. [C5(1–3)](contracts.md#c5-capacity-latency)

## Migration-rule transition

Migrations are forward-only. The baseline is `migrations/postgres/0001`–`0008`; every later schema change is the next numbered plain SQL migration, tested from the previous catalogue, and nothing is changed in place. `official/dev` `8921ebaa2` holds `0001`–`0010`, and the next change is `0011`. The forward-only rule applies to multitenant PostgreSQL only: going back to an older release means restoring a backup taken before the upgrade. The migration Job runs the stock core image (`nightscout migrate up`), and the roles' schema check runs before serving. The legacy history loader defaults to the stock image's in-process `nightscout load` under the migration login ([C7(12) serving image](contracts.md#c7-12-serving-image)). The November 23 source reading and transition proposal are [retained with their original assumptions](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/454705a16c/docs/30-design/tenancy/operations-runbook.md#migration-rule-transition). [C3(7–8)](contracts.md#c3-storage-catalogue) · [Deployment and startup decisions](decisions-in-force.md#platformapplication-boundary-startup-and-simplification)

Read-derived operational steps for the deployment:

1. Confirm that the backup and matching secret state can be restored, and inspect pending lifecycle operations.
2. Run the migration Job from the stock image of the target version and check the new schema version before rolling the roles. Test each forward migration from the previously released catalogue. For rolling compatibility, add schema before its first use and remove obsolete schema only after the old version has retired. Rehearse an interrupted migration and rollback on the intended binding. [Upgrade decisions](decisions-in-force.md#platformapplication-boundary-startup-and-simplification) [C3(7)](contracts.md#c3-storage-catalogue)
3. Verify tenant health, isolation and client readback after the change. Rebuild synthetic fixtures for the catalogue and use the fixture equivalence and materialization rules for qualification. [C3(8)](contracts.md#c3-storage-catalogue) · [C5(5)](contracts.md#c5-capacity-latency)

## Switching a site from a legacy deployment

Operator-facing caveat: during a switch both the old and the new side can alarm for a few minutes, so a person may
get a duplicate alarm. That is accepted; a missing alarm is not. Tell the people on the site that their own device
alarms remain the primary protection while it runs.

Basis: [roadmap sections 4.6, 4.7 and 4.10](legacy-migration-roadmap-2026-11-27.md) and the row
[switchover-duplicate-not-missing](decisions-in-force.md#switchover-duplicate-not-missing). Each step is one
idempotent call on one tenant, `nightscout admin migrate <step>`, that prints its receipt as one JSON line and exits
non-zero when refused; ordering is this page's job. Three controls stay independent: the tenant's activity
(active, paused, suspended) belongs to the operator and no migration step sets or changes it; the legacy
worker (its Deployment replicas) belongs to the provider; the route (hostname to backend) belongs to the edge.

**Shadow.** `enroll` (provision, import credentials and clinical settings; the tenant starts active), `load` (bulk
history), `follow-on` (the tenant's `vcpool` connector pulls the legacy site). Clients stay on the legacy route, so
only the connector and the comparator reach the shadow tenant, on the internal address. A load whose receipt is not
`ok:true` blocks `delivery-on` and `route-multitenant` ([wave1-clean-sources-only](multitenancy-decisions.md#wave1-clean-sources-only));
fix the listed refusals and load again. Staff-picked sites go first, then waves. A site the provider had stopped
(for example for billing) is suspended by the operator before `route-multitenant`, like any tenant:
`nightscout admin suspend --id <tenant>` (admin API `POST /v1/tenants/{id}/activity/suspend`); the route keeps
clients on the legacy site until then. A suspended tenant's reads and uploads are refused with 423; owners cannot
lift a suspension, and nothing lifts the suspension of a confirmed deletion. (Merged: `a3a130d11` is in `official/dev` `8921ebaa2`.)

**Flip.** Wait for a few hours of clean comparisons before step 1. This is the operator's step, not a setting the
software enforces; a red comparison or an unhealthy component starts the wait again. Step 1's comparison is the
check that blocks a bad switch.
*(Decided 2026-12-31, [switch-stops-on-unclean-comparison](multitenancy-decisions.md#switch-stops-on-unclean-comparison):
`route-multitenant` is to stop when the comparison is red or was never run, unless the operator overrides it
explicitly. Built on `claude/mt-parity-one-20261231` (`314beb4f2`); not in `dev`, not released. A release without it does not enforce this.)*
1. `compare`, which must be clean, with alarm states matching and follower lag low.
2. `delivery-on`. The multitenant side is now active; nothing is routed to it yet.
3. `route-multitenant`, then check that the hostname answers from multitenant.
4. `legacy-inactive`. Both sides may alarm between steps 2 and 4.
5. `follow-off`.

Run `status` between steps: it shows the active side, whether delivery is on for each side, follower lag and the
last comparison, so "delivery on both sides" is visible.

**Rollback**, inside the rollback window (24 to 72 hours): `legacy-active`, `catch-up` (copies multitenant writes
to legacy once), `route-legacy` and check, then `delivery-off`. Rollback ends there; to shadow again run `follow-on`.

**Retire.** After the window, `retire` removes the legacy configuration and data. Check `status` first: the
edge decides where the hostname routes, and `status` flags a route to an inactive legacy side.

**Batches.** Collect tenants into a file, run one step per tenant with `xargs -P N`, read `status --tsv`, validate,
then take the next batch.
