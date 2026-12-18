# Multitenant runtime topology

*Living contributor and operator reference. The [component contracts](contracts.md) define the design. [Programme status](../../00-overview/PROGRAMME-STATUS.md) tracks qualification and release scope.*

A family running a single Nightscout site keeps its MongoDB store and its in-process display and alarm runtime. Multitenant mode lets many sites share API processes, workers and a PostgreSQL primary. Each site still has its own identity, credentials, records, settings and alarms. The modes share Nightscout handlers and clinical plugins. Compatibility follows the operations clients send and the results they rely on. [Mode comparison](single-and-multitenant-architecture.md#the-two-executable-paths) · [C4(3–8), client writes and reads](contracts.md#c4-record-identity-writes)

## Component inventory and operator-topic readiness

| Component | Owns | When its work grows |
|---|---|---|
| Public API | REST version adapters, current tenant authorization and clinical commits. Forwards post-commit hints to the tenant's workers. | Requests, batch size and concurrent database work. Any equivalent replica can take a request. |
| Evaluator | Assigned tenants' clinical windows, pending and time-driven work, completed outputs and durable alarm requests. | Active writes, due evaluations and the resident set on the busiest slice. |
| Realtime | Assigned tenants' sockets, authorized display windows and deltas, storage events and alarm handoff to viewers. Forwards socket writes and acknowledgements to the API. | Watched tenants, reads per write and connected sockets. |
| Connector pool | Tenant-scoped actors that acquire upstream data and upload through the clinical API. | Configured sources, polling frequency and upstream quotas. |
| Tenant-admin | Authenticated, tenant-bound owner management on a separate listener. | Owner operations. |
| Private admin and maintenance | Operator provisioning, suspend, restore and delete. | The selected operation, its retained history and its recovery requirements. |
| Page server (`ui`) | Each tenant host's browser pages, bundle, static files and translations, rendered from core's own assets. | Page loads; the pages then talk to the API and realtime. |
| Socket edge (`socket-edge`) | Routes a tenant's socket to the realtime slice that owns it, using the same slice mapping as realtime, including during a restart. | Connected and reconnecting sockets. |

The stock core image runs every serving role above as `nightscout multitenant <role>`, applies the migrations and supplies the migration loader's default. The deployment supplies configuration, public routes and the edge, private reachability, the PostgreSQL primary, credentials, and a tooling image built from the stock image for provisioning and lab jobs. [C7(12) serving image](contracts.md#c7-12-serving-image) The registry resolves public names to stable tenant identities. Serving roles check their own dependencies before they become ready. Cold tenant state warms with bounded concurrency. [C2(1–8)](contracts.md#c2-evaluator-realtime) · [C6(1–7)](contracts.md#c6-isolation) · [Roles and listeners](decisions-in-force.md#roles-listeners-and-horizontal-shape)

## From an upload to a follower

**Current contract, including the round-5 delivery changes.** A successful API transaction stores the records, advances the tenant's write clock and marks evaluator work pending. The clock orders changes for v3 history. Event time still describes when the reading or treatment occurred. The pending mark lets the evaluator recover work if a wake-up is lost. [C2(1–3)](contracts.md#c2-evaluator-realtime) · [C4(5–6)](contracts.md#c4-record-identity-writes)

    API commits records, history clock and pending work
      ├─ wake evaluator → read pending work → commit result and next due time
      │                                         └─ eligible alarm → notification handoff
      └─ wake realtime  → read committed window changes → frame to authorized socket

    REST follower polls → API reads authorized output available at request time

The evaluator catches missed wake-ups by sweeping pending work. Realtime coalesces hints per tenant (250 ms wait, five-second maximum), reads the committed window and checks periodically for missed changes. A polling follower can read fresh data even when a socket misses its frame. From acceptance, allow 120 seconds for durable evaluation and independently for each enabled follower path. Observe socket receipt, eligible alarm delivery or provider handoff, and the availability of fresh authorized REST output. Caller polling intervals and onward provider delivery add separate delays. [Communication and recovery](evaluator-realtime-communication.md) · [C2(5–10)](contracts.md#c2-evaluator-realtime) · [C5(1)](contracts.md#c5-capacity-latency)

For a restore, maintenance suspends and drains the affected tenant. The database generation check fences old operations and workers rebuild their windows before serving the new generation. See [database ownership and restore](../../../site/pages/multitenant-database-design.html) and the [operator runbook](operations-runbook.md) for the sequence and precautions.

<a id="tenant-admission-activity-and-restore"></a><a id="one-logical-api-does-not-require-one-listener-or-process"></a>
## Tenant admission, activity and restore

One logical API serves the supported REST versions, and any equivalent replica can handle a request. Each verifies the resolved tenant, the current credential and its permissions. The tenant-admin listener authenticates the separate owner audience. Private operator maintenance has its own reachability and privileges. [C2(1,4,7)](contracts.md#c2-evaluator-realtime) · [C6(1–3,7)](contracts.md#c6-isolation)

Every API replica is restore-aware. A request may be using a tenant while an operator starts a restore. So that a write begun against old data cannot land on its replacement, the write takes the tenant lock, reads the generation and checks it again before commit. A lock-free read takes its data and generation from the same read-only repeatable-read transaction. The operator suspends the tenant, drains, replaces and activates under this fence, and a new generation makes evaluation and display reload their windows. API replicas keep serving other tenants. [C6(5–6)](contracts.md#c6-isolation) · [C2(7,9)](contracts.md#c2-evaluator-realtime) · [C8(1)](contracts.md#c8-evaluator-memory)

<a id="maintenance-safety-is-not-an-activity-policy"></a>

| Activity | What the tenant experiences | Who can change it |
|---|---|---|
| Active | Authorized reads, writes, evaluation and delivery proceed when the tenant and its dependencies are ready. | A newly provisioned tenant has its own activity row. |
| Paused | Uploads continue. Reads and UI access pause (`423 TENANT_PAUSED` for refused reads). Clinical evaluation and alarms stop, and evaluation rebuilds from current data on unpause. An already-running connector keeps ingesting; one started while paused waits for unpause. | An owner can pause or unpause their site. A deletion request also pauses the site. |
| Suspended | Uploads and reads refuse with `423 TENANT_SUSPENDED`. Connected sockets disconnect and tenant data work stops. | Operator. Deletion needs an explicit request and operator confirmation, and is irreversible once confirmed. |

No alarms are computed or delivered while a site is paused, including during the pause that follows a deletion request. Some uploaders treat a refusal as final and drop data sent during suspension; make both effects clear to the people using the site. Cancelling a deletion request restores the previous activity state. A restore preserves current authority and the operator's activity policy. A failure reading one tenant's activity row affects that tenant only; dependency and schema failures keep their own health signals. [Activity and deletion decisions](decisions-in-force.md#tenant-activity-and-deletion-lifecycle) · [C6(5–7)](contracts.md#c6-isolation)

<a id="focused-future-acceptance"></a>The November 10 [activity-eligibility measurements](../../../reports/tenancy/activity-eligibility-2026-11-10/README.md) and the [earlier separate-role restore tests](../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md) name their source versions, exercised paths and independent-tenant controls. The [captured admission guide](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/tenant-admission-and-activity.md) keeps the retired fixed-roster response-drain and invalidation protocol and the first policy test matrix.

## Logical REST cohesion and worker placement

A Service can balance REST requests among equivalent API pods. A socket must reach the realtime process that owns its tenant. The edge and the worker therefore use the same static tenant-to-slice mapping. Each evaluator or realtime StatefulSet ordinal owns one slice for its role. The two roles have independent slice counts (K). A newly provisioned tenant maps to an existing slice. Changing K requires a planned restart and matching routes. The API uses a RollingUpdate Deployment with a disruption budget and a bounded drain on SIGTERM. [C2(1)](contracts.md#c2-evaluator-realtime) · [C5(3,6)](contracts.md#c5-capacity-latency) · [Deployment binding](deployment-bindings-and-public-names.md#what-a-kubernetes-binding-must-preserve)

## Evaluator inspection and workload ownership

Readiness says whether the role can serve. A tenant's pending work, completed versions and time since acceptance show whether it is making progress. The evaluator also processes tenants without sockets. Realtime loads a tenant's display window when it gains a viewer. Both read clinical rows with a tenant binding. A role-scoped policy permits trusted evaluator discovery across specified operational tables under a role-scoped policy. Checkpoint updates remain limited to the granted columns and matched tenant. [C2(2,5,7,10)](contracts.md#c2-evaluator-realtime) · [C6(3)](contracts.md#c6-isolation) · [C8(1–5)](contracts.md#c8-evaluator-memory)

## Scale envelopes and fleet planning

Plan one vertically sized PostgreSQL primary on its own node. Budget every replica's bounded connection pools, fixed side connections, transient clients and reserves. Fit evaluator and realtime requests and K to the planned workload, both T1 stages and restart recovery. Assess deeper history, follower mix and the busiest slice when transferring a fit to a different deployment. Fleet placement across databases remains a separate design question. [C5(2–6,8)](contracts.md#c5-capacity-latency) · [Production criteria](production-critical-path.md#what-blocks-the-path-and-what-closes-it)

### Planning a change to replica counts

Suppose viewers are getting frames late while recent REST reads are fast. Trace one accepted write to the socket and compare frame lag by realtime slice with evaluator completion lag. If a realtime slice exhausts its CPU building windows, another API pod consumes more database connections and leaves the same worker serving those viewers. The deployment choices are to give realtime more CPU or to increase its K at a planned restart. For the latter, match the edge routes to the new owners, budget their database connections, and account for sockets reconnecting to cold windows. A ready pod can take traffic while tenant windows warm with bounded concurrency. Pace the rollout by that warm-up time and spread retries with jitter. [C2(5–7)](contracts.md#c2-evaluator-realtime) · [C5(2,3,6)](contracts.md#c5-capacity-latency) · [C7(9)](contracts.md#c7-round-process)

Kubernetes supplies placement, endpoint updates, workload replacement and scheduled jobs. PostgreSQL supplies transactions, row policies and locks. Nightscout resolves tenant authority and worker ownership, checks the restore generation, and observes delivery at the follower. Use those boundaries to predict what a change will affect. Measure the uncertain parts on the selected workload. [Deployment decisions](decisions-in-force.md#deployment-repository-and-kubernetes) · [C6(2–5)](contracts.md#c6-isolation) · [C7(3)](contracts.md#c7-round-process)

<a id="work-needed-to-reach-the-target"></a>
## Qualification and delivery boundaries

Functional acceptance applies to the source, workload and binding actually exercised. Use the [production criteria](production-critical-path.md) to plan the measurements and [programme status](../../00-overview/PROGRAMME-STATUS.md) for current qualification.

## Read the diagrams

The [tenancy topology plates](../../archive/tenancy/diagrams/README.md) preserve the accepted one-host Compose reference, private-listener composition and former pgstream topology. Their filenames and source pins identify the original measurements. The [archived topology guide](../../archive/tenancy/pgstream-topology-2026-11-16.md) explains each plate and the fleet proposals of that period.

Sections in the captured guide:

- <a id="runtime-topology-zones-components-and-private-apis"></a>[Runtime topology: zones, components and private APIs](../../archive/tenancy/pgstream-topology-2026-11-16.md#runtime-topology-zones-components-and-private-apis)
- <a id="reuse-the-components-across-profiles"></a>[Reuse the components across profiles](../../archive/tenancy/pgstream-topology-2026-11-16.md#reuse-the-components-across-profiles)
- <a id="current-stream-runtime"></a>[Current stream runtime](../../archive/tenancy/pgstream-topology-2026-11-16.md#current-stream-runtime)
- <a id="historical-accepted-one-host-reference"></a>[Historical accepted one-host reference](../../archive/tenancy/pgstream-topology-2026-11-16.md#historical-accepted-one-host-reference)
- <a id="private-api-composition-one-internal-listener-per-role"></a>[Private API composition: one internal listener per role](../../archive/tenancy/pgstream-topology-2026-11-16.md#private-api-composition-one-internal-listener-per-role)
- <a id="proposed-fixed-roster-api-scale-target"></a><a id="fixed-roster-api-scale-placement-example"></a>[Fixed-roster API-scale placement example](../../archive/tenancy/pgstream-topology-2026-11-16.md#fixed-roster-api-scale-placement-example)
- <a id="ownership-and-placement-constraints"></a>[Ownership and placement constraints](../../archive/tenancy/pgstream-topology-2026-11-16.md#ownership-and-placement-constraints)
- <a id="single-worker-priority-and-component-regrouping"></a>[Single-worker priority and component regrouping](../../archive/tenancy/pgstream-topology-2026-11-16.md#single-worker-priority-and-component-regrouping)
