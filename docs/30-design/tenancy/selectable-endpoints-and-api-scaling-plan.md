# Private endpoints and API scaling

<a id="private-api-composition-deployment-bindings-and-fixed-roster-scaling"></a>

*Living contributor reference. The retired November 10 fixed-roster expansion plan is kept at its captured revision, linked below. For current role placement and the Kubernetes binding, read [How multitenant Nightscout works](runtime-topology.md) and [Deployment bindings](deployment-bindings-and-public-names.md).*

<a id="implemented-foundation-and-remaining-boundary"></a>
## Endpoint and compatibility contract

Each role exposes only its private application contracts on its internal listener. Public data, tenant-owner management and operator administration have separate authority boundaries. The deployment chooses a Unix socket for local peers or a private network binding and restricts reachability. A service/version header selects the message contract. The receiving role still enforces the operation's tenant and authorization requirements. [Roles and listeners](decisions-in-force.md#roles-listeners-and-horizontal-shape) · [C6(1–3,7)](contracts.md#c6-isolation)

## Service destinations, participants and workload owners

| Operation | Destination and effect |
|---|---|
| REST request or a forwarded socket mutation | An equivalent API replica. For a forwarded mutation, the client's authority and actual API result travel with the call. A failed forward leaves the socket without a success acknowledgement. |
| Evaluator work or realtime refresh | The owning slice for that role. A post-commit hint can be lost. The durable pending mark or a later clock check still reveals the work. |
| Notification | The evaluator schedules durable notification requests. For socket delivery it hands off to the realtime process that owns the tenant's connections. |
| Tenant restore | The private operator surface. Tenant suspension and the PostgreSQL generation fence protect replacement even when several API replicas serve ordinary requests. |

[C2(1–10)](contracts.md#c2-evaluator-realtime) · [C6(5–7)](contracts.md#c6-isolation)

## Evaluator workload and membership inspection

Each evaluator ordinal owns a static slice. Pending age, completed versions and output latency describe progress within it. API replica counts and evaluator K answer different operational questions. Changing K is a planned restart. [Runtime topology](runtime-topology.md#evaluator-inspection-and-workload-ownership) · [C5(2–3,6)](contracts.md#c5-capacity-latency)

## Optional gateway decision adapter

The November design considered an optional edge adapter for allow/deny decisions and upstream headers. The [prior-art survey and proposal](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/selectable-endpoints-and-api-scaling-plan.md#optional-gateway-decision-adapter) identifies the inspected source and trust assumptions. The selected deployment must qualify its actual trusted peer and selector handling. [Ingress and provisioning decisions](decisions-in-force.md#tenant-registry-resolution-ingress-and-provisioning)

<a id="remaining-work-and-acceptance"></a>
## Measurement and documentation boundaries

The [November 9 transport report](../../../reports/tenancy/internal-service-api-2026-11-09/README.md) and [joined dc795bd1 acceptance](../../../reports/tenancy/m6a-join-2026-11-09/README.md) cover the named internal contracts, consuming roles and transports they exercised. The [captured November 10 plan](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/selectable-endpoints-and-api-scaling-plan.md) retains its former fixed-roster inventory, explicit invalidation protocol and test criteria. Current qualification and next work are in [programme status](../../00-overview/PROGRAMME-STATUS.md).
