**Draft PR: multitenant preview, implementation and acceptance.** The preview is off by default. Single-site OIDC sign-in is opt-in (`ENABLE=oidc`). The branch contains `official/dev` `79144cbd0`. A single-site MongoDB install does not run the preview code. A few changes on this branch are visible to a single site; see [Scope and limits](#scope-and-limits).

## What the preview is

`nightscout multitenant <roles>` serves separate processes that share PostgreSQL behind row-level security. Each tenant's data key is in Vault Transit, reached through a Vault Agent sidecar. Tenant signing keys derive in process from one deployment secret.

- `api`: DATA, through the existing v1/v2/v3 handlers. It is the only writer of tenant data. Each write marks the tenant pending in the same transaction, then hints the owning evaluator; a slow sweep recovers missed hints.
- `evaluator`: alarms and derived output, in K slices with static hash ownership. One writer per tenant is held by an owner lock. A slice that loses that lock exits, and the platform restarts it.
- `realtime`: sockets, in K slices. It builds frames from a window read and writes nothing; every socket write is forwarded to `api`.
- `tenant-admin`: the owner's management listener.
- `admin`: the operator's plane, including a versioned operator REST API for provisioning.
- `vcpool`: the Nightscout connector pool.

Roles can share a process, but never a listener. Tenants and aliases live in a PostgreSQL registry. Each tenant has its own authority, settings, write clock and lifecycle. Restore, export and deletion are per tenant, and other tenants keep running.

Deployment lives in [nightscout-deploy](https://github.com/nightscout/nightscout-deploy): a one-host Compose tree and a Kubernetes binding with per-role workloads, a migration Job before serving, and 1k and 3k tiers.

## Who can do what

| Credential | Authority |
|---|---|
| Tenant `API_SECRET` (root) | Same as a single site: all data, subjects, roles and the admin tools page. It can't remove a site's last owner, and it can't make itself an owner. |
| Subject with `admin:api:subjects:*` / `admin:api:roles:*` | The admin tools, with its own token, as on a single site. |
| Owner | Site settings within the operator's limits, export and deletion requests, pause and unpause. |
| Operator | Provisioning, suspend, deletion execution, assisted ownership changes, infrastructure. |

## Tenant activity

- **Paused:** uploads are stored. Viewing is refused (423 `TENANT_PAUSED`), sockets are disconnected, and the evaluator stops, so no alarms are computed or delivered. On unpause the evaluator recomputes from current data before it publishes anything.
- **Suspended:** everything is refused (423 `TENANT_SUSPENDED`) and sockets are disconnected.
- **Deletion:** a deletion request pauses the site, cancelling restores its previous state, and the operator's execution suspends it. Restore and restart preserve the state.

## Batches on this branch

| Batch | Head | Adds |
|---|---|---|
| Restore and Compose reference | `ed2ced00` | Tenant-local insertion order and same-ID logical restore with history convergence. A separate-process operation cohort. A runnable one-host Compose preview. |
| M6a | `dc795bd1` | Owner and OIDC sign-in (nine-stage native matrix) and the internal service API contracts. |
| M6b | `b70ad83f` | Ownership operations, 30-day key retention and destruction, single-site OIDC provisioning, listener composition. |
| 2026-11-10 | `16a1fc2d` | Internal listener, admin role, pause and suspend, alarm repeat on the heartbeat, plugin settings. |
| 2026-11-11 | `0392acf9` | Pools, bounded startup and readiness, restore fence, write clock, change-driven realtime and evaluator, connector pool. |
| 2026-11-12 to 2026-12-02 | `366fc1b83` | See below. (`624dc585`, pushed 2026-11-28, was an intermediate head of this batch.) |

The batch to `366fc1b83` adds:

- **Storage.** One PostgreSQL layout per collection, with typed entries and treatments. Device status is a two-tier stream per tenant: hot rows edited in place, and sealed tenant-days rewritten whole by a seal job. View reads use one explicit total order with `_id` as the tie key. The row-size trigger and duplicate indexes are removed.
- **Writes.** Entries and treatments arrays are written in chunks. A partial commit answers `STORAGE_COMMIT_UNKNOWN`; device status stays one transaction. The tenant write clock is held for a bounded number of statements. Re-sends match `official/dev` (a key that reaches two live rows updates the earliest; a re-send that reaches a soft-deleted row no longer answers 500). `WRITE_*` settings run at their 16.0.0 defaults.
- **Evaluator.** Each slice keeps every owned tenant's window resident (`NS_EVALUATOR_RESIDENT_MAX` bounds memory). Completion is one conditional update against the versions read. The dataloader merge is linear (BF-246). Changing evaluator K is one apply: the new set waits unready (`EVALUATOR_MIXED_LAYOUT_REFUSED`) until the old set is gone.
- **Realtime.** Frames and alarms are delivered independently. A restarted slice primes its tenants without a per-tenant authorization call. It admits sockets for tenants already primed, and answers `REALTIME_NOT_READY` for the rest. Restore, role and datastore invalidation close the transport, and the stock client reconnects.
- **Registry and provisioning.** A tenant registry in PostgreSQL, with bulk provisioning on the operator API; a static tenant list is no longer accepted. Per-tenant archive import from a single-site MongoDB (`lib/legacy-move`), with refused records listed. The connector's first poll starts at its resume point.
- **Startup and outages.** A migration Job plus a schema-version check replace the start-up screens that refused for reasons other than a product property. Boot waits for PostgreSQL, unready and retrying. Every authority 503 carries `Retry-After`, and a sealed Vault is a retryable unavailable. Migration load grants are narrowed to the reads and inserts the load needs, and device-status partitions belong to a device-status owner role.
- **Metrics.** Opt-in Prometheus `/metrics` on an internal port, multitenant roles only, with no tenant-id labels.

## Acceptance of `366fc1b83`

| Check | Result |
|---|---|
| Full suite on the round freeze `6c3856a75` | core unit 4,663 passing, 0 failing; integration 3,765 passing, 0 failing; Kubernetes checks 71 passing, 5 skipped. |
| Merges after the freeze, to `366fc1b83` | Affected tests and the targeted lab or drill for each merge; no second full-suite run. |
| Up to date with `dev` | Contains `official/dev` `79144cbd0`, the current `dev` head on 2026-12-03. |
| 3,000 tenants on Kubernetes (deploy `e2aa1bc`, evaluator K 6, realtime K 3), one run | All six capacity gates pass: 70,103 of 70,103 accepted writes stored; clinical output within 120 s of acceptance in the steady window; no wrong or foreign-scope output; no cross-tenant access; datastore healthy; no failed completion in the steady window. |
| Same run, steady-window figures | Evaluator output p95 356 ms, max 2.8 s. Socket frame p50 247 ms, p95 2.67 s, max 10.1 s. HTTP reads of the same output, max 11.0 s. |
| Same run, planned rolling restart (reported, not gated) | api 0–17.7 s; evaluator output max 24.2 s; post-restore catch-up alarms 299 of 299 on time. A restarted realtime slice took 220–355 s to prime about 1,000 tenants. Socket viewers of that slice waited up to about 4–6 min, while HTTP stayed current (at most 6.7 s). |
| Fixture restore for that run | 3,000 tenants, 39.9 M documents, loaded in 3,075 s. |

The run's result follows the current gate definitions: capacity and latency are judged on the steady window, and operational events (planned restart, K change, restore and its catch-up) are reported. The scorer in use when the run finished also gated the restart segment, and it recorded a FAIL on the socket delays above. Pending cases are not passes.

## Scope and limits

- **One run, one size.** The 3,000-tenant result is a single run. 1,000 and 10,000 tenants have not been run on this head.
- **Realtime restart recovery** at about 1,000 tenants per slice is reported and accepted for now; a fix is not started. During a slice restart, HTTP stays current and sockets catch up when priming reaches the tenant.
- **Single-site visible changes.** The branch carries a few changes outside the preview that a single site can see, for example `UPLOAD_BODY_LIMIT` (default 50mb, BF-241) and keeping a client-sent `utcOffset` on entries and device status. The inventory of these changes is not finished.
- **Not a merge candidate.** This branch is not cut into a reviewable commit series for `dev`. That waits until the multitenant requirements have repeatable evidence.
- **Out of scope:** dynamic membership, multi-host restore and high availability.
- **No release claim.** No dev merge, operator release or default enablement is claimed.

## Records

- [Component contracts](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/contracts.md) (C5 holds the capacity gates) and [decisions in force](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/decisions-in-force.md)
- [Execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/execution-log.md) (round 6 and the 3,000-tenant run: the 2026-12-03 rows)
- Earlier acceptance records: [`0392acf9`](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/reports/tenancy/batch-join-2026-11-11/0392acf9-acceptance/README.md), [`16a1fc2d`](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/reports/tenancy/batch-join-2026-11-10/16a1fc2d-acceptance/README.md)
- [Runtime topology](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/runtime-topology.md), [owner authority](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/owner-authority.md), [tenant activity](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/tenant-admission-and-activity.md)
