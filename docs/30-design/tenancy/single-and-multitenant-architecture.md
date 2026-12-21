# Single and multitenant Nightscout: architecture and compatibility

*Living contributor reference. Read-derived from the November 30 contracts; release status checked 2026-12-18 against `official/dev` `8921ebaa2`. For role placement, delivery paths and planning, start with [How multitenant Nightscout works](runtime-topology.md).*

<a id="what-ships-in-1600"></a>
## What ships in 16.0.0 and how it is labelled

Both modes are **merged** to `official/dev` `8921ebaa2` (2026-12-18: #8989 and #8991–#8994). They are not yet released and go out together in 16.0.0 ([release decision](../../../releases/cgm-remote-monitor-16.0.0/decisions.md)).

| | Single site (`single`, MongoDB) | Multitenant roles (`nightscout multitenant <role>`, PostgreSQL) |
|---|---|---|
| Label | The supported release. | **Alpha/beta**: not yet recommended for sites people rely on for alarms. |
| Behaviour change | Unchanged, except the items in [changes a single site notices](cut-plan.md#6-changes-a-single-site-notices). Each is listed in the release notes. | New. It behaves as a single site inside the client corpus ([C4](contracts.md#c4-record-identity-writes)); the contracts' **Limits** state where it differs. |
| Started by | The usual `server.js` or `nightscout` start. Nothing multitenant runs unless an operator starts a role. | An operator's deployment ([nightscout-deploy](README.md#deployment)) running the stock image ([C7(12) serving image](contracts.md#c7-12-serving-image)). |
| Schema | MongoDB, unchanged. The PostgreSQL migrations do not apply. | Forward-only migrations from `8921ebaa2` ([C3(7)](contracts.md#c3-storage-catalogue)). Going back a release means restoring a backup. |
| Known gaps at release | The release notes' known issues and the [backfix register](../remedial/nightscout-backfix-register.md). | No delay after a failed sign-in (BF-263, fixed after the release). Alarms reach only connected viewers, with no Pushover, IFTTT or Loop push ([first-preview-no-push-provider](multitenancy-decisions.md#first-preview-no-push-provider)). No `dbsize`. A 24 h soak verdict is missing ([open questions](decisions-in-force.md#open-design-questions-2026-12-18)). |

Every installation also installs the new libraries (`pg`, `pg-copy-streams`, `@prometheus-io/client`, `openid-client`, `jose`). A single site does not use PostgreSQL. Its boot loads the OIDC sign-in modules, which do nothing unless `ENABLE=oidc` is set ([cut plan §6](cut-plan.md#6-changes-a-single-site-notices), item 10).

## The two executable paths

| What a client depends on | Single site | Multitenant |
|---|---|---|
| Site and authority | The site runs its own configured server. | A trusted host resolves to a stable tenant ID. Credentials and current grants must authorize the operation on that tenant. |
| Clinical writes and history | Existing handlers use the site's MongoDB storage path. | Equivalent API replicas run version-specific handlers, apply shared normalization and write rules, and commit to PostgreSQL in a tenant-bound transaction. The write clock orders public history. |
| Display and alarms | The resident Nightscout process reloads its data and runs the plugins. | The owning evaluator computes durable clinical output. The owning realtime worker reads the committed display window to build a frame. A frame and an alarm can reach a viewer independently. |
| Restore | The operator's site and database form the recovery boundary. | The operator suspends and drains the affected tenant, replaces data under its generation fence and activates it. Other tenants can continue serving. |

[C2(1–10), delivery](contracts.md#c2-evaluator-realtime) · [C4(1–8), write compatibility](contracts.md#c4-record-identity-writes) · [C6(1–7), authority and recovery](contracts.md#c6-isolation)

The supported combinations are `single` on MongoDB and the multitenant roles on PostgreSQL with RLS ([d1](multitenancy-decisions.md#d1), [d4](multitenancy-decisions.md#d4)). Single-site PostgreSQL, multitenant MongoDB and SQLite are not supported deployments.

<a id="how-compatibility-is-compared"></a>
## How compatibility is compared

Compatibility means what the client corpus sends and relies on: inside the corpus both modes match a single site, and behaviour outside it is unspecified ([C4](contracts.md#c4-record-identity-writes)). Compare adjacent builds directly, never by a chain of inferences:

| Comparison | What it shows |
|---|---|
| Released single site against current dev | Intended corrections and preserved client quirks, each recorded in the release decisions or the backfix register. |
| Current dev against the PR in single mode | Regressions in the shared seam and composition, independent of PostgreSQL differences. |
| The PR in single mode against the PR in multitenant mode | Admitted routes, stored outcomes, identity, isolation and current authority. |
| A pinned client workflow against each applicable endpoint | Handshake, read, write, retry, refusal, defaults, ordering, batches and delete and history behaviour. |

Each case names its client or source pin, endpoint and settings, expected observable behaviour and the basis for any intended change. Compare logical contents, status and headers, identity, per-item replies and history, keeping omitted, null, zero and false distinct. JSONB logical equality is accepted; BSON field order is not claimed. A PostgreSQL sort over more than five keys refuses as unsupported, an intentional PostgreSQL-only difference ([promotion decisions](multitenancy-decisions.md#multitenant-promotion-bars-2026-11-06); `MAX_SORT_KEYS` in `lib/storage/postgres-filter.js:61,677` at `official/dev` `8921ebaa2`, read-derived).

## What the write seam made possible

Storage reads and write intents accept a backend supplied by the application. Version-specific handlers can therefore share normalization, response shapes and resend rules. Running `single` still uses MongoDB and its resident clinical runtime. In multitenant mode, shared handler code receives a tenant-specific context and a PostgreSQL transaction. Compatibility covers the operations and outcomes that clients actually use. For example, a supported resend needs to find the same logical record, and a client's v3 history cursor must see later committed changes. [C4(3–8)](contracts.md#c4-record-identity-writes)

## Isolation extends beyond the write boundary

A request binds clinical reads, writes and settings to the resolved tenant and verifies current credentials and grants. Socket subscriptions and delivery have their own authority checks. A restore invalidates retained windows by generation. The trusted evaluator may discover work across specified operational tables, while its clinical reads stay tenant-bound. [C2(4–9)](contracts.md#c2-evaluator-realtime) · [C6(1–7)](contracts.md#c6-isolation)

<a id="what-the-proofs-can-inform"></a>
<a id="what-evidence-supports-compatibility"></a>
## What the earlier proofs can inform

<a id="current-bounded-compatibility"></a>
<a id="current-service-composition-and-restore-integration-2026-11-07"></a>
<a id="november-7-service-composition-and-restore-reference"></a>

| Evidence | Result and scope |
|---|---|
| November 7 separate-process and Compose acceptance | Tenant B progressed while A was suspended on the tested configurations. The ed2 image exercised packaged UI/API/socket and ordinary restore. The native and browser results have their own c23 source. The original controller used a fixed participant roster. [Acceptance records](../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md) · [Captured service and restore sequence](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/single-and-multitenant-architecture.md#november-7-service-composition-and-restore-reference) |
| Pinned clients and source-pattern corpus | The records identify the clients, requests and stored outcomes executed against each build. [ed2 client record](../../../reports/tenancy/operation-window-acceptance-2026-11-07/ed2-clients-accepted.json) · [39f4 enabled corpus](../../../reports/tenancy/operation-window-acceptance-2026-11-07/39f4-corpus-accepted/README.md) |
| Shared writes and derived calculations | The source survey at core `83582e87` identifies which hooks preserve the MongoDB path. The f0 characterization compared selected evaluator and API-derived properties with pinned inputs and settings. [Captured source inventory](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/single-and-multitenant-architecture.md#what-actually-changed-in-shared-code) · [Derived-output experiment](../../../reports/tenancy/derived-output-2026-11-07/README.md) |
| Older releases | The November 5 comparison records the release, dev and PR sources, included operations, omissions and residuals. [Bounded comparison](../../../reports/compat-refresh-2026-11-05/README.md) · [R42 final-head capture](../../../reports/compat-rest-next-2026-11-05/README.md) |

<a id="what-actually-changed-in-shared-code"></a>
<a id="what-the-preview-holds-at-83582e87"></a>
<a id="retained-earlier-comparisons-r40r64"></a>
<a id="new-nightscout-versus-older-releases"></a>
<a id="hypothetical-third-backend-smell-test"></a>

The [retained November comparison](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/4eefa11fed41e8e929a833b0d422dd3b17b06c4b/docs/30-design/tenancy/single-and-multitenant-architecture.md) preserves the R40–R64 results, older-release comparisons, optional-backend thought experiment and preview-only route inventory with their source pins.

<a id="remaining-evidence-gaps-and-next-work"></a>
## Current qualification

Use [programme status](../../00-overview/PROGRAMME-STATUS.md) and the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) for current evidence. Deployment admission depends on the selected workload, ingress, authority, lifecycle and recovery behaviour. [Production criteria](production-critical-path.md#what-blocks-the-path-and-what-closes-it)
