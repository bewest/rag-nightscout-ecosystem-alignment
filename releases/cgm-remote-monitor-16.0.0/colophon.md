# How cgm-remote-monitor 16.0.0 was made and evaluated

*Contributor-facing colophon, 2026-12-31. The candidate is `official/dev` `bcf2f7299`, the merge of #9048;
it is not frozen, no 16.0.0 tag exists, and nothing below is `released`. Figures are quoted with the tree they were
measured on; a figure of an earlier tree is not a figure of `bcf2f7299`. State of record: [contents](contents.md),
[path to the tag](path-to-tag.md), [decisions](decisions.md), [release notes](release-notes.md) (draft) and the
[integration record](../../docs/30-design/remedial/rc-16.0.0-integration-record.md).*

## At a glance

| what | figure |
|---|---|
| Published release | v15.0.9 (`c6a0d8ed`) |
| Candidate | `official/dev` `bcf2f7299` (2027-01-01 00:46Z), tree `a4c6416d0`, equal to the tree of the #9048 head `64889adf3` |
| Since v15.0.9 (reproduced, `c6a0d8ed..bcf2f7299`) | 1,787 commits (1,067 non-merge, 140 first-parent); 2,228 files, +353,913/−23,155 (`git rev-list --count`, `--no-merges`, `--first-parent`; `git diff --shortstat`) |
| Of which the multitenant series (reproduced, `87128c87e..8921ebaa2`) | 1,199 files, +157,259/−1,870 |
| After the series (reproduced, `8921ebaa2..bcf2f7299`) | 130 commits (88 non-merge, 15 first-parent); 254 files, +9,621/−2,362 |
| Single-tenant candidate before the series | `7c1ba8c08` (2026-12-16): 1,420 commits, 1,126 files, +186,199/−21,113 since v15.0.9 ([contents](contents.md)) |
| Still open before the tag | [path to the tag](path-to-tag.md#critical-path-required-before-the-tag); the full suite, image and database checks run again on the frozen tree, and extended CI too if that is not `bcf2f7299` |

## How the release was made

**The release train.** Fixes and modernization reached `dev` as PRs. Each candidate was a `dev` commit
the maintainer named after a full suite on it: the November 24 candidate `79144cbd0`, then `168837929`, `04b9e2cf4`,
`897934347`, `285e944a8` and `7c1ba8c08` on 2026-12-16 ([decisions](decisions.md)). A feature freeze is in force:
only fixes for regressions, safety or the release checks enter, and the maintainer admitted the display settings
(#8986) during it. Eighteen first-parent merges followed `7c1ba8c08` before the series
(`git rev-list --count --first-parent 7c1ba8c08..87128c87e`; [contents](contents.md)), and fifteen followed the series.

<!-- chart: train-tests -->

The chart stops at the last single-tenant candidate; later runs are in [the evidence ladder](#the-evidence-ladder). The
187 more passing tests in R29 than in R28 came with #8986 and #8987. `npm run lint` reported 0 errors and 20 warnings on
each of R25 to R29. These are `npm test` counts; the maintainers' plan counts the seven CI tiers, a different selection
([path to the tag](path-to-tag.md#reconciliation-with-the-plan-2026-12-16)).

**The multitenant cut.** Multitenant Nightscout was built on one integration branch, the pile (#8898), and frozen when
the design phase closed ([C7(11)](../../docs/30-design/tenancy/contracts.md)). It reached `dev` by the method in
[C7(12)](../../docs/30-design/tenancy/contracts.md) and the [cut plan](../../docs/30-design/tenancy/cut-plan.md):

1. **Pile, then single-site slices, then one multitenant PR.** The pieces a single site runs were projected onto `dev`
   and cut as a stacked series: PR-A (socket write handlers and settings parsing out of `websocket.js` and `env.js`),
   PR-D (one clinical write contract on API v1, v3 and the socket), PR-E (the storage port seam), PR-F (optional
   single-site OIDC sign-in). PR-MT carries what only multitenant roles run. PR-B, PR-C and PR-H left the series
   because their pieces reached `dev` through the release train; PR-G (test tiers, #8990) merged earlier with it.
2. **Equivalence check.** Before the series was relied on, the series head was compared with the pile:
   `git diff 377d40ad9 420f91b11`, 91 paths (+364/−1,436), 0 unexplained; every difference is a listed deletion, move
   or text change, and none changes measured behaviour (execution log, 2026-12-17; record
   `HANDOFF-EQUIVALENCE-20261217.md`, local).
3. **Rolled forward by merges.** When `dev` moved, `dev` was merged into each slice (no rebase, no force), twice on
   2026-12-18 (onto `bb5a1eea8`, then `87128c87e`), with each conflict resolved to keep `dev`'s behaviour and the
   affected tests re-run on every slice.
4. **Merged as one GitHub stack.** #8989, #8991, #8992, #8993 and #8994 merged 19:02:37Z to 19:02:41Z as one
   first-parent chain on `dev`, by the maintainer, on a risk and benefit judgement recorded in
   [decisions](decisions.md): the single-site benefits (one write rule, the storage seam, optional OIDC) outweigh the
   cost, and multitenant roles ship as beta.

<!-- chart: series-share -->

Most of PR-MT is tests (90,212 added lines) and new modules under `lib/`: of its 1,039 files, 983 are added and 56
modified (`git diff --name-status 17738c545 8921ebaa2`), with 415 deleted lines in all. The four single-site slices
together make 215 file changes. Sizes are measured at the merge commits.

**After the series.** Fifteen merges took `dev` from `8921ebaa2` to `bcf2f7299` (`git log --first-parent`; the
descriptions are read from [contents](contents.md) and the PRs):

| PR | what |
|---|---|
| #9016 | one process per site: the shared sign-in quota and shared alarm snoozes removed; `TRUST_PROXY=private` and `TRUST_PROXY_CLIENT_HEADER` added |
| #9018, #9020 | multitenant audit rows no longer written per token exchange or connector poll; two test-environment flakes |
| #9021, #9022, #9017 | API v1: the right reading named when a batch moves one, `WRITE_RESEND` applied within a batch, treatment and activity times in localized digits (BF-275) |
| #9023, #9024 | reports: days of 1,000 or more treatments, combo bolus totals |
| #9019, #9025 | OIDC and multitenant documented as beta; bridge-site jitter (BF-282) and nightscout-connect 0.1.1 |
| #9026 | optional `JWT_SIGNING_KEY_FILE`, so browser sessions survive an image swap; refused renewals recovered |
| #9027 (87 files, +4,994/−281) | security closure: stored records with unexpected fields no longer stop the server, writes to read-only records refused, pattern searches and admin notices bounded, profile times stored in sync (BF-300), multitenant admin hardening (migration `0011`) |
| #9044 (101 files, +2,471/−436) | closeout, joining #9031, #9036, #9037, #9043 and the fix branches: decimal commas in typed numbers (BF-303, BF-308, BF-315, BF-353), the low alarm at 39 (BF-298), Loop commands sent once (BF-311, BF-312), slow Pushover answers (BF-319), `null` clears a number in an update (BF-309), whole protein, fat and duration for AndroidAPS (BF-366), Compose guidance for data begun on MongoDB 4.4 (BF-320), dependency updates |
| #9047, #9048 (7 files, +54/−17 together) | `ws` 8.23.4, which two public advisories call for (BF-367), and `node-forge` 1.5.0; the dashboard no longer 1 px taller than the window; two changelog entries; a steadier test of a queued alarm |

#9027, #9044, #9047 and #9048 have no GitHub review (`gh pr view --json reviews`, 2027-01-01). The first two had independent reviews
recorded in [path to the tag](path-to-tag.md). The staging PR #8824 is approved, on the older head `31b41e897`.

## The evidence ladder

Each rung answers a different question; passing one does not substitute for another. For a general introduction, see
[How we test Nightscout](../../docs/00-overview/HOW-WE-TEST-NIGHTSCOUT.md). "Tree" names what was
measured.

| rung | tree | result | label |
|---|---|---|---|
| Unit and integration suite, single-tenant candidate | `7c1ba8c08` | `npm test` 7,013 passing, 2 pending, 0 failing; lint 0 errors ([R29](../../docs/30-design/remedial/rc-16.0.0-integration-record.md)) | reproduced |
| Full suites on the series | #8994 head `fca0d0f1a`; PR-MT `90ec9056b` after the first roll-forward | `test:all` exit 0 on both (integration 4,127 passing / 1,114 pending, then 4,132 / 1,122); `test:multitenant` on `90ec9056b` 1,145 passing, 4 pending, 0 failing | reproduced |
| Full suite, security closure | #9027 head `8f05f3232` | `npm test` 9,963 passing, 1,138 pending, 0 failing | read-derived |
| Full suite, closeout | #9044 at `9c5dc2630` | `npm test` 10,063 passing, 1,138 pending, 0 failing, in four parts (the PR gives the run on its parent `549fca3f3`, which differs only in `CHANGELOG.md`) | read-derived |
| Tiers after the last behaviour change | #9044 at `54db3a821` | unit 4,773, dom 473, core 365, harness 131, Chromium browser 789, and 95 on the changed pages in each of Firefox and WebKit, 0 failing; no integration count is recorded. Under `lib/`, `bcf2f7299` differs from it by one line of `lib/plugins/openaps.js` | read-derived |
| Multitenant suite | #9044 at `10f098a62` and `9c5dc2630` | `test:multitenant` 1,155 passing, 4 pending, 0 failing on the first; seven tenant suites, 220 passing, on the second | read-derived |
| CI on the candidate's tree | #9048 head `64889adf3` | 18 checks passed, 3 publishing jobs skipped, 0 failing, including the multitenant opt-in corpus and three browser engines (`gh pr checks 9048`); an earlier head failed one test whose 30 ms limit was too short, since raised | read-derived |
| CI on the merge itself | `bcf2f7299` | push run [53064377859](https://github.com/nightscout/cgm-remote-monitor/actions/runs/53064377859) and the pull-request run of #8824 passed, 0 failing; images published for amd64 and arm64 | read-derived |
| Extended CI | `bcf2f7299` | 45 jobs passed, 3 publishing jobs skipped, 0 failing (run [53082894987](https://github.com/nightscout/cgm-remote-monitor/actions/runs/53082894987), 2027-01-01): six Node versions on MongoDB 5.0 and 8.0, three browser engines on each, Windows, npm 12, both image architectures and the multitenant opt-in corpus | read-derived |
| Gate 1: single-site HTTP differential of the series | `420f91b11` vs `7c1ba8c08`; `fca0d0f1a` vs `85ae1bf4d` | 111 of 114 responses identical in each; the 3 differences are profile `mills` returned as a number where `dev` returned a string | reproduced |
| Compatibility re-run after #9027 | `31137ec29` vs `813db2c64` | 19 of 135 replayed requests and 28 of 4,916 matrix cells differ, all explained ([R31](../../docs/30-design/remedial/rc-16.0.0-integration-record.md#r31---compatibility-re-run-on-31137ec29-2026-12-26)); not repeated after #9044 | read-derived |
| Client corpus: who sends the shapes PR-D refuses | corpus at `9e9b7145a1`, rule at `bcf2f7299` | see [below](#backwards-compatibility-for-a-single-site) | read-derived |
| Upgrade and rollback of one database | `31137ec29` and v15.0.9, from source | 15.0.9 → 16 → 15.0.9 → 16: every step started and records stayed readable; some AndroidAPS uploads sent again after a rollback are stored twice ([upgrade and rollback](upgrade-and-rollback.md)) | read-derived |
| Image, install and report rehearsal | `168b3842b`, a local join before #9044 (amd64) | image build, empty install, restart and the Compose step from 5.0 to 6.0 passed; data begun on 4.4 did not start (BF-320, since fixed by guidance). Reports against v15.0.9: 3,071 figures per pair of sites, no regression ([path to the tag](path-to-tag.md), items 3j and 9) | read-derived |
| Capacity, multitenant only | see [capacity](#capacity-runs-signals-for-multitenant) | C5(1) verdicts on kind, prepaid 200 and paid 3k; the 24 h soak has no verdict | reproduced |

Only CI, including extended CI, covers the exact tree of `bcf2f7299`. The local full suite, image, database, report and
compatibility rungs ran on earlier trees; the path to the tag repeats all but the compatibility labs on the frozen one.

### Capacity runs: signals for multitenant

Capacity runs exercise the multitenant roles on PostgreSQL; a single site does not run them. The pass bar is
[C5(1)](../../docs/30-design/tenancy/contracts.md); every other number is a signal, not a gate.

| run | tree | C5(1) | figures (signals unless a gate) |
|---|---|---|---|
| kind, 20 tenants | #8994 head `fca0d0f1a` | PASS, first scored run | accepted = stored 1,017; probes 556, 0 late; 0 restarts |
| kind, stock image serving every role | `3f66c984d` | PASS, first scored run | accepted = stored 1,017; like for like with `fca0d0f1a` |
| prepaid 200 | `5a57584e4` (folded stack + BF-262, migration 0009) | PASS (second attempt; the first stopped with realtime out of heap at its authored request) | accepted = stored 3,077; catch-up 20/20 |
| paid 3k confirm | `5a57584e4` | PASS | accepted = stored 79,123; probes 609, 0 late; catch-up 299/299; peak connections 298 of 1,072 |
| paid 3k, 24 h soak | `420f91b11` | UNMEASURED: the campaign controller ran out of memory after the drain | 3,939,039 load iterations, 0 dropped; per-pod alarm-path p99 rose 1.5 → 4.45 s over 24 h; diagnosed as data-state read growth, no defect identified; `secret_audit` growth since fixed by #9018, not re-measured in a soak |

Source: execution-log rows of 2026-12-17 and 2026-12-18.

## Backwards compatibility for a single site

What a single site notices is listed in the [cut plan, section 6](../../docs/30-design/tenancy/cut-plan.md) and in
plain language in the [release notes](release-notes.md) ("Some uploads are now refused or stored differently"). By
surface:

| surface | change (PR) | measured by |
|---|---|---|
| API v1, v3 and socket writes | one clinical field rule: arrays or objects in a declared scalar field refused; numeric text stored as a number; empty, `false` and `null` dropped from number fields; `created_at`, `dateString`, `sysTime` must carry an explicit offset and are stored as UTC; an entry's `dateString` and `date` must agree within 1 s (D; exactly 1 s accepted since #9044, BF-276) | Gate 1 (3 `mills` differences); write-contract tests in D (1,226 added test lines) |
| API v1 treatments | `created_at` defaulted only when the key is absent (D) | D's tests |
| API v3 `PATCH`, socket updates | `null` clears a number field, except `date`, `mills` and `utcOffset` (#9044, BF-309); a dotted key inside a single-value field refused (#9027) | the PRs' tests |
| Profile writes | each schedule entry's `time` and `timeAsSeconds` stored in sync; refused if neither gives a start (#9027) | R31 |
| Read-only records, pattern searches | writes to a read-only record refused on every path; more than three open wildcards refused, two searches at once (#9027) | R31 |
| API v1 batch replies | a partly refused upload still answers 200, with a `Warning` header and `refused` per record | release notes |
| Storage | boot sets one storage port with the MongoDB adapter; no response change (E) | Gate 1 at the series head, same 3 differences as its base |
| Sign-in | optional OIDC, inert unless `ENABLE=oidc` (F) | F's tests; boot measured in cut plan section 2 |
| CLI and dependencies | new multitenant commands in help; `pg`, `openid-client` and others installed everywhere (MT) | release notes |
| Kept, not changed | a v3 search with no sort keeps the existing order on a single site | `tests/api3-default-sort.test.js` |

**Corpus coverage of PR-D's refusals (read-derived; corpus at `9e9b7145a1`, rule at `bcf2f7299`).** The
[client corpus](../../conformance/client-corpus/README.md) (18 clients, 96 use records, 22 of them writes from 10
clients) records which fields each client writes as objects or arrays: 26 client–field pairs over 18 distinct fields
(device status `openaps`, `pump`, `uploader`, `loop`, `override`, `radioAdapter`; profile `store`, `basal`,
`carbratio`, `sens`, `target_high`, `target_low`, `loopSettings`, `overridePresets`; treatments `icfg`, `bolus`,
`raw_duration`, `raw_rate`), plus AAPS's settings document. Computing the declared scalar set the way
`lib/server/clinical-fields.js` does at `bcf2f7299` (from both `swagger.json` files plus its own lists), **0 of the 18
fields is declared scalar**, so none of these writes meets the array-or-object refusal. One corpus write sends numeric
text in a number field (a profile `mills`); it is stored as a number, which is the Gate 1 difference. The corpus types
time fields as ISO text and records an explicit offset for 1 of 19 time-field uses, so the offset rule is **not
covered by that corpus** (the replay in [client impact](client-impact-8921ebaa2.md) tests it on `8921ebaa2`); the maintainer's basis for it is in [decisions](decisions.md). The corpus reads source;
it does not run clients, and it does not cover home-made scripts or older app versions.

**Re-run of the series on `8921ebaa2` (measured 2026-12-18, synthetic data, single site).** Gate 1 answered 3 of 114 requests
differently (profile `mills` as a number), identically against v15.0.9 and against pre-merge `dev` `87128c87e`. In the
write matrix (4,916 cells per tree) the series moved 2 cells against `87128c87e` (the `{"$oid"}` refusal on API v1
entries and treatments); against v15.0.9, 2,805 of 4,910 cells differ, by class shown below. A 41-request lab of
field and time formats found no regression; a misleading `Warning` header on refused API v1
treatments was reproduced (BF-265, since fixed in #9044). Details and limits: [differential-8921ebaa2.md](differential-8921ebaa2.md); client
shapes: [client-impact-8921ebaa2.md](client-impact-8921ebaa2.md).

<!-- chart: rerun-classes -->

## The November write matrix (the November experiment)

*Measured 2026-11-01 on `v15.0.9` and development commit `497d08c9`, before the release train's later merges and
before the series. It is not a run of the current candidate. The
[write-compatibility report](../../site/pages/cgm-remote-monitor-16.0.0-write-compatibility.html) gives its trees,
runtime, repeats and test-data limits.* The merged-dev endpoint disabled the unique identifier index only so the
matrix could seed intentional duplicate-identifier states; default index startup and duplicate-key races are separate
evidence.

<!-- chart: matrix-runs -->

<!-- chart: origin-split -->

<!-- chart: changed-groups -->

<!-- chart: client-shapes -->

Each endpoint produced 4,916 cells in both runs. The repeats had no differences outside cache/wire;
81 v15.0.9 and 19 merged-dev observations varied only in those excluded fields. All 2,803 changed
cells were classified, with 0 unexplained and no `Defect`-verdict cells; 105 cells are tagged as
bug fixes. The largest group is identifier-format handling (1,886 cells).

The client catalogue contains 15 unique client implementations matched to 120 group-specific
request shapes (11 measured-tier and 109 read-tier matches). These source-based matches do not
represent client adoption, production traffic, or live application tests. The November
[compatibility assessment](../../docs/10-domain/nightscout-v16-ecosystem-deep-dive.md) remains the claim-by-claim
reading of that experiment.

## Forward compatibility: what this release commits to

Drawn from the records named in each row. Items marked *proposed* are not decided.

| item | state | record |
|---|---|---|
| Multitenant roles (`nightscout multitenant <role>`) | in 16.0.0 as **beta**, off by default: not yet recommended for sites relied on for alarms | [decisions](decisions.md), [release notes](release-notes.md) |
| PostgreSQL schema | baseline `0001`–`0008`; every later change is a **forward-only** migration, numbered next, nothing changed in place ([C3(7)](../../docs/30-design/tenancy/contracts.md)). `bcf2f7299` carries `0009` (BF-262), `0010` (the migration role reads tenant activity, `b1c992999`) and `0011` (definer search path, #9027) (`git ls-tree`); going back means restoring a backup | contracts, release notes |
| MongoDB single sites | upgrade 5.0.32 → 8.0.29 rehearsed on `7c1ba8c08` with backup restores; Compose moves 5.0.32 to 6.0.27; application rollback to v15.0.9 measured on `31137ec29` from source; Atlas, replica sets and a large real database not covered | [R30](../../docs/30-design/remedial/rc-16.0.0-integration-record.md), [upgrade and rollback](upgrade-and-rollback.md) |
| BF-263: failed sign-in delay on the multitenant API | open; after the release, with a fix on a local branch (operators limit attempts at the proxy meanwhile) | release notes, register |
| BF-30: the transport-peer sign-in wait (#9010) | interim, kept for 16.0.0; to be removed once deployments declare their trust boundary (a `TRUST_PROXY` mode set by the templates) and limit attempts at the ingress; #9013's shared quota was removed by #9016, which added `TRUST_PROXY=private` | [register](../../docs/30-design/remedial/nightscout-backfix-register.md) |
| API v3 | current; what 16.0.0 serves ([reference](../../site/pages/api-cgm-remote-monitor-v3.html)) | `specs/openapi/upstream/` |
| API v4 | *proposed*: discovery, controller registration, commands, statistics ([reference](../../site/pages/api-nightscout-v4-proposed.html)); not in 16.0.0 (no `api/v4` route under `lib/` at `bcf2f7299`) | v4 surface note |
| Controller registration (#8857) | draft, head `5f6c1275`, last updated 2026-11-01 (`gh pr view`, 2026-12-31); not in 16.0.0 | contents |
| From beta to recommended | *no criteria decided*; the open boundaries (workload envelope, identity, provisioning and secrets, lifecycle and recovery, connectors and clients, shared faults, release admission) are in the [production critical path](../../docs/30-design/tenancy/production-critical-path.md) | production critical path |
| A 24 h soak verdict | needs the campaign controller's post-drain budget or processing to scale with load | execution log, 2026-12-18 |
| Next release | features outside the freeze (multi-insulin #8261, chart and report work) and the items in [path to the tag](path-to-tag.md#next-release-or-out-of-scope) | path to the tag |

The [next-gen platform plan](../../docs/30-design/platform/next-gen-platform-plan.md) maps the four tracks (storage,
identity, registration, tenancy) these rows belong to.

## What is still open on the path to the tag

<!-- chart: release-gates -->

<!-- chart: release-gates-2026-11-02 -->

## Interpretation limits

- A figure applies to the tree it names. `bcf2f7299` equals `64889adf3` by tree, and both have CI, `bcf2f7299` also extended CI; the full
  local suite, image and database checks have not run on it.
- Not tested for this candidate: phone keyboards and Safari itself for the number fields, Loop commands, Pushover and
  APNs on real phones, and hosting platforms (path to the tag, items 6, 7 and 10).
- An active glucose alarm still ends as if recovered when readings stop (BF-299, also in 15.0.9); its fix #9032 is open
  and not in the candidate.
- The write matrix and Gate 1 measure synthetic requests and storage outcomes; they do not prove a deployed client
  version behaves as its source suggests.
- Corpus and client-catalogue counts are source reads, not adoption or production-traffic counts.
- Capacity runs cover multitenant roles on PostgreSQL only. A C5(1) PASS applies to its configuration, workload and
  tree; other figures in those rows are signals.
- A measured difference is not automatically a regression: the compatibility report labels intended behaviour, fixes
  and defects separately.
