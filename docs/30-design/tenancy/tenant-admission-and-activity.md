# Tenant admission, activity and recovery

*Living contributor and operator reference. The activity decisions govern which operations a site permits. The restore contract governs which generation of its data an operation can use. For the complete role map, see [How multitenant Nightscout works](how-multitenant-nightscout-works.md).*

<a id="one-logical-api-does-not-require-one-listener-or-process"></a>
## API replicas and authority

One logical API serves the supported REST versions. Any equivalent replica can handle a request. Each verifies the resolved tenant, current credential and permissions. The tenant-admin listener authenticates the separate owner audience. Private operator maintenance has its own reachability and privileges. [C2(1,4,7)](contracts.md#c2-evaluator-realtime) · [C6(1–3,7)](contracts.md#c6-isolation)

## Why every API instance is restore-aware

A request may be using a tenant while an operator starts a restore. To prevent a write begun against old data from landing on its replacement, the write takes the tenant lock, reads the generation and checks it again before commit. A lock-free read must take its data and generation from the same read-only repeatable-read transaction. The operator suspends the tenant, drains, replaces, and activates under this fence. A new generation makes evaluation and display reload their windows. The private restore tool owns replacement. API replicas continue serving other tenants. [C6(5–6)](contracts.md#c6-isolation) · [C2(7,9)](contracts.md#c2-evaluator-realtime) · [C8(1)](contracts.md#c8-evaluator-memory)

<a id="maintenance-safety-is-not-an-activity-policy"></a>
## Adopted activity policy

| Activity | What the tenant experiences | Who can change it |
|---|---|---|
| Active | Authorized reads, writes, evaluation and delivery can proceed when the tenant and its dependencies are ready. | A newly provisioned tenant has its own activity row. |
| Paused | Uploads continue. Reads and UI access pause (`423 TENANT_PAUSED` for refused reads). Clinical evaluation and alarms stop. Evaluation rebuilds from current data on unpause. An already-running connector can continue ingesting. One started while paused waits for unpause. | An owner can pause or unpause their site. A deletion request also pauses the site. |
| Suspended | Uploads and reads refuse with `423 TENANT_SUSPENDED`. Connected sockets disconnect and tenant data work stops. | Operator. Deletion requires an explicit request and operator confirmation. |

No alarms are computed or delivered while a site is paused, including during the pause that follows a deletion request. Some uploaders treat a refusal as final and drop data sent during suspension. Make both effects clear to the people using the site. Cancelling a deletion request restores the previous activity state. A restore preserves current authority and the operator's activity policy. A failure reading one tenant's activity row affects that tenant. Dependency and schema failures still have their own health signals. [Activity and deletion decisions](decisions-in-force.md#tenant-activity-and-deletion-lifecycle) · [C6(5–7)](contracts.md#c6-isolation)

<a id="focused-future-acceptance"></a>
## Evidence and qualification

The November 10 [activity-eligibility measurements](../../../reports/tenancy/activity-eligibility-2026-11-10/README.md) and [earlier separate-role restore tests](../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md) identify their source versions, exercised paths and independent-tenant controls. The [captured admission guide](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/tenant-admission-and-activity.md) retains the old fixed-roster response-drain and invalidation protocol and the initial policy test matrix. Current qualification is recorded in [programme status](../../00-overview/PROGRAMME-STATUS.md).
