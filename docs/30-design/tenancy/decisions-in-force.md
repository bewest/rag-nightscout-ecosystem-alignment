# Multitenant decisions in force

*Contributor-facing living index, read-derived. The [component contracts](contracts.md) hold consolidated rulings. The remaining [decision rows](multitenancy-decisions.md) hold their policy and evidence. [Programme status](../../00-overview/PROGRAMME-STATUS.md) links current execution and qualification.*

## Component contracts (read these first)

Since 2026-11-29 the decisions are held as eight [component contracts](contracts.md). A row consolidated into a contract is cited through the contract; it is listed here only through that contract, and the row keeps its history and evidence.

- [C1 device-status stream](contracts.md#c1-devicestatus-stream) — the two-tier hot and sealed device-status layout, its identity and day bounds.
- [C2 evaluator output and realtime delivery](contracts.md#c2-evaluator-realtime) — the api as sole writer, the evaluator's checkpoint, realtime built from a window read, alarm idempotence.
- [C3 storage catalogue invariants](contracts.md#c3-storage-catalogue) — one layout per collection, leakproof lookups, machinery admission, the squashed baseline and forward-only migrations (C3(7)).
- [C4 record identity and the write contract](contracts.md#c4-record-identity-writes) — identifiers, resend and duplicate rules, normalization, chunked batch writes, the write clock.
- [C5 capacity, latency and sizing](contracts.md#c5-capacity-latency) — the product-property gates, latency as a reported signal, K sizing, readiness and benchmark cases.
- [C6 tenancy security and isolation](contracts.md#c6-isolation) — roles, RLS bindings, definer lookups, restore under a generation fence.
- [C7 round process](contracts.md#c7-round-process) — round integration and evidence, testing policy, pruning and load spreading.
- [C8 evaluator memory and residency](contracts.md#c8-evaluator-memory) — resident windows, the four switch mechanisms, the memory plan.

## In force

Rows marked **deferred** or **proposed** record a direction that is not yet adopted behavior.

### Programme

- **Design exit, 2026-12-15:** the maintainer ratified C1–C8 as the frozen design (E6); the design and implementation phase is closed and the cut began. [C7(11)](contracts.md#c7-round-process) · [exit ratification](exit-ratification-2026-12-14.md) · [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) row "E6 ratified; the design and implementation phase is closed (2026-12-15)".
- **Series merged, 2026-12-18 (maintainer):** #8989, #8991, #8992, #8993 and #8994 merged to `official/dev` as one stack; `8921ebaa2`'s tree equals the tested PR-MT head `bfbe811da`. Status: **merged**, not released. 16.0.0 ships the multitenant roles as beta; single-site behaviour changes only as [cut plan §6](cut-plan.md#6-changes-a-single-site-notices) lists; BF-263 (no failed sign-in delay on the multitenant API) is fixed after the release ([release decision](../../../releases/cgm-remote-monitor-16.0.0/decisions.md)). #8898, the pile, stays open until the maintainer closes it with links ([C7(12)](contracts.md#c7-round-process)). [Execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) row "The series is merged to `official/dev`".
- **Rulings, 2026-12-16:** admin, tenant-admin and vcpool run the api's Vault Agent sidecar, no core change; the series goes upstream as stacked PRs A → D → E → F plus G, merged from the bottom, and PR-MT is one PR reviewed by commit ([C7(12)](contracts.md#c7-round-process), [cut plan](cut-plan.md)); migrations are forward-only from PR-MT's opening (#8994, 2026-12-17), and since the merge every file in `official/dev` `8921ebaa2`'s `migrations/postgres/` is fixed history ([C3(7)](contracts.md#c3-storage-catalogue)); multitenant alarms and acks follow the single-site model, retried notifications keep emission order ([C2(8)](contracts.md#c2-evaluator-realtime)). [Execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) rows dated 2026-12-16.
- <a id="per-tenant-environment"></a>**per-tenant-environment, 2026-12-18** (maintainer; stands from the 2026-11-27 ruling, [roadmap section 4.8](legacy-migration-roadmap-2026-11-27.md#48-settings-cohorts-and-signals-maintainer-2026-11-27)): each tenant stores what its legacy environment held, minus deployment-level names, with secrets in the secrets component. The api and the evaluator run the single-site settings parser on that document per tenant, and provisioning validates it at enroll. **Alarm parity:** a default tenant raises the same alarms as a default single site (`ALARM_TYPES` gives `ar2` or `simplealarms` as on a single site). **Precedence:** an owner value or an operator pin always applies; an operator default applies only where the tenant document is silent for that setting; a code default never overrides either (the parse already holds the single-site default). **Reads with** [d22](multitenancy-decisions.md#d22) (code floors, operator defaults, bounds and pins, owner values) and [owner-settings-projected-catalogue](multitenancy-decisions.md#owner-settings-projected-catalogue): the document is the tenant's own baseline, so it outranks an operator default; the owner still writes only the catalogue names, and the floors still bound anonymous access. Mechanism, read-derived on #8994 (`official/claude/cut-pr-mt-20261217` at `5a57584e41`): `lib/server/tenant-app/environment.js:152-159` (the parse and the layering), `lib/tenant-environment/names.js:33-40` (deployment, root, access, delivery and secret classes), `lib/tenant-registry/provision.js:114-136` (enroll validation). Parity is reproduced by `tests/tenant-alarm-parity.test.js` (seven environments, alarm configuration and the alarms raised over synthetic histories; red when `ALARM_TYPES` is dropped from the tenant parse), on #8994 at `a3a130d11` (from `6ffd34946`), not merged.
- <a id="switchover-duplicate-not-missing"></a>**switchover-duplicate-not-missing, 2026-12-18** (maintainer; basis [roadmap sections 4.6, 4.7, 4.10 and questions 6 and 7](legacy-migration-roadmap-2026-11-27.md), which stand): during a switchover both sides may alarm for minutes; a duplicate alarm is accepted and a missing alarm never is. So the flip makes the new side active before it routes to it and deactivates the old side last; rollback mirrors it. The current operator procedure is [Switching a site from a legacy deployment](operations-runbook.md#switching-a-site-from-a-legacy-deployment); the three independent controls (activity, legacy worker, route) and independent idempotent steps composed by the platform stand. *Amended 2026-12-18 (maintainer):* the clean period before a switch is a few hours of clean comparisons, an operator step rather than a setting (the switch's own final comparison is the check); `enroll` takes no activity state, every tenant starts active, and the operator suspends a stopped site through the admin API before routing to it (`POST /v1/tenants/{id}/activity/{suspend|unsuspend|pause|unpause}`, `nightscout admin suspend`; no verb lifts the suspension of a confirmed deletion, per tenant-deletion-irreversible). Fixed on #8994 at `a3a130d11`, not merged.
- **Serving image, 2026-12-17:** [stock-image-serves-every-role](#stock-image-serves-every-role) ([C7(12)](contracts.md#c7-12-serving-image)).
- [wave1-clean-sources-only](multitenancy-decisions.md#wave1-clean-sources-only) — **2026-11-28**: first staff wave moves clean, complete sources only; the platform refuses delivery and routing on a red load.
- [migration-translation-bounded](multitenancy-decisions.md#migration-translation-bounded) — **2026-11-28**: B1, translate what writers and clients produce, refuse and list the rest; numeric `_id` stays refused.
- [Readiness, benchmark and fixtures](contracts.md#c5-capacity-latency) — C5(3–5) defines the distinct workload cases, headroom rule, sealer qualification and materialization policy. The [round-3 evidence decision](multitenancy-decisions.md#round3-evidence-pruned) records that round’s allocation.

- [batch-partial-commit](multitenancy-decisions.md#batch-partial-commit) (partly in C1, C4) — **2026-11-28**: entries and treatments arrays chunk; device status stays one transaction; partial commit answers `STORAGE_COMMIT_UNKNOWN`.
- [legacy-move-identity-rules](multitenancy-decisions.md#legacy-move-identity-rules) — **2026-11-28**: derived stable ObjectIds, merge in staging, refuse missing clinical collections, list missing others.
- [connector-nightscout-source-single-site-parity](multitenancy-decisions.md#connector-nightscout-source-single-site-parity) — **2026-11-28**: a Nightscout source in a tenant's settings runs in the connector pool as on a single site, its API secret in the tenant's Vault (merged, `official/dev` `8921ebaa2`: `lib/tenant-connector/environment-source.js:13`).
- [devicestatus-stream-contract](multitenancy-decisions.md#devicestatus-stream-contract) — **2026-11-29, ratified**: device status is a two-tier per-tenant stream: hot rows (edits in place), immutable sealed tenant-days (whole-day rewrite), identity per day, time- or cursor-bounded reads, hinted by-id access with a counted fallback; consolidates five device-status rows.

### Data model, storage and isolation

- [d1](multitenancy-decisions.md#d1) — Multitenant service is the design target; self-hosted single-tenant stays first-class permanently.
- [d4](multitenancy-decisions.md#d4) — MongoDB stays permanent for single-tenant sites; adapter changes preserve single-tenant behavior.
- [D11 clinical storage](multitenancy-decisions.md#d11) — [C1(1–7)](contracts.md#c1-devicestatus-stream) governs the hot/sealed device-status stream. [C3(3)](contracts.md#c3-storage-catalogue) covers typed entries and treatments.
- [d18](multitenancy-decisions.md#d18) — Well-known and controller-owned typed declarations; the hub records and observes, never derives dosing state.
- [d19](multitenancy-decisions.md#d19) — Content-addressed definitions separate from leased instances; one device source of record per channel role.
- [view-reads-total-order](multitenancy-decisions.md#view-reads-total-order) — Explicit total order, one rule in SQL and in process; the tie key is now `_id` ([id-tie-break](multitenancy-decisions.md#id-tie-break)).
- [One multitenant layout](contracts.md#c3-storage-catalogue) — C3(3) defines the serving layout per collection and the catalogue transition.

### Roles, listeners and horizontal shape

- [d5](multitenancy-decisions.md#d5) — One core; stateless `api`, change-driven `evaluator`, fan-out `realtime`, connector `vcpool`; `single` keeps its server.
- [d16](multitenancy-decisions.md#d16) — Separate data, owner and operator sockets, multiplexed by tenant, not duplicated per tenant.
- [d21](multitenancy-decisions.md#d21) — One executable: `single`, `multitenant <role>[,<role>…]` and operator tools.
- [admin-plane-same-address-different-port](multitenancy-decisions.md#admin-plane-same-address-different-port) — Admin listener may share the API address on another port; never all interfaces.
- [internal-service-contracts](multitenancy-decisions.md#internal-service-contracts) — Internal APIs: separate service contracts per listener; no new bearer authentication (narrowed by [internal-listener-ory-pattern](multitenancy-decisions.md#internal-listener-ory-pattern)).
- [internal-listener-ory-pattern](multitenancy-decisions.md#internal-listener-ory-pattern) — One private `serve.internal` listener per role, Ory-style (narrowed by [k1-per-role-deployments](multitenancy-decisions.md#k1-per-role-deployments)).
- [internal-listener-graceful-shutdown](multitenancy-decisions.md#internal-listener-graceful-shutdown) — On SIGTERM the internal listener drains in-flight calls up to a deadline.
- [legacy-topology-retirement](multitenancy-decisions.md#legacy-topology-retirement) — Legacy pools and leases retire. [Writer-driven transport](multitenancy-decisions.md#writer-driven-transport-direction) replaces the native stream input.
- [pool-primitive-shared](multitenancy-decisions.md#pool-primitive-shared) — One pool-membership primitive, kinds kept separate (narrowed by [legacy-topology-retirement](multitenancy-decisions.md#legacy-topology-retirement): kept for connectors).
- [pool-member-hygiene](multitenancy-decisions.md#pool-member-hygiene) — Pool members reclaim stale sockets and wait-and-alert instead of exiting.
- [cohort-pod-not-scaled](multitenancy-decisions.md#cohort-pod-not-scaled) — Never scale the all-roles monolith horizontally (narrowed by [k1-per-role-deployments](multitenancy-decisions.md#k1-per-role-deployments)).
- [vcpool-egress-capacity](multitenancy-decisions.md#vcpool-egress-capacity) — Connector pools are sized against upstream quotas, with enough IPs; core reports upstream refusals per route and vendor.
- [vcpool-failover-in-deployment](multitenancy-decisions.md#vcpool-failover-in-deployment) — **2026-12-27**: the deployment replaces a proxy that fails; a core route has one proxy and its accounts wait.
- [vcpool-egress-tunable](multitenancy-decisions.md#vcpool-egress-tunable) — **2026-12-27**: polls at once, sign-ins a minute and the account target are set per vendor and per route; the defaults are not vendor limits.
- [connector-updates-profiles](multitenancy-decisions.md#connector-updates-profiles) — **2026-12-29**: the connector may update stored profiles; a person's change on the copy stays, and a moved site is left alone.
- [vcpool-address-may-change](multitenancy-decisions.md#vcpool-address-may-change) — **2026-12-28**: a tenant's outbound IP may change; no assignment is stored. Slices over IP pairs are parked in favour of the next row.
- [vcpool-slices-on-nodes](multitenancy-decisions.md#vcpool-slices-on-nodes) — **2026-12-28**: K vcpool pods over nodes, one slice each; no proxy needed to spread IPs. Being built.
- [vcpool-signin-pauses](multitenancy-decisions.md#vcpool-signin-pauses) — Growing pauses after refused sign-ins.
- [evaluator-scale-direction](multitenancy-decisions.md#evaluator-scale-direction) — Profile first, then K evaluator processes; no coalescing window (narrowed by [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership): not urgent).

### Platform/application boundary, startup and simplification

- <a id="stock-image-serves-every-role"></a>[stock-image-serves-every-role](contracts.md#c7-12-serving-image) — **2026-12-17**, option A, held as [C7(12) serving image](contracts.md#c7-12-serving-image): the stock image runs every multitenant serving process (api, realtime, evaluator, tenant-admin, admin, vcpool, `ui`, `socket-edge`), applies the migrations and supplies the migration loader's default; nightscout-deploy keeps configuration, the edge and a tooling image built `FROM` the stock image (bootstrap, primer, connector entry). Question and trade-off: [stock image boundary](stock-image-boundary-question-2026-12-18.md).
- [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal) — No configuration-digest certificate and no per-tenant verified floor; migration Job plus schema check; a range of single-concern health endpoints.
- [config-few-dozen-env](multitenancy-decisions.md#config-few-dozen-env) — A few dozen environment settings (about 74 is fine) plus minimal PostgreSQL bookkeeping; per-role JSON documents retire.
- [provisioning-secrets-in](multitenancy-decisions.md#provisioning-secrets-in) — Secrets flow into Jobs and roles, never out of a Pod; one apply converges.
- [prometheus-metrics-narrow](multitenancy-decisions.md#prometheus-metrics-narrow) — official Prometheus Node client (`@prometheus-io/client`), `/metrics` on an internal port, opt-in, multitenant roles only (not the classic server); no tenant-id labels; one Prometheus Pod plus `postgres_exporter` per lab run, TSDB snapshot retained; per-input events still decide verdicts; no OTel tracing now. Supersedes metrics-endpoint-deferred.
- [storage-events-single-tenant-parity](multitenancy-decisions.md#storage-events-single-tenant-parity) — `/storage` socket events fire for exactly the write paths a single site uses.
- [brittle-check-removal](multitenancy-decisions.md#brittle-check-removal) — Checks that refuse for anything other than a product property are removed; run identity is image digest plus run configuration.
- [unclear-rows-resolved](multitenancy-decisions.md#unclear-rows-resolved) — The six Unclear questions resolved toward removal (desired count, writer census, revision wake, cost step A, idle witness, move readiness).
- [operable-architecture-first](multitenancy-decisions.md#operable-architecture-first) — Simplified, runnable, operable architecture first; performance work is lower priority meanwhile.
- [catalogue-verification-admin-owned](multitenancy-decisions.md#catalogue-verification-admin-owned) — Admin verifies the catalogue once per deployment; serving keeps one cheap fail-closed check (narrowed by [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal): migration Job plus schema-version check).
- [stable-evaluator-runtime](multitenancy-decisions.md#stable-evaluator-runtime) — Evaluator runs on a stable schema; relevant DDL after startup stops it with a typed code.
- [migration-rehearsal-separate](multitenancy-decisions.md#migration-rehearsal-separate) — Migrations are rehearsed as scheduled maintenance, separate from performance and acceptance runs.
- [multitenant-upgrade-shape](multitenancy-decisions.md#multitenant-upgrade-shape) — Platform rolls processes; core supplies two-step migrations and checks (narrowed by [stable-evaluator-runtime](multitenancy-decisions.md#stable-evaluator-runtime)).
- [tenant-local-startup-admission](multitenancy-decisions.md#tenant-local-startup-admission) — A suspended tenant never prevents other tenants becoming ready after a restart.
- [datastore-loss-recover-in-place](multitenancy-decisions.md#datastore-loss-recover-in-place) — On PostgreSQL loss a role reports unhealthy, reconnects and rebuilds; exits only past a bound. *Amended 2026-12-02 (execution log, "Ruling, readiness closure and recovery decisions after launch 2b"):* a role that loses its single-writer owner session exits at once and the platform restarts it; boot waits for PostgreSQL (unready, retrying) instead of exiting.
- [datastore-loss-before-window-retirement](multitenancy-decisions.md#datastore-loss-before-window-retirement) — Move datastore-loss recovery to a connection probe before retiring the operation window.
- [lane-failure-recover-in-place](multitenancy-decisions.md#lane-failure-recover-in-place) — A failed session lane is replaced in place, never hiding an uncertain completion.
- [compose-restart-on-failure](multitenancy-decisions.md#compose-restart-on-failure) — Compose production default is `restart: on-failure`; tests may disable restart.
- [pg-connection-pooler-allowed](multitenancy-decisions.md#pg-connection-pooler-allowed) — PgBouncer and/or a larger `max_connections` meet the budget as K grows; check session state before transaction pooling.

### Deployment repository and Kubernetes

- [d12](multitenancy-decisions.md#d12) — Alignment holds tooling and evidence; shipping code and tests live in `cgm-remote-monitor`.
- [platform-home-nightscout-deploy](multitenancy-decisions.md#platform-home-nightscout-deploy) — Platform concerns without a core home move to `nightscout-deploy`.
- [deploy-tree-home-now](multitenancy-decisions.md#deploy-tree-home-now) — `nightscout-deploy` holds the Compose tree now (narrowed by [deployment-plan-contract](multitenancy-decisions.md#deployment-plan-contract)).
- [deployment-plan-contract](multitenancy-decisions.md#deployment-plan-contract) — One deployment plan in deploy, checked against a contract core publishes.
- [core-static-plan-retired](multitenancy-decisions.md#core-static-plan-retired) — Core's static Compose plan retires; core tests use a small registry-mode fixture plan.
- [deploy-repo-readme](multitenancy-decisions.md#deploy-repo-readme) — The deploy README addresses operators: what runs, how to run it, the pinned core commit.
- [Per-role workloads](multitenancy-decisions.md#k1-per-role-deployments) — The Kubernetes binding uses a migration Job before serving. C5(6) specifies the API RollingUpdate Deployment and C2(1) specifies static ownership for the evaluator and realtime StatefulSets. [C5(6)](contracts.md#c5-capacity-latency) · [C2(1)](contracts.md#c2-evaluator-realtime)
- [kubernetes-idiomatic-operations](multitenancy-decisions.md#kubernetes-idiomatic-operations) — Use Kubernetes ordering, digests, quotas, probes and in-cluster Jobs instead of re-proving guarantees.
- [k8s-platform-proofs-to-deploy](multitenancy-decisions.md#k8s-platform-proofs-to-deploy) — Kubernetes runs stop selecting opt-in platform proofs; one fit check and image publication move to deploy.
- [tanka-binding-parallel](multitenancy-decisions.md#tanka-binding-parallel) — The Kubernetes binding is a Tanka-style Jsonnet environment in `nightscout-deploy`.

### Tenant registry, resolution, ingress and provisioning

- [d10](multitenancy-decisions.md#d10) — Slug is a unique host label; trusted resolution maps host to label to stable tenant id.
- [d15](multitenancy-decisions.md#d15) — `single` reads the environment; multitenant per-tenant values come from storage under policy.
- [tenant-registry](multitenancy-decisions.md#tenant-registry) — Tenants and aliases live in a PostgreSQL registry.
- [provisioning-split](multitenancy-decisions.md#provisioning-split) — Provisioning is an `admin` operation every caller uses; no caller writes provisioning rows directly.
- [operator-rest-api](multitenancy-decisions.md#operator-rest-api) — Operator operations are a versioned REST API on `admin`; reachability, not core, controls callers.
- [static-mode-lab-flag](multitenancy-decisions.md#static-mode-lab-flag) — A role refuses a `tenants` list unless `MULTITENANT_STATIC_TENANTS=lab`; static mode then retires.
- [registry-connector-definitions](multitenancy-decisions.md#registry-connector-definitions) — Connector definitions are durable tenant configuration; endpoint and credential values stay in tenant secrets.
- [operator-repair-scope](multitenancy-decisions.md#operator-repair-scope) — Use provision for creation, inspect for diagnosis and known-good backups for exceptional recovery. Factory reset preserves clinical data and credentials.
- [deployment-signing-secret](multitenancy-decisions.md#deployment-signing-secret) — Vault keeps only the per-tenant `data` key; tenant signing keys derive in process from one deployment secret (file via Vault Agent or Secret); no signing key in PostgreSQL; issuance never calls Vault; one Kubernetes Secret delivers the signing secret; the api `ns-access+jwt` data verifier, `verifyLegacyCredential` and the api `access` namespace retire (2026-11-20).
- [one-call-usable-provisioning](multitenancy-decisions.md#one-call-usable-provisioning) — One bulk admin call returns usable tenants (owner, subject, credential in the provisioning transaction); the harness prefers an exact key and verifies a bootstrap migration receipt when restoring a compatible writer-driven Kubernetes fixture from an ancestor (amended 2026-11-21).
- [deployment-ingress-peer-list-trust](multitenancy-decisions.md#deployment-ingress-peer-list-trust) — One explicit peer list serves tenant selection and `TRUST_PROXY`; empty refuses startup. Amended 2026-12-17: `Host` selects in every role, a trusted forwarded host only must not name another tenant, many names per tenant; a public name may be the OIDC login origin (exactly one per tenant not enforced, deferred to the central authenticate URL design after PR-MT).
- [edge-forwarded-headers-left](multitenancy-decisions.md#edge-forwarded-headers-left) — The edge keeps forwarding its headers; core's selector refusal is the control.
- [failed-login-delay-core](multitenancy-decisions.md#failed-login-delay-core) — Failed authentication delays the next request as on a single site, keyed on the real client address.
- [deployment-admission-probes-and-trust-record](multitenancy-decisions.md#deployment-admission-probes-and-trust-record) — Production admission needs a written trust record plus spoof, conflict and outage probes.

### Identity, credentials and secrets

- [tenant-v3-token-parity](multitenancy-decisions.md#tenant-v3-token-parity) — API v3 on a tenant requires a token.
- [d17](multitenancy-decisions.md#d17) — Devices keep native tenant credentials; humans use shared optional OIDC (narrowed by [deployment-identity-generic-adapter-authentik-reference](multitenancy-decisions.md#deployment-identity-generic-adapter-authentik-reference)).
- [d22](multitenancy-decisions.md#d22) — Effective settings layer code, operator, owner and pins under project floors; secrets are a separate component.
- [shared-oidc-provider-renewal](multitenancy-decisions.md#shared-oidc-provider-renewal) — One optional OIDC integration for both modes, provider-backed renewal first, `ENABLE=oidc`.
- [oidc-provider-outage-existing-access](multitenancy-decisions.md#oidc-provider-outage-existing-access) — During provider outage, existing access lasts until expiry; no new login or renewal.
- [human-session-outage-and-logout](multitenancy-decisions.md#human-session-outage-and-logout) — Pointer anchor; the policy lives in the provider-outage row above.
- [human-session-idle-scope-management-only](multitenancy-decisions.md#human-session-idle-scope-management-only) — Idle and absolute lifetimes apply to management sessions only; data viewing is unchanged.
- [human-session-logout-local-first](multitenancy-decisions.md#human-session-logout-local-first) — Logout invalidates the Nightscout session first, then the browser credential, then the provider.
- [human-session-renewal-fenced](multitenancy-decisions.md#human-session-renewal-fenced) — Concurrent renewal is fenced and idempotent per session; never resurrects revoked state.
- [human-session-transport-cookie-default](multitenancy-decisions.md#human-session-transport-cookie-default) — HttpOnly cookie is the default browser transport under OIDC; direct-token mode remains.
- [deployment-identity-generic-adapter-authentik-reference](multitenancy-decisions.md#deployment-identity-generic-adapter-authentik-reference) — Generic OIDC adapter; Authentik intended reference if it passes the proof; Kratos fallback.
- [oidc-browser-discovery-opt-in](multitenancy-decisions.md#oidc-browser-discovery-opt-in) — The browser looks for a human session only on pages marked OIDC-enabled.
- [single-site-oidc-identity-list](multitenancy-decisions.md#single-site-oidc-identity-list) — Single-site OIDC: an operator list maps identities to existing roles, with a fallback role.
- [single-site-oidc-list-authoritative](multitenancy-decisions.md#single-site-oidc-list-authoritative) — The single-site identity list is re-applied at each start and removes delisted people.
- [registry-oidc-origins](multitenancy-decisions.md#registry-oidc-origins) — In registry mode OIDC derives each tenant's origin from its resolved alias.
- [deployment-secrets-ladder-vault-all-stages](multitenancy-decisions.md#deployment-secrets-ladder-vault-all-stages) — Vault Transit at every stage (narrowed by [vault-agent-sidecar](multitenancy-decisions.md#vault-agent-sidecar): no login adapter in core).
- [vault-agent-sidecar](multitenancy-decisions.md#vault-agent-sidecar) — Vault Agent sidecar handles auth and renewal; the app reads the token file at call time.
- [vault-one-approle-per-deployment](multitenancy-decisions.md#vault-one-approle-per-deployment) — One AppRole per deployment; tenant separation comes from application authority and RLS.
- [vault-approle-lockout-off](multitenancy-decisions.md#vault-approle-lockout-off) — Vault user lockout is disabled for the deployment's single AppRole login.
- [vault-readiness-honest](multitenancy-decisions.md#vault-readiness-honest) — Vault is Ready only when it can serve; a sealed restart stops the run; unseal automation is staged toward production.
- [integration-credential-parts](multitenancy-decisions.md#integration-credential-parts) — Integration credentials split into operator-owned and owner-owned parts; neither reads the other's.
- [tenant-root-secret-owner-control](multitenancy-decisions.md#tenant-root-secret-owner-control) — Owners can reveal (after re-authentication), audit, rotate and set the tenant root secret; **2026-12-31**: they need to see their other credentials too, also in an operator's dashboard through the admin API; operators choose which names are blocked.
- [authorize-cost-first](multitenancy-decisions.md#authorize-cost-first) — Cut per-authorization cost before API scale-out (narrowed by [authority-recheck-deferred](multitenancy-decisions.md#authority-recheck-deferred)).
- [legacy-decision-reuse-60s](multitenancy-decisions.md#legacy-decision-reuse-60s) — Optional legacy-credential decision reuse, 60 s default, off by default (narrowed by [authority-recheck-deferred](multitenancy-decisions.md#authority-recheck-deferred)).
- [authority-recheck-deferred](multitenancy-decisions.md#authority-recheck-deferred) — **Deferred**: no authority cache or epoch machinery this round; revocation stays immediate.

### Owner, root and subject authority

- [authority-split-diagram](multitenancy-decisions.md#authority-split-diagram) — Figure: root, owner and operator authorities as decided 2026-11-10.
- [tenant-root-single-site-parity](multitenancy-decisions.md#tenant-root-single-site-parity) — Tenant `API_SECRET` has single-site authority; never owner or operator authority.
- [root-may-edit-owner-subjects](multitenancy-decisions.md#root-may-edit-owner-subjects) — Root may edit or delete any subject; removing the last usable owner is refused.
- [root-role-edit-delete](multitenancy-decisions.md#root-role-edit-delete) — Root may edit role permissions; renaming, or deleting a held role, is refused.
- [root-grant-ceiling-default-all](multitenancy-decisions.md#root-grant-ceiling-default-all) — Root may grant any tenant data permission unless the operator narrows the list.
- [admin-role-subjects-use-admin-tools](multitenancy-decisions.md#admin-role-subjects-use-admin-tools) — Subjects granted `admin:api:subjects:*` use the admin tools with their own token.
- [owner-credentials-single-tenant-equivalent](multitenancy-decisions.md#owner-credentials-single-tenant-equivalent) — Owners manage subjects and roles with any single-tenant Shiro string, wildcards included.
- [permission-tightening-applies-to-both](multitenancy-decisions.md#permission-tightening-applies-to-both) — Any permission tightening is a separate proposal applying to single and multitenant alike.
- [owner-may-revoke-subjects](multitenancy-decisions.md#owner-may-revoke-subjects) — An owner may revoke subjects on their own site.
- [preview-operator-assisted-ownership](multitenancy-decisions.md#preview-operator-assisted-ownership) — First-preview ownership changes are operator-assisted; self-service comes later.
- [owner-settings-projected-catalogue](multitenancy-decisions.md#owner-settings-projected-catalogue) — Owner-writable settings are the projected display catalogue plus plugin `enable`; others refuse.
- [owner-alarm-thresholds](multitenancy-decisions.md#owner-alarm-thresholds) — Glucose thresholds and alarm enables are owner-writable, bounded 30–600 mg/dL.
- [owner-integrations-none-first-preview](multitenancy-decisions.md#owner-integrations-none-first-preview) — No owner-configurable integrations in the first preview.

### Tenant activity and deletion lifecycle

- [tenant-activity-states-diagram](multitenancy-decisions.md#tenant-activity-states-diagram) — Figure: active, paused and suspended states as decided 2026-11-10.
- [activity-is-pause-suspend](multitenancy-decisions.md#activity-is-pause-suspend) — Activity is pause or suspend only; paused sites store uploads but compute no alarms.
- [activity-adopted-semantics-wiring](multitenancy-decisions.md#activity-adopted-semantics-wiring) — Suspend refuses ingest and reads; pause blocks reads and UI while uploads continue.
- [owner-may-pause](multitenancy-decisions.md#owner-may-pause) — Owners may pause their own site; only the operator suspends and deletes.
- [activity-row-always-provisioned](multitenancy-decisions.md#activity-row-always-provisioned) — Every tenant has an activity row; an unreadable row stops that tenant's evaluator only.
- [d6-activity-control-path](multitenancy-decisions.md#d6-activity-control-path) — Paused or suspended tenants do no evaluator or realtime data work; detection needs no data write.
- [connector-pause-gap-accepted](multitenancy-decisions.md#connector-pause-gap-accepted) — A connector started while paused waits for unpause; no data is lost.
- [deletion-request-auto-pauses](multitenancy-decisions.md#deletion-request-auto-pauses) — An owner's deletion request pauses the site; cancelling restores the earlier state.
- [preview-deletion-confirmation](multitenancy-decisions.md#preview-deletion-confirmation) — Deletion needs an explicit request and operator confirmation; cancel until confirmed; no mandatory waiting period (amended 2026-12-08).
- [platform-backup-and-test-fixtures](multitenancy-decisions.md#platform-backup-and-test-fixtures) — The deployment manages PostgreSQL and Vault backup, rollback and seeded fixture copies.
- [tenant-copy-export](multitenancy-decisions.md#tenant-copy-export) — Core exports per-tenant COPY data with a digest manifest and restores it under the tenant fence.
- [tenant-deletion-irreversible](multitenancy-decisions.md#tenant-deletion-irreversible) — **2026-12-08**: deletion is an admin REST operation, irreversible once confirmed; confirm suspends, drains, erases and destroys keys; export optional and separate; recommission and key retention retired.

### Restore and recovery

- [catchup-settings-listed](multitenancy-decisions.md#catchup-settings-listed) — Going back: `settings` documents are listed, not copied.
- [legacy-move-archive-contract](multitenancy-decisions.md#legacy-move-archive-contract) — **2026-11-27**: per-tenant archive contract owned by core; streaming COPY into staging, applied through product keys; initial import never deletes; fenced atomic window repair; closed device-status days written sealed; the harness shares only the format.
- [m5-bounded-snapshot-reconciliation](multitenancy-decisions.md#m5-bounded-snapshot-reconciliation) — Current-state recovery reconciles a bounded consistent snapshot.
- [tenant-local-insertion-semantics](multitenancy-decisions.md#tenant-local-insertion-semantics) — Insertion order is required only within a tenant and collection; pursue tenant-local insertion state.
- [tenant-local-restore-existing-allocator](multitenancy-decisions.md#tenant-local-restore-existing-allocator) — Original-tenant restore preserves other tenants (narrowed by [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace)).
- [restore-history-forward-correction](multitenancy-decisions.md#restore-history-forward-correction) — Restore publishes normal history updates and deletions so clients converge.
- [restore-service-processes](multitenancy-decisions.md#restore-service-processes) — Restore works across separately deployed roles (narrowed by [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace): no cohort invalidate).
- [restore-census-and-ownership-phase](multitenancy-decisions.md#restore-census-and-ownership-phase) — Ownership operations respect tenant activity. The later [unclear-rows resolution](multitenancy-decisions.md#unclear-rows-resolved) retired the pre-restore writer census.
- [restore-resume-and-precheck](multitenancy-decisions.md#restore-resume-and-precheck) — Interrupted restore reopens by audited `resume` (narrowed by [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace): operation-record precheck).

### Event feed, evaluator and realtime

- [d6](multitenancy-decisions.md#d6) (partly in C2) — Clinical writes remain independent of notification delivery. [Writer-driven transport](multitenancy-decisions.md#writer-driven-transport-direction) supersedes the replication slot.
- [evaluator-settings-error-shape](multitenancy-decisions.md#evaluator-settings-error-shape) — Settings-read failures reach the evaluator as `SETTINGS_POLICY_UNAVAILABLE` with a cause code.
- [Realtime window and frame ordering](contracts.md#c2-evaluator-realtime) — C2(2,5–6) governs the evaluator checkpoint, realtime window reads and independent frame and alarm delivery. [C6(3)](contracts.md#c6-isolation) defines the read grant.
- [tenant-devicestatus-status-parity](multitenancy-decisions.md#tenant-devicestatus-status-parity) — Tenant status reports `devicestatus: {advanced: true, days: 1}` as a single site does.
- [working-set-limits-32mib](multitenancy-decisions.md#working-set-limits-32mib) — One tenant's recent data: 32 MiB and 50,000 rows, and the log names the limit met (2026-12-31).
- [unknown-token-as-single-site](multitenancy-decisions.md#unknown-token-as-single-site) — A token that matches nobody is treated as on a single site (2026-12-31).
- [split-frame-address-schemes](multitenancy-decisions.md#split-frame-address-schemes) — The split view frames only `http`, `https` and relative addresses, both modes (2026-12-31).
- [stopped-site-notice](multitenancy-decisions.md#stopped-site-notice) — A paused or suspended site shows a plain notice, and open dashboards and clocks hide the last reading; the ui login may read activity (2026-12-31).
- [switch-stops-on-unclean-comparison](multitenancy-decisions.md#switch-stops-on-unclean-comparison) — The switch to multitenant stops on a red or missing comparison unless the operator overrides it (2026-12-31).
- [parity-one-branch](multitenancy-decisions.md#parity-one-branch) — Parity after 16.0.0 goes on one branch and one pull request, tested after the merge (2026-12-31).
- [tenant-ahead-limits](multitenancy-decisions.md#tenant-ahead-limits) — On a tenant, readings and device statuses at most 5 minutes ahead, treatments without limit (2026-12-31).

### Alarms and external delivery

- [first-preview-no-push-provider](multitenancy-decisions.md#first-preview-no-push-provider) — No live push provider; in-app alarms; Nightscout-to-Nightscout sync is the first external channel. In force for 16.0.0; superseded after it for Loop, Pushover and IFTTT by push-sent-by-api.
- [notification-bounds-single-tenant-constants](multitenancy-decisions.md#notification-bounds-single-tenant-constants) — Initial notification and connector bounds are the single-tenant constants.
- [external-delivery-admission-by-probe](multitenancy-decisions.md#external-delivery-admission-by-probe) — External delivery is admitted by channel-appropriate probes, not a human-observed device.
- [push-sent-by-api](multitenancy-decisions.md#push-sent-by-api) — The api role sends Loop commands and alarm pushes (after 16.0.0).
- [tenant-public-base-url](multitenancy-decisions.md#tenant-public-base-url) — Each tenant stores its canonical public address.
- [push-failure-shown-and-retried](multitenancy-decisions.md#push-failure-shown-and-retried) — Push failures are shown and retried.
- [live-message-retry](multitenancy-decisions.md#live-message-retry) — A lost live message is retried for about 5 s.
- [catchup-carries-unchanged-edits](multitenancy-decisions.md#catchup-carries-unchanged-edits) — Going back: safe edits are carried, a changed dose is listed for a person (2026-12-29); the controller warns only.

### Testing, capacity and process


- [fixture-attestation-witness](multitenancy-decisions.md#fixture-attestation-witness) — Restored or continued fixtures rely on their creation attestation plus indexed witnesses; any full digest runs after load.
- [fixture-data-checksums](multitenancy-decisions.md#fixture-data-checksums) — Fixture PostgreSQL clusters are created with data checksums; production is a separate decision.
- [drain-ends-on-condition](multitenancy-decisions.md#drain-ends-on-condition) — Drain ends 120 s plus a margin after the last accepted write, not a fixed 300 s.
- [p95-matched-cloud-dropped](multitenancy-decisions.md#p95-matched-cloud-dropped) — The matched 1k p95 cloud comparison is dropped; read latency is answered on the workstation, hardware by the 10k run.
- [catchup-gate-short-confirmation](multitenancy-decisions.md#catchup-gate-short-confirmation) — The catch-up gate confirms over 30 s and keeps reporting backlog through the load.
- [multitenant-write-settings-at-defaults](multitenancy-decisions.md#multitenant-write-settings-at-defaults) — The multitenant api runs `WRITE_*` at the 16.0.0 defaults; per-tenant values only through D22 if a need is measured.
- [Storage machinery removal](multitenancy-decisions.md#storage-machinery-removal) — The row-size trigger and duplicate indexes retire. The checkpoint keeps delivery anchors and computed results. [C2(2,5)](contracts.md#c2-evaluator-realtime) owns frame construction, [C3(3,5)](contracts.md#c3-storage-catalogue) owns layout and indexes, and [C4(3)](contracts.md#c4-record-identity-writes) governs resend order.
- [connector-secret-entry-admin](multitenancy-decisions.md#connector-secret-entry-admin) — Connector secrets enter through a write-only admin resource that writes record and audit row; no other writer.
- [preload-is-a-signal](multitenancy-decisions.md#preload-is-a-signal) — Whole-roster preload convergence is a signal; traffic starts when roles are ready.
- [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing) — The existing cluster runs concurrent scenarios per namespace; largest points on the workstation; droplets stop.
- [reserved-k8s-worker](multitenancy-decisions.md#reserved-k8s-worker) — A worker may be reserved by taint, never evicting (narrowed by [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing): clean-number points only).
- [workload-acceleration-local-only](multitenancy-decisions.md#workload-acceleration-local-only) — Remote and capacity runs use real time; only local harness checks accelerate.
- [concurrent-branch-experiments](multitenancy-decisions.md#concurrent-branch-experiments) — Isolated synthetic branch experiments may run before full acceptance.
- [flexible-experiment-limits](multitenancy-decisions.md#flexible-experiment-limits) — Reference sizes are configurable; identify a restriction's source before adding it.
- [generous-run-resources](multitenancy-decisions.md#generous-run-resources) — Test fixtures set requests only; no per-role limits; setup sizes unbounded or progress-based; bound a run only for a scenario that needs it (narrowed by [requests-typical-scheduler-decides](multitenancy-decisions.md#requests-typical-scheduler-decides)).
- [start-roles-before-priming](multitenancy-decisions.md#start-roles-before-priming) — Every role starts before provisioning and priming; no remaining-roles stage.
- [repeated-standard-point](multitenancy-decisions.md#repeated-standard-point) — A result is one scenario run three times on one freeze; only product properties fail a run.
- [routine-diagnostic-image-delivery](multitenancy-decisions.md#routine-diagnostic-image-delivery) — Routine low-cost diagnostic image pushes and pulls need no per-image approval.
- [disposable-native-harness](multitenancy-decisions.md#disposable-native-harness) — Native acceptance uses a disposable harness (narrowed by [simple-run-cleanup](multitenancy-decisions.md#simple-run-cleanup)).
- [simple-run-cleanup](multitenancy-decisions.md#simple-run-cleanup) — Cleanup is one owned delete plus one absence check.
- [three-lane-coordination](multitenancy-decisions.md#three-lane-coordination) — One coordinator and three lanes: source, gate/instrument, operations; optional capabilities paused.

<a id="open-design-questions-2026-12-18"></a>
## Open design questions after the 16.0.0 merge (2026-12-18)

*Collected 2026-12-18 from the contracts, this index, the decision rows, the
[legacy move roadmap](legacy-migration-roadmap-2026-11-27.md),
[NEEDS-A-HUMAN](../../00-overview/NEEDS-A-HUMAN.md) and the newest local lane handoffs. Code citations are at
`official/dev` `8921ebaa2` and are read-derived unless marked. A question that a ruling settles moves to that ruling's
home and leaves this list.*

**Settled elsewhere.** Each item is marked resolved where it was asked.

| question | settled by |
|---|---|
| Roadmap §7 Q2: where the legacy move loads history from | [legacy-move-archive-contract](multitenancy-decisions.md#legacy-move-archive-contract) (maintainer, 2026-11-27), a portable per-tenant archive. The REST loader adapter is retired (roadmap header). |
| Roadmap §7 Q3: how a legacy move rolls back | Roadmap §4.6 (maintainer, 2026-11-27): one catch-up, then the route goes back, with no continuous reverse follow. The order comes from [switchover-duplicate-not-missing](#switchover-duplicate-not-missing) (2026-12-18), and the procedure is in the [runbook](operations-runbook.md#switching-a-site-from-a-legacy-deployment). |
| Roadmap §4.8: a default tenant raised no BG alarm | [per-tenant-environment](#per-tenant-environment) (2026-12-18): with alarm parity, a default tenant raises the same alarms as a default single site. |
| Stock image boundary | [C7(12) serving image](contracts.md#c7-12-serving-image) (option A, 2026-12-17). The work merged with #8994. |
| Cut plan M-8: the MongoDB `migrate` backend | Dropped (maintainer, 2026-12-08; [cut plan §8](cut-plan.md#8-decisions-for-the-maintainer)). |
| Schema edits in place after the merge | No. [C3(7)](contracts.md#c3-storage-catalogue): every file in `migrations/postgres/` is fixed history from `8921ebaa2`, and the next change is `0011`. |
| The stack roll's storage point: #9013's MongoDB-only shared sign-in delay (`lib/authorization/shared-peer-delay.js`) beside the storage ports | The maintainer removed #9013's shared quota on PR #9016 on 2026-12-18 (backfix register BF-30). Multitenant never builds that file. |
| The multitenant API's failed sign-in delay | [failed-login-delay-core](multitenancy-decisions.md#failed-login-delay-core) stands. It is not built in 16.0.0 and will be fixed after the release (BF-263, [release decision](../../../releases/cgm-remote-monitor-16.0.0/decisions.md)). Until then, operators limit sign-in attempts at the proxy. |
| A Nightscout source in a tenant's settings | [connector-nightscout-source-single-site-parity](multitenancy-decisions.md#connector-nightscout-source-single-site-parity) is merged (`lib/tenant-connector/environment-source.js:13`). |

**Resolvable from evidence.** Each is a proposal and is not ratified.

1. **C3(1) form 2, the definer lookup for serving reads.** C3(1) says form 2 "has no current user and stays proposed".
   Every serving lookup in C3(5) is form 1. The `SECURITY DEFINER` functions in `0005`–`0007` are covered by C6(4)
   (registry, identity and acknowledgement functions), not by C3(1). *Proposal:* strike form 2 from C3(1) under
   C3(6), since no client behaviour needs it, and keep C6(4) as written. This affects multitenant only.
2. **Alarm delivery beyond the browser is not in the release notes.**
   [first-preview-no-push-provider](multitenancy-decisions.md#first-preview-no-push-provider) stands, so a tenant's
   alarms reach only connected viewers over the socket. The tenant environment drops the Pushover, Maker and Loop APNs
   credentials (`lib/server/tenant-app/environment.js:24-26`). No tenant route serves `/api/v2/notifications/loop`.
   The roadmap decision that Loop APNs becomes an api action with per-tenant secrets (§4.8, 2026-11-27) is not built.
   *Proposal:* the 16.0.0 notes' multitenant paragraph gains one plain sentence: multitenant sites send no Pushover,
   IFTTT or Loop push alarms, and alarms show only in an open Nightscout page or app. That sentence goes in the
   release records, not here. This affects multitenant only.
3. **Deferred schema follow-ups are now forward migrations.** The 2026-12-07 schema ruling deferred two items to
   follow-up PRs: restore claims on session advisory locks, and a registry revision column in place of the
   trigger-maintained change log ([E6 packet §4](exit-ratification-2026-12-14.md), item 11; C6(5)). Under C3(7), each
   would ship as `0011` or later and would be tested from `0010`. *Proposal:* keep both deferred until a measured need
   (C3(6)). The merge needs no new decision for them.

**Needs the maintainer.** Each is one topic and is also listed in [NEEDS-A-HUMAN](../../00-overview/NEEDS-A-HUMAN.md).

<a id="q-single-site-v3-default-order"></a>
- **Q-DI-1. Should a single site's API v3 search with no sort order by date first, as multitenant does?**
  - *Mechanism:* `parseSort` in `lib/api3/generic/search/input.js:196-235` orders a no-sort search by `identifier`,
    `created_at`, `date`, `_id` on a single site. A multitenant collection declares date, `identifier`, `_id`
    (`:205-206`; `lib/server/tenant-app/domain-catalogue.js`). E6 deferred the single-site half "to its own proposal
    after the series" (E6 packet Q4; C4 Limits). The series has now merged.
  - *Trade-off:* one order in both modes, against changing the order of a released single-site API.
  - *What people notice:* a v3 client that searches without a sort, and pages with `skip`, would get records in a
    different order on a single site.
  - *Measured or read:* the multitenant half is reproduced (`tests/api3-default-sort.test.js`). The single-site
    effect and which corpus clients send a no-sort search are read-derived and not surveyed.
  - *Mode:* single site only.
  - *Recommendation:* survey the [client corpus](../../../conformance/client-corpus/README.md) for no-sort v3
    searches first. Propose a change only if a client relies on date order, and not for 16.0.0.

<a id="q-legacy-route-contract"></a>
- **Q-DI-2. Ratify the legacy-move route contract (roadmap §4.5), or keep it proposed?**
  - *Mechanism:* the controller writes the desired side per hostname as a route generation
    (`lib/legacy-move/controller.js:33,268`, verbs `route-multitenant` and `route-legacy`). An edge adapter applies
    it. The adapter's properties are still *proposed*: per-hostname and atomic, open sockets closed at the flip, the
    same public name and TLS, a lookup answered from memory, the tenant taken from `Host` or a trusted header, and
    socket stickiness with several replicas.
  - *Trade-off:* ratifying them gives every provider adapter a fixed test. Leaving them proposed lets the first
    operator's adapter set the bar case by case.
  - *What people notice:* at a flip, open pages and apps reconnect once. Nothing else is visible if the adapter keeps
    the properties.
  - *Measured or read:* the controller's route step is merged. The adapter properties are read-derived from one
    provider survey, and no gate holds them.
  - *Mode:* multitenant only.
  - *Recommendation:* ratify them as written, as the contract a provider adapter is tested against.

<a id="q-soak-verdict"></a>
- **Q-DI-3. A 24 h C5(1) verdict on the merged tree: rerun the paid soak, or carry the limit?**
  - *Mechanism:* REQUAL-SERIES phase C ran the full 24 h 3k load on `420f91b11` (an ancestor of `8921ebaa2`). The
    campaign controller then ran out of memory after the drain, so C5(1) is `UNMEASURED`
    ([execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) row "phase C"). The C7 limit "no multi-day soak has passed on this candidate
    line" stands. A controller fix is briefed locally (`BRIEF-CONTROLLER-POSTDRAIN-MEMORY-20261218.md`).
  - *Trade-off:* about $52–55 and a day of run time, against shipping beta roles with the limit stated.
  - *What people notice:* nothing on a single site. Operators read the stated limit.
  - *Measured or read:* the load, restarts and hourly signals were measured. The verdict is missing.
  - *Mode:* multitenant only.
  - *Recommendation:* carry the limit for 16.0.0, since the roles are beta. Rerun once the controller fix
    merges and before a first operator goes to production.

**Deferred at E6, not questions.** These are stated limits that close from measurement or from the first operator,
with no ruling needed: C1 (the fallback scan of sealed days), C2 (socket revocation within 45 s, no authority cache),
C5 (realtime K at 10k, slice density above 1,000, the follower census, the volume-rule inputs, PostgreSQL memory at
production age) and C7 (the multi-day soak, Q-DI-3).

## Superseded or retired

The [November 18 archive](../../archive/tenancy/multitenancy-decisions-superseded-2026-11-18.md) holds rows retired in the original review. Later amendments are recorded on their decision rows.

| row | replaced by | reason |
|---|---|---|
| [stream-native-coverage-direction](multitenancy-decisions.md#stream-native-coverage-direction) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [evaluator-platform-restart](multitenancy-decisions.md#evaluator-platform-restart) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [stream-fed-clinical-materializer](multitenancy-decisions.md#stream-fed-clinical-materializer) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [stream-source-identity-in-data](multitenancy-decisions.md#stream-source-identity-in-data) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [ack-path-tenant-independent](multitenancy-decisions.md#ack-path-tenant-independent) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | Mechanism scoped to the retired pgstream transport |
| [vcpool-proof-role](multitenancy-decisions.md#vcpool-proof-role) | [platform-verification-removal](multitenancy-decisions.md#platform-verification-removal) | Startup certificate retired for serving roles |
| [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | stream-fed evaluator and realtime replaced by writer-driven hints (2026-11-21) |
| [pgstream-operating-constraints](multitenancy-decisions.md#pgstream-operating-constraints) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | pgstream retired (2026-11-21) |
| [private-stream-router](multitenancy-decisions.md#private-stream-router) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | no stream to route (2026-11-21) |
| [clinical-deadline-from-warm](multitenancy-decisions.md#clinical-deadline-from-warm) | [deadline-from-acceptance](multitenancy-decisions.md#deadline-from-acceptance) | warm evidence rebuilt per-tenant warm-up machinery; work follows input (row kept in place, not archived) |
| [m6-split-and-queue-collapse](multitenancy-decisions.md#m6-split-and-queue-collapse) | [C7(11)](contracts.md#c7-round-process), [C7(12)](contracts.md#c7-round-process) | milestone ladder replaced by the design exit (E6 ratified 2026-12-15) and the cut series; [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) rows of 2026-12-15 and 2026-12-16 |
| [8898-continue-adding](multitenancy-decisions.md#8898-continue-adding) | [C7(12)](contracts.md#c7-round-process) | #8898 is the pile and was never merged; the work reached `official/dev` as the stacked series, merged 2026-12-18 at `8921ebaa2` (#8989, #8991–#8994); [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) rows of 2026-12-15, 2026-12-16 and 2026-12-18 |
| [d9](multitenancy-decisions.md#d9) | its own text | historical base; the current-dev delivery plan supersedes it |
| [allocator-preserving-restore-first](multitenancy-decisions.md#allocator-preserving-restore-first) | [tenant-local-insertion-semantics](multitenancy-decisions.md#tenant-local-insertion-semantics), [restore-suspend-drain-replace](multitenancy-decisions.md#restore-suspend-drain-replace) | shared allocator and shared pause not the target |
| [deploy-tree-lives-in-nightscout-deploy](multitenancy-decisions.md#deploy-tree-lives-in-nightscout-deploy) | [deploy-tree-home-now](multitenancy-decisions.md#deploy-tree-home-now), [core-static-plan-retired](multitenancy-decisions.md#core-static-plan-retired) | move timing and core copy replaced |
| [evaluator-static-partition](multitenancy-decisions.md#evaluator-static-partition) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership), [alarm-output-idempotent-by-content](multitenancy-decisions.md#alarm-output-idempotent-by-content) | heartbeat agreement replaced; idempotence premise refuted |
| [evaluator-partition-now](multitenancy-decisions.md#evaluator-partition-now) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership), [legacy-topology-retirement](multitenancy-decisions.md#legacy-topology-retirement) | pool partition flag topology retires |
| [8898-review-after-batch](multitenancy-decisions.md#8898-review-after-batch) | [8898-continue-adding](multitenancy-decisions.md#8898-continue-adding) | batch joined; draft continues |
| [push-m7-join-9db](multitenancy-decisions.md#push-m7-join-9db) | [restore-candidate-frozen](multitenancy-decisions.md#restore-candidate-frozen) | completed one-time join instruction |
| [bench-first-on-workstation](multitenancy-decisions.md#bench-first-on-workstation) | [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers), [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing) | run environments now set by tiers and fan-out |
| [m7-capacity-gate](multitenancy-decisions.md#m7-capacity-gate) | [performance-signals-not-gates](multitenancy-decisions.md#performance-signals-not-gates), [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | fixed tenant gate replaced by signals and target ladder |
| [m7-baseline-discovery](multitenancy-decisions.md#m7-baseline-discovery) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset), [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | polling-architecture baseline stopped |
| [m7-parallel-unaccepted-measurement](multitenancy-decisions.md#m7-parallel-unaccepted-measurement) | [concurrent-branch-experiments](multitenancy-decisions.md#concurrent-branch-experiments), [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | generalized into discovery tier |
| [capacity-ab-1000-two-machines](multitenancy-decisions.md#capacity-ab-1000-two-machines) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset), [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing) | polling-era remote comparison; droplets stop |
| [cost-proportional-to-activity](multitenancy-decisions.md#cost-proportional-to-activity) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | polling, epoch and roster mechanisms replaced by CDC |
| [d6-paged-backstop](multitenancy-decisions.md#d6-paged-backstop) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | named as superseded there |
| [d6-sql-reader-transport](multitenancy-decisions.md#d6-sql-reader-transport) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | SQL polling reader replaced by pgstream |
| [feed-slot-advance-idle](multitenancy-decisions.md#feed-slot-advance-idle) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset) | named as superseded there |
| [feed-healthy-sweep-default](multitenancy-decisions.md#feed-healthy-sweep-default) | [event-driven-reset](multitenancy-decisions.md#event-driven-reset), [pgstream-operating-constraints](multitenancy-decisions.md#pgstream-operating-constraints) | polling-era feed sweep |
| [change-stamp-definer-function](multitenancy-decisions.md#change-stamp-definer-function) | [write-clock-history-arms](multitenancy-decisions.md#write-clock-history-arms) | clock no longer serves change detection |
| [write-clock-complete](multitenancy-decisions.md#write-clock-complete) | [write-clock-history-arms](multitenancy-decisions.md#write-clock-history-arms) | rationale retired; history requirement moved |
| [incremental-refresh](multitenancy-decisions.md#incremental-refresh) | [incremental-refresh-realtime-only](multitenancy-decisions.md#incremental-refresh-realtime-only), [stream-fed-clinical-materializer](multitenancy-decisions.md#stream-fed-clinical-materializer) | checkpoint re-reads replaced by streamed rows |
| [incremental-refresh-realtime-only](multitenancy-decisions.md#incremental-refresh-realtime-only) | [stream-fed-clinical-materializer](multitenancy-decisions.md#stream-fed-clinical-materializer), [realtime-connection-driven](multitenancy-decisions.md#realtime-connection-driven) | evaluator streams input; realtime consumes output |
| [admission-epoch-everywhere](multitenancy-decisions.md#admission-epoch-everywhere) | [restore-fence-generation](multitenancy-decisions.md#restore-fence-generation), [catalogue-verification-admin-owned](multitenancy-decisions.md#catalogue-verification-admin-owned) | per-transaction catalogue epoch replaced |
| [root-writer-fenced](multitenancy-decisions.md#root-writer-fenced) | [restore-fence-generation](multitenancy-decisions.md#restore-fence-generation) | operation window replaced by generation fencing |
| [settings-screen-evaluator-only](multitenancy-decisions.md#settings-screen-evaluator-only) | [trusted-worker-performance-boundary](multitenancy-decisions.md#trusted-worker-performance-boundary) | evaluator per-read screen named as superseded |
| [legacy-decision-reuse-window](multitenancy-decisions.md#legacy-decision-reuse-window) | [legacy-decision-reuse-60s](multitenancy-decisions.md#legacy-decision-reuse-60s) | amended window default and scope |
| [realtime-controlled-moves](multitenancy-decisions.md#realtime-controlled-moves) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership) | dynamic placement and map moves retire |
| [realtime-shard-rule](multitenancy-decisions.md#realtime-shard-rule) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership) | shard map replaced by per-process slice |
| [realtime-automatic-recovery](multitenancy-decisions.md#realtime-automatic-recovery) | [static-hash-ownership](multitenancy-decisions.md#static-hash-ownership), [k1-per-role-deployments](multitenancy-decisions.md#k1-per-role-deployments) | peer takeover and map revisions retire; platform restarts |
| [devicestatus-hour-chunks](multitenancy-decisions.md#devicestatus-hour-chunks) | [devicestatus-tenant-day-seal](multitenancy-decisions.md#devicestatus-tenant-day-seal) | parked 2026-11-24, superseded 2026-11-25; archived 2026-11-29 |
| [p95-matched-on-fixture-files](multitenancy-decisions.md#p95-matched-on-fixture-files) | [p95-matched-cloud-dropped](multitenancy-decisions.md#p95-matched-cloud-dropped) | superseded the same day; archived 2026-11-29 |
| [fresh-fixture-per-campaign](multitenancy-decisions.md#fresh-fixture-per-campaign) | [fixture-files-per-catalogue](multitenancy-decisions.md#fixture-files-per-catalogue) | superseded 2026-11-27; archived 2026-11-29 |
| [metrics-endpoint-deferred](multitenancy-decisions.md#metrics-endpoint-deferred) | [prometheus-metrics-narrow](multitenancy-decisions.md#prometheus-metrics-narrow) | superseded 2026-11-20; archived 2026-11-29 |
| [partitioning-after-depth-measurement](multitenancy-decisions.md#partitioning-after-depth-measurement) | [round3-evidence-pruned](multitenancy-decisions.md#round3-evidence-pruned) | no partitioning planned; archived 2026-11-29 |
| [tenant-ensure-and-factory-reset](multitenancy-decisions.md#tenant-ensure-and-factory-reset) | [operator-repair-scope](multitenancy-decisions.md#operator-repair-scope) | superseded for operator repair; archived 2026-11-29 |
| [single-host-streaming-first](multitenancy-decisions.md#single-host-streaming-first) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | feed-era evaluator baseline retired; archived 2026-11-29 |
| [single-evaluator-efficiency-priority](multitenancy-decisions.md#single-evaluator-efficiency-priority) | [operable-architecture-first](multitenancy-decisions.md#operable-architecture-first) | feed-era priority lowered; archived 2026-11-29 |
| [tenant-version-batch-read](multitenancy-decisions.md#tenant-version-batch-read) | [trusted-worker-performance-boundary](multitenancy-decisions.md#trusted-worker-performance-boundary) | feed-era evaluator read retired; archived 2026-11-29 |
| [version-batch-shared-login-bound](multitenancy-decisions.md#version-batch-shared-login-bound) | [writer-driven-transport-direction](multitenancy-decisions.md#writer-driven-transport-direction) | feed-era read bound retired; archived 2026-11-29 |
| [plannable-scale-campaign](multitenancy-decisions.md#plannable-scale-campaign) | [evaluator-switches-adopted](multitenancy-decisions.md#evaluator-switches-adopted) | finished campaign instruction; archived 2026-11-29 |
| [restore-candidate-frozen](multitenancy-decisions.md#restore-candidate-frozen) | [concurrent-capacity-axes](multitenancy-decisions.md#concurrent-capacity-axes) | finished candidate freeze; archived 2026-11-29 |
| [local-10k-release](multitenancy-decisions.md#local-10k-release) | [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | finished one-time run instruction; archived 2026-11-29 |
| [latency-lane-held](multitenancy-decisions.md#latency-lane-held) | [cluster-fan-out-testing](multitenancy-decisions.md#cluster-fan-out-testing) | finished lane hold; archived 2026-11-29 |
| [m7-envelope-measured-not-declared](multitenancy-decisions.md#m7-envelope-measured-not-declared) | [capacity-test-tiers](multitenancy-decisions.md#capacity-test-tiers) | finished M7 instruction; archived 2026-11-29 |
| [k-1k-segment-built](multitenancy-decisions.md#k-1k-segment-built) | its own text | round-3 instruction consumed; archived 2026-11-29 |
| [k-1k-shakeout-first](multitenancy-decisions.md#k-1k-shakeout-first) | its own text | round-3 instruction consumed; archived 2026-11-29 |
| [tie-order-strings-first](multitenancy-decisions.md#tie-order-strings-first) | [record-identity-parity](multitenancy-decisions.md#record-identity-parity) | superseded for multitenant (ObjectId `_id` only); single site unchanged; row stays in place |
| [v3-default-sort-parity](multitenancy-decisions.md#v3-default-sort-parity) | [v3-default-sort-date-field](multitenancy-decisions.md#v3-default-sort-date-field) | superseded 2026-11-28; stands until that change lands (S4c); row stays in place |
| [devicestatus-nsclient-id-day-bound](multitenancy-decisions.md#devicestatus-nsclient-id-day-bound) | [nsclient-id-resend-removed](multitenancy-decisions.md#nsclient-id-resend-removed) | superseded for multitenant; single site keeps it; row stays in place |
| [treatments-nsclient-id-day-bound](multitenancy-decisions.md#treatments-nsclient-id-day-bound) | [nsclient-id-resend-removed](multitenancy-decisions.md#nsclient-id-resend-removed) | superseded for multitenant; single site keeps it; row stays in place |
| [performance-track-first](multitenancy-decisions.md#performance-track-first) | [C7(11)](contracts.md#c7-round-process), [C7(12)](contracts.md#c7-round-process), [C8](contracts.md#c8-evaluator-memory) | round 4 closed under C7(11) and the design exit; the cut series and C8 hold what stands (maintainer, 2026-12-18); the decision text stays in the history file |
| [round4-storage-before-track2](multitenancy-decisions.md#round4-storage-before-track2) | [C7(11)](contracts.md#c7-round-process), [C7(12)](contracts.md#c7-round-process), [C8](contracts.md#c8-evaluator-memory) | round 4 closed under C7(11) and the design exit; the cut series and C8 hold what stands (maintainer, 2026-12-18); the decision text stays in the history file |
| [round4-storage-scope](multitenancy-decisions.md#round4-storage-scope) | [C7(11)](contracts.md#c7-round-process), [C7(12)](contracts.md#c7-round-process), [C8](contracts.md#c8-evaluator-memory) | round 4 closed under C7(11) and the design exit; the cut series and C8 hold what stands (maintainer, 2026-12-18); the decision text stays in the history file |
| [round4-storage-split](multitenancy-decisions.md#round4-storage-split) | [C7(11)](contracts.md#c7-round-process), [C7(12)](contracts.md#c7-round-process), [C8](contracts.md#c8-evaluator-memory) | round 4 closed under C7(11) and the design exit; the cut series and C8 hold what stands (maintainer, 2026-12-18); the decision text stays in the history file |
| [evaluator-switches-adopted](multitenancy-decisions.md#evaluator-switches-adopted) | [C7(11)](contracts.md#c7-round-process), [C7(12)](contracts.md#c7-round-process), [C8](contracts.md#c8-evaluator-memory) | round 4 closed under C7(11) and the design exit; the cut series and C8 hold what stands (maintainer, 2026-12-18); the decision text stays in the history file |

## Unclear

None open. The six questions listed here on 2026-11-18 were resolved by [unclear-rows-resolved](multitenancy-decisions.md#unclear-rows-resolved): the in-table desired count, the pre-restore writer census, the revision-driven wake and stale-selection retry, evaluation-cost step A, the idle-safety witness in the run verdict and the shard-move readiness contract retire.
