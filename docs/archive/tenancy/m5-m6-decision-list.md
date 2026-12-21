# M5/M6: current decisions and next review

> **Archived 2026-12-18 from alignment `deb9cf981f` (lane KEPT-DOCS-CHECK).** History: the M6a–M7 ladder, post-deletion key retention, the restore writer census, the pool-membership evaluator partition and the fixed-cohort reference are retired. Current rules: [decisions in force](../../30-design/tenancy/decisions-in-force.md) (including its Superseded table), [C6(5,6)](../../30-design/tenancy/contracts.md#c6-isolation), [C2(1)](../../30-design/tenancy/contracts.md#c2-evaluator-realtime), [C7(11)/(12)](../../30-design/tenancy/contracts.md#c7-round-process).

*Index of the November 10 M5/M6 decision round. For later policy read [decisions in force](../../30-design/tenancy/decisions-in-force.md). The [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) owns subsequent results; the roadmap owns
acceptance; the queue owns claimed work and the execution log the recorded milestone claims. This index
records no new application measurement or promotion.*

<a id="execute-now"></a>
## November 10 decisions and proof scope

**2026-11-09 restructure.** M6 is now M6a identity and owner API, M6b lifecycle and keys,
M6c deployment trust (in `nightscout-deploy`), M6d connector sync, and M7 production
readiness ([decision](../../30-design/tenancy/multitenancy-decisions.md#m6-split-and-queue-collapse)).
The owner/OIDC native matrix runs through a disposable harness (`MT-OIDC-NATIVE`); the
grant/reservation ceremony is retired. Vault connectivity is a Vault Agent sidecar
(`DEPLOY-VAULT-AGENT`) plus a `tokenFile` read in core (`MT-VAULT-TOKEN-FILE`). The
umbrella queue items are closed as superseded; one capability item per remaining gap.


The functional M5 reference on one host is accepted in [R73](../../30-design/remedial/rc-16.0.0-integration-record.md#r73-durable-runtime-operations-batch). It includes
bounded current-state/evaluator recovery, durable alarm/request state and actual
reference-role/browser consumers, with accepted final comprehensive verification.
Publication and remote CI retain their separate records; production/default
admission and live provider/device delivery are not implied.

Reuse the [recorded proof gates](multitenant-delivery-roadmap-2026-12-18.md#current-bounded-proof-and-remaining-admission)
for source-identical evidence instead of repeating native cases for documentation
changes. New source behavior still needs affected checks and an appropriate joined
verification. Do not silently add later provider, capacity or multi-node work to
the satisfied M5 functional bar.

M6 now includes [accepted native tenant-local restore/restart and cold Compose
reference evidence](../../../reports/tenancy/operation-window-acceptance-2026-11-07/README.md).
The published ed2 candidate closes that bounded clinical restore capability;
restoring or cloning credentials/identity is a separate contract. The owner/OIDC
and internal service API work (M6a) and the lifecycle, key-retention, ownership and
single-site provisioning work (M6b) have joined acceptance records
([M6a](../../../reports/tenancy/m6a-join-2026-11-09/README.md),
[M6b](../../../reports/tenancy/m6b-join-2026-11-10/b70ad83f-acceptance/README.md));
publication state and the remaining boundaries are in the
[release contents](../../../releases/cgm-remote-monitor-16.0.0/contents.md). The
[completion schedule](multitenant-integration-batching-plan-2026-11-06.md#5-current-completion-schedule-adopted-2026-11-06)
owns assignments; the [roadmap acceptance families](multitenant-delivery-roadmap-2026-12-18.md#m5m6-acceptance-families)
own observable completion. Prefer a minimal working base with explicit later
enhancements; that preference grants no production permission or criterion waiver.

## Settled: do not ask again

| Topic | Canonical home / implementation boundary |
|---|---|
| Supported PostgreSQL writers | [Exclusive application ownership](../../30-design/tenancy/multitenancy-decisions.md#exclusive-application-postgres-ownership): declared internal components and admitted maintenance tools cooperate on write/lifecycle contracts; external direct writers are unsupported with undefined behavior. The [database ownership map](../../30-design/tenancy/sql-and-migration-architecture.md#component-ownership-and-internal-application-apis) defines command and persistence boundaries. Cooperating replicas remain possible; Kubernetes scale-out acceptance is separate. |
| Current-state recovery | [Bounded full snapshot reconciliation first](../../30-design/tenancy/multitenancy-decisions.md#m5-bounded-snapshot-reconciliation); preserve producer deletes/timestamps/replies. Cadence/capacity is measurement work. No every-transition promise. |
| Shared human authentication | [Shared optional OIDC, provider-backed renewal first](../../30-design/tenancy/multitenancy-decisions.md#shared-oidc-provider-renewal), equivalent single/multitenant support; preferred single opt-in `ENABLE=oidc`. Separate authorization adapters; no implicit root/management grant. |
| OIDC provider outage | [Existing valid access until existing expiry](../../30-design/tenancy/multitenancy-decisions.md#oidc-provider-outage-existing-access), with current local authority/session checks, no new login or renewal and unchanged sensitive-action freshness. Equivalent optional single/multitenant behavior; provider-only revocation may remain unknown until expiry/recovery. Local implementation exists; signed native outage acceptance remains UNMEASURED. |
| Alarm suppression scope and restart | [Tenant-wide group/level suppression](../../30-design/tenancy/multitenancy-decisions.md#tenant-wide-alarm-suppression), original expiry retained across restart, active-window repeats do not extend it. Per-user/device scope follows separately. |
| Notification retry responsibility | [Persist request intent before dispatch; retry same identity](../../30-design/tenancy/multitenancy-decisions.md#durable-notification-requests-and-retries). Preserve suppression/dedup/single behavior; joined notification-consumer verification required. No exactly-once external delivery claim. |
| Deletion ceremony | [Explicit request + operator confirmation; cancellable before execution; no mandatory wait](../../30-design/tenancy/multitenancy-decisions.md#preview-deletion-confirmation). Post-deletion 30-day key/artifact retention remains separate. |
| First-preview ownership changes | [Operator-assisted](../../30-design/tenancy/multitenancy-decisions.md#preview-operator-assisted-ownership); self-service co-owner/transfer follows separately. Last-owner, current authority, audit and secret boundaries remain required. |
| Same-ID restore history | [Publish ordinary forward updates and deletions](../../30-design/tenancy/multitenancy-decisions.md#restore-history-forward-correction), preserving issued history floors and client convergence. Exact physical backup fidelity remains separate. Initial reconciliation covers identities retained live or in the artifact; prior hard purges absent both retain the existing history limitation. Published ed2 cold Compose and client acceptance now cover the bounded forward-history behavior; see the operation-window evidence above. |
| Restore versus cloning | [Restore original tenant ID; clone establishes new secrets/credentials](../../30-design/tenancy/multitenancy-decisions.md#restore-identity-and-cloning). Clinical sync does not transfer credential authority. |
| Deleted-tenant keys/artifact | [Retain 30 days, then operator destroys keys](../../30-design/tenancy/multitenancy-decisions.md#tenant-deletion-key-retention). Destroy/after-window refusal still needs evidence; this does not set a deletion cancellation period. |
| Tenant-local restore and ordering | [Per-tenant/collection ordering only; pursue tenant-local insertion state](../../30-design/tenancy/multitenancy-decisions.md#tenant-local-insertion-semantics). Preserve other tenants' current state and supported client ordering. [Standalone native proof](../../../reports/tenancy/tenant-local-insertion-2026-11-07/README.md) retains its early SQL scope; later c23 native and ed2 packaged restore evidence covers the admitted fixed-cohort reference. No global restore pause selected. |
| First-preview owner surface | [Projected display catalogue](../../30-design/tenancy/multitenancy-decisions.md#owner-settings-projected-catalogue), [bounded owner thresholds and alarm enables](../../30-design/tenancy/multitenancy-decisions.md#owner-alarm-thresholds), [single-tenant-equivalent credentials, wildcards accepted as single tenant accepts them, under the operator ceiling](../../30-design/tenancy/multitenancy-decisions.md#owner-credentials-single-tenant-equivalent), [tightening applies to both and is a separate proposal](../../30-design/tenancy/multitenancy-decisions.md#permission-tightening-applies-to-both), [no owner integrations yet](../../30-design/tenancy/multitenancy-decisions.md#owner-integrations-none-first-preview). D22 floors stand. Implementation and consuming-runtime tests remain open. |
| First-preview external delivery | [No live push provider; Nightscout-to-Nightscout sync via nightscout-connect in both directions, outbound first](../../30-design/tenancy/multitenancy-decisions.md#first-preview-no-push-provider); [per-kind operator/owner credential parts](../../30-design/tenancy/multitenancy-decisions.md#integration-credential-parts); [single-tenant constants as first bounds](../../30-design/tenancy/multitenancy-decisions.md#notification-bounds-single-tenant-constants); [admission by probes and lab sync](../../30-design/tenancy/multitenancy-decisions.md#external-delivery-admission-by-probe). Pushover/Maker deferred. Connector actor and lab sync remain open. |
| M6 human session effects | [Idle/absolute lifetimes scoped to management sessions only; always-on displays unchanged](../../30-design/tenancy/multitenancy-decisions.md#human-session-idle-scope-management-only); [local-first logout, provider optional, signal-less providers admitted with disclosure](../../30-design/tenancy/multitenancy-decisions.md#human-session-logout-local-first); [fenced idempotent renewal](../../30-design/tenancy/multitenancy-decisions.md#human-session-renewal-fenced); [both browser transports, HttpOnly cookie default, headless bearer unchanged](../../30-design/tenancy/multitenancy-decisions.md#human-session-transport-cookie-default). The OIDC native matrix runs in the [M6b joined acceptance](../../../reports/tenancy/m6b-join-2026-11-10/b70ad83f-acceptance/README.md); real identity-provider interoperability is synthetic only. |
| M6 deployment and trust | [Peer-list ingress trust, one list for tenant selection and client IP](../../30-design/tenancy/multitenancy-decisions.md#deployment-ingress-peer-list-trust); [Vault Transit at every stage](../../30-design/tenancy/multitenancy-decisions.md#deployment-secrets-ladder-vault-all-stages), connected through a [Vault Agent sidecar](../../30-design/tenancy/multitenancy-decisions.md#vault-agent-sidecar) with [one AppRole per deployment](../../30-design/tenancy/multitenancy-decisions.md#vault-one-approle-per-deployment) (this replaces the earlier service-login adapter as application work); [generic OIDC adapter, Authentik intended reference subject to the Kratos proof](../../30-design/tenancy/multitenancy-decisions.md#deployment-identity-generic-adapter-authentik-reference); [admission by trust record plus live probes](../../30-design/tenancy/multitenancy-decisions.md#deployment-admission-probes-and-trust-record). Synthetic Compose edge/TLS Vault is measured at the reference scope; Vault Agent renewal/rotation probes, provider proof and production deployment remain UNMEASURED. |
| Single-site OIDC identity list | [Each start re-applies the list; list-managed people taken off it are removed](../../30-design/tenancy/multitenancy-decisions.md#single-site-oidc-list-authoritative); fallback roles for unlisted people. `MT-OIDC-SINGLE-PROVISION` carries the implementation. |
| Deployment tree home | [`nightscout-deploy` holds the Compose tree from the next #8898 batch on](../../30-design/tenancy/multitenancy-decisions.md#deploy-tree-home-now); core keeps only the fixture its own tests boot. Refines the [2026-11-09 move](../../30-design/tenancy/multitenancy-decisions.md#deploy-tree-lives-in-nightscout-deploy). |
| Activity policy | [Pause and suspend, no third state](../../30-design/tenancy/multitenancy-decisions.md#activity-is-pause-suspend); [owner may pause](../../30-design/tenancy/multitenancy-decisions.md#owner-may-pause); [deletion request pauses](../../30-design/tenancy/multitenancy-decisions.md#deletion-request-auto-pauses); [activity row always provisioned](../../30-design/tenancy/multitenancy-decisions.md#activity-row-always-provisioned); [423 refusal codes](../../30-design/tenancy/multitenancy-decisions.md#suspended-refusal-423). The [admission and activity guide](../../30-design/tenancy/runtime-topology.md#tenant-admission-activity-and-restore) holds mechanism and acceptance; `MT-ACTIVITY-ELIGIBILITY` carries implementation. |
| Root and admin tools | [Tenant `API_SECRET` has single-site parity](../../30-design/tenancy/multitenancy-decisions.md#tenant-root-single-site-parity); [root may edit any subject, not the last owner](../../30-design/tenancy/multitenancy-decisions.md#root-may-edit-owner-subjects); [role edit/delete rules](../../30-design/tenancy/multitenancy-decisions.md#root-role-edit-delete); [grant ceiling `*` by default](../../30-design/tenancy/multitenancy-decisions.md#root-grant-ceiling-default-all); [admin-role subjects use the admin tools](../../30-design/tenancy/multitenancy-decisions.md#admin-role-subjects-use-admin-tools). [Owner authority](../../30-design/tenancy/owner-authority.md) states the rules; `MT-ROOT-ADMIN-PARITY` carries implementation. |
| Restore census and ownership phase | [Census admits identities whose grants exclude clinical tables; ownership operations need an active tenant](../../30-design/tenancy/multitenancy-decisions.md#restore-census-and-ownership-phase); [counter writers are refused too, ownership changes allowed during export](../../30-design/tenancy/multitenancy-decisions.md#restore-census-counter-writers). |
| Export removal at key destruction | [Key destruction removes the export file it knows by digest](../../30-design/tenancy/multitenancy-decisions.md#key-destruction-removes-export); [no retry of a failed removal](../../30-design/tenancy/multitenancy-decisions.md#export-removal-no-retry). |
| Admin listener address | [Same address as the public API on a different port is allowed](../../30-design/tenancy/multitenancy-decisions.md#admin-plane-same-address-different-port); never every interface; non-loopback still needs the acknowledgement. |
| Internal listener | [One `serve.internal` listener per role, Ory-style host/port or socket](../../30-design/tenancy/multitenancy-decisions.md#internal-listener-ory-pattern) with a socket default; [graceful shutdown with a deadline](../../30-design/tenancy/multitenancy-decisions.md#internal-listener-graceful-shutdown). `MT-ENDPOINT-TRANSPORT` carries implementation. |
| Evaluator revision and alarm repeat | [Revision changes only on content change; targeted consumer wake](../../30-design/tenancy/multitenancy-decisions.md#evaluator-revision-on-content-change); [active alarms repeat on their own clock equal to the single-site heartbeat](../../30-design/tenancy/multitenancy-decisions.md#alarm-repeat-clock). BF-231, `MT-CONSUMER-STALE-RESELECT`. |
| Legacy authority and management split | [Reader clamp withdrawn; preserve own-tenant credentials](../../30-design/tenancy/multitenancy-decisions.md#multitenant-promotion-bars-2026-11-06); [owner authority](../../30-design/tenancy/owner-authority.md) governs separate management audience, current authority and adopted lifetimes. |
| Socket writer and recovery direction | [D23](../../30-design/tenancy/multitenancy-decisions.md#d23): realtime forwards to API with existing protocol/source; failure gives no acknowledgement. First runtime proof uses separate roles on one machine. No multi-node lease claim. |

## Human policy review

These are bounded topics for a concrete proposal, not blanket implementation stops.
A recommendation remains a proposal until recorded in release decisions.
Shared OIDC/provider-backed renewal, bounded existing access during provider outage
and tenant-wide alarm suppression are adopted.
Review remaining session effects and operational parameters while implementation continues.
Notification retry responsibility and deletion ceremony policy are settled. Their
bounded proofs do not resolve live-provider admission or wider M6 identity/trust.
The first-preview owner surface (settings, thresholds, credentials, integrations) is settled.
The first-preview external delivery channel (no push provider; Nightscout-to-Nightscout sync) is settled.
M6 human session effects (idle scope, logout, renewal, transport) are settled.
M6 deployment and trust (ingress peer-list trust, one-provider secrets ladder, generic OIDC adapter with Authentik as intended reference, probe-plus-record admission) are settled.
Vault Agent scope is settled: [one AppRole per deployment](../../30-design/tenancy/multitenancy-decisions.md#vault-one-approle-per-deployment); tenant separation at Vault is not a goal.
Evaluator partitioning is settled in direction: [member count and ordinal flag with a pool-membership table](../../30-design/tenancy/multitenancy-decisions.md#evaluator-static-partition).

The 2026-11-10 decisions (activity policy, root and admin tools, restore census, export removal, admin listener address, internal listener, evaluator revision and alarm repeat) are rows in the table above. No human-policy topic is open.

The [owner lifecycle packet](owner-lifecycle-decision-packet-2026-11-06.md)
retains source surveys and alternatives; its recommended grace periods, invitation
lifetimes and self-service operations are not approved defaults. The [earlier
open-decision note](multitenant-open-decisions-2026-11-06.md) preserves already
answered A questions, not the current backlog.

The [counter and restore options analysis](../../30-design/tenancy/counter-and-restore-options.md)
separates the tenant-local history clock from internal insertion order. The admitted tenant-local insertion allocator already preserves supported
per-tenant/collection order. It does not replace public update/delete history or
internal transaction coverage. Physical and logical backup fidelity retain their
separate contracts.

## From preview to production

The [production critical path](../../30-design/tenancy/production-critical-path.md) maps these adopted
requirements to closing evidence and conditional topology choices. It separates
M6 completion, a coherent released candidate and per-deployment production
admission. Its proposed one-cohort scope and HA deferrals are not adopted policy.

## Measure before setting limits

Decision 2026-11-09 ([row](../../30-design/tenancy/multitenancy-decisions.md#m7-envelope-measured-not-declared)):
the envelope is measured first, not declared. `MT-BENCH-BASELINE` benchmarks the
one-host reference at stepped synthetic tenant counts with a hot tenant and
publishes p50/p95/p99 latency, socket fanout, evaluator cycle time, pool/lock
waits, CPU and memory per role, disk per tenant-day and reconnect recovery.
`MT-BENCH-CONTRAST` runs the same workload against the shapes operators run today
(N single-tenant Mongo processes; the per-site process model) and reports the
comparison side by side. `MT-SCALE-UNBOUND` proves each component scales
horizontally or vertically as intended and itemises any binding with `file:line`.
Limits, polling cadence and replay horizons are then set from those numbers.
Use the [experiment contract](durable-event-delivery-contract-2026-11-06.md#11-maintainer-acceptance-and-experiments)
for oracle and control design. Nothing here is a prerequisite to current
correctness work, and no number is invented from functional passes.

## Reviewing and closing a topic

Bring one topic with current code anchors, user/operator effect, compatibility,
recommendation, alternatives, reproduced evidence and named unknowns. Record the
answer once in release decisions, link it here, and update the acceptance family.
Do not add per-commit journals. The coordinator maps each required family to an
actual source/command/artifact/verdict and records any explicit deferral before
milestone promotion. M5/M6, real-data/identity admission and production/default
role enablement remain separate claims.
