# Multitenant runtime topology

*Living contributor and operator reference. Role boundaries below are read-derived from the November 30 component contracts. Start with [How multitenant Nightscout works](how-multitenant-nightscout-works.md) for the path from an upload to its followers.*

## Component inventory and operator-topic readiness

| Component | Owns | When its work grows |
|---|---|---|
| Public API | REST version adapters, current tenant authorization and clinical commits. Forwards post-commit hints to the tenant's workers. | Requests, batch size and concurrent database work. Any equivalent replica can take a request. |
| Evaluator | Assigned tenants' clinical windows, pending and time-driven work, completed outputs and durable alarm requests. | Active writes, due evaluations and the resident set on the busiest slice. |
| Realtime | Assigned tenants' sockets, authorized display windows and deltas, storage events and alarm handoff to viewers. Forwards socket writes and acknowledgements to the API. | Watched tenants, reads per write and connected sockets. |
| Connector pool | Tenant-scoped actors that acquire upstream data and upload through the clinical API. | Configured sources, polling frequency and upstream quotas. |
| Tenant-admin | Authenticated, tenant-bound owner management on a separate listener. | Owner operations. |
| Private admin and maintenance | Operator provisioning, suspend, restore and delete. | The selected operation, its retained history and its recovery requirements. |

The deployment supplies public routes, private reachability, the PostgreSQL primary, credentials and migrations. The registry resolves public names to stable tenant identities. Serving roles check their own dependencies before they become ready. Cold tenant state warms with bounded concurrency. [C2(1–8)](contracts.md#c2-evaluator-realtime) · [C6(1–7)](contracts.md#c6-isolation) · [Roles and listeners](decisions-in-force.md#roles-listeners-and-horizontal-shape)

## Logical REST cohesion and worker placement

A Service can balance REST requests among equivalent API pods. A socket must reach the realtime process that owns its tenant. The edge and the worker therefore use the same static tenant-to-slice mapping. Each evaluator or realtime StatefulSet ordinal owns one slice for its role. The two roles have independent slice counts (K). A newly provisioned tenant maps to an existing slice. Changing K requires a planned restart and matching routes. The API uses a RollingUpdate Deployment with a disruption budget and a bounded drain on SIGTERM. [C2(1)](contracts.md#c2-evaluator-realtime) · [C5(3,6)](contracts.md#c5-capacity-latency) · [Deployment binding](deployment-bindings-and-public-names.md#what-a-kubernetes-binding-must-preserve)

## Evaluator inspection and workload ownership

Readiness says whether the role can serve. A tenant's pending work, completed versions and time since acceptance show whether it is making progress. The evaluator also processes tenants without sockets. Realtime loads a tenant's display window when it gains a viewer. Both read clinical rows with a tenant binding. The **round-6 catalogue change** permits trusted evaluator discovery across specified operational tables under a role-scoped policy. Checkpoint updates remain limited to the granted columns and matched tenant. [C2(2,5,7,10)](contracts.md#c2-evaluator-realtime) · [C6(3)](contracts.md#c6-isolation) · [C8(1–5)](contracts.md#c8-evaluator-memory)

## Scale envelopes and fleet planning

Plan one vertically sized PostgreSQL primary on its own node. Budget every replica's bounded connection pools, fixed side connections, transient clients and reserves. Fit evaluator and realtime requests and K to the planned workload, both T1 stages and restart recovery. Assess deeper history, follower mix and the busiest slice when transferring a fit to a different deployment. Fleet placement across databases remains a separate design question. [C5(2–6,8)](contracts.md#c5-capacity-latency) · [Production criteria](production-critical-path.md#what-blocks-the-path-and-what-closes-it)

<a id="work-needed-to-reach-the-target"></a>
## Qualification and delivery boundaries

Functional acceptance applies to the source, workload and binding actually exercised. Current qualification and planning live in [programme status](../../00-overview/PROGRAMME-STATUS.md) and the [delivery dashboard](multitenant-delivery-dashboard.md).

## Read the diagrams

The [tenancy topology plates](diagrams/README.md) preserve the accepted one-host Compose reference, private-listener composition and former pgstream topology. Their filenames and source pins identify the original measurements. The [archived topology guide](../../archive/tenancy/pgstream-topology-2026-11-16.md) explains each plate and the fleet proposals of that period.

Sections in the captured guide:

- <a id="runtime-topology-zones-components-and-private-apis"></a>[Runtime topology: zones, components and private APIs](../../archive/tenancy/pgstream-topology-2026-11-16.md#runtime-topology-zones-components-and-private-apis)
- <a id="reuse-the-components-across-profiles"></a>[Reuse the components across profiles](../../archive/tenancy/pgstream-topology-2026-11-16.md#reuse-the-components-across-profiles)
- <a id="current-stream-runtime"></a>[Current stream runtime](../../archive/tenancy/pgstream-topology-2026-11-16.md#current-stream-runtime)
- <a id="historical-accepted-one-host-reference"></a>[Historical accepted one-host reference](../../archive/tenancy/pgstream-topology-2026-11-16.md#historical-accepted-one-host-reference)
- <a id="private-api-composition-one-internal-listener-per-role"></a>[Private API composition: one internal listener per role](../../archive/tenancy/pgstream-topology-2026-11-16.md#private-api-composition-one-internal-listener-per-role)
- <a id="proposed-fixed-roster-api-scale-target"></a><a id="fixed-roster-api-scale-placement-example"></a>[Fixed-roster API-scale placement example](../../archive/tenancy/pgstream-topology-2026-11-16.md#fixed-roster-api-scale-placement-example)
- <a id="ownership-and-placement-constraints"></a>[Ownership and placement constraints](../../archive/tenancy/pgstream-topology-2026-11-16.md#ownership-and-placement-constraints)
- <a id="single-worker-priority-and-component-regrouping"></a>[Single-worker priority and component regrouping](../../archive/tenancy/pgstream-topology-2026-11-16.md#single-worker-priority-and-component-regrouping)
