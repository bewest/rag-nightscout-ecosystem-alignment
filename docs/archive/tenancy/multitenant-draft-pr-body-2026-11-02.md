## Summary

This draft gathers the dormant PostgreSQL and tenant-control-plane slices on current `dev` for review. It includes:

- PostgreSQL connection, identity, entries read/filter/write, and v3 write-intent support, guarded by tenant transaction context and RLS.
- Candidate PostgreSQL schema and operator migration runner, plus a one-time Nightscout API entries importer.
- Tenant-scoped secrets with Vault Transit support, persisted settings and subject/operator policy, tenant resolution, and provider-neutral HTTP composition.
- Opt-in PostgreSQL-backed two-tenant HTTP lab covering tenant isolation, writes, revocation, startup refusal, and data-plane separation.
- Focused unit, integration, recovery, and authorization tests.

## Review boundary

This is a **dormant implementation and acceptance draft**, not a production multitenancy enablement. The global serving backend registry remains MongoDB-only; no serving role or deployment adapter is enabled. PostgreSQL schemas are candidates and must go through the operator migration path.

The slices do not claim M1, M2, or M3 are complete:

- **M1 remains open:** full entries/API/storage compatibility, query and resource-bound acceptance, and import limitations remain. The importer is offset-paginated and best-effort, not a consistent point-in-time snapshot.
- **M2 remains open:** deployment-owned tenant aliases, trusted credential and current-authorization adapters, production data-router/listener wiring, and lifecycle acceptance remain.
- **M3 remains blocked on M1/M2:** its opt-in HTTP lab passes, but does not establish a production tenant runtime.

## Recorded targeted validation

- Importer, CLI, and PostgreSQL writer tests: 9 total; disposable PostgreSQL importer target test: 1.
- Candidate migration and tenant HTTP Docker suites: 23 combined (13 migration, 10 HTTP lab).
- Provider-neutral resolver/app/JWT HTTP tests: 19; combined secrets/Vault/PostgreSQL policy gate: 37.
- ESLint passes for the changed CRM code; `npm run test:tiers` classifies 473 test files across 8 tiers.
- The broader no-database suite has a known AJV failure; it is unresolved and is not waived by these focused results.

These are the recorded targeted results in the companion acceptance record, not a claim that the full suite passes.

## Design and acceptance records

- [Multitenant delivery dashboard](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenant-delivery-dashboard.md)
- [Multitenant delivery roadmap and dated evidence](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/main/docs/30-design/tenancy/multitenant-delivery-roadmap-2026-11-02.md#m1-m2-code-slices-and-acceptance-2026-11-02)
- Implementation contracts and boundaries are documented in the included README files under `lib/storage`, `lib/migrations`, `lib/secrets`, `lib/tenant-settings`, `lib/subject-policy`, `lib/tenant-resolution`, and `lib/server/tenant-app`.

## Reviewer focus

- Confirm the candidate schema, RLS policy, and operator migration boundaries.
- Review entries behavior and the importer's explicit fidelity/snapshot limits.
- Confirm fail-closed authorization, tenant-bound secrets, and separation of provider-neutral code from deployment-owned wiring.
- Keep serving disabled until the documented M1/M2 gates are met.
