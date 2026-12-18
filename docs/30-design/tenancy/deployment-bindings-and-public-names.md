# Deployment bindings, public names and load behavior

*Living contributor and operator reference. The deployment repository owns Compose and Kubernetes bindings. This page maps application responsibilities to ordinary deployment resources. Read [How multitenant Nightscout works](runtime-topology.md) for the request, evaluation and display paths. [Deployment decisions](decisions-in-force.md#deployment-repository-and-kubernetes)*

<a id="portability-is-distinct-from-distributed-application-ownership"></a>
## What a Kubernetes binding must preserve

| Work | Kubernetes binding | Property the application supplies |
|---|---|---|
| Public API requests | A Service balances equivalent pods in a RollingUpdate Deployment. | Each replica resolves the tenant, checks current authority and binds its own database transaction. |
| Clinical evaluation | A StatefulSet ordinal owns a static slice. | The evaluator schedules changed and due tenants, commits a version-checked result and recovers from durable state. |
| Open sockets | A separate StatefulSet owns the realtime slices. The edge routes each tenant to its realtime owner. | A viewer's frame, delta and eligible alarms reach its authorized connection. Reconnection reloads current state. |
| Migrations and device-status maintenance | A migration Job runs the stock image's `nightscout migrate` before serving. Routine device-status folds run in an hourly CronJob with overlapping runs forbidden. Compose uses a looping service for the seal. | The application defines schema versions, the hot horizon, seal contents and safe day replacement. Work is phased by tenant. |
| Database | A dedicated node runs the vertically sized PostgreSQL primary. | Bounded pools share connections across tenants in each process. The deployment budgets the pool ceilings across replicas, fixed and transient connections, reserved slots and headroom. |
| Provision and restore | Restricted operator entrypoints and scoped credentials. | A restore suspends and drains one tenant, fences replacement by generation, then activates it. Database and backup state survive pod replacement. |

[C1(2–3)](contracts.md#c1-devicestatus-stream) · [C2(1–9)](contracts.md#c2-evaluator-realtime) · [C5(3,6)](contracts.md#c5-capacity-latency) · [C6(3,5–7)](contracts.md#c6-isolation) · [C7(9)](contracts.md#c7-round-process)

**During an API rollout**, run at least two replicas, retain the PodDisruptionBudget and set `maxUnavailable: 0`. The manifest's roughly five-second `preStop` sleep keeps the pod serving while endpoint changes propagate. On SIGTERM the application closes its listener, finishes in-flight requests, closes idle keep-alives and exits by its deadline. The termination grace period covers the sleep and drain. Measure availability during the restart segment. Evaluator and realtime replicas have a different lifetime because changing K reassigns tenants. Plan a restart with the new slice counts and matching routes. [C5(3,6)](contracts.md#c5-capacity-latency)

### Configurable transports and independently scaled API

A local Unix socket or a private network endpoint can carry a role's internal API. Place the deployment's trust boundary around those endpoints. The edge supplies trusted tenant resolution. Public data access, authenticated tenant-owner management and private operator control have distinct audiences. REST v1/v2/v3 share a logical API, so requests for one tenant may reach different equivalent replicas. A socket mutation carries the original authorization, and a failed forward yields no success acknowledgement. A clock hint and an alarm handoff are addressed to a specific tenant owner. [Endpoint responsibilities](selectable-endpoints-and-api-scaling-plan.md) · [C2(1,4,6–8)](contracts.md#c2-evaluator-realtime) · [C6(7)](contracts.md#c6-isolation)

### Jsonnet and node-multienv integration boundary

The Tanka/Jsonnet binding in `nightscout-deploy` renders role placement, routing, resource requests and Job configuration from the deployment plan. Every serving container runs the stock core image; the deployment builds only a tooling image `FROM` it for provisioning and lab jobs, and supplies configuration and the edge ([C7(12) serving image](contracts.md#c7-12-serving-image)). Kubernetes handles pod placement and endpoint updates. Core owns tenant identity, lifecycle, durable work and effect ordering. A renderer can show what will be deployed. Runtime evidence establishes ingress trust, recovery and capacity on that deployment. [Deployment decisions](decisions-in-force.md#deployment-repository-and-kubernetes) · [Production criteria](production-critical-path.md#what-blocks-the-path-and-what-closes-it)

## Experiment rigs and deployment recipes

A synthetic rig answers a specific question on named images, resources and workload. To use a result for planning, state the active workloads and retained histories, the number of connected or polling followers, per-role K, recovery segment and database node shape. Size from measured per-operation costs and both T1 stages. Include indexes, WAL, backup copies, network, operator effort and spare capacity for the declared failure. A deployment recipe additionally needs the chosen trust, credential and recovery boundaries qualified together. [C3(5)](contracts.md#c3-storage-catalogue) · [C5(1–6)](contracts.md#c5-capacity-latency) · [Production criteria](production-critical-path.md#what-blocks-the-path-and-what-closes-it)

## Public name, tenant identity and access policy

The trusted edge maps the requested host to an alias in the PostgreSQL registry. Clinical records, history, credentials and grants belong to the stable tenant ID. A public rename therefore changes the route a person uses while preserving their site's identity. Unknown or conflicting identity inputs refuse. Discovery systems such as DNS, Consul or Kubernetes are optional adapters; a discovered name is never tenant authority. Qualify trusted forwarding, TLS, client address handling and socket upgrades at the actual edge. [Registry, ingress and provisioning decisions](decisions-in-force.md#tenant-registry-resolution-ingress-and-provisioning) · [C6(2,7)](contracts.md#c6-isolation)

### Authenticated sharing and group policies

The public-name design distinguishes a permanent shareable address, a rotatable or expiring alias, and a private internal name. An address alone grants no access. For supported human login the deployment can use OIDC. Current authority and permissions still determine access. A device or headless client keeps its native tenant credential. [Identity decisions](decisions-in-force.md#identity-credentials-and-secrets) · [Owner authority](owner-authority.md)

The application owns the alias-policy decision across the exposed paths. **Proposed extensions** include authenticated groups and access schedules. They require a policy for expiry, revocation and precedence across HTTP and socket delivery. [Public-name responsibilities](claimed-public-names-and-deploy-companion-2026-11-09.md#2-scope-split-core-sibling-repository-hoster-private) The [captured sharing proposal](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/deployment-bindings-and-public-names.md#authenticated-sharing-and-group-policies) retains those design questions and the original suggested probes. Record the supported access policy for each deployment.

## Load-bearing metrics and emergent failure experiments

Watch shared limits when ordinary events coincide. A rollout can synchronize cold reads, a scheduled job can release many days of maintenance, and reconnects can align renewals. The load-spreading contract calls for bounded concurrency, tenant phases, paced rollout and jitter within deadlines. Observe burstiness, per-role memory and CPU, pool and lock waits, accepted inputs and each enabled follower path. A synchronized stress case and a nominal phased workload answer different questions. [C7(9)](contracts.md#c7-round-process) · [C5(1–3)](contracts.md#c5-capacity-latency)

The [November binding reference](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/deployment-bindings-and-public-names.md) retains the one-pod Unix socket layout, fixed-participant maintenance inventory, network-binding comparisons and load scenarios with their original scope. The [topology plates](../../archive/tenancy/diagrams/README.md) identify the evidence and proposal behind each drawing.
