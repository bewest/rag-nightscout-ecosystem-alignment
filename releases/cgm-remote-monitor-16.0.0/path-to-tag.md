# cgm-remote-monitor 16.0.0 — path to the tag

*Contributor-facing, 2026-12-16; candidate and items 1, 4, 5 updated 2026-12-18. Reconciles the maintainers' v16 release plan (the README of the
private Nightscout release project, edited 2026-12-16) with these records, at Andy Low's request.
The plan stays the working list; this page records what is done, what blocks the tag, what may
join if it is ready, and what waits. Advisory identifiers, reports and disclosure stay in the
private security advisories. The project board's item list is older than its README and is not
used here.*

Current state: [candidate](contents.md#candidate) · [release notes](release-notes.md) ·
[decisions](decisions.md) · [integration record](../../docs/30-design/remedial/rc-16.0.0-integration-record.md).

## Where the candidate stands

| | |
|---|---|
| Published release | v15.0.9 (`c6a0d8ed`); no 16.0.0 tag exists |
| Candidate | `official/dev` `8921ebaa2` (2026-12-18), the merge of the multitenant series' last PR #8994; its tree equals the tested #8994 head `bfbe811da`. Items 1, 4 and 5 below run again on it; the `7c1ba8c08` figures in [contents](contents.md#candidate) are not figures of this tree |
| Staging | [#8824](https://github.com/nightscout/cgm-remote-monitor/pull/8824), `dev` to `master`, follows `dev`; body names 16.0.0; `BLOCKED`, `REVIEW_REQUIRED` |
| Freeze | Feature freeze in force (plan). Only fixes for regressions, safety or the release checks below enter; the maintainer admitted the display settings (#8986, [decision](decisions.md)) |

## Complete

| Area | Done | Where recorded |
|---|---|---|
| Runtime and dependencies | Node floors 22.24.0 / 24.24.0 / 26.15.0; the eight dependency targets met (MongoDB driver 7.10.0, Engine.IO 6.6.13, ws 8.23.2, node-forge 1.4.5 and others); semver and node-apn patches | contents, #8934, #8953, #8963 |
| Database | MongoDB 4.4 identifier-index conflict fixed; Compose moves 5.0.32 to 6.0.27 by design | #8935, decisions |
| Security fixes | Every private report has code and tests on `dev` (plan); BF-72, BF-161, BF-250 to BF-254, BF-258 to BF-260 merged | register, contents |
| Selected single-site fixes from #8898 | BF-246, BF-247, BF-255, BF-256, BF-257 | register, #8969 |
| Uploads | One `UPLOAD_BODY_LIMIT` for v1 JSON (BF-241 to BF-245); API v3 400/413 (BF-244); status request limit | #8943, #8944, #8966 |
| Treatments | AAPS meal identity and retries; treatment edits keep units and exact time; date-only meal pushes | #8938, #8939, #8947 |
| Reports and dashboard | Distribution totals; IOB/COB zero and staleness; missing basal profile notice; duplicate unit | #8948, #8964, #8950, #8967 |
| Display settings | `THEME` immersive, reserved, 2014; `PALETTE` (four palettes); `READINGS` dots, line, both; earlier theme values mapped; merged in the freeze by the maintainer | #8986 |
| Access | API v3 scoped permissions in status; strict settings reads; token renewal without false failed logins; socket origin policy and its proxy fix, replaced by the browser's same-origin report | #8970, #8974, #8973, #8977, #8982, #8987 |
| Alarms | Independent high and low snoozes bounded by configured times; opt-in shared snoozes; pump-suspension and stale-data alerts no longer dropped when readings are missing | #8976, #8501, #8983 |
| History sync | Tied records kept together on a page (BF-248, closed for legitimate traffic); admin notice and offline repair for invalid oversized groups | #8951, #8978 |
| Documentation | Upgrade guide, changelog, alarm and browser-origin guidance | #8952, #8972, #8981 |
| Runtime warnings | Deprecated `url.parse()` removed from API routing, settings import and webhooks (DEP0169) | #8984 |
| CI | MongoDB from a service container and registry mirrors; the upgrade rehearsal and date-library probes run by hand, not on every push and PR | #8985, #8988 |
| Tests on the candidate | Full suite and lint on each candidate (R25 to R29) | integration record |

## Critical path: required before the tag

Each item needs an owner, a date, the build it ran on and its evidence in the private release
record (plan §12). None is met by elapsed time on `dev`.

| # | Item | State 2026-12-16 | Plan § |
|---|---|---|---|
| 1 | **Freeze the candidate tree.** Re-run the full suite after any change; the staging merge's checks green | **re-run on `8921ebaa2` (2026-12-18):** the series merged after R29 (`7c1ba8c08`); #8994's head `fca0d0f1a` passed `test:all` and the series was rolled onto later `dev` heads, but no full suite, CI record or #8824 check is recorded for `8921ebaa2` | 12 |
| 2 | **Extended CI** on the candidate: all Node and MongoDB pairs, browsers on three engines, both images, Windows, npm 12 | `dev`'s `main.yml` accepts `workflow_dispatch` with `extended`; no dispatched run found. A maintainer starts it (`gh workflow run main.yml --ref dev -f extended=true`) | 8 |
| 3 | **Security sign-off**: disposition, affected and fixed versions, credits, operator guidance (including 15.0.9 sites) and coordinated disclosure | code and tests in `dev`; sign-off pending, private | 1–2 |
| 4 | **Image**: the candidate's `dev` image and both platform digests recorded; the pruned image starts and serves an authenticated report | **re-run on `8921ebaa2` (2026-12-18):** the series changes the image's start path (the stock image now runs the multitenant roles too); met earlier on `7c1ba8c08`: digests recorded in contents; the image starts, reports 16.0.0, refuses unauthenticated reads under `denied` and serves an authenticated report's data ([R30](../../docs/30-design/remedial/rc-16.0.0-integration-record.md#r30---image-and-database-rehearsal-on-7c1ba8c08-2026-12-17)); re-check on the final candidate if it moves | 8, 12 |
| 5 | **Database upgrade and rollback rehearsal** on disposable copies: empty install, existing 5.0 and 6.0 data, app-only upgrade, the Compose 5.0 to 6.0 step; application rollback separate from database recovery | **re-run on `8921ebaa2` (2026-12-18)**; partial on `7c1ba8c08`: `tools/rehearse-database-upgrade.py` passed by hand on `7c1ba8c08` (standalone 5.0.32 to 8.0.29, backup restore on 5.0 and 8.0, synthetic data; [R30](../../docs/30-design/remedial/rc-16.0.0-integration-record.md#r30---image-and-database-rehearsal-on-7c1ba8c08-2026-12-17)). Open: empty install, app-only upgrade from the v15.0.9 image, application rollback to v15.0.9 on upgraded data, the Compose 5.0 to 6.0 step | 10 |
| 5a | **Upgrade guide and changelog match #8986**: `docs/upgrade-to-v16.md:151` says `THEME=default` selects Classic and `CHANGELOG.md:34-37` describes the Modern/Classic default; since #8986, `default` maps to `immersive` and `2014` is the original page | fixed on branch `docs/v16-theme-guidance` (`e25a09134`, on `d3b96f551` after #8996, with an operator rewrite of the upgrade guide and a new integrations page; not pushed). Merging it moves the candidate: full suite again (item 1) | 12 |
| 6 | **Live alarms on physical devices**: Pushover and APNs send, acknowledge, cancel; high and low snoozes in both orders; escalation, expiry, reconnect; pump suspension alert (`RT-16-LIVE-ALARMS`) | open | 7 |
| 7 | **Uploaders end to end**: AAPS on a phone (offline queue, retries, meals, renewal, the #8978 recovery), Loop and Trio upload freshness and retries; Dexcom Share and CareLink through Connect | open | 4, 5, 11 |
| 8 | **Access**: restricted and readable sites, followers after reconnect (strict settings reads), external viewers and dashboards behind TLS proxies, token links and renewal | open | 7 |
| 9 | **Report correctness against 15.0.9**: Distribution and Daily Stats boundaries, treatment edits, both glucose units. Wrong totals block the release | open | 5, 6 |
| 10 | **Hosting**: Azure App Service on Windows reports Node 24.24.0 or later at build and run time; clean source install, build, prune, restart, rollback | open | 11 |
| 11 | **Staging and canary**: a small opted-in group covering AAPS, restricted access and both units, through one AAPS renewal cycle, with the plan's stop rules | after 1–10 | 12 |
| 12 | **Merge and publish**: #8824 merged with a merge commit whose tree is the tested candidate; tag `v16.0.0` and `16.0.0`; verify the promoted image's version and digests; capture the verification record | after 11 | 12 |

## Stretch: may join the candidate if reviewed and green, otherwise 16.0.x

Small changes that fix a regression or a user-visible defect without widening scope.

| Item | Why stretch, not critical | Note |
|---|---|---|
| Live Atlas IAM authentication | only sites using AWS IAM; driver signing passed with fixtures | critical for those sites if any are known |
| Two-process sites with `ALARM_SNOOZE_SHARING=on`: hosted latency and live alarms | opt-in, off by default | if unchecked, the notes call it experimental |
| Follow-ups from the #8969 review | narrow edge cases | #8947 comment wording; #8939 `mills` fallback; #8940 unused loop; #8941 announce after an identifier-race retry |
| Weekly extended workflow | runs only from the default branch | first run after #8824 merges |
| Required checks | `dev` requires `Run Tests (24, 6)`, `master` `Run Tests (22, 6)` and `Run Tests (24, 6)`, both strict; the two cells exist only for these names | require `Tests pass` (it aggregates every test job), strict off on `dev`; then drop the two cells |

## Next release or out of scope

| Item | Decision |
|---|---|
| PR-D, one write contract for API v1, v3 and sockets | *Superseded 2026-12-18 ([decision](decisions.md)): joins 16.0.0 with the stack.* Was 16.1.0 (plan §4), after migration guidance with real client formats |
| Multitenant roles (#8898) | *Superseded 2026-12-18 ([decision](decisions.md)): the series A → D → E → F → PR-MT joins 16.0.0, multitenant roles described as alpha/beta; BF-263 after the release. Merged 2026-12-18 as #8989, #8991, #8992, #8993 and #8994 (`8921ebaa2`); #8898 (the pile) is still open, to be closed with links by the maintainer.* Was outside 16.0.0 (plan §3); tracked in `docs/30-design/tenancy/` |
| BF-248 for a tied group larger than the requested page | not legitimate traffic (500+ records in one millisecond); #8978's notice and repair cover invalid data; no contract change (maintainer, 2026-12-16) |
| Multi-insulin (#8261), week-to-week report (#8897), chart gestures (#8916), dark report styling (#8918), Svelte reports (#8979) | features, outside the freeze (plan §11) |
| Food sync (#8922), records without units (#8533) | separate review unless a regression is confirmed |
| Swagger UI's embedded DOMPurify | waits for an upstream Swagger UI release; template mode stays off |
| `glob` and `minimatch` overrides | remove when their parent packages accept patched versions |

## Reconciliation with the plan, 2026-12-16

Where the plan and these records differ, and which is current. Read 2026-12-16 about 20:00Z.

| Plan says | Now | Action |
|---|---|---|
| Current `dev` `66df81dc4`; #8824 test merge `9035e60ed` | `dev` gained #8981, #8982 and #8983 after it; see [contents](contents.md#candidate) | plan §12 baseline to refresh |
| Next work 2: correct #8824's version, complete alarm and socket-origin guidance | #8824's body names 16.0.0 (its title still reads "new dev branch post 15.0.9 release"); #8981 merged the guidance | done, title optional |
| Next work 1: retry Node 24 / MongoDB 6 after a Docker Hub 429 | the test jobs no longer pull from Docker Hub (#8985); #8824's checks passed on `7c1ba8c08` | done |
| Dev image pending verification | `dev_04b9e2cf4…` amd64 `sha256:5cf5cf13…`, arm64 `sha256:11946ecc…` (`docker manifest inspect`) | record the final candidate's |
| #8977 guidance: list external origins | #8982 lets a dashboard behind an HTTPS edge that rewrites the host keep polling without listing its own origin | the plan's §7 proxy check covers both |
| Not in the plan | #8982, #8983, #8984, #8985, #8986, #8987, #8988 merged | added above |
| Items outside the freeze (`:82`: #8897 week-to-week report, #8916 chart gestures) | #8897 and #8916 are merged to `dev` with #9000, #9001, #9002, #8917 and #8999 (13 first-parent merges after `7c1ba8c08`, listed in [contents](contents.md)) | whether the freeze admits them and which commit is the candidate is a maintainer decision |
| BF-244 check includes 415 for unsupported encodings | the register records 400 and 413 (read from #8944) | verify 415 on the candidate |
| Local counts of 7,038 to 7,095 tests | these records count `npm test` (6,815 on `04b9e2cf4`); the plan counts the seven CI tiers | different selections, no conflict |
| Candidate | these records name a candidate commit; the plan holds #8824 for sign-off at `dev` | same intent; the candidate is the `dev` commit tested |

## Maintainer actions after the series merge, 2026-12-18

| Action | Where |
|---|---|
| Re-run items 1, 4 and 5 on `official/dev` `8921ebaa2`: full suite, image and both digests, the database upgrade and rollback rehearsal | this page; record in the [integration record](../../docs/30-design/remedial/rc-16.0.0-integration-record.md) |
| Update the private release plan §3 and §4, which still place PR-D and multitenant later | the private release project README |
| Rebase the item 5a docs branch (`docs/v16-theme-guidance`) on `8921ebaa2`; merging it moves the candidate again | item 5a |
| Close #8898 (the pile) with links to the five PRs and the equivalence record ([C7(12)](../../docs/30-design/tenancy/contracts.md#c7-round-process)) | a draft comment is in the local handoffs, `PR-COMMENT-8898-close-DRAFT-20261218.md`; it is not posted |
