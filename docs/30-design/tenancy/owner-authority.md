# Tenant owner authority and token verification

*Contributor-facing living contract. Adopted by the maintainer in the owner-authority
chat, 2026-11-05; current with the release decisions of 2026-11-10. Supplement to execution-plan D17/D22; this is the home of the owner
authority and local-verification amendment. Implementation acceptance is separate.
Delivery: optional single-site OIDC (#8993, slice F) and the multitenant owner and operator planes and multitenant
OIDC (PR-MT #8994) are merged to `official/dev` `8921ebaa2` (2026-12-18), not yet released ([cut plan](cut-plan.md#the-series-as-opened)).*

## Authority and storage boundaries

PostgreSQL is authoritative for tenant status, identities/access grants, subject and
role assignments, sessions, credential status/generations, operator ceilings and
accepted signing-key generations. It already carries current data permissions;
local signature verification removes a cryptographic service dependency, rather
than moving an existing permission database out of Vault.

Vault Transit protects recoverable tenant secrets. Roles derive token-signing keys from the deployment signing secret.
For a new asymmetric token, its private key creates the signature; a public key
checks the signature without permitting token creation. A JWT is the signed
credential presented by a client, not its signing key. Existing NS-style HS256
uses a shared secret for signing and verification, rather than this key pair.
MongoDB single-tenant subject/role/credential records are distinct from signing keys.

| Value | Storage and use |
|---|---|
| New first-party API/machine credential | PostgreSQL credential metadata plus one-way verifier for sufficiently random credentials where compatibility permits; plaintext issued once. Existing legacy hash/header forms can themselves be bearer credentials and must not be exposed as harmless hashes. |
| Access JWT | Presented by client; current session/credential state in PostgreSQL. Do not store a recoverable copy merely to authorize it. New claims use stable subject/session IDs, not the legacy raw `accessToken`. |
| Refresh/session credential | PostgreSQL session record and one-way verifier; rotation/reuse detection or provider-supported session equivalent. |
| Existing tenant root/legacy derivation material | Preserve encrypted recoverable form while legacy derivation or reissuance requires it; migrate only after measuring client compatibility. PostgreSQL ciphertext/reference, protected by secrets component. |
| Private token-signing key | Multitenant: derived in process from one deployment signing secret, tenant id, purpose and a per-tenant version in PostgreSQL ([deployment-signing-secret](multitenancy-decisions.md#deployment-signing-secret), 2026-11-20); never stored in application tables. The secret reaches roles as a file (Vault Agent in production, Kubernetes/Compose secret in labs). Public verification key and trusted tenant/purpose/version binding may be cached. |
| Vendor-cloud credentials, nightscout-connect credentials, APNs private keys, push/webhook credentials | Recoverable by explicitly authorized consumers. Existing Transit design stores tenant-bound ciphertext/references in PostgreSQL and encryption keys in Vault. Vault Transit is not a KV store for the submitted application values. A separate Vault KV choice is not implied. |

Single-tenant MongoDB and legacy token behavior remain supported. New multitenant
token semantics do not silently change legacy issuance or refuse existing clients.
Management credentials are a distinct audience/purpose from data credentials.

Each tenant keeps its legacy hashed `api-secret` header, subject tokens and socket secret forms. A role resolves the
tenant before it verifies a credential; there is no process-wide multitenant root secret. A data credential never
implies owner management or delegation authority. Audit records name the verified subject or root principal, never an
inferred person.

## Owner permissions and ceilings

Owner is an explicit tenant relationship, separate from legacy data wildcards.
Initial capabilities cover reading effective configuration/provenance, changing
permitted settings, managing uploader/follower credentials and grants, configuring
enabled integrations, export and deletion requests. Operator provisioning,
suspension, policy changes and execution of lifecycle deletion remain on the private
operator plane; there is no public signup. The [preview deletion ceremony](multitenancy-decisions.md#preview-deletion-confirmation)
requires an explicit request/operator confirmation, permits cancellation before
execution starts and imposes no mandatory waiting period. Current authority and
verified artifact/recovery prerequisites still apply. Controller commands require their own reviewed authority.

Secret reveal is a separate permission with recent reauthentication. Ownership
transfer and adding co-owners are sensitive explicit operations; last-owner removal
must not orphan the tenant. Transactional transfer/recovery details require a
bounded implementation contract, not automatic operator access to owner secrets.
For the first preview, [ownership changes are operator-assisted](multitenancy-decisions.md#preview-operator-assisted-ownership).
Self-service co-owner addition and transfer are later enhancements; last-owner
protection, current authority and audit remain required for the operator path.

A grant must fit all three: project delegable catalogue, operator tenant ceiling,
and actor's explicit delegation authority. Possessing a permission does not grant
the right to delegate it. For the first preview the owner defines roles from any
permission string single tenant accepts, wildcards included, under the ceiling
([decision](multitenancy-decisions.md#owner-credentials-single-tenant-equivalent));
a stricter permission model is a [separate proposal for both modes](multitenancy-decisions.md#permission-tightening-applies-to-both).
Unknown roles refuse.
An upgrade must not silently add new capabilities to an existing delegated role.
Role edits have the same ceiling checks as direct assignments. Tightening current
policy bounds effective authority even when an old stored assignment remains.

Management authorization must inspect proposed roles/grants, the actor's current
delegation authority and current policy together inside the mutation transaction.
The existing operation/target-only callback is insufficient for this ceiling.
Permission spellings and complete role catalogue remain design outputs; the adopted
capability groups do not pretend those implementation details are complete.

## Owner surface and configuration

The owner surface is a headless, documented, versioned API on `tenant-admin`; its conformance does not depend on any
vendor UI. A first-party owner UI is deferred. A vendor UI applies the same validation and floors and never puts an
all-tenant service credential on the owner's request path.

Effective configuration follows [D22](multitenancy-decisions.md#d22): code floors, then operator defaults, bounds and
pins, then permitted owner values. The owner-writable names are the [projected display
catalogue](multitenancy-decisions.md#owner-settings-projected-catalogue) plus the plugin `enable` list, with
[bounded alarm thresholds](multitenancy-decisions.md#owner-alarm-thresholds); any other name refuses by name. Role
deployment values stay in the environment, and credentials are not settings. A configuration read returns each
setting's effective value, its source (code default, operator default, bound or pin, or owner value), the stored owner
value and why it is ignored or refused, and never a raw secret. A change is typed, validated, conditional on the
version the owner read, attributed in the audit record, and reaches running roles without a restart.

Limit: `DISPLAY_UNITS` and `SHOW_SECONDS` are exercised end to end (R72); every other owner-writable name shares the typed validation path (`resolveEffectiveSettings`) and is covered by a catalogue-wide validation test (`tests/owner-settings-catalogue.test.js`, reproduced; merged, `a3a130d11` (from `6ffd34946`) is in `official/dev` `8921ebaa2`). The catalogue checks strings and numbers by type only, as a single site accepts any value from its environment.

## Proposed-grant enforcement

The owner policy (`lib/subject-admin/owner-policy.js` at `official/dev` `8921ebaa2`) checks every proposed role and grant against
the project catalogue, the operator's tenant ceiling and the acting owner's current delegation, inside the mutation
transaction, after share-locking the tenant's authorization config, owner policy and actor rows. Permissions are Shiro
strings, wildcards included, and containment is by Shiro implication; the fixed list of terminal operations in that
file is a compatibility inventory for probes, never an authority boundary. The root plane (the tenant's `API_SECRET`,
single-site parity) delegates up to the operator ceiling and has no owner authority. Read-derived from `5e4019ebf`.
The November R53 selected-subset record is
[retained](../remedial/rc-16.0.0-integration-record.md#r53---selected-owner-proposed-grant-policy-on-17f9a457-2026-11-06).

## Shared OIDC integration

The [shared OIDC decision](multitenancy-decisions.md#shared-oidc-provider-renewal)
adopts one optional integration for single-tenant and multitenant Nightscout,
provider-backed renewal first, and separate authorization adapters. Human login,
renewal and logout support should be equivalent for comparable capabilities in
both modes; storage and tenant-resolution differences remain explicit. The intended
single-tenant opt-in is `ENABLE=oidc`, or an equivalent explicit flag if integration
measurement refutes that spelling. Default-off behavior preserves current startup,
web/data authentication and unattended clients. No OIDC feature is implemented or
enabled merely by setting that value today.
The [identity provider decision](multitenancy-decisions.md#deployment-identity-generic-adapter-authentik-reference)
adopts a generic adapter with Authentik as the intended reference, subject to the
Kratos proof, and Kratos as the measured fallback.

Share the provider-facing protocol and session integration. Single-tenant maps
verified provider/subject to local current authority; multitenant resolves the
selected tenant and maps it to current membership, session and grants under RLS.
A provider identity or ID token is not automatically an accepted Nightscout data
credential, root grant or management credential. Human data access and management
access can share login plumbing while retaining explicit permissions/audiences.
Keep native API_SECRET, subject/device tokens and machine renewal compatible.

The existing `single` application supplies the single-tenant HTTP boundary.
Multitenant owner operations use `tenant-admin` on its own listener, initially
co-locatable with `api`; DATA `api`, `realtime` and the private operator `admin`
retain their existing responsibilities. Login/callback/exchange/renewal routes
are not yet implemented or placed by this direction. Prefer composing the common
adapter into the applicable existing boundary over requiring a new process.
No first-party browser UI is required by this integration decision.

Provider-backed renewal obtains new short-lived Nightscout management access from
valid provider authentication and current Nightscout authority. It does not require
Nightscout-owned rotating refresh credentials initially. The provider's login
cookie/session, any Nightscout browser-session cookie, the current server-side
Nightscout session and access bearer token are distinct. The [adopted session
contracts](multitenancy-decisions.md#m6-human-session-effects-2026-11-07)
scope idle/absolute lifetimes to management sessions, order logout local-first with
an optional provider call, fence concurrent renewal and default browsers to an
HttpOnly cookie with direct-token mode retained. The [adopted provider-outage policy](multitenancy-decisions.md#oidc-provider-outage-existing-access)
allows existing valid access only until existing expiry under current local
checks, with no new login/renewal or relaxed freshness. Adopted lifetimes below
remain; provider activity alone cannot bypass current Nightscout authority.

Acceptance must exercise the same synthetic provider/login/renewal contract on
both supported modes, enabled and disabled. Cover missing/wrong issuer/audience,
invalid signatures, identity-to-permission mapping, revocation/expiry, logout,
provider outage and ordinary legacy data-client compatibility. Multitenant adds
foreign-tenant/selector refusal and isolated current authority; single-tenant must
not require multitenant PostgreSQL, a cohort identity service or extra role listeners.
Record unsupported provider capabilities rather than silently weakening guarantees.
Both browser transports are adopted, cookie default; each needs its own acceptance.

## Management authentication and lifetime policy

The owner listener stays separate from data/private-operator listeners. Human
authentication uses an interchangeable identity provider; Nightscout maps verified
provider/subject to current tenant access and exchanges it for a tenant-bound
management token. No custom password/recovery system. Provider sessions alone do
not certify current Nightscout grants; provider logout/revocation propagation must
be part of the eventual session integration contract.

Initial headless management uses explicitly provisioned management credentials
from the private operator plane. A tenant's root secret (`API_SECRET`) has
[single-site parity](multitenancy-decisions.md#tenant-root-single-site-parity):
all data, subjects, roles and the admin tools, never owner or operator authority. It
[may edit any subject](multitenancy-decisions.md#root-may-edit-owner-subjects)
except removing the last usable owner, and cannot grant itself ownership. In
multitenant mode every subject write goes through the owner-aware writer that
enforces that guard. Through the admin tools root [may edit a role's permissions,
not rename it, and may not delete a role a subject holds](multitenancy-decisions.md#root-role-edit-delete);
it [may grant any tenant data permission (`*`) unless the operator narrows the
list](multitenancy-decisions.md#root-grant-ceiling-default-all), never owner or operator permissions.
A subject whose roles grant `admin:api:subjects:*` [uses the admin tools with its
own token](multitenancy-decisions.md#admin-role-subjects-use-admin-tools) under the same guard.
Implementation is `MT-ROOT-ADMIN-PARITY`. An owner [may revoke subjects](multitenancy-decisions.md#owner-may-revoke-subjects)
and [may pause their own site](multitenancy-decisions.md#owner-may-pause); only the operator suspends
and deletes. Unattended uploaders use revocable machine credentials
whose renewal does not require a human login.

Adopted initial limits, subject to measured implementation acceptance:

| Policy | Initial value |
|---|---|
| Human management access token | 10 minutes |
| Human management session idle / absolute lifetime | 30 minutes / 12 hours |
| Authentication freshness for reveal, ownership changes, privileged credential issuance | Within 5 minutes |
| Existing device/client exchange JWT | Preserve 8 hours initially |

Owners may narrow permitted lifetimes; they cannot exceed operator/project bounds.
Idle/absolute expiry requires current server-side session enforcement. Token expiry
is not revocation. Removing a grant or revoking a credential/session takes effect
on the next protected operation across workers, including protected stream delivery.
Already-authorized in-flight work may finish. No stale permission window is adopted.

## Vault verification amendment

Roles derive tenant- and purpose-specific signing keys in process. Signing and local verification use the [deployment signing secret contract](multitenancy-decisions.md#deployment-signing-secret). PostgreSQL holds the accepted version and current authority. The original verification prototype used Ed25519. The [signing-key join](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md#update--second-join-signing-follow-ups-and-harness-cleanup-on-local-branches-2026-11-20) records the later no-Vault issuance and rotation controls.

Verification pins algorithm, issuer, audience, tenant, purpose and key binding;
validates issued/not-before/expiry/lifetime; and rejects unknown keys. Key discovery
never follows a request-supplied URL/JWK. Cache public keys, not stale grants.
Current accepted-key state prevents cached public keys bypassing retirement.

Each protected operation obtains one current authority snapshot covering tenant,
principal/session/credential status, key acceptance, grants and applicable policy.
Evaluate required permissions from that operation's snapshot. Use primary or
equivalently consistent reads; asynchronous replicas/worker-local TTL grants cannot
satisfy next-operation revocation. Management writes additionally fence policy and
grant changes transactionally. RLS and trusted tenant binding remain mandatory.

Bound pools across workers, batch required checks into the snapshot, and apply
pre-verification throttling. A logical snapshot may still require transaction and
tenant-binding round trips; one snapshot is not a claim of one wire request.

## Dependency failures and acceptance

With signing material available to the role and current PostgreSQL authority, token issuance and verification can continue during a Vault outage. Operations that need the tenant data key, including reveal and connector-secret decryption, refuse while Transit is unavailable. Unknown signing keys refuse. PostgreSQL authority outages refuse protected reads
and writes even when the token signature verifies. The [OIDC provider-outage decision](multitenancy-decisions.md#oidc-provider-outage-existing-access)
allows existing human access only within its adopted lifetime and current
Nightscout authority during an identity-provider outage. Provider-dependent
renewal refuses. Local logout/revocation takes effect on the next protected
operation across workers; unavailable current authority refuses even with an
unexpired token. No grace extension or Nightscout-owned refresh system is added.
Provider logout propagation, qualifying idle activity, concurrent renewal and
browser transport have adopted contracts. Upstream logout cannot take immediate
local effect until it is known locally. Human login and sessions ship as optional single-site OIDC (#8993) and as multitenant OIDC (PR-MT #8994), both merged 2026-12-18; the
November joined acceptance records are
([M6a](../../../reports/tenancy/m6a-join-2026-11-09/README.md),
[M6b](../../../reports/tenancy/m6b-join-2026-11-10/b70ad83f-acceptance/README.md));
real identity-provider interoperability is synthetic only.

The [lab](../../../tools/lab/owner-authority/README.md) compares the actual current
credential component/authority adapter with local verification and a bounded combined
snapshot. Required controls cover signatures/audience/tenant, committed revocation
across pools, expired sessions, key retirement and stopped dependencies. Performance
results are synthetic authorization-pipeline measurements, not API-handler throughput,
production capacity, full owner-ceiling acceptance or milestone promotion.

The [November 5 measurement](../../60-research/tenancy/owner-authority-local-verification-2026-11-05.md)
records the reproduced prototype results and their controls. The [R48 application
acceptance](../remedial/rc-16.0.0-integration-record.md#r48---local-public-token-verification-through-actual-api-on-3d5eac19-2026-11-05)
tracks the local branch that wires new-format verification through the actual
API preview. Legacy issuance migration, complete management/session flows and
production deployment acceptance remain separately scoped; local wiring is not
a claim that published operators or all existing clients use the new format.
