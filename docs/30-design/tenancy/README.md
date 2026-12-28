# Tenancy: what to read and maintain

*Living contributor and operator index. Architecture and planning references checked against the [component contracts](contracts.md), 2026-11-30; release status checked 2026-12-18.*

**Release status (2026-12-18).** The multitenant roles are **merged** to `official/dev` at `8921ebaa2` (#8989, #8991–#8994) and ship in 16.0.0 as **beta**. A single site changes only as the [cut plan §6](cut-plan.md#6-changes-a-single-site-notices) lists. Schema changes are forward-only from this merge ([C3(7)](contracts.md#c3-storage-catalogue)). [What ships and how it is labelled](single-and-multitenant-architecture.md#what-ships-in-1600) · [open design questions](decisions-in-force.md#open-design-questions-2026-12-18)

Start with the [runtime topology](runtime-topology.md). Follow one accepted upload to the evaluator and its followers, then see how changing replica counts affects delivery. For table ownership and restore boundaries, see the [database diagrams](../../../site/pages/multitenant-database-design.html) and [SQL guide](sql-and-migration-architecture.md).

The [component contracts](contracts.md) own the rules in force. Use the [decisions index](decisions-in-force.md) for topics outside those clauses. A design can be adopted before it is built. A measurement qualifies the candidate, workload and deployment it exercised.

## State, sequencing and decisions

| Question | Where to look |
|---|---|
| What is integrated, what is still open, and what runs next? | [Programme status](../../00-overview/PROGRAMME-STATUS.md) for the current candidate and sequence. The [work queue](../../../queue/QUEUE.md) records each item’s claim, gates and blockers. |
| What waits behind the 16.0.0 tag for multitenant parity? | [Parity after 16.0.0](parity-after-16.md): the 13 branches, what was measured, decisions and open questions. |
| How does a change reach a measured candidate? | [C7 round process](contracts.md#c7-round-process) for scoped effect tests, review and integrated qualification. Coordinator rulings for individual rounds were findings for that round, not standing rules; those up to 2026-12-18 are in the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) as last tracked. |
| What closes a milestone or qualifies a deployment? | [C7(11)](contracts.md#c7-round-process) for the design exit (ratified 2026-12-15) and [C7(12)](contracts.md#c7-round-process) for the cut series, equivalence and its requalification; the [cut plan](cut-plan.md#the-series-as-opened) maps slices to PRs. [Production critical path](production-critical-path.md#what-blocks-the-path-and-what-closes-it) for the evidence needed for a selected deployment and recovery envelope. |

## Decisions and contracts

| Document | Owns |
|---|---|
| [Decisions in force](decisions-in-force.md) | The index of rules outside the contracts, and the [open design questions after the 16.0.0 merge](decisions-in-force.md#open-design-questions-2026-12-18). |
| [Tenancy decisions](multitenancy-decisions.md#1-decisions) | Decision history with the original evidence and supersessions. |
| [Exit ratification, 2026-12-14](exit-ratification-2026-12-14.md) | The E6 packet the maintainer ratified on 2026-12-15: each open item closed or deferred, with the PR's stated limits. |
| [Stock image boundary, 2026-12-18](stock-image-boundary-question-2026-12-18.md) | The question, trade-off and measurements behind option A, now [C7(12) serving image](contracts.md#c7-12-serving-image). |
| [Cut plan](cut-plan.md) | The PR series from the pile to `official/dev`: inventory, slices, decisions M-1..M-9, and the series as opened and merged (2026-12-18, `8921ebaa2`). |
| [Owner authority](owner-authority.md) | Owner, root (`API_SECRET`) and admin-tool authority, the headless owner surface and configuration reads, token verification, shared optional OIDC and management lifetimes. |
| [Write contract §9](write-contract-spec-2026-10-07.md#9-current-shared-intent-and-backend-capabilities-2026-11-05) | November 5 write-intent reference and its earlier baseline. |
| [Storage seam §11](nightscout-storage-seam-interface-2026-09-14.md#11-current-admitted-ports-and-independent-scopes-2026-11-05) | November 5 port inventory and its earlier seam census. |

## Architecture guides

| Document | Owns |
|---|---|
| [Single and multitenant architecture](single-and-multitenant-architecture.md) | Mode comparison, [how compatibility is compared](single-and-multitenant-architecture.md#how-compatibility-is-compared) and the [source-pinned service and restore reference](single-and-multitenant-architecture.md#current-service-composition-and-restore-integration-2026-11-07). |
| [Runtime topology](runtime-topology.md) | Reusable roles, scale envelopes, private APIs, the [logical REST/worker map](runtime-topology.md#logical-rest-cohesion-and-worker-placement) and [tenant admission, activity and restore](runtime-topology.md#tenant-admission-activity-and-restore). |
| [Private API composition and scaling plan](selectable-endpoints-and-api-scaling-plan.md) | Private listener addressing, role boundaries and the retained November 10 transport evidence. |
| [Realtime sharding plan](realtime-sharding-plan.md) | Static hash ownership, reconnect behavior and the retained fixed-roster move evidence. |
| [Evaluator/realtime communication](evaluator-realtime-communication.md) | Writer-owned pending work, evaluator completion, raw storage events, browser frames and notification handoff. |
| [Writer-driven refactor ledger](writer-driven-refactor-ledger-2026-11-20.md) | S4 join contents, pgstream retirement inventory and deferred refactors. |
| [SQL and migration architecture](sql-and-migration-architecture.md) | Table families, RLS and grants, tenant clock/order, migrations and restore inclusion. |
| [Counter and restore options](counter-and-restore-options.md) | Clinical time, history stamps, resend ordering, evaluator progress and recovery. |
| [Retained legacy history proof plan](../../archive/tenancy/postgres-tenant-clock-proof-2026-11-06.md) | Original public-history no-missed-write controls and source-scoped experiment design; not current internal CDC sequencing or dispatch. |

## Deployment

| Document | Owns |
|---|---|
| `nightscout-deploy` (sibling repository) | Configuration, the Compose and Kubernetes bindings, the edge, identity-provider profiles, Vault Agent sidecars and a tooling image built from the stock core image, which runs every serving process ([C7(12) serving image](contracts.md#c7-12-serving-image)). |
| [Resource model](resource-model.md) | Reference sheet (not a contract): per-role CPU and memory from the 3k, 5k and 10k runs, their fits, PostgreSQL memory, and the sizing and cost table for 1k–20k. |
| [Operations runbook](operations-runbook.md) | Restart, node loss, whole-installation rollback, tenant restore and the limits of the synthetic recovery drill. |
| [Deployment and rig testing](deployment-and-rig-testing.md) | Which experiment answers which question, concurrent experiments, where a restriction comes from, and fault domains. The November ed2 Compose runbook is [archived](../../archive/tenancy/ed2-compose-runbook-2026-11-07.md). |
| [Deployment bindings and public names](deployment-bindings-and-public-names.md) | Kubernetes/Jsonnet resource translation, public-name lifetimes, transports and load-herd experiments. |

## Earlier analyses cited by platform specifications and gates

| Document | Retained for |
|---|---|
| [Configuration and delegation](nightscout-configuration-and-delegation-2026-09-10.md) | Delegation requirements carried as DR1–DR7 in the [authority specification](../platform/spec/authority.md). |
| [Control-plane reconciliation](nightscout-control-plane-reconciliation-2026-09-11.md) | Supersession map from the earlier cgm-remote-monitor control-plane draft to the platform specifications. |
| [Ordering translation](nightscout-seam-ordering-translation.md) | How ordering crosses the storage seam; cited by the backfix register. |
| [Owner configuration census](tenant-owner-config-surface-2026-09-15.md) | The 2026-09-15 census and DDL that `T30-*` gates read; the [dev census](../../60-research/tenancy/t30-census-dev-2026-10-27.md) re-measured it. |

## Keeping this path useful

Correct a rule in its decision or contract home and record acceptance, with its conditions, in the
applicable status source. Execution journals stay local and untracked (see `AGENTS.md` section 5);
do not append them to a living guide or the decision reference. When a document here is superseded, follow
[document control](../../00-overview/DOCUMENT-CONTROL.md#35-changing-a-document):
move it to the archive with a retention note and an index row, and repoint every
inbound link. Correspondence drafts belong to their owning session and are
outside this index. The November delivery roadmap, superseded plans, proposals, snapshots and drafts are indexed in the
[tenancy archive](../../archive/tenancy/README.md).
