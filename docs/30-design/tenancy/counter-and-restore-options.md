# Ordering, history and restore responsibilities

*Living contributor reference. The table separates the time of an event, the order in which clients see changes, and the evaluator's progress. See [How multitenant Nightscout works](runtime-topology.md) for the path from a committed input to a follower.*

## Four separate meanings

| Question | Authoritative state |
|---|---|
| When did the clinical event happen? | The event's clinical timestamp. Window selection and time-driven evaluation use clinical time. |
| Which changes can a syncing client see? | The tenant write clock orders committed changes for v3 history. A physical removal from a display-window domain advances the write and delete stamps once at transaction end. |
| Which matching document wins a resend? | The declared key and matching rule for that path and collection. Where duplicates are allowed and a first match matters, `resend_order` preserves the earliest insertion. Ordinary v3 searches use the collection's sort contract. |
| Has the clinical engine handled this input? | The tenant checkpoint records observed and completed versions, pending work, due time and computed results. Realtime independently constructs the display from committed rows. |

[C4(1–7), record identity and history](contracts.md#c4-record-identity-writes) · [C3(3), collection layouts](contracts.md#c3-storage-catalogue) · [C2(2,5–6), evaluation and display](contracts.md#c2-evaluator-realtime)

<a id="insertion-ordering-already-exists"></a>
## What the insertion-order tests measured

The November 7 consumer experiment changed private ordinal values on its named source. Preserving their relative order preserved the selected profile, while reversing that order changed the first match. The experiment identifies the client-visible behaviour that needs preserving. The current contract specifies the collections which retain `resend_order`. [Consumer proof](../../../reports/tenancy/insertion-order-consumers-2026-11-07/README.md) · [C3(3)](contracts.md#c3-storage-catalogue) · [Captured allocator details](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/counter-and-restore-options.md#insertion-ordering-already-exists)

## Current recovery and compatibility obligations

Suspend the affected tenant, drain, replace clinical data and activate under its generation fence. The restore keeps the tenant identity and publishes forward history updates and deletions. Operational catalogues and current authority stay outside the clinical payload. Generation changes force stale display and evaluator windows to reload. An independent tenant retains its own activity, generation and route to service. [C6(5–6)](contracts.md#c6-isolation) · [C2(9)](contracts.md#c2-evaluator-realtime) · [Recovery decisions](decisions-in-force.md#restore-and-recovery)

## Retained alternatives and proof

The [November 7 counter/restore analysis](../../archive/tenancy/counter-and-restore-options-2026-11-07.md)
retains the global-allocator baseline, prototype alternatives, database analogies
and original source surveys. Its prototype and pending statements are historical.
The [November 6 history-clock proof plan](../../archive/tenancy/postgres-tenant-clock-proof-2026-11-06.md)
retains the original concurrency, rollback, restart and public-history controls.
Those compatibility outcomes remain required; its clock-specific implementation
choices and dispatch/serial-slot instructions are history, and the current transport
is the writer-driven hint of [C2(1)](contracts.md#c2-evaluator-realtime). Git retains intermediate revisions; the
[archive index](../../archive/tenancy/README.md) owns retention scope.
