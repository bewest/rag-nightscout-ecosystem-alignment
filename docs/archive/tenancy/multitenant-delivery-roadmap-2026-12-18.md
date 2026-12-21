# Multitenant delivery roadmap

> **Archived 2026-12-18, captured from alignment `9627828b8c`.** The M0–M7 milestone ladder and the November campaigns
> are history: [C7(11)](../../30-design/tenancy/contracts.md#c7-round-process) (design exit, ratified 2026-12-15) and
> [C7(12)](../../30-design/tenancy/contracts.md#c7-round-process) (the cut series) replaced them. Its current design
> statements moved to [owner authority](../../30-design/tenancy/owner-authority.md#owner-surface-and-configuration),
> the [SQL guide](../../30-design/tenancy/sql-and-migration-architecture.md#upgrade-and-readiness-sequence),
> [deployment bindings](../../30-design/tenancy/deployment-bindings-and-public-names.md#public-name-tenant-identity-and-access-policy)
> and [single and multitenant architecture](../../30-design/tenancy/single-and-multitenant-architecture.md#how-compatibility-is-compared).
> Current status: the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) and the
> [cut plan](../../30-design/tenancy/cut-plan.md#the-series-as-opened).

*Contributor roadmap as it stood when archived. It defined delivery boundaries and the criteria used for milestone promotion. The dated results below identify the candidate each campaign exercised.*

## Reading and execution order

| Question | Record to use |
|---|---|
| What is being qualified now, and what follows it? | [Programme status](../../00-overview/PROGRAMME-STATUS.md#the-three-horizons) identifies the candidate and sequence. The [queue](../../../queue/work-queue.yaml) owns individual claims and prerequisites. Use `make queue-status` for measured gate results. |
| How do changes reach a candidate? | [C7(1–4,7)](../../30-design/tenancy/contracts.md#c7-round-process) defines lane ownership, integration, testing and when to seek a ruling. Each lane runs affected tests. A lane that predicts a cost reduction measures that quantity on the workload that exposed it and checks output equivalence where behavior could change. One integrator joins the changes for one full suite and campaign at the freeze. The [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) records round-specific review and sequencing rulings. |
| What counts as completion? | The [milestone criteria](#milestones-and-continuous-integration) define the scope. A promotion records a verdict against each applicable criterion on the named candidate. The [dashboard](multitenant-delivery-dashboard-2026-11-10.md) retains dated promotions and their evidence. [Production admission](../../30-design/tenancy/production-critical-path.md) also requires qualification of the intended deployment and workload under [C5](../../30-design/tenancy/contracts.md#c5-capacity-latency). |

<a id="current-implementation-and-remaining-qualification"></a>
## Implementation and qualification

The [runtime topology](../../30-design/tenancy/runtime-topology.md) explains where roles run. The [communication guide](../../30-design/tenancy/evaluator-realtime-communication.md) follows an accepted write through evaluator work and follower delivery. Use the [component contracts](../../30-design/tenancy/contracts.md) for the behavior the candidate must satisfy and the [decisions in force](../../30-design/tenancy/decisions-in-force.md) for topics outside those contracts.

The [November pgstream qualification](../../../reports/tenancy/pgstream-idiomatic-2026-11-14/README.md#streamlined-runtime-integration--2026-11-16) and the [candidate 5 connector discovery](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md#candidate-5-qualification-and-nominal-discovery) are measurements of their named sources and workloads. Later readiness rounds have their own candidate and evidence in [programme status](../../00-overview/PROGRAMME-STATUS.md#the-three-horizons).

## Supported boundary and owner journeys

The supported owner deliverable is a **headless, documented, versioned API**, with
conformance independent of vendor UI. A first-party owner UI is deferred; vendor
UI must use the same validation and floors and must not put an all-tenant service
credential on the owner's request path. Existing single/Mongo behavior remains
first-class. The multitenant target uses PostgreSQL/RLS; single PostgreSQL,
multitenant MongoDB and SQLite/Celld are outside this delivery series.
Multitenant completion is not a 16.0.0 tag prerequisite; placement of a reviewed
dormant slice remains separate from enabling its roles.

Initial lifecycle operations are private-operator actions: provision, suspend,
export and delete, without public signup. An owner may export or request deletion;
the operator authorizes and executes deletion. A request never bypasses
confirmation, retention or recovery policy. The [preview deletion ceremony](../../30-design/tenancy/multitenancy-decisions.md#preview-deletion-confirmation)
requires explicit operator confirmation, allows cancellation before execution starts,
and imposes no mandatory waiting period. [Ownership changes are operator-assisted](../../30-design/tenancy/multitenancy-decisions.md#preview-operator-assisted-ownership)
for the first preview; self-service co-owner addition and transfer follow separately.
Operator execution still preserves last-owner protection and owner-secret boundaries.

| Owner journey | Required contract | Capability boundary |
|---|---|---|
| Understand configuration | Effective value, source/default/pin/constraint, stored owner value and explicit ignored/rejected reasons | No raw secrets in config reads |
| Change units, timezone and display | Reviewed typed catalogue, validation, version/precondition, audit attribution, live invalidation and rollback | Small reviewed catalogue first |
| Manage uploaders/followers | Tenant-local subjects/roles, root and subject-token rotation/revocation | Preserve legacy credentials; distinguish root from least privilege |
| Configure connectors/push targets | Typed integration kinds, bounded egress, tenant-owned secret references, split owner/operator credential parts and health | Admit each kind only after its consuming runtime gate |
| Export/request deletion | Tenant-local export, request/confirmation status and private operator execution | No foreign rows or secret plaintext in the artifact |
| Change alarm settings | Preview/confirmation, ordered thresholds, units, evaluator version and invalidation | Unavailable until multitenant alarm acceptance |

Controller registration, commands/intents and delegated-access journeys have their
own contracts. Their later runtime is not implied by a configuration API.

## Configuration, authority and secrets

[Owner authority](../../30-design/tenancy/owner-authority.md), including its [shared OIDC integration](../../30-design/tenancy/owner-authority.md#shared-oidc-integration), owns management authority, delegation,
session/reauthentication and local-verification amendments. Preserve D22's order:
code floors, then operator defaults/bounds/pins, then permitted owner values.
Refuse unsupported names explicitly; role deployment values stay in the
environment and credentials are not settings. Full catalogue claims need a fresh
census. Names, API paths, preconditions and refusal shapes belong to the reviewed
configuration contract, rather than being selected ad hoc by a lane.

Grant removal or token revocation takes effect on the **next protected operation
across workers**, at a defined authoritative-read linearization point. If current
state cannot be established, refuse. An unexpired token or stale cached grant is
insufficient; an operation already authorized/in flight is not retroactively
undone. Socket writes, subscription changes and protected delivery share this
boundary, including reconnect, cache invalidation and authority-outage controls.

Preserve each tenant's legacy hashed `api-secret` header, subject tokens and socket
secret forms. Resolve and authorize the tenant before credential verification;
there is no process-wide multitenant root secret. Data credentials do not imply
owner management or delegation authority. Audit records name the verified
subject/root principal rather than inventing a human identity. Human login uses
an interchangeable reviewed identity provider, not a new password/recovery system.

The [promotion decisions](../../30-design/tenancy/multitenancy-decisions.md#multitenant-promotion-bars-2026-11-06)
drop the incompatible optional subject-reader clamping mode. Any replacement must
preserve existing tenant-root credentials. Proposed-grant management enforcement
and full lifecycle authority are separate contracts.

The deployment supplies a signing secret. Roles derive signing keys by tenant, purpose and version. PostgreSQL holds current versions, authority and sessions. The per-tenant Vault Transit data key protects recoverable secrets, including connector credentials. Token issuance requires the signing secret and current authority. Custody, rotation and recovery of the data key remain part of the deployment trust and lifecycle criteria. [Signing decision](../../30-design/tenancy/multitenancy-decisions.md#deployment-signing-secret) · [Deployment admission](../../30-design/tenancy/multitenancy-decisions.md#deployment-admission-probes-and-trust-record)

## Tenant identity, migrations and import

Keep permanent or disposable public aliases, durable DNS-friendly internal names and stable
tenant IDs distinct. Deployment-owned mapping binds internal name to ID; alias
rotation does not recreate a tenant or transfer credentials/data. DNS discovery
is not authority. The [public-name binding contract](../../30-design/tenancy/deployment-bindings-and-public-names.md#public-name-tenant-identity-and-access-policy)
adds explicit authentication/anonymous/group-policy requirements for shareable
addresses; their concrete policy and schedule semantics still need acceptance.
Preserve direct-alias mode and make canonical ingress explicit:
only trusted transport may supply the configured internal selector; forwarded
public aliases cannot override it. Conflicting/spoofed selectors and trust loss
refuse. Durable allocation, collision, rename/reassignment/deletion and mapping
consistency require explicit contracts before operator-writer admission. Consul,
Kubernetes and vendor discovery are optional adapters, not dependencies adopted
by this roadmap. Public domains, certificates and private edge implementation
remain deployment concerns. The reference deployment [trusts its edge by immediate
peer address, one list for tenant selection and client IP](../../30-design/tenancy/multitenancy-decisions.md#deployment-ingress-peer-list-trust).

Multitenant schema migration is **explicit operator execution**. Serving checks
compatibility read-only and refuses stale/unsafe schema; it never migrates at
boot. Keep committed catalogue bytes/checksums immutable. Two-store runner
acceptance covers locks/leases, fencing, ledger/drift, crash/restart and supported
steps; standalone/index/quiescence and chunking guarantees need their own gates.
This does not alter the separately decided single-site boot behavior.

The source-Nightscout API importer is one-time database population, not schema
migration over HTTP or ongoing synchronization. Bounded pagination and duplicate-safe
reruns start from the beginning; a durable checkpoint is not required. Offset
pagination plus `srvModified` history is best-effort, not a point-in-time snapshot.
Hard deletes can leave stale or missing target rows, legacy rows may lack history,
and API projections may omit stored fields. Preserve ObjectId/string distinction
and refuse ambiguous repeated textual IDs; accept JSONB logical equality without
claiming BSON field-order fidelity. This importer is not a raw backup.
`nightscout-connect` remains the separate ongoing synchronization path.

Apply the [restore identity and cloning decision](../../30-design/tenancy/multitenancy-decisions.md#restore-identity-and-cloning).
Operational restore labs retain original-tenant bindings. Clinical API population
and synchronization do not migrate credential authority. Cloning implementation
and native acceptance remain UNMEASURED.

## Milestones and continuous integration

[R72](../../30-design/remedial/rc-16.0.0-integration-record.md#r72---admitted-entries-and-owner-configuration-completion-batch-2026-11-06)
records M0–M4; R73 records functional M5. The later
[operation-window family](../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md)
records restore/restart and packaged reference acceptance; the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md)
records dated milestone claims. The [November batching plan](multitenant-integration-batching-plan-2026-11-06.md#5-current-completion-schedule-adopted-2026-11-06) shows how these milestones were grouped for delivery. The criteria below retain their adopted scope.

The [release promotion decisions](../../30-design/tenancy/multitenancy-decisions.md#multitenant-promotion-bars-2026-11-06)
fix the scope of these bars. In particular, M2 is its table cell; human
issuer/refresh, existing-grant clamping, full lifecycle and production-resolution
trust belong to M6. Numeric resource/performance budgets are deferred to C;
M1 may promote with that deferral stated. The PostgreSQL sort-key cap remains 5,
an intentional PG-only difference. No threshold is invented by a passing lab.

| Milestone | Build / dependencies | Acceptance before promotion |
|---|---|---|
| M0: foundations | Current-dev integration; PG transaction binding and RLS; migration/secrets contracts may proceed independently | Non-bypass application role, overlapping IDs, unbound reader, read/write isolation, rollback/error cleanup, demonstrated pool reuse and paired breaks. No default or production role enabled; explicit D21 lab preview permitted. |
| M1: entries adapter | ST-PG on M0; current filter/read/write/identity contracts; reviewed DDL through MIG-RUNNER | Applicable backend tests execute against both stores; no pending-as-pass. Explicit unsupported collections/operations. Null, ordering/pagination, resend/delete and batch outcomes; preserve source labels/events. Reviewed import contract and populated identity/order fidelity. Resource bounds may be explicitly deferred to C by the adopted decision. |
| M2: tenant control plane | MT-CONFIG-MIN, MT-SECRETS-CONTRACT, MIG-RUNNER, TEN-RESOLVE, T30-WIRING | Tenant-local effective config and versioned writes; unknown tenant refuses; A token works on A and fails on B by signature; no environment/root/key leakage; separate owner/data/operator routes. |
| M3: two-tenant HTTP lab | Complete M1 + M2; TEN-LAB | Actual authorized entries-v3 requests and independent stored outcomes for both tenants, positive/negative controls; startup refuses stale/unsafe schema. A bounded lab alone is not the complete multitenant preview. |
| M4: existing-client surface | M3; further collections and v1/storage wiring, v2 exchange, tenant-local history/indexes | Executed headless clients plus source-pattern replay for the rest, pinned uploader/follower shapes, no coordinated client upgrade, tenant-local identity and correct batch/retry/refusal semantics. State explicitly that this is not an all-client claim. Android emulator acceptance is in C; iOS execution is outside the automated lab. |
| M5: realtime and evaluator | MT-RUNTIME-PLAN; computed views; durable interprocess delivery/recovery; settings/secrets consumers | Socket authorization/reconnect/write compatibility, tenant-local rooms/caches, replay-equivalent views, durable ack/snooze and restart/double-delivery checks. Live notification acceptance is separate. |
| M6a: identity and owner API | M4 + M5; combined owner/OIDC candidate joined to #8898 | Nine-stage native matrix passes on the frozen candidate through the disposable harness (Vault single/multi, Mongo and PG sessions, Mongo HTTPS, owner consumer, authority, browser, compatibility) with its red controls; then the joined candidate passes full, default-browser, enabled-corpus, pinned-client and prcheck. Enabled/disabled parity and legacy-client controls per the M6 bounded owner API family. |
| M6b: lifecycle and keys | M6a | Operator-assisted ownership add/transfer/recovery (tenant-bound, audited, no orphan, no silent replacement); retained-key destruction after the 30-day window and after-window refusal; export/delete ceremony as adopted. One SQL/HTTP family each, each with a red control. |
| M6c: deployment trust (nightscout-deploy) | M6a; core `tokenFile` change | Vault Agent sidecar with auto-auth, sink and renewal; Authentik profile over HTTPS with synthetic people; live spoof, host/selector conflict and outage probes against the Compose edge and Vault; written trust record from the template. Admission is per deployment by record plus probes. |
| M6d: connector sync | M6a | nightscout-connect pulls from a tenant with a pre-issued reader credential; independent stored/history outcomes; revocation stops the pull. Outbound first; inbound tenant-side connector is a later contract. |
| M7: production readiness | M6a–M6d | Measure the declared workload, interference, clinical deadlines, current authority, datastore health and recovery on a named deployment. Evaluate API replicas, static evaluator/realtime slices and the dedicated primary at actual load. Include applicable Android/client, binding and operational trust evidence. Preserve the original discovery and acceptance verdicts. Promote only after the deployment satisfies its [production criteria](../../30-design/tenancy/production-critical-path.md). [Test tiers](../../30-design/tenancy/multitenancy-decisions.md#capacity-test-tiers) · [Product outcomes](../../30-design/tenancy/multitenancy-decisions.md#four-product-failures) |

M6 was split into M6a–M6d and M7 on 2026-11-09 ([decision](../../30-design/tenancy/multitenancy-decisions.md#m6-split-and-queue-collapse)). The acceptance families below keep their text; the family-to-milestone mapping is: bounded owner API → M6a; operator-assisted ownership, lifecycle and trust (keys, deletion) → M6b; deployment trust rows → M6c; operations and clients → M7 (Android) with populated backup/restore retained in M6b; operating envelope and final review → M7.

CI is cumulative: keep default single/Mongo tests green and run explicit PG suites
as they become applicable. Publish pending/unsupported inventory. Isolation coverage exercises own-tenant behavior and foreign-tenant refusal. [C7(4)](../../30-design/tenancy/contracts.md#c7-round-process) governs when to run a break-it control. The coordinator evaluates the whole milestone against its criteria.

The November M5 reference exercised commit ordering, missed wakes, snapshot reconciliation, crash recovery and socket write forwarding. The [B7 source and acceptance contract](durable-event-delivery-contract-2026-11-06.md) retains the transport assumptions used for that campaign. For the current writer-driven path, use [C2](../../30-design/tenancy/contracts.md#c2-evaluator-realtime) for evaluator and realtime behavior and [C5(1–2)](../../30-design/tenancy/contracts.md#c5-capacity-latency) for the clinical deadline on each enabled follower path and the latency objectives.

For deletion, the adopted retention decision keeps Transit keys and the export
artifact for a 30-day window, then an operator destroys the keys. The artifact
must contain every ciphertext/key reference before secret/audit rows are removed.
The decision is in the [promotion record](../../30-design/tenancy/multitenancy-decisions.md#multitenant-promotion-bars-2026-11-06);
implementation and destroy/after-window refusal evidence remain separate.

<a id="current-bounded-proof-and-remaining-admission"></a>
## November reference campaigns and their limits

[R73](../../30-design/remedial/rc-16.0.0-integration-record.md#r73-durable-runtime-operations-batch) accepts the functional M5 reference on one host and records its final
comprehensive verification. These synthetic native records retain their declared
executed heads; runnable RECORDED-EVIDENCE gates replay archived physical
observations, not a fresh current-HEAD campaign. The later accepted ed2 reference is published on draft
PR #8898; its [publication and alignment CI record](../../../reports/tenancy/operation-window-acceptance-2026-11-07/published-ed2-2026-11-08.json)
is distinct from dev merge, release and production/default admission.

| Recorded proof | Scope and outstanding work at the time |
|---|---|
| [M5 PostgreSQL](../../../reports/tenancy/m5-runtime-2026-11-07/postgres/README.md) | Current-state/evaluator recovery, restricted-role durable alarm/request state and controlled consumer handoff. Actual roles/browser have their separate home below. |
| [M5 reference roles/browser](../../../reports/tenancy/m5-runtime-2026-11-07/roles/README.md) | Separate API/realtime/evaluator roles on one host using scheduled snapshot polling, typed write compatibility, current recipient/configuration authority, alarm controls and a controlled same-origin browser. Server handoff, recipient event and browser presentation are separate observations; no evaluator-to-device journey, `LISTEN` handshake, notification-transport latency or live provider delivery is established. |
| [M6 SQL operations](../../../reports/tenancy/m6-ops-2026-11-07/postgres/README.md) | Populated catalogue/artifact fidelity, supported upgrade/rollback, interruption and deletion ceremony under fixture quiescence. This earlier whole-deployment restore proof does not establish tenant-local restore; later evidence is listed separately below. Whole-deployment rollback includes other tenants. |
| [Native tenant-local restore and restart](../../../reports/tenancy/operation-window-acceptance-2026-11-07/c23-native-accepted/README.md) | c23 fixed-cohort separate-role controller proof: restore with forward history, rollback/uncertainty refusal, B continuity and fresh shared-role restart while A remains suspended. Direct SQL writers and multi-host coordination remain outside this cooperative protocol. |
| [Packaged Compose and clients](../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md) | ed2 exact image/cold UI/main+alarm sockets, tenant-local restore/client convergence, actual pinned clients and full nonbrowser acceptance. Browser/native c23 and enabled corpus39f4 retain their own attribution. This answers feasibility and bounded compatibility questions; capacity, HA and production admission remain open. |
| [M6a joined candidate](../../../reports/tenancy/m6a-join-2026-11-09/README.md) | Owner/OIDC, the disposable-harness OIDC matrix and the internal service contracts joined to #8898. Real identity-provider interoperability is synthetic only. |
| [M6b joined candidate](../../../reports/tenancy/m6b-join-2026-11-10/b70ad83f-acceptance/README.md) | Listener composition, key retention, operator-assisted ownership and single-site OIDC provisioning on one frozen head. Ownership in a serving role, real role processes over Compose and the production key custodian remain open. |
| [Vault Agent sidecar](../../../reports/tenancy/vault-agent-2026-11-09/README.md), [connector sync](../../../reports/tenancy/connector-sync-2026-11-10/README.md) | M6c Vault connectivity and the M6d outbound connector lab. Identity-provider profile, live trust probes and the remaining connector scope are open queue items. |

The [November 10 decision index](m5-m6-decision-list.md) records the policy and remaining work at that join. The [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) records later candidate results. For present planning use [programme status](../../00-overview/PROGRAMME-STATUS.md#the-three-horizons) and the [queue](../../../queue/work-queue.yaml).

## M5/M6 acceptance families

These are the acceptance families for the M5/M6 reference. Implementation-specific checks describe the November candidate. Current implementations use the [component contracts](../../30-design/tenancy/contracts.md) for the mechanisms that satisfy those product outcomes. The coordinator records actual source,
command, control, artifact and verdict per family on the assembled candidate.
A deferred enhancement is named explicitly; it does not silently lower another bar.

| Family | Required observable result |
|---|---|
| M5 current-state recovery | Bounded full typed identity/absence reconciliation in one consistent tenant snapshot recovers hard deletes and unstamped activity after missed wakes/restart and at an unchanged floor. Preserve producer timestamps and replies. Concurrent paging cannot combine snapshots; foreign tenant state is unchanged. Row/byte/transaction failure refuses without partial projection/checkpoint replacement. |
| M5 evaluator recovery | The actual evaluator consumes recovered inputs. Acquisition or commit failure preserves last good state; downstream clinical failure may leave newer committed inputs while retaining the prior clinical result/time. A later cycle retries computation even at an unchanged floor. Settings/plugin-version changes cannot reuse an incompatible result. Do not claim atomic input-plus-clinical-output persistence. |
| M5 live reference | Separate roles on one machine exercise subscription startup races, missed/duplicate wakes, process death/restart and explicit scheduling. Time-only alarm ticks and current-state reconciliation are distinct work. A transport wake is not delivery evidence; a checkpoint lock is not a multi-node lease. |
| M5 socket compatibility and authority | Actual D23 API forwarding preserves namespace, source, replies and ack/no-ack retry behavior; realtime has no storage-write authority. Current authorization covers operations, reconnect and protected delivery. Tenant rooms/caches and settings invalidation remain isolated. |
| M5 durable alarm state | Apply the [adopted tenant-wide group/level suppression contract](../../30-design/tenancy/multitenancy-decisions.md#tenant-wide-alarm-suppression): API-persisted state and original expiry survive restart, active-window repeats do not extend suppression, and existing default/level effects remain. No indefinite post-expiry deduplication is inferred from the unchanged client protocol. Exercise persistence failure and restart boundaries against actual client behavior. Live external notification delivery remains a separate gate; enabled durable request handoff needs its own crash/retry oracle. |
| M5 durable notification handoff | Apply the [durable request/retry decision](../../30-design/tenancy/multitenancy-decisions.md#durable-notification-requests-and-retries): tenant-bound intent persisted before dispatch, stable identity across restart/ambiguous retry, no new ordinary/alarm request from a failed clinical cycle. Independently committed authorized ACK/snooze controls may produce a control-clear. Verify joined notification consumers for ordinary alarm, snooze/repeat window, restart, ambiguous acceptance, foreign authority/configuration and shutdown. Preserve normal dedup/suppression and single behavior. Distinguish possible duplicate external effects from duplicate clinical records; uploader compatibility is not notification acceptance. Live provider/device delivery remains separate. |
| M6 bounded owner API | Implement the [adopted first-preview catalogue and refusals](../../30-design/tenancy/multitenancy-decisions.md#first-preview-owner-surface-2026-11-07): projected display settings, bounded owner thresholds, single-tenant-equivalent credentials (wildcards accepted as single tenant does) under the ceiling, no owner integrations. Shared optional OIDC/provider-backed renewal provides equivalent single/multitenant human authentication with separate authority adapters; single opt-in prefers `ENABLE=oidc`. Human issuer/renewal implements adopted lifetimes, current authority, reauthentication and cross-worker revocation through synthetic identities. Enabled/disabled parity and legacy-client controls are required. Apply the [adopted session contracts](../../30-design/tenancy/multitenancy-decisions.md#m6-human-session-effects-2026-11-07): management-only idle scope, local-first logout, fenced renewal, cookie-default dual transport; outage behavior follows the provider-outage row. Operator-provisioned credentials alone do not close human identity. |
| M6 operator-assisted ownership | Private-operator addition/transfer/recovery is tenant-bound, explicit and audited. Concurrent changes cannot orphan a tenant or silently replace an owner; unauthorized operations have no effect. Recovery grants no automatic secret reveal. Self-service co-owner/transfer is not a preview gate. |
| M6 lifecycle and trust | Provision/suspend/export/delete and restore respect current authority and trusted tenant resolution. Artifact fidelity is independently checked; capture required ciphertext/key references before deletion. Exercise retained-key recovery, operator destruction and after-window refusal. Same-ID restore and new-secret cloning remain distinct. Apply the [adopted request/operator-confirmation/cancellation/no-wait policy](../../30-design/tenancy/multitenancy-decisions.md#preview-deletion-confirmation). Verify confirmation bound to tenant/request/artifact; committed cancellation prevents execution, and cancellation/execution cannot both win. Refused or interrupted execution cannot leave partial deletion. |
| M6 operations and clients | Populated backup/restore and upgrade/rollback cover interruption, supported schema/catalogue and failure recovery on the assembled tree. Retain the Android emulator acceptance and the explicit iOS/all-client exclusions. A representative entries/clock lab does not cover the whole catalogue. |
| M6 operating envelope and final review | Declare synthetic workload and freshness/recovery expectations, then measure shared-pool/hot-tenant interference, row/byte limits, scan cadence, latency and egress refusal before approving bounds. Complete the final criterion matrix and review. Functional passes do not establish capacity. |

The accepted M5 reference does not select a live external notification provider
or promise retained every-transition history; the [first-preview channel decision](../../30-design/tenancy/multitenancy-decisions.md#first-preview-no-push-provider)
admits no push provider and makes Nightscout-to-Nightscout synchronization the first external channel. Multi-node failover,
every-transition history and self-service ownership are separate enhancements.
Real identities/data, production/default role enablement and release admission keep
their existing explicit approval boundaries.

## Compatibility and parallel contracts

| Direct comparison | Purpose |
|---|---|
| Released single/Mongo vs current dev | Explain intentional RC corrections, defined edge cases and preserved client quirks through release decisions/register |
| Current dev vs PR single/Mongo | Detect shared seam/composition regressions independently of PG differences |
| PR single/Mongo vs PR multitenant/PG | Exercise admitted routes, stored outcomes, identity, isolation and current authority directly |
| Pinned client workflow vs each applicable endpoint | Exercise ordinary handshake/read/write/retry/refusal, defaults, ordering, batch and delete/history behavior |

Every case identifies its client/source pin, endpoint/settings, expected observable
behavior, allowed incidental normalization and intended-change basis. Compare
logical contents, status/headers, identity, per-item replies and history; retain
omitted/null/zero/false and failure-category distinctions. Classify unchanged,
intended RC correction, preserved quirk, explicit unsupported capability,
unexpected regression or unmeasured. An unclassified difference fails. A broad
allowlist or a transitive old-release-to-PG inference is not acceptance. Index-off
duplicate fixtures and index-on/race campaigns retain separate scope.

Registration/instance identity, typed commands and delegation contracts may advance
independently. Their runtime admission still needs tenant storage, authorized
owner/action routing, registered destinations where required, durable state,
idempotency/reconciliation and reviewed human/delegated authority. Device tokens
do not implicitly grant command authority. These tracks and optional OIDC research
are not blanket prerequisites to the initial storage/HTTP lab or v1/v3 compatibility.
The hub observes/routes; the AID controller owns dosing decisions/reconciliation.

## Retained execution evidence

The [archived delivery journal](multitenant-delivery-roadmap-2026-11-02.md)
retains the original dispatches, acceptance commands, failed experiments, controls,
capacity holds and source-scoped checkpoints. Subsequent multitenant measurements belong in the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md). The [programme status](../../00-overview/PROGRAMME-STATUS.md#the-three-horizons) links the current qualification sequence.
