# Evaluator, realtime and API communication

*Living contributor reference. The multitenant contracts govern the following sequence. The single-site data reload and clinical runtime stay in process. [How multitenant Nightscout works](runtime-topology.md)*

## From a write to a viewer

The API commits the tenant's clinical changes together with its write-clock movement and pending work. After commit it wakes the owning evaluator and sends the owning realtime worker a best-effort clock-changed hint. The hint names the tenant. Each receiver reads the durable state it needs. The evaluator's tenant wake can also prompt realtime to check, and a five-second level check catches a missed hint. See the [write-to-follower diagram](runtime-topology.md#from-an-upload-to-a-follower) and [C2(1–3,5–6)](contracts.md#c2-evaluator-realtime).

### Bounded clinical input

An evaluator slice reads changed or due tenants. It reuses a bounded resident window, runs the shared clinical plugins and commits its result only if the input versions still match. It rebuilds on a restore, settings change or change it cannot apply incrementally. A slow pending-work sweep recovers a lost write hint. [C2(1–3)](contracts.md#c2-evaluator-realtime) · [C8(1–2)](contracts.md#c8-evaluator-memory)

Realtime reads committed rows through its tenant-bound window role, builds the frame with `ddata`, and computes a delta against what it has already sent. The write clock provides the floor for incremental `srvModified` reads. A delete, restore or settings change can require a full window read. A per-tenant leading-edge debounce (250 ms wait, five-second maximum) and one in-flight read per replica coalesce bursts. Frames and alarms can arrive in either order. [C2(5–6,9)](contracts.md#c2-evaluator-realtime) · [C4(6)](contracts.md#c4-record-identity-writes) · [C6(3)](contracts.md#c6-isolation)

### Raw storage delivery is independent of clinical membership

For paths that emit v3 `/storage` events, the API also sends the stored rows to the owning realtime process after commit. Authorized subscribers receive a best-effort event. This is a separate message from the clock-changed hint, which carries no rows. [C2(1)](contracts.md#c2-evaluator-realtime)

## Notification intents, retries and alarm handoff

<a id="alarm-repeat-and-targeted-wake-diagram"></a>

The evaluator determines eligibility and records durable notification requests and attempts. Retries recheck authority and suppression. Realtime fans out eligible alarms to authorized sockets. An active alarm repeats on the single-site heartbeat clock. Acks and snoozes follow the single-site alarm model: a snooze covers its level, group and direction, an ack is bounded by the alarm's configured snooze choices, and an ack suppresses repeats tenant-wide. Retried notification requests keep the order one evaluation emitted them. [C2(4,6–8)](contracts.md#c2-evaluator-realtime)

## Browser authorization and mutations

Realtime forwards a socket mutation, ack or snooze to the API with the client's authority. It relays the actual result. A failed forward yields no acknowledgement. Reconnecting a viewer obtains current state, with alarms resuming on their heartbeat. [C2(4,7–8)](contracts.md#c2-evaluator-realtime)

## Recovery, compatibility and qualification

Supported maintenance writers use the post-commit helper or finish with a tenant re-sweep. A restore generation change discards the old resident window. Check an accepted write separately against durable evaluator completion and each enabled follower path. The 120-second deadline ends at socket receipt, the alarm handoff to a provider, or the availability of a fresh REST response, as appropriate. Measure any provider's onward delivery separately. [C2(1,9–10)](contracts.md#c2-evaluator-realtime) · [C5(1–2)](contracts.md#c5-capacity-latency)

### What was measured

**Measured in synthetic runs, 2026-11-30.** A one-tenant Compose test with realtime K=1 and the evaluator stopped measured lone-write-to-frame p95 of 124 ms with the hint (core `470eafa7c`) and 3,982 ms on its base (`771912e6b`). Removing the realtime target returned the delay to the base range. In a different test, the round-4 local cluster (core `e0faa2301`, deploy `4b85f3b`, evaluator K=3, realtime K=1) observed the 1,000-served point. At 2,000 served, 34 of 130 socket marks were late or missing while HTTP readers returned fresh data within 0.4 s. These runs answer different questions about wake-up latency and socket capacity. [Local cluster evidence](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/5a5260026895c40f365e624f32ef6a2842c22a2b/docs/30-design/tenancy/execution-log.md#L1278) · [Single-tenant effect measurement](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/5a5260026895c40f365e624f32ef6a2842c22a2b/docs/30-design/tenancy/execution-log.md#L1289)

## Retained reference

The [November 16 communication guide](../../archive/tenancy/pgstream-communication-2026-11-16.md) preserves the stream-fed materializer, proposed XID coverage, single-evaluator experiment order and raw journal at their inspected revisions. The [pgstream integration report](../../../reports/tenancy/pgstream-idiomatic-2026-11-14/README.md) owns those results. The [writer-driven Kubernetes matrix](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md#update--writer-driven-kubernetes-matrix-complete-2026-11-21) records the evidence behind transport adoption.

Sections in the captured guide:

- <a id="stream-fed-clinical-materializer--adopted-target-2026-11-16"></a><a id="stream-fed-clinical-materializer"></a>[Stream-fed clinical materializer](../../archive/tenancy/pgstream-communication-2026-11-16.md#stream-fed-clinical-materializer)
- <a id="single-evaluator-efficiency-plan"></a>[Single-evaluator efficiency plan](../../archive/tenancy/pgstream-communication-2026-11-16.md#single-evaluator-efficiency-plan)
- <a id="keep-replace-and-regroup"></a>[Keep, replace and regroup](../../archive/tenancy/pgstream-communication-2026-11-16.md#keep-replace-and-regroup)
- <a id="reconcile-evaluator-realtime-and-rest"></a>[Reconcile evaluator, realtime and REST](../../archive/tenancy/pgstream-communication-2026-11-16.md#reconcile-evaluator-realtime-and-rest)
- <a id="existing-work-and-integration-boundaries"></a>[Existing work and integration boundaries](../../archive/tenancy/pgstream-communication-2026-11-16.md#existing-work-and-integration-boundaries)
- <a id="measurements-and-implementation-order"></a>[Measurements and implementation order](../../archive/tenancy/pgstream-communication-2026-11-16.md#measurements-and-implementation-order)
- <a id="preserve-the-horizontal-execution-seam"></a>[Preserve the horizontal execution seam](../../archive/tenancy/pgstream-communication-2026-11-16.md#preserve-the-horizontal-execution-seam)
- <a id="transaction-coverage-and-mechanism-retirement"></a>[Transaction coverage and mechanism retirement](../../archive/tenancy/pgstream-communication-2026-11-16.md#transaction-coverage-and-mechanism-retirement)
- <a id="internal-trust-and-state-ownership"></a>[Internal trust and state ownership](../../archive/tenancy/pgstream-communication-2026-11-16.md#internal-trust-and-state-ownership)
- <a id="bounded-clinical-input-next-batch-contract"></a><a id="bounded-clinical-input-selected-contract"></a>[Bounded clinical input: selected contract](../../archive/tenancy/pgstream-communication-2026-11-16.md#bounded-clinical-input-selected-contract)
