> **Archived 2026-12-18.** #8994 merged to `dev` (`8921ebaa2`); the body posted on GitHub is the record. Current state: [cut plan](../../30-design/tenancy/cut-plan.md#the-series-as-opened).

> **DRAFT, not sent.** Base: slice F (`claude/cut-f-20261217`), with slice G merged; the merge commit empties when G lands in `dev`.

### Multitenant roles on PostgreSQL

A single site is unchanged: it loads none of this code, and the single-site suite and the single-site HTTP
differential run on this head. This PR adds `nightscout multitenant <role>[,<role>...]`: the same API v1, v2
and v3, realtime and alarm behaviour, served for many sites from PostgreSQL, with secrets in Vault.

**Stacked on:** PR-A, PR-D, PR-E, PR-F (OIDC sign-in for a single site) and PR-G (isolated test databases).
Read those first; this PR adds to their text and does not replace it.

**How to read it.** Seven commits, each with a "read first" list in its message:
1. dependencies and the SQL baseline (one schema, eight plain SQL files, `migrations/postgres/0001`–`0008`);
2. PostgreSQL storage behind the storage ports a single site already boots with, and the few lazy edges in
   shared files (each unreached without a multitenant role; listed in the commit message);
3. tenant lifecycle, registry, settings, secrets and authorization;
4. the roles: api, realtime, evaluator, vcpool, tenant-admin, admin; one tenant-resolution rule in every
   role (`Host` selects; `TRUST_PROXY` is the one peer list and is required);
5. owner and admin planes, and the multitenant half of OIDC sign-in (`runtime.multi`, derived signing keys);
6. the move from a single site's MongoDB, and the CLI commands (the roles start from here);
7. the `multitenant-postgres` CI job (required, in `tests-pass`), the `--needs` test runner and the docs.

A reviewer reads first: commit 2's list of edges in shared files (the only code a single site loads), then
`lib/server/serve/index.js` and `roles.js`, then one role end to end (`preview-api.js` with
`lib/server/tenant-app/README.md`).

**Size.** 1,023 files against slice F + G: 384 under `lib/`, 581 under `tests/`, 22 docs, 8 migrations,
20 scripts.

**Single-site effects.** None in behaviour (Gate 1 below). The page bundle grows by about 0.36 kB gzip over
slice F (424,663 bytes, budget 426,000): small hooks in `lib/notifications.js`; the evaluator's private alarm
state lives in `lib/tenant-notifications/private-state.js`, which the client never loads. Isolated test mode
still needs only MongoDB: without `NS_TEST_POSTGRES_ADMIN_URI` the files that need PostgreSQL are left out
and counted.

**Testing** (Node 22.24.0; `test:all` and the differential at `58483dd24`, the rest re-run at `0977d1e72` after the bundle and isolated-mode fixups):
- single-site `npm run test:all` on MongoDB 8.0.40: 0 failing (unit 4,539, dom 404, dependency 391,
  core 338, harness 127, integration 4,118, stress 18 passing);
- `npm run test:multitenant` on PostgreSQL 16.15, MongoDB 8.0.40 and Vault 2.2.1 (disposable containers):
  145 suites, 1,136 passing, 4 pending, 0 failing;
- single-site HTTP differential against `dev` `7c1ba8c08` (client corpus, 114 requests): 111 the same;
  3 differ only in profile `mills` (string versus number), the same three as slices D, E and F;
- `test:tiers`, `test:write-boundary`, page bundle budget: pass.

**Owner configuration limit.** `DISPLAY_UNITS` and `SHOW_SECONDS` are exercised end to end (R72); every other
owner-writable name shares the typed validation path (`resolveEffectiveSettings`) and is covered by a
catalogue-wide validation test (`tests/owner-settings-catalogue.test.js`); `tests/tenant-alarm-parity.test.js`
checks that a default tenant raises the same alarms as a default single site.

**Not in this PR.** Deployment manifests (separate repository); the harness tools the cohort tests used.
