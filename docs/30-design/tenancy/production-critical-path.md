# From multitenant preview to production

*Contributor- and operator-facing living planning guide. Read-derived from the [component contracts](contracts.md). [Programme status](../../00-overview/PROGRAMME-STATUS.md) owns current qualification; [C7(11)](contracts.md#c7-round-process) closed the design phase and [C7(12)](contracts.md#c7-round-process) governs the cut series ([cut plan](cut-plan.md#the-series-as-opened)).*

Production admission applies to a particular workload, deployment and recovery envelope. Start with [how multitenant Nightscout works](runtime-topology.md) to identify the responsibilities in that envelope.

<a id="immediate-m7-priority"></a>
<a id="workload-and-resource-envelope"></a>
## From a workload to a deployment plan

1. Describe the clients and their demand. Separate active uploaders, upstream connector polling, connected viewers, read request classes and time-driven evaluations. Include retained history depth, a migrating cohort and catch-up after interruption. Label workload assumptions and match the synthetic inputs to those questions. [C4(9)](contracts.md#c4-record-identity-writes) · [C5(4–5)](contracts.md#c5-capacity-latency)
2. Identify the resource each operation uses. Add interchangeable API replicas for request load within the declared database connection budget. Size evaluator slices for resident memory and clinical work, and realtime slices for watched tenants and window-read and socket CPU. Give the PostgreSQL primary dedicated capacity. Change K by planned restart with matching routes. Kubernetes schedules requests, rolls the API and runs migration or maintenance Jobs. Nightscout supplies the tenant binding, durable checkpoint and generation fence those platform operations depend on. [C2(1–7)](contracts.md#c2-evaluator-realtime) · [C5(3,6)](contracts.md#c5-capacity-latency) · [C6(2,5)](contracts.md#c6-isolation)
3. Predict demand from the measured cost and rate of each operation. Compare per-role predictions with the retained run and refit. Size slice density from both hot-path stages at planned peak and recovery after a restart. T1–T4 percentiles describe responsiveness. Apply the 120-second correctness rule to each enabled follower path independently, and check stored writes, accurate and authorized output and datastore health. Missing observations stay UNMEASURED. [C5(1–3)](contracts.md#c5-capacity-latency)
4. Distinguish the questions answered by the readiness case on dedicated resources and the separate benchmark across a K change. The paid 3,000-tenant readiness workload includes follower polling, migrating history and unprimed catch-up on two fresh materializations. The separate benchmark grows from 5,000 to 10,000 with a planned K change. The benchmark measures headroom across slices. The [qualified evidence and outstanding work](../../00-overview/PROGRAMME-STATUS.md) determine which conclusions transfer to the selected deployment. [C5(4–5)](contracts.md#c5-capacity-latency)

### Latency objectives and slice sizing

**Sizing signals.** Report p95 by request class and stage. For uploads, report both acceptance-to-evaluator-output and acceptance-to-delivered-frame. Lost or uncertain accepted writes, late or missing output after drain, wrong, stale or foreign output, isolation or authorization failures, an unhealthy datastore, and an untyped, unknown or hard completion failure are correctness failures. These checks still apply during recovery. [C5(1–4)](contracts.md#c5-capacity-latency)

| Tier | User-visible operation | Nominal p95 | Planned peak p95 |
|---|---|---:|---:|
| T1 hot | Entries, treatments and device-status uploads to evaluator output and delivered frames, socket updates | ≤1 s | ≤2 s |
| T2 common reads | Recent entries and treatments, profile, status, v3 last-modified sync | ≤1 s | ≤2 s |
| T3 occasional | Reports, range reads over days or weeks, edits, deletes and catch-up bursts | ≤5 s | ≤10 s |
| T4 rare | Deep history, restore, rebuild, cold load and slice-count changes | Bounded and reported | Bounded and reported |

Plan tenants per slice at 80% of the largest measured density that meets both T1 stages at planned peak and recovers from the planned restart within 120 seconds. The [communication measurements](evaluator-realtime-communication.md#what-was-measured) illustrate how a fast HTTP read can coexist with a missed socket deadline. [C5(1–4)](contracts.md#c5-capacity-latency)

## The proposed first production boundary

Qualify a bounded deployment of the reusable API, evaluator, realtime, admin and
supporting roles. The [runtime topology](runtime-topology.md) explains their
contracts and scale profiles; the [deployment binding guide](deployment-bindings-and-public-names.md)
explains placement, transport and public access. Colocating roles and scaling them
independently are different configurations of capabilities that still need their
own deployment proof. A role diagram is not a required number of Pods or nodes.

**Recommendation for review:** start with the smallest topology that meets the
chosen workload and outage objectives. A single application host is an option
only when its outage and operator-led recovery are acceptable. Multiple application
nodes, a replicated database or an external secrets service are not automatic
proofs of availability. Specify which dependency or failure domain may be lost,
what continues serving, and what recovery must establish before service resumes.

The adopted nominal topology scales a single primary vertically on a dedicated node. Static tenant slices distribute evaluator and realtime work. More than one deployment database and moves across a fleet remain deferred. The measured envelope needs its actual active population, provisioned roster, history, viewers, hardware and recovery scenario. [Primary placement](multitenancy-decisions.md#one-large-postgresql-primary) · [Static ownership](multitenancy-decisions.md#static-hash-ownership)

## Dependency map

There are two boundaries: learn from a scoped-ready capability, then admit a
coherent deployment. Independent experiments can run before full acceptance;
their results keep their exact scope and cannot substitute for final acceptance.

```mermaid
flowchart TD
  C["Completed capability and explicit question"] --> D["Focused diagnostic on pinned inputs"]
  D --> R["Repair concrete failures and join"]
  R --> F["Series tree equal to the pile, requalified (C7(12))"]
  F --> A["Full applicable functional acceptance"]
  A --> M["Matched capacity and recovery measurements"]
  M --> P["Select deployment profile and operating limits"]
  P --> Q["Deployment trust and recovery qualification"]
  Q --> O["Reviewed release and explicit operator admission"]
  X["Selected candidate’s applicable identity/lifecycle/client scope"] --> F
```

Independent diagnostics can run beside work on other components. Keep measurements with their source, workload and placement. The integrated campaign exercises the series tree, the PR series' final state once it equals the pile, and the pile's evidence carries over to it. [C7(2–4), C7(12)](contracts.md#c7-round-process)

## What blocks the path, and what closes it

These are enduring closure criteria, not a second live task list. Identify each
remaining implementation change in the queue and its exact failing or missing
criterion in the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md). Existing measurements are evidence inputs, not
blanket admission for a changed source or topology. A skipped criterion remains
UNMEASURED.

| Boundary | Design question | Closing evidence and canonical home |
|---|---|---|
| Workload and resource envelope | How much useful work fits, including interference and recovery? | Measure the configured follower paths and evaluator completions alongside stored writes and tenant authority. Compare stage and request-class latency, CPU, memory, pool and lock waits, storage footprint and recovery on the selected topology. [C5(1–6)](contracts.md#c5-capacity-latency) |
| Human identity and owner authority | Does the selected identity provider preserve current tenant authority throughout sessions and streams? | Actual provider/HTTPS login, renewal, logout, revocation and outage behavior, owner settings consumed by roles, legacy-client compatibility and strict audience separation. [Owner authority](owner-authority.md). |
| Provisioning, ingress and secrets | Are storage, authority and keys ready before serving; are private controls actually private? | Operator provisioning and recoverable partial failures; current grants/RLS; TLS/host/selector/client-IP/socket probes; service credential renewal, expiry, revocation and outage/recovery, CA verification/rotation and recoverable Vault unseal custody. A disposable lab bootstrap is not an operator provisioner. Existing Agent proofs retain their scope; the selected deployment needs a [trust record and probes](multitenancy-decisions.md#deployment-admission-probes-and-trust-record). |
| Lifecycle, keys and recovery | Can supported operations finish or stop safely, and can an operator recover? | Provision/pause/suspend/export/delete/ownership, retained-key destruction, production key-custodian responsibilities and artifact fidelity; interrupted restore/upgrade, lost acknowledgement, participant death and dependency/host replacement. Verify the affected tenant and an independent tenant's progress. Use the [operations runbook](operations-runbook.md) and [C6(5–7)](contracts.md#c6-isolation). Safe refusal is distinct from eventual recovery. |
| Connectors and supported clients | Which actual journeys work through the selected ingress and credentials? | Declared collection coverage, independent stored/history outcomes, cadence/retry/revocation and supported credential renewal; required Android and pinned client journeys. Source-pattern replay is distinct from executing a client binary. [C4](contracts.md#c4-record-identity-writes) (the client corpus) and the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) own the supported scope; do not infer an all-client claim or treat an old entries-only run as the latest result. |
| Shared-fault and operating behavior | What happens when bursts or outages affect many tenants together? | Hot tenant, reconnect flood, large history, active-alarm work, backlog, slow/down dependencies, restores/upgrades and storage/backup growth. Measure other-tenant progress and authorized effects while queues fill and recover. [C5(1,2)](contracts.md#c5-capacity-latency). |
| Release and deployment admission | Are the actual source, configuration, image and operational procedure qualified together? | The image qualified is the stock core image, the one operators install ([C7(12) serving image](contracts.md#c7-12-serving-image)). Applicable full/browser/enabled-corpus/native/client acceptance, named pending cases, final prcheck, deployment trust and recovery rehearsal, rollback and explicit operator admission. [C7(11) exit](contracts.md#c7-round-process), [deployment admission decision](multitenancy-decisions.md#deployment-admission-probes-and-trust-record). |

Do not reopen completed capability work merely because this guide names its
production criterion. Conversely, ancestry or an old green report does not prove
new inputs. Reuse evidence through an explicit affected-input assessment and keep
its original source/instrument attribution.

The API owns ordinary clinical writes. Supported maintenance writers participate in the tenant generation fence. Check the database grants, tenant binding and lifecycle transitions with the credentials the deployment supplies. [C2(1)](contracts.md#c2-evaluator-realtime) · [C6(1–6)](contracts.md#c6-isolation)

## Multi-host and HA work that can wait

Deferral depends on the declared deployment profile and recovery objectives, not
on the application being unable to reuse its components at another scale.

| Capability | Can wait when | Required before enabling it |
|---|---|---|
| More API replicas | The current replicas meet measured request load | Budget the additional connections, preserve per-request authority on every replica and measure accepted writes and availability through the standard rolling update. [C5(6)](contracts.md#c5-capacity-latency) |
| Additional evaluator/realtime workers | The qualified worker set meets its measured budget | Static hash assignment, matched edge routing, continuity of effects and recovery after a planned restart. Additional workers distribute ownership; they are not automatically standby failover replicas. |
| Additional application nodes | The selected placement meets the required fault and workload envelope | Verify private reachability, matching slice routes, pod replacement and tenant-local fencing on the selected binding. [Deployment guide](deployment-bindings-and-public-names.md) |
| Automatic failover | Operator-led recovery meets the outage/data-loss objectives | Old-owner exclusion, uncertain commits, dependency/key recovery and measured cutover. Backups and rehearsed restoration remain necessary with or without HA. |
| Fleet placement and tenant migration | Independently provisioned deployments suffice | Durable tenant-to-deployment mapping, compatible target initialization, credential/data/checkpoint handling and a controlled routing cutover. This is a separate design proposal, not a replica-count flag. |
| Transaction-pooling proxy | Direct connection budgets suffice | Re-prove backend identity, RLS/transaction binding, operation lifetimes and recovery. Do not add a proxy to hide multiplied pools without qualifying its semantics. |
| Broker, cache or alternate CDC transport | Current signalling and authoritative-state recovery meet measured needs | A named missing capability or measured cost/lag bottleneck, publication/replay/idempotency and authority contracts, bounded failure/recovery, and a comparative experiment. No product is selected merely by a tenant-count target. |

Live external providers, self-service ownership transfer, first-party owner UI and
richer sharing schedules retain their own adopted scope and decision boundaries.
The [public-name contract](deployment-bindings-and-public-names.md#authenticated-sharing-and-group-policies)
explains authentication, group policy and native credential preservation.

## Prior art from the existing projects

Initialize durable resources before serving. Separate public names from stable tenant identity.
Make ownership, deletion, consent and partial provisioning explicit.
Preserve data and keys independently of compute. Existing per-tenant process designs do not establish shared-role
resource or failure limits.

The [retained November source assessment](../../archive/tenancy/production-path-assessment-2026-11-10.md#prior-art-from-the-existing-projects)
contains commit-pinned node-multienv, roles-gateway and WWW mechanisms, their
original hypotheses and re-proof boundaries. Those source readings are not
measurements of deployed services or security/production approval of those projects.

## Where provider experience changes the decisions

Use aggregate or synthetic descriptions to define representative work and failure
scenarios. Keep private organization names, adoption estimates, real identifiers,
credentials and clinical traces out of public plans and metric labels.

| Input | Design or measurement it informs |
|---|---|
| Active/quiet mix, histories, viewers, uploads, enabled plugins and alarms | Workload families, fixed/marginal resource cost and interference; tenant count alone is insufficient. |
| Common-mode outages and available operator response | Failure domains, redundancy, spare capacity, recovery time and acceptable loss. |
| Restores, key loss, credential expiry and upgrades | Custody, retention, rotation, rehearsal and uncertain-state stop conditions. |
| Alias changes, tenant movement and partial provisioning | Stable identity, routing publication and recoverable reconciliation. |
| Sharing, revocation and support journeys | Current-owner/session proof and separately scoped delegation requirements. |

Estimate the monthly footprint from measured role costs at the stated mix. For storage, measure hot and sealed bytes including indexes on the same documents as single-site MongoDB with Snappy. Compare with the C3 planning budget of 1.2–2× MongoDB volume. Multiply measured bytes per tenant-day by each cohort’s retained tenant-days. Account for WAL, backups, copies and recovery space separately. Apply the deployment’s rates for nodes, disk and network and include operating costs and capacity surviving the declared failure. A per-tenant estimate names its denominator, rates and assumptions. [C3(5)](contracts.md#c3-storage-catalogue) · [C5(2–6)](contracts.md#c5-capacity-latency)

## Retained planning baseline

The [November 8–10 assessment](../../archive/tenancy/production-path-assessment-2026-11-10.md)
preserves the original gap table, topology/HA proposals and source survey from
alignment `8ae6f4a3729548de0c88cc0ee5b3c0aede9aba61`. Its present-tense statuses
belong to that capture. Use this guide for sequencing, runtime topology for
architecture, and the execution log, queue and reports for current state and evidence.
