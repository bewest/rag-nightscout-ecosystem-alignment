# Cut plan: the PR series from the multitenant pile to `official/dev`

*Contributor-facing plan, 2026-12-05. Lane CUT-PLAN (session -a8), under
[C7(12)](contracts.md#c7-round-process) and the execution-log row "Ruling, cut method and PR series shape (2026-12-05)"
(alignment `22caf3b680`). Replaces the UPSTREAM-PLAN-H notes (stood down 2026-12-02). A plan for the maintainer, not a
ruling: every recommendation below waits for the decisions in [section 8](#8-decisions-for-the-maintainer).*

*Status: **executed; the series is merged to `official/dev` (2026-12-18, `8921ebaa2`), not released.** The plan below is the record of how it was cut.*

*Sources: pile core `claude/freeze-20261205` @ `0918c35bc` (FREEZE-EXIT has not moved it), `official/dev` @ `79144cbd0`
(`git ls-remote official refs/heads/dev`), deploy `b2c8b88` (not read: nothing in the cut changes it). Labels:
**measured** (a run of mine, named), **reproduced**, **read-derived** (from code at `0918c35bc`). Inventory sub-tables
were produced by two Sonnet helpers from `git diff` and `require()` reads and spot-checked; they are read-derived.*

*Refreshed 2026-12-14 (lane EXIT-PACKET) against the frozen candidate `79a96ca3a` (deploy `d6428e4`; `official/dev`
still `79144cbd0`): section 1 re-measured; X-1, X-2, the schema reduction and M-1..M-9 recorded as done or decided;
section 6 re-read against the candidate. Sections 2 and 3 keep their `0918c35bc` measurements, with notes where X-2
moved them; the S0 projection re-measures section 2.*

## The series as opened and merged

Matched by branch with `gh pr view <n> --json headRefName,baseRefName,state`; heads from `git ls-remote official`
(2026-12-18). GitHub stack 8998 held exactly the five slices, A at position 1 to PR-MT at 5, with base `dev` at
`87128c87e` (`gh api repos/nightscout/cgm-remote-monitor/pulls/<n>` `.stack`, 2026-12-18); the release PR #8824
(`dev` → `master`) is in no stack (the earlier stack 8995 had it beneath slice A). The series' final tree is PR-MT's.

**Merged 2026-12-18 as one GitHub stack, 19:02:37Z to 19:02:41Z** (`gh pr view <n> --json state,mergedAt,mergeCommit`,
2026-12-18). The merges are one first-parent chain on `dev`, in stack order. `official/dev` is `8921ebaa2`
(`git rev-parse --short=9 official/dev`); its tree `252f01a32` equals the tree of the tested PR-MT head `bfbe811da`
(`git rev-parse <commit>^{tree}`). The columns "base" and "head" below are as opened, then the head at merge.

| plan slice | PR | official branch | base | state | head at merge | merge commit |
|---|---|---|---|---|---|---|
| PR-A socket handlers and settings parsing | #8989 | `claude/cut-a-20261217` | `dev` | merged | `3d145834e` | `ef3e6a7a4` |
| PR-D one clinical write contract | #8991 | `claude/cut-d-20261217` | A | merged | `c781392eb` | `e294caf48` |
| PR-E storage port seam | #8992 | `claude/cut-e-20261217` | D | merged | `0a934327b` | `351af752d` |
| PR-F optional single-site OIDC | #8993 | `claude/cut-f-20261217` | E | merged | `e24686391` | `17738c545` |
| PR-G test tiers | #8990 | `claude/cut-g-20261217` | `dev` | merged (earlier, with the 16.0.0 train) | `6a207f207` | `7134dadf6` |
| PR-MT multitenant roles on PostgreSQL | #8994 | `claude/cut-pr-mt-20261217` | F | merged | `bfbe811da` | `8921ebaa2` |
| PR-B, PR-C, PR-H | — | — | — | left the series: their pieces reached `dev` through the 16.0.0 train | — | — |

Heads as first opened (2026-12-18 morning, before the two merge-forwards of `dev`): A `da2e3919c`, D `c09aa9ecf`, E
`5938971c4`, F `c6f91c9ba`, PR-MT `5e4019ebf`. Merged is not released: no 16.0.0 tag exists; the series reaches
operators with that release (decision in [16.0.0 decisions](../../../releases/cgm-remote-monitor-16.0.0/decisions.md)).
Item `PR-MT-DELIVERY` in the queue holds the series' state.

PR-MT also carries the core change of the [serving image](contracts.md#c7-12-serving-image) rule (option A: `ui` and
`socket-edge` as core roles, the migration loader's default). #8898 remains the pile, to be closed with links to the five merged PRs and the equivalence record (`HANDOFF-EQUIVALENCE-20261217.md`, local; [C7(12)](contracts.md#c7-round-process)); the closing comment is a draft until the maintainer posts it.

## 1. Scale of the pile (measured, `git diff --numstat 79144cbd0 79a96ca3a`, 2026-12-14)

| | files | added | deleted |
|---|---:|---:|---:|
| all | 1,185 (1,035 added, 150 modified) | 154,292 | 1,889 |
| `lib/` | 459 | 52,277 | 1,506 |
| `tests/` | 659 (138 fixtures) | 92,614 | 351 |
| `docs/`, `scripts/`, `tools/`, `migrations/` | 22 / 21 / 7 / 8 | 4,055 / 2,094 / 817 / 2,134 | 0 / 23 / 0 / 0 |

At `0918c35bc` (2026-12-05) the same measure gave 1,276 files, +174,211 −1,694; the drop is the schema reduction
(catalogue JSON, namespaces, recommission) and X-2. 2,225 commits on the pile since the merge base `79144cbd0`
(`git rev-list --count`). `official/dev` already carries the earlier architecture
(write-intent, `lib/server/serve/{api,index,listeners,roles}.js`, the `nightscout multitenant` stub that exits 64), so
the cut adds to an existing seam rather than introducing one.

## 2. What a single site runs (measured)

Method: the pile started as a single site is (`node lib/server/server.js`, default env, own MongoDB 8.0.34 container
`cutplan-mongo`, cores 4-7) with a preload that lists every in-tree module in `require.cache`.

| run | in-tree modules loaded | of them added by the pile |
|---|---:|---:|
| boot, idle 25 s | 220 | 17 |
| boot plus 16 requests (v1 GET of six collections, status, verifyauth, v2 properties, `/`, two v3 reads, v1 POST of entries, treatments, device status, profile) | 221 | 18 (adds `lib/api3/tenant-authentication.js`) |
| `ENABLE="oidc careportal"`, no OIDC settings | boots to the boot-error page ("Unable to setup optional OIDC") | — |

The 18 added modules a single site loads: `lib/api3/shared/{collectionWriteIntent,jsonParser}.js`,
`lib/api3/tenant-authentication.js`, `lib/authorization/default-roles.js`,
`lib/human-session/{engine,http,provider,runtime,socket}.js`, `lib/middleware/body-limits.js`,
`lib/server/{batch-chunks,clinical-fields,devicestatus-created-at,entry-date,settings-from-env,socket-write-handlers}.js`,
`lib/storage/{failures,write-limits}.js`. Of the 120 modified files, 60 `lib/` files are loaded (after the request burst).

The static `require` closure of `lib/server/server.js` is 541 files on the pile and 212 on `official/dev` (measured, my
`closure.js`, lazy requires included). It overstates what runs: only **11 lazy edges** lead from loaded files into added
modules that a default single site does not load (measured):

| from (loaded) | to (not loaded) | what it is |
|---|---|---|
| `lib/api/entries/index.js:112-113`, `lib/storage/failures.js:17-18` | `lib/tenant-lifecycle/generation-scope.js` | multitenant refusal classification (`LIFECYCLE_WINDOW_*` codes) |
| `lib/server/batch-chunks.js:125` | `lib/storage/batch-deadline.js` | chunked batch writes, taken only when `!singleSite()` (`:96`) |
| `lib/human-session/runtime.js` | `access-config`, `identity-list`, `mongo`, `provision`, `subject-roles` | single-site OIDC, only with `ENABLE=oidc` (`runtime.js:35`) |
| `lib/human-session/runtime.js` | `postgres`, `registry-runtime` | multitenant OIDC (`runtime.multi`) |

So a single site's code path is a small, well-bounded set. Everything else in the pile, about 1,100 files, runs only
under `nightscout multitenant <role>` or an operator CLI command.

*Moved since (read-derived, `79a96ca3a`):* X-2 sets `ctx.storagePorts` at boot in both modes, so a single site now also
loads `lib/storage/ports.js` and its MongoDB adapter (`lib/server/bootevent.js:248-249`), and `singleSite()` is deleted
(no match in `lib/`). The fit-curve change (`79a96ca3a`) edits `lib/data/treatmenttocurve.js`, which a single site runs.

Single-site parity of the whole pile (quoted, PARITY-EXIT, `HANDOFF-PARITY-EXIT-20261205.md`): Gate 1 `--single-site`
114 requests, 111 identical; the 3 differences are one intended conversion, profile `mills` numeric text stored as a
number (C4(4)).

## 3. Inventory by piece

Classes as the brief defines them. "Single site runs it" is from section 2 (measured for loaded modules, read-derived
for the guarded branches inside them). Lines are added lines in `lib/` unless marked.

### 3.1 Pieces a single site runs or can opt into

| piece | files and lines | single site runs it | what a single-site operator notices | class | BF | in `official/dev` |
|---|---|---|---|---|---|---|
| **Data loader** merge and read order | `lib/data/dataloader.js` (+128/-124), `tests/dataloader.test.js` | yes | nothing visible; a load with many treatments costs less (BF-246); the profile-treatment working set no longer depends on read completion order (BF-247) | single-tenant fix | BF-246, BF-247 | no (BF-246's own branch `f97df2c1c` is not an ancestor; measured) |
| **Treatment BG fit** (`79a96ca3a`, joined 2026-12-13) | `lib/data/treatmenttocurve.js` (+61/-8, required by `dataloader.js:4`), `tests/data.treatmenttocurve.property.test.js`, `tests/fixtures/treatmenttocurve-reference.js` | yes | nothing in output (property test against the old function); a load with many SGVs and treatments costs less | single-tenant fix (performance) | — | no |
| **Upload body limit** | `lib/middleware/body-limits.js` (49), `lib/api/{entries,treatments,devicestatus}/index.js`, `lib/server/env.js` (`uploadBodyLimit`), `lib/api3/shared/jsonParser.js` (17, a move out of `lib/api3/index.js`), README | yes | new `UPLOAD_BODY_LIMIT` (default `50mb`); device status accepts more than 1 MB | single-tenant fix | BF-241 | no (`1820bae16` not an ancestor; measured) |
| **Clinical write contract**, one rule set in both modes (C4(4)) | `lib/server/clinical-fields.js` (173), `entry-date.js` (56), `devicestatus-created-at.js` (25), `lib/api/shared/batch-reply.js`, `lib/api3/shared/operationTools.js`, `lib/api3/generic/{create,update,patch}/operation.js`, `lib/api3/generic/{collection,search/input}.js`, socket handlers, `lib/storage/{write-intent,read-contract}.js` (single-site hunks), swagger | yes | see [section 6](#6-changes-a-single-site-notices) items 1-5, 8, 10 | single-tenant fix | — | no |
| **Small v1 fixes** | `lib/language.js` (translations from the module, not cwd), `lib/authorization/storage.js:380` (non-string token no longer throws), `lib/api/{food,profile}/index.js` read and remove errors | yes | storage errors on food and profile answer 500 instead of 200 with an empty body | single-tenant fix | — | no |
| **Backend rules converged** (CONVERGE-RULES, 2026-12-07) | `lib/api/activity/index.js:152-153`, `lib/server/treatments.js:210,239`, `lib/server/devicestatus.js:74`, treatments and device-status delete replies; `tests/converge-rules.test.js` | yes | a failed activity DELETE answers 500 (was 200, BF-255); a failed treatment write is replied and not announced (BF-256); a device-status write failure stays an Error (BF-257); a failed treatments or device-status delete answers 500 "Storage Error" | single-tenant fix | BF-255, BF-256, BF-257 | no |
| **Socket write handlers moved** | `lib/server/socket-write-handlers.js` (898 new) from `lib/server/websocket.js` (-800) | yes | nothing (read-derived: the move was not diffed line by line) | architecture | — | no |
| **Settings parsing moved** | `lib/server/settings-from-env.js` (136) from `lib/server/env.js` (-94) | yes | nothing (no variable renamed or dropped, read-derived) | architecture | — | no |
| **Injection seams with single-site defaults** (after X-2: one storage port interface, `lib/storage/ports.js`, MongoDB adapter chosen at boot; `singleSite()` deleted; refusals answered by `lib/api/shared/storage-failure.js`) | at `0918c35bc`: `lib/storage/tenant-scope.js` (`singleSite()`, +14), `lib/storage/{failures,write-limits}.js` (81), `lib/server/batch-chunks.js` (142, chunking guarded), `lib/server/srv-dates.js` (AsyncLocalStorage allocator), `lib/api3/shared/collectionWriteIntent.js` and the v3 write step in `insert`/`delete`/`replace`, `lib/api/index.js` (domains), `lib/api2/index.js` (`compatibilityOnly`), `lib/api/status.js`, `lib/api3/specific/{status,version}.js`, `lib/middleware/configure-request.js`, `lib/notifications.js` (`privateState`), `lib/server/cache.js`, `lib/data/ddata.js`, `lib/authorization/default-roles.js` (12) | yes, default path | nothing (Gate 1 parity, quoted) | architecture | — | no |
| **Optional OIDC sign-in for a single site** (`ENABLE=oidc`) | see [section 4](#4-bundles-oidc-and-others): about 1,740 lines in 19 modules plus about 300 lines of hooks and client UI | only with `ENABLE=oidc`; `runtime.js` and `socket.js` load always and stay inert | with `ENABLE=oidc`: a sign-in under `/api/v2/oidc` (`human-session/http.js:8`), cookie or bearer sessions, an identity list applied at each start; without it, nothing | feature (security-relevant) | — | no |
| **Test infrastructure** | `scripts/test-tiers.js` (+140, isolated per-file databases, `--jobs`), `scripts/execution-reporter.js` (+22), `scripts/check-write-{boundary,intent}.js`, `tests/tiers.json` (its single-site entries), `tests/test-select.test.js` | n/a | nothing | test infrastructure | — | no |

Single-site tests the pre-multitenant PRs carry (read-derived, inventory `inv-tests.tsv`): about 4,170 added lines in
64 files (`api.*`, `api3.*`, `write-intent.*`, `write-step`, `dataloader`, `entry-date`,
`devicestatus-created-at`, `fractional-entry-date` (mixed), `batch-chunks`, `mongo-storage`, `authorization-*`,
`websocket.*`, `nightscout-cli`), plus about 6,000 for OIDC (20 `tests/human-*` files less the four registry and
PostgreSQL ones, and the 21 `tests/native/oidc-matrix` files and fixtures).

### 3.2 Pieces only a multitenant role runs

None is loaded by a default single site (measured, section 2). Lines are `numstat` sums by directory (measured) less the single-site modules of 3.1 (estimate); test lines come from the test inventory's piece mapping (read-derived).

| piece | `lib/` lines | tests (lines, read-derived) | depends on |
|---|---:|---:|---|
| storage: PostgreSQL ports, lean clinical layout, device-status days and sealing, label keys, write clock, durable replay, resident window (`lib/storage/postgres-*`, `lean-*`, `devicestatus-*`, `resident-window`, `realtime-window-role`, …) | about 9,000 | 25,600 | migrations, pgstream, tenant-lifecycle, writer-driven |
| roles and serving: `lib/server/serve/*` (48 added), `lib/server/internal-api`, `lib/server/tenant-app`, `lib/server/realtime`, `lib/cli/commands/multitenant.js`, tenant socket forwarding | about 18,000 | 21,600 | nearly every piece below |
| tenant lifecycle, registry, settings, authorization, ownership, operations, activity, alarms, notifications, archive, resolution, environment | about 14,000 | 18,000 | storage, migrations, secrets |
| secrets (Vault, legacy credentials) less the four single-site modules | about 1,700 | 4,400 | tenant-lifecycle |
| pgstream, realtime ownership, pool membership, internal hints, writer-driven, trusted worker | about 2,400 | 4,300 | storage, serve |
| legacy move (MongoDB to PostgreSQL loader, comparator, catch-up) and the `load`, `compare`, `legacy-catchup` commands | about 2,000 | 2,700 | registry, archive, connector |
| connector pool (`lib/tenant-connector`) | about 1,070 | 1,350 | secrets, settings |
| owner and admin planes: `subject-admin`, `management-sessions`, `subject-policy`, `operator-policy`, `lib/server/subject-management-app.js`, owner sign-in | about 1,700 | 2,800 | human-session (multitenant half), storage |
| multitenant OIDC: `lib/human-session/{postgres,registry-runtime,registry-access}.js` (295) and `runtime.multi` | about 300 | 480 | identity PR |
| evaluator views and private acquisition: `lib/data/views/index.js` (+401), `lib/data/{evaluator-due,private-acquisition,resident-working-set,tenant-projection-evaluator,window-levers,working-set,json-copy,moment-memo}.js` | about 1,800 | 1,500 | storage |
| migrations (at `79a96ca3a`, after SCHEMA-REDUCE and M-8): one schema `nightscout`, eight plain SQL files `migrations/postgres/0001-0008` (2,134 lines, group roles and grants included), the runner `lib/migrations/postgres.js` and `postgres-check.js`; the catalogue JSON, `migrations/candidates`, `migrations/released` and the MongoDB backend are gone | not re-measured + 2,134 SQL | not re-measured | — |
| metrics, diagnostics | about 930 | 700 | — |
| guarded branches inside shared files: about 33 hunk groups in about 25 v1, v3 and storage files (`storagePorts` hooks, `!singleSite()` branches, `resolveRequest`, `reads.intent`, NSCLIENT_ID out of client ids) | about 600 | in the tests above | storage ports |
| CI job `multitenant-postgres` (`.github/workflows/main.yml` +34), `npm run test:multitenant`, `scripts/test-multitenant.js` and the `*-controls.js` scripts | — | — | — |
| dependencies `pg`, `pg-copy-streams`, `umzug`, `@prometheus-io/client`; `csv-parse` moved to dependencies (48 lock packages added, 0 changed, read-derived) | — | — | — |
| docs: `docs/*` (19 product docs, 4 milestone-named) | 4,223 (docs) | — | — |

Harness and tooling that stay out of core: `tools/lab/tenant-whole-c` (16 files), `tools/audits/cohort` (5),
`tools/trusted-worker` (2). Six core tests and three `lib/` READMEs name them (`tests/{tenant-operations,
tenant-deployment-operations,cohort-tools.integration,api.id-batch-replies,settings-function-privileges,
tenant-lifecycle}.test.js`); see decision M-6. *At `79a96ca3a`:* `tools/lab/tenant-whole-c` is gone (SCHEMA-REDUCE B2,
`8cbe65fe4`); `tools/audits/cohort` and `tools/trusted-worker` remain (57 files under `tools/`), and two tests still name
them (`api.id-batch-replies`, `cohort-tools.integration`; measured by `git grep`).

## 4. Bundles: OIDC and others

### OIDC (measured separability)

- **Single-site OIDC set**, static closure of the single-site entry points with `postgres.js` and `registry-*` excluded
  (measured): 19 added files, 1,740 lines: `lib/human-session/{engine,provider,http,access-config,access,local-signing,
  identity-list,provision,subject-roles,mongo,private-setting,socket,management}.js`,
  `lib/secrets/{derived-signing,vault-access-signing,vault-token-source}.js`,
  `lib/tenant-authorization/{access-token,signature-proof}.js`, `lib/authorization/default-roles.js`.
- **Hooks** in shared files (read-derived, inventory rows): `lib/authorization/index.js` (+54, human branch in
  `resolveWithRequest`/`isPermitted`), `lib/authorization/endpoints.js` (`managementPermission`), `lib/api3/security.js`,
  `lib/api3/{alarmSocket,storageSocket}.js` (+81), `lib/server/websocket.js` human handling, `lib/server/{app,bootevent}.js`,
  `lib/middleware/credential-cache.js`, `lib/client/{hashauth,index}.js` (+114), `views/partials/page-scripts.ejs`,
  `lib/server/serve/api.js` (+1). Dependencies `openid-client`, `jose` (dynamic import, `provider.js:38`).
- **Multitenant half:** `runtime.multi` and `postgres.js`, `registry-runtime.js`, `registry-access.js`; the only edges
  from the single-site set into it are the two lazy requires in `runtime.js` (measured, section 2).
- **Owner sign-in** (`subject-admin`, `management-sessions`, `subject-management-app.js`, owner-preview) is reached only
  from `lib/server/serve/{owner-preview,admin-preview,preview-api}.js` and tenant-lifecycle (read-derived): multitenant.

**Recommendation: an identity PR before the multitenant PR** (PR-F). The single-site set is self-contained, a single
site can run it, and it is the part a reviewer most needs to read as one: provider flow, cookie and CSRF sealing,
session engine, access tokens, authorization hook, socket re-authorization, client UI. The multitenant half then
arrives in the multitenant PR as about 300 lines of storage and registry adapters. Pieces that move:
`runtime.js` loses `multi` in PR-F (a local refactor; the multitenant PR adds it back), and the two single-site modules
under multitenant-named directories (`tenant-authorization/access-token.js`, `signature-proof.js`) move first (X-3; not
done on the pile, both still under `lib/tenant-authorization/` at `79a96ca3a`; folded into the S0 projection).
The alternative, OIDC inside the multitenant PR, keeps one review but makes an opt-in single-site feature wait for the
largest PR and hides about 2,000 lines of authentication code among 55,000.

### Other bundles

| bundle | why together | where |
|---|---|---|
| clinical write contract with `utcOffset`, fractional dates, `created_at` defaulting, `read-contract` `===`, swagger types | one rule set (C4(4)) applied on v1, v3 and the socket; split, each part looks arbitrary | PR-D |
| BF-241 with the parser move out of `lib/api3/index.js` | same theme (request body limits) | PR-C; BF-242, BF-243, BF-245 (open, same mechanism, not in the pile) fit here as follow-ups |
| BF-246 with BF-247 | same file and test | PR-B |
| seams with their single-site defaults | each is small and only a seam; together they show the injection pattern the multitenant PR consumes | PR-E |
| storage ports, migrations, roles, lifecycle, registry, owner/admin planes, legacy move, connectors | mutually dependent (section 3.2 depends-on column; the piece graph has cycles among `lib/server/serve`, `tenant-lifecycle`, `storage`, `tenant-registry`) | the multitenant PR, as ordered commits |

## 5. The PR series

PR rows are proposals; sizes are lines added in `lib/` (tests in brackets, read-derived) on the pile's final state.

| order | PR | pieces | size | depends on | parallel with | decisions it needs |
|---|---|---|---|---|---|---|
| 1 | **PR-A** Socket write handlers and settings parsing in their own modules | handler move, settings move, `check-write-*` gate updates | about 1,050 moved (100) | — | B, C, G, H | none |
| 1 | **PR-B** Data loader: linear merge (BF-246), fixed treatment read order (BF-247), treatment BG fit once per call | dataloader, `treatmenttocurve.js` | 128 + 61 (111 + 166) | — | all | none; dataloader part **cut and checked** (section 9); the fit-curve commit `79a96ca3a` joins it (same theme: load cost, output identical) |
| 1 | **PR-G** Test tiers: isolated per-file databases | runner, reporter, tiers entries, `test-select` | 160 (500) | — | all | none |
| 1 | **PR-H** Small single-site fixes | `language.js`, token type, food/profile error replies, BF-255..BF-257 (converged backend rules) | about 60 + CONVERGE-RULES (150 + `converge-rules.test.js`) | — | all | M-3, decided (the 500 replies are visible) |
| 2 | **PR-C** Upload body limit setting (BF-241) | `body-limits.js`, v1 parsers, `jsonParser.js`, README | about 120 (300) | A (env split) | D, E | none (BF-241 fix already reviewed in the register) |
| 2 | **PR-D** One clinical write contract on API v1, v3 and the socket (C4(4)) | section 3.1 row | about 900 (1,800) | A | C, E | M-3, decided |
| 2 | **PR-E** Storage port seam with the MongoDB adapter (X-2) and the other seams | section 3.1 row | about 400 (600), not re-measured after X-2 | A | C, D | M-1, M-4, decided |
| 3 | **PR-F** Optional OIDC sign-in for a single site | section 4 | about 2,050 (6,000) | E (default roles, authorization), A (socket) | — | M-2, decided |
| 4 | **PR-MT** Multitenant roles on PostgreSQL | section 3.2, the multitenant storage adapter, CI job, dependencies, docs, deletions of section 7 | not re-measured (the pile lost about 20,000 added lines since 2026-12-05, section 1) | all above | — | M-5..M-9 decided; M-8 done on the pile |

PR-MT is one PR, organised as ordered commits so it can be read in layers: (1) dependencies and the one-schema SQL
baseline (M-5); (2) storage ports and the guarded branches in shared files; (3) tenant lifecycle, registry, settings,
secrets, authorization; (4) serve roles: api, realtime, evaluator, vcpool, tenant-admin, admin; (5) owner and admin
planes and multitenant OIDC; (6) legacy move and CLI; (7) CI job and docs.

Parallelism: A, B, G and H are cut at once; C, D and E at once after A is cut (they may be cut before A merges, stacked
on it); F after E; MT last. Each PR is green on `official/dev` plus its predecessors and passes Gate 1 `--single-site`
(C7(12)).

## 6. Changes a single site notices

From the modified-file inventory (read-derived) unless marked; the PR that carries each in brackets. Line numbers
re-read at `79a96ca3a` (2026-12-14).

1. **Clinical field contract** [D]: arrays or objects in declared scalar fields are refused; numeric text is stored as
   a number (measured for profile `mills` by PARITY-EXIT; still the only E4 difference on `efc6b883b`); empty, `false`
   and `null` are removed from numeric fields; `created_at`, `dateString` and `sysTime` must be ISO with an explicit
   offset and are stored as UTC ISO; an entry's `dateString` and `date` must agree within 1 s. Before, stored as sent.
   Mechanism: `clinical-fields.js:67` (`normalize`), called from `api/shared/batch-reply.js:118,159`,
   `api3/shared/operationTools.js:194`, `socket-write-handlers.js:327,576`.
2. `utcOffset` sent by the client is kept; a derived one is `0`, never `-0` [D] (`devicestatus.js:81`,
   `write-intent.js:987-989,1309-1310`, `api3/generic/collection.js:202-204`).
3. A fractional-millisecond numeric entry date is stored as sent and accepted as a v3 search bound [D].
4. v1 treatments POST defaults `created_at` only when the key is absent [D] (`api/treatments/index.js:134`).
5. Numeric ids compare by `===` in `read-contract.js:30` [D].
6. `UPLOAD_BODY_LIMIT` (default `50mb`); device status no longer refused above 1 MB [C].
7. Food and profile read or remove errors answer 500 instead of 200 with an empty body [H].
8. Swagger (v1 and v3) types: `sgv` is a number [D].
9. Data loader cost and order [B]: no response change measured (Gate 1 114/114, section 9). The treatment BG fit
   (`79a96ca3a`) is output-identical by its property test and cheaper on large windows [B].
10. Boot always loads `human-session/runtime.js` and `socket.js`, inert without `ENABLE=oidc`; with it and a bad
    configuration the site shows the boot-error page [F] (measured, section 2).
11. CLI help lists `admin`, `legacy-catchup`, `load`, `migrate` (PostgreSQL only since M-8), `compare`;
    `healthcheck --endpoint/--socket` [MT].
12. `.dockerignore` no longer excludes `.browserslistrc` [MT or a tooling PR].
13. Failed writes and deletes [H]: activity DELETE on a storage error answers 500, not 200 (BF-255); a failed treatment
    write is replied and not announced to sockets (BF-256); a device-status write failure is kept as an Error (BF-257);
    a failed treatments or device-status delete answers 500 "Storage Error" (CONVERGE-RULES, reproduced 7 of 7 on
    MongoDB 8.0.34, execution log 2026-12-07).
14. Boot sets one storage port with the MongoDB adapter [E]: no response change (X-2: single-site differential 111
    identical, 3 differ, the same as its base).

Not a change, a kept difference: a v3 search with no sort keeps the existing order on a single site; date-first order
(C4(7)) is built for multitenant only (`tests/api3-default-sort.test.js:3-6`; E6 packet C4.2). The 2026-12-14 #8898
draft lists items 1-14 in plain language; each PR body names its own.

## 7. Deletions and cross-cutting refactors

### 7.1 Cross-cutting refactors, on the pile before the cut (C7(12))

| id | refactor | why cross-cutting | owner | size |
|---|---|---|---|---|
| X-1 | **STATELESS-API-PORTS**: per-process storage ports, tenant per request; removes the api tenant cache, build queue, four `NS_POOL_API_TENANT_*` knobs, two refusals and the 10,000 cap. Census rows A1, A2, A3, A5, A11, with A6 moving (`../../archive/tenancy/per-tenant-construction-census-2026-12-05.md`, branch `24f86e2021`) | changes the port factory signature and the `storagePorts.resolve` seam that the shipping v1/v3 handlers carry (census); the guarded branches in shared files (section 3.2) are built on it | held lane (brief amended by -a8): A Opus, B Fable, C Sonnet | census: about 168 KB per tenant removed; lines not measured |
| X-2 | **One storage-hook seam in the shared handlers**, folded into X-1 phase B: the about 33 guarded hunk groups (`port()`, `storageError()`, `validateSubmission`, `resolveRequest`, `reads.intent`) collapse to the port interface X-1 creates, so the single-site handler code is the same text in PR-D/E and PR-MT | decides what PR-D and PR-E contain and how PR-MT adds to them; doing it during the cut would be done three times | lane X-2 STORAGE-SEAM (decided M-1, 2026-12-07): A Opus, B Fable, C Sonnet; X-1 did not fold it in | read-derived, about 600 lines touched |
| X-3 | **Move single-site modules out of multitenant-named directories**: `lib/tenant-authorization/{access-token,signature-proof}.js` to `lib/authorization/` (or `lib/human-session/`); review whether `lib/secrets/{derived-signing,vault-access-signing,vault-token-source}.js` stay under `secrets/` | PR-F needs them and PR-MT's requires change with them | Sonnet, on the pile | about 10 require edits |

State at `79a96ca3a`: **X-1 merged** into the pile 2026-12-06 (`75733a8e5`, then `de6c52f8b`; no
`NS_POOL_API_TENANT_*` left in `lib/`, measured). **X-2 merged** 2026-12-07 (`b3ba56a42`, with FT2-SHAPES and FT3-TIERS;
mode-check lines 74 → 15). **X-3 not done** on the pile; folded into the S0 projection (local
`BRIEF-CUT-S0-PROJECTION-20261214.md`), which lists each move for equivalence, so the pile does not reopen after E1.
The schema reduction (SCHEMA-REDUCE, merged 2026-12-08 at `efc6b883b`) was requalified with X-1 and X-2 by REQUAL-CUT
(kind C5(1) PASS; paid 3k relaunch, execution log 2026-12-10).

Census rows R7, F2, E2, E5/R5, E4/R4, E6/R6, F1, V2 and A4 are local to PR-MT (census handoff) and are done while PR-MT
is cut. Their contract notes (C2(7) amendment for A1/A2; C2(7)'s "warm in the background" describing F2; no decision
row for R7) go to the contracts owner, not this plan.

### 7.2 Local refactors done while a PR is cut

- **Single-site projection of shared files** (PR-D, PR-E, PR-F): the pile's final shared files minus their guarded
  multitenant branches (after X-2 these are one seam, not 33 hunks). `write-intent.js` (+343/-48, mostly multitenant)
  and `socket-write-handlers.js` are the risky ones.
- `human-session/runtime.js` without `multi` in PR-F.
- Renames of milestone names (D-5, D-6), census local rows: PR-MT. The migration baseline (M-5) is already squashed
  on the pile (SCHEMA-REDUCE: `migrations/postgres/0001-0008`); PR-MT carries it as it stands.

### 7.3 Deletion list (read-derived; each cites what retired it)

| id | item | retired by | where |
|---|---|---|---|
| D-1 | `tests/retired-names.test.js` (138): it guards names that never reached `official/dev` | C7(5) is pile hygiene; upstream has none of the names | PR-MT does not carry it (M-7) |
| D-2 | refusals of never-shipped names: `lib/server/serve/preview-realtime.js:74` (`intakeProfile`, `predecessorProfile` → `REALTIME_CONFIG_REFUSED`), `lib/pool-membership/index.js:34` (`poolProfile` → `POOL_MEMBER_PROFILE_RETIRED`); their test arms in `tenant-native-selection.test.js`, `evaluator-schema-work.test.js` | `legacy-topology-retirement` | PR-MT (M-7) |
| D-3 | `lib/pgstream/intake-profile.js` keeps constants under a retired name; rename to its content (work-state constants), update `native-selection.js`, `recommission-checkpoints.js`, `tests/pgstream-intake-profile.test.js` | `legacy-topology-retirement` | PR-MT |
| D-4 | create-then-drop pairs in catalogues: `pgstream_evaluator_due` (`migrations/candidates/postgres-evaluator-work-v2.json:40` creates, `:88` drops; `evaluator-checkpoint-rewrite-sql.js:28`), `tenant_notification_schedule` (`lib/tenant-notifications/postgres-candidate.json:47` creates, `:57` drops), removal migrations `0004_realtime_receipt_removed`, `0011_evaluator_slice_scans`; two baselines `migrations/released/round{5,6}-baseline.json` with the same 14 catalogues | C2(2) round 6 (D3), C6(4) round 6, C3(7) "baseline squashed once" | **done on the pile** by SCHEMA-REDUCE (catalogue JSON and `migrations/released` absent at `79a96ca3a`) |
| D-5 | milestone-named files: `docs/m1-backend-coverage.{md,json}`, `docs/m5-*.md` (1,263 lines), `lib/diagnostics/m7.md`, `tests/m7-diagnostics*.test.js`, `tests/round3-*.integration.test.js`, `tests/fixtures/m5-current-state-proof.js`, `scripts/test-m7-diagnostics-controls.js` | C7(12): the series carries the final state, not round names | rename or delete in PR-MT |
| D-6 | status and planning notes inside `lib/`: `lib/server/serve/evaluator-consumers-NATIVE-PLAN.md` (says the route "defaults off"), `lib/tenant-notifications/NATIVE-PLAN.md` ("not executed"), `lib/tenant-lifecycle/{CEREMONY,IDENTITY-IMPORT-REVIEW}.md`, `lib/tenant-operations/acceptance-plan.md`, `lib/server/serve/datastore-recovery.md` | the grant ceremony retired for a disposable harness (M6 split, 2026-11-09); "UNMEASURED/source-only" wording predates the campaigns | delete or fold into the component READMEs in PR-MT |
| D-7 | comments naming retired switches: `evaluator-consumers.js:11` (`NS_CONSUMER_PASS_PREREAD`, `NS_CONSUMER_ONE_SELECT`), `pgstream/activity-scheduler.js:17` (`NS_EVALUATOR_ORDER`), `storage/devicestatus-days.js:349` | C8(2); clauses state the current rule only | PR-MT |
| D-8 | dead switches and paths: the four `NS_POOL_API_TENANT_*` knobs (X-1); census F2 (`tenant-startup` `all` mode, warm queue, `NS_TENANT_READINESS`, about 110 lines, no caller), R7 (`socketForwarding.maxTenants`, no reader), E2 (`evictAfterMs`) | `machinery-admission`, C8(4) | the knobs: done by X-1; the rest PR-MT |
| D-9 | MongoDB backend of `nightscout migrate` (`lib/migrations/{mongodb,mongo-catalogue}.js`, 238 lines, `umzug`, added `562f62068`, 2026-11-02): no product catalogue ships for it (only `tests/fixtures/migrations/mongo-test.json`) | `machinery-admission` (no operator behaviour named); `no-direct-mongo-writers` | **done on the pile** (M-8 decided 2026-12-08; core `1792a53ca`, 13 files +24 −1,169) |
| D-10 | `tools/audits/cohort`, `tools/trusted-worker` (`tools/lab/tenant-whole-c` already removed by SCHEMA-REDUCE B2) | harness outside core (C7(12) equivalence exclusion) | out of every PR; M-6 for the two tests that still name them |
| D-11 | the two tests encoding the startup refusals C6(1) retired | C6(1) (2026-12-01) | **done on the pile** (`de6c52f8b`) |

The 114 test, script and doc files that mention "retired" or a round (inventory flag) were not read one by one; the word match
over-flags. PR-MT's cut lane reads each before keeping it.

Switch count (signal, C7(6)): 122 distinct `NS_*` names in the pile's `lib/` at `0918c35bc` (measured, `grep -ohE`), of
which 24 are per-role PostgreSQL connection settings (`NS_*_PG`); 117 and 24 at `79a96ca3a` (measured, `git grep -ohE`,
2026-12-14).

## 8. Decisions for the maintainer

**Decided 2026-12-07 (maintainer; execution log row "Rulings: cut-plan decisions…"):** M-1 by X-2 on the pile
before the cut (one port interface, adapter chosen once at startup; no mode checks in shared handlers); M-2, M-3,
M-4, M-6, M-9 as recommended; M-5 after a schema reduction (lane SCHEMA-REDUCE); M-7 widened to every test and path
for retired or unjustified behaviour. **M-8 decided 2026-12-08:** the MongoDB backend is dropped (a future single-site
MongoDB data change brings a plain changelog collection in its own prep PR). **Done on the pile at `79a96ca3a`:** M-1
(X-2), M-5 (one-schema baseline), M-8 (`1792a53ca`). The rest apply while cutting. The texts below are the questions
as asked.

One topic each. All single- versus multitenant effects are stated; "measured" and "read-derived" as above.

- **M-1 Guarded multitenant branches in shared handlers: in PR-MT, not dormant in earlier PRs.** Mechanism: about 33
  hunk groups in about 25 v1, v3 and storage files run only when `ctx.storagePorts` is set or `singleSite()` is false
  (inventory rows; e.g. `lib/api/treatments/index.js`, `lib/storage/write-intent.js` +343). Trade-off: stripping them
  from PR-D/E/F is cut work (less after X-2) and gives reviewers pure single-site PRs; landing them dormant is faster to
  cut but puts multitenant code into PRs titled single-site, with no test that runs it there. Operators: nothing either
  way. Recommend: in PR-MT, after X-2.
- **M-2 OIDC as an identity PR before PR-MT** (section 4). Mechanism measured: 19 modules, 1,740 lines, two lazy edges
  to the multitenant half. Trade-off: one more PR and a `runtime.multi` split, against reviewing authentication inside
  the largest PR. Single-site operators can use `ENABLE=oidc` from that release; nothing changes without it.
  Recommend: PR-F.
- **M-3 Single-site behaviour changes ship in their themed PR and are named in its body.** Mechanism: section 6; the
  largest is the clinical contract (C4(4), ratified as one rule set in both modes). Trade-off: a client that today sends
  numeric text or a container in a scalar field gets a converted value or a refusal; an env switch to keep the old
  behaviour would be a new parameter with its own tests. Operators notice item 1 only through a client that sends such
  shapes; the client corpus does so once (profile `mills`, NightscoutKit writes it and does not read it back,
  PARITY-EXIT). Recommend: ship, named in PR-D's body; no switch.
- **M-4 Seams before PR-MT (PR-E).** Mechanism: `singleSite()`, the AsyncLocalStorage date allocator, injected copy and
  clock options, domain-scoped route mounting. Trade-off: reviewed without their consumer (PR-MT) versus mixed into it.
  Operators: nothing (Gate 1). Recommend: PR-E, each seam's body naming the PR-MT consumer.
- **M-5 Squash the schema at the cut.** Mechanism: two released baselines with the same 14 catalogues and create-then-drop
  pairs (D-4). C3(7) says changes are in place until the first production tenant, then forward-only on a baseline
  squashed once. Trade-off: squashing now gives upstream one baseline, named for the release, and invalidates no
  operator (none exists) but needs fixtures rebuilt once (C3(8)) and is part of the one requalification; not squashing
  ships round names and dead history. Recommend: squash in PR-MT; the requalification covers it.
- **M-6 Harness tools stay out of core, and the six tests that name them move or drop the reference.** Mechanism:
  `tests/{tenant-operations,tenant-deployment-operations,cohort-tools.integration,api.id-batch-replies,
  settings-function-privileges,tenant-lifecycle}.test.js` read `tools/{lab,audits,trusted-worker}` paths. Trade-off:
  moving the tools to deploy or the alignment harness keeps core lean; keeping them in core keeps those tests as they
  are. Operators: nothing. Recommend: move to deploy with the tests' tool-dependent cases; equivalence lists them.
- **M-7 Do not carry the retired-names test or by-name refusals of names that never shipped.** Mechanism: D-1, D-2.
  Trade-off: a reintroduced pile name would no longer be caught in core (the harness keeps its own list); upstream
  readers do not meet names they never saw. Operators: a configuration with `intakeProfile` or `poolProfile` gets the
  general unknown-setting refusal if the configuration is closed, otherwise is ignored (read-derived, to check while
  cutting). Recommend: delete.
- **M-8 Remove the MongoDB `migrate` backend (D-9)** unless a single-site use is named. Mechanism: no shipped catalogue,
  added for an operator slice in November. Trade-off: 238 lines and a dependency path less, against a ready tool for a
  future single-site schema change. Single-site operators: nothing today. Recommend: remove; `umzug` stays for
  PostgreSQL.
- **M-9 The `multitenant-postgres` CI job in the required `tests-pass` set.** Mechanism: `.github/workflows/main.yml`
  +34, a 45-minute-cap job with Docker PostgreSQL, MongoDB and Vault. Trade-off: every PR, single-site ones included,
  waits for it, against multitenant regressions found only later. Operators: nothing. Recommend: required, added in
  PR-MT.

## 9. First PR cut locally: PR-B (measured)

- Branch `claude/cut-pr1-loader-20261205` @ `24d374c7e` on `official/dev` `79144cbd0`, worktree
  `worktrees/cgm-remote-monitor/cut-pr1-loader-20261205`: the pile's `lib/data/dataloader.js` and
  `tests/dataloader.test.js`; 2 files, +205/-158. Not pushed.
- Affected tests, own MongoDB 8.0.34 (`db.version()`), cores 4-7, 13 files (`dataloader`, `data.*`, `views-equality`,
  `loopnotifications`, `cache-objectid-compat`, `debug-logging`, `bootevent-debounce`, `headless-test-server`,
  `pebble-shared-state`, `soft-deleted.jl1`, `api3.cache-derived-fields`): **252 passing, 0 failing**.
- Red control: `tests/dataloader.test.js` against `official/dev`'s `dataloader.js`: 7 passing, **1 failing** ("keeps the
  same Profile Switch in both callback orders inside the recent window", BF-247); restored, green. BF-246 is a cost
  change with no failing test.
- Gate 1 `--single-site` against `official/dev`: **114 requests, 114 identical** (corpus `284c4f3100`).
- `tools/review/prcheck/prcheck.sh`: already contains `official/dev` `79144cbd0`; would push 1 commit; OK.
- *2026-12-14:* `git diff 24d374c7e 79a96ca3a -- lib/data/dataloader.js tests/dataloader.test.js` is empty (measured), so
  the cut still matches the candidate. The fit-curve commit `79a96ca3a` (three files, section 3.1) is to be added to
  this branch, with its property test as the check.

Draft PR body (DRAFT, not sent):

> **Data loader: linear merge of old and new records (BF-246); parallel treatment reads applied in a fixed order (BF-247)**
>
> `mergeProcessSort` kept an old record unless a new one had its `_id`, by walking the growing merged list for every
> old record, so each load cost grew with the square of the records held; it runs seven times per treatment load. It
> now builds a set of ids once when every `_id` is a string, and keeps the previous walk otherwise.
>
> The treatment window, the latest Profile Switch and the six latest-single reads already run in parallel; their
> results are now applied in a fixed order after all complete, so the working set no longer depends on which read
> finished first.
>
> What a site notices: nothing in responses (single-site differential against `dev`: 114 of 114 corpus requests
> identical). Tests: `tests/dataloader.test.js`; the order test fails on `dev`.

## 10. Lane plan for the cut

| phase | lane | model | input | output | check |
|---|---|---|---|---|---|
| 0 | X-1 STATELESS-API-PORTS, X-2 STORAGE-SEAM | A Opus, B Fable, C Sonnet | brief as amended | pile head | **done** (merged 2026-12-06 and 2026-12-07) |
| 0 | X-3 module moves | — | — | — | **folded into S0** (not done on the pile) |
| 0 | requalification of the refactored pile | coordinator, kind and paid | X-1, X-2, schema reduction | — | **done** by REQUAL-CUT (kind PASS; paid 3k relaunch 2026-12-10); the exit (C7(11)) then holds the candidate `79a96ca3a` |
| 1 | **S0 single-site projection**: `official/dev` plus every section 3.1 piece, multitenant adapter stripped, X-3 moves | Fable for `write-intent.js` and the socket handlers, Opus for the rest | candidate `79a96ca3a` | branch `claude/cut-s0-projection-20261214` (local brief, held until E1–E6 hold) | full suite on MongoDB, Gate 1 `--single-site`, and the section 2 trace: the projection loads the same modules as the pile less the multitenant hooks |
| 2 | slicing PR-A, PR-G, PR-H, PR-C | Sonnet (mechanical) | projection | four branches | affected tests, Gate 1, prcheck |
| 2 | slicing PR-D, PR-E | Opus | projection | two branches | as above |
| 2 | PR-B | done, plus the fit-curve commit | — | `24d374c7e` | done; property test for the addition |
| 3 | PR-F identity | Opus to cut, Fable review of the session and token code | projection | branch | OIDC tests, `tests/native/oidc-matrix` single-site arm, Gate 1 |
| 4 | PR-MT | Fable | pile − projection, plus section 7.2 local refactors and section 7.3 deletions | branch | full suite (both backends), prcheck |
| 5 | equivalence | Sonnet | series head vs refactored pile | list of every difference with its reason (section 7.3 ids, M-5) | then one requalification (kind shake-out, 3k confirm); the pile's evidence carries over |

Phase 1 is the step that makes the rest mechanical: once the projection exists, each pre-multitenant PR is a slice of
it, PR-MT is the difference between the pile and the projection, and equivalence is close to true by construction.

## 11. Limits

- The single-site run set is measured for boot and a 16-request burst, not for every route; the corpus run (Gate 1) covers
  114 requests. Alarm, plugin and report paths were not exercised by my trace.
- The modified-file and test inventories are read-derived; `websocket.js` → `socket-write-handlers.js` was not diffed
  line by line.
- Sizes for PR-D, PR-E and PR-F are estimates from the inventory rows, not cut.
