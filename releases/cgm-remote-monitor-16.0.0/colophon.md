# How cgm-remote-monitor 16.0.0 was made and evaluated

*Contributor-facing colophon, 2026-12-18. The candidate is `official/dev` `8921ebaa2`, the merge of the multitenant
series' last PR #8994; no 16.0.0 tag exists, and nothing below is `released`. Figures are quoted with the tree they were
measured on; a figure of an earlier tree is not a figure of `8921ebaa2`. State of record: [contents](contents.md),
[path to the tag](path-to-tag.md), [decisions](decisions.md), [release notes](release-notes.md) (draft) and the
[integration record](../../docs/30-design/remedial/rc-16.0.0-integration-record.md).*

## At a glance

| what | figure |
|---|---|
| Published release | v15.0.9 (`c6a0d8ed`) |
| Candidate | `official/dev` `8921ebaa2` (2026-12-18), tree `252f01a32`, equal to the tree of the tested #8994 head `bfbe811da` |
| Since v15.0.9 (reproduced, `c6a0d8ed..8921ebaa2`) | 1,657 commits (979 non-merge, 125 first-parent); 2,192 files, +346,121/−22,622 (`git rev-list --count`, `--no-merges`, `--first-parent`; `git diff --shortstat`) |
| Of which the multitenant series (reproduced, `87128c87e..8921ebaa2`) | 1,199 files, +157,259/−1,870 |
| Single-tenant candidate before the series | `7c1ba8c08` (2026-12-16): 1,420 commits, 1,126 files, +186,199/−21,113 since v15.0.9 ([contents](contents.md)) |
| Still open before the tag | items 1–12 of [path to the tag](path-to-tag.md#critical-path-required-before-the-tag); items 1, 4 and 5 run again on `8921ebaa2` |

## How the release was made

**The release train.** Fixes and modernization reached `dev` as reviewed PRs. Each candidate was a `dev` commit
the maintainer named after a full suite on it: the November 24 candidate `79144cbd0`, then `168837929`, `04b9e2cf4`,
`897934347`, `285e944a8` and `7c1ba8c08` on 2026-12-16 ([decisions](decisions.md)). A feature freeze is in force:
only fixes for regressions, safety or the release checks enter, and the maintainer admitted the display settings
(#8986) during it. Thirteen first-parent merges followed `7c1ba8c08` before the series (listed in
[contents](contents.md)); which of them the freeze admits was a maintainer decision.

<!-- chart: train-tests -->

The 187 more passing tests in R29 than in R28 came with #8986 and #8987
([R29](../../docs/30-design/remedial/rc-16.0.0-integration-record.md)). `npm run lint` reported 0 errors and 20
warnings on each of R25 to R29. These are `npm test` counts; the maintainers' plan counts the seven CI tiers, a
different selection ([path to the tag](path-to-tag.md#reconciliation-with-the-plan-2026-12-16)).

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
   cost, and multitenant roles ship as alpha/beta.

<!-- chart: series-share -->

Most of PR-MT is tests (90,212 added lines) and new modules under `lib/`: of its 1,039 files, 983 are added and 56
modified (`git diff --name-status 17738c545 8921ebaa2`), with 415 deleted lines in all. The four single-site slices
together make 215 file changes. Sizes are measured at the merge commits.

## The evidence ladder

Each rung answers a different question; passing one does not substitute for another. "Tree" names what was
measured.

| rung | tree | result | label |
|---|---|---|---|
| Unit and integration suite, single-tenant candidate | `7c1ba8c08` | `npm test` 7,013 passing, 2 pending, 0 failing; lint 0 errors ([R29](../../docs/30-design/remedial/rc-16.0.0-integration-record.md)) | reproduced |
| Full suite on the series | #8994 head `fca0d0f1a` | `test:all` exit 0: unit 4,552, dom 417, dependency 391, core 349, harness 131, integration 4,127 passing / 1,114 pending, stress 18; write boundary exit 0 (execution log, 2026-12-18) | reproduced |
| Full suite after the first roll-forward | PR-MT `90ec9056b` | `test:all` exit 0 (unit 4,652, integration 4,132 / 1,122 pending); `test:multitenant` 1,145 passing, 4 pending, 0 failing on PostgreSQL 16.15, MongoDB 8.0.40 | reproduced |
| Affected tests after the second roll-forward | the five heads merged (`3d145834e` … `bfbe811da`) | authorization, delay and websocket tests 0 failing on every slice (A 554 … PR-MT 618 passing); storage tests E 768, F 768, PR-MT 859; prcheck OK on all five | reproduced |
| Gate 1: single-site HTTP differential | `420f91b11` vs `7c1ba8c08`; `fca0d0f1a` vs `85ae1bf4d` | 111 of 114 responses identical in each; the 3 differences are profile `mills` returned as a number where `dev` returned a string. A NightscoutKit profile round trip recovered the same profile on both builds | reproduced |
| Client corpus: who sends the shapes PR-D refuses | corpus at `9e9b7145a1`, rule at `8921ebaa2` | see [below](#backwards-compatibility-for-a-single-site) | read-derived |
| Image and database rehearsal | `7c1ba8c08` | image starts, reports 16.0.0, refuses unauthenticated reads under `denied`; upgrade 5.0.32 → 8.0.29 and backup restores pass; partial ([R30](../../docs/30-design/remedial/rc-16.0.0-integration-record.md)) | reproduced |
| Capacity, multitenant only | see [capacity](#capacity-runs-signals-for-multitenant) | C5(1) verdicts on kind, prepaid 200 and paid 3k; the 24 h soak has no verdict | reproduced |

None of these rungs ran on `8921ebaa2` itself except by tree equality with `bfbe811da`, which had affected tests only.
Path-to-tag item 1 (full suite on the candidate) is the rung that closes this.

### Capacity runs: signals for multitenant

Capacity runs exercise the multitenant roles on PostgreSQL; a single site does not run them. The pass bar is
[C5(1)](../../docs/30-design/tenancy/contracts.md); every other number is a signal, not a gate.

| run | tree | C5(1) | figures (signals unless a gate) |
|---|---|---|---|
| kind, 20 tenants | #8994 head `fca0d0f1a` | PASS, first scored run | accepted = stored 1,017; probes 556, 0 late; 0 restarts |
| kind, stock image serving every role | `3f66c984d` | PASS, first scored run | accepted = stored 1,017; like for like with `fca0d0f1a` |
| prepaid 200 | `5a57584e4` (folded stack + BF-262, migration 0009) | PASS (second attempt; the first stopped with realtime out of heap at its authored request) | accepted = stored 3,077; catch-up 20/20 |
| paid 3k confirm | `5a57584e4` | PASS | accepted = stored 79,123; probes 609, 0 late; catch-up 299/299; peak connections 298 of 1,072 |
| paid 3k, 24 h soak | `420f91b11` | UNMEASURED: the campaign controller ran out of memory after the drain | 3,939,039 load iterations, 0 dropped; per-pod alarm-path p99 rose 1.5 → 4.45 s over 24 h; diagnosed as data-state read growth, no defect identified; `secret_audit` growth fixed on a branch, not pushed |

Source: execution-log rows of 2026-12-17 and 2026-12-18.

## Backwards compatibility for a single site

What a single site notices is listed in the [cut plan, section 6](../../docs/30-design/tenancy/cut-plan.md) and in
plain language in the [release notes](release-notes.md) ("Some uploads are now refused or stored differently"). By
surface:

| surface | change (PR) | measured by |
|---|---|---|
| API v1, v3 and socket writes | one clinical field rule: arrays or objects in a declared scalar field refused; numeric text stored as a number; empty, `false` and `null` dropped from number fields; `created_at`, `dateString`, `sysTime` must carry an explicit offset and are stored as UTC; an entry's `dateString` and `date` must agree within 1 s (D) | Gate 1 (3 `mills` differences); write-contract tests in D (1,226 added test lines) |
| API v1 treatments | `created_at` defaulted only when the key is absent (D) | D's tests |
| API v1 batch replies | a partly refused upload still answers 200, with a `Warning` header and `refused` per record | release notes |
| Storage | boot sets one storage port with the MongoDB adapter; no response change (E) | Gate 1 at the series head, same 3 differences as its base |
| Sign-in | optional OIDC, inert unless `ENABLE=oidc` (F) | F's tests; boot measured in cut plan section 2 |
| CLI and dependencies | new multitenant commands in help; `pg`, `openid-client` and others installed everywhere (MT) | release notes |
| Kept, not changed | a v3 search with no sort keeps the existing order on a single site | `tests/api3-default-sort.test.js` |

**Corpus coverage of PR-D's refusals (read-derived, computed 2026-12-18).** The
[client corpus](../../conformance/client-corpus/README.md) (18 clients, 96 use records, 22 of them writes from 10
clients) records which fields each client writes as objects or arrays: 26 client–field pairs over 18 distinct fields
(device status `openaps`, `pump`, `uploader`, `loop`, `override`, `radioAdapter`; profile `store`, `basal`,
`carbratio`, `sens`, `target_high`, `target_low`, `loopSettings`, `overridePresets`; treatments `icfg`, `bolus`,
`raw_duration`, `raw_rate`), plus AAPS's settings document. Computing the declared scalar set the way
`lib/server/clinical-fields.js` does at `8921ebaa2` (from both `swagger.json` files plus its own lists), **0 of the 18
fields is declared scalar**, so none of these writes meets the array-or-object refusal. One corpus write sends numeric
text in a number field (a profile `mills`); it is stored as a number, which is the Gate 1 difference. The corpus types
time fields as ISO text and records an explicit offset for 1 of 19 time-field uses, so the offset rule is **not
covered by the corpus**; the maintainer's basis for it is in [decisions](decisions.md). The corpus reads source;
it does not run clients, and it does not cover home-made scripts or older app versions.

**Re-run on `8921ebaa2` (measured 2026-12-18, synthetic data, single site).** Gate 1 answered 3 of 114 requests
differently (profile `mills` as a number), identically against v15.0.9 and against pre-merge `dev` `87128c87e`. In the
write matrix (4,916 cells per tree) the series moved 2 cells against `87128c87e` (the `{"$oid"}` refusal on API v1
entries and treatments); against v15.0.9, 2,805 of 4,910 cells differ, by class shown below. A 41-request lab of
field and time formats found no regression; one remaining issue (a misleading `Warning` header on refused API v1
treatments) was reproduced. Details and limits: [differential-8921ebaa2.md](differential-8921ebaa2.md); client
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
| Multitenant roles (`nightscout multitenant <role>`) | in 16.0.0 as **alpha/beta**: not yet recommended for sites relied on for alarms | [decisions](decisions.md), [release notes](release-notes.md) |
| PostgreSQL schema | baseline `0001`–`0008`; every later change is a **forward-only** migration, numbered next, nothing changed in place ([C3(7)](../../docs/30-design/tenancy/contracts.md)). `8921ebaa2` carries `0009` (BF-262) and `0010` (the migration role reads tenant activity, `b1c992999`) (`git ls-tree`); going back means restoring a backup | contracts, release notes |
| MongoDB single sites | upgrade 5.0.32 → 8.0.29 rehearsed on `7c1ba8c08` with backup restores; Compose moves 5.0.32 to 6.0.27; application rollback to v15.0.9 on upgraded data not yet rehearsed | [R30](../../docs/30-design/remedial/rc-16.0.0-integration-record.md), path to the tag |
| BF-263: failed sign-in delay on the multitenant API | open; after the release (operators limit attempts at the proxy meanwhile) | release notes, register |
| BF-30: the transport-peer sign-in wait (#9010) | interim, kept for 16.0.0; to be removed once deployments declare their trust boundary (a `TRUST_PROXY` mode set by the templates) and limit attempts at the ingress; #9013's shared quota is removed on PR #9016 (open) | [register](../../docs/30-design/remedial/nightscout-backfix-register.md) |
| API v3 | current; what 16.0.0 serves ([reference](../../site/pages/api-cgm-remote-monitor-v3.html)) | `specs/openapi/upstream/` |
| API v4 | *proposed*: discovery, controller registration, commands, statistics ([reference](../../site/pages/api-nightscout-v4-proposed.html)); not in 16.0.0 (no `api/v4` route under `lib/` at `8921ebaa2`) | v4 surface note |
| Controller registration (#8857) | draft, head `5f6c1275`, last updated 2026-11-01 (`gh pr view`, 2026-12-18); not in 16.0.0 | contents |
| From alpha/beta to recommended | *no criteria decided*; the open boundaries (workload envelope, identity, provisioning and secrets, lifecycle and recovery, connectors and clients, shared faults, release admission) are in the [production critical path](../../docs/30-design/tenancy/production-critical-path.md) | production critical path |
| A 24 h soak verdict | needs the campaign controller's post-drain budget or processing to scale with load | execution log, 2026-12-18 |
| Next release | features outside the freeze (multi-insulin #8261, chart and report work) and the items in [path to the tag](path-to-tag.md#next-release-or-out-of-scope) | path to the tag |

The [next-gen platform plan](../../docs/30-design/platform/next-gen-platform-plan.md) maps the four tracks (storage,
identity, registration, tenancy) these rows belong to.

## What is still open on the path to the tag

<!-- chart: release-gates -->

<!-- chart: release-gates-2026-11-02 -->

## Interpretation limits

- A figure applies to the tree it names. `8921ebaa2` equals `bfbe811da` by tree; the full suite, image and database
  rehearsal have not yet run on it.
- The write matrix and Gate 1 measure synthetic requests and storage outcomes; they do not prove a deployed client
  version behaves as its source suggests.
- Corpus and client-catalogue counts are source reads, not adoption or production-traffic counts.
- Capacity runs cover multitenant roles on PostgreSQL only. A C5(1) PASS applies to its configuration, workload and
  tree; other figures in those rows are signals.
- A measured difference is not automatically a regression: the compatibility report labels intended behaviour, fixes
  and defects separately.
