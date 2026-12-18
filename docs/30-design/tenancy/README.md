# Tenancy: what to read and maintain

*Living contributor and operator index. Architecture and planning references checked against the [component contracts](contracts.md), 2026-11-30.*

Start with the [runtime topology](runtime-topology.md). Follow one accepted upload to the evaluator and its followers, then see how changing replica counts affects delivery. For table ownership and restore boundaries, see the [database diagrams](../../../site/pages/multitenant-database-design.html) and [SQL guide](sql-and-migration-architecture.md).

The [component contracts](contracts.md) own the rules in force. Use the [decisions index](decisions-in-force.md) for topics outside those clauses. A design can be adopted before it is built. A measurement qualifies the candidate, workload and deployment it exercised.

## State, sequencing and decisions

| Question | Where to look |
|---|---|
| What is integrated, what is still open, and what runs next? | [Programme status](../../00-overview/PROGRAMME-STATUS.md) for the current candidate and sequence. The [work queue](../../../queue/QUEUE.md) records each item’s claim, gates and blockers. |
| How does a change reach a measured candidate? | [C7 round process](contracts.md#c7-round-process) for scoped effect tests, review and integrated qualification. [Dated coordinator rulings](execution-log.md) record adjustments for individual rounds. |
| What closes a milestone or qualifies a deployment? | [C7(11)](contracts.md#c7-round-process) for the design exit (ratified 2026-12-15) and [C7(12)](contracts.md#c7-round-process) for the cut series, equivalence and its requalification; the [cut plan](cut-plan.md#the-series-as-opened) maps slices to PRs. [Production critical path](production-critical-path.md#what-blocks-the-path-and-what-closes-it) for the evidence needed for a selected deployment and recovery envelope. |
| What did the November delivery plans cover? | [Generated milestone ledger](multitenant-delivery-dashboard.md) for source-dated claims and acceptance. [November 6 batching plan](multitenant-integration-batching-plan-2026-11-06.md) and [November 10 M5/M6 decision index](m5-m6-decision-list.md) for their original scopes. |

## Decisions and contracts

| Document | Owns |
|---|---|
| [Tenancy decisions](multitenancy-decisions.md#1-decisions) | Decision history with the original evidence and supersessions. |
| [Exit ratification, 2026-12-14](exit-ratification-2026-12-14.md) | The E6 packet the maintainer ratified on 2026-12-15: each open item closed or deferred, with the PR's stated limits. |
| [Stock image boundary, 2026-12-18](stock-image-boundary-question-2026-12-18.md) | The question, trade-off and measurements behind option A, now [C7(12) serving image](contracts.md#c7-12-serving-image). |
| [Cut plan](cut-plan.md) | The PR series from the pile to `official/dev`: inventory, slices, decisions M-1..M-9, and the series as opened. |
| [Owner authority](owner-authority.md) | Owner, root (`API_SECRET`) and admin-tool authority, token verification, shared optional OIDC and management lifetimes. |
| [Tenant admission and activity](tenant-admission-and-activity.md) | The REST component boundary, restore-aware APIs and the adopted pause/suspend activity policy with its acceptance criteria. |
| [Durable event contract](durable-event-delivery-contract-2026-11-06.md#11-maintainer-acceptance-and-experiments) | B7 consumer, checkpoint and recovery rules and the experiment contract. |
| [Write contract §9](write-contract-spec-2026-10-07.md#9-current-shared-intent-and-backend-capabilities-2026-11-05) | November 5 write-intent reference and its earlier baseline. |
| [Storage seam §11](nightscout-storage-seam-interface-2026-09-14.md#11-current-admitted-ports-and-independent-scopes-2026-11-05) | November 5 port inventory and its earlier seam census. |
| [Tenant config schema](tenant-config-schema-2026-10-27.md) | The bounded configuration schema candidate and its lab evidence. |

## Architecture guides

| Document | Owns |
|---|---|
| [Single and multitenant architecture](single-and-multitenant-architecture.md) | Mode comparison, compatibility and the [source-pinned service and restore reference](single-and-multitenant-architecture.md#current-service-composition-and-restore-integration-2026-11-07). |
| [Runtime topology](runtime-topology.md) | Reusable roles, scale envelopes, private APIs and the [logical REST/worker map](runtime-topology.md#logical-rest-cohesion-and-worker-placement). |
| [Private API composition and scaling plan](selectable-endpoints-and-api-scaling-plan.md) | Private listener addressing, role boundaries and the retained November 10 transport evidence. |
| [Realtime sharding plan](realtime-sharding-plan.md) | Static hash ownership, reconnect behavior and the retained fixed-roster move evidence. |
| [Evaluator/realtime communication](evaluator-realtime-communication.md) | Writer-owned pending work, evaluator completion, raw storage events, browser frames and notification handoff. |
| [Evaluator scaling options](../../archive/tenancy/evaluator-scaling-options-2026-11-19.md) | November scaling experiments and the decisions that selected more slices and cheaper cycles. |
| [Storage layout proposal](../../archive/tenancy/storage-layout-proposal-2026-11-23.md) | November 23–24 comparison of typed storage and tenant-hour alternatives on its named builds. |
| [Writer-driven refactor ledger](writer-driven-refactor-ledger-2026-11-20.md) | S4 join contents, pgstream retirement inventory and deferred refactors. |
| [SQL and migration architecture](sql-and-migration-architecture.md) | Table families, RLS and grants, tenant clock/order, migrations and restore inclusion. |
| [Counter and restore options](counter-and-restore-options.md) | Clinical time, history stamps, resend ordering, evaluator progress and recovery. |
| [Retained legacy history proof plan](../../archive/tenancy/postgres-tenant-clock-proof-2026-11-06.md) | Original public-history no-missed-write controls and source-scoped experiment design; not current internal CDC sequencing or dispatch. |

## Deployment

| Document | Owns |
|---|---|
| `nightscout-deploy` (sibling repository) | Configuration, the Compose and Kubernetes bindings, the edge, identity-provider profiles, Vault Agent sidecars and a tooling image built from the stock core image, which runs every serving process ([C7(12) serving image](contracts.md#c7-12-serving-image)); see the [scope split](claimed-public-names-and-deploy-companion-2026-11-09.md#2-scope-split-core-sibling-repository-hoster-private). |
| [Resource model](resource-model.md) | Proposed: per-role CPU and memory from the 3k, 5k and 10k runs, their fits, PostgreSQL memory, and the sizing and cost table for 1k–20k. |
| [Operations runbook](operations-runbook.md) | Restart, node loss, whole-installation rollback, tenant restore and the limits of the synthetic recovery drill. |
| [Deployment and rig testing](deployment-and-rig-testing.md) | Fault domains, the ed2 Compose runbook, client and rig setup, restore/restart scenarios. |
| [Deployment bindings and public names](deployment-bindings-and-public-names.md) | Kubernetes/Jsonnet resource translation, public-name lifetimes, transports and load-herd experiments. |

## Dispatch-era plans still cited by release records

These keep their route/domain design, seam plans and dated checkpoints; their
heads and "next" statements describe the original dispatch. Current runs and lane ownership are in the [execution log](execution-log.md).

| Document | Retained for |
|---|---|
| [REST delivery plan](../../archive/tenancy/multitenant-rest-api-delivery-plan-2026-11-04.md) | Route/domain coverage and handler reuse. |
| [Architecture seams plan](architecture-seams-execution-plan-2026-11-05.md) | Port composition, consolidation and caller-policy distinctions (`ARCH-*` items). |
| [Derived output boundary](derived-output-boundary-2026-11-07.md) | Output-publication ownership for `ARCH-DERIVED-FRAME`. |
| [M4 client dispatch](../../archive/tenancy/m4-client-binary-lab-packet-2026-11-06.md) | Lab hypotheses for the pinned-client campaign; the campaign record owns results. |

## Earlier analyses cited by platform specifications and gates

| Document | Retained for |
|---|---|
| [Configuration and delegation](nightscout-configuration-and-delegation-2026-09-10.md) | Delegation requirements carried as DR1–DR7 in the [authority specification](../platform/spec/authority.md). |
| [Control-plane reconciliation](nightscout-control-plane-reconciliation-2026-09-11.md) | Supersession map from the earlier cgm-remote-monitor control-plane draft to the platform specifications. |
| [Ordering translation](nightscout-seam-ordering-translation.md) | How ordering crosses the storage seam; cited by the backfix register. |
| [Owner configuration census](tenant-owner-config-surface-2026-09-15.md) | The 2026-09-15 census and DDL that `T30-*` gates read; the [dev census](../../60-research/tenancy/t30-census-dev-2026-10-27.md) re-measured it. |

## Keeping this path useful

Correct a rule in its decision or contract home and record acceptance in the
[execution log](execution-log.md) and the applicable status source. Do not append execution journals to the
roadmap or the decision reference. When a document here is superseded, follow
[document control](../../00-overview/DOCUMENT-CONTROL.md#35-changing-a-document):
move it to the archive with a retention note and an index row, and repoint every
inbound link. Correspondence drafts belong to their owning session and are
outside this index.
