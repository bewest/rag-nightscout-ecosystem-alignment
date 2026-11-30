# Realtime sharding, composition and recovery

*Living contributor and operator reference. Read the [runtime guide](how-multitenant-nightscout-works.md) for the delivery contract. The edge and realtime use the same tenant-to-slice function. Each tenant's connections, clock hints and alarm handoffs reach that tenant's owner. Kubernetes binds owners to StatefulSet ordinals. A K change uses a planned restart. [C2(1)](contracts.md#c2-evaluator-realtime) · [C5(3,6)](contracts.md#c5-capacity-latency)*

## Client and alarm semantics

When a viewer connects, realtime checks authority, reads the tenant's committed display window, and builds the current frame. A replacement process loads that window after viewers reconnect. Subsequent updates can use deltas. A change of restore generation clears the tenant cell and requires a full re-read. Eligible alarms repeat on their own heartbeat, independently of frame construction. [C2(5–9)](contracts.md#c2-evaluator-realtime)

## Evidence and remaining qualification

Size realtime for the watched tenant population, window-read CPU and socket load. The [production criteria](production-critical-path.md#what-blocks-the-path-and-what-closes-it) cover the selected deployment. The [November 15 placement reference](../../archive/tenancy/realtime-placement-2026-11-15.md) retains the fixed-roster move and reconnect evidence at its original sources. [C5(2–6)](contracts.md#c5-capacity-latency) · [Programme status](../../00-overview/PROGRAMME-STATUS.md)

Sections in the captured guide:

- <a id="implemented-boundary"></a>[Implemented boundary](../../archive/tenancy/realtime-placement-2026-11-15.md#implemented-boundary)
- <a id="logical-roles-and-process-placement"></a>[Logical roles and process placement](../../archive/tenancy/realtime-placement-2026-11-15.md#logical-roles-and-process-placement)
- <a id="placement-routing-and-durable-state"></a>[Placement, routing and durable state](../../archive/tenancy/realtime-placement-2026-11-15.md#placement-routing-and-durable-state)
- <a id="controlled-moves-and-failure-recovery"></a>[Controlled moves and failure recovery](../../archive/tenancy/realtime-placement-2026-11-15.md#controlled-moves-and-failure-recovery)
