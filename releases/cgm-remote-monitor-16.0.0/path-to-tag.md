# cgm-remote-monitor 16.0.0 — path to the tag

*Contributor-facing, 2026-12-16; candidate and items 1, 2, 4, 5 updated 2026-12-18; candidate, staging, CI and items 1, 2, 4, 5, 5b reconciled with GitHub 2026-12-21; candidate CI, staging, items 1 and 3b 2026-12-25. Reconciles the maintainers' v16 release plan (the README of the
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
| Candidate | `official/dev` `31137ec29` (2026-12-26 22:00Z), the merge of [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027) (item 3a), CI passed (item 1). Before it `813db2c64` (2026-12-21 17:37Z), the merge of [#9026](https://github.com/nightscout/cgm-remote-monitor/pull/9026) (single-site sessions kept across upgrades with `JWT_SIGNING_KEY_FILE`; refused browser renewals recovered). Since `87a0c701f` it gained ten merges: #9018, #9020 to #9024, #9017 (BF-275), #9019 (item 5b), #9025 and #9026 ([contents](contents.md#candidate)). Not frozen. CI passed on it (push run 50859921756, pull-request run 50859937918; read-derived 2026-12-25) |
| Staging | [#8824](https://github.com/nightscout/cgm-remote-monitor/pull/8824), `dev` to `master`, follows `dev` (head `31137ec29`); body names 16.0.0. Approved by a maintainer 2026-12-20, on `31b41e897`. **Mergeable since its checks passed on `813db2c64`** (read 2026-12-25); on `31137ec29` its checks pass too. Do not merge it before item 12: it has none of the open fixes in item 3b |
| Freeze | Feature freeze in force (plan). Only fixes for regressions, safety or the release checks below enter; the maintainer admitted the display settings (#8986, [decision](decisions.md)), and merged #9018 to #9026 after the series (each is a fix or a release check except #9026's new optional `JWT_SIGNING_KEY_FILE`) |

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
| Alarms | Independent high and low snoozes bounded by configured times (the opt-in shared snoozes, #8501, were removed by #9016); pump-suspension and stale-data alerts no longer dropped when readings are missing | #8976, #8501, #8983 |
| History sync | Tied records kept together on a page (BF-248, closed for legitimate traffic); admin notice and offline repair for invalid oversized groups | #8951, #8978 |
| Documentation | Upgrade guide, changelog, alarm and browser-origin guidance | #8952, #8972, #8981 |
| Runtime warnings | Deprecated `url.parse()` removed from API routing, settings import and webhooks (DEP0169) | #8984 |
| CI | MongoDB from a service container and registry mirrors; the upgrade rehearsal and date-library probes run by hand, not on every push and PR | #8985, #8988 |
| Tests on the candidate | Full suite and lint on each candidate (R25 to R29) | integration record |

## Critical path: required before the tag

Each item needs the build it ran on and who checked it. None is met by elapsed time on `dev`.

**Records do not block the tag.** Only the checks in this table do. One line in the State column
(who, build, result) is enough to close an item. A merge that changes only documentation needs green CI,
not a repeat of the other items. Colophon, site pages and generated views are brought up to date after the tag if needed.

| # | Item | State (2026-12-18; items 1, 2, 4, 5, 5b 2026-12-21) | Plan § |
|---|---|---|---|
| 1 | **Freeze the candidate tree.** Re-run the full suite after any change; the staging merge's checks green | **Open: the candidate is `31137ec29` (2026-12-26, the merge of #9027), not frozen.** CI passed: push run [52014879340](https://github.com/nightscout/cgm-remote-monitor/actions/runs/52014879340) on its second attempt (the first lost two jobs to a failed MongoDB image download, before any test), and the pull-request run on the same commit for #8824 (16 passed, 3 skipped). Before it, `813db2c64`: Every merge the 2026-12-18 list named is in: #9017 (BF-275), item 5b (#9019), then #9025 and #9026. CI passed on `647768306` (push run [50677795788](https://github.com/nightscout/cgm-remote-monitor/actions/runs/50677795788), read-derived); it passed on `813db2c64` too (push run 50859921756). Before the freeze: the admission of #9031, #9032, #9036 and #9037 (item 3b). #9012, #9014 and #9015 [wait for 16.0.x](#held-for-160x-9012-9014-and-9015) | 12 |
| 2 | **Extended CI** on the candidate: all Node and MongoDB pairs, browsers on three engines, both images, Windows, npm 12 | **passed on `31b41e897`**, the merge of #9019 (dispatched run [50667895216](https://github.com/nightscout/cgm-remote-monitor/actions/runs/50667895216), 2026-12-20: 45 jobs passed, 3 skipped, including the multitenant opt-in corpus, Windows and npm 12; read-derived from `gh run view`). That tree has the multitenant series, #9016 and BF-275; #9025 (connector pin) and #9026 (session key, browser renewal and its browser tests) came after it. Open only if the frozen tree is not `31b41e897`: a maintainer starts it once on that tree (`gh workflow run main.yml --ref dev -f extended=true`) | 8 |
| 3 | **Security sign-off**: disposition, affected and fixed versions, credits, operator guidance (including 15.0.9 sites) and coordinated disclosure | code and tests in `dev`; sign-off pending, private | 1–2 |
| 3a | **Security closure** (crash class, read-only, exhaustion, multitenant admin): BF-191's residual, BF-283 to BF-287, BF-289, BF-290 and BF-295 in one PR, then the full suite on the merged tree | **done: [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027) merged 2026-12-26** (`31137ec29`; its tree equals the tested head `8f05f3232`), CI green on the head (18 pass, 3 skipped, 0 failing), no GitHub review. Compatibility re-run after the merge: no unexplained difference ([R31](../../docs/30-design/remedial/rc-16.0.0-integration-record.md#r31---compatibility-re-run-on-31137ec29-2026-12-26)) **BF-296** (`d4454556c`) and **BF-297** (`c2a35ae36`) are **fixed** and on the PR. D2 ruled **reject** ([decisions](decisions.md#security-fixes)): **fixed** by `472e05dd8` and `e5a8ebd2d`. D-C3 ruled 2026-12-25 (profile times kept in sync, BF-300): **fixed** by `3b00538a6` and `091fade84`, and the profile editor's rows off the half hour (BF-301) by `8f05f3232`. `npm test` on `8f05f3232`: 9963 passing, 0 failing; the multitenant suite on `091fade84`: 1155 passing, 0 failing (`8f05f3232` changes browser code only). D9, D11 and D-C2 accepted as built 2026-12-26 ([below](#review-of-9027-2026-12-22)). Held out of it on purpose: BF-288 and an API v1 `count` limit. Register [BF-191](../../docs/30-design/remedial/nightscout-backfix-register.md), BF-283 to BF-297, BF-300, BF-301; queue `BFQ-191`, `BFQ-285`, `BFQ-286`, `BFQ-289` | 1–2 |
| 3b | **Safety fixes from contributors**: BF-298 (a reading of 39 raises no low alarm), BF-299 (an active alarm ends as if recovered when readings stop) and BF-303 (a decimal comma in a dose field can be dropped, `7,5` becomes `75`) | **open, admission to the freeze not decided** (2026-12-26). [#9037](https://github.com/nightscout/cgm-remote-monitor/pull/9037) (BF-303) is new; read here, not run: recommended for 16.0.0 after review, because the wrong amount can reach Loop; it changes the fields people type doses in, so it needs a check on a phone keyboard and in Safari, which the author has not done. 2026-12-26, tested on `31137ec29` with #9036 and #9037 merged: careportal 57 and report 25 browser tests pass in Chromium, Firefox and WebKit; **#9037 needs work before it can merge**: the page size test fails (429,873 bytes against 429,700; `dev` merged in and the limit moved). It leaves out the profile editor, where `0,85` is saved as 0 in every browser (**BF-308**, no fix yet; recommended for 16.0.0). #9036 needs only its CI run and a review. All four merge cleanly on `31137ec29`, alone and together (`git merge-tree`); none has CI results, and all are from forks. All three are live on 15.0.9, not 16.0.0 regressions; a safety fix may enter the freeze. [#9031](https://github.com/nightscout/cgm-remote-monitor/pull/9031) (two comparisons) and [#9032](https://github.com/nightscout/cgm-remote-monitor/pull/9032) (when an alarm ends; [review points](#review-of-9032-2026-12-25)) are open from a fork: a maintainer must approve their CI runs, no review yet. Maintainer's position (in session, 2026-12): 39 (LOW) should alarm as 40 does, so #9031 is recommended, before item 6; holding an alarm on after 10 minutes without data is not wanted, so #9032 is likely to wait and is no longer recommended for 16.0.0. Neither admission is ruled. [#9036](https://github.com/nightscout/cgm-remote-monitor/pull/9036) (Hourly Stats averages lose their decimal in mmol/L) is the same kind of decision, before item 9. Queue `BFQ-298`, `BFQ-299`, `BFQ-303` | 7 |
| 3c | **Found by the impact review, 2026-12-26**: BF-304 (a refused live update that AndroidAPS 3.4 cannot read), BF-306 (a mistyped write setting is not named in the log), BF-307 (a tool the log names is missing from the image), and other digit scripts under BF-275 | **fixed** on `claude/rc16-small-fixes-20261227` (`faa1e4971`, not pushed), with BF-308 (profile editor decimal comma) and the rollback and follower warnings: full `npm test` 9970 passing, 0 failing; profile editor in three browsers. Merged in scratch with the dependency branch of item 3d (MongoDB 8.0.40): 9971 passing and 4 failing, all 4 because the lab's database name lacked "test"; with a proper name those two files pass (12 passing). #9037 must raise the page-size total when it merges. The two defaults that #8974 and #8975 turned on (`API3_SETTINGS_STRICT_READ_ENABLED`, `QUERY_REGEX_REFUSE_UNSAFE`) stay on (ruled 2026-12-27, [decisions](decisions.md)). Measured 2026-12-27: of the clients read, only AndroidAPS 4 reads settings documents and only oref0 sends a pattern; a hand-paired AAPSClient without settings admin stops receiving its master's pump type, synced preferences and active scene (read), and searches with one to three open wildcards, two alternatives or a prefix pass the check (run). The identifier index is not dropped before a rollback unless the 15.0.9 log names it (ruled 2026-12-26, [decisions](decisions.md)). The proposed plan for defaults and its questions are in [settings and defaults](../../docs/30-design/platform/compatibility-settings-and-defaults.md#6-questions-for-the-maintainer) | — |
| 3d | **Dependency advisories published since the 2026-12-21 audit** | **in progress, 2026-12-27:** **fixed** on `claude/rc16-dependencies-20261227` (`2385f9cdf`, not pushed): full `npm test` 9968 passing, 0 failing; Nightscout Connect 352 of 352; no live vendor account tried. `npm audit` (npm 10.9.9) on the lockfile of `8f05f3232`, the tree of `31137ec29`: with `--omit=dev`, `axios` 1.20.0 (high), `domutils` 4.0.2 (high) and `sanitize-html` 2.18.1 (moderate), plus two packages listed only because they use `axios`; the full tree adds `parse5` through `jsdom`, tests only. Read, not run: Nightscout does not appear to reach them. `sanitize-html` calls the `htmlparser2` parser, not `domutils`; the tags its advisory concerns are not in `lib/server/purifier.js`'s allowed list; and no use of `axios`'s fetch adapter or of a slash-only base address was found in Nightscout Connect. In a scratch lockfile, `axios` 1.23.0, `sanitize-html` 2.19.0 and `domutils` 4.1.2 leave 0 findings with `--omit=dev`; the test suite was not run on them. Recommended before the freeze. The Dependabot pull requests (#9029, #9030, #9034) target `master` at 15.0.9 and do not change `dev` | — |
| 3e | **Loop, Trio and AndroidAPS**, released and development versions, against 15.0.9 and `31137ec29` | **done 2026-12-27, no blocker for normal use** ([consumers](../../docs/40-migration/consumer-compatibility.md)). **BF-309** (a `null` in an update does not clear a number field) is **deferred to after 16.0.0** (maintainer, 2026-12-27) and named in the release notes; a branch is being prepared. The upgrade guide warning for an AndroidAPS main phone on a hand-made role without settings admin is on the small fixes branch of item 3c. Not covered: real phones (items 6 and 7) | — |
| 3f | **Loop remote commands**: BF-311 (one command can be sent to the phone more than once; new since 15.0.9) and BF-312 (a command that arrived can be reported as failed; also in 15.0.9) | **fixed** on `claude/loop-single-send-20261227` (`9e0cbd9c7`, not pushed): full `npm test` 9985 passing, 0 failing. Merges cleanly with the branches of items 3c and 3d; the three together, merged in scratch on 2026-12-27 (heads `77cda63eb`, `2385f9cdf`, `9e0cbd9c7`): full `npm test` 9997 passing, 1138 pending, 0 failing (Node 22.24.0, MongoDB 8.0.34). For 16.0.0 (maintainer, 2026-12-27, as recorded by the lane). Open: push, review, and the live check on a phone with item 6 (steps in the PR text). BF-313 (the push device token in the log) is not proposed for 16.0.0. Queue `BFQ-311`, `BFQ-312` | 7 |
| 3g | **CI image source**: #9027's push run lost two jobs to a failed MongoDB image download | branch `claude/ci-image-mirror-20261222` (`22a678e48`, not pushed) takes the MongoDB and PostgreSQL images from `mirror.gcr.io`; recommended before the final CI runs, not ruled. The branches of items 3c, 3d, 3f and this one merge cleanly together and with #9031, #9032, #9036 and #9037 (`git merge-tree`, 2026-12-27) | — |
| 3h | **Added to the small fixes branch, 2026-12-27** (maintainer) | **fixed** on `claude/rc16-small-fixes-20261227` (`bcf9e5f13`, not pushed): BF-315, BF-276, BF-265, BF-318, BF-266 (the site refuses to start) and BF-314 (notice only). Joined with the branches of items 3d, 3f and 3g: 10037 passing, 1138 pending, 0 failing; profile editor and Admin Tools in three browsers, 39 passing in each. With #9037 the page total is 430,235, so its limit moves to 430,300. BF-274 and BF-267 follow in 16.0.x; BF-264 is an intended refusal; BF-309 stays deferred | — |
| 3i | **Known issues sorted**: include, include if ready, follow | **proposed 2026-12-27, not ruled:** [known issues](known-issues.md) | 12 |
| 3j | **Checks on the expected tree, 2026-12-27**: `31137ec29`, the four branches of items 3c, 3d, 3f and 3g, and #9031, merged locally (`168b3842b`, not pushed) | **Independent review:** nothing that holds the merge; the upgrade guide's sentence that 16 alarms exactly as 15.0.9 did is untrue once #9031 is in. **Image and upgrade rehearsal (amd64, synthetic data):** image build, empty install, restart, the Compose step from 5.0 data to 6.0, and a source install pass; a database that began on 4.4 does not (**BF-320**, open). Repeatable script, 44 checks: local evidence `rc16-rehearsal-20261227`. To repeat on the frozen build. Also open and new since 15.0.9: **BF-319**. **Report totals (item 9):** no regression | — |
| 4 | **Image**: the candidate's `dev` image and both platform digests recorded; the pruned image starts and serves an authenticated report | **partly met:** the candidate's image `dev_31137ec29…` is published (index `sha256:0f09ba8ef3db01a24933cbc4d4df58f7278300bb746d0514683b8db3b24b1f21`, amd64 `sha256:c780833616afc2b2803cb6eff8814ae29d5ee1478f40b705ea1be8859d880b1e`, arm64 `sha256:a760bc9e88489420b576523fb75288a9471aedd1d96683632620bdb54c17649e`; `docker buildx imagetools inspect`, 2026-12-26); starting it and reading a report from it is still to do. Before it: digests of `dev_647768306…` recorded (index `sha256:be0af504a67cc7457bd9c97eb69975c956a089e87a77e7015963b5b4cefd8f62`, amd64 `sha256:61bbbe212c6a8a19cb1af2c0432b6fc531d15299e8067f99b0cabefbd090ec9c`, arm64 `sha256:41c0dd068c17af1f33e5b414ef8bd8c1b78c38341a730298d66b2bc4cdc53ac1`; `docker buildx imagetools inspect`, 2026-12-21); the `813db2c64` image was building. Earlier, `dev_87a0c701f…` (index `sha256:61e3e336954468f578ff0e5c31fa17ef7eea4bde0d4d23113b270f0ebf556e84`, amd64 `sha256:ebf6d8463d1b3895dd141b350e88ce668528c02cefd6c9489e9ef0d7f28a0b2c`, arm64 `sha256:ef04394c1d823f274eb5ec4ff5604d0ac548539898dbc5a6fcf8c4a0c957a401`; `docker buildx imagetools inspect`, 2026-12-18). Start and authenticated report last checked on `7c1ba8c08` ([R30](../../docs/30-design/remedial/rc-16.0.0-integration-record.md#r30---image-and-database-rehearsal-on-7c1ba8c08-2026-12-17)), before the series changed the start path; repeat on the frozen tree | 8, 12 |
| 5 | **Database upgrade and rollback rehearsal** on disposable copies: empty install, existing 5.0 and 6.0 data, app-only upgrade, the Compose 5.0 to 6.0 step; application rollback separate from database recovery | **application rollback exercised on live canary sites (maintainer report, 2026-12-18):** containers switched back and forth between `latest`, `latest_dev` and the preview image on their own databases; exact builds not given. **Data and rollback measured 2026-12-26** on `31137ec29`, run from source: 15.0.9 → 16 → 15.0.9 → 16 on one database, and with MongoDB 5.0.32 and 6.0.27 alternating on one volume; records stay readable, and an AndroidAPS bolus (except an SMB) or carb entry of 12 g or more, sent again after a rollback, can be stored twice ([upgrade and rollback](upgrade-and-rollback.md)). Remaining: empty install, and the Compose step with the Docker images. Since #9026 a browser session survives an image swap only if the site mounts the same `JWT_SIGNING_KEY_FILE` on both images; without it, or rolling back to an image with another key, browsers sign in again (the PR's deployment notes ask for an upgrade and rollback with a signed-in browser and a synthetic uploader on each architecture, and one eight-hour renewal cycle). Earlier, on `7c1ba8c08`: `tools/rehearse-database-upgrade.py` passed by hand on `7c1ba8c08` (standalone 5.0.32 to 8.0.29, backup restore on 5.0 and 8.0, synthetic data; [R30](../../docs/30-design/remedial/rc-16.0.0-integration-record.md#r30---image-and-database-rehearsal-on-7c1ba8c08-2026-12-17)). | 10 |
| 5a | **Upgrade guide and changelog match #8986** | done: the theme guidance is in `docs/upgrade-to-v16.md` on `87a0c701f` (read-derived) | 12 |
| 5b | **Operator docs label the beta features** ([decision](decisions.md)): README, changelog, upgrade guide, multitenant references, an OIDC setup guide, four undocumented search-limit settings | **done:** merged as #9019 (`31b41e897`, 2026-12-20) | 12 |
| 6 | **Live alarms on physical devices**: Pushover and APNs send, acknowledge, cancel; high and low snoozes in both orders; escalation, expiry, reconnect; pump suspension alert (`RT-16-LIVE-ALARMS`) | open | 7 |
| 7 | **Uploaders end to end**: AAPS on a phone (offline queue, retries, meals, renewal, the #8978 recovery), Loop and Trio upload freshness and retries; Dexcom Share and CareLink through Connect | open | 4, 5, 11 |
| 8 | **Access**: restricted and readable sites, followers after reconnect (strict settings reads), external viewers and dashboards behind TLS proxies, token links and renewal | open | 7 |
| 9 | **Report correctness against 15.0.9**: Distribution and Daily Stats boundaries, treatment edits, both glucose units. Wrong totals block the release | **compared 2026-12-27, no regression** (`v15.0.9` against `168b3842b`, item 3j; synthetic data, Chromium, both units, 3,071 figures per pair of sites). Every difference is an intended correction, confirmed by an independent calculation where one was possible: #9023, #9024, #8812, #8808, #9000, #8969. #9036 fixes the mmol/L hourly average in all 24 hours and changes nothing else. Distribution now opens on 70 to 180 mg/dL, not the site's targets (release note added). Not covered: clock-change days, Week to Week, AGP, Calibrations, other browsers, data from real apps. Repeat on the frozen build; local evidence `rc16-reports-20261227`. #9023 and #9024 (2026-12-20) change insulin totals on days with 1,000 or more treatments and for combo boluses with an extended part; a difference from 15.0.9 there is the fix, not a regression | 5, 6 |
| 10 | **Hosting**: Azure App Service on Windows reports Node 24.24.0 or later at build and run time; clean source install, build, prune, restart, rollback | open | 11 |
| 11 | **Staging and canary**: a small opted-in group covering AAPS, restricted access and both units, through one AAPS renewal cycle, with the plan's stop rules | **under way, going well (maintainer report, 2026-12-18):** no noticeable change so far for single-site Loop users, nor, so far as seen, for Trio users. Builds and durations were not given. It runs alongside 1–10. Not yet reported: AAPS through a renewal cycle, restricted access, mmol/L | 12 |
| 12 | **Merge and publish**: #8824 merged with a merge commit whose tree is the tested candidate; tag `v16.0.0` and `16.0.0`; verify the promoted image's version and digests; capture the verification record | after 11 | 12 |

## Stretch: may join the candidate if reviewed and green, otherwise 16.0.x

Small changes that fix a regression or a user-visible defect without widening scope.

| Item | Why stretch, not critical | Note |
|---|---|---|
| Live Atlas IAM authentication | only sites using AWS IAM; driver signing passed with fixtures | critical for those sites if any are known |
| Follow-ups from the #8969 review | narrow edge cases | #8947 comment wording; #8939 `mills` fallback; #8940 unused loop; #8941 announce after an identifier-race retry |
| Weekly extended workflow | runs only from the default branch | first run after #8824 merges |
| Required checks | `dev` requires `Run Tests (24, 6)`, `master` `Run Tests (22, 6)` and `Run Tests (24, 6)`, both strict; the two cells exist only for these names | require `Tests pass` (it aggregates every test job), strict off on `dev`; then drop the two cells |

## Next release or out of scope

| Item | Decision |
|---|---|
| PR-D, one write contract for API v1, v3 and sockets | *Superseded 2026-12-18 ([decision](decisions.md)): joins 16.0.0 with the stack.* Was 16.1.0 (plan §4), after migration guidance with real client formats |
| Multitenant roles (#8898) | *Superseded 2026-12-18 ([decision](decisions.md)): the series A → D → E → F → PR-MT joins 16.0.0, multitenant roles described as beta; BF-263 after the release. Merged 2026-12-18 as #8989, #8991, #8992, #8993 and #8994 (`8921ebaa2`); #8898 (the pile) was closed by the maintainer 2026-12-18 22:28Z.* Was outside 16.0.0 (plan §3); tracked in `docs/30-design/tenancy/` |
| BF-248 for a tied group larger than the requested page | not legitimate traffic (500+ records in one millisecond); #8978's notice and repair cover invalid data; no contract change (maintainer, 2026-12-16) |
| Multi-insulin (#8261), week-to-week report (#8897), chart gestures (#8916), dark report styling (#8918), Svelte reports (#8979) | features, outside the freeze (plan §11) |
| Fixes built and held until the tag | BF-302, BF-305, BF-309, BF-310 and BF-315, each on its own `claude/post16-…-20261227` branch, stacked on the small fixes branch, not pushed (maintainer, 2026-12-27). Joined with the four 16.0.0 branches in scratch: 10027 passing, 1138 pending, 0 failing. BF-315 (a decimal comma in the carbs absorption rate stores ten times the rate) is recommended for 16.0.0; not ruled. Multitenant parity round 1 also waits for the tag |
| Food sync (#8922), records without units (#8533) | separate review unless a regression is confirmed |
| Swagger UI's embedded DOMPurify | waits for an upstream Swagger UI release; template mode stays off |
| `glob` and `minimatch` overrides | remove when their parent packages accept patched versions |

<a id="held-for-160x-9012-9014-and-9015"></a>

### Held for 16.0.x: #9012, #9014 and #9015

Maintainer, 2026-12-18 ([decision](decisions.md)). Read-derived from the three diffs; nothing here was run.

| PR | Why it waits | Worth returning to |
|---|---|---|
| [#9012](https://github.com/nightscout/cgm-remote-monitor/pull/9012) basal after a reported interruption | Adds a new `basalDelivery` record format that no app in the pinned sources sends, and a 126-line interval resolver that merges evidence per pump. The pill, chart and calculator label would say "unavailable" while IOB still counts basal through the gap | **Rule:** show delivery as unknown only on structured evidence, never from silence or note text, and keep zero distinct from unknown. **Small fix:** the basal pill treats a scheduled rate of 0 as "no basal profile" and hides (`lib/plugins/basalprofile.js:47`); use `Number.isFinite`. Start with the structured pump alarms alone, and settle the record format with uploader authors first |
| [#9014](https://github.com/nightscout/cgm-remote-monitor/pull/9014) incomplete insulin reports | Needs #9012. Carries the gap model into Day to Day, Hourly Stats and Loopalyzer, so report correctness (item 9) would start over | **Best candidate, and separable:** one day with incomplete history makes every Day to Day insulin average show "—" for the whole period. Average the complete days and show the count, for example 6/7 days. Also still show the bolus total when the basal total is unavailable |
| [#9015](https://github.com/nightscout/cgm-remote-monitor/pull/9015) replayed imported notes | Adds a second collection that never expires and must be backed up with treatments, special identifier prefixes, race clean-up in the shared write path, and an extra read on treatment deletes. All for one kind of Note from an importer not in the pinned sources. Has merge conflicts | **The problem is real:** a retried upload can overwrite a person's correction, or bring back a permanently deleted record. Look for one rule for all records, building on `WRITE_RESEND` and `WRITE_DELETED_RESEND` and on deletes that leave a tombstone. The insert-only write (`$setOnInsert`) and its lost-reply tests are reusable |

<a id="review-of-9027-2026-12-22"></a>

## Review of #9027, 2026-12-22

Head `e41ee107c` (13 commits on `official/dev` `813db2c64`, which had not moved). Four independent reviews: code, client impact, the compatibility records, and blocker closure. Local reports in `scratch/pr9027-review/` on the workspace disk.

**Before merge** (merged 2026-12-26 as `31137ec29`)

| | What | Who |
|---|---|---|
| 1 | ~~Fix BF-296 on the PR branch~~ done: `d4454556c`, pushed 2026-12-23, CI 18 pass, 0 failing | done |
| 2 | ~~BF-297 and decision D-C5~~ decided 2026-12-23: an admin notice and a log line only, no display announcement, so nothing alternates or reaches Pushover or IFTTT. Done by `c2a35ae36`, on the PR (head, CI green, 2026-12-25). Its PR body text is in the corrected draft (item 6) | done |
| 3 | ~~Rule on the closure decisions the PR builds in~~ done: D9, D11 and D-C2 accepted as built 2026-12-26 ([decisions](decisions.md#security-fixes)). ~~D-C3~~ ruled 2026-12-25: both profile time fields are stored in sync, only an entry without a readable start is refused ([decisions](decisions.md#security-fixes)). ~~D2 (API v3 POST of a read-only record 422 → 200 `isDeduplication`)~~ superseded: ruled **reject** 2026-12-25 ([decisions](decisions.md#security-fixes)) | maintainer |
| 4 | Disclosure: the PR body and the crash tests describe some shapes beyond mechanism for defects live on 15.0.9 (BF-191 class, BF-295). Keep the time from merge to tag to advisory short | maintainer |
| 5 | Commit `605d9e417`'s message still describes the withdrawn update-permission rule; reword, or say so in the merge | maintainer |
| 6 | ~~D2 and D-C3: push and replace the PR body~~ done 2026-12-25: `472e05dd8`, `e5a8ebd2d`, `3b00538a6`, `091fade84` and `8f05f3232` are on the PR, with the corrected body | done |

**Superseded by the D2 ruling (2026-12-25)** in the next two paragraphs: what they say about the read-only outcomes, including the 200 on v1 `DELETE /treatments/:id`. A write that reaches a read-only record is now refused (that delete answers 422; a delete by query still passes the record by). The pinned corpus still has no client that sets `isReadOnly: true` (read-derived).

**Compatibility, read-derived unless marked.** No client in the pinned corpus sends a non-text `eventType`, a dotted key under a scalar field, a regex flag other than `i`, more than three unbounded quantifiers, or sets `isReadOnly: true`, so the new refusals and the read-only outcomes change no measured client. Caller-regex reads (slash patterns in `find`, `$regex`, API v3 `$re`, and the server-built `/times` and `/slice`) now take one of two slots per process; the legitimate senders are oref0 (once per loop; on 503 it re-uploads a day of history, which the server dedupes) and the browser report's notes and event-type filters (sequential; on 503 they stall without a message). In multitenant, one tenant's readers can hold both slots. Every write that can change a stored record makes one more indexed read (a capacity signal, no gate). The loader's walk is about three to four times the old cost on 2,000 device statuses (measured, synthetic). nightscout-deploy role pods bind `0.0.0.0` without the acknowledgement and will log the new warning.

**Compatibility evidence on the PR head (reproduced, synthetic, single site; 2026-12-22):** Gate 1 `813db2c64` → `e41ee107c` 135 of 135 the same; the write matrix 4,916 cells, none different outside `cache`/`wire` (11 differ there only); the time and field lab 41 of 41 the same apart from receive-time stamps. So no existing compatibility cell changes. The PR's new behaviour is in requests no lab sends; a targeted probe confirmed it (non-text `eventType` on API v3 and the socket refused, where `813db2c64`'s socket case ends the process; the read-only outcomes; four unbounded quantifiers and flags `s`, `g` answer 400; three parallel pattern searches, one 503). v1 `DELETE /treatments/:id` of a read-only record answers 200 with `deletedCount: 0`, not 422 (closure verifier note 2; maintainer's call). Gaps with no cell: read-only, `eventType`, dotted keys, regex refusals and the 503 limit, the summary schedule, malformed stored records and the notices, multitenant step-up and definers.

**Checked and sound:** the regex slot is released on every path (errors, time limits, synchronous throws); the read-only guard's PostgreSQL translation; the summary schedule across time zones (matches base outside a change); admin-notice cap; plugin isolation; migration 0011's ten definers (read).

**After merge** (Gate 1 and the write matrix done 2026-12-26 on `31137ec29`, [R31](../../docs/30-design/remedial/rc-16.0.0-integration-record.md#r31---compatibility-re-run-on-31137ec29-2026-12-26)): items 1, 2 and 4 run again on the new candidate; Gate 1 once on it (about 10 minutes), and the write matrix again only if the write step or the clinical-field rules change after `e41ee107c` (`472e05dd8` and `e5a8ebd2d` change the write step, `3b00538a6` and `091fade84` the clinical-field rules, so it runs again); migration 0011 joins item 5's upgrade rehearsal. The [differential](differential-8921ebaa2.md), [client impact](client-impact-8921ebaa2.md), [testing notes](testing-notes.md) and the release notes' Searches and read-only paragraphs get an addendum once D9 and D-C5 are settled.

<a id="review-of-9032-2026-12-25"></a>

## Review of #9032, 2026-12-25

[#9032](https://github.com/nightscout/cgm-remote-monitor/pull/9032) changes when a glucose alarm ends, for every site. Times are minutes; an urgent low starts at 5 with a reading of 45.
Reproduced by running the alarm and notification modules once a minute on `813db2c64` and on #9031 plus #9032, synthetic
readings, default thresholds. Not run: a server, page, phone or push service.

| Scenario | Alarms | `813db2c64` | With #9031 and #9032 |
|---|---|---|---|
| Recovers with readings: 70 at 10, 100 at 15 | both | ends at 15 (simple), 10 (predictive) | the same |
| Readings stop, back at 110 at 45 | both | All Clear at 15 (simple), 16 (predictive) | held, All Clear at 45 |
| Readings stop, back still low at 45 | both | All Clear at 15 or 16; alarm again at 45 (simple), 50 (predictive) | one alarm throughout, no All Clear |
| Readings never return | both | All Clear at 15 or 16 | held with no end (run for 3 hours) |
| Error code at 10, then 110 at 15 | both | All Clear at 10 | held until 15 |
| Snooze for 30 pressed at 20, during the gap | both | refused; alarms at 30 (simple), 35 (predictive) when still low | accepted; alarms again at 51 if still low |
| Urgent high at 5, readings stop, back at 45 (low) at 45 | simple | All Clear at 15, low alarm at 45 | high replaced by the low alarm at 45 |
| The same | predictive | All Clear at 16, low alarm at 50 | **All Clear at 45, on a low reading**; low alarm at 50 |

**For the reviewer to decide**

1. The last row: with predictive alarms the first reading after a gap has no forecast, so the held high ends with an All Clear while the reading is 45. The low alarm is no later than today, but the message is wrong at that moment. The PR's tests expect it.
2. An open page sounds until someone acts or a reading arrives, with no upper limit (read-derived; the PR reports it in a browser).
3. The hold does not send again. A Pushover emergency expires 15 minutes after it was sent (`lib/plugins/pushover.js`), so phones still go quiet in a long gap (read-derived).
4. If the reading returns still low, the push can come up to 15 minutes later than today, because it is the same alarm (the PR's statement).
5. The multitenant alarm producer calls `process()` without the readings, so it still ends the alarm (`lib/tenant-notifications/producer-state.js`, read-derived; the PR says so).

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

## Maintainer actions, 2026-12-21

The three actions listed after the series merge (2026-12-18) are done except the private plan update: #9017 and the
beta docs branch merged (2026-12-20), and #8898 is closed (2026-12-18). What remains:

| Action | Where |
|---|---|
| Freeze: name the commit that will be tagged (now `31137ec29`, unless more merges are admitted), then run items 1 and 4 once on it, and item 2 if it is not `31b41e897` | this page; record in the [integration record](../../docs/30-design/remedial/rc-16.0.0-integration-record.md) |
| Item 5: the empty install and the Compose 5.0 to 6.0 step, with a signed-in browser across the swap (#9026) | this page |
| Update the private release plan §3 and §4, which still place PR-D and multitenant later (not checked here) | the private release project README |
