# Backfix register — defects that ship to existing operators, independent of multitenancy

*Contributor-facing living register. Each entry identifies the version and evidence for
its findings. For the shipping tag and the closing development candidate, see the
[release index](../../../releases/README.md). Counts in dated audits describe the refs named there.*

**Where to look.** Section 1 tracks defects affecting a single-tenant release, including their
eventual repairs. Section 1b records pre-release findings and missing checks. Section 1c records
missing capabilities. Sections 2 and 2b retain detailed observations and controls.

The register owns defect facts and IDs. The [work queue](../../../queue/README.md)
owns item state and dependencies. An entry can have several parts at different
stages of repair. The [tenancy decisions](../tenancy/multitenancy-decisions.md)
preserve single-tenant MongoDB as a first-class deployment.

**Status values.** The status is the last column of every table and begins with one of these
words:

| status | meaning |
|---|---|
| `open` | not repaired anywhere |
| `fixed <date>` | repaired on a backfix branch with tests, **not merged**; the row names the branch and commit. A part the maintainer decided to keep as it is, recorded with the reason in the detail section, does not leave the entry `partly fixed` |
| `partly fixed <date>` | part of the repair is on a backfix branch with tests, **not merged**; the row names the branch and commit, and the detail section says what is left and why |
| `partly merged <date>` | part of the repair is in `official/dev`; the detail section says what was deliberately left |
| `merged <date>` | in `official/dev`, **not in any release**; the row names the PR |
| `released <tag>` | in a tagged release that operators install; the cell keeps the `merged <date>` history after it. First used for `15.0.9` (tag `v15.0.9`, master `c6a0d8ed`, 2026-10-21), which carries every entry merged to `dev` up to `4bca2ac2` |
| `partly released <tag>` | the merged part is in a tagged release; the detail section says what was deliberately left |
| `fixed-in-seam` | repaired only as a side effect inside the seam branch; needs extracting to land independently |
| `wontfix` | deliberately not repaired, with the reason in the detail section |
| `closed …, invalid` | investigated and does not reproduce; the row is struck through and kept, so the claim is not raised again |

**Connector defects.** For a defect in `nightscout-connect`, the status word is what a Nightscout
operator gets: `merged <date>` is the date Nightscout `dev` first pinned a connector version
carrying the fix. The cell then says where the connector release stands, in the form
"connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0`
exactly via PR #8762". A connector release reaches Nightscout operators only through a Nightscout
release, so such an entry is still present on 15.0.8, which pins connector `v0.0.13`.

**What a status means for an operator.** Every §1 entry marked `fixed`, `partly merged` or
`merged` is **still present for every operator running today's release, 15.0.9, until it is
released.** An entry marked `released 15.0.9` is still present for an operator who has not
upgraded from 15.0.8 or earlier. Merging to `dev` is not releasing: a push to `dev` publishes a
Docker Hub image, but `origin/master` and its tags are what operators install. 15.0.9 was released
on 2026-10-21 (#8598 merged as `c6a0d8ed`, tag `v15.0.9`; its tree is `dev` `4bca2ac2`'s), so
every entry merged before then is `released 15.0.9`. The figures that follow are as they stood
before the release. On 2026-10-01 `origin/master` is **515
commits (89 first-parent merges) behind `origin/dev` (`50bc1084`) and 0 ahead**
(`git -C externals/cgm-remote-monitor-official rev-list --count official/master..official/dev`),
and the release PR #8598 (`dev` → `master`) is open at `50bc1084`, approved by the maintainer
(2026-09-26 00:39Z, at `e3adc91d`; reviewDecision APPROVED), mergeable, with 27 checks passed and 3 skipped.

| question | answer, 2026-10-01 (`origin/dev` `50bc1084`) | reproduce with |
|---|---|---|
| How many §1 defects are there, and how many reach an operator on 15.0.8? | **2026-10-26**, by `node tools/queue/gates/register-exposure-legend.js` on this file (§1 status words, 146 cells): 26 open, 2 fixed on an unmerged branch, 23 merged to `dev` and in no release (`partly merged` counted as merged), 91 released, 4 invalid or closed; BF-193 to BF-199 were filed that day, and BF-193 was fixed on a local branch. The figures that follow are earlier. **130** §1 defects (every §1 entry except BF-12, invalid, BF-41, closed, BF-71, closed as working as intended, and BF-175, closed 2026-10-25 as not a defect): **31 open, 90 released in 15.0.9 (merged before 2026-10-21), 1 partly released (BF-07), 6 merged to `dev` on 2026-10-25 and in no release (BF-09, BF-157, BF-172, BF-173, BF-174 and BF-163, through #8797, #8827, #8819, #8825, #8826 and #8835), 3 fixed on unmerged branches** (BF-52, BF-156, BF-161). Later on 2026-10-25 BF-186, BF-187, BF-188, BF-190 and BF-191 were filed in §1 and BF-189 and BF-192 in §1b, and BF-137 was merged to `dev` through #8837; the counts in this cell were not re-graded for them. On 2026-10-25 BF-180, BF-181, BF-183 and BF-184 were filed in §1 (BF-179 and BF-182 in §1b), and BF-175 was closed as not a defect; the 15.0.8 count below does not grade the four new entries. On 2026-10-21, after the release, BF-157 and BF-161 were fixed on local branches on `dev` `04d435eb`, and BF-175 was filed as a read-derived candidate from the BF-157 work. BF-173 and BF-174 were filed on 2026-10-21 from the check of the bolus calculator that followed PR #8819; both are on 15.0.8 and `dev`, and both are fixed on local branches, filed after the 15.0.9 readiness decision and not fixed in 15.0.9; both are named in its release notes as known issues (`9ed4a5441`). BF-172 was filed on 2026-10-21; it is on 15.0.8 and `dev`, and is a known issue of 15.0.9 by the maintainer's decision. BF-171 was filed on 2026-10-20 and merged the same day through #8815, and goes into 15.0.9. BF-170 was filed on 2026-10-18. BF-169 was filed on 2026-10-17. BF-168 merged on 2026-10-08 through #8807 and goes into 15.0.9. BF-127 merged on 2026-10-03 through #8802. BF-161 was filed on 2026-10-06, BF-163 to BF-166 and BF-168 on 2026-10-07 (BF-167 in §1b). BF-159 and BF-160 were filed on 2026-10-03, both after 15.0.9. BF-124 merged on 2026-10-03 through #8801. BF-157 was filed on 2026-10-03. BF-50 and BF-51 merged on 2026-10-02 through #8799, BF-94 on 2026-10-03 through #8800. BF-155 merged on 2026-10-02 through #8796. BF-154, BF-155 and BF-156 were filed on 2026-10-02. BF-73, BF-153 and BF-151 merged on 2026-10-02 through #8793, #8794 and #8795. BF-108 merged on 2026-10-01 through #8791 and BF-150 through #8790; BF-151 to BF-153 were filed that day. BF-148 and BF-149 were filed on 2026-09-30 from the review of #8788, and BF-148 merged the same day through it (merge `3014f883`). BF-147 was filed on 2026-09-27 from the 15.0.9 `npm audit` triage and merged the same day through #8786 (merge `7000eb18`). BF-142 merged on 2026-09-26 through #8783, and BF-146 with BF-133 through #8784 (merge `ce30a94d`). The twelve that were fixed on local branches (BF-80, BF-106, BF-121, BF-122, BF-123, BF-125, BF-128, BF-129, BF-135, BF-136, BF-138 and BF-139) merged on 2026-09-26 through PRs #8771 to #8777, #8779 and #8780. **118** reach an operator on 15.0.8 — BF-80, BF-106 and BF-142 exist only on `dev` (below) | `node tools/queue/gates/register-exposure-legend.js` (it counts BF-07 under open) |
| How much work is outstanding? | **51 ids not repaired** (2026-10-21: BF-157 and BF-161 fixed on local branches, BF-175 filed; 2026-10-25: BF-172 merged through #8819, so 50; BF-179 to BF-184 filed and BF-175 closed, so 55). **2026-10-25, later**, by `make queue-coverage`'s own classification of the status column (fixed on a local branch counts as repaired): §1 has 18 entries not repaired, against 31 before that day's second round of records, and §1b 28, against 30; BF-186 to BF-190 filed, and many entries fixed on unpushed 16.0.0 branches. The halves left on BF-122 (v1 deletes stay hard deletes), BF-125 (a failed call is retried) and BF-121 (the cases no key can separate) were decided as intended on 2026-09-26 | `make queue-coverage` (counts `partly merged` as not fixed and `partly fixed` as fixed) |

Three §1 entries are an overstatement to know about: BF-80 is a cost of BF-75's fix, BF-106 a
cost of BF-03's and BF-142 a cost of BF-117's, so each is present where its fix is (`dev`) and not
on 15.0.8. They are filed in §1 because they will ship to every operator with the next release
(BF-142 was deferred past 15.0.9 by the maintainer on 2026-09-26 and brought back into 15.0.9 the same day).

**Provenance.** Every status cell carries one marker, and the detail section says what was run
against which ref.

- **reproduced** — the defect was run: against a live instance, a booted app, a real `mongod`, or
  the shipping module executed directly, with a control where the claim is about access or
  severity. Reachability and severity stand as measured, on the refs named.
- **read-derived** — inferred from source, not run. Reachability and severity are hypotheses, a fix
  prescribed from reading is a proposal (marked **UNVERIFIED** in the detail), and the entry is a
  request to go and run it.

Where only part of a claim was run, the cell says which part.

**Mechanism, not recipe.** This repository is public. An entry that is live on 15.0.8 describes the
mechanism only; the working probes for BF-70, BF-72, BF-73, BF-75, BF-79 and BF-107 are held
outside version control, and no request, payload or pattern that would work against a deployed instance
belongs in this file.

**2026-11-01 merged-record update.** BF-227 adds the Pushover no-op callback
defect, fixed on dev by #8895 but still present on the latest release, 15.0.9.
#8896 is test-fixture/start-path comparison hygiene, tracked as
`RT-CI-FIXTURES-8896`, not another operator defect. Integrated dev `61eb3733`
has green CI; private BF-72/BF-161 integration and live pre-tag gates remain blocked.

**Allocating an id.** Read the highest `BF-` id in §1 and §1b at the moment you write the entry
and take the next one — never the id a brief or plan quoted, because concurrent sessions file here.
The highest id is BF-323 (2026-12-27, by grep of the §1 and §1b rows); the history of the allocations follows. On 2026-10-25 the highest was BF-192 (BF-192 filed by session f4 from its lanes' browser runs on `dev` `428b20b7`, measured also by session -f8; BF-191 filed by session f4 from its AndroidAPS-safety lane, reproduced on `dev` `b29f1bf7` and `v15.0.9` `c6a0d8ed`, mechanism only; BF-186 to BF-190 filed by session f4 from its second round of lanes on `dev` `b29f1bf7`: BF-186 from the record-identity lane's reading and test output, BF-187 reproduced on `dev` code, BF-188 from the cut-fixes lane's boot of a tree with no bundle, BF-189 from that lane's `test:affected` runs, BF-190 from the alarms lane's browser run; BF-179 to BF-184 reserved by session f4 and filed from its lanes on `dev` `b29f1bf7`, cut 3 and `v15.0.9`: BF-179 and BF-182 reproduced on cut 2 merged in `dev` and on cut 3, BF-180 and BF-181 from the BF-175 and BF-95 measurements, BF-183 read, not run, BF-184 from the API v3 contract lane's status probe; BF-185 from the resilience lane's smoke run, reproduced on `dev` `b29f1bf7` and by session -b7 on MongoDB 7.0; BF-178 (merged here from `records/bf178-2026-10-25`) from the hosted CI history of `dev`; BF-177 from the dependency refresh session's test run on `dev` `eb72a1d3`, a test that depends on the machine's time zone; BF-176 from a colleague's read of `package.json`, reproduced on cut 1 `806ff2f0` and not on `v15.0.9` `c6a0d8ed`, widened the same day to the undeclared `lodash`; BF-175 from the BF-157 fix work on `dev` `04d435eb`, read, not run; BF-173 and BF-174 from the check of the bolus calculator that followed PR #8819, reproduced in the headless client on `v15.0.8` `92d08342` and `dev` `4bca2ac2`; BF-172 from the check of PR #8819, reproduced on `v15.0.8` `92d08342` and `dev` `4bca2ac2`; BF-171 from the review of PR #8815, reproduced on `v15.0.8` `92d08342`, `dev` `fade2299` and the PR head `93a74ce5`; BF-170 from the write-contract note's candidate C1, re-measured by the record-identity lab on `v15.0.8` `92d08342` and `dev` `fade2299`; BF-169 from the check of the Loop maintainers' `identifier` proposal against API v3 on `v15.0.8` and `dev` `fade2299`; BF-168 from session -96's reproduction of a user's report of the context chart on `dev` `43289dde`; BF-164 to BF-166 from session -69's WRITE-CONTRACT write matrix on `dev` `43289dde`; BF-167 from its seam propagation rehearsal; BF-163 from the `npm audit` on `dev` `43289dde`; BF-162 from the 2026-10-06 re-measured `npm audit`; BF-161 from run 021's `npm audit` on `dev` `1ad03e29`; BF-159 and BF-160 from the BF-124 and BF-127 browser runs; BF-158 from the BF-127 fix work's full-suite run; BF-157 from the BF-124 fix work; BF-156 from the BF-46 documentation work; BF-155 from the review of the BF-72 branch; BF-154 from the 2026-10-02 audit of dev 25fc41d9; BF-150 from PR #8790; BF-151 to BF-153 from that day's triage of private reports and new dependency advisories; BF-148 and BF-149 filed on 2026-09-30 from the review of PR #8788; BF-147 filed on 2026-09-27 from the 15.0.9 `npm audit` triage; BF-146 filed on 2026-09-26 from RC run 019's trace; BF-145 from the BF-142 fix work; BF-143 and BF-144 from PR #8781; BF-141 and BF-142 from the review of PR #8778; BF-140 from the PR itself; BF-136 to BF-139 from the maintainer's decisions), so the next free id was BF-193; on 2026-10-26 BF-193 was filed from a read-only compatibility audit of `dev` `47723cda`, read, not run, so the next free id was BF-194; on 2026-10-26 BF-194 was filed from the client replay of integration record R15 (reproduced on `v15.0.9` and `dev` `47723cda`), so the next free id was BF-195; on 2026-10-26 BF-195 was allocated by session -66 and filed from the Q1b study (reproduced on `dev` `47723cda` and lab branch `lab/q1b-null-removes` `63c33a0e`), so the next free id was BF-196; on 2026-10-26 BF-196 to BF-199 were filed by session -b7 from the route audit for cgm-remote-monitor PR #8858 (branch `d46ef808`: BF-196, BF-197 and BF-199 reproduced there, BF-198 read; all four read on `v15.0.9`), so the next free id was BF-200; on 2026-10-27 BF-200 was allocated by session -ee and filed by session -2e from the next-gen lane's route census (reproduced on `dev` `2dc0c1bc`, not affected on `v15.0.9` `c6a0d8ed`), so the next free id was BF-201; on 2026-10-27 BF-201 was filed by session -e4 from the development-watch test's ENOSPC failure (measured on `dev` `2dc0c1bc`; the same configuration is on `v15.0.9`), so the next free id was BF-202; on 2026-10-27 BF-202 was filed by session -e4 from CI runs on #8866 and #8867 (MongoDB 8.0's refusal to start on Linux 6.19, logged on run 40557880084), so the next free id was BF-203; on 2026-10-27 BF-203 was filed by session -e4 from session -a7's tsserver measurement, re-measured on `dev` `9668b179`, so the next free id was BF-204; on 2026-10-27 BF-204, BF-205 and BF-206 were filed by session -4f from session -65's ST-VIEWS census on `dev` `db3b9e4e` (reproduced in part; read-derived consequences marked), so the next free id was BF-207; on 2026-10-27 BF-207 was filed by session -4f from the same census, with the intended behaviour decided by the maintainer in session -65 (relayed), so the next free id was BF-208; on 2026-10-27 BF-208 was filed by session -4f from the write-contract matrix's new delete forms, so the next free id was BF-209; on 2026-10-29 BF-209 was filed by session -a5 from session -4f's slice 6 dedupe gate (reproduced on `feat/write-intent` `0671b430` and `v15.0.9` `c6a0d8ed`), so the next free id was BF-210; on 2026-10-29 BF-210 was filed by session -a5 from the same gate (reproduced on `0671b430` and `v15.0.9`), so the next free id was BF-211; on 2026-10-29 BF-211 was filed by session -a5 from the cache-value lab (`tools/lab/cache-value`, reproduced on `dev` `e1f7ac41`; the same code read on `v15.0.9`), so the next free id was BF-212; on 2026-10-29 BF-212 was filed by the records accuracy pass (branch `records/accuracy-2026-10-29`) from the chart-drag split probe (crm `probe/split-ident-2026-10-29` `95570d41`, local, reproduced on `dev` `e1f7ac41` with a control; the same code read on `v15.0.9`, not run), so the next free id was BF-213; on 2026-10-30 BF-213 to BF-216 were filed by session -49: BF-213 from the ST-VIEWS replay lab (reproduced on a corpus export on `dev` `991b0654` + #8875, cause read), BF-214 from session -7d's cache catch-up lab (measured on `dev` `991b0654`), BF-215 and BF-216 from session -4f's QC-MATRIX-IDFMT cells (measured on `dev` `991b0654`), so the next free id was BF-217; on 2026-10-30 BF-217 was filed by session -49 from the BF-213 fix work (reproduced by a unit test on `dev` `991b0654`), so the next free id was BF-218; on 2026-10-30 BF-218 to BF-220 were filed by session -49: BF-218 from session -4f's trace of #8874's CI flake, BF-219 and BF-220 from the ID-BATCH reply lab (`tools/lab/id-batch-replies`, synthetic data), so the next free id was BF-221; on 2026-10-30 BF-221 was filed by session -49 from session -7d's journey-lab reproduction (measured on `dev` `305a6533` and #8874 `7463e76d`), so the next free id was BF-222; on 2026-10-30 BF-222 was filed by session -49 from session -7d's cache lab round 3 (measured on #8874 `7463e76d`; the same code on `dev` `368e6c23` and `v15.0.9`, read), so the next free id was BF-223; on 2026-10-31 BF-223 was filed by session -d1 from the UI-STALE-SECRET-HASH fix work (reproduced by a browser test on `dev` `368e6c23`; the same order read on `v15.0.9`), so the next free id was BF-224; on 2026-10-31 BF-224 was filed by session -d1 from session -81's release 2 probe, reproduced over HTTP on `dev` `37b2280f`, `v15.0.9` and `f5bd2642`, so the next free id was BF-225; on 2026-10-31 BF-225 was filed by session -4e from the 15.0.9-to-#8879 compatibility matrix measurement (bisected to `cf3d4b8f`, #8877), so the next free id was BF-226; on 2026-10-31 BF-226 was filed by session -d1 from the cache catch-up lab (reproduced on `dev` `604de1cb`, `368e6c23` and `v15.0.9`), so the next free id was BF-227; on 2026-11-01 BF-227 was filed from the Pushover callback fix (#8895, merged), so the next free id was BF-228; on 2026-11-10 BF-228 was filed by the M6b coordinator from the MT-KEY-RETENTION lane (reproduced natively on the #8898 preview head `dc795bd1`, PostgreSQL 16; not on any release), so the next free id was BF-229; on 2026-11-10 BF-229 was filed from the M6b follow-ups lane (reproduced on the #8898 preview head `b70ad83f`, PostgreSQL 16; not on any release), so the next free id was BF-230; on 2026-11-10 BF-230 was filed from the admin-lifecycle lane (reproduced natively on a lane head based on the #8898 preview head `b70ad83f`; not on any release), so the next free id was BF-231; on 2026-11-10 BF-231 was filed from the consumer-refusal lane (reproduced on the #8898 preview head `b70ad83f`; not on any release), so the next free id was BF-232; on 2026-11-10 BF-232 was filed from the consumer-refusal lane (read-derived on the #8898 preview; not on any release), so the next free id was BF-233; on 2026-11-10 BF-233 was filed from the realtime perf lane (reproduced on the #8898 preview lane heads `cb1b751d` and `6f31c94b`; not on any release), so the next free id was BF-234; on 2026-11-11 BF-234 and BF-235 were filed from the registry completion lane (preview only; original provisioning mechanism read-derived with a native repair-ablation, persisted display-settings mismatch reproduced), so the next free id was BF-236; on 2026-11-12 BF-236 and BF-237 were filed by the M7 coordinator from reproduced preview cache-freshness and constructor-snapshot failures (not in a release), so the next free id was BF-238; on 2026-11-12 BF-238 was filed by the M7 coordinator from reproduced evaluator scheduling refusal on the unreleased preview, so the next free id was BF-239; on 2026-11-12 BF-239 was filed from reproduced early accepted alarm repeats across model unavailability and BF-240 from the empty-registry inspection DTO refusal (both unreleased preview), so the next free id was BF-241; on 2026-11-21 BF-241 to BF-245 were filed from the request-body limit lane (BF-241, BF-242, BF-243 and BF-245 reproduced over HTTP by `tests/api.body-limits.test.js` on `dev` `79144cbd0`, read on `v15.0.9` `c6a0d8ed`; BF-244 read-derived), so the next free id was BF-246; on 2026-11-22 BF-246 was filed from the #8898 evaluator round's CPU profile (INC-E2; reproduced on the multitenant evaluator, and by a read-count instrument on `dev` `79144cbd0` and `v15.0.9` `c6a0d8ed`), so the next free id was BF-247. On 2026-11-23 BF-247 was filed for the shared loader's callback-order dependence, reproduced on v15.0.9 and official/dev. On 2026-11-24 BF-248 was filed for API v3 history continuation at a split page boundary, reproduced on official/dev and both multitenant layouts. BF-249 to BF-257 are filed in their rows. On 2026-12-16 BF-258 and BF-259 were filed from private reports, and BF-260 from CodeQL alert #190, reproduced in a private lab on `dev` `f3a36584d` and `v15.0.9` `c6a0d8ed`. On 2026-12-17 BF-261 was filed for the Docker image's browser bundle ignoring `.browserslistrc`, reproduced on the published `15.0.9` image and `official/dev` `85ae1bf4d`. On 2026-12-17 BF-262 was filed for the multitenant page server rendering with a deployment theme instead of the tenant's display settings, reproduced at the template level on `3f66c984d`. On 2026-12-18 BF-264 to BF-273 were filed from the RC 16.0.0 single-site and security reviews of `official/dev` `8921ebaa2` (BF-264 and BF-265 reproduced side by side with `v15.0.9`; BF-266 reproduced; BF-267 reproduced in part; BF-268 to BF-273 read-derived), and BF-263's scope was widened in place. The next free id was BF-274; BF-274 to BF-276 are filed in their rows. On 2026-12-20 BF-277 to BF-282 were filed from the nightscout-connect 0.1.1 lane and the hosting operations session's findings (BF-277 reproduced against a fake Dexcom on `v15.0.9`; BF-278 reproduced in a synthetic lab against the connector; BF-282 reproduced by unit tests; BF-279 and BF-280 read-derived and covered by the fixes' tests; BF-281 reported by its contributor). On 2026-12-21 BF-283 to BF-294 were filed from the RC 16.0.0 security triage and its verification (`official/dev` `813db2c64`, Node 22.24.0, MongoDB 8.0.40: BF-283 to BF-285, BF-287 and BF-288 reproduced end to end or at unit level, BF-286 reproduced in mongod, BF-289 and BF-290 read-derived; BF-291 to BF-294 are advisory fixes already on `dev` that had no row). On 2026-12-21 BF-295 was filed from the adversarial verification of the crash lane (reproduced end to end on `official/dev` `813db2c64` and the lane branch `951dddc2d`; `v15.0.9` read-derived). On 2026-12-22 BF-296 and BF-297 were filed from the reviews of PR #9027 (BF-296 reproduced at loader level on its head `e41ee107c`; BF-297 reproduced in part, the rest read-derived). On 2026-12-25 BF-298 and BF-299 were filed from PRs #9031 and #9032 (reproduced at module level on `official/dev` `813db2c64` and `v15.0.9`). The next free id is BF-300. BF-82, BF-83 and BF-84 are reserved for three connection-pooler
defects on the unmerged seam branch
([pgbouncer-tenant-binding](../../60-research/tenancy/pgbouncer-tenant-binding-2026-09-15.md)),
which belong in §1b and are not yet filed.

**Table format, because gates parse it.** `tools/queue/gates/register-queue-coverage.js`,
`register-exposure-legend.js`, `register-rows-vs-details.js` and `tools/queue/verification-record.py`
read these tables. Keep the column order. Start the status cell with the status word (bold is
fine). Escape a literal pipe inside any cell as `\|`. Give every row a `### BF-nn` detail section
and every detail section a row. Do not use the words `open` or `merged` in a status cell whose
status is something else — the exposure gate matches words.

**Audit coverage — `lib/` eslint suppressions.** All 45 suppressions under `lib/` were audited
against the line they suppress; five defects were found (BF-35 to BF-39) and the other 40 are what
they claim. Suppressions outside `lib/` (the client bundle, `tests/`) are not audited.

| rule suppressed | sites | defects found |
|---|---:|---:|
| `security/detect-object-injection` | 34 | 2 — BF-35, BF-36 |
| `no-useless-escape` | 2 | 3 — BF-37, BF-38, BF-39 |
| `no-cond-assign` | 3 | 0 |
| `security/detect-non-literal-fs-filename` | 3 | 0 |
| `no-fallthrough`, `no-unused-vars`, `detect-possible-timing-attacks`, `detect-non-literal-regexp` | 3 | 0 |

---

## 1. Register

| id | defect | where | severity | tenancy-independent | status |
|---|---|---|---|---|---|
| **BF-01** | `GET /api/v1/count/entries/where` silently matches nothing | `lib/server/aggregate.js:21` | **high** — wrong answer, HTTP 200 | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8738, merge `d3358e91`; `bf/reads` `4772b983`); reproduced live; `count/treatments/where` was affected too |
| **BF-02** | `insulin`/`carbs` query bounds truncated by `parseInt` | `lib/server/treatments.js:259-266` | **high** — wrong answer, HTTP 200 | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8737, merge `025f1310`; T0.5, `bf/coercion` `f829ea11`) |
| **BF-03** | Numeric filters on `devicestatus`, `activity`, `food`, `profile` match nothing | `lib/server/query.js` walker, per-collection | **high** — wrong answer, HTTP 200 | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 for `devicestatus` and `profile` (PR #8737, merge `025f1310`; T0.5, `bf/coercion` `f829ea11`); `food` and `activity` are not affected as stated, see detail; the fix costs `activity` its numeric `date` filter (BF-106) |
| **BF-11** | `treatments.duration` and `rate` have no walker entry — temp-basal filters match nothing | `lib/server/treatments.js:259-266` | **high** — wrong answer, HTTP 200 | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8737, merge `025f1310`; T0.5, `bf/coercion` `f829ea11`); reproduced against a real `mongod` |
| **BF-12** | ~~`entries.rawbg` is coerced but is not in the model~~ — **does not reproduce**; the walker entry is `rssi`, which *is* in the model | `lib/server/entries.js:186` | none — not a defect | n/a | **closed 2026-09-15, invalid** |
| **BF-13** | API v3 `skip`/`limit` paging silently loses and duplicates documents when the whole sort chain ties | `lib/api3/generic/search/input.js` `parseSort` | **high** — silent data loss on a read | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8738, merge `d3358e91`; `bf/reads` `5a5269a3`); reproduced through the v3 HTTP path |
| **BF-14** | API v1 `?count=0` (and `-3`, `1e2`) reaches the driver unvalidated — `.limit(0)` means *unbounded* | `lib/server/entries.js:56` + 4 siblings | **high** — on PostgreSQL an empty `200` on a glucose read; unbounded read on MongoDB | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8738, merge `d3358e91`; `bf/reads` `06b133a7`; rule amended by PR #8748, merge `42c5e21e`, and PR #8761, merge `f1591069`); reproduced live; **v3's own validation is defective — see BF-33** |
| **BF-15** | API v3 `?fields=<dotted.path>` returns an empty document with HTTP 200 | `lib/api3/shared/fieldsProjector.js` `applyProjection` | **medium** — silently empty response to a valid request | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8738, merge `d3358e91`; `bf/reads` `12207df3`); reproduced live |
| **BF-16** | Food quick-pick `hidden` filter compares to the **string** `'false'`; the field has no declared type and its stored type depends on the request's content type. The built-in editor is not affected: it re-sorts numerically itself and does not use the endpoint | `lib/server/food.js` `listquickpicks` + `lib/food/food.js:69` `restoreBoolValue` | **medium** — a JSON writer's quick picks vanish from `/api/v1/food/quickpicks`, which has no in-tree consumer; `restoreBoolValue` un-hides a boolean-hidden pick in the editor | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8735, merge `ff0d506c`; `bf/food` `73495331`); reproduced live, both spellings written over HTTP |
| **BF-35** | The bolus calculator's quick-pick chooser builds its `<option>` list from the **whole food collection** but resolves the selection against the **filtered** quick-pick array. Picking one quick pick loads a different one's foods; the last entry throws; plain foods appear in the chooser | `lib/client/boluscalc.js` `loadFoodQuickpicks` | **high** — the carbs that reach the insulin calculation come from a record the user did not choose, with no error shown. Regression from `3457de5b` (2017) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8735, merge `ff0d506c`; `bf/food` `73495331`, found during BF-16); reproduced in jsdom, ablated six ways |
| **BF-17** | Editing a subject through the stock admin UI **persists the API access token in plaintext**, into a field the server otherwise only derives | `lib/authorization/endpoints.js:38-42` + `lib/admin_plugins/subjects.js:43` + `lib/authorization/storage.js` `save` | **high** — turns read access to the database into API access; no key required | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-24 (PR #8754, merge `4f705217`, head `bae655a0`) — fixed 2026-09-15 in `bf/auth` `64db1f35`, carried by `bf2/auth-hardening`; reproduced live; **existing rows still hold tokens, see the report** |
| **BF-28** | `insulinage`'s URGENT branch is unreachable — it compares against `insulinInfo.urgent`, which is never assigned, where all three sibling plugins use `prefs.urgent`. "Insulin reservoir change overdue!" can never fire, **and the reported level stays WARN for as long as the reservoir is overdue** | `lib/plugins/insulinage.js:92` | **medium** — a site-change reminder that silently never arrives, and a severity that is wrong the whole time | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8739, merge `7a5561f4`; `bf/alarms` `8714093b`) |
| **BF-29** | An unknown name in `ENABLE` is **silently ignored** — matching is against `plugin.name` (`bwp`, `cage`, `iage`, `sage`, `bage`, **`basal`** — six), not the file name. An operator who writes `ENABLE=cannulaage` gets no plugin and no warning | `lib/plugins/index.js:140` | **medium** — an operator believes an alarm plugin is on when it is off | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8739, merge `7a5561f4`; `bf/alarms` `99e46a52`) |
| **BF-30** | The auth-failure delay is keyed on a client-controlled value, so brute-force throttling never engages | `lib/authorization/delaylist.js` + the un-whitelisted `forwarded-for` call in `lib/authorization/index.js:9-12` (**not** `TRUST_PROXY`, which does not exist on `dev`) | **high** — restores unthrottled guessing against `API_SECRET` and tokens | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-24 (PR #8754, merge `4f705217`, head `bae655a0`) — fixed 2026-09-15 in `bf/auth` `a26ba416`, carried by `bf2/auth-hardening`; reproduced live; keying on the credential alone was measured to be a regression, see detail. The address key protects only once `TRUST_PROXY` is set; unset, the behaviour is 15.0.8's, with a boot warning |
| **BF-31** | A Google Home **or Alexa** request re-points the shared `language` instance and `moment`'s global locale **for the whole process**, until something changes it back. It does *not* change alarm text (measured 2026-09-15): the catalogue is read once at boot and never reloaded | `lib/api/googlehome/index.js:27` **and `lib/api/alexa/index.js:28`** + the one `language` instance at `lib/server/server.js:34` | **low–medium** — gated on the assistant plugin being enabled; reaches the assistant's own answers, not alarm text | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8739, merge `7a5561f4`; `bf/alarms` `5dcf783f`); reproduced |
| **BF-32** | Query coercion was applied to operands that are not field values, so `find[sgv][$exists]=true` became `{$exists: NaN}` and `find[notes][$regex]=ab` became `{$regex: NaN}`. `{$exists: NaN}` is read by MongoDB as **true**, so `$exists=true` answers correctly by accident; what the coercion does on the ten walker fields is turn a `$regex` into a **server error**. The residual `$exists=false` defect that survives the fix is **BF-40** | `lib/server/query.js` `walk_prop` | low — a 500 on `$regex`, not a wrong answer on `$exists` (measured against seven live `mongod` instances) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8737, merge `025f1310`; `bf/coercion` `f829ea11`, found during T0.5); reproduced against seven live `mongod` instances: `$exists=true` was not inverted, see detail and BF-40 |
| **BF-33** | API v3 `?limit=0x10` passes the `API3_MAX_LIMIT` check as 16 and reaches the driver as `.limit(0)` — *no limit*; `?limit=1e2` returns one document | `lib/api3/generic/collection.js` `parseLimit` | **high** — unbounded read, HTTP 200, and the ceiling that exists to prevent it is bypassed | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8738, merge `d3358e91`; `bf/reads` `2ecfeb53`); found while fixing BF-14, reproduced live |
| **BF-34** | `backoff()` merges its options as `{ ...config, ...defaults }`, so **every value any caller passes is discarded**. All five vendor sources configure a 2.5-minute retry interval and every one of them gets the 256 ms default — 586× faster — and `use_random_slot` is forced `false`, so a pool that fails together retries in exact lockstep | `nightscout-connect` `lib/backoff.js` | **high** — a vendor that is refusing requests gets hammered by every account at once, which is when it can least afford it | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 into Nightscout `dev` through the connector pin (PR #8752 onward); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`). Fix `c1cce2a` (found during T0.4), connector PR #68 (`3f73288`). On the pre-`dev` base `b77e5bb`, 100 actors delivered the same 800 requests across 3 s before and 67 s after |
| **BF-36** | The client's delta merge captured the cached array's length once and then spliced that array, so a `remove` followed by an item matching nothing read past the end and threw. The throw escapes into `dataUpdate`, which has no `try`/`catch` — the page stops advancing until reloaded | `lib/client/receiveddata.js` `mergeTreatmentUpdate` | **medium** — availability, not a wrong reading: the time-ago watchdog is on its own timer and still marks the page stale | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8734, merge `fdd08706`; `bf/merge` `b06c6faf`, found by auditing the suppressions after BF-35); reproduced directly, ablated against the shipped shape |
| **BF-37** | `queryParms()` reads `[1]` of each `key=value` split without checking one exists, so a valueless parameter — `?debug`, a trailing `&`, `&&`, a lone `?` — throws. It is the **first statement of `client.init`**, so the page stops loading with nothing on screen but the loading message | `lib/client/browser-utils.js` `queryParms` | **medium–high** — total, silent failure to load, on a URL shape anyone can produce | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8736, merge `2e94de1b`; `bf/parms` `522c6ffb`, suppression audit); reproduced directly |
| **BF-38** | Translation substitution loops forwards over `%1`…`%n`; `%1` is a prefix of `%10`, so the first pass rewrites the `%1` inside `%10` and leaves a stray `0`. Same prefix-order trap as sorting a text `position` | `lib/language.js` `translate` | low — **latent**: no shipped catalogue uses more than `%3` | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8736, merge `2e94de1b`; `bf/parms` `c9a7a21c`, suppression audit); reproduced directly |
| **BF-39** | `queryParms()` replaced `_` with a space, corrupting every access token whose subject name contains one. **Measured to have no live effect**: `findSubject` matches on the last `-`-separated segment and ignores the abbreviated name the corruption lands in | `lib/client/browser-utils.js` `queryParms` | low — a real corruption absorbed by a leniency nobody chose | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8736, merge `2e94de1b`; `bf/parms` `eb0bc918`); **reproduced against a live instance**, both spellings authorise |
| **BF-04** | API v1 has no operator allowlist — filter pass-through reaches the driver. **`$where` executes on the driver**: measured, a caller-supplied `$where` reaches `mongod` unchanged on `origin/dev` `a8888f0d` and `mongod` runs it, on a route `AUTH_DEFAULT_ROLES=readable` opens without a token | `lib/server/query.js:157` | **high** — server-side JavaScript execution, plus ReDoS / full-scan exposure | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8743, merge `1a36f023`; `bf/operators` `3e8ce695` + `71506cf8`); reproduced against `mongod 7.0` before and after. Does not close the NoSQL-injection advisory: see BF-71 and BF-72 |
| **BF-05** | Unguarded `console.log` of every count query on the request path | `lib/server/aggregate.js:30-31` | **medium** — log noise, filter contents to stdout | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8738, merge `d3358e91`; `bf/reads` `3b588098`) — deleted, not gated; the module has no `env` handle |
| **BF-06** | `/api/v1/entries?count=10` costs 42× a typed read | `lib/server/cache.js:73-76` | medium — CPU | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-20 (PR #8740, merge `49f562d8`; T0.2, `bf/cache` `ddcdb1a8`); 0.837 → 0.025 ms, response asserted identical over HTTP |
| **BF-07** | `cache.insertData` JSON round-trips the whole retained array | `lib/server/cache.js:81` | medium — 65 % of the load cycle | yes | **partly released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); partly merged 2026-09-20 (PR #8740, merge `49f562d8`; T0.3, `bf/cache` `4f86bab1`); 3.75 → 2.66 ms per cycle — **devicestatus keeps its clone on purpose, see detail** **2026-10-25 (test gap, not a defect):** the fix's caller is not pinned by a test; reported by -f8: reverting `getDataRef` to `getData` in `lib/api/entries/index.js` on cut 3 `200c1361` stays green (124 passing), while a spy shows the call does change. |
| **BF-08** | `nightscout-connect` actors have no start jitter — a pool reaches the vendor inside one second on every restart. The aligned poll interval is not affected: all four drivers already jitter it by 18 s | `nightscout-connect` `lib/machines/cycle.js` `Init`, and `run()` | medium — thundering herd on restart | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 into Nightscout `dev` through the connector pin (PR #8752 onward); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`). Fix `c1cce2a` (T0.4), connector PR #68 (`3f73288`); measured at 400 actors on the pre-`dev` base `b77e5bb`, busiest second 400 → 15 |
| **BF-09** | Socket dedup uses truthiness, so a falsy value is skipped as a match key. The value at risk is not in `insulin` or `carbs`: in 277,690 corpus treatments `insulin` is never `0` (0 of 107,732) and `carbs` never (0 of 12,394). The field that actually carries the value is **`absolute`** — zero in 67,521 of 153,315, 44 % — which is the **zero temp basal**, the canonical AID suspend | `lib/server/websocket.js:538-566` on `v15.0.8`, `:618-638` on `dev` `ca6fcfaf` (the [storage seam interface](../tenancy/nightscout-storage-seam-interface-2026-09-14.md) §4.4 cites a stale `535-568`) | **medium** — a zero temp basal is the canonical AID suspend, not an edge case | yes | **merged 2026-10-25** (PR #8797, merge `ecf32222`, head `a4badcc6`, by AndyLow91; not in any release); fixed 2026-10-02 on branch `bf/socket-dedup-zero` (details at the end of this cell); **measured 2026-09-23** on `74fc6619` and `15.0.8` through the real socket path ([evidence](../../60-research/remedial/bf09-dedup-zero-measurement-2026-09-23.md)): treating zero as a real key value fixes 6 dedup cases (a dropped zero temp, cancel, 100 % temp, zero bolus and zero carbs) and changes no control; `bec641ca` was a rendering change and does not touch dedup. Awaiting the maintainer's choice among the options in the evidence **Decided 2026-10-02 (maintainer, relayed by session -d4):** confirm and adopt conditional handling of zero by field and type: a temp basal with 0 and a bolus with 0 are real values, `insulin: 0` on a carbs entry is not a match key. The fix: `bf/socket-dedup-zero` `7dff9f38` (one commit on `dev` `ca6fcfaf`, not pushed; queue `BFQ-09`): `percent`, `absolute` and `duration` treat 0 as a value matched exactly; `insulin` and `carbs` treat 0 as none, matching a stored 0 or absent amount and never a real one; `''`, `false` and `null` are still not keys. Evidence for the rule: AAPS NSClient v1 (3.4.2.6) sends `absolute` or `percent` on a temp with whole-minute `duration` (so a sub-minute temp has 0) and no zero filler; xDrip+ sends `insulin` and `carbs` on every record as filler; v1 storage strips zero `insulin`, `carbs` and `percent`. 22 new tests; with the old `websocket.js` 9 fail with the record dropped. Full suite 3556/0/4 (dev 3534/0/4). The AAPS v1 path is removed on AAPS master (30fe4591a7) but is in release 3.4.2.6. PR #8797 (2026-10-02). **Deferred until after 15.0.9 (maintainer, 2026-10-02):** small practical impact (that AAPS path, the standalone NSClient app xDrip+ broadcasts to, and the chart's drag-to-move; a temp is lost only when two temps with the same whole-minute duration start within 2 s; no field report). |
| **BF-10** | `mongod` fatal-asserts at Docker's default `nofile=1024`. **Not documentation-only**: `docker-compose.yml` ships at the repository root with a `mongo:` service and **no `ulimits:` block**, on `master` and `dev` alike (both `mongo:5.0.32`) | `docker-compose.yml` `mongo` service — a one-block code landing site in the file most self-hosters actually use; operator documentation second | medium — self-hosters in containers | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 (PR #8753, merge `3a38c6f2`: `ulimits` on the bundled compose file's `mongo` service); **reproduced 2026-09-21 on `mongod 7.0.43`** and 2026-09-22 with the shipped compose file, with the full fatal-assert trace; see detail |
| **BF-40** | `find[<field>][$exists]=false` returns the documents that **have** the field, on every field, on today's release; repaired on `bf/coercion`. MongoDB reads a non-numeric operand as **true**, so the string `"false"` and the `NaN` the old walker produced both mean *exists* | `lib/server/query.js` `walk_prop` / `lib/server/query-coercion.js` `isValueLeaf` (on `bf/coercion`) + `lib/server/query.js:288` | **medium** — inverted answer, HTTP 200, on a filter any client can send; **and it refutes BF-32's stated mechanism** | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8737, merge `025f1310`; `bf/coercion` `b7234753`); reproduced 2026-09-15 against seven live `mongod` instances (3.6.8 and 7.0.43), identical on all seven, and end to end after the fix |
| **BF-41** | ~~A reading timestamped ahead of the server clock silently disables both stale-data alarm paths, because `isStale()` compares a negative age against a positive threshold~~ — **does not reproduce as registered**. Through the shipping sandbox, `lib/sandbox.js` `lastEntry` has skipped every entry later than `sbx.time` since `556091bf` (2015, in every tag from 0.10.0), so the timeago plugin never sees a future reading. What does happen: an uploader clock running **ahead** delays the stale-data alarm by about the size of the skew (BF-95), and when no usable reading is loaded at all there is no alarm (not filed) | `lib/plugins/timeago.js:26` (`lastSGVEntry.mills >= sbx.time` early return) and `:97-98` (`isStale`), with `lib/client/index.js:918-919` and `lib/sandbox.js` `lastEntry` | none — not a defect as registered. The residual, an uploader clock running ahead delaying the stale-data alarm, is BF-95 | yes | **closed 2026-09-23, invalid** — does not reproduce as registered (reproduced-negative on `origin/dev` `74fc6619` and `15.0.8` `92d08342`, through the real sandbox with `tools/remedial/bf3/bf41-real-sandbox.js`, with a break-it that removes the `556091bf` filter and brings the symptom back; [evidence](../../60-research/remedial/bf41-future-reading-2026-09-23.md)). **Maintainer decision 2026-09-23**: closed as not reproducing (evidence §5, option 1), and no tolerance setting is added, because a tolerance would suppress a warning that fires today. The evidence §7 text ships as a 15.0.9 known issue. The queue gate `tools/queue/gates/timeago-future-reading.js` runs through the real sandbox since `b248bb73`: 8 checked / 0 failing on `a8888f0d` and `15.0.8`, and with `lastEntry`'s filter replaced by `return true` the four future-reading arms fail with the registered symptom while the controls stay green. The gate before `b248bb73` stubbed `sbx.lastSGVEntry` and was vacuous. The clock-ahead delay is BF-95; "no usable reading means no alarm" (evidence §3, F1/F2) is not filed |
| **BF-42** | `nightscout-connect` **v0.0.13** — the version `origin/master` pins, i.e. the one every current operator runs — writes vendor credentials, session tokens and patient glucose data to the runtime log **unconditionally**, with no setting that turns it off | `nightscout-connect` v0.0.13 (`b394411`): `index.js:54` (`console.log("INPUT PARAMS", spec, validated.config)` — every source, every boot, before any network call), `lib/outputs/internal.js:88`, `lib/sources/minimedcarelink/`, `dexcomshare.js`, `librelinkup.js`, `glooko`; reached via `origin/master:package.json` | **high** — credential disclosure to anywhere the log goes | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 into Nightscout `dev` through the connector pin (PR #8752, then PR #8759); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`). Fix: connector PR #64. `origin/master` (15.0.8) pins the v0.0.13 tag (`tools/queue/gates/connector-pin-exposure.js`, 2026-09-23). Source census of a `git archive` extraction (112 live `console.*` sites, 101 passing a non-literal argument); **not** run against a live vendor — see detail for the per-pin table |
| **BF-43** | `origin/master` forces `nightscout-connect` onto `axios` **1.16.0**, below the connector's own declared `^1.18.1`. `overrides` suppresses the `ERESOLVE` that would normally reject it, so the violation is silent | `origin/master:package.json` `overrides['nightscout-connect']`; the branches disagree four ways (`1.16.0` on master, `1.20.0` on dev and cuts 1-4, absent on cut 5) | **medium** — a silent constraint violation on the released artefact; no specific broken API identified | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-05 (PR #8565, merge `eedc9439`, a dependabot bump): `origin/dev`'s override is axios `1.20.0`, which satisfies the connector's `^1.18.1` at v0.0.13 and at `0.1.0`. `origin/master` is `1.16.0`: measured (`semver.satisfies('1.16.0','^1.18.1')` is `false`; master's lockfile confirms the override takes effect). Found by `tools/qc/connector-pin-agreement-gate.js` rule R5 |
| **BF-44** | `nightscout-connect`'s MiniMed CareLink source and the retired `minimed-connect-to-nightscout` derive a reading's **absolute time by different algorithms**, so the same reading is filed at a different instant across a cutover — breaking the `sysTime`+`type` dedup key and plotting the trace at the wrong time | `nightscout-connect` `lib/sources/minimedcarelink/index.js` `reassign_zone` (identity fallback when `lastConduitDateTime` is absent) vs `minimed-connect-to-nightscout/transform.js:41-85` `guessPumpOffset`/`parsePumpTime`. Present in **every** pin including v0.0.13 | **low** — the divergence needs readings from both paths, and the maintainer confirms (2026-09-22, operational knowledge) that legacy mmconnect does not work, so no cutover produces them. The connector-alone half — its identity fallback when `lastConduitDateTime` is absent — is not graded here and is worth measuring, because a *forward* shift would compound **BF-95** | yes | open — **reproduced**: both shipping implementations loaded side by side, three arms diverging by exactly the offset and two controls agreeing. The divergence is (pump offset − server timezone offset) whenever the payload timestamps carry no zone designator, which the retired package's own recorded payloads do not |
| **BF-45** | `setupMMConnect` starts the legacy MiniMed plugin whenever `MMCONNECT_*` is set, with **no check for `nightscout-connect`** — while `setupBridge` does stand down for Connect. An operator who follows ordinary staged-migration advice runs **both** ingestion paths at once | `lib/server/bootevent.js` `setupMMConnect`, on `origin/master` and `origin/dev`; compare `setupBridge` (`origin/dev:lib/server/bootevent.js:369`) | **low** — legacy mmconnect does not work (maintainer, 2026-09-22), so starting it alongside Connect produces failed logins, not double ingestion. Cut 4 removes the path | yes | open — both function bodies read in full on both refs; not run as a live double-ingestion |
| **BF-46** | **Eleven API v3 environment variables bypass `lib/server/env.js` and the settings layer entirely** and are absent from `README.md` (though `lib/api3/swagger.yaml`, served at `/api3-docs`, described them, with a `DEVICESTATUS` autoprune default of 60 that the code never had) — and one six-name family of them **irreversibly deletes stored documents** older than a configured age | on `dev` `ca6fcfaf`: `lib/api3/index.js:20-34` (`setENVTruthy` reads `process.env` directly, plus three Azure/lowercase spellings), `:66`, `:69-72`; `lib/api3/generic/collection.js:32`, `:137-169` (`API3_AUTOPRUNE_<COLLECTION>` for six registered collections; `deleteBefore = now − autoPruneDays×24h`, called **without `await`**) | **high** — an undocumented variable that deletes a person's glucose history, set by a spelling nobody can look up | yes | **merged 2026-10-26** (PR #8849, commit `1d63df57`, merge `3b2e1a68` at 12:43:22Z; the code half; the documentation half was released in 15.0.9; not in any release). **fixed 2026-10-25** (the code half) on local branch `bf/16.0.0-boot-resilience` `1d63df57` (head `0675e91e` after merging `dev` `428b20b7`, not pushed; session f4's resilience lane): `API3_SECURITY_ENABLE`, `API3_DEDUP_FALLBACK_ENABLED`, `API3_CREATED_AT_FALLBACK_ENABLED`, `API3_MAX_LIMIT`, the six `API3_AUTOPRUNE_<COLLECTION>` settings and `CI` are read in `env.js` into `env.api3` with the same parsing as before (values deliberately not trimmed), and `lib/api3` no longer reads `process.env`; `tests/env.api3.test.js` compares the old and new readings and is red with trimming added. The auto-prune deletion path is BF-156, fixed on the same branch. The documentation half was released in 15.0.9 (PR #8799, merge `f105f688`). History: measured by grep and by reading the call sites (`grep -c API3_ README.md` = 0 at filing); the deletion path was read, not executed. **Decided 2026-10-02 (maintainer, relayed by session -d4):** a known issue of 15.0.9, named in its release notes; documentation in 15.0.9, the code half after it. Queue `BFQ-46` |
| **BF-47** | Saving a subject or role through the stock admin UI **destroys every stored field the response did not carry**: `endpoints.js` returns a `pick()`ed object, the admin plugin `PUT`s that object straight back, and `storage.save()` does `replaceOne`. `notes`, `created_at` and anything a third-party tool stored are gone, silently. A code revert does not recover the data | `lib/authorization/endpoints.js:40` + `lib/admin_plugins/subjects.js` + `lib/authorization/storage.js` `save()`, on `origin/dev` today | **medium** — silent one-way data loss on an ordinary edit | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-24 (PR #8754, merge `4f705217`; the admin-page fix is `7103f657`) — derived from source on `origin/dev`; **not** reproduced against a deployment. **`bf/auth` narrows this rather than introducing it** — see detail. **Maintainer decision 2026-09-23**: the allow-list is intended. A corpus check found no published client that stores other subject fields; the one it found sends a misspelled field (BF-89). What remains on 15.0.8 (and on `dev` until `4f705217`) is the admin page, which fetches subjects without `notes` and `created_at` and saves the whole subject back, clearing both |
| **BF-48** | `lib/plugins/webhook.js` reads four configuration variables straight from `process.env` inside the plugin factory, bypassing `env.js`, the settings layer **and** `extendedSettings` — which `findExtendedSettings` would otherwise populate for it. They are in no documentation | `lib/plugins/webhook.js:36-39` | **medium** — undocumented and unconfigurable through any documented mechanism; under `multi` every tenant's webhook posts to the same host | yes | **merged 2026-10-26** (PR #8849, commit `8e4d30d3`, merge `3b2e1a68` at 12:43:22Z; the code half; the documentation half was released in 15.0.9; not in any release). **fixed 2026-10-25** (the code half) on local branch `bf/16.0.0-boot-resilience` `8e4d30d3` (head `0675e91e` after merging `dev` `428b20b7`, not pushed): `WEBHOOK_PROTOCOL`, `WEBHOOK_HOST`, `WEBHOOK_PORT` and `WEBHOOK_PATH` are read in `env.js` into `env.webhook` and passed to the plugins as `ctx.webhook`, with the same names and defaults as before; `tests/webhook.test.js` is red when the plugin reads the environment instead of its context. The documentation half was released in 15.0.9 (PR #8799, merge `f105f688`). History: found by grepping every `process.env` read in `lib/` and subtracting `env.js`; not run against a live instance. **Decided 2026-10-02 (maintainer, relayed by session -d4):** correct the information. Queue `BFQ-ENV` |
| **BF-49** | `SECURE_HSTS_HEADER_INCLUDESUBDOMAINS` has **two spellings**. `env.js` reads the un-underscored one; `lib/settings.js`'s own `nameFromKey` produces `SECURE_HSTS_HEADER_INCLUDE_SUBDOMAINS`, which is accepted, stored and read by **nothing**. Five keys in the settings dictionary are dead this way | `lib/settings.js:48` (and `:49` `secureHstsHeaderPreload`, plus `insecureUseHttp`, `secureHstsHeader`, `secureCsp`) vs `lib/server/env.js:89` and `lib/server/app.js:115` (on `dev` `ca6fcfaf`); `README.md:328` documents the working spelling | low — but a tenant-admin UI generated from the settings dictionary would offer five settings that do nothing, one of them a security header | yes | **partly merged 2026-10-26** (PR #8849, commit `8e3717e3`, merge `3b2e1a68` at 12:43:22Z; the start-up warning only; not in any release. Left for the maintainer: the alias and the five unread settings keys (#8849's open items)). **partly fixed 2026-10-25** on local branch `bf/16.0.0-boot-resilience` `8e3717e3` (head `0675e91e` after merging `dev` `428b20b7`, not pushed): start-up logs a warning naming the working setting `SECURE_HSTS_HEADER_INCLUDESUBDOMAINS` when the generated, unread spelling `SECURE_HSTS_HEADER_INCLUDE_SUBDOMAINS` is set; behaviour unchanged (`tests/env.test.js`, red with the check removed). Pending decisions: whether the underscored name becomes an alias (that would turn includeSubDomains on for sites that set it today; proposed: announce now, alias in a later major), and what to do with the five settings keys nothing reads, which are served to clients. The documentation half was released in 15.0.9 (PR #8799, merge `f105f688`). History: measured by grep over `lib/`, `views/` and `static/`: zero consumers. Queue `BFQ-ENV` |
| **BF-50** | `README.md` documents `MONGODB_COLLECTION` as a configuration variable. **Nothing reads it.** The code reads `ENTRIES_COLLECTION` or `MONGO_COLLECTION`. An operator who sets it gets the default and no error | `README.md:235`; `lib/server/env.js:155` (on `dev` `ca6fcfaf`) | low — documentation defect with no code landing site | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-02 (PR #8799, merge `f105f688`, head `e42144ff`). Was fixed on local branch `bf/config-docs-truth` `c102d98f` (five commits, one per id, on `dev` `ca6fcfaf`; documentation only, no `.js` change; full suite 3534/0/4; not pushed; queue `BFQ-46`/`BFQ-ENV`): README drops `MONGODB_COLLECTION` and documents `ENTRIES_COLLECTION` with its `MONGO_COLLECTION` alias; measured before: measured: the only occurrence of the string in the tree is the README line **Decided 2026-10-02 (maintainer, relayed by session -d4):** correct the information (queue `BFQ-ENV`). **Goes into 15.0.9 (maintainer, 2026-10-02; queue `BFQ-CONFIG-DOCS`).** |
| **BF-51** | `azuredeploy.json`'s `WEBSITE_NODE_DEFAULT_VERSION` **parameter is referenced nowhere in the template**, while the `appSettings` block hard-codes the literal `8.11.1`. No Azure operator's Node version is controlled by the field that appears to control it — and cut 1's change of that parameter's default therefore has no effect on a deployed site | `azuredeploy.json`, on `origin/master`, `origin/dev` and `origin/chore/retire-jsdom` alike | medium — a one-click deployment path whose runtime knob is inert | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-02 (PR #8799, merge `f105f688`, head `e42144ff`). Was fixed on local branch `bf/config-docs-truth` `c102d98f` (five commits, one per id, on `dev` `ca6fcfaf`; documentation only, no `.js` change; full suite 3534/0/4; not pushed; queue `BFQ-46`/`BFQ-ENV`): the template uses its `WEBSITE_NODE_DEFAULT_VERSION` parameter; measured before: measured by parsing the template and counting `parameters('WEBSITE_NODE_DEFAULT_VERSION')`: **0** on both refs. **Not** reproduced against a live Azure deployment, so *why deployments work today* is unanswered, not a finding **Decided 2026-10-02 (maintainer, relayed by session -d4):** correct the information (queue `BFQ-ENV`). **Goes into 15.0.9 (maintainer, 2026-10-02; queue `BFQ-CONFIG-DOCS`).** |
| **BF-52** | The four age plugins **grade the level on a threshold but request the notification only while the age is exactly at the threshold hour and within its first 20 minutes** (`age === threshold` and `minFractions <= 20`), at all three levels. The server evaluates about once a minute, so the request is made about 20 times in that window; it is lost only when the server does not evaluate at all during those minutes — a restart or deploy, a host that sleeps, a stalled data load — and nothing later asks, while the pill stays red | `lib/plugins/insulinage.js:92` and the same shape in `cannulaage`, `sensorage`, `batteryage` | **medium** — reproduced, and the maintainer decided (2026-09-23) that the reminder is to be sent once even if the window is missed, which makes the current behaviour a defect. Opt-in push only; the on-screen level is unaffected | yes | **fixed 2026-09-23** on local branch `bf3/age-push-once` `896629f8` (one commit on `origin/dev` `74fc6619`, not pushed): all four plugins, all three levels; the missed reminder is requested once. Reproduced red on dev and on 15.0.8 (`cage`, `sage`, `bage`; `iage` on 15.0.8 also has BF-28). Suite 2410/0/3 on Node 20 and 22; the break-it gives 17 red with the original symptom. One `sensorage` test expectation changed (it asserted the defect) and the README's alert entries changed. **Deferred** (maintainer, 2026-09-23): not in 15.0.9; it ships in a later release, paired with BF-92, and delivery after `requestNotify` through `pushnotify` and Pushover is to be measured first ([evidence](../../60-research/remedial/bf52-age-push-once-2026-09-23.md)) **2026-10-25:** stays blocked: the Pushover delivery measurement is still owed. Its BFQ-92 dependency is met on `bf/16.0.0-client-alarms`, and `bf3/age-push-once` `896629f8` merges cleanly onto it (alarms lane). |
| **BF-67** | An out-of-order alarm threshold is **silently rewritten to a neighbour ±1** and the only trace is a `console.warn` on the server. An operator who enters an mmol/L number into a mg/dL field — `BG_HIGH=14` — gets it stored as **181 mg/dL**: the alarm then fires at a number the person never chose, and nothing they can see says so | `lib/settings.js:302-324` `verifyThresholds`, called from `:298`; present on `origin/master` and `origin/dev` alike | **medium** — the guard itself is right and the silence is the defect. It is an alarm threshold for a person managing diabetes, so quietly correcting it is the wrong behaviour even when the correction is sensible | yes | open — **reproduced** in-process against the shipping `lib/settings.js` (unchanged from `v15.0.8` to `origin/dev` `74fc6619`) by `tools/queue/gates/threshold-silent-rewrite.js`: `BG_HIGH=14` is stored as 181, `BG_LOW=90` as 79, each with only `console.warn` lines; no client-side or on-screen surface reports the rewrite (grep over `lib/client/` and `views/` finds none). A `BG_LOW` of 3.9 is *not* rewritten — see BF-86 **Deferred until after 15.0.9 (maintainer, 2026-10-02):** the default is mg/dL, and mg/dL with thresholds entered in mmol/L is unlikely without the site being meant as mmol/L; stays a known issue. |
| **BF-69** | The Bolus Wizard's quick-pick chooser is **built exactly once, at client construction, from an empty sandbox, and is never rebuilt**. `lib/client/index.js:239` creates `client.sbx` with no data, `:323` constructs `boluscalc`, whose own init calls `loadFoodQuickpicks()` against `client.sbx.data.food` = `[]`; `:596` then REPLACES `client.sbx` on every data update and `:637` calls `boluscalc.updateVisualisations`, which does not rebuild the chooser. `loadFoodQuickpicks` has exactly ONE call site. The chooser therefore offers only "(none)" forever, for every operator, while *Add food from database* works because it reads `sbx.data.food` at click time | `lib/client/boluscalc.js` (single call site at init) + `lib/client/index.js:239,323,596,637` | **medium** — a documented feature is inert for everyone; no wrong number is shown, and the defect it masks (BF-35) is worse than itself | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 (PR #8756, merge `c11888ed`; branch `bf3/quickpick-rebuild` `83cfff14`, on top of #8735): the chooser is rebuilt when the drawer opens and only then, and its change handler is bound once. Suite 2394/0/3 on Node 20 and 22; BF-35's probes still pass; each pick enters its own carbs in a browser. The Bolus Wizard is shown only with `boluscalc` in `SHOW_PLUGINS` and to viewers who may create treatments. First found 2026-09-17 by the maintainer in a browser, reproduced on `a8888f0d` and `rc/2026-09-dev-cycle`. **Must not ship without `bf/food`** (#8735, in `dev` since 2026-09-20) — see detail. Food edits made after a page has loaded still do not reach it (BF-93) ([evidence](../../60-research/remedial/bf69-quickpick-rebuild-2026-09-23.md)). Ships in 15.0.9 (maintainer, 2026-09-23) |
| **BF-70** | `GET /api/v1/count/:storage/where` **took its aggregation pipeline from the URL**. `lib/server/aggregate.js` concatenated `opts.pipeline` — and `opts` is `req.query` — into the pipeline it ran, so a caller could add arbitrary **aggregation stages**, not merely filter operators, to a read, including stages that read collections the endpoint is not about | `lib/server/aggregate.js:21` (`opts.pipeline`), reached from `lib/api/entries/index.js:519` `count_records` | **high** — an oracle over any collection in the database, answered under HTTP 200, on the shipped default `AUTH_DEFAULT_ROLES=readable` which needs **no token**. write-capable stages are excluded only by the order in which the module assembles the pipeline, which nothing asserts | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8743, merge `1a36f023`; `bf/operators` `52b7b640`); **reproduced 2026-09-18** through the booted v1 app against `mongod 7.0`, unauthenticated, and the same probe returns 400 after the fix. **DISCLOSURE: see detail before writing this into anything public** |
| **BF-71** | `enforceDateFilter()` applies the default date window only when **neither** `query[dateField]` **nor** `query.dateString` is present, and the test on the second is a bare **presence check**. So any `dateString` key at all drops the 4-day default: `$ne`, `$exists`, `$gte`, `$regex` were each measured doing it. The window is a paging convenience — its own source comment is `// TODO: discuss/consensus on right value/ENV?` — and **not an access control** | `lib/server/query.js:98` (`!dateValue && !query.dateString`), default set at `:47-48` (`TWO_DAYS * 2`) | **low** — a correctness and consistency defect, **not a privilege boundary**. Measured: the allowlisted, documented `find[date][$gte]=0` returns the identical record set on the identical auth, and every form is **401 under `AUTH_DEFAULT_ROLES=denied`**. It grants a caller nothing they cannot already ask for | yes | **closed 2026-10-02 as invalid: working as intended** (maintainer): the default count and date window are bounds a query can remove or reset on demand. Found 2026-09-21. **Reproduced** on `dev` `59430336` through the booted v1 app against `mongod 7.0.43`, unauthenticated, *with its control in the same run*. The advisory calls this PoC its primary evidence and a full-history data dump; the outcome is real but the mechanism is not a bypass — see detail |
| **BF-72** | `$regex` on a field is in API v1's accept set **by design**, and reaches `mongod` as a caller-supplied pattern with **no anchoring, length or complexity bound**. `mongod`'s `$regex` backtracks, so a suitably constructed pattern turns a collection scan into minutes of database CPU for a single short request | `lib/server/query.js` operator allowlist (`$regex`/`$options` accepted on a field); any v1 read or `/api/v1/count/:storage/where`. A documented text-search affordance also depends on `$regex` | **high (availability)** — **unauthenticated on the shipped default `AUTH_DEFAULT_ROLES=readable`**, one request, no token, and Nightscout is a screen someone watches to decide about insulin. Not a data-exposure finding: the collections the scan reaches are already readable on that default | yes | **merged 2026-12-16** in [#8955](https://github.com/nightscout/cgm-remote-monitor/pull/8955) (`12b8c9737`): a 512-character cap on every pattern, a 5 s `maxTimeMS` on reads holding a regular expression (400 for a refused pattern, 503 at the limit), pattern screening, which [#8975](https://github.com/nightscout/cgm-remote-monitor/pull/8975) (`84577ecca`, 2026-12-16) turned on by default for API v1 and v3 (`QUERY_REGEX_REFUSE_UNSAFE=false` turns it off) and limited API v3 `$re` to documented text fields; Ruben Sutton's two commits kept with their authorship (series ends `eb7188dc4`). Not covered: deletes with a regular-expression filter. Not released: 15.0.9 is the shipping release. Found 2026-09-21. **Reproduced** on `dev` `59430336`, 20 000 seeded entries, `mongod 7.0.43`: control **22 ms**, three catastrophic-backtracking-class patterns **60 s / 65 s / 71 s**, stable across two runs. Unchanged by #8743 — the allowlist admits `$regex` deliberately. **Addendum 2026-10-01:** API v3 has the same class through its `re` filter operator, which writes the caller's pattern into `$regex` on a caller-named field (`lib/api3/generic/search/input.js`, `lib/api3/storage/mongoCollection/utils.js`), on `v15.0.8` and `dev` `50bc1084`; it needs a token, as all of API v3 does. Measured directly on `mongod 7.0.43`: one count over 20 000 documents holding backtracking-prone text, 49.6 s; the same pattern over short text, 9 ms. Reported to the project privately on 2026-09-28. **Deferred until after 15.0.9 (maintainer, 2026-10-02):** a fix adopting Ruben Sutton's commits is on local branch `bf/regex-limits` `d359f00b` (on `dev` `25fc41d9`, not pushed; queue `BFQ-72`). **2026-10-21:** fix shape decided by the maintainer; `bf/regex-limits` `1833ab00` (on `dev` `04d435eb`, full suite 3646/0/4) pushed by the maintainer to the advisory's private fork, no pull request open there yet; it is published with the release that carries it. **DISCLOSURE: see detail before writing this into anything public** **2026-10-25:** the fix is rebased onto `dev` `b29f1bf7` on the advisory's private fork (head `532d7d7a`). **Decision 2026-10-25 (maintainer):** 16.0.0 only, no 15.0.x backport. |
| **BF-73** | Express's `errorhandler` is mounted **unconditionally** — the `NODE_ENV === 'development'` guard around it is commented out — so any exception that escapes to express returns an HTML page carrying the error message and a `<ul id="stacktrace">` with **absolute server filesystem paths** and the internal call chain, on a production instance | `lib/server/app.js:388-391` on `origin/dev` and `v15.0.8`, `:343-346` on `v15.0.7` — identical on all three, long-standing, not a regression | **low-to-moderate** — paths and module layout, not data and not credentials, and it costs a write credential. It is filed because the **XSS hardening in 15.0.8 added an uncaught exception path that reaches it** (in `lib/server/purifier.js`), on v1, v3 and the socket alike | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-02 (PR #8793, merge `839a1565`, head `dc64e82d`). Found 2026-09-21 while measuring the purifier's bounds for the GHSA XSS pair. **Reproduced** on `dev` `59430336` against `mongod 7.0` — stack frames naming `lib/server/purifier.js` and the deployment's full directory path returned in the HTTP body. Not reachable from the unauthenticated read surface by any of seven malformed-query probes; those return handled JSON. **Addendum 2026-09-25:** a second route to the same kind of disclosure is reached by any read while MongoDB is unreachable: the JSON 500 body carries the database driver's error with its stack (measured on `v15.0.8` and on `bf/entries-unknown-id`, Node 22.23.2, MongoDB 7.0.43). **Addendum 2026-10-01:** reported to the project privately the same week. A malformed request body reaches the handler before any authorization check, so the stack and install paths are returned to an unauthenticated client under `AUTH_DEFAULT_ROLES=readable` and `denied` alike (measured on `v15.0.8` and `dev` `3014f883`, `NODE_ENV=production`). **Decided 2026-10-01 (maintainer): fixed for 15.0.9** (queue `BFQ-73`). The fix: `bf/production-error-handler` `dc64e82d` (one commit on `origin/dev` `50bc1084`, not pushed): outside `NODE_ENV=development`, including when it is unset, the final handler sends the status and a short message (the error's own only for a 4xx marked safe to show) without stack or paths, and logs the full error; 13 tests, the 4 that boot the app fail with `50bc1084`'s `app.js`; full suite 3502/0/3. **Left for a follow-up:** handlers that answer a database fault themselves (`sendJSONStatus(..., 'Mongo Error', err)` in the v1 entries, profile, food, activity, devicestatus and authorization endpoints, and the treatments `Query Error`) put the driver's error text in `description`, which with the database unreachable names its host and port; no stack. **DISCLOSURE: mechanism and remedy are public in the evidence doc, the trigger is not** |
| **BF-74** | `PURIFIED_COLLECTIONS` in the API v3 write purifier lists five collections and omits **`settings`**, which is the sixth enabled v3 collection. `POST /api/v3/settings` therefore stores free text **verbatim**, with no comment in the file saying why | `lib/api3/shared/writePurifier.js:3-9`; `settings` enabled at `lib/api3/index.js:67` | **low** — **no first-party render path exists**: no consumer of the v3 `settings` collection appears anywhere in `lib/client/`, `lib/report_plugins/` or `views/`. It is a storage bucket for third-party apps, which render it on their own terms | yes | **open, found 2026-09-21.** **Reproduced** end-to-end on all three of `v15.0.7`, `v15.0.8` and `dev` `59430336` with a real v3 JWT: `<img src=x onerror=…>` stored unchanged on every ref, while the same payload to `/api/v3/treatments` is sanitized on the two patched refs. **No fix proposed** — whether purification is correct for a UI-configuration collection, where entity re-encoding could corrupt stored values, is a decision and not an oversight to patch blind **2026-10-02 (maintainer):** draft README and swagger wording on `bf/config-docs-truth` (`e42144ff`): API v3 settings are stored as sent and are untrusted for display. Goes into 15.0.9 (queue `BFQ-CONFIG-DOCS`). **Documentation merged 2026-10-02** (PR #8799, merge `f105f688`); the rest stays open. |
| **BF-75** | `emitNotification()` in the `/alarm` Socket.IO namespace delivers with `self.namespace.emit(...)` — the **whole namespace**. Delivery is conditional on neither having sent `subscribe` nor being allowed to read. `subscribe` *does* resolve authorization and *does* compute `read` from `api:*:read`, then returns that boolean to the client and never uses it server-side. The main namespace already gets this right twelve hundred lines away, gating `dataUpdate` behind `socket.join('DataReceivers')` on the same permission | `lib/api3/alarmSocket.js:178` (the five emits), `:67` (`subscribe`), `:36` (connection accepted); contrast `lib/server/websocket.js:150` and `:791` | **high** — **CWE-862, a real authorization bypass**: an unauthenticated socket that never subscribed receives `notification`, `announcement`, `alarm`, `urgent_alarm` and `clear_alarm` — insulin doses, entering device, treatment notes and live BG — on an instance where `AUTH_DEFAULT_ROLES=denied` makes all four v1 read endpoints **401** to the same caller. On the shipped `readable` default the marginal content disclosure is **zero**, measured field by field against `treatments.json`/`entries.json`/`status.json`; what it adds there is real-time push. Proposed `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N` = **7.5** for the hardened case, 5.3 for the default | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-21 (PR #8745, merge `2b22c0ce`; `bf/alarm-socket-scope` measured at `012f1623`; origin's branch tip `a198e308` carries an integration merge of `dev` and was **not** re-measured). Filed as GHSA-8849-qjp5-vrrj, external report. **Reproduced** on **`v15.0.8` (= `origin/master`, what operators run) and `dev` `59430336`**, `mongod 7.0.43`, **both `AUTH_DEFAULT_ROLES=readable` and `AUTH_DEFAULT_ROLES=denied`**, all five event classes driven through the real plugin paths with the 401 control in the same run. **No shipped setting stops it** — `denied`, `AUTHENTICATION_PROMPT_ON_LOAD=true` and `ENABLE=` were each measured. **Fix shape decided 2026-09-21 by Ben West: shape B** — admit the socket to the delivery room at *connection* time when the deployment's anonymous default role already permits reading, and re-evaluate on `subscribe`; this closes the `denied` bypass identically to the stricter subscribe-and-entitled shape and changes nothing on the shipped `readable` default. **DISCLOSURE: the fix is public in `dev`, but the shipping release is still affected — see detail before writing this into anything public** |
| **BF-76** | The access-token branch of the same `subscribe` wires `socket.on('ack', …)` up with **no permission check**, while the web-client branch beside it checks `notifications:*:ack`. `resolveAccessToken` fails only for an unknown subject, so **any valid token of any role** reaches `ctx.notifications.ack(level, group, silenceTime, true)`, which silences the alarm for every viewer — and `silenceTime` comes straight from the caller with no upper bound | `lib/api3/alarmSocket.js:83` (unguarded) vs `:137-149` (guarded); `lib/notifications.js:172` (`alarm.silenceTime = time ? time : THIRTY_MINUTES`) | **moderate** — needs a credential, so not unauthenticated, but it is loss of the safety function this software exists to provide: indefinitely silencing a hypo alarm for everyone watching. `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:L/A:H` = **7.3** | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-21 (PR #8745, merge `2b22c0ce`; `bf/alarm-socket-scope`). Found while fixing BF-75; **not part of GHSA-8849 as filed**. **Reproduced** as a unit against `dev` `59430336`: a token holding only `api:*:read` reached the global ack; ablating the new guard reproduces it (`expected 1 to be 0`). Authorization fixed as a separate commit. **The silence duration is bounded on `dev` since 2026-12-16** ([#8976](https://github.com/nightscout/cgm-remote-monitor/pull/8976), merge `5e3b5bf3b`; read-derived on `official/dev` `7c1ba8c08`): `ackFromClient` refuses a duration above the alarm's configured maximum, and the HTTP ack, both alarm-socket ack paths and the Pushover callback go through it (`lib/notifications.js:307-309`). Not released: 15.0.9 still takes the caller's duration. This supersedes the earlier "deliberately unbounded for now" |
| **BF-77** | `TREATMENTS_AUTH=off` **silently suppresses the in-product "Nightscout readable by world" warning**, and it is the one configuration that most needs it. `lib/server/env.js` implements the deprecated setting by *appending* to the roles string, producing `readable careportal`; `lib/server/bootevent.js:149` decides whether to warn with an **exact string compare** against `'readable'`, which no longer matches. That configuration is world-readable *and* accepts anonymous treatment writes | `lib/server/bootevent.js:149` (`authDefaultRoles == 'readable'`) against `lib/server/env.js:187-190` on `v15.0.8`, `:195-198` on `dev` (the append). The two defect fragments are unchanged across those refs, verified fragment by fragment; the files otherwise differ (`bootevent.js` carries the debounce logging change, `env.js` the credential-coercion change) | **medium** — no new access is granted; what is lost is the only notice the operator gets, in the one case where both reads and writes are open to anyone with the URL. The warning fails open in exactly the case it exists for | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-21 (PR #8746, merge `74fc6619`; `bf/readable-warning` `74731433`, off `dev` `59430336`). **Reproduced** on **v15.0.8** and on `dev` `59430336`, `mongod 7.0`, three arms in one run through `GET /api/v2/adminnotifies` with an admin credential: default → `notifyCount` **1**, title *Nightscout readable by world* (**positive control**); `TREATMENTS_AUTH=off` → `notifyCount` **0** while anonymous read **200** and anonymous `POST /api/v1/treatments` **200, record stored**; `AUTH_DEFAULT_ROLES=denied` → `notifyCount` 0, correctly (**negative control**). The fix moves the decision into `worldReadableNotify(settings)` in `lib/server/bootevent.js` and asks role membership via a new `lib/authorization/defaultroles.js`, which `lib/authorization/index.js` now shares — the split is character-identical, so the auth path does not change. `readable careportal` gets its own wording, **approved by the maintainer 2026-09-21**; plain `readable` is unchanged byte for byte. 20-case `tests/bootevent-readable-warning.test.js`; **ablation** (original compare restored inside the same seam) goes red with the original symptom — 7 failing, **13 still green**, so the red is attributable. Suite 2311→**2331** passing / 3 pending / 0 failing. **Re-measured after the fix, all four arms:** `readable` → 1, text unchanged; `readable careportal` → **1**, wider text, anonymous `POST` still 200 (nothing about access changed); `denied` → 0; `denied careportal` → 0. BF-78 is not touched by this fix; BF-81 is the root both share |
| **BF-78** | The `careportal` default role is **inert unless reads are also open**, and fails silently. `lib/api/treatments/index.js:26` applies a router-wide `api.use(ctx.authorization.isPermitted('api:treatments:read'))` *before* the per-route create check at `:146`, while the `careportal` role grants exactly one permission, `api:treatments:create`. So the role can never reach the POST handler on its own. `README.md:243` says `AUTH_DEFAULT_ROLES` takes "any valid role name"; `careportal` is one of the five the product ships. The same holds for `devicestatus-upload` and `activity`: their anonymous creates answer 401 alone and 200 with `readable` (`lib/api/devicestatus/index.js:48` vs `:180`, `lib/api/activity/index.js:25` vs `:106` on `dev` `ca6fcfaf`, measured 2026-10-02). Read, not measured: `lib/authorization/index.js:320` adds the default roles to a token's own roles, so a token holding only `careportal` or `devicestatus-upload` may be refused on a `denied` site for the same reason | `lib/api/treatments/index.js:26` vs `:146`; role table at `lib/authorization/storage.js:143`; documented at `README.md:243` | **low** — it fails **closed**, so nothing is exposed. The defect is that a documented setting does nothing and says nothing: the operator intent it most obviously expresses — close reads, let the household enter carbs without a token — is unreachable, with no error and no log line | yes | **open, found 2026-09-21.** **Reproduced** on **v15.0.8** and `dev` `59430336`, anonymous `POST /api/v1/treatments`: `readable careportal` → **200, stored** (the only working combination, and see BF-77); `careportal` alone → **401**; `denied careportal` → **401**; `denied` → 401. **Pairs with BF-77** — the only configuration in which `careportal` works is the only configuration whose warning is suppressed, so an operator chasing the second behaviour lands on the first by construction **2026-10-02 (maintainer):** draft README wording on `bf/config-docs-truth` (`b09c0af9`): these roles do nothing unless `readable` is in the list. Goes into 15.0.9 (queue `BFQ-CONFIG-DOCS`); the boot warning is after 15.0.9. **Documentation merged 2026-10-02** (PR #8799, merge `f105f688`); the rest stays open. |
| **BF-79** | `socket.on('loadRetro')` emits the retained `devicestatus` window to whoever asks. It consults **nothing** — not `socketAuthorization`, not `socketAuthorization.read`, not `DataReceivers` membership — while every sibling handler in the same closure routes through `checkConditions`, which refuses on `!socketAuthorization`. The correct decision exists 460 lines below in the `authorize` handler and is never asked for. The attacker's move is **not to call `authorize` at all**: a wrong secret ends in `socket.disconnect()`, so `authorize` is a gate to walk around, not through | `lib/server/websocket.js:315` on `v15.0.7`, `v15.0.8` and `dev` `59430336` — byte-identical on all three; contrast `:269` (`checkConditions`) and `:775-802` (`authorize`) | **high on a hardened install, zero marginal disclosure on the shipped default** — and both halves were measured. On `AUTH_DEFAULT_ROLES=denied`, where all four v1 reads are **401**, an unauthenticated socket receives **24 h** of `openaps`/`loop`, `pump` (battery, reservoir, bolusing, suspended, **manufacturer, model, pumpID**) and `uploader` (battery, isCharging, **name**) — 48 h with `DEVICESTATUS_DAYS=2`, the one setting that touches this path and which **doubles** it. On the `readable` default the payload is a **strict subset** of what anonymous `GET /api/v1/devicestatus.json?count=N` already returns on the same instance: 574 records against 1 730, **0** record ids absent from the REST answer and **0** field paths present only on the socket. Proposed `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N` = **7.5** for the hardened case (8.2 counting the unthrottled amplification), **0.0** marginal for the default | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-21 (PR #8744, merge `a9acd313`; `bf/ws-loadretro-auth` `9765e8cd`, the exact tip measured). Filed as GHSA-gjhc-pc29-r3m6, external report. **Reproduced** on **`v15.0.7`, `v15.0.8` (= `origin/master`, what operators run) and `dev` `59430336`**, `mongod 7.0.43`, **both `AUTH_DEFAULT_ROLES=readable` and `AUTH_DEFAULT_ROLES=denied`**, with the 401 REST control and the never-emits-`loadRetro` socket control in the same run. **No shipped setting stops it** — `denied`, `status-only`, `AUTHENTICATION_PROMPT_ON_LOAD=true` and `TREATMENTS_AUTH=off` were each measured. **The advisory's range `>0.8.1` is wrong**: `loadRetro` is absent from every `0.8.x` tag and first ships in **0.9.0**, alongside the authorization it bypasses. The reply correcting the advisory's range to `>=0.9.0` and its impact claim is drafted and **not yet sent**. **DISCLOSURE: the fix is public in `dev`, but the shipping release is still affected — see detail before writing this into anything public** |
| **BF-80** | **Scoping alarm delivery to a room couples it to the failed-login delay list, and a household shares one public IP.** `authorization.resolve()` consults `shouldDelayRequest(ip)` and `await`s the accumulated penalty before returning any permissions. Once `/alarm` delivery depends on a resolved entitlement — which it must, to close BF-75 — a socket from an address that recently failed an authentication is **outside the delivery room for the length of that penalty**, and any alarm emitted in the window does not reach it. The penalty is **cumulative, 5 s per failure** (`authFailDelay`), so a misconfigured uploader retrying with a wrong API secret keeps extending it for every other device behind the same NAT address | `lib/authorization/delaylist.js` (`DELAY_ON_FAIL`, cumulative; `FAIL_AGE` 60 s) reached from `lib/authorization/index.js:155`, via `applyReadEntitlement` on `bf/alarm-socket-scope` | **medium** — an alarm a caregiver is entitled to is not delivered, silently, for tens of seconds, and the trigger is a *neighbouring device's* misconfiguration rather than anything the viewer did. Not a new exposure and not exploitable; it is the cost of the BF-75 fix | yes (once BF-75 lands) | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8779, merge `750801a9`, head `1b243f14`). Fixed 2026-09-26 on branch `bf/alarm-anonymous-no-delay` `8e295769` + `cd2dfb1f` (two commits on `dev` `e3adc91d`; option 1 in this register's numbering, which the decision round called option 2): a `/alarm` subscribe carrying no credential (secret, `jwtToken`, `token` and `accessToken` all absent, null or empty) is answered with `AUTH_DEFAULT_ROLES` without the failed-login delay (new `authorization.resolveAnonymous`; `resolve()` and HTTP unchanged; #8754's anonymous-waits test still passes). On a booted server with the default delay after 3 failed logins: anonymous on a readable site went from ack 9999 ms and no alarm within 20 s to ack 1 ms and the alarm at 13 ms; anonymous on a denied site is answered in 1 ms with `read: false` and still gets no alarm (BF-75 holds). Every credentialed subscribe, valid or not, is unchanged: ack about 10 s, alarm at the next repeat (37.7 s readable, 49.5 s denied). `cd2dfb1f` (maintainer, 2026-09-26): the connect-time admission is also answered with `AUTH_DEFAULT_ROLES` without the delay, so on a readable site every `/alarm` socket, signed in or not, gets the alarm at once (booted server: 10-14 ms); a credential is still checked only after the full delay and a wrong one gains nothing; on a denied site an anonymous or never-subscribing socket still receives nothing. Suite 3188/0/3, 18 tests in the file. Left (detail): on a denied site a signed-in viewer on a throttled address still waits for the delay, and main-namespace chart data still waits. Found 2026-09-21 while reviewing the BF-75 fix; **real on `dev` `e3adc91d`**. **Reproduced** 2026-09-25 (mongod 7.0.43, Node 22.23.2, 75 runs): a device with valid web credentials (JWT or API secret), or an anonymous viewer on a readable site, that connects or reconnects to `/alarm` while its resolved address is in the failed-login delay is admitted only after that delay (≈5·(N−1) s after N overlapping failures, ≈5 s for serial retries), so it misses the alarm as first emitted and receives it at the next re-emission (heartbeat or next reading): **45-56 s late for N = 1-10**, **81.7 s** under `AUTH_DEFAULT_ROLES=denied` with N = 10. A successful authentication does not shorten the wait, because the wait precedes the credential check (`lib/authorization/index.js:152-158`, deliberate). Not affected: different resolved addresses, sockets already in the room, `subscribe({accessToken})` (the path AndroidAPS uses, read). Only a bad `Authorization: Bearer`, a bad `api-secret` header or bad socket credentials count as failures; a bad `?token=` query token does not. Each failure raises an admin-only "Failed authentication" notification naming the address; nothing says alarms are held back. `v15.0.8`: every scenario delivered in 0-2 ms. The earlier 4.9 / 10.0 / 15.0 s figures were admission times, not alarm receipt. **Decision 2026-09-26 (maintainer):** a viewer that presents no credential is not held by the failed-login delay; a viewer that presents one keeps the delay, as now (detail, option 1) |
| **BF-81** | **The configuration surface has two authorization-shaped settings with adjacent names, and only one is the access-control boundary. Nothing says which.** `AUTH_DEFAULT_ROLES` is the boundary; `AUTHENTICATION_PROMPT_ON_LOAD` decides whether the web client is *asked* to log in and grants no permission (with the prompt on, an anonymous web subscribe on `/alarm` is answered with a failure, `lib/api3/alarmSocket.js:202-206`, though no permission is removed). The README documents `AUTH_DEFAULT_ROLES` and has never documented `AUTHENTICATION_PROMPT_ON_LOAD` (`git log -S` finds it on no ref: `dev`, `v15.0.8`, `master`), so nothing states the difference. Three consequences measured in one week: an external security reviewer competent enough to find a real authorization defect wrote a remedy keyed to the wrong one (GHSA-8849); the `/alarm` namespace they were fixing appears in **no swagger file and nothing under `docs/`**, so its protocol is defined only by observed behaviour; and `README.md:243`'s "or any valid role name" is false for the role most operators would reach for (BF-78) | `README.md:243` (`AUTH_DEFAULT_ROLES`), `README.md` (`AUTHENTICATION_PROMPT_ON_LOAD`), `README.md:247` (`TREATMENTS_AUTH`); `swagger.yaml` / `swagger.json` (no `/alarm`); `lib/settings.js:39,74` | **medium** — no code defect and nothing exposed, but it is the shared cause of BF-77, BF-78 and of a third party's non-working security patch, and it costs a reviewer's time every time somebody audits this area | yes — operators and reviewers both | **open, found 2026-09-21.** Documentation, not code. Evidence is the three consequences above, each measured elsewhere in this register rather than asserted here **2026-10-02 (maintainer):** draft README wording on `bf/config-docs-truth` (`1c09b22d`) for the maintainer to edit in the PR: `AUTH_DEFAULT_ROLES` is the boundary; a new entry for `AUTHENTICATION_PROMPT_ON_LOAD`; the seven shipped roles and their permissions; `TREATMENTS_AUTH=off` appends `careportal`. Goes into 15.0.9 (queue `BFQ-CONFIG-DOCS`). **Documentation merged 2026-10-02** (PR #8799, merge `f105f688`); the rest stays open. |
| **BF-85** | A CareLink **no-reading marker** (`sg: 0`) is stored as a glucose entry with `sgv: 0`. While it is the newest entry, the simple high/low alarms are **not evaluated**, because `simplealarms` only checks when the newest reading is above 39 mg/dL | nightscout-connect `lib/sources/minimedcarelink/index.js` `sgs_to_sgv` (no filter on `sg === 0` at `v0.0.13` or at `234d47c`); cgm-remote-monitor `lib/plugins/simplealarms.js:21` | **high** — alarm suppression for the only working MiniMed path (the legacy mmconnect bridge is reported broken). Bounded by how often CareLink puts a zero in the newest position, which is unmeasured | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 into Nightscout `dev` through the connector pin (PR #8752 onward); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`). Fix: connector commit `8406edf` (connector PR #64). **Read-derived**, not reproduced — neither the defect nor the fix has been run against CareLink. Present on `15.0.8` (connector `v0.0.13`); not a regression. Operators: keep pump and CGM device alarms on |
| **BF-86** | A `BG_LOW` entered in mmol/L on a mg/dL deployment — `BG_LOW=3.9` — is stored as **3.9 mg/dL with no warning of any kind**, so the low alarm can never fire. BF-67's guard only catches a threshold that is *above* its neighbour | `lib/settings.js` `verifyThresholds` (one-sided); present on `v15.0.8` and `origin/dev` `74fc6619` | **high** — a low alarm the person believes is set does not exist, and nothing on screen or in the log says so | yes | open — **reproduced** in-process against the shipping `lib/settings.js` by `tools/queue/gates/threshold-silent-rewrite.js` (the `BG_LOW=3.9` control: stored 3.9, 0 warn lines). Operators: Nightscout's thresholds are mg/dL unless `DISPLAY_UNITS`/units say otherwise — check that your alarm settings read as the numbers you meant, and keep device alarms on. Not medical advice **Deferred until after 15.0.9 (maintainer, 2026-10-02):** as BF-67; stays a known issue. |
| **BF-87** | Root `overrides.qs` (and `overrides.request.qs`) force **qs 6.15.1** on the whole tree. `nightscout-connect` declares `qs ^6.15.3` (v0.0.13 and `1946beb` alike), so the connector is held below its own range, and the one copy is also what express and body-parser parse query strings with. `npm audit` reports three moderate advisories against 6.15.1 | `package.json` `overrides` on `origin/master` (`v15.0.8`) and `origin/dev` `74fc6619`, from `5ab0af7a` (2026-05-10); both lockfiles resolve a single `node_modules/qs` at 6.15.1 | **medium** — the same silent-constraint class as BF-43, on the released artefact, and it pins a server-wide parser inside published advisory ranges; exploitability through Nightscout's routes is **not measured** | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 (PR #8749, merge `9fd4600e`; `bf/qs-6.16` `46b20b38`: both `qs` overrides to 6.16.0; the documented query shapes parse identically and the suite is unchanged; only malformed bracket keys change). Measured 2026-09-22: lockfiles on both refs, `npm audit --package-lock-only --omit=dev` on master's lock (GHSA-q8mj-m7cp-5q26, GHSA-x5fp-wj9c-mxmx, GHSA-4mjr-xmp4-gh2g; the last is fixed only at 6.16.0). Found while pinning the connector to 0.1.0-dev.1 |
| **BF-89** | nightscout-connect's `nightscout` source creates its reader subject on the source site with the field **`role`** instead of **`roles`**. Nightscout grants a subject's permissions from `roles`, so the subject has **none**, and the token the connector reads back grants nothing beyond what anonymous access already allows. On a default `readable` site that is enough, which hides the defect; on a site set to `denied` the source cannot read | nightscout-connect `lib/sources/nightscout.js:81` at `v0.0.13` (the release 15.0.8 pins) and `:83` at `official/dev`; present since `3b290e5` (2023-04-05) | **low** — the Nightscout-to-Nightscout source only, and only against a source site that denies anonymous read; every CGM vendor source is unaffected. Reproduced end to end (below) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 into Nightscout `dev` through the connector pin (PR #8759, then PR #8762); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`). Fix: connector PR #77 (`dea2bec`, merge `b4d8d29`). **Reproduced**: the end-to-end run against cgm-remote-monitor `74fc6619` with `AUTH_DEFAULT_ROLES=denied` is recorded in connector commit `dea2bec`'s message (before: every poll 401, no entries; after: the seeded entry arrives). A subject created by an earlier connector version keeps no roles after upgrading until it is given the readable role or deleted (BF-98) |
| **BF-90** | When an alarm reaches the web client while it holds **no glucose reading**, the "disabled locally" branch of the `alarm` and `urgent_alarm` handlers reads `client.latestSGV.mgdl` from an undefined `latestSGV` and throws, so the `chart.update` after it never runs | `lib/client/index.js:1230` and `:1242`, identical on `v15.0.8` and `origin/dev` `74fc6619` | **low** — **reachable without forcing anything**, on 15.0.8 and `dev`, by any opt-in device alert at a site with no stored CGM reading, so it is not latent. It stays low because its own cost is a skipped chart redraw (and any later listener on the same event). **It loses no alarm only because the page already drops every server alarm when it holds no reading** — that is BF-92, the safety-relevant half | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 (PR #8755, merge `728351e3`; branch `bf3/alarm-no-reading` `92544d8f`): two guards per handler, the log argument and `chart.update`, because a page that never received data has no chart and throws a second time. Suite 2390/0/3 on Node 20 and 22. Reproduced in a browser on 15.0.8, `dev` and the branch with no forcing ([evidence](../../60-research/remedial/bf90-alarm-no-reading-2026-09-23.md)); first seen in the RT-D3 probe run, with the `/alarm` gate forced to deliver. The fix does not change when alarms sound (BF-92). Ships in 15.0.9 (maintainer, 2026-09-23) |
| **BF-91** | nightscout-connect's `capture` mode crashes with `MODULE_NOT_FOUND` for the `nightscout` and `dexcomshare` sources: both `require('../../trace-axios')` from `lib/sources/`, which resolves to a repository-root file that does not exist; the module is `lib/trace-axios.js`. Sources one directory deeper (`glooko/`, `minimedcarelink/`) resolve the same string correctly | `lib/sources/nightscout.js:190`, `lib/sources/dexcomshare.js:243`, on connector `v0.0.13` and `dev` `1946beb` | **low** — only the standalone `capture` command, used to record test fixtures; the plugin path Nightscout embeds and `forever` mode never load it | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 into Nightscout `dev` through the connector pin (PR #8759, then PR #8762); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`). Fix: connector PR #78 (`fix/trace-axios-path` `894b132`, with a test that fails on any unresolvable relative require). Reproduced by running `capture --source nightscout` (2026-09-23), and confirmed from the trees: no `trace-axios` at either root |
| **BF-92** | **A page with no glucose reading never presents a server alarm, including device alarms.** `isAlarmForHigh()` and `isAlarmForLow()` both begin with `client.latestSGV &&`, and the `alarm` and `urgent_alarm` handlers present an alarm only if one of them is true. With no reading loaded both are false, so every `alarm` and `urgent_alarm` — including pump, loop and site-change alerts that have nothing to do with glucose — is treated as "disabled locally": no sound, no banner, no title change | `lib/client/index.js:1196-1204` (`isAlarmForHigh`, `isAlarmForLow`), gating at `:1225` and `:1237`, on `origin/dev` `74fc6619`; the same code on `15.0.8` | **high** — the maintainer's position (2026-09-23) is that it is unintended for non-glucose alarms. Measured: `URGENT: Pump Reservoir Low` is presented (red title, alarm sound) on a page with 12 in-range readings, and nothing is presented on a page with none. | yes | **merged 2026-10-26** (PR #8842, commit `5fb199b3`, merge `85e5108a` at 10:33:08Z; not in any release). **fixed 2026-10-25** on local branch `bf/16.0.0-client-alarms` `5fb199b3` (head `b7bf55e8` after merging `dev` `428b20b7`, not pushed; session f4's alarms lane): on a page with no reading, a non-glucose alarm (outside the default group) is presented when either of the page's local alarm settings for its level is on; the same commit fixes BF-190. Reproduced again before the fix on a real server in Chromium; `tests/browser/server-alarms.test.js` (new) and the dom-tier `tests/client.alarm-no-reading.test.js`; browser tier 556/0 on Node 24.22.1 and 22.23.4. For review: the group rule for glucose and non-glucose alarms is kept, and gating on pages with a reading is unchanged (a staged-ladder follow-up). History: **reproduced** 2026-09-23 in a browser on `15.0.8` and `dev`, with and without the BF-90 fix, by ordinary uploads of pump status with `PUMP_ENABLE_ALERTS=true` ([evidence](../../60-research/remedial/bf90-alarm-no-reading-2026-09-23.md) §1, §4). Found while fixing BF-90. **Maintainer position 2026-09-23:** non-glucose alarms (pump, loop, age) should present on a page with no reading; to ship in a later release, not 15.0.9, paired with BF-52. 15.0.9 carries it as a known issue. Queue `BFQ-92` |
| **BF-93** | **Food changes never reach an open page.** The broadcast delta that keeps open pages current covers `sgvs`, `treatments`, `mbgs`, `cals` and `devicestatus` (and `profiles` as a whole object), and not `food`. A food or quick pick written through the API, or in the food editor in another tab, reaches a page only on a full load (connect or reconnect), so an open page keeps the old food list, including an old quick-pick carb total | `lib/data/calcdelta.js` `compressArrays` (`compressibleArrays`) and `deleteSkippables` (`skippableObjects`), on `origin/dev` `74fc6619` and `15.0.8` | **medium** — the stale data feeds the Bolus Wizard's carb entry. Measured for an added quick pick; an edited carb total follows from the same path and was not run separately | yes | **merged 2026-10-26** (PR #8842, commit `91d9a4db`, merge `85e5108a` at 10:33:08Z; not in any release). **fixed 2026-10-25** on local branch `bf/16.0.0-client-alarms` `91d9a4db` (head `b7bf55e8` after merging `dev` `428b20b7`, not pushed): food goes through calcdelta's broadcast delta (add, update, remove) and v1 food create, save and delete emit `data-received`; reproduced again before the fix; `tests/data.calcdelta.test.js` and `tests/api.food.test.js` are each red when the change is reverted. History: **reproduced** 2026-09-23 in a browser on `15.0.8`, `dev` and `bf3/quickpick-rebuild` alike: a quick pick added while the page is showing does not arrive by broadcast, and does after a transport drop and reconnect ([evidence](../../60-research/remedial/bf69-quickpick-rebuild-2026-09-23.md) §4, §8.1). Found while fixing BF-69. **Deferred until after 15.0.9 (maintainer, 2026-10-02).** Queue `BFQ-93` |
| **BF-94** | `prevBasalTreatment` is kept at **module scope**, and `tempBasalTreatment()` returns it whenever the time falls inside it. Only `profile.clear()` resets it, which runs when an instance is created, not when `updateTreatments()` replaces the treatments. So an instance that is kept and given new treatments can return a temp basal that has since been replaced | `lib/profilefunctions.js:19` (declaration), `:455-456` (the early return), `updateTreatments` at `:292-311` (clears the cache, not this), on `origin/dev` `74fc6619`; the same on `15.0.8` | **moderate, display only** — measured 2026-10-02 in a browser (Chromium through Playwright, MongoDB 7.0.43, Node 22.23.2; `dev` `ca6fcfaf` and `v15.0.8` identical): an edited temp (an AndroidAPS v3 PATCH, or Trio re-uploading a shortened temp) arrives as an update; `mergeTreatmentUpdate` splices in a new object while the module-scope `prevBasalTreatment` keeps the old one with its original end, so on an open page the basal pill and basal line keep showing the cancelled or shortened temp: until its original end plus up to 15 s when it is the only temp on the chart, about 6 to 15 s when earlier temps are on it. New records (Loop's new temp, the OpenAPS zero-duration cancel) are unaffected; a reload or a fresh page is always right; the server builds a new instance on every tick and is not affected. Not verified: whether Loop itself re-uploads a shortened temp | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-03 (PR #8800, merge `74942ec6`, head `a06e75d6` = the fix `2a64c500` plus a merge of `dev` `f105f688`). Fixed on branch (one commit on `dev` `ca6fcfaf`, not pushed; `lib/profilefunctions.js` +6/−1: `prevBasalTreatment` per instance and reset in `updateTreatments`; 4 tests, 3 of which fail on `ca6fcfaf`; full suite 3538/0/4; the patched tree clears every stale case in the browser harness `tools/lab/bf94-browser/`, run 2; queue `BFQ-94`). Earlier: **reproduced at module level** 2026-09-23 on `dev` and `15.0.8`: a 1.2 U/h temp later cut by a zero temp, the same instance returned 1.2 after `updateTreatments` (expected 0), and a new instance returned the right value ([evidence](../../60-research/remedial/bf09-dedup-zero-measurement-2026-09-23.md) §3.2). Not BF-09 |
| **BF-95** | **An uploader clock running ahead delays the stale-data alarm by the size of the error.** Once the wall clock passes a future-dated reading's timestamp, `lastEntry` returns it and the timeago plugin treats it as current. With an uploader 60 minutes ahead that stops sending, the warning a correct clock raises 15 minutes after the feed stops comes about 75 minutes after it stops, on the browser path and the server push path alike. v1 entries store no server-receipt time (`lib/server/entries.js:118-126` derives `sysTime` from the reading), so an arrival-based check needs new data | `lib/sandbox.js` `lastEntry` (`notInTheFuture`), `lib/plugins/timeago.js` `checkStatus`/`isStale`, `lib/server/entries.js:118-126`; the same on `origin/dev` `74fc6619` and `15.0.8` | **medium** — the one continuous "my data stopped" detector arrives late by the skew; it does not stay silent. BF-44 is a shipping source of forward skew | yes | open — **reproduced** 2026-09-23 through the shipping sandbox and plugin, no booted server (cases F7 and F8, `tools/remedial/bf3/bf41-real-sandbox.js`, identical on `74fc6619` and `15.0.8`; [evidence](../../60-research/remedial/bf41-future-reading-2026-09-23.md) §2, §3). Split out of BF-41 when BF-41 was closed (maintainer, 2026-09-23). **Needs a design decision**: one option is a notice when readings arrive already ahead of the clock by more than a tolerance (evidence §5, option 3); the BF-41 decision of 2026-09-23 added no new warning. 15.0.9 carries it as a known issue. No fix prescribed **Deferred until after 15.0.9 (maintainer, 2026-10-02):** long-standing, and an uploader sending future-dated data is visible to the operator to fix; stays a known issue. **2026-10-25:** the premise "v1 entries store no server-receipt time" no longer holds on `dev` `b29f1bf7`: every live entries write path stores `srvModified` from the server clock at receipt (measured; on `v15.0.9` read-derived), subject to BF-181 (one future `srvModified` pins the clock ahead). Stays needs a design decision; the maintainer chose to verify `srvModified` first (2026-10-25). |
| **BF-98** | **The BF-89 fix does not repair a reader subject an earlier connector already created.** `0.1.0-dev.2` looks up `nightscout-connect-reader` on the source by name and reuses it without checking its roles. Every released version creates that subject with `role` instead of `roles` (BF-89), so a site that ever tried the API-secret path against a source with `AUTH_DEFAULT_ROLES=denied` keeps getting HTTP 401 after upgrading | connector Nightscout source reader-subject lookup: `v0.0.13` `lib/sources/nightscout.js:75-77` takes the `accessToken` of any subject named `nightscout-connect-reader` without checking its roles, and `dev` `fbd4e55` does the same; `v0.0.12`, `v0.0.13` and `234d47c` create that subject without roles (BF-89) | **low** — affects only sites that already hit BF-89, and a one-time admin step on the source clears it | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 into Nightscout `dev` through the connector pin (PR #8759, then PR #8762); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`). Fix: the warning `f924de2`, connector PR #79. **Reproduced** 2026-09-23 (soak control (c): started on dev.1 then moved to dev.2, never synced in 4 h 20 min; [evidence](../../60-research/remedial/connector-0.1.0-dev.2-soak-2026-09-23.md)). **Maintainer, 2026-09-23: warn clearly, don't repair.** The connector logs one plain message naming the subject and the two fixes (add `readable`, or delete it so the connector re-creates it) when the reused subject has no roles or its reads return 401, and writes nothing to the source; the 0.1.0 and 15.0.9 release notes carry the same steps |
| **BF-99** | **A profile POSTed with a 24-hex `_id` is stored with a string `_id`, while PUT, DELETE and `find[_id]` look profiles up by ObjectId.** An edit adds a second profile and keeps the stale one, DELETE by id cannot remove the original, and `find[_id]` returns nothing | `lib/server/profile.js` `create()` (`insertMany` with `_id` as given) against `save()` (`new ObjectID`, then upsert), `remove()` and `lib/server/query.js` `updateIdQuery`; the same on `origin/dev` `1f9a9d10` and `15.0.8` `92d08342`. `chore/nightscout-modernization` `b1bdaca0` carries it too (**reproduced** 2026-09-23: 11 of 13 red on Node 22.23.2 and 24.20.0) | **medium** — every Nightscout-to-Nightscout connector sink (every connector version) and every restored export. Reports load every profile in their date range, so a stale copy is among the profiles they read; report output not measured | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; commit `09566345`) — **reproduced** red on dev and 15.0.8 (11 of 13 new tests); suite 2399/0/3 on Node 20 and 22 against dev 2386/0/3; break-its give the original symptoms. Existing string-`_id` profiles become editable and deletable by id with no boot migration ([evidence](../../60-research/remedial/profile-object-id-2026-09-23.md)). The connector's profile update-on-change needs it (BFQ-97) |
| **BF-100** | **devicestatus, food and activity also store a 24-hex `_id` as a string.** DELETE by id leaves the string document; a food or activity PUT adds an ObjectId duplicate; devicestatus and activity `find[_id]` return nothing | `lib/server/devicestatus.js` `create` (`insertMany`), `lib/server/food.js` and `lib/server/activity.js` `create` (upsert with the id as given); the same on `1f9a9d10` and `15.0.8` | **low to medium** — reached by clients that send their own `_id` (the connector's Nightscout source passes devicestatus `_id`s through, read-derived) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; commit `80993afc`) — **reproduced** red on dev (27 of 31 new tests); suite 2432/0/3 and 2445/0/3 at that commit on Node 20 and 22; every hunk broken singly goes red. devicestatus has no create guard, so a devicestatus re-sent with the `_id` of a string copy is stored beside it; the connector's in-process output does not re-send (measured: strict `created_at` watermark) ([evidence](../../60-research/remedial/object-id-other-collections-2026-09-23.md)) |
| **BF-101** | **API v3's id filters do not match a string `_id`,** so records stored with a string `_id` through v1 cannot be found or deduplicated by id through v3 | `lib/api3/storage/mongoCollection/utils.js` `filterForOne` and `identifyingFilter`, shared by every v3 collection; the same on `1f9a9d10` and `15.0.8` | **low** — a legacy string-`_id` profile is invisible to v3 id lookup until it is edited through v1 | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; commits `597e2899` and `44ac9047`) — **reproduced** through the v3 routes on dev (9 of 10 new tests red: GET and DELETE 404, PUT and POST 201 with a second record); suite 2411/0/3 and 2470/0/3 on Node 20 and 22; `explain()` on `mongo:7` keeps IXSCAN on `_id_` and `identifier_1`, no COLLSCAN ([evidence](../../60-research/remedial/object-id-other-collections-2026-09-23.md)) |
| **BF-102** | **Treatments and entries stored by 15.0.6 or earlier with their own 24-hex `_id` hold it as a string, and today's lookups miss them.** `find[_id]` returns nothing, DELETE by id removes nothing, a treatment PUT adds an ObjectId copy, and `GET /entries/<id>` answers 500 | 15.0.6 `9cd304f7` stores the string (measured); the REQ-SYNC-072 conversion that stores new ones as ObjectId first appears in 15.0.7, but `lib/server/query.js` `updateIdQuery`, `treatments.js` save and `entries.js` `getEntry` still look up the ObjectId only, on `1f9a9d10` and `15.0.8` | **low to medium** — sites running since 15.0.6 or earlier whose uploaders sent their own hex `_id`; how many do is not known | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; commit `5581c5e4`) — **reproduced** red on dev (13 of 15 new tests); suite 2460/0/3 at that commit on Node 20 and 22; the REQ-SYNC-072 UUID path and its tests are unchanged ([evidence](../../60-research/remedial/object-id-other-collections-2026-09-23.md)) |
| **BF-103** | **Splitting a treatment by drag (Move carbs / Move insulin) stores the new record with the old time in `mills` and `date`, so IOB and COB ignore the move.** The page shows and stores the new `created_at`; the moved half is drawn at the chart's top-left with `translate(undefined, …)` console errors | `lib/client/renderer.js` split cases copy the page's in-memory treatment (15.0.8 `:877`/`:904`, 15.0.9 rc `:879`/`:906`); `lib/data/ddata.js:39-40` derives `mills` from `created_at` only when `mills` is absent | **medium to high** — wrong IOB and COB with HTTP 200 after an ordinary UI action, feeding the Bolus Wizard and BWP; reach is limited to edit-mode users who drop a treatment carrying carbs and insulin in a split zone, and the display symptom is visible | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-24 (PR #8760, merge `ddd9b600`; branch `bf/split-drag-time` `8d797ba4`), on the browser side: browser probe red on dev, green on the branch; suite 2453/0/3 on Node 20 and 22; 9 of 9 break-its red. **Reproduced** 2026-09-23 by hand in a browser on 15.0.8 and the 15.0.9 rc; the IOB/COB effect measured on the rc with a control (COB 0 vs 25 g, IOB 0 vs 2.49 U for the same record with and without the stale fields). Not a D3 regression: the handlers are identical on both trees ([evidence](../../60-research/remedial/bf103-split-drag-time.md)). A raw v1 PUT still leaves a stale `mills` ([fix evidence](../../60-research/remedial/bf103-split-drag-time.md)) |
| **BF-104** | When an `/alarm` subscription fails authorization, the API v3 alarm socket **writes the credential it was sent to the server log**: the access token, the JWT, or the whole subscribe message. Anyone who can read the log sees it | `lib/api3/alarmSocket.js` (three `console.log` calls on the failure paths) on `v15.0.8` and `origin/dev` before PR #8751 | **low–medium** — only failed credentials are logged, which are often mistyped or retired, but a near-miss secret or a token that later becomes valid is exposed to log readers | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 (PR #8751, merge `4011193e`: a content-identical cherry-pick of `31c354d8` from the modernization branch). Reproduced on `dev` and `v15.0.8` by the backport triage |
| **BF-105** | Two v1 routes under the entries router pick which collection to read from a path parameter, but the router checks only the **entries** read permission, so a credential scoped to entries can read **treatments and devicestatus** through them | `lib/api/entries/index.js` `prep_storage` on `v15.0.8` and `origin/dev` before PR #8751 | **medium** — matters only on sites that deny anonymous read and hand out collection-scoped tokens; on the default `readable` everything is readable anyway | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 (PR #8751, merge `4011193e`: a content-identical cherry-pick of `d3ac8026`). Reproduced on `dev` and `v15.0.8` by the backport triage |
| **BF-106** | A numeric `date` (or `sgv`) filter on API v1 `/activity` **matches nothing and answers 200**: the schema-driven coercion that fixed BF-03 names a `collection` on each storage and, when one is named, drops `query.js`'s default walker (`date`, `sgv` → `parseInt`). `activity`'s schema entry is empty, so the bound stays a string and never matches the stored number. `devicestatus` loses the same default for `sgv` only (its schema still types `date` and `mills`) | `lib/server/query.js` `default_options` (`opts.walker = opts.collection ? { } : …`) with `lib/server/activity.js` `queryOpts.collection = 'activity'`, on `origin/dev` `ddd9b600` and the 15.0.9 candidate; not on `v15.0.8` | **medium** — wrong answer with HTTP 200 for a read filter, and a bulk `DELETE /api/v1/devicestatus` filtered on `sgv` deletes nothing where 15.0.8 deleted the matching records (corrected 2026-09-25: this cell first said no write or delete was affected). No client in the [consumer survey](../../60-research/remedial/consumer-impact-15.0.9-2026-09-23.md) filters activity by `date` | yes (once 15.0.9 ships) | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8771, merge `ab9c96e6`, head `20c197bb`). Fixed 2026-09-25 on branch `bf/activity-date-coercion` `20c197bb` (one commit on `origin/dev` `e3adc91d`): when a collection is named and no walker is given, `query.js` defaults to `legacyNumericDefaults(collection)`, reading `date` and `sgv` as numbers (through `coercion.toNumber`) only where the schema does not type them, and `profile.js` sets `walker: {}` again, as on 15.0.8. This restores the activity `date`/`sgv` filters and the devicestatus `sgv` filter, including the devicestatus bulk DELETE. The gate fails on `e3adc91d` and passes on `20c197bb`; 18 new tests; suite 3188/0/3 (Node 22.23.2, MongoDB 7.0.43). Found 2026-09-23 by the consumer survey. **Reproduced**: the same `GET /api/v1/activity.json?find[date][$gte]=<ms>` returns 7 records on `v15.0.8`, 0 on `dev` `ddd9b600` and 0 on the candidate, with the `find[created_at][$gte]` control at 7 on all three (mongod 7.0.43, Node 22.23.2); gate `tools/queue/gates/bf106-activity-date-coercion.js` |
| **BF-107** | A v1 treatments read whose database query fails **ends the Nightscout process**: `serveTreatments` never checks the query error, so `results.forEach` throws on `null` and the uncaught `TypeError` exits Node. A client that retries on restart keeps the site down (issue #8675) | `lib/api/treatments/index.js` `serveTreatments` on `v15.0.8` | **high** — one request takes the whole site offline, glucose display and alarms included, on the default `readable` install; mechanism only here, because it is live on the shipping release | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-06 (PR #8697, merge `0ab266a3`: the handler returns HTTP 500 JSON on a query error). **Reproduced** 2026-09-23 in the consumer-replay lab: the `v15.0.8` process exited on each of 3 runs, and `dev` `ddd9b600` and the candidate answered the same request 200 |
| **BF-108** | A v1 filter that lists **two or more** timestamps under the date field (`find[date][$in][]=…`) **answers 500 and does nothing**: `enforceDateFilter` calls `.replace` on every operator value that `isNaN`, and a list is an array. xdripswift sends exactly this to delete readings in bulk (`DELETE /api/v1/entries.json?find[type]=sgv&find[date][$in][]=…`, chunks of 50), so those deletes have never removed anything; one-value lists and range deletes work | `lib/server/query.js` `enforceDateFilter` on `v15.0.8`, `origin/dev` `ddd9b600` and the 15.0.9 candidate | **medium** — readings a client asked to delete stay on the site with no error the user sees; nothing is lost or written wrongly | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-01 (PR #8791, merge `50bc1084`, head `ee1ba31f` = the fix `350f6f09` plus a merge of `dev` `73c9528b`; CI at that head 13 passed, 2 skipped);: each element of a list under the date field is rewritten as a single date is; `tests/query.test.js` and `tests/api.entries.test.js` add 4 tests that fail on `3014f883`'s `query.js`; a DELETE listing 50 of 60 readings deletes those 50. Found 2026-09-23 by the consumer survey. **Reproduced**: 500 `dateString.replace is not a function` for 2, 5, 20, 21 and 50 values on all three builds, entries unchanged; the one-value and range-delete controls answer 200 and delete; gate `tools/queue/gates/bf108-date-in-list.js` |
| **BF-111** | A v1 `find[_id][$in]` list **misses a record stored with a string `_id`**, for reads and for bulk deletes: `lib/server/query.js` turns each hex in the list into an ObjectId, and #8758's `matchEitherForm` widens only a plain equality. A DELETE by a list of a string-stored and an ObjectId-stored id answers 200 and removes only the ObjectId one | `lib/server/query.js` `updateIdQuery` (the `$in`/`$nin` leaves) on `v15.0.8`, `dev` `ddd9b600` and #8758 `6d120fa2` | **low** — the same records single-id lookups now reach (BF-99 to BF-102) stay out of list operations; no client in the corpus is known to send `find[_id][$in]` | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `1c2d1afd`); found 2026-09-24 in the #8758 review (queue BFQ-111). **Reproduced**: probe P-ID-11 on all three builds, with an ObjectId-stored record in the same list as control ([lab](../../../tools/lab/object-id/results/object-id-2026-09-24.md)) |
| **BF-112** | An auth subject created with its own 24-hex `_id` is **stored with the `_id` as a string, and DELETE by that id removes nothing** while answering 200. `createSubject` inserts `req.body` as given; `removeSubject` looks up `new ObjectID(_id)` only; `saveSubject` converts. Same class as BF-99, in `auth_subjects` | `lib/authorization/storage.js` `create` and `remove` on `v15.0.8`, `dev` `ddd9b600` and #8758 `6d120fa2` (#8758 does not touch it) | **low** — admin only (`admin:api:subjects:create`); reached by a restore of subjects or a tool that sends `_id`. The access token is derived from `_id.toString()`, so tokens are unaffected | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `ab7b22d6`, remove half kept by `ab7b22d6`); found 2026-09-24 in the #8758 review (queue BFQ-112). **Reproduced**: probe P-ID-12 on all three builds: 200 and a string `_id`, then DELETE 200 with the subject still stored ([lab](../../../tools/lab/object-id/results/object-id-2026-09-24.md)) |
| **BF-114** | After an AndroidAPS user turns the loop off **with no end time** and later turns it back on, Nightscout **keeps treating the loop as deliberately offline**, so it **raises no "not looping" alert and no pump alert** until the old record leaves the treatments it loads. AAPS records the re-enable as a new "OpenAPS Offline" record (`CLOSED_LOOP`, duration 0) and does not shorten the earlier `DISABLED_LOOP` one, whose duration is open-ended (2147483647 min, or 10 years in AAPS dev). `findOfflineMarker` reads every such record as a time span and returns the newest that covers now, which is still the disable. Loop and Trio are not affected: neither sends "OpenAPS Offline", and each ends its own indefinite overrides (PR #8568, outside contributor) | `lib/plugins/openaps.js` `findOfflineMarker` (used by `statusLevel` and `lib/plugins/pump.js:335`); `lib/data/ddata.js` `processTreatments` does not close it; `v15.0.8` and `dev` `4f705217` | **high** — silences the two server alerts that say an AAPS loop or pump needs attention, with nothing shown to say so; bounded to AAPS users who used an open-ended disable. Keep the phone's and pump's own alerts on | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8568 by lejcey with a follow-up commit `1fd09446` for the AndroidAPS-dev shape, merge `99689bf9`). Filed 2026-09-25 from the triage of unmerged PRs. PR #8568 (then unmerged, 0 behind `dev`) infers the disable's end from the next running-mode record and clears the released-AAPS shape; it misses the AAPS-dev shape (`originalDuration` 0, 10-year duration) and the day-to-day report, which does not go through `processTreatments`. **Reproduced** ([probe](../../../tools/lab/aaps-offline/probe.js)): marker still on 5 h after re-enable on `v15.0.8` and `dev` for both shapes; on #8568 `de8efff0`, cleared for the released shape only; both controls behave on all three |
| **BF-115** | An entry or treatment written with an **`_id` value that is not an id** is stored with that value, because entries and treatments are written with upserts and an upsert keeps the `_id` it is given. For one such value the request answers 500 but the record is written, and the code that loads records into memory expects every stored `_id` to be an id: **the server process stops at the next data load, and again within seconds of every restart**, until the record is removed from the database. Other such values are stored without a crash, but no id route can address the record afterwards | `lib/server/entries.js` `normalizeEntryId`, `lib/server/treatments.js` `normalizeTreatmentId` (v1 POST `/entries`, POST and PUT `/treatments`); the load in `lib/data/ddata.js` `processRawDataForRuntime` (also `dataloader.js`, `calcdelta.js`, API v3 `normalizeDoc`); `v15.0.8` `92d08342`, `dev` `4f705217` and #8758 `ab7b22d6` | **high** — one write takes a site down and keeps it down; needs a credential that can create treatments or entries. No client in the corpus sends such a value (the 2026-09-25 pass). Mechanism only here: the value is not named in this public file | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `17add44b`, with `cb7d4110`); found 2026-09-25 in the #8758 freeze pass (queue BFQ-115). **Reproduced** on `v15.0.8` and `ab7b22d6`: the request, the stored record, the stop at the next load and again after a restart; positive control, removing the record, and the server stays up. Fix break-its: dropping either normalizer's guard or the load guard fails a named test |
| **BF-117** | An API v3 **DELETE of a record stored twice by its `_id`** (once as the 24-hex string, as 15.0.6 and earlier stored it, and once as the ObjectId a later edit added beside it) **marks or removes only one copy**; the other stays valid in v1 and v3 reads, so a treatment deleted from AndroidAPS keeps showing. On #8758 `ab7b22d6` v1 DELETE and websocket `dbRemove` remove both copies (BF-110), so v3 is the odd one out; and #8758's v3 reads and writes take the **string copy**, the older one, where 15.0.8 takes the ObjectId copy, which holds the edit | `lib/api3/generic/delete/operation.js`; `lib/api3/storage/mongoCollection/modify.js` `writeFilter`, `find.js` `findOne`/`findOneFilter` (sort by `identifier` only); `v15.0.8` `92d08342` (one copy deleted) and #8758 `ab7b22d6` (one copy deleted, and the string copy read and written) | **medium** — a deleted treatment reappears, and on #8758 v3 GET and PATCH show and edit the stale copy; bounded to records stored twice, whose number is not known (queue OID-PREVALENCE) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `63dd716c`, with `cb7d4110`); found 2026-09-25 in the #8758 freeze pass (queue BFQ-117). **Reproduced** on both builds (corpus Q10/Q10b; review 40/40 trials of the copy picked, both storage orders, MongoDB 4.4 and 7). Not fixed there: v3 PUT/PATCH and websocket `dbUpdate` leave both copies (queue OID-V3-EDIT-MERGE, OID-WS-EDIT-MERGE) |
| **BF-118** | On a site with `DISPLAY_UNITS=mmol`, Nightscout converts the four alarm thresholds from mmol/L **only when `BG_HIGH` is below 50**. An operator who sets only `BG_TARGET_TOP` and `BG_TARGET_BOTTOM` in mmol/L, as the README says to, leaves `BG_HIGH` at its mg/dL default of 260. So nothing is converted, and the targets are kept as **8.5 and 3.9 mg/dL**. `verifyThresholds` then rewrites `BG_LOW` from 55 to **2.9 mg/dL** (BF-67's rewrite). The result: **no low or urgent-low alarm can fire**, and **every reading raises "Warning HIGH"**, including a 45 mg/dL (2.5 mmol/L) low | `lib/settings.js:291` (conversion gated on `thresholds.bgHigh < 50` alone), then `verifyThresholds` `:302-325` (the `bgLow` rewrite at `:315-319`); `lib/plugins/simplealarms.js` `compareBGToTresholds`; unchanged between `v15.0.8` and `dev` `4f705217` (no diff to `lib/settings.js`) | **safety**: the low alarms a person believes are set do not exist, and a low is announced as a high. Bounded to `DISPLAY_UNITS=mmol` sites that set some thresholds in mmol/L but leave `BG_HIGH` unset or in mg/dL. The only trace is two `console.warn` lines on the server. Keep device alarms on | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8766, merge `e812a68c`: on an mmol site each threshold is read on its own, below 30 as mmol/L). Filed 2026-09-25 from the GitHub triage (issue #7729). Related to BF-67 and BF-86 but not either of them (see detail). **Reproduced** in-process through `lib/server/env.js` and `simplealarms` ([probe](../../../tools/lab/triage-2026-09/mmol-partial-thresholds.js)). Stored `bgHigh 260 / bgTargetTop 8.5 / bgTargetBottom 3.9 / bgLow 2.9`. At 45 mg/dL the result is "Warning HIGH", not a low alarm, and at 100 mg/dL it is also "Warning HIGH". Identical on `v15.0.8` and `dev`. Controls: all four set in mmol/L convert to 252/153/70/54 and raise "Urgent LOW" at 45. The two targets set in mg/dL on a mg/dL site raise "Urgent LOW" at 45 |
| **BF-119** | **`PUMP_WARN_ON_SUSPEND` never raises a warning.** With pump alerts on (`PUMP_ENABLE_ALERTS=true`) and `PUMP_WARN_ON_SUSPEND=true`, a devicestatus whose pump reports `status.suspended: true` raises **no** Pump notification. `updateStatus()` has two mistakes: it tests `warnOnSuspend` on the wrong object (a function parameter shadows the plugin, whose `warnOnSuspend` is set in `checkNotifications`), so the test is false in normal operation; and inside that branch it writes `result.status.level` before `result.status` exists, then replaces `result.status` anyway. Fixing only the first turns the silent miss into a `TypeError` on every suspended status. The pump pill still shows "suspended" | `lib/plugins/pump.js` `updateStatus` `:285-299` (test `:292`, early write `:293-294`, overwrite `:297`; plugin flag set `:85`; preference `:55`; called `:319`), identical on `v15.0.8` and `dev` `4f705217` | **safety (alarm)** — an alarm the operator explicitly switched on never fires; bounded to sites that set both `PUMP_ENABLE_ALERTS=true` and `PUMP_WARN_ON_SUSPEND=true`. Keep the pump's and the phone's own alerts on | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8767, merge `ecb63223`: the setting is read from the plugin's settings and the status is built first). Filed 2026-09-25 from the GitHub triage (issue #5622). **Reproduced** ([probe](../../../tools/lab/triage-2026-09/pump-suspend.js)): no Pump notification on `v15.0.8` and `dev` `4f705217`; the second mistake reproduced as a `TypeError` when the first is bypassed; both controls behave; a two-line fix sketch turns the probe green |
| **BF-120** | A clock view (`/clock/<face>`) **keeps showing its last reading as current once its data fetch starts failing**, for example when the network drops or the server is down. The reading's age, the stale grey background and the stale face are computed only when a fetch succeeds. A 30-minute-old reading stays on its in-range colour with the age it had when it arrived. On the default faces there is no age text until a reading is stale, so no age appears at all. Only the time of day keeps moving | `lib/client/clock-client.js`: the `client.query` error handler at `:56-58` only logs. `client.render` (`:66`) is called only from the success callback. The stale test is at `:185-189`, and the timers are set in `client.init` (`:298`/`:301` on `v15.0.8`, `:302`/`:305` on `dev` `4f705217`) | **safety**: someone following the clock can take an old glucose value for a current one, with nothing on the face to say it is old. Bounded to the clock views and to the time the fetch fails. The main page recomputes its own "time ago" on a timer (read) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8768, merge `e2bbeb66`: the clock's timer redraws from the last data before fetching). Filed 2026-09-25 from the GitHub triage (issue #7036). **Reproduced** in-process ([probe](../../../tools/lab/triage-2026-09/clock-stale-offline.js)): 30 minutes after the last successful fetch, with every later fetch failing, the face still says "Just now", the value has no `stale` class and the background is still in-range green. Identical on `v15.0.8` and `dev`. Control: the same run with fetches succeeding shows "30 minutes ago" and grey |
| **BF-121** | **Two carb entries recorded at the same time are stored as one**, and the other entry's carbs are lost in Nightscout. A v1 treatment write that carries no `identifier` and no `_id` is an upsert keyed on `created_at` + `eventType`, so the second entry replaces the first, keeping its `_id`. Loop's `syncIdentifier` and Trio's `id` are not part of that key. API v3 does the same when no `identifier` is sent (the computed identifier is built from `device`, `date` and `eventType`), and the websocket `dbAdd` drops the second entry and keeps the first. A v1 write can also replace a v3 record with the same `created_at` and `eventType`, which removes that record's `identifier` and `srvModified` | `lib/server/treatments.js` `upsertQueryFor` (fallback at `:376` on `v15.0.8`, `:372` on `dev` `4f705217`, `:399` on #8758 `ab7b22d6`); `lib/api3/shared/operationTools.js:97` `calculateIdentifier` and `lib/api3/generic/setup.js:95` `dedupFallbackFields`; `lib/server/websocket.js` `processSingleDbAdd` (`:514` / `:538` / `:567`) | **safety** (dosing-relevant data loss): the carbs Nightscout stores, shows, totals in reports and hands to followers are lower than what was entered, with no error. It does not change what Loop doses from, because Loop keeps its own carb store. Bounded to two entries with the same `eventType` at the identical time string. The careportal's and bolus wizard's back-dated entries are whole minutes, so that is where it is most reachable | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8780, merge `ff93fa94`, head `f3eb68de`). Fixed 2026-09-26 on branch `bf/same-time-treatments` `fc821024` (one commit on `dev` `e3adc91d`; option 3, maintainer 2026-09-26): client identity (`syncIdentifier`, `id`, `uuid`, `NSCLIENT_ID`) must match, and a write without one matches only a record without one (v1, and the socket `dbAdd` **exact** match only; corrected 2026-10-29: the socket's ±2 s similar match was not changed beyond always keying on `eventType`, see BF-209); carbs and insulin join the key for v1 writes without identity; the socket similar match always keys on `eventType`. Fixes v1-single, v1-array, v1-careportal, v3-then-v1, ws-similar and the tconnectsync bolus+extended, careportal-then-Loop and careportal 20 g/15 g cases; every one of 22 measured re-send shapes is unchanged. Left by design: v3 without identifier, socket `dbAdd` without identity (an edit after a lost ack stays stale), AAPS v3 bolus+carbs in the same ms; careportal same-minute same-amount entries cannot be distinguished. 18 new tests (10 fail on `e3adc91d`), suite 3189/0/3. Conflicts textually with `bf/v1-writes-v3-history` (the `websocket.js` requires, one input-validation expectation), resolved in a trial merge, 3215/0/3. Interacts with BF-09: its X1/X2 cases are fixed by this change; Z2, Z5, P2, B2 and C2 remain, and a BF-09 branch will conflict on the similar-match lines. Known issue with BF-136's fix, accepted by the maintainer 2026-09-26 (detail): an AndroidAPS v3 takeover of a same-millisecond v1 record makes a later identical v1 re-send a second record. Design measured 2026-09-25 on `dev` `e3adc91d` with a lab prototype (`lab/6a-fix-121` `a8ca1798`, worktree `crm-6a-fix-same-time-treatments`) switching three keys. Identity-aware matching fixes the Loop, v3-then-v1 and similar-match arms with no re-send regression across 19 client shapes. Adding amounts fixes the remaining arms but makes an AAPS edit after a lost id a duplicate on v3 and the socket. **Decision 2026-09-26 (maintainer): option 3**, identity-aware matching for v1 and the websocket, plus the carbs and insulin amounts in the key only for v1 REST writes that carry no client identity; AAPS v3 and the websocket `dbAdd` keys otherwise unchanged. Still stored as one after the fix (decided, detail): an AAPS v3 bolus and carbs in the same millisecond, both `Meal Bolus`; two careportal entries at the same minute with the same amount. Filed 2026-09-25 from the GitHub triage (issue #8185, a real report: Loop remote carbs 16 g then 4 g at one back-dated minute; the 16 g left Nightscout's chart, reports and daily total). **Reproduced** ([probe](../../../tools/lab/triage-2026-09/same-time-carbs.js)) on `v15.0.8` `92d08342`, `dev` `4f705217` and #8758 `ab7b22d6`, with identical output: 7 same-time arms store 1 record each (v1 single, v1 array, careportal shape, v3 without identifier, v3 then v1, socket `dbAdd`, socket ±2 s), and 4 controls store 2 (1 s apart through v1 and through the socket, distinct `identifier` through v1 and through v3). #8758 does not change it. The client-side claims are read |
| **BF-122** | **Records written, changed or deleted through API v1 never appear in API v3 history**, so a client that syncs with `/api/v3/<collection>/history/<time>` never receives them. History selects on the stored `srvModified` field. Only the v3 write handlers set it, and the v1 storage layer (`treatments`, `entries`, `devicestatus`, and the in-process writes that nightscout-connect makes) never does. A v1 PUT replaces the whole document, which drops the `srvModified` a v3 record had. A v1 DELETE removes the document outright, so there is no `isValid: false` tombstone for history to return. Plain v3 search does find the records, because it fills in `srvModified` from the record date when it reads them | `lib/api3/generic/history/operation.js:102` (filter on `srvModified`) and `:113`; `srvModified` is set only in `lib/api3/generic/create/insert.js:25`, `update/replace.js:29` and `patch/operation.js:77`; not set anywhere in `lib/server/treatments.js`, `entries.js` or `devicestatus.js` on `v15.0.8`, `dev` `4f705217` or #8758 `ab7b22d6` | **safety** (dosing-relevant sync gap). AndroidAPS NSClientV3 loads by date only on its first load and then polls history (read). So after that first load it would not receive carbs, insulin or temp targets entered in the Nightscout careportal or by a v1 uploader, would not receive v1-uploaded glucose readings when Nightscout is its BG source, and would not see v1 edits or deletions. Bounded to v3-history consumers on a site that also receives v1 writes. In the corpus that is AndroidAPS NSClientV3 alongside every v1 uploader: careportal, Loop, Trio, xDrip+, xdripswift, oref0 and nightscout-connect | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8775, merge `1157a8de`, head `4658b233`). Fixed 2026-09-26 on branch `bf/v1-writes-v3-history` `dbc4c5fc` (`718efddc`, the fix, plus two test commits, `d45987f7` and `dbc4c5fc`, which only renames the pinned v1 DELETE test to record the decision; three commits on `origin/dev` `e3adc91d`): `srvModified` is stamped on every v1, websocket and in-process write (`srvCreated` on insert) for every collection API v3 serves; a v1 PUT or `replaceOne` keeps the record's `identifier` and `srvCreated`; every writer, v3 included, takes `srvModified` from one monotonic server clock. The probe now finds the treatments, entries and devicestatus v1 arms and the v1 PUT arm in history. **v1 DELETE: decision 2026-09-26 (maintainer), keep hard delete** (option a of four), so the probe's v1 DELETE arm stays absent by decision and the probe exits 1 on that arm alone; a delete made in the careportal, Loop, Trio or xDrip+ still does not reach AndroidAPS. 30 new tests (26 in `718efddc`, 20 of which fail on `e3adc91d` with the original symptom; 4 in `d45987f7`), 24 break-it checks, suite 3196/0/3 on `718efddc` and 3200/0/3 on `d45987f7` (Node 22.23.2, MongoDB 7.0.43). The fix commit also fixes BF-135. Filed 2026-09-25 from the GitHub triage (issue #8244). **Reproduced** ([probe](../../../tools/lab/triage-2026-09/v1-writes-v3-history.js)) on `v15.0.8` `92d08342`, `dev` `4f705217` and #8758 `ab7b22d6`, with identical output. v1 POST to treatments, entries and devicestatus, a v1 PUT and a v1 DELETE: all absent from v3 history. Controls present: v3 POST to the three collections, v3 DELETE, and the v1 record once `srvModified` is set on it by hand. #8758 does not change it. The AndroidAPS side is read, not run |
| **BF-123** | When AndroidAPS switches to a profile **at a percentage** (for example 150%), Nightscout names the active profile "… (150%)" but **reports the unscaled scheduled basal, ISF and carb ratio**. AAPS uploads the Profile Switch with `percentage` and `timeshift` and a `profileJson` that it deliberately does not scale. Nightscout applies `percentage` only when the treatment also carries `CircadianPercentageProfile`, which no current AAPS sends | `lib/profilefunctions.js` `getValueByTime` `:124-172` (`isCcpProfile` at `:128`); read by `getTempBasal` (`:486` on `v15.0.8`, `:491` on `dev`), and so by the basal pill, the chart's basal line, and the Bolus Wizard Preview and IOB/COB plugins (read); same logic on `v15.0.8` and `dev` `4f705217` | **correctness, dosing-relevant display**: the scheduled basal and the ISF/IC that Nightscout shows and uses in its own calculations are wrong by the switch's percentage while it lasts. Bounded to AAPS percentage switches other than 100%. Temp basals, which AAPS uploads as absolute rates, are shown correctly. AAPS's own dosing is not affected | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8774, merge `f0174d05`, head `9d2e9c24`). Fixed 2026-09-25 on branch `bf/profile-switch-percentage` `5a895b49` (one commit on `origin/dev` `e3adc91d`): an AndroidAPS 3.x switch (embedded `profileJson`, numeric `percentage`, `timeshift` in ms, no `CircadianPercentageProfile`) is read as AndroidAPS reads it: basal × pct/100, ISF and IC × 100/pct, targets unscaled, schedules looked up at t − (timeshift truncated to whole hours). The `CircadianPercentageProfile` path is unchanged and stays so: maintainer decision 2026-09-26, not a defect to fix. Probe exit 1 → 0; 35 new tests; suite 3205/0/3 (Node 22.23.2, MongoDB 7.0.43). Not checked in a browser (chart basal line, reports). Filed 2026-09-25 from the GitHub triage (issue #7771). **Reproduced** in-process ([probe](../../../tools/lab/triage-2026-09/profile-switch-percentage.js)): with an AAPS-shaped 150% switch active, basal reads 1.0 U/h (profile 1.0), ISF 50 and IC 10. With `CircadianPercentageProfile: true` added, it reads 1.5, 33.33 and 6.67. Identical on `v15.0.8` and `dev`. AAPS side **read** |
| **BF-124** | **The chart tooltip of a treatment with carbs or insulin shows its BG in the wrong units when the display units differ from the profile's units.** `treatmentTooltip` converts `treatment.glucose` whenever `settings.units` differs from `profile.getUnits()`, and ignores the treatment's own `units`. The careportal stores a BG in the display units (`units: settings.units`), so on an mmol/L site with an mg/dL profile a Meal Bolus entered with BG 5 shows **BG 0.3**; on an mg/dL site with an mmol/L profile, 90 shows **1621**. A record stored in mg/dL on a site whose display and profile are both mmol/L is shown unconverted (**90**). A BG Check with no carbs or insulin uses the other tooltip, which prints the stored value, so it looks right; this is why sites with the same display setting disagree (their profiles differ). The stored record is unchanged | `lib/client/renderer.js` `appendTreatments` → `treatmentTooltip` `:638-645` on `v15.0.8`, `:641-648` on `dev` `4f705217`; careportal writes `units` at `lib/client/careportal.js:321` (both refs) | **correctness** — a wrong number in a tooltip next to a treatment, off by a factor of 18; bounded to sites whose profile units differ from their display units (or records whose units differ from the profile's), and to treatments with carbs, insulin, protein or fat | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-03 (PR #8801, merge `68262e86`, head `affbc8fd`); ( `lib/client/renderer.js` +13/−3: the tooltip converts from the record's own units, falling back to the profile's, with `mmol/L` read as mmol; 14 tests, 7 of which fail on `74942ec6` with the numbers below; in Chromium a careportal Meal Bolus with BG 5 on an mmol/L site with an mg/dL profile shows 0.3 on `dev` and 5 on the branch; full suite 3552/0/4; queue `BFQ-124`). Filed 2026-09-25 from the GitHub triage (issue #5940). **Reproduced** ([probe](../../../tools/lab/triage-2026-09/tooltip-bg-units.js)), in-process in jsdom with the tree's own renderer and d3: BG 0.3 / 1621 / 90 on `v15.0.8` (d3 5) and `dev` `4f705217` (d3 7); four controls behave; a fix sketch keyed on `treatment.units` shows 5 / 90 / 5 **Fix in 15.0.9 (maintainer, 2026-10-02):** branch `bf/tooltip-bg-units` in preparation (queue `BFQ-124`). |
| **BF-125** | **On a site whose language is not English, IFTTT Maker alarm events are named with the translated level word**, so applets keyed on `ns-warning`, `ns-urgent` or `ns-<level>-<plugin>` never fire; only the generic `ns-event` still matches. `sendMakerEvent` names the event from `levels.toLowerCase(level)`, which is the **display** label run through the site's translation (`ns-осторожно` in Russian, `ns-warnung` in German). Separately, an alarm's dedup key is stored for 30 s and extended to 15 min only when a Pushover or Maker send reports success, so when the Maker call fails (and no Pushover send succeeds) the same alarm is sent again at the next check after 30 s. The second half does not depend on the language: with a successful call, a Russian site is suppressed like an English one | `lib/server/pushnotify.js` `sendMakerEvent` `:124-144` (name `:131`), dedup `:50`, success TTL `:100`, `:141`; `lib/levels.js` `toDisplay`/`toLowerCase` `:17-37`; `lib/plugins/maker.js` `makeRequests` `:82-97`; `lib/server/bootevent.js` `ctx.levels.translate = ctx.language.translate` (`:218` / `:247`); identical on `v15.0.8` and `dev` `4f705217` | **safety (alarm delivery)** — IFTTT alarms configured per level never arrive; bounded to sites that use IFTTT Maker with a non-English `LANGUAGE` (28 of 29 non-English languages on `v15.0.8`, 30 of 30 on `dev`, translate "Warning" or "Urgent"). The resend is a nuisance (repeat every ~minute) bounded to failing Maker calls. Keep the phone's and devices' own alarms on | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8773, merge `e759a989`, head `54bf05d2`). Fixed 2026-09-26 (half 1, the event name, repaired; half 2 kept by decision) on branch `bf/maker-level-names` `2f50ada9` (one commit on `origin/dev` `e3adc91d`): Maker event names come from a new `levels.toKey` (the untranslated level), so every language sends `ns-warning`, `ns-urgent` and `ns-<level>-<plugin>`. Probe exit 1 on `e3adc91d`, 0 on `2f50ada9`; 11 new tests; suite 3181/0/3 (Node 22.23.2, MongoDB 7.0.43). Half 2 (a resend about every 30 s after a failed call) is left unchanged by design: 2015 commits `f805633f` and `ea745065` say a failed send is retried; the branch's tests now pin that behaviour. **Decision 2026-09-26 (maintainer):** keep it; a failed Maker call keeps being retried about every 30 s. Release note: a site that renamed its applets to the translated names must rename them back. Filed 2026-09-25 from the GitHub triage (issue #8104). **Reproduced** ([probe](../../../tools/lab/triage-2026-09/maker-language.js)), in-process with a local stub in place of IFTTT: translated names for `ru` and `de` on `v15.0.8` and `dev` `4f705217`, `en` control correct; resend after 45 s only when the call fails. Why a real IFTTT call fails in the reporter's setup was **not reproduced** |
| **BF-126** | **One authorization subject stored without a `name` ends the server process, and every restart after it, until the row is removed from MongoDB.** The subject-creation path stores what an admin sends without requiring a name (on `dev`, #8754's field allow-list keeps `name` but does not require it). The reload that follows every subject write, and the one at boot, derive each subject's access token from `subject.name.toLowerCase()`, which throws a `TypeError` on the nameless row inside a database callback, so the process exits. The admin page's form always sends a string, so the path is reached through the API, not the page | `lib/authorization/storage.js` `reload()` (`:161`; subject token `:190` on `v15.0.8`; `:220`, `:256` on `dev` `4f705217`); `create()` accepts the row (`storage.createSubject` `:130` on `v15.0.8`, `:189` with `SUBJECT_FIELDS` `:51` on `dev`); `lib/authorization/endpoints.js` subject creation `:44` / `:48` | **availability** — a persistent outage until someone edits the database by hand; bounded to a caller with admin rights (`admin:api:subjects:create`) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8769, merge `fbaa4a2a`: a subject or role without a usable name is refused, and one already stored is skipped at load). Filed 2026-09-25 from the GitHub triage (issue #7110). **Reproduced** (probe held outside this repository), booted server on MongoDB 7: on `v15.0.8` and `dev` `4f705217` the process exits with code 1, and the reboot exits the same way; removing the row restores both. Control (a named subject) keeps the server up |
| **BF-127** | On a site that denies anonymous reads (`AUTH_DEFAULT_ROLES=denied`), a viewer who opened Nightscout with an access token in the address and then picks a view from the **Clock** menu gets a **blank clock**. The menu links are plain paths, the clock page looks for a token only in its own address, and the main page does not keep the token anywhere the clock can read it. So the clock's requests go out without a token and are refused, and nothing is drawn. Nothing on the page says why | `views/index.html:176-179` (menu links `/clock/bgclock`, `/clock/clock-color`, `/clock/clock`, `/clock/config`); `views/clockviews/clock.html:36-61` (token only from `location.search`; `client.init()` only in `script.onload`, no error path); `lib/client/clock-client.js:35-63` (the same for `/api/v2/properties`); same on `v15.0.8` and `dev` `4f705217` | **availability**: the clock views are unusable from the menu for token viewers on a denied site. No wrong value is shown. Bounded to sites with anonymous reads denied, viewers who use a token rather than the API secret, and clocks opened from the menu. Opening `/clock/<face>?token=…` directly works | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-03 (PR #8802, merge `1ad03e29`, head `b13b7a3a`). The Clock menu links carry the page's own token, a clock answered 401 says "Not authorized" instead of drawing nothing, and the clock designer's link encodes the face and the token (CodeQL `js/xss-through-dom` alert 126 fixed by `b13b7a3a`; alert 127, raised on an older merge ref, dismissed as a false positive by the maintainer); 11 tests; in Chromium on a denied site with a readable token, the three clocks on `dev` `68262e86` are blank and the branch's draw; full suite 3563/0/4 on `b13b7a3a`; queue `BFQ-127`. Filed 2026-09-25 from the GitHub triage (issue #7377). **Reproduced** ([probe](../../../tools/lab/triage-2026-09/clock-token-link.js)). Booted server, `AUTH_DEFAULT_ROLES=denied`, MongoDB 7: `/clock/clock-color` answers 200, and `/api/v1/status.js` and `/api/v2/properties` answer 401 without a token and 200 with one. In-process, the clock at the menu link draws nothing, and with `?token=` it draws the value. Identical on `v15.0.8` and `dev` **Goes into 15.0.9 (maintainer, 2026-10-02).** |
| **BF-128** | **On a site whose display units are mmol/L, `/pebble?units=mgdl` returns the reading in mg/dL but the delta (`bgdelta`) in mmol/L**, unlabelled: a reading of 90 mg/dL falling 2 mg/dL comes back as `sgv "90"`, `bgdelta -0.1`. The middleware turns `?units` into `req.mmol`, which picks the reading's units, but `prepareSandbox` only ever forces the sandbox **to** mmol; it never forces mg/dL, so the delta keeps the site's units. The opposite request (`?units=mmol` on an mg/dL site) is consistent | `lib/server/pebble.js` `prepareSandbox` `:143-154` (only-mmol override `:146-148`), middleware `:177`; delta scaled by site units in `lib/plugins/bgnow.js:171`; identical on `v15.0.8` and `dev` `4f705217` | **correctness** — a watch face showing a delta 18 times too small, in the wrong units, next to a correct reading; bounded to mmol/L sites whose client asks `/pebble` for mg/dL | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8777, merge `d613c35f`, head `4864d679`). Fixed 2026-09-25 on branch `bf/pebble-delta-units` `aa224c69` (one commit on `origin/dev` `e3adc91d`): `addDelta` uses `delta.mgdl` unless mmol is requested; the sandbox units are unchanged, because switching them (the fix shape first written here) gives a wrong `bwp` (measured below). Probe exit 1 → 0; 21 new tests; suite 3191/0/3 (Node 22.23.2, MongoDB 7.0.43). Filed 2026-09-25 from the GitHub triage (issue #6220). **Reproduced** ([probe](../../../tools/lab/triage-2026-09/pebble-units.js)), in-process through the pebble middleware and handler: `bgdelta -0.1` with `sgv "90"` on `v15.0.8` and `dev` `4f705217`; three controls consistent. The same branch carries BF-139 (`b58b937c`) and BF-138 (`b3db0f36`) on top of `aa224c69`, in one PR (maintainer decision 2026-09-26); one BF-128 test expectation changed by design, because `bwpo` now moves with `?units=mgdl`; suite on `b3db0f36` 3216/0/3 |
| **BF-129** | `GET /api/v1/entries/<id>.json` for a 24-hex id that **names no entry answers HTTP 500** with "No such id", where a read that finds nothing answers 200 and `[]`. The route sets `res.entries_err` when `getEntry` returns nothing, and the formatter answers any `entries_err` with 500. On #8758 the route also accepts an upper-case id, so a request that was answered as a `spec` on 15.0.8 (200, `[]`) now reaches the 500 | `lib/api/entries/index.js` `GET /entries/:spec` (`res.entries_err = 'No such id…'`); `v15.0.8` `92d08342` and #8758 `ab7b22d6` (`isId` accepts either case since `a612a26f`) | **low** — a lookup of a missing or deleted reading reads as a server fault; a client that retries on 500, or treats it as an outage, is misled. The consumer survey finds no corpus client that fetches an entry by id | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8772, merge `f1151832`, head `b18c4a1e`). Fixed 2026-09-25 on branch `bf/entries-unknown-id` `f79dc732` (one commit on `origin/dev` `e3adc91d`): an unknown 24-hex id answers 200 `[]`, as every other v1 read that matches nothing (200 `[]` chosen over 404); a storage fault still answers 500; the swagger description says so. 11 new tests; suite 3181/0/3. **Reproduced** 2026-09-25 (Node 22.23.2, MongoDB 7.0.43): an unknown lower-case id answers 500 and an upper-case one 200 `[]` on `v15.0.8`, both 500 on `dev` `e3adc91d`, both 200 `[]` on the branch. Found 2026-09-25 by the #8758 freeze review (queue BFQ-129) |
| **BF-134** | Every Loop remote command (override, override cancel, remote carbs, remote bolus) **leaves a connection to Apple's push service open for the life of the process**. `lib/server/loop.js` builds a new `@parse/node-apn` Provider per command and never calls `shutdown()`; each provider's client keeps its HTTP/2 session open with a 60 s ping, and its heartbeat interval (holding the client and its signed token) stays even after Apple closes the connection. Commands refused after the settings checks also built a provider | `lib/server/loop.js` `sendNotification`, with `@parse/node-apn` 5.2.3 `lib/client.js`; `v15.0.8` `92d08342` and `dev` `4d9ecc3b` | **availability / resource** — one connection and one timer per remote command, growing until restart; bounded to sites with Loop remote commands configured (a key and a device token); Apple's idle closes end the connections but not the timers | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8770, merge `e3adc91d`: the provider is built just before the send and shut down when it settles). **Reproduced**: after 1/5/20 commands, 1/5/20 sessions and heartbeat intervals remain on `v15.0.8` and `dev`, 0 on the branch; after a server GOAWAY the sessions close but all 20 intervals stay live. Controls: one push leaves 1; `shutdown()` leaves 0. Found 2026-09-25 from the #8419 test hang |
| **BF-133** | The carbs-on-board (COB) pill's **"last carbs" detail can name an older carb entry than the newest one**: `cob.js` takes `lastCarbs` as the last carb treatment in the order of the treatments array, not the one with the latest time. The array is out of time order whenever the server holds a treatment written through API v3 without `mills` (BF-146), and after an edit that is the usual case. The same disorder can also change the COB total (BF-146) | `lib/plugins/cob.js` `fromTreatments` (`lastCarbs = treatment` in array order); the cause is in `lib/api3/storage/mongoCachedCollection/index.js` (BF-146); `v15.0.8` `92d08342`, `dev` `4f705217`, #8758 `ab7b22d6` and `e9dbb1fb`, `699eb5fa` | **low** for the detail line on its own — it (and `/api/v2/properties` `cob.lastCarbs`) names the wrong carb entry. The COB total's error is BF-146's. Do not rely on the detail line for the time of the last carbs | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 with BF-146 (PR #8784, merge `ce30a94d`, head `d235bdf6`; the fix is its first commit `db99bba4`);: with every held treatment carrying `mills`, the array is in time order and `lastCarbs` is the newest carb entry. Found 2026-09-25 by the 15.0.9 A/B soak (queue BFQ-133). **Reproduced**: raw `/api/v2/properties` replies at ticks 45 to 63 of one soak run; cause traced by RC run 019 (`04a873ce`); the branch's test (a v3 write, then an edit of an older carb entry) names the older entry on `699eb5fa` and on `v15.0.8`, and the newest on `db99bba4` and `ce30a94d` (RC run 020, all six suite cells). `cob.js` still takes array order; no separate change to it was made |
| **BF-135** | **A record that AndroidAPS deletes keeps counting on the site.** AndroidAPS deletes by marking the record `isValid: false` (an API v3 DELETE, or a websocket `dbUpdate` from its v1 client), and API v3 search and history honour that. Every other reader ignores it: v1 reads, the data loader and so COB, IOB and the chart, the server cache, `/api/v1/profile/current` and `/api/v2/properties` keep serving and counting the record. Outside API v3, only the `OpenAPS Offline` handling checks `isValid` | `lib/data/ddata.js:351` (the one `isValid` check outside API v3); the v1 storage reads in `lib/server/treatments.js`, `entries.js`, `devicestatus.js`, `profile.js` and `food.js`, `lib/server/cache.js`, and the websocket `dbAdd` dedup lookup; `v15.0.8` `92d08342` and `dev` `e3adc91d` | **safety** (dosing-relevant display): carbs or insulin deleted in AndroidAPS, or through any API v3 DELETE, keep counting in the COB and IOB Nightscout shows and hands to followers, so both are overstated with no error. Bounded to records deleted by soft delete. Check COB and IOB in the app that doses | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8775, merge `1157a8de`, head `4658b233`). Fixed 2026-09-25 on branch `bf/v1-writes-v3-history` `718efddc` (the BF-122 commit, on `origin/dev` `e3adc91d`; the branch head `d45987f7` adds tests to `tests/soft-deleted.jl1.test.js`): `isValid: false` counts as deleted everywhere except v3 search and history; COB 40 g → none on both delete paths. Maintainer decision 2026-09-25: goes into 15.0.9 with BF-122 on the same branch. Found 2026-09-25 by the journey lab (JL-1). **Reproduced** on `v15.0.8` `92d08342` and `dev` `e3adc91d`: 40 g carbs → COB 40 → AndroidAPS v3 delete → COB still 40; the same through the AndroidAPS v1 socket `dbUpdate` |
| **BF-136** | **An AndroidAPS treatment that API v3 matches to a record written through API v1 is refused, and never reaches Nightscout.** A v3 POST with no `identifier` that finds an existing record with the same `created_at` and `eventType` becomes an update (deduplication), and the update validator compares fields a client may not change (among them `date`, `app`, `device` and `isValid`) with the stored record. A v1-born record has no `app`, `device` or `isValid`, and a careportal-shaped one has no `date` either, so the write is answered 400: on `date` for a careportal-shaped record, and "Field app cannot be modified by the client" when the v1 record carries a `date`. A v3 PUT of a v1-born record is refused on `date` whether or not `app` is sent. A v3 PATCH carrying `isValid: true`, which AndroidAPS sends on every update, is refused with "Field isValid", so every AndroidAPS edit of a v1-born record (for example a careportal temp target changed in AndroidAPS) was silently dropped. Deletes are not affected. AndroidAPS treats the 400 as final and advances its upload cursor (`NSClientV3Plugin.kt:1019`, `DataSyncSelectorV3.kt:256`, read), so it is never retried. (Corrected 2026-09-26: the row first said the refusal was always on `app`) | `lib/api3/generic/update/validate.js:21-43` (immutable fields `:21-22`, check `:39-42`); the dedup that turns the POST into an update, `lib/api3/generic/create/operation.js:43`, `:52`, with the treatments fallback `created_at` + `eventType` (`lib/api3/generic/setup.js:95`); identical on `v15.0.8` `92d08342` and `dev` `e3adc91d` | **safety** (dosing-relevant data loss in Nightscout): the AndroidAPS entry is missing from Nightscout's COB, IOB, chart, reports and what followers see, with no error on the site. The phone's own dosing is unaffected: AndroidAPS keeps its own record. Bounded to an AndroidAPS upload that lands on the `created_at` and `eventType` of a record written through v1 (for example the same meal entered in the careportal and on the phone at the same time), and to v3 edits of v1-born records | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8776, merge `13f235e9`, head `962d189b`). Fixed 2026-09-26 on branch `bf/api3-app-field-v1-records` `df6c04bc` (one commit on `dev` `e3adc91d`): in `isSameAsStored` (`lib/api3/generic/update/validate.js`, used by POST dedup, PUT and PATCH) a field the stored record lacks is accepted when it contradicts nothing: `app` and `device` take their first value; `isValid` `true` is accepted (`false` stays refused); `date` only if it equals the stored `created_at` instant; `identifier`, `utcOffset`, `eventType` and the server fields stay strict. [Probe](../../../tools/lab/triage-2026-09/api3-app-field.js): exit 1 on `v15.0.8` `92d08342` and `dev` `e3adc91d` (3 of 13 arms), exit 0 on `df6c04bc` (13 of 13), 15 controls pass. 16 new tests (9 fail on `dev`), suite 3186/0/3; with BF-122's `718efddc` 3212/0/3. Trade-off, pinned by a test: v3 fallback dedup (`created_at` + `eventType`, amounts not compared) now replaces a same-millisecond v1 record, so careportal 20 g becomes AndroidAPS 30 g and the careportal `notes` and `enteredBy` are lost; before, the AndroidAPS entry was lost instead. Rare: careportal times are whole minutes. With BF-121's fix as well, a later identical v1 re-send of the taken-over record is stored again, a known issue accepted by the maintainer 2026-09-26 (BF-121's detail). **Decision 2026-09-26 (maintainer):** fixed in 15.0.9. **Reproduced** 2026-09-25 on `v15.0.8` `92d08342` and `dev` `e3adc91d`: 20 g carbs as a v1 `Meal Bolus`, then the same time as a v3 `Meal Bolus` from app `AAPS` with no identifier: the v3 write is answered 400 and the stored record is the v1 one. The v3 PUT refusal was measured on both builds. The AndroidAPS side is read |
| **BF-137** | **With more than one IFTTT Maker key, an alarm's Maker calls run out of order, and a key whose call fails is not retried.** `MAKER_KEY` may hold several keys separated by spaces. `makeKeyRequests` calls the step callback once per key, but `makeRequests` runs its three steps (`ns-event`, `ns-<level>`, `ns-<level>-<plugin>`) with `async.series` (async 0.9.2), which expects one callback per step. With 2 keys an alarm made 6 requests in interleaved order and the final callback ran 4 times. When one key's call succeeds and another's fails, the success extends the alarm's dedup key to 15 minutes, so the failed key gets no retry (BF-125's 30-second retry assumes one key) | `lib/plugins/maker.js` `makeRequests` `:82-97`, `makeKeyRequests` `:98-104` (a callback per key, `:101-103`); keys split on spaces `:10-14`; `lib/server/pushnotify.js` success TTL `:141`; `async` `^0.9.2`; identical on `v15.0.8` `92d08342` and `dev` `e3adc91d` (read) | **low** — an IFTTT alarm to one of several keys can be missed for up to 15 minutes when that key's call fails; the event order is scrambled. Bounded to sites with more than one Maker key | yes | **merged 2026-10-25** (PR #8837, cut 2, merge `eb44a9c2`; fix commit `af7ba73a` "fix: preserve Maker delivery across recipient failures"; not in any release); recorded by session f4's alarms lane, with `tests/maker-delivery.test.js` on `dev` as its test. History: **Decision 2026-09-26 (maintainer):** after 15.0.9. **Reproduced** in-process 2026-09-25 with two keys (6 requests, interleaved, 4 final callbacks); the reproduction script was not retained. The missed retry follows from the 15-minute key (read). The code was identical on `v15.0.8` and `dev` before the fix (read). Queue `BFQ-137` |
| **BF-138** | **`/pebble` asked for the units the site does not use computes the Bolus Wizard Preview against settings in the other units.** On an mg/dL site asked for `?units=mmol`, `prepareSandbox` switches the sandbox to mmol/L while the profile's sensitivity and targets stay in mg/dL, so `bwp` and `bwpo` compare an mmol/L reading with mg/dL settings. On a booted server the usual wrong output on an mg/dL site asked for mmol is `bwp` −0.96 (right by coincidence) with `bwpo` 23.2, an mg/dL number in an mmol response, because of BF-139; `bwp` −2.17 and `bwpo` −61.8 (site values −0.96 and 23; sensitivity 70, targets 90-126, 1 U given 30 min before) appear only in-process on fresh data, or between a data load and its evaluation. On an mmol/L site asked for mg/dL, `bwpo` stays in mmol/L (1.3) next to an mg/dL reading, unlabelled | `lib/server/pebble.js` `prepareSandbox` `:143-154` (mmol switch `:146-148`), BWP fields `:95-99`; `lib/plugins/boluswizardpreview.js`; the same on `v15.0.8` `92d08342` and `dev` `e3adc91d` | **safety** (dosing-relevant display on a watch face): the bolus wizard preview a watch face shows is wrong in size and sign, with nothing marking it. Bounded to clients that ask `/pebble` for the units the site does not use | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8777, merge `d613c35f`, head `4864d679`). Fixed 2026-09-26 on branch `bf/pebble-delta-units` `b3db0f36` (after `b58b937c`, BF-139, on `aa224c69`, BF-128; one PR): `iob`, `cob` and `bwp` are computed in a sandbox in the site's units; `bwpo` is converted to the requested units; `bwp` is not converted. Of 18 combinations of site units and request, only `bwp`/`bwpo` change, in the two mismatched ones (plus BF-128's delta). Suite on `b3db0f36` 3216/0/3 (25 new: 4 BF-139, 21 BF-138). Found 2026-09-25 while fixing BF-128. **Decision 2026-09-26 (maintainer):** fixed in 15.0.9 with BF-128, on `bf/pebble-delta-units`, one PR. **Reproduced** in-process 2026-09-25 on `v15.0.8` and `dev`, and on a booted server 2026-09-26 (corrected figures in this row) |
| **BF-139** | **A `/pebble` request can change the units of glucose values other requests read.** The sandbox a `/pebble` request builds shares the server's reading objects: `ddata.clone()` is a shallow copy, and `sbx.scaleEntry` (called by `bgnow` for each reading) writes `entry.scaled` onto the reading when it is not already set. A request in units other than the site's can therefore leave readings scaled in its units, and until the next data load other readers of the same objects can see values in the wrong units. It reaches the server's own alarm evaluation (reproduced on a booted server 2026-09-26): that evaluation could judge a reading in the wrong units and raise a false low alarm, and values shown by `/api/v2/properties`, Alexa and Google Home could be wrong until the next data load. Described by mechanism only; **decision 2026-09-26 (maintainer):** public PR with the mechanism and no reproduction recipe, as for BF-70 / #8743 | `lib/data/ddata.js` `clone` `:109-111` (shallow); `lib/sandbox.js` `scaleEntry` `:258-268`; `lib/plugins/bgnow.js:85`; `lib/server/pebble.js` `prepareSandbox` `:143-154`; the same on `v15.0.8` `92d08342` and `dev` `e3adc91d` (read) | **safety** (alarm integrity), raised 2026-09-26 from correctness: glucose values in the wrong units on other readers until the next data load, and it reaches the server's own alarm evaluation, which could raise a false low alarm | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8777, merge `d613c35f`, head `4864d679`). Fixed 2026-09-26 on branch `bf/pebble-delta-units` `b58b937c` (on `aa224c69`, BF-128): the `/pebble` sandbox gets its own copies of the readings without a stored scaled value. Noticed 2026-09-25 while fixing BF-128. **Decision 2026-09-26 (maintainer):** fixed in 15.0.9 with BF-128, on `bf/pebble-delta-units`, one PR. **Reproduced** on a booted server 2026-09-26: it reaches the server's own alarm evaluation. Disclosure decided 2026-09-26: public PR, mechanism only |
| **BF-142** | On `dev` since #8758, **API v3 DELETE answers 404 for a record whose stored `identifier` is `0` or an array** (`[null]`, `[""]`, `["", "other"]`), while v3 GET returns the same record under its `_id`. API v1 entries and devicestatus store any `identifier` value; v1 treatments refuse a non-string one. `normalizeDoc` shows a falsy identifier (`0` included) as the `_id`, and GET finds the record through `filterForOne`, which matches by `_id` whatever the identifier is; the delete (`filterForEveryForm`) reaches a record through its `_id` only when `identifier` is absent, `null` or `""` (#8778), and excludes arrays by design, so soft and permanent DELETE find nothing and the record stays valid | `lib/api3/storage/mongoCollection/utils.js` `filterForEveryForm` (the `_id` fallback narrowed by #8758's `cb7d4110` for BF-117, widened to `null`/`""` by #8778's `15f01f33`) against `normalizeDoc` and `filterForOne`; on `origin/dev` `ff93fa94`; not on `v15.0.8` | **low** — a v3 delete the client sees refused while the record keeps counting; no known client writes these identifier shapes (AndroidAPS, the only corpus client that deletes through v3, omits a null identifier and sends strings) | yes (once 15.0.9 ships) | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8783, merge `699eb5fa`, head `1c3aeb8c`);: the maintainer reversed the deferral on 2026-09-26. The v3 delete's `_id` fallback now takes exactly the stored identifiers `normalizeDoc` shows as the `_id` (absent, `null`, `""`, `0`, `false`, `NaN`), so `0` and `false` delete as on `v15.0.8`; arrays, which v3 GET shows as stored, stay out of the fallback as #8778 and BF-117 intend and still answer 404 where `v15.0.8` deletes them. 30 new tests (18 red on `ce7d754a` with GET 200 then DELETE 404); suite 3458/0/3 (`ce7d754a` 3428/0/3). **Reproduced** 2026-09-26 ([probe](../../../tools/lab/triage-2026-09/api3-empty-identifier-delete.js), direct-insert and v1 entries/devicestatus arms, Node 22.23.2, MongoDB 7.0.43): on `v15.0.8` `92d08342` GET 200 and soft DELETE 200 (isValid false) for all six shapes; on `ff93fa94` GET 200 and soft DELETE 404 for all six |
| **BF-145** | **API v3 PATCH and PUT by the id that v3 GET shows do not find a record stored with identifier `null`, `""` or `0`.** For such a record `normalizeDoc` shows its `_id` as the identifier, but PATCH and PUT look records up with `identifyingFilter`, whose `_id` fallback requires the identifier to be absent. So PATCH by that id answers 404, and PUT by that id inserts a second record (201, two stored) instead of replacing the first. The same on `v15.0.8` `92d08342`, so not a regression; DELETE was aligned with GET by BF-140 (#8778) and BF-142 (#8783) | `lib/api3/storage/mongoCollection/utils.js` `identifyingFilter` (used by `modify.js` for PATCH and PUT) against `normalizeDoc`'s `!doc.identifier` fallback | **low** — no client in the corpus is known to write an identifier of `null`, `""` or `0` in normal use (AndroidAPS omits a null identifier); where one exists, a v3 edit of that record is lost (PATCH) or duplicates it (PUT) | yes | **merged 2026-10-26** (PR #8845, commit `d4566292`, merge `900abf7a` at 11:34:16Z; not in any release). **fixed 2026-10-25** on branch `bf/16.0.0-record-identity` `d4566292` (**in PR #8845 to `dev`**, head `bf37858e` after merging `dev` `428b20b7`, pending push; the remote shows `539856ef`; session f4's identity lane): `identifyingFilter` uses the same "no identifier of its own" clause as `filterForEveryForm`, so PATCH by the shown id answers 200 instead of 404, PUT replaces instead of storing a second record, and a v3 POST whose `identifier` is such a record's `_id` deduplicates; a record with its own non-empty identifier stays unreachable by `_id` (BF-117). History: filed 2026-09-26; after 15.0.9 (maintainer, 2026-09-26). Found by the BF-142 fix work: **run** on `v15.0.8` `92d08342`, `dev` `ce7d754a` and `1c3aeb8c` for `null`, `""` and `0` (PATCH 404; PUT 201 with two records), read for other falsy values. Probe: `tools/lab/triage-2026-09/api3-empty-identifier-delete.js` (its PATCH/PUT arm). Queue `BFQ-145` |
| **BF-146** | **A treatment written through API v3 enters the server's in-memory copy without `mills`**, the time field every v1 write path adds (`ddata.processRawDataForRuntime`, from `created_at`). Once the server holds enough treatments to load incrementally (it then refetches only its most recent minutes from MongoDB), a v3 record dated before that window, or an older record edited through v3, stays in memory without `mills` until restart or until it ages out. Consequences, all measured: (1) the treatment-based insulin on board (IOB) and COB leave that record out, on the server and in the page data sent to the browser; (2) the treatment sort compares `NaN` for it, so the array is out of time order, COB's "last carbs" names an older entry (BF-133), and the COB total, whose carb decay is chained in array order, can count carbs that have already been absorbed again (34.5 g where the time-ordered answer is 10 g in the branch's test). A v1 record of the same age, and a v3 record inside the refetch window, are counted. A device status written through v3 has the same gap: `GET /api/v1/devicestatus` served from memory sorts by `mills`, so a late v3 status is placed after every other one and can fall outside the requested count | `lib/api3/storage/mongoCachedCollection/index.js` `updateInCache` (emits the stored document as it is) against the v1 emitters in `lib/server/treatments.js` and `lib/server/devicestatus.js`; `lib/api/devicestatus/index.js` (the in-memory read); read by `lib/data/dataloader.js` (sort by `mills`), `lib/plugins/iob.js` and `lib/plugins/cob.js`; `v15.0.8` `92d08342` and `dev` `699eb5fa` | **medium** — dosing-relevant numbers derived from treatments can be wrong: a late or edited AndroidAPS bolus or carb entry missing from IOB and COB, and a COB total that can be too high. Where the uploading app reports a current IOB or COB in device status (an AndroidAPS site that uploads its device status does), the pill shows that value instead; the treatment-derived values remain in `/api/v2/properties` and the browser's own calculation | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8784, merge `ce30a94d`, head `d235bdf6`; two commits on `origin/dev` `699eb5fa`: `db99bba4` treatments, `d235bdf6` device status, the latter by maintainer decision 2026-09-26 for consistency);: the cached wrapper passes treatments and device status through the same helper as the v1 paths; nothing stored changes. 15 new tests, 10 red on `699eb5fa` and on `v15.0.8` with the original symptoms, 5 controls green on both; suite 3473/0/3 (`699eb5fa` 3458/0/3). Found by RC run 019 (`04a873ce`, trace T1). **Reproduced** 2026-09-26 (Node 22.23.2, MongoDB 7.0.43). RC run 020 on `ce30a94d`: 3473/0/3 in six cells; [probe](../../../tools/lab/rc-soak/probe-v3-late-mills.js) exit 0 on `ce30a94d`, 1 on `699eb5fa` and `v15.0.8` (late v3 bolus and carbs not counted, late v3 status missing from the default v1 read). Same code on 15.0.8, not a regression |
| **BF-147** | Two `package.json` `overrides` hold a package **inside a published advisory range**: `"ajv@^6.0.0": "6.12.6"` (GHSA-2g4f-4pwh-qvx6, fixed in 6.14.0) and `request > form-data: "2.5.5"` (GHSA-hmw2-7cc7-3qxx, high, fixed in 2.5.6). `overrides` wins over every declared range, so `npm audit` reports `form-data` as having no fix and routes the `ajv` fix through a `style-loader` major, although a patch release satisfies both. The same mechanism as BF-43 and BF-87 | `package.json` `overrides` on `origin/master` (`v15.0.8` `92d08342`) and `origin/dev` `295f1177`; `ajv` scoped to 6.12.6 by `907fc5b4` (2026-05-14), `form-data` from `5ab0af7a` (2026-05-10); both lockfiles resolve `node_modules/ajv` 6.12.6 and `node_modules/request/node_modules/form-data` 2.5.5 | **low** — `ajv` 6 runs at build and lint time (`schema-utils`, `eslint`) and in `request`'s `har-validator`; `form-data` 2.x is reached only through `request`, loaded only by mmconnect and by the legacy Dexcom bridge (`DEXCOM_BRIDGE_USE_LEGACY=true`), neither of which sends multipart. Exploitability through Nightscout **not measured** | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-27 (PR #8786, merge `7000eb18`, head `64a9cc13`, one commit on `295f1177`; CI 13 checks green, 2 skipped). Override values 6.14.0 and 2.5.6, together with a lockfile refresh of `browserslist`, `baseline-browser-mapping` and `postcss-selector-parser`: `npm audit` 17 → 7 (0 high), 9 lockfile versions change (patch or minor), bundle builds (webpack 5.106.2, 3 warnings), suite 3473/0/3 (Node 24.15.0, MongoDB 7.0.43); `tests/dependency-overrides.test.js` 5/5, and 0/5 on `295f1177`'s lockfile. Retired on the modernization line: `rh/cut4` audits at 0. Found by the 15.0.9 `npm audit` triage ([contents](../../../releases/cgm-remote-monitor-15.0.9/contents.md#npm-audit-and-dependabot-triage)). **Reproduced** as a lockfile fact (`npm audit --package-lock-only`, npm 11.12.1) |
| **BF-148** | **The Day to Day report draws an event with a duration only on the day it starts** (issue #8223, open since 2024-02-13). An Exercise, Note, OpenAPS Offline, Temporary Override or other event with a duration (a Temporary Target, for example) that runs past midnight is missing from the next day's chart for the hours it was still running, and on the start day its band and label run past the right edge of the chart. The report loads each day's treatments by `created_at`, and `drawChart` draws bands from that day's list only, without clipping | `lib/report_plugins/daytoday.js` `drawChart`, five copies of the band code on `v15.0.8` `92d08342` and `origin/dev` `7000eb18`; `lib/report/reportclient.js` loads treatments per day | **low** — display only, in a report; no stored value, daily total, alarm, IOB or COB changes | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-30 (PR #8788 by awss1i, merge `3014f883`, head `bbc6e75e`, one commit on `7000eb18`);: each band is clipped to its day, and events that began on an earlier day are drawn from `datastorage.treatments`. Its test `tests/report-daytoday-durations.test.js` passes 3/3, and 1/3 with `7000eb18`'s `daytoday.js` (2026-09-30, Node 22.23.2) |
| **BF-149** | **The Day to Day report draws a Temporary Target or other event with a duration for the whole entered duration, even when it was cancelled or replaced earlier.** The main chart cuts temp targets at the next one (`ddata.processDurations`; a cancel is a Temporary Target with duration 0), but the report cuts only temp basals, so a 60-minute target cancelled after 30 minutes is drawn for 60 minutes. With #8788 the full-length band also continues onto the next day's chart when the entered end is past midnight. Loop uploads an override's scheduled duration (`NightscoutServiceKit` `OverrideTreament.swift`, read, not run), so an override ended early is likely drawn the same way | `lib/report/reportclient.js:529` passes only `tempbasalTreatments` through `processDurations`; against `lib/data/ddata.js:492` for the main chart; `lib/report_plugins/daytoday.js` duration bands | **low** — display only, in a report; a reader can take a cancelled target or override as active for longer than it was | yes | **open**. Measured 2026-09-30 with #8788's jsdom harness: a Temporary Target at 20:00 for 60 min, cancelled at 20:30, is drawn 20:00 to 21:00 on `v15.0.8` `92d08342`, `7000eb18` and #8788 `bbc6e75e`; one at 22:00 for 240 min, cancelled at 22:30, is drawn 00:00 to 02:00 on the next day's chart with #8788 (on `7000eb18` its start-day band runs past the chart edge instead) |
| **BF-150** | **On a phone, the Food Editor's food list cannot be scrolled** (issue #8192, open since 2023-12-17). jQuery UI marks each food row and quick pick as a drag handle with `touch-action: none`, and its stylesheet loads after `food.css`, so a swipe that starts on a row neither scrolls the list nor the page; jQuery UI 1.12 drags with the mouse only, so touch gets nothing in return | `static/css/food.css` against `static/css/ui-darkness/jquery-ui.css` `.ui-draggable-handle`, `.ui-sortable-handle`; `views/foodindex.html` stylesheet order | **low** — the Food Editor is unusable on a phone; nothing stored or calculated changes | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-01 (PR #8790 by awss1i, merge `73c9528b`, head `1298c9ed`). `touch-action: auto` on the two id-scoped selectors; `tests/food-editor-touch-scroll.test.js` 4 of 4, and 2 of 4 with `3014f883`'s `food.css` (measured 2026-10-01, Node 22.23.2) |
| **BF-151** | **One `/api/v1/times` or `/api/v1/slice` request can block the server for seconds.** `prep_patterns` passes the URL's prefix and pattern segments to `braces.expand` with no bound on the number of results; chained brace groups multiply, and each result becomes a regular expression. `braces` limits each range and the input length, not the product | `lib/api/entries/index.js` `prep_patterns` (routes `/times/echo`, `/times`, `/slice`) on `v15.0.8` and `dev` `50bc1084`; `braces` 3.0.3 | **moderate** — availability of a real-time monitor: one request at 10^6 results blocked the event loop 2.1 s, and a concurrent status read went from 2 ms to 2.1 s (measured 2026-10-01 on `v15.0.8`, NODE_ENV=production). At 10^7 results the Node process was killed by a heap out-of-memory error (twice, on `dev` `50bc1084`), so the site is down until it restarts. Reachable without a token on `AUTH_DEFAULT_ROLES=readable`, with any read token under `denied`. Reported to the project privately 2026-10-01 | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-02 (PR #8795, merge `25fc41d9`, head `fdf88f4e`);: a pattern whose brace groups would expand to more than 2000 results is refused with a 400 before anything is expanded; the documented examples (largest 192) are unchanged. 7 tests; the refusal tests fail on `50bc1084`'s code; full suite 3496/0/3. **DISCLOSURE: mechanism only while live on 15.0.8** |
| **BF-152** | **API v3 `settings` documents are admin-only through search and history but readable by identifier with read permission.** `search` and `history` demand `api:settings:admin` for this collection; `read` demands `api:<collection>:read` for every collection. Any token carrying read (on the `readable` default, every token) can read a settings document whose identifier it knows, and v3 identifiers are derived from the document's own fields | `lib/api3/generic/search/operation.js`, `lib/api3/generic/history/operation.js` against `lib/api3/generic/read/operation.js`, on `v15.0.8` and `dev` `50bc1084` | **low-to-moderate** — confidentiality of whatever clients store in `settings`; needs a token. Reported to the project privately 2026-10-01 | yes | **merged 2026-12-16** with the strict default ([#8974](https://github.com/nightscout/cgm-remote-monitor/pull/8974), merge `259c66050`; read-derived on `official/dev` `7c1ba8c08`, `lib/api3/const.json:7`): an API v3 read of a settings document needs `api:settings:admin` by default, an ordinary reader gets 404, the AAPS 4.0.0 paired role keeps 200, and `API3_SETTINGS_STRICT_READ_ENABLED=false` restores the old read. Not released: 15.0.9 is the shipping release. This supersedes the staged ladder's step 3 ("a strict default later"); whether step 2, the question to the AndroidAPS developers, was sent is not recorded here. History: **partly merged 2026-10-26** (PR #8845, commit `faffe875`, merge `900abf7a` at 11:34:16Z): step 1, the opt-in setting, default off. Found 2026-10-01. **Reproduced** on both builds: search and history 403, read by identifier 200, under `readable` and `denied`. **Not for 15.0.9:** AndroidAPS's follower app (AAPSClient) reads its running configuration with `GET /api/v3/settings/<identifier>` (`LoadSettingsRunner`), so gating read behind admin would break followers with read-only tokens; which side is the intended contract is a question for the AndroidAPS developers (queue `BFQ-152`) **Deferred until after 15.0.9 (maintainer, 2026-10-02):** needs more research on AndroidAPS first. **2026-10-25: in progress (maintainer's staged ladder, decided 2026-10-25):** step 1 is an opt-in, admin-only settings read in 16.x, `API3_SETTINGS_STRICT_READ_ENABLED` (default off), on local branch `bf/16.0.0-v3-settings-read-scope` `06ba6201` over `dev` `b29f1bf7`, not pushed (integration 1999/1/0, unit 1218; its red controls fail for the right reasons); step 2 asks the AndroidAPS developers about a narrower scope; a strict default comes later on the calendar. **Corrections 2026-10-25** (measured or read): AAPSClient's API v3 settings read exists only in AndroidAPS 4.0.0 (beta1, rc1 and dev), not in the released 3.4.2.6; tokens made by the AndroidAPS master (role `aaps-client`) carry `api:settings:admin`; `*:*:read` implies `api:settings:read` and any `api:settings:read:<x>` under shiro-trie (measured), so a narrower scope needs a new verb. **2026-10-25:** step 1 of the staged ladder is on local branch `bf/16.0.0-v3-settings-read-scope` `06ba6201`; the setting name `API3_SETTINGS_STRICT_READ_ENABLED` was confirmed by the maintainer. AndroidAPS findings: [AndroidAPS websocket lab](../../60-research/remedial/aaps-websocket-delivery-lab-2026-10-25.md) §3. **2026-10-25, later:** step 1 is folded into PR #8845 to `dev` (`bf/16.0.0-record-identity`) as cherry-pick `faffe875` of `06ba6201`, pending push; `bf/16.0.0-v3-settings-read-scope` will not be pushed. The setting name `API3_SETTINGS_STRICT_READ_ENABLED` is confirmed. Queue `BFQ-152` |
| **BF-153** | **Packages in the 15.0.9 lockfile are inside published advisory ranges announced after the 2026-09-27 triage**: axios 0.33.0 (two prototype-pollution gadgets), brace-expansion (three denial-of-service advisories), webpack-dev-middleware 8.0.3 (path traversal), fast-uri 3.1.7, ip-address 10.7.0, dompurify 3.4.14 and moment 2.30.1 | `package.json` `overrides` and `package-lock.json` on `dev` `50bc1084` (and `v15.0.8`) | **low** — none is reached at runtime with attacker input (2026-10-01 triage): axios serves only `IMPORT_CONFIG` and the mmconnect bridge, and both gadgets need a separate prototype-pollution bug; brace-expansion, fast-uri and dompurify are build, lint or test tools; ip-address is reached only through MongoDB's SOCKS proxy option and never through `isInSubnet`; webpack-dev-middleware loads only in development mode, with a trailing-slash public path; moment's advisory needs a non-string locale from the request, which `dev` no longer passes (BF-31) | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-02 (PR #8794, merge `a143d507`). Override values and a lockfile refresh in the style of BF-147: `npm audit` (npm 11.12.1) 20 → 8, no highs; production bundle byte-identical. Found 2026-10-01. **moment stays at 2.30.1 by decision (2026-10-01):** not reachable on `dev`, and 2.31.0 changes parsing and locale display output |
| **BF-154** | **node-forge 1.4.0, pinned exactly in `package.json` `overrides`, is inside a published advisory range with no fixed release** (GHSA-86w9-cpqp-85rv, high: RSA PKCS#1 v1.5 signature verification accepts extra nested DigestAlgorithm elements; published 2026-09-03, reviewed 2026-10-01). `npm audit --package-lock-only` (npm 11.12.1) on `dev` `25fc41d9` reports it twice, as node-forge and as `@parse/node-apn` above it: 10 findings, 2 high | `package.json` `overrides` `"node-forge": "1.4.0"` on `v15.0.8` and `dev` `25fc41d9`; consumed only by `@parse/node-apn` 5.2.3 (`lib/server/loop.js`, Loop remote commands) | **low** — read from the code, not run: `@parse/node-apn` uses forge only to parse the site's own APNs key and certificate (PEM and PKCS#12) and to fingerprint the key (`lib/credentials/certificate/*`); nothing in it or in `lib/` calls forge's signature verification, and those credentials come from the operator's configuration, not from requests | yes | **open, found 2026-10-02** (by session -d4, checked the same day). No fixed node-forge release existed then. **Merged:** `official/dev` `813db2c64` overrides node-forge to 1.4.5 and `npm audit` is clean (reproduced, 2026-12-21T18:02Z, npm 10.9.9); not released, 15.0.9 still carries 1.4.0; queue `BFQ-154` |
| **BF-155** | **A failed storage read on `GET /api/v1/activity` ends the Nightscout process.** The read callback recognises only a refused-query error; any other storage failure arrives with no results, the handler then throws inside a promise callback, and Node treats the unhandled rejection as fatal | `lib/api/activity/index.js` read callback, through `lib/storage/run-with-callback.js`, on `v15.0.8` and `dev` `25fc41d9` | **high** — availability: one failed read takes the site down until it restarts; the route is reachable without a token on `AUTH_DEFAULT_ROLES=readable`. Reproduced 2026-10-02 on local test servers of both builds | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-02 (PR #8796, merge `ca6fcfaf`, head `e20b66ba`);: the activity and `/profile/current` read callbacks answer a storage error with a 500 instead of reading the null result; full suite 3534/0/4. Found while reviewing the BF-72 branch; queue `BFQ-155`. **DISCLOSURE: mechanism only while live on 15.0.8** |
| **BF-156** | **API v3 auto-prune passes a callback to a storage function that takes none, so its result is never handled.** `lib/api3/generic/collection.js` calls `self.storage.deleteManyOr(filter, callback)`, but `deleteManyOr` is an `async` function of the filter alone (`lib/api3/storage/mongoCachedCollection/index.js`, `mongoCollection/modify.js`). The callback never runs, so "Auto-pruned N" is never logged, and a rejected delete is an unhandled rejection that ends the process | `lib/api3/generic/collection.js:157` on `dev` `ca6fcfaf` (`:149` on `v15.0.8`) | **low** — only where an `API3_AUTOPRUNE_<collection>` setting is on (BF-46); then a failed delete takes the site down until it restarts | yes | **merged 2026-10-26** (PR #8849, commit `a5b569b9`, merge `3b2e1a68` at 12:43:22Z; not in any release). **fixed 2026-10-25** on local branch `bf/16.0.0-boot-resilience` `a5b569b9` (head `0675e91e` after merging `dev` `428b20b7`, not pushed): the 2026-10-02 commit applied to current `dev`; `tests/api3.autoprune.test.js`, 2 of 3 red with `dev`'s `collection.js`. First fixed 2026-10-02 on local branch `bf/autoprune-promise` `8e4f7dce` (one commit on `dev` `ca6fcfaf`, not pushed: the returned promise is handled, the count logged, a failure logged without ending the process; 3 tests, which fail on the unfixed code; full suite 3537/0/4); found 2026-10-02 by session -d4's agent while preparing BF-46's documentation; reproduced in-process (real `Collection` and `CachedCollectionStorage`, a fake storage layer): no log line, and exit 1 on a rejected delete. The same on `v15.0.8`. The fix is to handle the returned promise **Deferred until after 15.0.9 (maintainer, 2026-10-02)** and carried in 15.0.9's BF-46 known issue; queue `BFQ-156`. |
| **BF-157** | **The chart and report place a treatment's glucose bubble with an exact units comparison, so a record whose units are spelled `mmol/L` is positioned as if in mg/dL.** Both places test `treatment.units === 'mmol'`; any other spelling takes the mg/dL branch. On an mmol/L site, `lib/report_plugins/utils.js` then scales the mmol/L value as mg/dL, so the bubble sits near the bottom of the chart; `lib/data/treatmenttocurve.js` stores it as `mgdl`. Position only: no number is shown from it. Separate from BF-124, which is the tooltip's number | `lib/report_plugins/utils.js:69-77`, `lib/data/treatmenttocurve.js:66` on `dev` `74942ec6` | **low** — display position only, for records whose units are spelled `mmol/L` (the spelling BF-124's tests cover) | yes | **merged 2026-10-25** (PR #8827, merge `1c70fc8c`, head `8d2a3b8c`, by AndyLow91; not in any release); fixed 2026-10-21 on branch `bf/treatment-bubble-units` `a9c6b3d1` (on `dev` `04d435eb`; pushed by the maintainer the same day as PR #8827 to `dev`: both places read the units with the normalisation BF-124's fix uses, +7/−3; 8 tests in `tests/data.treatmenttocurve.test.js` and `tests/report-utils.treatment-units.test.js`; full suite 3577/0/4; not measured in a browser). Found 2026-10-03 by session -d4's agent while fixing BF-124. **Read, not run:** the comparison is confirmed in the code on `74942ec6`; the chart was not measured in a browser. The temp-target conversion in `lib/data/ddata.js` has a similar exact comparison, filed as candidate BF-175. Queue `BFQ-157` |
| **BF-159** | **The main page sometimes leaves for the Profile Editor while a profile exists, and the address it goes to drops the page's token.** When the basal line is drawn and `client.sbx.data.profile` has no profile active at the start of the visible range, `renderer.js` alerts "Redirecting you to the Profile Editor to create a new profile" and sets `window.location.href = '/profile'`. In automated browser runs on sites that had a profile in effect since 2026-01-01, the page went to `/profile` in 5 of 10 loads, on both `dev` `74942ec6` and BF-124's branch, so the check can run before the profile reaches the page. The target is a plain `/profile`, so a viewer who opened the site with `?token=` arrives without it | `lib/client/renderer.js:1103-1111` on `dev` `68262e86` (`:1072` on `v15.0.8`) | **low–moderate** — the chart is replaced by the Profile Editor, intermittently, for a site that needs no new profile; on a site that denies anonymous reads, a token viewer then has no token | yes | **partly merged 2026-10-26** (PR #8842, commit `72f3cc09`, merge `85e5108a` at 10:33:08Z; the token half; not in any release. The intermittent redirect while a profile exists was not reproduced (0 of 29 loads, #8842's body) and is not changed). **partly fixed 2026-10-25** on local branch `bf/16.0.0-client-alarms` `72f3cc09` (head `b7bf55e8` after merging `dev` `428b20b7`, not pushed): the token half, reproduced and fixed: the automatic redirect to the Profile Editor keeps `?token=` (`tests/browser/profile-redirect.test.js`, `token` is null when reverted). The intermittent redirect on sites that have a profile did **not** reproduce: 0 of 29 loads on `b29f1bf7` (settled, freshly seeded, and right after a restart); the redirect condition is unchanged. History: found 2026-10-03 by session -d4's BF-124 and BF-127 agents. **Seen, not isolated:** the BF-124 runs counted it (dev 3 of 5 loads, branch 2 of 5; `tools/lab/triage-2026-09/results-bf124/`), the BF-127 runs saw it without counting. After 15.0.9 (maintainer, 2026-10-03). Queue `BFQ-159` |
| **BF-160** | **The clock designer's "Open my clock view!" link has `target=”_blank”` written with curly quotes.** The attribute value is the literal `”_blank”`, quotes included, so it names a window instead of meaning "a new tab": the browser opens the clock in a window of that name and later clicks reuse it | `views/clockviews/clock-config.html:27` on `dev` `68262e86` and `v15.0.8` | **low** — where the clock opens; nothing is wrong on the clock page itself | yes | **merged 2026-10-26** (PR #8842, commit `2556b35b`, merge `85e5108a` at 10:33:08Z; not in any release). **fixed 2026-10-25** on local branch `bf/16.0.0-client-alarms` `2556b35b` (head `b7bf55e8` after merging `dev` `428b20b7`, not pushed): straight quotes; `tests/browser/clock-client.test.js` is red when reverted (`target` is `'”_blank”'`). History: found 2026-10-03 by session -d4's BF-127 agent; the curly quotes were read in the file on both refs. After 15.0.9 (maintainer, 2026-10-03). Queue `BFQ-160` |
| **BF-161** | **`braces` 3.0.3, a direct dependency, is inside a published advisory range with no fixed release, and request input reaches it** (GHSA-vfj7-8cjw-p6xm, high: stack exhaustion on deeply nested patterns; `braces <= 3.0.3`, no patched version; published 2026-09-18). The `/api/v1/times`, `/api/v1/times/echo` and `/api/v1/slice` routes pass the URL's prefix and pattern segments to `braces`. BF-151's guard (#8795, `MAX_BRACE_PATTERNS` = 2000) bounds how many patterns an input expands to, not how deeply its groups nest, so a pattern with few alternatives and deep nesting passes it; the guard itself parses the input with `braces.parse`, so the stack can run out there or in `expand()`. Surfaced by run 021's `npm audit` on `dev` `1ad03e29`: 15 findings, 7 high, against 10 and 2 on 2026-10-02, because new advisories were published | `lib/api/entries/index.js` `prep_patterns` (`:629-660`) and `count_patterns` (`:729-753`) on `dev` `1ad03e29`; `package.json` `"braces": "^3.0.2"`, locked at 3.0.3; on `v15.0.8` the same routes expand without the count guard | **low** — read from the code, not run: the parse and expansion run synchronously inside Express middleware before any database call or reply, so the `RangeError` is caught by Express and answered as a 500; the process keeps running, and nothing is read or written. Anonymous on sites that allow public reads (the default), a read token otherwise. On `v15.0.8` that 500 goes through the unconditional `errorhandler` (BF-73) | yes | **merged 2026-12-16** in [#8955](https://github.com/nightscout/cgm-remote-monitor/pull/8955) (`12b8c9737`) (`c594516fe`, depth limit 10, answered 400 before `braces` parses). Not released: 15.0.9 is the shipping release. Earlier: fixed 2026-10-21 on local branch `bf/entries-pattern-limit` `fe1f6220` (on `dev` `04d435eb`, not pushed: a nesting-depth limit of 10, answered 400 before `braces` parses or expands the pattern; full suite 3576/0/4; break-it ok; the limit value awaits the maintainer's confirmation). Found 2026-10-06 by session -d4 from run 021's audit. Graded from the code; not exercised. No fixed `braces` release exists. The hardening is a nesting-depth limit (or a tighter input length) checked before parsing, which would also cover the `v15.0.8` path. **Decision 2026-10-06 (maintainer):** a known issue in 15.0.9, named in the release notes; the depth limit comes after 15.0.9. **2026-10-21, later:** head `d2c4df9f` (9 intended-use tests, full suite 3585/0/4) pushed by the maintainer to the private fork of the draft advisory that covers it; no pull request open there yet. Queue `BFQ-161` **2026-10-25:** rebased onto `dev` `b29f1bf7` on the private fork (head `0e06a36b`); 16.0.0 only, no 15.0.x backport (maintainer). Over HTTP on `dev` `b29f1bf7`, Node 22.23.4 and 24.22.1, stack exhaustion did not reproduce: other limits are reached first, so the change is hardening. |
| **BF-163** | **`compression` 1.8.1, which compresses every response, is inside a published high advisory fixed in 1.8.2** (GHSA-vc2v-76pw-4v95, high: memory leak, and so denial of service, when a response is closed before it finishes; `compression < 1.8.2`; published 2026-10-05). Surfaced by `-d4`'s `npm audit` on `dev` `43289dde` (npm 11.12.1): 24 findings, 9 high, 0 critical; production only 11, 5 high, 0 critical | `lib/server/app.js:235` (`app.use(compression(...))`, every response) and the API v1/v2 routers' `wares.compression()`; `package.json` `"compression": "^1.7.4"`, locked at 1.8.1 on `dev` `43289dde` and `v15.0.8` | **moderate** — from the advisory, not measured against Nightscout: anonymous on any site, since every response is compressed; availability only, no data exposure | yes | **merged 2026-10-25** (PR #8835, head `477d5200`, merge `a20469dc` at 17:59:06Z; not in any release): `feb3944c` moves `compression` to 1.8.2 and raises the `package.json` range to `^1.8.2`, with `follow-redirects` 1.16.1, `source-map-js` 1.2.2 and `sanitize-html` 2.18.1 in the same PR. Fixed 2026-10-25 on branch `deps/16.0.0-security-refresh` `341b843a` (on `dev` `eb72a1d3`), pushed by the maintainer the same day as PR #8835 to `dev`; `npm test` the same as `dev`'s on that machine, 3378/3/1 with BF-177 the one failure (the refresh session's run). Found 2026-10-07 by session -d4. **Read, not run.** **Decision 2026-10-07 (maintainer):** a known issue in 15.0.9, named in the release notes; the update goes early in the modernization releases. Queue `BFQ-163` |
| **BF-164** | **Records written through API v1, the socket or in-process never reach the API v3 storage socket**, so a client subscribed to it receives nothing for them. `storage-socket-create`, `-update` and `-delete` are emitted only by the v3 write handlers; the v1 server modules, `websocket.js` and in-process callers (nightscout-connect) emit none. BF-122's fix made these writes visible to v3 *history*; its mechanism paragraph names the socket half, which was not fixed and had no entry | `lib/api3/generic/create/insert.js:50`, `update/replace.js:62`, `patch/operation.js:97`, `delete/operation.js:70,96` (the only emitters) and `lib/api3/storageSocket.js:45` on `dev` `43289dde`; same on `v15.0.8` | **under question** (2026-10-12; was safety): the AndroidAPS authors indicate the v3-only emission may be intended, because API v3 validates what it accepts. Reach read-derived: AndroidAPS NSClientV3 has `ns_use_ws` on by default and stops polling after its first load (`NSClientV3Plugin.kt`, read), so carbs, insulin and temp targets entered in the careportal or by a v1 uploader (Loop, Trio, xDrip+, nightscout-connect) would not reach it while the socket stays connected. **Re-graded 2026-10-25 (measured):** careportal, v1 and connector records can be missed by websocket-mode AndroidAPS, not only delayed | yes | **open, found 2026-10-07** by session -69's WRITE-CONTRACT agent. **Reproduced** on `dev` `43289dde` and `v15.0.8` `92d08342` with a real `/storage` subscriber: 0 of 190 non-v3 write cells produced an event, against 50 of 60 v3 cells in the same run (the positive control). AndroidAPS behaviour is read, not run. **Reclassified 2026-10-12 (maintainer):** a behaviour question, not a defect to fix, until AndroidAPS's latency for a v1 write is measured and its authors answer whether broadcasting non-v3 writes would help or harm. See the [write-contract spec](../tenancy/write-contract-spec-2026-10-07.md) §6, §7 C4. Queue `BFQ-164` **2026-10-25, lab:** see the detail. **Decided 2026-10-25 (maintainer, plan C):** `/storage` stays v3-only for now; other write paths' records are announced only after write checks (log mode) cover every path, and then only records that pass the type checks, never an unfiltered broadcast. Blocked on that coverage (`MOD-WRITE-VALIDATION`); the filter and path-naming details are open. The 2026-10-12 reading that the omission "changes when AndroidAPS sees a v1 record, not whether" is contradicted for websocket-mode AndroidAPS. Write-up: [AndroidAPS websocket lab](../../60-research/remedial/aaps-websocket-delivery-lab-2026-10-25.md). |
| **BF-165** | **A treatment re-send matched by its fallback key is answered without `_id`** over API v1 and in-process, and its `data-update` document also lacks `_id`. The re-send is recognised by `treatment-fallback-key` (BF-121) and nothing is written, but the reply does not carry the stored record's id | `lib/server/treatments.js:432-433` (`fallbackKey.fallbackQuery`) on `dev` `43289dde`; same on `v15.0.8` | **moderate** — reach read-derived: Loop's NightscoutKit stores `"NA"` for a missing `_id` and skips later `PUT`/`DELETE` of that entry, so a retried carb or dose upload can no longer be edited or deleted on the site from Loop | yes | **merged 2026-10-26** (PR #8845, commit `0d5edc66`, merge `900abf7a` at 11:34:16Z; not in any release). **fixed 2026-10-25** on branch `bf/16.0.0-record-identity` `0d5edc66` (**in PR #8845 to `dev`**, head `bf37858e` after merging `dev` `428b20b7`, pending push; the remote shows `539856ef`): a v1 or in-process treatment re-sent without `_id` and matched by its fallback key is answered with the stored `_id`, and its `data-update` event carries it; nothing stored changes. History: found 2026-10-07 by session -69's WRITE-CONTRACT agent. **Reproduced** (matrix cells `treatments v1 resend-identity`, `treatments inproc resend-identity`: `200 [1 no _id]`); the NightscoutKit consequence is read, not run. See the [write-contract spec](../tenancy/write-contract-spec-2026-10-07.md) §7 C3. Queue `BFQ-165` |
| **BF-166** | **A profile re-sent with its own `_id` fails** — HTTP 500 over API v1, a duplicate-key error in-process — instead of being recognised as a re-send. Devicestatus had the same 500 and was fixed by BF-116; profile was recorded in the object-id lab (2026-09-25) as "unchanged behaviour" without an entry | `lib/server/profile.js` create path on `dev` `43289dde`; same on `v15.0.8` | **low** — a retried profile upload is reported as a server error; nothing is stored twice. nightscout-connect guards its copy with a `find[_id]` first; restore tools may not | yes | **merged 2026-10-26** (PR #8845, commit `c62a16c9`, with AndyLow91's `50219945` (update permission for profile POST merges), merge `900abf7a` at 11:34:16Z; not in any release). **fixed 2026-10-25** on branch `bf/16.0.0-record-identity` `c62a16c9` (**in PR #8845 to `dev`**, head `bf37858e` after merging `dev` `428b20b7`, pending push; the remote shows `539856ef`): the decided write-contract Q1 rule (merge on match, 2026-10-12): a profile re-sent with the `_id` of a stored profile is folded into it (merge on match) and answered 200 with the stored `_id`; an identical re-send writes nothing; Q1b (a JSON `null` deletes the field) is not implemented. History: found 2026-10-07 by session -69's WRITE-CONTRACT agent. **Reproduced** (cells `profile v1 resend-hex`, `profile inproc resend-hex`, both refs). See the [write-contract spec](../tenancy/write-contract-spec-2026-10-07.md) §7 C7. Queue `BFQ-166` |
| **BF-168** | **The context chart's window sometimes cannot be dragged back to now: the drag stops part-way across and the page stays in its history view.** d3-brush takes its drag limit from the `<svg>` element's own size when `.call(chart.brush)` first runs. The `<svg>` has no width attribute, because `chart.charts.attr('width', …)` sets it on the `<g>` inside, so when the chart is drawn before the page has laid out the browser reports its default 300x150, and dragging the window right stops at x = 300 however wide the chart is. `chart.update()` resizes the scales but never calls the brush again; only `updateBrushToNow()` does (a window resize, the tab becoming visible again, a forecast toggle), so on a phone that is not rotated the limit lasts for the whole page view. Reported on 2026-10-07 by a user on `dev`, Firefox on Android in landscape, with a screen recording: the finger keeps moving right and the window stops about 70 % of the way across | `lib/client/chart.js:196` (the brush, no extent), `:352` (the width set on the `<g>`), `:384` (the one `.call(chart.brush)`) and `:526` (the redraw that keeps the old limit) on `dev` `43289dde` (`:196`, `:345`, `:377`, `:519` on `v15.0.8`); `lib/client/index.js:465` and `:1007` | **low** — display only, intermittent: the viewer cannot drag back to now and has to reload the page or resize the window; the chart and readings are unchanged | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-08 (00:47Z) through #8807 (merge `fade2299`, head `b919af9f`, one commit on `dev` `43289dde`; CI and CodeQL green). The fix, filed 2026-10-07 on branch `bf/brush-extent`: the brush's extent follows the context chart's scale and height, and `chart.update()` re-reads it when the size changes, keeping the overlay moving the window; 2 tests, which fail on the unfixed code at `[75, 300]`; the D3 test fixture had pinned the extent to 900 px, which is why the tests never saw it; full suite 3566/0/4); found 2026-10-07 by session -96 from the user's report. **Reproduced in a browser** (`tools/lab/brush-extent/`, Chromium, synthetic data): unforced, the limit at load was 300 in 3 of 28 loads (`dev` once, `v15.0.8` twice), and the drag stopped at x = 300 in 2 of 12 phone loads on `v15.0.8` with no resize afterwards; with the race forced, `dev` and `v15.0.8` both stop at `[245, 300]` and the fix reaches now. Not a `dev` regression: d3-brush 1.1.6 (D3 5, `v15.0.8`) and 3.0.0 (D3 7, `dev`) read the extent the same way. **Decision 2026-10-08 (maintainer):** goes into 15.0.9; the release head moves from `43289dde` to `fade2299`, which #8598 carries. Queue `BFQ-168` |
| **BF-169** | **API v3's documentation tells clients not to supply `identifier`, but the server keeps one a client supplies.** The `identifierField` description says "The client should not create the identifier, the server automatically assigns it when the document is inserted." On create, `resolveIdentifier` computes a UUID v5 from `device` + `date` (+ `eventType`) only when the document has no `identifier`; when it has one, the server keeps it and logs a warning if it differs from the computed one. The same description's "immutable by the client (it cannot be updated or patched)" is accurate for PUT and PATCH | `lib/api3/swagger.yaml:1103` and `lib/api3/swagger.json:1383` on `v15.0.8` `92d08342` (`swagger.yaml:1062`, `swagger.json:1383` on `dev` `fade2299`); the behaviour is `lib/api3/shared/operationTools.js:114-126`, called from `generic/create/operation.js:37` and `generic/update/operation.js:34`, the same lines on both refs | **low** — documentation: a client author reading the served API docs (`/api3-docs`) is told not to do what the server supports, so a sync design that keeps its own id looks unsupported. Nothing stored or returned is wrong | yes | **merged 2026-10-26** (PR #8845, commits `a1ab22b6` and `539856ef`, merge `900abf7a` at 11:34:16Z; not in any release). **fixed 2026-10-25** on branch `bf/16.0.0-record-identity` `a1ab22b6` and `539856ef` (rewritten from `26191780`; **in PR #8845 to `dev`**, head `bf37858e` after merging `dev` `428b20b7`, pending push; the remote shows `539856ef`): the API v3 swagger says a client may send its own `identifier`, which the server keeps as sent and need not be a UUID, that PUT and PATCH cannot change it, and that `identifier` is the client's sync identity and `_id` the server's storage key (the D20 two-id rule). The maintainer lifted the pairing with ID-SIMPLE-MATCH on 2026-10-25. History: found 2026-10-17 while checking the Loop maintainers' proposal that Nightscout accept a client-supplied `identifier`. **Reproduced** at module level on both refs: `resolveIdentifier` keeps a client-supplied `identifier` (one warning) and computes one when none is sent; not run over HTTP. Queue `BFQ-169` |
| **BF-170** | **API v3 stores a client-supplied body `_id` as sent, so a 24-hex value is stored as a string `_id`, not an ObjectId, in the case the client sent it.** Create resolves `identifier` and validates, then inserts the body unchanged: nothing on the v3 create path reads or converts `_id`. v1 has converted a 24-hex body `_id` to an ObjectId since BF-99 to BF-102 (#8758) on `dev`, so v3 is now the one HTTP path on `dev` that still creates string `_id`s, upper-case ones included, which `lib/server/object-id-forms.js`'s header says arise only from older releases. On 15.0.8 a v1 `find[_id]=<hex>`, and the by-id routes that convert to an ObjectId, then miss the record; on `dev` v1 matches both forms, except an upper-case string asked for in lower case | `lib/api3/generic/create/operation.js:35-37,55` → `create/insert.js:32` → `storage/mongoCachedCollection/index.js:25-26` → `storage/mongoCollection/modify.js:12-21` (`col.insertOne(doc)`) on `v15.0.8` `92d08342`; the same lines on `dev` `fade2299` except `insert.js:35` and `mongoCachedCollection/index.js:27-28`. The v1 miss on 15.0.8: `lib/server/query.js:95-123,131-134` (`find[_id]` becomes an ObjectId equality); `dev`'s match of both forms: `lib/server/object-id-forms.js:108-113` (`matchEitherForm`), called from `treatments.js:309`, `entries.js:261`, `devicestatus.js:194`, `profile.js:176` | **low** — no client in the corpus sends `_id` to API v3 (write-contract note), and v3 replies never show `_id`. A record written so on 15.0.8 cannot be found by v1 `find[_id]`; on both refs the string `_id` is one more legacy form every `_id` lookup has to match | yes | **merged 2026-10-26** (PR #8845, commits `304827fd` and `b899edc1`, merge `900abf7a` at 11:34:16Z; not in any release). **fixed 2026-10-25** on branch `bf/16.0.0-record-identity` `304827fd` (API v3 create and PUT answer 400 to a client-supplied body `_id`) and `b899edc1` (rewritten from `108592de`: PATCH answers 400 with "Field _id cannot be modified by the client" instead of 500, the maintainer's option 1), **in PR #8845 to `dev`**, head `bf37858e` after merging `dev` `428b20b7`, pending push; the remote shows `539856ef`. **Decided 2026-10-25 (maintainer):** API v3 rejects a client `_id`, amending identity rule I2 for API v3 only. External survey by the identity lane (read): no API v3 client sends `_id` (AndroidAPS `dev` and 3.4.2.6, nightscout-librelink-up `bff2317`; nightscout-connect has no API v3 output; Nocturne does not write to Nightscout's API v3). History: found 2026-10-07 as candidate C1 of the write-contract note (§7), filed 2026-10-18. **Reproduced** over HTTP on both refs: `tools/lab/record-identity` cases "v3 treatments POST: 24-hex _id in body, no identifier" and "… identifier + 24-hex _id in body" store `_id:string=sent` on 15.0.8 and `fade2299`; write-matrix cells `<col> v3 resend-hex` (`str`) and `v3 resend-upper` (`STR`) for entries, treatments, devicestatus, profile and food on `92d08342` and `43289dde`. Queue `BFQ-170` |
| **BF-171** | **A bearer token whose subject no longer exists stops the server, and keeps stopping it after every restart until the token expires.** The JWT signing key is read from `node_modules/.cache` and survives a restart (only a rebuild replaces it), so a token keeps verifying for its 8 h life after its subject is deleted in the admin page or lost with the database. `resolve()` treats any verified JWT as a login and passes on the `null` that `resolveAccessToken` returns when no subject matches; the caller reads `.shiros` from it inside the async `resolve`, the rejection is unhandled, and Node 15 and later exit. Subjects load before the server listens, so each restart comes up and stops again on the client's next request. Reported as issue #8225 (2024-02-14, 15.0.2) after a dropped database | `lib/authorization/index.js:202-206` (the `if (token)` branch that returns `resolveAccessToken`'s result) and `:231` (its `return null`) on `v15.0.8` `92d08342`; `:207-211` and `:255` on `dev` `fade2299`. The callers that read `.shiros`: `index.js:260` (API v1 `isPermitted`; `:284` on `dev`), `lib/server/websocket.js:135` (`:142`), `lib/api3/alarmSocket.js:131-132` (`:233-234`), `lib/api/verifyauth.js:13-17`. Key and lifetime: `lib/server/enclave.js:30`, `:59` on both refs | **high** — availability: the whole site (uploads, followers, alarms) is down for up to 8 h after the stale token was issued, and restarting does not end it; revoking a follower's token is enough to start it. Nothing is disclosed or stored, and no access is gained; only a holder of a once-valid token can trigger it | yes | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-20 (23:57Z) through #8815 (awss1i; merge `4bca2ac2`, head `93a74ce5`, one commit on `dev` `fade2299`, the same tree; its CI and CodeQL green), **goes into 15.0.9** (maintainer, 2026-10-20). Introduced in 14.1.0 by #6596 (`7fe8e321`, 2020-12-11), **read-derived**: before it, `resolveAccessToken` answered a missing subject through its callback. **Reproduced** 2026-10-20 (Node 24.15.0, MongoDB 7.0.43, `AUTH_DEFAULT_ROLES=denied`; probe held outside version control): on `v15.0.8` and `dev` the server exits on the first API v1 request with the token and again after each of 3 restarts, and on `dev` the websocket `authorize` path exits it too; on `93a74ce5` the same requests get 401 and the server stays up. #8815's three tests fail on `fade2299` and pass on `93a74ce5`. Queue `RT-PR-8815` |
| **BF-172** | **The Bolus Wizard Preview mixes the profile's units with the site's display units, so on a site whose profile is in the other units its bolus estimate, its warning and its target and sensitivity lines are wrong by a factor of about 18.** `calc` subtracts the profile's sensitivity and targets, as stored, from the reading scaled to the display units; nothing converts them when the profile's `units` differ. With an mmol/L profile on an mg/dL site, a 250 mg/dL reading and 1 U on board give an estimate of 80 U where the same arithmetic in one unit gives 1.29 U; with an mg/dL profile on an mmol/L site the estimate collapses and "excess insulin" is reported instead. Reported with a fix in PR #8819 (javier-erro, 2026-10-20) | `lib/plugins/boluswizardpreview.js:167` (effect from `getSensitivity`), `:178-179` and `:188` (targets and sensitivity, unconverted), `:89` (the warning's high-target test), `:252` and `:304` (the target lines) on `dev` `4bca2ac2`; the file is identical on `v15.0.8` `92d08342` | **high** — safety-relevant display: the estimate is a number people read as a suggested dose, and the BWP warning and snooze use it; only sites whose profile units differ from their display units are affected. Nothing is stored or sent to a device | yes | **merged 2026-10-25** (PR #8819, javier-erro, merge `f09a9382`, head `bbca2892`, by AndyLow91; not in any release): before merging, AndyLow91 merged `dev` into the branch and added `bbca2892`, which reads the profile's units at the plugin's time (`getUnits(undefined, sbx.time)`). A **known issue of 15.0.9** by the maintainer's decision (2026-10-21), named in the release notes. The fix was proposed in #8819 (head `18319a9f`, on `dev` `fade2299`). Reproduced 2026-10-21 (detail below) |
| **BF-173** | **The Careportal Bolus Wizard mixes the profile's units with the display units, so where the profile is in the other units its suggested insulin is wrong: about 35 times too much with an mmol/L profile on an mg/dl site, and a negative dose with an mg/dl profile on an mmol/L site.** `gatherBoluscalcData` takes the BG in the display units (the sensor reading through `scaleMgdl`, or as typed) and the profile's targets and sensitivity as stored, in the profile's `units`; nothing converts them. The display units are each viewer's browser setting, which starts as the site's `DISPLAY_UNITS`. With an mmol/L profile (sensitivity 3, targets 5 to 7) on an mg/dl site and 250 mg/dl the BG correction is 81 U where 2.3 U is right; with an mg/dl profile (54, 90 to 126) on an mmol/L site and 13.9 mmol/L it is −1.41 U where 2.3 U is right. The same mix as BF-172 in the other calculator; this one also fills the `Bolus Wizard` treatment it saves (`insulin`, and the `boluscalc` record's `isf`, `targetBGLow` and `targetBGHigh` as used, beside `units` set to the display units) | `lib/client/boluscalc.js:361-372` (values loaded unconverted), `:71` (sensor BG scaled to the display units), `:409-420` (the correction) on `dev` `4bca2ac2`; the same code on `v15.0.8` `92d08342` | **high** — the number is shown as a suggested dose and saved in a treatment; only where the profile's units differ from the viewer's display units. Nothing is sent to a device | yes | **merged 2026-10-25** (PR #8825, merge `dfd659ba`; not in any release); fixed 2026-10-21 on local branch `bf/boluscalc-profile-units` `ee0cc4f7` (one commit on `dev` `4bca2ac2`, not pushed: the targets and sensitivity are converted to the display units, rounded as shown, as `basalprofile.js` does; 4 tests in `tests/careportal.test.js`, the 2 mismatch tests fail on the unfixed bundle, the 2 same-unit controls pass on both). Reproduced in the headless client (detail below). Never converted since the calculator arrived in 0.9.0 (2015). Filed after the 15.0.9 readiness decision and not fixed in 15.0.9; named in the 15.0.9 release notes as a known issue (without its id), by the release-notes rewrite of 2026-10-21 (`9ed4a5441`), at the maintainers' request. **2026-10-21, after the release:** brought up to `dev` `04d435eb` by the merge commit `34c73bd7`, full suite 3573/0/4; pushed by the maintainer the same day as PR #8825 to `dev`. **2026-10-25:** merged (merge `dfd659ba`, head `b20a710b`, by AndyLow91), with AndyLow91's `b20a710b` reading the profile's units at the record's event time. Queue `BFQ-173` |
| **BF-174** | **The Careportal Bolus Wizard's profile picker changes nothing: the saved record names the chosen profile, but the sensitivity, targets and carb ratio come from the active profile.** `getCurrentProfile(time, spec_profile)` has ignored `spec_profile` since 14.0.0: #5572 (`802d9868`, 2020-06-12) made it return the name itself, and #5729 (`7283560e`, 2020-07-02, "Fix for boluscalc issue") removed that branch, so the name reaches only the cache key. The bolus calculator is the only caller that passes a name, and the IOB and COB it adds go through the same accessor. The picker shows only with the `profile` plugin's `multiple` setting on and more than one profile in the store | `lib/profilefunctions.js:200-220` (`getCurrentProfile`) and `:222-226` (`getUnits`, same argument) on `dev` `4bca2ac2`; `:179-196` on `v15.0.8` `92d08342`; caller `lib/client/boluscalc.js:347-367` | **medium** — a chosen profile's values are silently not used, and the saved record names a profile whose values it does not carry; only sites that show the picker | yes | **merged 2026-10-25** (PR #8826, merge `e2857b89`; not in any release); fixed 2026-10-21 on local branch `bf/profile-spec-honoured` `292f909a` (one commit on `dev` `4bca2ac2`, not pushed: a name that is in the store is used, anything else still gives the active profile; 5 tests in `tests/profile.spec-profile.test.js` and 2 in `tests/careportal.test.js`, one of each fails on the unfixed code). Reproduced (detail below). Worked from 0.9.0 to 13.x. Filed after the 15.0.9 readiness decision and not fixed in 15.0.9; named in the 15.0.9 release notes as a known issue (without its id), by the release-notes rewrite of 2026-10-21 (`9ed4a5441`), at the maintainers' request. **2026-10-21, after the release:** brought up to `dev` `04d435eb` by the merge commit `827df15e`, full suite 3576/0/4; pushed by the maintainer the same day as PR #8826 to `dev`; it must land with or after BF-173 (#8825), and **on 2026-10-25 it did** (merge `e2857b89`, head `9e3e1cc0`, 9 minutes after #8825's `dfd659ba`, by AndyLow91) (on this branch alone an mmol/L profile chosen on an mg/dl display gives 81 U where `dev`, which ignores the choice, gives 2.3 U). Queue `BFQ-174` |
| **BF-175** | ~~**Candidate: temp targets are converted from mmol/L only when `units` is exactly `'mmol'`.**~~ — **not a defect for any client that writes temp targets.** `convertTempTargetTreatmentUnites` tests `t.units == 'mmol'`; the fallback that follows converts any target below 20 whatever the units say. A wrong conversion needs mmol/L spelled other than `mmol` with both targets at or above 20 (360 mg/dL and up), or a target declared mg/dL below 20; no client sends either | `lib/data/ddata.js:455-485` on `dev` `b29f1bf7` (`:466` is the comparison, `:478` the below-20 fallback); `:320` on `v15.0.8` `92d08342` | none — not a defect. The converted value is read only by the chart's temp-target bars and tooltip | yes | **closed 2026-10-25 as invalid: not a defect** (session f4's measurement, proposed for closure by its BF-175 lane). Found 2026-10-21 from the BF-157 fix work, read, not run. **Measured** 2026-10-25 on `dev` `b29f1bf7` (Node v22.23.4, in process, no MongoDB): 51 unit spellings and target pairs through `ddata.processTreatments`, 14 wrong, every one of them a case no client produces (detail below). The careportal path showed a different defect, filed as BF-180. Queue `BFQ-175` |
| **BF-180** | **A careportal temp target entered on an mmol/L site is converted to mg/dL twice when a glucose value was left in the hidden BG field.** On an mmol/L site the careportal converts the targets to mg/dL (`normalize-treatment.js:66-70`) but sends the site's units, `mmol` (`careportal.js:321`). The Temporary Target form hides the BG field, but `filterInputs` does not clear `#glucoseValue` (`careportal.js:145-161`) and `gatherData` reads it (`:305`). The v1 `prepareData` deletes `units` only when no glucose is given (`lib/server/treatments.js:566-570`), so with a leftover glucose the record is stored with mg/dL targets labelled `mmol`, and `ddata.js:466` converts them a second time for the chart | `lib/client-core/careportal/normalize-treatment.js:66-70`, `lib/client/careportal.js:145-161`, `:305`, `:321`, `lib/server/treatments.js:566-570` and `lib/data/ddata.js:466` on `dev` `b29f1bf7`; the same code on `v15.0.9` by reading | **medium** (2026-10-25; was safety-relevant) — silently ignored by AndroidAPS and charted far off-scale: a temp target typed as 5.5/5.5 mmol/L after a leftover glucose of 6.1 is stored as 99.09/99.09 labelled `mmol` and charted at 1785.09 mg/dL. AndroidAPS (`externals/AndroidAPS` `7e1d537d`, read) treats units `mmol` as mmol/L and multiplies by 18 (`core/nssdk/.../NSTreatment.kt` `asMgdl`), and drops a temp target outside 72–180.16 mg/dL with only a debug log (`plugins/sync/.../nsclientV3/NsIncomingDataProcessor.kt:172-179`), so the target the user entered never reaches AndroidAPS and nothing tells them | yes | **merged 2026-10-26** (PR #8842, commit `bb1ad38e`, merge `85e5108a` at 10:33:08Z; not in any release). **fixed 2026-10-25** on local branch `bf/16.0.0-client-alarms` `bb1ad38e` (head `b7bf55e8` after merging `dev` `428b20b7`, not pushed): the careportal clears the hidden glucose field and labels converted targets `mg/dl`. **Reproduced in a real browser** by session f4's alarms lane on `dev` `b29f1bf7` and on `v15.0.9` `c6a0d8ed` (1785.09 charted). History: found 2026-10-25 from the BF-175 measurement and first reproduced through the real functions (the careportal's gather and normalisation, v1 `prepareData` and `ddata`, Node v22.23.4, no MongoDB); with the BG field empty the same entry is stored as 99.09/99.09 with `units` deleted, which is correct. AndroidAPS's handling is read, not run. The server-side counterpart is the opt-in `WRITE_VALIDATION` draft ([write-validation design](../../60-research/modernization/write-validation-design-2026-10-25.md)). Queue `BFQ-180` |
| **BF-181** | **One stored `srvModified` in the future pins the shared write clock ahead, and the pin survives restarts.** The server clock is `next() = max(Date.now(), last + 1)`, and at boot `restore()` (BF-144's fix, `a28fcecb`) seeds `last` from the largest stored `srvModified` across the six API v3 collections. One record stamped in the future moves every later write's `srvModified` to just above it, and each of those writes is itself future-stamped, so a restart restores the pin even after the first record is deleted. `v15.0.8` stores a client-sent `srvModified` verbatim on v1 entries POST, so an upgrade carries such a value forward | `lib/server/srv-dates.js` `next()` and `restore()` on `dev` `b29f1bf7` (from `a28fcecb`, in `v15.0.9`); the v1 entries POST of `v15.0.8` `92d08342` for the stored value | **medium** — every write after the pin carries a `srvModified` that can be far ahead (2100-01-01 in the upgrade run) until every future-stamped record is gone; the effect on API v3 history cursors such as AndroidAPS's is **not measured** | yes | **open, found 2026-10-25** from the BF-95 `srvModified` measurement. **Reproduced** on `dev` `b29f1bf7` (Node v22.23.4, MongoDB 8.0.34, booted server, `AUTH_DEFAULT_ROLES=denied`): one record at +24 h moved later writes 86,400,000 ms ahead, and they stayed ahead after that record was deleted and the server restarted. Upgrade arm: `v15.0.8` `92d08342` stored a client-sent `srvModified` of 2100-01-01 on a v1 entries POST; `dev` booted on that database stamped new writes at 2100-01-01. Not measured: history cursors, treatments and devicestatus written by 15.0.8, a `v15.0.9` boot, a real clock step. No fix prescribed. Queue `BFQ-181` |
| **BF-183** | **The API v3 storage socket logs the supplied credential when authorization fails.** `subscribe` logs `message.accessToken` when `resolveAccessToken` fails, and the whole subscribe message when it carries no token, so the server log holds whatever credential a client sent. The equivalent lines in `lib/api3/alarmSocket.js` are redacted on `dev`, and cut 4 changes them in `alarmSocket.js` only | `lib/api3/storageSocket.js:63` and `:76` on `dev` `b29f1bf7` and `v15.0.9` `c6a0d8ed` | **low** — the credential is written to the server's own log; reading it needs access to the host's logs; a mistyped or revoked credential is logged in full | yes | **merged 2026-10-26** (PR #8847, cut 4, commit `54115e95` (cherry-picked from `f6704b8a`), merge `e34efdef` at 12:15:29Z; not in any release). **fixed 2026-10-25** on local branch `bf/183-storage-socket-log-redaction` `f6704b8a` (one commit on `dev` `b29f1bf7`, not pushed; for cut 4): the two log lines use the alarm socket's redacted wording. **Reproduced live** before the fix on `dev` `b29f1bf7` (MongoDB 8.0.34, Node v22.23.4): a rejected subscription wrote the supplied credential and message to the server log; after the fix the credential appears nowhere in it. `tests/api3.storage-logging.test.js`, 5 passing; its 4 rejection cases fail with the change reverted. History: found 2026-10-25, first by reading. Queue `BFQ-183` |
| **BF-184** | **API v3 `/status` reports only wildcard permissions in `apiPermissions`.** The operation loops `for (let col in cols)`, which yields the collection keys, and `permsForCol` then reads `col.colName` from the key string, so every check is against `api:undefined:<verb>`. Only a permission that matches any collection name matches that: a token with only `api:treatments:read` gets `{}`, `api:*:read` gets `r` for every collection and `api:*:*` gets `crud` | `lib/api3/specific/status.js:43` (the loop) and `:17-31` (`col.colName`) on `dev` `b29f1bf7`; the same loop on `v15.0.9` `c6a0d8ed` and `v15.0.8` `92d08342` | **low** — a client that reads its rights from `/status` is told it has none for a collection-scoped token; AndroidAPS works around it (`NSAndroidClientImpl.withSettingsRights`, read) | yes | **open, found 2026-10-25.** **Reproduced** on `dev` `b29f1bf7` by session f4's API v3 contract lane (an in-process probe through the API v3 test fixture, three tokens). Fix, **UNVERIFIED**: iterate the values (or read the key as the name). Queue `BFQ-184` |
| **BF-186** | **API v3 writes a whole record to the server log when a client's `identifier` differs from the one it computes.** `resolveIdentifier` calls `console.warn` with both identifiers and then `console.log(doc)`, so the record's contents (glucose values, treatment amounts, notes) reach the server log every time a client sends its own `identifier` | `lib/api3/shared/operationTools.js:126-127` on `dev` `b29f1bf7`; `:119-120` on `v15.0.9` `c6a0d8ed` (read) | **low** — health data in the server's own log; reading it needs access to the host's logs; any client that sends its own `identifier` triggers it | yes | **merged 2026-10-26** (PR #8845, commit `b34f6703`, merge `900abf7a` at 11:34:16Z; not in any release). **fixed 2026-10-25** on branch `bf/16.0.0-record-identity` `b34f6703` (**in PR #8845 to `dev`**, head `bf37858e` after merging `dev` `428b20b7`, pending push; the remote shows `539856ef`): the record is no longer logged. Found 2026-10-25 by session f4's identity lane, read at `b29f1bf7` and seen in test output. Queue `BFQ-186` |
| **BF-187** | **An entries pattern segment longer than the `braces` parser's own input limit is answered 500, not 400.** On `/api/v1/times`, `/api/v1/times/echo` and `/api/v1/slice`, BF-151's count guard parses the segment with `braces.parse`, which throws a `SyntaxError` for input over its maximum length; the error reaches the error handler and is answered 500. Mechanism only: adjacent to a private advisory | `lib/api/entries/index.js` `count_patterns` (`braces.parse`, `:688`) on `dev` `b29f1bf7`; the same guard on `v15.0.9` (read) | **low** — a malformed request gets a server error instead of a client error; the process keeps running | yes | **open, found 2026-10-25.** **Reproduced** on `dev` code by session f4's lane; `v15.0.9` by reading. Fix direction, **UNVERIFIED**: answer 400 before parsing when a segment exceeds the parser's limit. Queue `BFQ-187` |
| **BF-188** | **With no client bundle directory the server exits at boot with an unexplained module error.** `app.js` resolves `node_modules/.cache/_ns_cache/public` with `require.resolve` while creating the app; when the bundle was never built the process exits with "Cannot find module '/node_modules/.cache/_ns_cache/public'", which names neither the bundle nor the fix | `lib/server/app.js:362` (`resolvePath`, `:19`) on `dev` `b29f1bf7`; `:359` on `v15.0.9` (read) | **low** — a clearer-message item: the install or build step is what failed, and BF-179's fix stops a production-only install with no bundle at install time with a message instead | yes | **open, found 2026-10-25.** **Reproduced** by session f4's cut-fixes lane on `bf/179-omit-dev-install` `1cf70838` (`dev` `b29f1bf7` plus the `postinstall` change; `lib/` unchanged) by booting a tree with no bundle. Fix direction, **UNVERIFIED**: a boot error naming the missing bundle and the build command. Queue `BFQ-188` |
| **BF-190** | **An alarm on a page without a current reading cannot be silenced from the page.** Each redraw calls `clearCurrentSGV`, which strips the `alarming` classes while the alarm sound keeps looping; the BG button opens the silence menu only while the page is alarming | `lib/client/index.js:656` (`clearCurrentSGV`) on `dev` `b29f1bf7`; `:640` on `v15.0.9` (read) | **medium** — an alarm keeps sounding with no way to silence it on that page short of closing or reloading it | yes | **merged 2026-10-26** (PR #8842, commit `5fb199b3` (with BF-92), merge `85e5108a` at 10:33:08Z; not in any release). **fixed 2026-10-25** on local branch `bf/16.0.0-client-alarms` `5fb199b3` (with BF-92; head `b7bf55e8` after merging `dev` `428b20b7`, not pushed): `clearCurrentSGV` keeps the alarm classes while an alarm is in progress, and `stopAlarm` alone clears them. **Reproduced** in a real browser with BF-92's presentation change applied (`alarming: false, playing: 1`); on `dev` without that change a page with no reading presents no server alarm at all (BF-92). On `v15.0.9`, read, not run: reachable on a page whose latest reading is more than 15 minutes old. Queue `BFQ-190` |
| **BF-191** | **A stored treatment can stop the server process, and keeps doing so after a restart.** A record stored with an unexpected field type through a write path that does not check types can stop the server process, and the stored record keeps doing so after a restart until it is removed. Writing it needs a credential with treatment write access. | not described here while live on the shipping release | **high (availability, persistent)** — needs a credential with treatment write access | yes | **open, found 2026-10-25.** Found 2026-10-25 by session f4's AndroidAPS-safety lane; reproduced on `dev` `b29f1bf7` and `v15.0.9` `c6a0d8ed`. Fix in preparation on a local branch, to ship in 16.0.0 (maintainer decision 2026-10-25), through the maintainer's private advisory process. 2026-10-25: a second record kind of the same class was found and is covered by the same fix; the fix is prepared on a local branch (private) and API v1's refusal of such a record will answer 400 with its message instead of 500 (maintainer decision 2026-10-25). 2026-10-25: the fix also refuses such values on write for the second record kind, and tolerates on read a related field that working sites may hold (maintainer decision). **DISCLOSURE: mechanism only while live on the shipping release.** 2026-12-21, verified end to end (`official/dev` `813db2c64`, Node 22.24.0, MongoDB 8.0.40; 15.0.9 `c6a0d8ed` at function level): the residual is **still present** on `813db2c64`. API v1 refuses the value; API v3 and the socket still store it, and a restart stops again until the record is removed. The two other shapes the advisory named (null, missing) keep the process running, so they are not part of the residual (**reproduced**). The old branch `bf/191-treatment-field-types` is stale (1267 commits behind, 6 files conflict, and it does not cover BF-283 or BF-284); the crash-class lane (`claude/sec16-crash-20261221`, base `official/dev` `813db2c64`) supersedes it. Related class members: BF-283, BF-284. Queue `BFQ-191` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `9781e0f68`, `9c15b214d`, `d549eb613`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-193** | **The realtime socket, and several API v1 routes and server diagnostics, write every record a client sends to the server log.** The `dbAdd`, `dbUpdate`, `dbUpdateUnset` and `dbRemove` handlers each log the client id and the whole `data` argument before checking it, so the contents of every treatment, entry, profile or device-status write over the socket (glucose values, insulin and carbohydrate amounts, notes) reach the server log; the API v1 treatments `POST` and `PUT`, profile and activity routes and a few server diagnostics log whole records too | `lib/server/websocket.js:368`, `:440`, `:508` and `:827` on `dev` `47723cda`; `:368`, `:440`, `:508` and `:816` on `v15.0.9` `c6a0d8ed` (read); the other sites are listed in the detail section | **low** — health data in the server's own log, as BF-186 was for API v3; reading it needs access to the host's logs; every socket write triggers it | yes | **merged 2026-10-27** (PR #8856, head `6c9af523`, merge `eed31dca` at 20:09:35Z). Earlier: **fixed 2026-10-26** on branch `bf/16.0.0-log-privacy` `8ae43eb4` (based on `dev` `47723cda`), **in draft PR #8856 to `dev`** (opened 2026-10-26 by the maintainer, head `8ae43eb4`): every such line logs a summary (operation, collection, client, record reference, `eventType` or item count) through one helper, `recordForLog` in `lib/server/log-privacy.js`, and adds the record only when the existing `DEBUG_LOGGING` is on; refusal lines are bounded and redacted. Decided 2026-10-26 by the maintainer (one gate, no new setting). **Reproduced** by the fix's own test: with the source reverted, 6 of its 7 cases fail. Found 2026-10-26 by a read-only compatibility audit of `dev` `47723cda`. Not yet covered, read-derived: storage error lines that log whole MongoDB error objects (detail section). Queue `BFQ-193` |
| **BF-194** | **API v1 removes `units` from a treatment that has no glucose value, so a Temporary Target sent in mmol/L is stored with mmol/L numbers and no units, and reads as mg/dL.** `prepareData` deletes `glucose`, `glucoseType` and `units` together when `glucose` is 0 or not a number, before `WRITE_VALIDATION` sees the record, so no mode catches it: an API v1 Temporary Target posted with `units` `mmol/L` and targets 6.0 is stored as targets 6 with no `units`, and a reader that takes a missing `units` as mg/dL reads 6 mg/dL | `lib/server/treatments.js:639-643` on `dev` `47723cda`; `:566-570` on `v15.0.9` `c6a0d8ed` | **medium** — a temp target the person set in mmol/L is stored as a value far below any glucose target, with nothing in the reply or the log; which uploaders send API v1 temp targets in mmol/L is not surveyed | yes | **merged 2026-10-27** to `dev` as `db3b9e4e` (#8872, fix `7b74110c`), not yet released, under the maintainer's decision of 2026-10-27 (convert and always label): every write path stores a Temporary Target in mg/dL labelled `mg/dl`; red on `ca1652d6`'s `lib/` (45 failing), npm test and test:all pass. Found 2026-10-26. **Reproduced** by a client replay against booted servers (integration record R15): the same request stores `units` undefined on `v15.0.9` and on `dev` `47723cda` under `WRITE_VALIDATION` unset, `off`, `log` and `reject`. BF-180 is the careportal half of the same code path (its fix stops the careportal sending a leftover glucose); this entry is the server's handling of any API v1 client. Fix direction, **UNVERIFIED**, a maintainer decision: keep `units` on a Temporary Target (or on any record with targets) when no glucose is given, or convert, or refuse under `reject`. Queue `BFQ-194` |
| **BF-195** | **After a profile re-send, the realtime socket can push the profile as it was before the write.** The profile merge path emits `data-received` before its merge write has finished, so the reload it triggers can read the old profile, and the socket's `dataUpdate` then carries that old profile to every connected page and follower until the next update | `lib/server/profile.js:171` (`ctx.bus.emit('data-received')`) on `dev` `47723cda`; `:90` on `v15.0.9` `c6a0d8ed` (read) | **low** — a race: a follower or page shows the earlier profile after a profile is re-sent, until the next data update; the stored profile is correct | yes | **merged 2026-10-27** (PR #8859, head `87f1aeb8`, merge `94899828` at 19:52:21Z). Earlier: **fixed 2026-10-26** on branch `bf/16.0.0-null-removes` as `1bdce62c` (based on `dev` `47723cda`), **in draft PR #8859 to `dev`** (opened 2026-10-26 by the maintainer, head `fc170a4c`, with Q1b, `ID-SIMPLE-MATCH` and the devicestatus `identifier` rule): `data-received` is emitted after the profile write completes. Measured by session -66: `npm test` 4375 passing, 0 failing, 3 pending and `test:all` 4703 passing, 0 failing, 3 pending (re-run on `fc170a4c` 2026-10-26 on Node 22.23.4 and MongoDB 5.0; the first run, before push, had 1 environmental failure, `tests/development-watch.test.js` `ENOSPC` on the host's file-watcher limit). Found 2026-10-26 by the Q1b study. **Reproduced** 2/2 on `dev` `47723cda` and on lab branch `lab/q1b-null-removes` `63c33a0e` (a socket client receives the old profile in `dataUpdate` after a profile re-send); `v15.0.9` by reading. Queue `BFQ-195` |
| **BF-196** | **API v1 `/notifications/ack` answers a caller without the ack permission with HTTP 500, not 401.** `isPermitted` refuses with `res.sendJSONStatus`, which the notifications router never installs, so the refusal throws `TypeError: res.sendJSONStatus is not a function` and the error handler answers 500. The refusal still holds: nothing is acknowledged | `lib/authorization/index.js:294`; `lib/api/notifications-api.js:23` on the PR #8858 branch `d46ef808` (`dev` `c08cbe03` plus documents); `:24` on `v15.0.9` `c6a0d8ed` (read) | **low** — a client that is refused cannot tell a missing permission from a server fault; nothing is acknowledged | yes | **open, found 2026-10-26** by the route audit for PR #8858. **Reproduced** on the branch with `AUTH_DEFAULT_ROLES` `denied` and `readable` (no credential → 500, API secret → 200); `v15.0.9` by reading. Fix direction, **UNVERIFIED**: install `wares.sendJSONStatus` on the router, as the other API v1 routers do. Queue `BFQ-196` |
| **BF-197** | **API v1 `/echo/{storage}` answers 500 for a name that is not a storage layer.** `echo_query` reads `ctx[storage].query_for` without checking that `ctx[storage]` exists, so `/api/v1/echo/notastore` throws a `TypeError`. The route needs a read credential and returns no data | `lib/api/entries/index.js:382` (`echo_query`) on `d46ef808`; `:451` on `v15.0.9` (read) | **low** — a debug route answers a mistyped name with a server error instead of 400 or 404 | yes | **open, found 2026-10-26** by the route audit for PR #8858. **Reproduced** on the branch (`/echo/notastore` with the API secret → 500); `v15.0.9` by reading. Fix direction, **UNVERIFIED**: answer 404 for a name that is not a storage layer. **Re-measure on `official/dev` `813db2c64`:** read-derived, `4bb9d8be7` (in its ancestry) adds a guard and answers 400, so the entry is likely fixed on `dev`; not yet run, so not marked fixed. Queue `BFQ-196` |
| **BF-198** | **API v1 delete-by-id for profile, food and activity answers 200 `{}` whatever the storage layer reports.** Each handler's callback ignores the error argument, so a delete that fails in storage is reported to the client as done | `lib/api/profile/index.js:193-194` on `d46ef808`, `:176-177` on `v15.0.9`; the same pattern in `lib/api/food/index.js` and `lib/api/activity/index.js` (read) | **low** — needs a storage fault; then a client believes a record was deleted that is still stored, and shows or re-sends accordingly | yes | **open, found 2026-10-26** by the route audit for PR #8858, read, not run (it needs a storage fault). Fix direction, **UNVERIFIED**: pass the error on (`next(err)`), as the treatments and entries deletes do. Queue `BFQ-196` |
| **BF-199** | **The README says API v1 reads cover "the last 2 days" by default; the server reads four.** `lib/server/query.js` sets the default window to `TWO_DAYS * 2`, and the README's *Nightscout API* section still says two days | `README.md:220` and `lib/server/query.js:46-49` on `d46ef808`; `README.md:210` on `v15.0.9` (read) | **low** — documentation: a client author who trusts the README expects fewer days than are returned, or deleted | yes | **open, found 2026-10-26** by the route audit for PR #8858. **Reproduced** on the branch: the echo query shows `$gte` now − 345,600,000 ms. PR #8858's API v1 document already says four days. Fix: one README sentence. Queue `BFQ-196` |
| **BF-200** | **On `dev`, one read request to API v2's data-snapshot route with a time the server cannot use stops the whole process.** The route passed the parsed time to the data loader unchecked, an unusable time made each loader's `toISOString` throw, and since the move from `async` to `lib/utils/callback-tasks` (`26d0908a`) loaders started after the first throw run from a storage callback where nothing catches the error. Needs read access only | `lib/data/endpoints.js:56-60` and `lib/data/dataloader.js:346` (`loadProfileSwitchTreatments`), `lib/utils/callback-tasks.js:24-43` on `dev` `2dc0c1bc` | **high on `dev`** — any reader (and anonymous users on sites that allow anonymous reads) can stop the server; `dev` is run by volunteer testers. **Not in a release:** `v15.0.9` answers 500 and keeps running | no (`dev` only) | **merged 2026-10-27** (PR #8868, head `2ca7dfc8`, merge `88676086` at 20:01:50Z). Earlier: **in review 2026-10-27** in **PR #8868** (opened by the maintainer at 19:50:31Z, head `2ca7dfc8`: `434c0157` and `2564e5dc` with `dev` `94899828` merged in). Earlier: **fixed on an unmerged branch, found 2026-10-27** by the route census for the next-gen platform lane. **Reproduced** on `dev` `2dc0c1bc` and `feat/storage-writes` `38b910d7` (process exits code 1) and on `v15.0.9` `c6a0d8ed` (500, process alive), MongoDB 7.0.43. Fix: `bf/16.0.0-ddata-at-crash` `434c0157` (400 for an unparseable time; the loader refuses an unusable time before any query); red control 0 passing / 5 failing on `dev`; `npm test` 4487 passing / 1 failing / 3 pending, the failure the host's inotify limit (nodemon watch test), not this change. Follow-up, **UNVERIFIED**: `callback-tasks.parallel` keeps starting tasks after one throws, unlike `async`; a general hazard for its callers |
| **BF-204** | **API v2's data-snapshot route answers with the live last 48 hours instead of data framed at the requested time.** The framed reload is merged into the shared in-memory cache, whose retention is measured from the current time, and the whole cache is returned | `lib/data/endpoints.js` and the cache merge in `lib/data/dataloader.js` (`insertDataRef`) on `dev` `db3b9e4e`; the same shape on `v15.0.9` `c6a0d8ed` (read) | **medium** — a caller asking for a past snapshot gets present data with no sign of it; correctness, not security | yes | **merged 2026-10-28** to `dev` as `e1f7ac41` (#8873, 05:20Z, head `1c50c29a`), not yet released; earlier, **fixed 2026-10-27** on local branch `bf/16.0.0-views-data` (four commits on `dev` `db3b9e4e`, head `80a414c7`, not pushed; built by session -65; its new tests fail on `dev`'s `lib/` and pass on the branch, re-checked by session -4f: 39 passing, 7 failing with `lib/` at `db3b9e4e`), commit `6b47afa9`: a past time is answered from its own query and the shared cache is left untouched. Found 2026-10-27. **Reproduced** on `dev` `db3b9e4e` by session -65's ST-VIEWS census (synthetic fixture, clean cache): snapshots requested 6, 24 and 72 hours back each held the same live 48 hours of readings. Mechanism only here (BF-70 rule: live on the release). Queue `BFQ-204` |
| **BF-205** | **Records with the same timestamp come back in a different order between in-memory loads**, because the loader queries finish in a varying order and the sort by `mills` is stable | `lib/data/dataloader.js:116-121` on `dev` `db3b9e4e` | **low**: `processDurations` keeps the first record per `mills`, so which of two same-time temp basals, temp targets or profile switches survives varies between loads (reproduced in a unit test, 2026-10-27) | yes | **merged 2026-10-28** to `dev` as `e1f7ac41` (#8873, 05:20Z, head `1c50c29a`), not yet released; earlier, **fixed 2026-10-27** on local branch `bf/16.0.0-views-data` (four commits on `dev` `db3b9e4e`, head `80a414c7`, not pushed; built by session -65; its new tests fail on `dev`'s `lib/` and pass on the branch, re-checked by session -4f: 39 passing, 7 failing with `lib/` at `db3b9e4e`), commit `df95900f`: ties ordered by `mills`, then `_id`, so the lower `_id` is kept. Found 2026-10-27; order swap **reproduced** by session -65's ST-VIEWS census; the duration consequence **reproduced** by a unit test on the branch (stub storage, two Temp Basals at the same `mills`). Queue `BFQ-205` |
| **BF-206** | **A device-reported IOB with no timestamp is dated by the server's clock**, so within the recency window it sorts as newest | `lib/plugins/iob.js:124,131` (`fromDeviceStatus`) on `dev` `db3b9e4e` | **medium**: within the 30-minute window an untimestamped IOB wins over a newer timestamped one (OpenAPS and Loop; reproduced in a unit test, 2026-10-27), and IOB feeds the bolus wizard preview and its high-alarm snooze. Corrected 2026-10-27: the recency check uses the device status's own time, so an old status cannot pass as current | yes | **merged 2026-10-28** to `dev` as `e1f7ac41` (#8873, 05:20Z, head `1c50c29a`), not yet released; earlier, **fixed 2026-10-27** on local branch `bf/16.0.0-views-data` (four commits on `dev` `db3b9e4e`, head `80a414c7`, not pushed; built by session -65; its new tests fail on `dev`'s `lib/` and pass on the branch, re-checked by session -4f: 39 passing, 7 failing with `lib/` at `db3b9e4e`), commit `675560ab`: an undated IOB takes its device status's time, then `created_at`. Found 2026-10-27; nondeterminism **reproduced** by the census, the newest-wins consequence **reproduced** by a unit test on the branch. **Also reproduced on a real captured payload shape** (2026-10-28, from #8873's CI): sanitised AndroidAPS device statuses carry no IOB time, so on `dev` every IOB in the window is dated now and the IOB pill shows the *oldest* recent status's IOB and basal; the committed pill golden had recorded the bug. Current AndroidAPS writes the time (`IobTotalExtension.kt:52`), so some uploads are affected, not all. In PR #8873 (opened 2026-10-28 02:26Z); the golden is regenerated in `1c50c29a`, not yet pushed. Queue `BFQ-206` |
| **BF-207** | **Sensor age (`sage`) uses the earliest of several Sensor Start events in the same hour, where the newest is intended.** It replaces a found event only when the whole-hour age is strictly smaller, so within a burst the first one stays. The shown date and notes are the earliest's; the alarms are not affected | `lib/plugins/sensorage.js:84-100` on `dev` `db3b9e4e` | **low**: display only (the shown start date, notes and minute fractions). Corrected 2026-10-27: a test shows that across a whole-hour boundary the newer start already wins (smaller age), and within one hour every start has the same whole-hour age, which the alarms use, so the alarms do not move | yes | **open, found 2026-10-27.** **Observed** on a corpus fixture by session -65's ST-VIEWS census: four Sensor Starts within 9 s, with the earliest kept. The earlier read-derived alarm consequence was **wrong** (corrected by a test on the fix branch). **merged 2026-10-28** to `dev` as `e1f7ac41` (#8873, 05:20Z, head `1c50c29a`), not yet released; earlier, **Fixed 2026-10-27** on local branch `bf/16.0.0-views-data` (four commits on `dev` `db3b9e4e`, head `80a414c7`, not pushed; built by session -65; its new tests fail on `dev`'s `lib/` and pass on the branch, re-checked by session -4f: 39 passing, 7 failing with `lib/` at `db3b9e4e`), commit `80a414c7`: the newer event wins on equal whole-hour age; `cage`, `iage` and `bage` share the comparison and are unchanged (maintainer: sage only). Intended behaviour decided by the maintainer 2026-10-27 in session -65 ("latest is correct"; relayed from -65). Queue `BFQ-207` |
| **BF-208** | **An API v1 delete by a non-hex `_id` can answer 200 and announce a removal while nothing is removed.** For entries, the id in the path is read as an entries query rather than an `_id`; for treatments, a numeric `_id` is not matched | `lib/api/entries/index.js` and `lib/api/treatments/index.js` delete handlers on `dev` `db3b9e4e` (mechanism read; outcome measured) | **low** — such ids are not created by the API paths the client survey covers; a script or a record imported straight into MongoDB can carry them, and a client then believes a delete happened | yes | **open, found 2026-10-27.** **Measured** by the write-contract matrix's new `harddelete-custom` and `harddelete-num` forms (pin `dev-db3b9e4e-v2.json`): entries custom and numeric ids answer 200 `{acknowledged,deletedCount,n}`, emit `remove (reload)` and leave the record; a treatments numeric id answers 200, emits `remove (id)` and leaves the record (a treatments custom string id is deleted). Socket and in-process removes delete both forms. Related to BF-198 (profile, food, activity answer 200 whatever storage reports). Queue `BFQ-208` |
| **BF-209** | **Two identical treatments sent over the socket within 2 seconds of each other are stored as one, even when they come from different clients.** The socket `dbAdd` similar match (same `eventType`, same amounts, within ±2 s) checks only `NSCLIENT_ID` of the client identity fields, so a write with another `syncIdentifier`, `id` or `uuid`, or with no identity at all, is taken for the stored record: no second record is written and the stored one's `created_at` is moved. The BF-121 fix covered the socket's exact match only | `lib/server/websocket.js` `processSingleDbAdd` similar match (`:618-645` on `v15.0.9`; `:778-830` on `dev` `ca1652d6`) | **safety** (dosing-relevant data loss, narrow): a second carb or insulin entry is missing from what Nightscout stores, shows and hands to followers, with no error. Reach is limited to socket writers: AndroidAPS's v1 NSClient (3.4.2.x; removed in 4.0.0; sends no identity) and the website's chart-drag split | yes | **merged to `dev` 2026-10-30 00:50Z as `cf3d4b8f` (#8877, head `ac5d77fb`, merged by the maintainer); in the 16.0.0 merge list, not released.** **open, found 2026-10-29; maintainer: correct BF-121's text and fix it for the pending release candidate (16.0.0 merge list), in one backfix with BF-210; BF-210 was withdrawn the same day, and BF-211 joins #8877 instead.** #8877 ready to update to `ac5d77fb` (2026-10-29): `567f0612` restores the amount rule with pins (a carbs-only re-send next to a stored carbs-and-insulin record stays one record), and `ac5d77fb` is BF-211; `npm test` 4858/0/3; the matrix against dev moves `treatments × v3 × ws` as intended, plus the racy `cache` field of one device-status cell (0 differing with cross-path cells left out). Scope decided 2026-10-29: in the similar match only, `identifier` decides when present (same: one record, different: a second record), because applying the legacy client-id rule as is would make an `identifier`-only re-send a duplicate; the exact match is unchanged. Recognising `identifier` at any time waits for ID-FIRST-MATCH and D-LOOP-ID's rule on whether a match may change the date. **Measured** by session -4f's dedupe gate (`test/ws-dedupe` `fe1aee82`, 58 tests, ablations red) on `0671b430`, and the same fixtures on `v15.0.9` `c6a0d8ed`. #8780's PR body limited its identity rule to the exact match; the register line and its test header overstated it. Related: BF-121, BF-09 **Draft PR #8877, opened 2026-10-29** (crm `bf/16.0.0-socket-similar-match` `ebed6323` on `dev` `e1f7ac41` (with the dedupe gate `d6b0ef47`); `npm test` 4759 → 4853/0/3; each rule's ablation red alone; the exact match's selector identical over 559,872 inputs; one matrix cell moves on purpose (`treatments × v3 × ws`, now 2 records like v1 and in-process)). |
| **BF-210** | **A treatment sent over the socket without an amount can be taken for a stored treatment that has one.** In the socket `dbAdd` similar match, an amount (`insulin`, `carbs`) the write does not carry, or carries as null, `''` or `false`, is not part of the match. For example, a Correction Bolus with no `insulin` matches a stored 1 U bolus of the same `eventType` a second earlier: nothing new is stored and the stored one's `created_at` is moved. BF-09 already treats an explicit 0 as "none"; a missing or empty field is not treated the same way | `lib/server/websocket.js` `processSingleDbAdd` similar match (same lines as BF-209) | **low** (narrow): the swallowed record carries no amount, and the stored bolus's time moves by up to 2 s. Same reach as BF-209 | yes | **closed, not a defect (maintainer, 2026-10-29).** Today's behaviour is intended: a nearby upload of the same event type whose amounts match a stored record is absorbed, so the fix was withdrawn from #8877 before merge. The fix made a carbs-only re-send next to a stored carbs-and-insulin record a second record, which double-counts carbs on board, and the only thing it rescued was an upload carrying no amount. Linking a bolus to carbs eaten later as one meal belongs in the display layer, not in storage de-duplication. **Measured** by session -4f's dedupe gate on `0671b430` and on `v15.0.9`. Related: BF-09, BF-209 |
| **BF-211** | **A delete by query in one collection empties the in-memory cache of all three (entries, treatments, device status), so the next load re-reads days of data from MongoDB.** `lib/server/cache.js` `dataChanged` treats a `remove` with no ids as "flush everything". A v1 delete by query sends no ids unless it deleted exactly one record, and that includes a delete that matched nothing | `lib/server/cache.js` `dataChanged`; `cacheRemoval()` for v1 deletes by query; API v3 `deleteManyOr` (auto-prune) when it removes more than one | **low** (cost, not correctness): the reload refills the caches. Measured: a 3-record treatments delete by query made the next load return 890 documents and 716,202 bytes, where a per-record delete returns 4 documents and 6,226 bytes. That matters for sites on MongoDB Atlas's free tier, whose transfer is capped | yes | **merged to `dev` 2026-10-30 00:50Z as `cf3d4b8f` (#8877, head `ac5d77fb`, merged by the maintainer); in the 16.0.0 merge list, not released.** **open, found 2026-10-29; maintainer: in the 16.0.0 merge list (2026-10-29), added to #8877.** Fix: crm `bf/16.0.0-cache-flush-scope` `13107d1e` on `dev` `e1f7ac41`, calling the existing `invalidate(type)`, with 3 tests red on dev; `npm test` 4759 → 4762/0/3; the lab probe drops the reload to 32 docs and 10,289 bytes. **Measured** by the cache-value lab (`tools/lab/cache-value`, `dev` `e1f7ac41`, MongoDB 8.0.34), with a red/green control: flushing only the collection deleted from keeps the other two caches, and the reload returns 32 documents and 10,247 bytes. Present since `f878ce11` (2020-09-20, first in 14.0.4), and the same in `v15.0.9`. `dev` already has `cache.invalidate(type)` for a per-collection flush. Related: Q-A (the watermark catch-up), Q-U |
| **BF-212** | **Moving the insulin or the carbs of a treatment on the chart leaves two stored records with one client identity; a re-send can then overwrite one record's amount with the other's, and a later full re-upload of the original can show the moved insulin twice.** The chart's "Move insulin" and "Move carbs" split a treatment that holds both: the stored record keeps one half, and the other half is stored as a new record built from a copy of it. The copy drops `_id` and `NSCLIENT_ID` but keeps `syncIdentifier`, `id`, `uuid` and `identifier`, so two stored records carry the same client identity. API v3 GET by `identifier` and API v3 deduplication then resolve to the new half, and a v1 upsert by `identifier` replaces the original but replies with the new half's `_id`. Separately, and also when the copy carries no client identity: a full re-upload of the original by the client that still holds it writes the moved insulin back onto the original, so the insulin is stored, and counted on the chart, twice. Once two stored treatments share one `identifier` (the split is one way this happens), a v1 or in-process re-send of either lands on the older record: a re-send of the newer one overwrites the older one's body, so two records hold the newer body and the older amount is lost; API v3 picks the newer record instead and refuses a re-send of the older one with 400 **[M]** | `lib/client/treatmenttime.js` `splitRecord` (`:60-73` on `dev` `e1f7ac41` and on `v15.0.9`), called from `lib/client/renderer.js` (`:1032` and `:1065` on `e1f7ac41`) | **safety** (dosing-relevant data loss and display, narrow): a stored treatment amount can be overwritten by another record's amount, and insulin on board (IOB) shown on the chart, and the records handed to followers, can count the moved insulin twice, with no error. Reach is limited to a chart drag of a record that holds both insulin and carbs | yes | **Split fix merged to `dev` 2026-10-30 01:48Z as `d51c7a60` (PR #8878), not released; the rest of BF-212 stays open.** It was opened 2026-10-30 01:42Z (maintainer: a 16.0.0 backfix, ID-Q5): crm `bf/16.0.0-split-identity` `57f333b4` on `dev` `cf3d4b8f`. `splitRecord` drops `syncIdentifier`, `id`, `uuid` and `identifier` beside `_id` and `NSCLIENT_ID`, with a unit test that is red on dev; `npm test` 4858 → 4859/0/3; the probe now finds 1 record per identity. The re-upload double count remains. **open, found 2026-10-29.** Maintainer's direction (2026-10-29): a lossy edit of a controller-claimed record (one that carries a client identity) needs a manual confirmation. **Reproduced** on `dev` `e1f7ac41` by a local probe on synthetic data that replays the socket messages the chart sends (crm `probe/split-ident-2026-10-29` `95570d41`), with a control in which the copy carries no client identity: the shared-identity effects go away under the control, and the re-upload double count does not. The overwrite of a shared-identifier record is **measured** by session -4f's write-contract matrix extension (QC-MATRIX-IDF, pin `tools/qc/results/write-contract-matrix/dev-e1f7ac41-idfirst.json`, `dev` `e1f7ac41`: treatments A and B sharing one `identifier`, B two minutes later with another amount; on v1 and in-process a re-send of B or of A lands on A, and A's amount is lost when B is re-sent; on API v3 the lookup picks B and a re-send of A is 400). Not run on `v15.0.9`; `splitRecord` there is the same code (read). Related: BF-103 (the split's time fields), BF-209, D-LOOP-ID |
| **BF-213** | **The URGENT pump reservoir alarm is never raised when the pump status gives the level through `reservoir_level_override`.** `prepareData` takes the level from the override and leaves the notification `title` undefined, so `requestNotify` refuses the request as incomplete | `lib/plugins/pump.js` `prepareData` (`:242-243` on `dev` `991b0654`) | **safety** (a missed URGENT alarm): sites whose uploader sends the override get no low-reservoir alarm; the cause is read from code | yes | **Merged to `dev` 2026-10-30 16:24Z as `305a6533` (PR #8880, head `0e5c25be`), not released.** Found 2026-10-30 by the ST-VIEWS replay lab (crm `lab/views-replay` `b4762955`, local): reproduced on one corpus export, on both the resident path and the view |
| **BF-214** | **A v1 device-status delete by query leaves the device-status cache empty until the next heartbeat.** `remove()` emits `data-update` with op `remove` and no changes but, unlike the entries and treatments removes, no `data-received` | `lib/server/devicestatus.js` `remove()` on `dev` `991b0654`; compare `lib/server/entries.js:63`, `lib/server/treatments.js:399` | **low** (display): the loop and pump pills can go blank for up to a heartbeat (about 56 s measured); a delete by `_id` does not trigger it (read) | yes | **Merged to `dev` 2026-10-30 16:24Z as `305a6533` (PR #8880, head `0e5c25be`), not released.** Measured by session -7d's cache catch-up lab (`tools/lab/cache-catchup`, `lab.js --only query-delete-devicestatus-10 --settle-ms 90000`, dev arm) on `dev` `991b0654`; `v15.0.9` has the same `remove()` (read, not run). Same family as BF-93 and BF-195 |
| **BF-215** | **A numeric `identifier` on an API v1 or in-process treatment write answers 500 and stores nothing.** The other collections store it; API v3 answers 400 | treatments write path on `dev` `991b0654` (cell `treatments v1 idfmt-number-single`) | **low**: an uploader sending a number loses the treatment with a server error | yes | **Merged to `dev` 2026-11-01 01:26Z as `164e6ae8` (PR #8879, head `2d79d30b`), not released.** Fixed by ID-FIRST-MATCH slice 2: a non-string `identifier` is treated as absent with a warning under `WRITE_IDENTIFIER=lenient` and refused 400 under `strict`. Measured 2026-10-30 by session -4f's QC-MATRIX-IDFMT cells (pin `tools/qc/results/write-contract-matrix/dev-991b0654-idformat.json`, `dev` `991b0654`) |
| **BF-216** | **Two different apps that send the same placeholder `identifier` share one stored record.** Over API v1 or in-process, entries merge, a treatment from app B overwrites app A's, and a device status from app B is answered 200 but not stored, whichever path wrote first. The values are `undefined`, `null`, `invalid`, `NaN`, `unknown` and whitespace-only; `""` and JSON null never match | the identifier match on the v1 and in-process paths on `dev` `991b0654` (cells `*-twoapp`) | **safety** (dosing-relevant data loss, narrow): only uploaders that send a placeholder string as `identifier` | yes | **Merged to `dev` 2026-11-01 01:26Z as `164e6ae8` (PR #8879, head `2d79d30b`), not released.** Fixed by ID-FIRST-MATCH slice 2 with the placeholder list decided 2026-10-30 (case-insensitive: those values and empty are treated as absent with a warning). Measured 2026-10-30 by session -4f's QC-MATRIX-IDFMT cells (pin `dev-991b0654-idformat.json`); the socket keeps both records, API v3 refuses app B with 400; #8874 does not change it |
| **BF-217** | **A pump status with `reservoir_level_override` and no reservoir value, from a pump other than an Omnipod, makes the pump plugin throw**, so while that status is the newest the pump pill and every pump alarm (stale clock and battery included) are missing | `lib/plugins/pump.js` `prepareData` on `dev` `991b0654` | **safety** (missed pump alarms while it lasts): Loop sends the override with Medtronic states such as "Signal Loss"; one corpus export holds 73 such records | yes | **Merged to `dev` 2026-10-30 16:24Z as `305a6533` (PR #8880, head `0e5c25be`), not released.** Fixed in the BF-213 commit `0e5c25be`. Reproduced by that branch's test (`TypeError: Cannot set properties of null (setting 'display')` on `dev`) |
| **BF-218** | **A test flake: `api.entries.repost-with-id` counts a background entries read**, the data loader's reload after `data-received`, inside its counting window, so "the read asks only for the matched entries" sees 2 finds instead of 1 | `tests/api.entries.repost-with-id.test.js` on #8874 `7463e76d` | **low** (test hygiene): CI red at random | yes | **fixed on #8874 as `83f3d54a`** (test-only; the counter skips the loader's `list` reads), push pending. Measured 2026-10-30 by session -4f: traced over three full runs, and a forced list read reproduces CI's "expected 2 to be 1" |
| **BF-219** | **A v1 treatments batch containing a preBolus answers with more items than were sent**, because the derived carb record is in the reply. Loop (which requires the reply count to equal the sent count) re-sends the batch forever; nightscout-connect's bookmark moves past a record not yet sent, so that record is lost | the v1 treatments POST reply on `dev` (read at `545f941e`) | **safety** (dosing-relevant: lost or endlessly re-sent treatments, for preBolus users) | yes | **Merged to `dev` 2026-10-31 16:30Z as `2f50d944` (PR #8883, head `789d5d9d`), not released.** Fix (`6750d851`, ported onto the write step in `8ae46b72`; head `789d5d9d`, pushed 2026-10-31); decided 2026-10-30 (ID-BATCH (iv): omit the derived record from the reply). Measured 2026-10-30 by the ID-BATCH reply lab (`tools/lab/id-batch-replies`, synthetic data; nightscout-connect run for real, Loop's handling reproduced from `NightscoutClient.swift:488-491`) |
| **BF-220** | **A duplicate `_id` inside a v1 batch answers 5xx after the items before it are stored**, so every surveyed uploader re-sends the whole batch (Loop forever, others until their window closes) and the valid items after it are never stored | the v1 batch write on `dev` (read at `545f941e`) | **safety** (dosing-relevant: valid items in the batch never stored) | yes | **Merged to `dev` 2026-10-31 16:30Z as `2f50d944` (PR #8883, head `789d5d9d`), not released.** Fix (`1265f5d1` and `c3a939f7`, ported in `8ae46b72`; head `789d5d9d`, pushed 2026-10-31); decided 2026-10-30 (ID-BATCH (v): 409 in the duplicate's slot, the rest stored; 200 with slots when every entry is refused). Measured 2026-10-30 by the ID-BATCH reply lab (synthetic data; client handling reproduced from code with file:line) |
| **BF-221** | **A v1 treatment PUT (an edit) can reach open pages and followers up to about a minute late**, because `save()` emits `data-received` synchronously after starting the write instead of after it finishes; the reload can read before the replace lands, find no change, and the edit shows only at the next heartbeat reload. The treatments counterpart of BF-195 (profile) | `lib/server/treatments.js` `save()` (`:462` on `dev` `305a6533`; `:315` on #8874 `7463e76d`, carried unchanged) | **low** (display latency up to about 60 s; the stored record is correct): every v1 treatment edit, including Loop's carb and dose edits | yes | **Merged to `dev` 2026-10-31 16:30Z as `2f50d944` (PR #8883, head `789d5d9d`), not released.** Fix (`972da1cf`, ported in `8ae46b72`: the emit moves after the write, as BF-195 did; head `789d5d9d`, pushed 2026-10-31). Reproduced 2026-10-30 by session -7d in the maintainer's journey-lab session with a socket client timing a Loop-shaped PUT to the `dataUpdate` carrying the new value: `dev` `305a6533` 1–57 s (14 reps), #8874 `7463e76d` 1–57 s (13 reps), `dev` with the emit moved after the write 12–27 ms (8/8). Not introduced by #8874 |
| **BF-222** | **API v3 autoPrune can leave pruned records in the server's cache.** `deleteManyOr` pre-reads the ids to announce with `findMany` without `logicalOperator: 'or'`, so it ANDs the three age conditions (`srvCreated`, `created_at`, `date`) that the delete ORs; a record past the cutoff on one condition only is deleted without being named, `deleteInCache([])` announces nothing, and the cache keeps it until its own window drops it | `lib/api3/storage/mongoCachedCollection/index.js` `deleteManyOr` on `dev` `368e6c23` and `v15.0.9`; since #6688 (`6b28a148`, 2021) | **low** (display): only where `API3_AUTOPRUNE_<collection>` days are shorter than the cache's retention for that collection (treatments 60 h, entries 2 days, device status 1–2 days) | yes | **Merged to `dev` 2026-10-31 16:30Z as `2f50d944` (PR #8883, head `789d5d9d`), not released.** Fix (`9d8dbc76` by session -7d on `dev` `368e6c23`, cherry-picked as `789d5d9d`, pushed 2026-10-31): the pre-read passes `logicalOperator: 'or'`; a new test in `tests/api3.autoprune.test.js` is red without it (nothing announced) and green with it; `npm test` 5216/0/3 on MongoDB 8.0.29. Measured 2026-10-30 by session -7d's cache lab round 3 (`lab/cache-catchup-r3` `114649df8`): the #8874 arm never became consistent after a prune, 10/10 reps at both sizes; the release-2 unified write names every pruned id. The fix is the one-line change above |
| **BF-223** | **A browser that saved an API secret the site no longer accepts cannot open a valid `?token=` link.** `client.init` sends a saved `apisecrethash` and uses the link's token only when no hash is saved; the server answers 401 to the wrong secret (even where anonymous reads are allowed), and the sign-in dialog opens with no reason, so the token is never tried. The clock views send `secret=` before `token=` the same way | `lib/client/index.js` `client.init`; `views/clockviews/clock.html` startup script and `lib/client/clock-client.js` `client.query`, on `dev` `368e6c23` and `v15.0.9` (same order there, as query parameters) | **low** (availability, sign-in): a follower or caregiver opening a valid token link on a browser that once saved a different secret is shown the sign-in dialog, or on a clock "Not authorized"; no data is exposed or lost | yes | **Merged to `dev` 2026-10-31 19:57Z as `604de1cb` (PR #8885, head `f59d7872`), not released.** Was `bf/16.0.0-small-backfixes` `ecbc9c06` (main page `9be6a2bc`, `dev` `37b2280f` merged, clock views `ecbc9c06`): a secret the site refuses is removed and the page retries with the link's token, or none, and the dialog says the saved secret was removed; a secret the site accepts still wins over a token (the existing "stored secret with a shared link" contract). Red on `dev` in `tests/browser/status-bootstrap.test.js` (3 of 5 new tests), green with the fix; `test:browser` 684/0. Clock views: 5 of 7 new tests in `tests/clock-token-link.test.js` red on `dev`, green with the fix; the clock bundle grows 43 gzip bytes, so its budget allowance moves to 63,043 (maintainer to accept). Found 2026-10-30 in the maintainer's journey-lab session with session -7d (reproduced headlessly on `dev` `305a6533`); filed 2026-10-31 by session -d1. Queue `BFQ-223`, `UI-STALE-SECRET-HASH` |
| **BF-224** | **An API v1 filter with a plain value under the date field and no operator (`find[created_at]=<ISO time>`) answers 500 and does nothing, on GET and DELETE.** `enforceDateFilter` assumes an operator object, iterates the string's characters as keys and, in strict mode, throws assigning to `string[0]` (`TypeError: Cannot assign to read only property '0' of string`). The request never reaches the database. On DELETE the error goes to Express's default handler (`sendQueryValidationError` does not catch a `TypeError`), so outside production the page carries the stack and server paths. `find[created_at][$eq]=` works | `lib/server/query.js:121-131` `enforceDateFilter` (throw at `:129`), called from `query.js:302` on `dev` `37b2280f`; treatments (`dateField: 'created_at'`, no walker), devicestatus (GET and DELETE), activity (`created_at`) and profile (`startDate`), all measured on `dev`; entries not affected (its walker makes `date` a number) | **low** (a valid-looking query fails with a server error; no data change) | yes | **Merged to `dev` 2026-10-31 19:57Z as `604de1cb` (PR #8885, head `f59d7872`), not released.** (fix `f59d7872`; a plain value means `$eq`, maintainer 2026-10-31; 16 tests red on `dev`, green with it). Reproduced 2026-10-31 by an agent of session -d1 over HTTP (supertest, MongoDB 7.0.43, Node 22.23.4) on `dev` `37b2280f`, `v15.0.9` `c6a0d8ed` and #8879's `f5bd2642`: three plain-value forms (with milliseconds, without, `+00:00`) answer 500 on GET and DELETE with nothing deleted; `[$eq]` and `[$gte]` controls answer 200. 15.0.8 throws on the same input with a different message (unit level). The per-key loop dates from `b04476e1` (2019, #4658). Not BF-108 (a list value under an operator; its fix changed only this case's message) and not BF-71 (the default window). First seen in session -81's write-step release 2 probe. Queue `BFQ-224` |
| **BF-226** | **An API v3 autoPrune that removes more than one record empties that type's server cache and emits no `data-received`, so the cache stays empty until the next write or heartbeat.** `deleteInCache` names a record only when exactly one goes; with two or more it sends an unnamed `data-update` remove, which `cache.js` turns into `invalidate()` of the whole type (all three types on v15.0.9); autoPrune runs in the background and its completion emits nothing, while the triggering write's own `data-received` fires before the prune finishes | `lib/api3/generic/collection.js:158-159` (background `deleteManyOr`, no emit), `lib/api3/storage/mongoCachedCollection/index.js:206-221` (`deleteInCache`), `lib/server/cache.js:137-138` on `dev` `604de1cb`; since #6688 (2021) | **low** (performance, display catch-up): until the next reload (up to about 60 s, the heartbeat, read) the displayed data keeps its pre-prune state and cached v1 reads fall back to MongoDB with correct results; the next reload does a full 2.5-day load. Only where `API3_AUTOPRUNE_<collection>` is set, at most hourly | yes | **Merged to `dev` 2026-11-01 02:28Z as `51d38f9f` (PR #8886, head `4b8adfec`), not released.** Confirmed fixed 2026-11-01 by session -81 on the merged head (prune-allold: base 8–9 of 10 reps never consistent, release 2 10 of 10 consistent at both sizes, break arm flagged 10 of 10). Fixed by write-step release 2, which takes autoPrune through the write step with ids named (Q-U). Reproduced 2026-10-31 by an agent of session -d1 with the cache catch-up lab (MongoDB 8.0.29, Node 22.23.4, 10 reps per size; scenario `prune-allold`, prune targets stored long ago as on a site in steady state): MISSING on `dev` `604de1cb`, `368e6c23` and `v15.0.9` `c6a0d8ed` (7–10 of 10 at each size). #8883 (BF-222's fix) widened the reach to recently stored records (the lab's `prune` scenario went from ghost to missing) but did not create the flush. Break-it: emitting `data-received` when autoPrune completes made 40 of 40 reps consistent (not a fix to commit). First seen in session -81's release 2 lab. Same family as BF-214. Queue `BFQ-226` |
| **BF-227** | **A late, duplicate or expired Pushover callback answers 500 when its receipt is no longer held**, causing provider retries for an already handled no-op | `lib/api/notifications-api.js:13-17`; false return from `lib/server/pushnotify.js` `pushoverAck`; present by source inspection on `v15.0.9` | **low** (callback retry noise); known alarm acknowledgment remains once-only | yes | **Merged to dev 2026-11-01 17:45:01Z as `bb85d10f` (#8895), not released.** Unknown-receipt and known-then-duplicate regressions pass; integrated CI passes on `61eb3733`. Queue `BFQ-227` |
| **BF-241** | **A device-status upload over 1 MB is refused, while entries and treatments accept 50 MB.** Device status used the shared 1 MB JSON parser; entries and treatments set 50 MB each on their own. Loop sizes each device-status batch to about 1 MB (50 records, "target ~1M or less", `NightscoutService.swift:274`), so a batch of large records crosses the limit and gets 413. Read-derived: Loop retries from the same anchor, so the same batch would be refused again and later statuses would wait behind it | `lib/api/devicestatus/index.js:46`, `lib/middleware/index.js:23-24` (`dev` `79144cbd0`; the same on `v15.0.9`) | **medium** — Loop status (IOB, COB, predictions, enacted temp basals) can stop appearing in Nightscout for followers, with no error shown to them | **merged 2026-12-16** in [#8943](https://github.com/nightscout/cgm-remote-monitor/pull/8943) (`f3a36584d`), AndyLow91's port of `1820bae16` (`d957cffff`): entries, treatments and device status share one operator setting, `UPLOAD_BODY_LIMIT` (default 50mb; an unreadable value warns and keeps 50mb; a multitenant tenant env falls back to the process environment). **Reproduced**: on `dev` a 2 MB device-status batch answers 413 and a 256kb setting is not enforced; on the branch 11/11 pass; affected suites 342 passing / 1 pending / 0 failing (MongoDB 8.0, Node 22.23.4). Not released. Queue `BFQ-241` |
| **BF-242** | **Activity and food uploads are capped at 100 KB, below their configured limits.** The notifications router registers `express.json()` and `express.urlencoded()` on the shared v1 app with body-parser's 100 KB default. Every router mounted after it (activity, food, alexa, googlehome) passes through that parser first, so activity's own 50 MB limit and food's 1 MB never apply | `lib/api/notifications-api.js:10-11`, mount order `lib/api/index.js:158` (`dev` `79144cbd0`; the same on `v15.0.9`) | **low** — an activity or food upload over 100 KB is refused with 413 | **merged 2026-12-16** in [#8943](https://github.com/nightscout/cgm-remote-monitor/pull/8943) (`f3a36584d`) (`d957cffff`): the two parsers sit on `POST /notifications/pushovercallback` only. Not released. **Reproduced** on `dev` before it: 160 KB refused on activity and food; scoping the two parsers to the Pushover callback route clears it (ablation measured on a local tree, not committed). Queue `BFQ-242` |
| **BF-243** | **With `SECURE_CSP=true`, every API upload over 100 KB is refused.** The CSP report parser is registered app-wide in `front()` with body-parser's 100 KB default, ahead of `/api`, so it parses and refuses large JSON bodies before any route's own limit applies | `lib/server/app.js:160` (`dev` `79144cbd0`; the same at `v15.0.9` `:149`) | **medium** — on instances that turn on `SECURE_CSP`, CGM backfills, treatment batches and Loop device-status batches over 100 KB fail with 413 | **merged 2026-12-16** in [#8943](https://github.com/nightscout/cgm-remote-monitor/pull/8943) (`f3a36584d`) (`d957cffff`): the CSP report parser sits on `POST /report-violation` only. Not released. **Reproduced** on `dev` before it for v1 entries, treatments, device status, profile, food and activity at 512 KB; API v3 is mounted after `front()` too (read-derived). Scoping the parser to `/report-violation` clears it (ablation measured on a local tree, not committed). Queue `BFQ-243` |
| **BF-244** | **API v3 answers 500 for every request-body parser error.** Its parser error handler replies 500 Internal Server Error whatever the parser reported, so an oversized body (413) or malformed JSON (400) reads as a server fault and invites retries | `lib/api3/index.js:39-49` (`dev` `79144cbd0`) | **low** — a client cannot tell a too-large or malformed upload from a server failure | **merged 2026-12-16** in [#8944](https://github.com/nightscout/cgm-remote-monitor/pull/8944) (`e4debc4c8`, head `c565501dd`): API v3 answers 400 for malformed JSON and 413 for an oversized body instead of 500 (read from the PR). Not released: 15.0.9 is the shipping release. Queue `BFQ-244` |
| **BF-245** | **Profile and food uploads over 1 MB are refused; Loop sizes its settings batches to about 1 MB.** Both use the shared 1 MB JSON parser. Loop sends up to 400 settings records per request to `/api/v1/profile` ("target ~1M or less", `NightscoutService.swift:359`) | `lib/api/profile/index.js:25`, `lib/api/food/index.js:18` (`dev` `79144cbd0`) | **low** — Loop settings history can stop reaching Nightscout; read-derived for real batches | **merged 2026-12-16** through [#8962](https://github.com/nightscout/cgm-remote-monitor/pull/8962) into #8943, then [#8943](https://github.com/nightscout/cgm-remote-monitor/pull/8943) (`f3a36584d`): profile and food JSON uploads take `UPLOAD_BODY_LIMIT` (`9effc38f9`, test `e2abf4019`); full suite on `e2abf4019` 6454 passing / 3 pending / 0 failing (MongoDB 8.0.34, Node 24.24.0). Not released. **Reproduced** on `dev` before it: a 2 MB body answers 413 on both. Candidate for the BF-241 setting. Queue `BFQ-245` |
| **BF-246** | **The data loader's merge of old and new records is quadratic in the records it holds.** `mergeProcessSort` sets `merged = filtered` and then, for every old record, walks `filtered` looking for its `_id`; each old record it keeps is pushed onto that same list, so every later old record walks it too. The merge was meant to keep an old record unless a new record (or an old one already kept) has its id, which a set of ids does in one pass. Every load runs it seven times on treatments (six latest-single loads and the profile switch, each merging one record into the whole treatment window) and once on device statuses (the retained list into the previous one) | `lib/data/dataloader.js:37-67` (`dev` `79144cbd0`; the same loop at `:27-57` on `v15.0.9` `c6a0d8ed`); introduced by `b6201647` (2020-09-15), in every tag from 14.0.2 to v15.0.9 (`git tag --contains`, 33 tags) | **low** — CPU only, no wrong answer: the server's main thread is busy for every data load, longer the more treatments and statuses a site holds. Measured (micro-benchmark of one load's merges, synthetic records, Node 22.23.4, medians of 3x30): 500 treatments and 288 statuses 7.5-8.0 ms on `dev` against 0.43 ms fixed; 1,000 and 576: 29-31 ms against 0.88-0.96 ms; 2,000 and 1,152: 118-123 ms against 1.8-1.9 ms. The share of a whole single-tenant load is read-derived, not measured. On the multitenant evaluator (#8898 round) it was 14-20% of busy time in the w3 profile, and the fix cut acquisition time by 28-32% locally (reproduced, INC-E2 lane) | yes | **merged 2026-12-16** in [#8940](https://github.com/nightscout/cgm-remote-monitor/pull/8940) (head `46c479323`), merged through batch [#8969](https://github.com/nightscout/cgm-remote-monitor/pull/8969) (`168837929`). Not released: 15.0.9 is the shipping release. The fix is the set of seen ids where every id is a string; any other id keeps the loop. **Reproduced** before merge: `tests/dataloader.test.js` compares it with the loop kept verbatim over 4,000 seeded cases and bounds the reads of an old `_id` (3,996,002 reads for one record merged into 2,000 on `dev`, 4,000 with the fix); each red control was red. Queue `BFQ-246` |
| **BF-247** | **Parallel treatment reads can return different working sets for the same data and instant.** The recent window and the latest Profile Switch lookup prepare overlapping rows differently. Completion order selects the copy used by the loader. | `lib/data/dataloader.js`, reproduced on `v15.0.9` `c6a0d8ed`, `official/dev` `79144cbd0` and the multitenant candidate `d0aa44d2e` | **low** — the derived end timestamp differed in the treatment and profile-treatment lists. Plugin properties and alarms matched in the synthetic evaluator control. | **merged 2026-12-16** in [#8945](https://github.com/nightscout/cgm-remote-monitor/pull/8945) (head `a95737475`), merged through batch [#8969](https://github.com/nightscout/cgm-remote-monitor/pull/8969) (`168837929`). Not released: 15.0.9 is the shipping release. The reads stay parallel; targeted results take precedence over the recent window, and a load invalidated by a delete is retried up to three times. After the third, the window comes from the cache and the last attempt's Profile Switch and device changes are kept (`a95737475`; **reproduced**: its test fails on the previous fallback, which cleared the switch). Queue `BFQ-247` |
| **BF-248** | **API v3 history continuation can skip records that share the page boundary's modification time.** The path form of the history read selects `srvModified` strictly greater than the requested stamp, sorted by `srvModified` with a page limit. When a limit splits several records with the same `srvModified`, a client that continues from the last returned stamp never receives the rest of that group. The header form uses greater-or-equal on a stamp floored to the second. | `lib/api3/generic/history/operation.js:69-104` (`official/dev` `79144cbd0`) | **medium**, read-derived — a syncing client can silently miss a treatment or other record, most likely after a batch upload whose records share one server stamp; AndroidAPS's incremental treatment loader advances its saved stamp after each limited response (`LoadTreatmentsRunner.kt`, read-derived) | **merged 2026-12-16** in [#8951](https://github.com/nightscout/cgm-remote-monitor/pull/8951) (head `e45106306`), merged through batch [#8969](https://github.com/nightscout/cgm-remote-monitor/pull/8969) (`168837929`). Not released: 15.0.9 is the shipping release. The millisecond history route reads one row past the limit and defers a tied group split by the page boundary; a group larger than the limit is returned as before with `Nightscout-History-Incomplete: true`. **Closed for legitimate traffic (maintainer, 2026-12-16):** a tied group larger than the page (500 treatments for AAPSClient) means 500 or more records stamped in one millisecond. Every server write path has stamped each record uniquely since 15.0.9 (`lib/server/srv-dates.js` `next()`; v15.0.9 `lib/api3/generic/create/insert.js:27`), and AAPS reads only the last 100 days (`NSClientV3Plugin.kt:228`, read-derived), so such a group comes only from invalid data (an import or a direct database writer that stamps a batch once), not from Nightscout traffic. No machinery is built for it: no soft page limit, composite cursor or database sequence. Such a group is still returned in part and flagged; [#8978](https://github.com/nightscout/cgm-remote-monitor/pull/8978) (`0f0375f33`) raises an admin notice for an incomplete treatment page of 500 or more and adds `scripts/treatment-history.js`, an offline repair that reissues the affected records' `srvModified` (read from the PR); the notice is also the field signal. Prevalence: **no client or field occurrence is known**; every reproduction seeded tied rows (lanes U5, U8, synthetic data, on `v15.0.9` and `official/dev` before the fix). The `BFQ-248` gate measures groups that fit a page with the boundary inside a group: **reproduced** fixed on `official/dev` `285e944a8` (6/6 at page sizes 3, 4, 5), failing on `v15.0.9` (4/6 and 5/6). Queue `BFQ-248` |
| **BF-250** | **Socket updates and removes do not honour a record's read-only flag.** API v3 refuses to change or delete a stored record marked `isReadOnly` (or `readOnly`/`readonly`); the socket `dbUpdate`, `dbUpdateUnset` and `dbRemove` handlers never read the flag, so a caller with write permission can change or remove a locked record over the socket. The advisory's other half, socket edits of soft-deleted (`isValid: false`) records, is already decided on `dev` as ID-Q3 (`WRITE_DELETED_EDIT`) and is a 15.0.x-only exposure. Advisory GHSA-qc7h (draft, private). | `lib/server/websocket.js:470-560`, `:922` (no read-only check); `lib/api3/generic/update/validate.js:74`, `lib/api3/generic/delete/operation.js:45` (the API v3 check) (`official/dev` `79144cbd0`) | **medium**, read-derived — requires write permission; a client that locks a record expects it to stay unchanged | **merged 2026-12-16** in [#8954](https://github.com/nightscout/cgm-remote-monitor/pull/8954) (`6e01cc50c`) as `59818f32e`. Not released: 15.0.9 is the shipping release. Fix as written: **Reproduced** on dev code: the new socket read-only test file goes 7 passing / 9 failing with the guards removed and 16 passing with them (MongoDB 8.0.34). The refusal lives in the write step beside ID-Q3 and answers 422 in the same slot shape; API v3 and the socket share one predicate. Check-then-write, as ID-Q3 and API v3 are. API v1 REST does not check the flag either (read-derived; maintainer question). 15.0.9 per the advisory's range, not measured. Queue `ADV-SOCKET-READONLY`. |
| **BF-251** | **The websocket status sends settings unfiltered.** The REST status passes `settings` and the extended client settings through `filteredSettings`, which removes the keys listed as secure; the socket's own copy of the status builder sends both fields as stored, on `authorize` with `status` and on each profile-switch rebroadcast, so a reader receives secret settings the REST status withholds. Advisories GHSA-9f89 (primary) and GHSA-2cmq (duplicate), private. | `lib/server/websocket.js:65-87` vs `lib/api/status.js:24-25` (`official/dev` `79144cbd0`) | **high**, read-derived for 15.0.9 — reachable by any socket reader, which is anonymous on the default `readable` configuration; under `denied` any read credential | **merged 2026-12-16** in [#8954](https://github.com/nightscout/cgm-remote-monitor/pull/8954) (`6e01cc50c`) as `b2ade2843`. Not released: 15.0.9 is the shipping release. Fix as written: one helper builds the filtered pair for both channels. **Reproduced** on dev code: the new test fails 0/2 with a pass-through helper, passes 2/2 with the fix (MongoDB 8.0.34). Queue `ADV-STATUS-SECRETS`. |
| **BF-252** | **A socket keeps the permission it had at connect.** The main socket resolves its permission once at `authorize`, and the storage and alarm sockets once at `subscribe`; writes, retro reads, alarm acknowledgements and data delivery continue on that permission after the subject's roles are revoked or its token expires, until the client reconnects. Each `subscribe` also adds an alarm `ack` listener bound to the permission of that subscribe, never removed. Advisories GHSA-5hph and GHSA-2v64, private. | `lib/server/websocket.js:995`, `lib/api3/storageSocket.js:61,100`, `lib/api3/alarmSocket.js:164-175,232-251` (`official/dev` `79144cbd0`) | **medium**, read-derived for 15.0.9 — needs a credential that was valid and is later revoked or expires | **merged 2026-12-16** in [#8954](https://github.com/nightscout/cgm-remote-monitor/pull/8954) (`6e01cc50c`) as `a1257c753`. Not released: 15.0.9 is the shipping release. Fix as written, ruling 2026-12-05: inbound commands re-resolve the stored credential at each event; one `ack` listener per socket; delivery sockets close their transport at `exp` and on a 30 s recheck (C2(11) behaviour for single site). **Reproduced** on dev code: six red controls each fail; 1478 passing / 0 failing across 86 affected files (MongoDB 8.0.34). Queue `ADV-SOCKET-AUTHORITY`. |
| **BF-253** | **`/api/v2/ddata` returns every collection to a caller who can read only entries and treatments.** The route checks those two permissions and returns the whole data bundle, including profiles, device status, food and activity, which have their own read permissions on API v1. Advisory GHSA-pr23, private. | `lib/data/endpoints.js:75-76` (`official/dev` `79144cbd0`) | **low**, read-derived — needs a token scoped below full read; anonymous on `readable` already reads everything | **merged 2026-12-16** in [#8954](https://github.com/nightscout/cgm-remote-monitor/pull/8954) (`6e01cc50c`) as `8be934c25`. Not released: 15.0.9 is the shipping release. Fix as written: collections the caller cannot read come back empty, same keys. **Reproduced** on dev code: 2 failing with the step removed, 10 passing with it. No caller found in dev or the client repos. Queue `ADV-DDATA-SCOPE`. |
| **BF-254** | **Pushover emergency receipts are written to the server log.** An emergency receipt is what the Pushover acknowledgement callback accepts, and the store, acknowledge, cancel and unknown-acknowledge paths and the send log print it (the send log also printed the recipient key). Advisory GHSA-qf7p, private; GHSA-rgxg (settings import logged) is already fixed on dev by `8458f39e1`, unreleased. | `lib/server/pushnotify.js:83,88,102,104,131`, `lib/plugins/pushover.js:70` (`official/dev` `79144cbd0`) | **low**, read-derived — needs access to the server log | **merged 2026-12-16** in [#8954](https://github.com/nightscout/cgm-remote-monitor/pull/8954) (`6e01cc50c`) as `5ce94666b`. Not released: 15.0.9 is the shipping release. Fix as written: logs carry a one-way fingerprint of the receipt and no recipient key. **Reproduced** on dev code: 0/2 with `lib/` at base, 2/2 with the fix. Queue `ADV-PUSHOVER-LOGS`. |
| **BF-255** | **Activity DELETE reports success when storage fails.** The v1 handler ignores the remove callback's error and answers 200 `{}`, so a client is told a delete it cannot see failed succeeded and does not retry. The multitenant path answers 500. Found by X-2 STORAGE-SEAM (maintainer ruling 2026-12-07: both modes answer the failure). | `lib/api/activity/index.js:136-138` (`official/dev` `79144cbd0`) | **low**, read-derived — needs a storage failure during a delete; activity is rarely written | **merged 2026-12-16** in [#8942](https://github.com/nightscout/cgm-remote-monitor/pull/8942) (head `15975d9dd`), merged through batch [#8969](https://github.com/nightscout/cgm-remote-monitor/pull/8969) (`168837929`). Not released: 15.0.9 is the shipping release. Activity, food and profile deletes and the food and profile lists answer a generic 500 when storage fails, and the cause is logged on the server (`15975d9dd`; **reproduced**: `tests/api.read-storage-failure.test.js`, 8 log checks red with the logging removed). |
| **BF-256** | **A treatment write that failed is announced as stored.** After an upsert error the single-record path still emits `data-update` with the unsaved treatment, and when only the pre-bolus record fails it announces both; the batch path's `done` emits `data-received` on error too. Open displays show a treatment that was never stored until they reload. The multitenant path announces only what was stored. Found by X-2 STORAGE-SEAM (maintainer ruling 2026-12-07: announce only what was stored, reply the error, both modes). | `lib/server/treatments.js:92-94,207-253` (`official/dev` `79144cbd0`); profile and food writes follow the same pattern on the pile | **medium**, read-derived — a caregiver may act on a displayed treatment that was not saved | **merged 2026-12-16** in [#8941](https://github.com/nightscout/cgm-remote-monitor/pull/8941) (head `1032b4a64`), merged through batch [#8969](https://github.com/nightscout/cgm-remote-monitor/pull/8969) (`168837929`). Not released: 15.0.9 is the shipping release. Only stored treatment writes are announced; a failed ordered bulk write reloads the committed prefix. Not covered, read-derived: rows an earlier slice committed before an identifier-race retry are not announced until the next load. |
| **BF-257** | **A device-status write failure loses its error.** The insert path throws `err.message` (text) instead of the error, so the route cannot tell a refusal from a storage failure and answers every case the same way. The multitenant path keeps the error. Found by X-2 STORAGE-SEAM (maintainer ruling 2026-12-07: keep the error, the route classifies it). | `lib/server/devicestatus.js:96-99` (`official/dev` `79144cbd0`) | **low**, read-derived — affects the status and body of a failed upload, not stored data | **merged 2026-12-16** in [#8942](https://github.com/nightscout/cgm-remote-monitor/pull/8942) (head `15975d9dd`), merged through batch [#8969](https://github.com/nightscout/cgm-remote-monitor/pull/8969) (`168837929`). Not released: 15.0.9 is the shipping release. The device-status insert keeps the original error; the route answers a generic 500 and logs the cause (**reproduced** with the BF-255 test). |
| **BF-258** | **A secret or token that is not text makes the credential checks throw.** Query and body parsers and socket messages can carry a number, an object or an array where a secret or token is expected; the value reached string methods in the credential checks, so HTTP answered 500 and the socket paths raised an exception outside any handler. An array of strings was tried element by element. Reported to the project privately 2026-12-06; the subject-lookup guard was first written on the multitenant branch (`0fc5abf99`). | `lib/authorization/index.js`, `storage.js`, `delaylist.js`, `lib/server/enclave.js` (`official/dev` `b629f29da`) | **high** (private report's grading); mechanism only until a release ships | **merged 2026-12-16** in [#8954](https://github.com/nightscout/cgm-remote-monitor/pull/8954) (`6e01cc50c`) as `b5861d6c2`: only a string is a secret or token; anything else is a failed sign-in (HTTP 401 with the failed-login delay; socket authorize closed; subscribe refused). Behaviour change: a repeated `token` query parameter or a token array is refused. **Reproduced**: with no `lib/` change the new test file stops early (1 passing, 3 failing); each guard removed alone fails its case. Not released: 15.0.9 is the shipping release. |
| **BF-259** | **`authorization.resolve` without a client address calls an absent callback.** That branch called `callback(...)` unconditionally, so a caller awaiting `resolve` without a callback got a TypeError. The HTTP permission check always has an address; only direct callers reach it. Reported to the project privately 2026-12-10. | `lib/authorization/index.js` (`official/dev` `b629f29da`) | **low** — no HTTP route reaches it | **merged 2026-12-16** in [#8954](https://github.com/nightscout/cgm-remote-monitor/pull/8954) (`6e01cc50c`) as `23f9183c0`: answers as the other branches do. **Reproduced**: the no-address branch as on `dev` fails 2 of 2 new cases. Not released. |
| **BF-260** | **A reserved object name in request input could reach a property assignment on a v1 read route.** A filter merge used a request-supplied field name as a property key, so one request could change behaviour shared by every object in the process until it restarted; afterwards API v3 reads failed. No credential was needed under the default `readable` role. Found by CodeQL alert #190 (the same code was flagged and dismissed in 2022 as alerts #55 and #56). | `lib/api/entries/index.js` (`official/dev` `f3a36584d`); the same code on `v15.0.9` | **high**, reproduced in a private lab on `dev` `f3a36584d` and `v15.0.9` `c6a0d8ed`; mechanism only until a release ships | **merged 2026-12-16** in [#8968](https://github.com/nightscout/cgm-remote-monitor/pull/8968) (`277835e75`) as `4bb9d8be7`: reserved object names are dropped from parsed bodies and queries and refused (400) as path segments, for every route; the same commit answers 400, not 500, for other wrongly shaped input (v1 sort, `$`-named record fields, non-string dedup fields, array PUT bodies, unknown `/echo` storage, authorization updates without a usable `_id`, `$`-named v3 filter fields). **Reproduced**: a probe over 70 documented operations (1724 requests, HTTP and socket) found this case on `f3a36584d` and none on `4bb9d8be7`; the new integration tests fail 8 of 8 on `f3a36584d`. [#8965](https://github.com/nightscout/cgm-remote-monitor/pull/8965) (merged 2026-12-16, `549c7e359`) rewrites the merge itself to read only the filter's own keys; CodeQL's analysis of `549c7e359` marked alert #190 fixed. Not released. |
| **BF-261** | **The Docker image's browser bundle ignores the supported-browser list.** The image's builder stage never copies `.browserslistrc` and `.dockerignore` excludes it, so webpack and Babel compile for browserslist's defaults instead of the repository's list (which names iOS Safari 9.3, 10.3, 13.7 and 14.8). **Reproduced:** rebuilding `v15.0.9` `c6a0d8ed` gives the published `nightscout/cgm-remote-monitor:15.0.9` `bundle.app.js` byte for byte (sha256 `8c9625a8…`); it needs ES2020 (`??`) to parse, and with the list it parses as ES2015. On `official/dev` `85ae1bf4d` the image's `bundle.app.js` and `bundle.clock.js` need ES2022 (class fields) and admin, profile and reports ES2020; with the fix every bundle parses as ES2015. **Read-derived:** listed older iPhones and iPads (iOS before 13.4 on 15.0.9; iOS 13 on dev) cannot parse the main page script of a site run from the Docker image, so the page does not display; no device was run. Installs that build outside Docker read the list and are not affected. | `Dockerfile` builder `COPY`, `.dockerignore` | **medium** — the display page fails on supported older devices for Docker-image sites | yes | **merged** to dev as `11ae569fe` (PR #9008, 2026-12-18; fix commit `507f513fa`), not released; the multitenant stack's stock image has the same omission (lane STOCK-SERVING-CORE) |
| **BF-277** | **nightscout-connect's Dexcom Share source never stops signing in with a refused password.** Dexcom answers a wrong password with HTTP 500 and a body code, the status it also uses for an outage; the source does not read the code, so it retries three sign-ins per cycle with the cycle backoff capped at 30 minutes, indefinitely: about 130 sign-ins a day per site, which can lock the Dexcom account, and sites behind one outgoing address add up. The retired share2nightscout-bridge stopped after three failures. On 15.0.9 this applies to `CONNECT_SOURCE=dexcomshare` sites and to bridge sites the `BRIDGE_*` compatibility moves to Connect. | nightscout-connect `lib/sources/dexcomshare.js:266-272`, `lib/builder.js:94` (`0.1.0`) | **medium** — account lock-out risk; reproduced against a fake Dexcom by the hosting operations session on `v15.0.9` (6 sign-ins in about 29 minutes, still retrying; fixed build stopped after 3); the cap and the missing stop read on `0.1.0` | yes | **merged 2026-12-20**: Nightscout `dev` pins nightscout-connect `0.1.1` exactly via [#9025](https://github.com/nightscout/cgm-remote-monitor/pull/9025) (merge `647768306`). Connector: released in nightscout-connect `0.1.1` (npm, 2026-12-20, from `88787c3`, [nightscout-connect#86](https://github.com/nightscout/nightscout-connect/pull/86), commit `ee93bab`): stops after `CONNECT_SHARE_MAX_REFUSED_LOGINS` refusals (default 3) or at once when Dexcom reports the account locked; outages keep the capped backoff. Present on 15.0.9 (connector `0.1.0`) |
| **BF-278** | **nightscout-connect's Nightscout source sends the source site's secret hash to another host on a redirect.** The source authenticates with a custom `API-SECRET` header; redirects drop `Authorization` and cookies when the host changes but not custom headers, so a redirect from the configured source site to another host carries the hash, which grants the source site's full access. Only `CONNECT_SOURCE=nightscout` with `CONNECT_SOURCE_API_SECRET` is affected. | nightscout-connect `lib/sources/nightscout.js:40` (`0.1.0`) | **medium**, credential exposure; reproduced in a synthetic two-server lab against the connector at `ee93bab` (axios 1.18.1); mechanism only until 16.0.0 ships | yes | **merged 2026-12-20**: Nightscout `dev` pins nightscout-connect `0.1.1` exactly via [#9025](https://github.com/nightscout/cgm-remote-monitor/pull/9025) (merge `647768306`). Connector: released in nightscout-connect `0.1.1` (npm, 2026-12-20, from `88787c3`, [nightscout-connect#86](https://github.com/nightscout/nightscout-connect/pull/86), commit `c4413c9`): `API-SECRET` is a sensitive header, dropped on a cross-origin redirect and kept within the same origin. Advisory drafted, not published. Present on 15.0.9 (connector `0.1.0`) |
| **BF-279** | **nightscout-connect's Dexcom Share and Nightscout sources set no request timeout.** A connection that is accepted but never answered holds the feed indefinitely, with nothing in the log; the Glooko and LibreLinkUp sources already time out at 30 s. | nightscout-connect `lib/sources/dexcomshare.js`, `lib/sources/nightscout.js:40` (`0.1.0`) | **medium** — a silent stalled feed; read-derived on `0.1.0`; the fix's tests include a stalled-request test | yes | **merged 2026-12-20**: Nightscout `dev` pins nightscout-connect `0.1.1` exactly via [#9025](https://github.com/nightscout/cgm-remote-monitor/pull/9025) (merge `647768306`). Connector: released in nightscout-connect `0.1.1` (npm, 2026-12-20, from `88787c3`, [nightscout-connect#86](https://github.com/nightscout/nightscout-connect/pull/86), commits `ee93bab`, `c4413c9`): 30 s by default (`CONNECT_SHARE_REQUEST_TIMEOUT_MS` for Dexcom). Present on 15.0.9 (connector `0.1.0`) |
| **BF-280** | **A Glooko timezone offset that is not a number becomes 0.** `CONNECT_GLOOKO_TIMEZONE_OFFSET` is read with `isNaN`, so `PST` or `UTC-8` is taken as 0 and every Glooko record is stored shifted by the site's real offset, with nothing in the log, unless `CONNECT_GLOOKO_TIMEZONE` is set. | nightscout-connect `lib/sources/glooko/index.js:671` (`0.1.0`) | **medium** — wrong record times, silently, on a misconfigured site; read-derived, confirmed by the fix's tests (the refusal test fails without the change) | yes | **merged 2026-12-20**: Nightscout `dev` pins nightscout-connect `0.1.1` exactly via [#9025](https://github.com/nightscout/cgm-remote-monitor/pull/9025) (merge `647768306`). Connector: released in nightscout-connect `0.1.1` (npm, 2026-12-20, from `88787c3`, [nightscout-connect#86](https://github.com/nightscout/nightscout-connect/pull/86), commit `37ca1fb`): such a value stops the Glooko source with a validation error saying how to set it; a valid `CONNECT_GLOOKO_TIMEZONE` still takes precedence. Present on 15.0.9 (connector `0.1.0`) |
| **BF-281** | **Glooko imports nothing for a CGM that uploads more than 2,000 readings in two days.** During backfill every frame also reads the last two days of CGM, capped at 4 pages; hitting the cap fails the whole frame, so the backfill never finishes and every later frame fails the same way (for example a sensor that reads every minute). | nightscout-connect `lib/sources/glooko/sync.js` (`0.1.0`) | **medium** — no Glooko data for affected users; reported with a live probe in [nightscout-connect#84](https://github.com/nightscout/nightscout-connect/pull/84) by its author, read here | yes | **merged 2026-12-20**: Nightscout `dev` pins nightscout-connect `0.1.1` exactly via [#9025](https://github.com/nightscout/cgm-remote-monitor/pull/9025) (merge `647768306`). Connector: released in nightscout-connect `0.1.1` (npm, 2026-12-20, from `88787c3`, [nightscout-connect#86](https://github.com/nightscout/nightscout-connect/pull/86), commit `2aab435` from #84, author kept): the recent read may take 16 pages. Present on 15.0.9 (connector `0.1.0`) |
| **BF-282** | **Bridge sites ignore the Connect jitter settings.** A site with `ENABLE=bridge` is moved to Nightscout Connect by the `BRIDGE_*` compatibility, but `CONNECT_*` extended settings are only read when `connect` is in `ENABLE`, so `CONNECT_START_JITTER_MS` and `CONNECT_INTERVAL_JITTER_MS` are never applied: bridge sites restarted together all sign in to Dexcom Share at the same moment. Not BF-08 (the connector's own start jitter, fixed in `0.1.0`). | `lib/server/env.js`, `lib/server/bridge-connect-compat.js` | **medium** — synchronised vendor sign-ins across a restarted fleet; reproduced by `tests/bridge-connect-compat.test.js` (3 tests fail without the fix); on `v15.0.9` read-derived (neither file reads the jitter settings) | yes | **merged 2026-12-20** in [#9025](https://github.com/nightscout/cgm-remote-monitor/pull/9025) (merge `647768306`, fix commit `56fa2f696`), not released. Present on 15.0.9 |
| **BF-283** | **A stored record can stop the server process through the data loader's walk of nested values, and keeps doing so after a restart.** Same class as BF-191, reached through a different loader step. Writing it needs a credential with write access to the affected collection. | not described here while live on the shipping release | **high (availability, persistent)** — needs a write credential | yes | **open, found 2026-12-21** by the RC 16.0.0 security triage. **Reproduced** end to end on `official/dev` `813db2c64` (server exits, and exits again on restart); on `v15.0.9` `c6a0d8ed` the loader code is identical and throws at function level (**reproduced**). Not covered by the BF-191 branch. **DISCLOSURE: mechanism only while live on the shipping release.** Fix: crash-class lane `claude/sec16-crash-20261221`; queue `BFQ-191` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `9781e0f68`, `9c15b214d`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-284** | **A loop-disabled treatment can stop the server process through a duration-related field, and keeps doing so after a restart.** The declared duration field is refused on every write path; a sibling field that is not declared is not. Same class as BF-191. | not described here while live on the shipping release | **high (availability, persistent)** — needs a treatment write credential | yes | **open, found 2026-12-21** by the RC 16.0.0 security triage. **Reproduced** end to end on `official/dev` `813db2c64` (API v1 stores it; the server exits and exits again on restart); on `v15.0.9` `c6a0d8ed` the throwing code is the same at function level (**reproduced**). **DISCLOSURE: mechanism only while live on the shipping release.** Fix: crash-class lane `claude/sec16-crash-20261221`; queue `BFQ-191` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `9c15b214d`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-285** | **Create-by-identifier paths replace a record marked read-only, and drop the flag.** API v3 and the socket's update path refuse to change a record marked read-only; the socket add and API v1's create by identifier replace it instead, and the stored record no longer carries the flag. The BF-250 fix covers update, unset and remove only, so it is incomplete. Needs a write credential. | `lib/storage/write-intent.js` (socket add and v1 identifier paths) on `official/dev` `813db2c64` | **medium** — a client that locks a record expects it to stay unchanged | yes | **open, found 2026-12-21** by the RC 16.0.0 security triage. **Reproduced** end to end on `official/dev` `813db2c64` (API v3 and socket update controls refused, socket add and API v1 create replaced it); `v15.0.9` `c6a0d8ed` read-derived (no socket read-only check at all, see BF-250). **DISCLOSURE: mechanism only while live on the shipping release.** Fix: read-only lane `claude/sec16-readonly-20261221`; queue `BFQ-285` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `d2cce0780`, `605d9e417`. ~~Not mergeable until BF-296 is fixed; BF-297 and the open decisions are listed under path-to-tag item 3a.~~ **2026-12-25** (supersedes the unchanged-record answer of `d2cce0780`): maintainer ruling D2, a write that reaches a read-only record is refused. **fixed** on #9027 by `472e05dd8` and `e5a8ebd2d`, pushed 2026-12-25. Accepted by the coordinator, not ruled on by the maintainer: the window between a check and its write. **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-286** | **Regular expressions built from chains of unbounded wildcards pass the pattern check and hold a readable query to the database time limit.** Residual of BF-72: the pattern check refuses nested quantifiers but accepts sequential ones, and a character class at the end defeats the database engine's early rejection. A reader with a read credential can occupy the database for the full time limit per request and slow other reads. | `lib/server/safe-regex.js` screen in the v1 query path on `official/dev` `813db2c64` | **medium** — needs a read credential; bounded by the existing time limit | yes | **open, found 2026-12-21** by the RC 16.0.0 security triage. **Reproduced** in mongod 8.0.40 on `official/dev` `813db2c64`: 4 chained wildcards 3.4 s, 6 or more 503 at the 5 s default; unrelated reads 4.0 s while 8 such requests ran (a signal, not a gate). `v15.0.9` read-derived (no screen, no time limit). **DISCLOSURE: mechanism only while live on the shipping release.** Fix: exhaustion lane `claude/sec16-exhaustion-20261221`; queue `BFQ-286` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `52a76f7c3`, `66de81e5a`, `ffbfd9139`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-287** | **Failed sign-ins grow the admin-notice list without bound.** Each failed sign-in from a new apparent client address adds a notice, each add scans the list, and the only bound is a 12-hour age filter. No credential needed. | `lib/adminnotifies.js`, `lib/server/client-ip.js` on `official/dev` `813db2c64` | **medium** — memory and CPU growth from unauthenticated requests | yes | **open, found 2026-12-21** by the RC 16.0.0 security triage. **Reproduced** over HTTP (300 sign-ins, 300 notices) and at unit level (100 000 notices, +31.7 MB heap) on `official/dev` `813db2c64`; the same code at unit level on `v15.0.9` `c6a0d8ed`. **DISCLOSURE: mechanism only while live on the shipping release.** Fix: exhaustion lane `claude/sec16-exhaustion-20261221`; queue `BFQ-286` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `0ad191a64`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-288** | **A wrong token in the query string or body is not counted as a failed sign-in.** The failed-sign-in delay counts a wrong API secret but treats a wrong token as no credential, so guesses are not slowed. | `lib/authorization/delaylist.js` and the credential check on `official/dev` `813db2c64` | **low** — token guessing against a long random value | yes | **open, found 2026-12-21** by the RC 16.0.0 security triage. **Reproduced** at unit level on `official/dev` `813db2c64`; `v15.0.9` read-derived. **DISCLOSURE: mechanism only while live on the shipping release.** Fix: exhaustion lane `claude/sec16-exhaustion-20261221`; queue `BFQ-286` 2026-12-22: **not in [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027)**; held while the counting rule is undecided (closure decisions D6 and D10, proposed). Still open. |
| **BF-291** | **Boot-time settings import logged the whole imported settings object.** Fixed before this row existed (BF-254 names the fix without an id of its own). | `lib/server/bootevent.js` (`official/dev` `813db2c64`) | **medium** — credentials in settings reach the logs | yes | **merged** in `8458f39e1` (2026-09-06; ancestor of `813db2c64`, `git merge-base --is-ancestor`); not released. Present on 15.0.9 (read). No dedicated test found; **read-derived** |
| **BF-292** | **An alarm acknowledgement accepted a caller-chosen silence duration with no upper bound.** BF-76's fix was the permission check; the bound is separate. | `lib/notifications.js` (`official/dev` `813db2c64`) | **medium** — a writer could silence an alarm for an arbitrary time | yes | **merged** in `15d9ad326` (2026-12-16; ancestor of `813db2c64`, `git merge-base --is-ancestor`) via the branch merged with `34c2244d1`; test `notification-ack-admission.test.js` (named, not run here); not released. Present on 15.0.9 (read) |
| **BF-293** | **The socket server had no origin policy: a page on another site could open a socket.** Browser requests are now refused unless the origin is the site's own or in `SOCKET_ALLOWED_ORIGINS`; native clients that send no origin are unaffected. | `lib/server/socket-origin.js`, `lib/server/websocket.js` (`official/dev` `813db2c64`) | **medium** — cross-site access to a socket the visitor's browser could reach | yes | **merged** in [#8977](https://github.com/nightscout/cgm-remote-monitor/pull/8977) (`46f9d8cab`, fix `c7e1c4180`, 2026-12-16; both ancestors of `813db2c64`, `git merge-base --is-ancestor`); test `websocket.origin.test.js` (named, not run here); not released. Present on 15.0.9 (read) |
| **BF-294** | **The IFTTT Maker plugin logged the request address containing the operator's Maker key.** | `lib/plugins/maker.js` (`official/dev` `813db2c64`) | **low** — key in log files | yes | **merged** as a side effect of `af7ba73ae` (2026-10-25; ancestor of `813db2c64`, `git merge-base --is-ancestor`): the log line now names the event only. **Read-derived**; no test asserts the key stays out of the log; not released. Present on 15.0.9 (read) |
| **BF-295** | **A temp basal can make the summary endpoint loop until the process runs out of memory.** On a server whose time zone observes daylight saving, the basal summary steps through time without a bound, and some temp basals never reach the end of the loop after a fall-back change. Ordinary uploads can trigger it, as well as a stored record with an unexpected duration. The process aborts. | basal data processing behind `/api/v2/summary` on `official/dev` `813db2c64` | **high (availability)** — no attacker needed on affected servers; servers running in UTC are unaffected | yes | **open, found 2026-12-21** by the RC 16.0.0 crash-lane verification. **Reproduced** end to end on `official/dev` `813db2c64` and branch `951dddc2d` (Node 22.24.0, MongoDB 8.0.40, server time zone America/Los_Angeles); ordinary records reproduced at function level for America/Los_Angeles and Europe/Berlin; `v15.0.9` read-derived. **DISCLOSURE: mechanism only while live on the shipping release.** Fix: crash lane `claude/sec16-crash-20261221` (C2); queue `BFQ-191` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `25c32fc6b`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-298** | **A reading of 39, shown as LOW, raises no low alarm, and ends one that is active.** Two checks that skip sensor error codes use "greater than 39", but the error codes are below 39. A site that goes 110 to 39 gets no alarm; at 45 then 39 the active urgent low ends with an All Clear. 40 alarms as expected. xDrip+ and xDrip4iOS raise lower calculated readings to 39 before upload (read-derived, from the PR). | `lib/plugins/simplealarms.js` `checkNotifications` (simple alarms); `lib/plugins/bgnow.js` `notError` (no current value, so `ar2` makes no forecast) | **high (safety: a missing low alarm)** — every site whose uploader sends 39 | yes | **open, found 2026-12-23** by the author of [#9031](https://github.com/nightscout/cgm-remote-monitor/pull/9031). **Reproduced** 2026-12-25 with the simple alarm and notification modules on `v15.0.9` (one cache module stubbed) and `official/dev` `813db2c64`, and with the predictive alarm on `813db2c64`; synthetic readings, no server or phone. Not a 16.0.0 regression. Fix proposed in [#9031](https://github.com/nightscout/cgm-remote-monitor/pull/9031) (head `e956acda5`, open, from a fork, CI not yet approved to run, no review): both checks become "39 or above". The delta and the two-sensor mean then count a 39 as they count a 40. Queue `BFQ-298` |
| **BF-299** | **An active glucose alarm ends as if glucose had recovered when the readings stop.** The glucose plugins request nothing when they cannot judge the last reading, and the notification step takes no request as a recovery: an All Clear about 10 minutes after the last reading (11 with predictive alarms), or at once on a sensor error code. The page goes quiet, Pushover's repeats are cancelled and IFTTT gets the all-clear. A snooze pressed after that is refused, because no alarm is active. The page's stale-data alarm starts at 15 minutes by default. | `lib/notifications.js` `processGroup`, `clearActive`; `lib/plugins/simplealarms.js`; `lib/plugins/ar2.js` | **high (safety: a false recovery)** — every site with glucose alarms when an uploader or sensor stops during one | yes | **open, found 2026-12-23** by the author of [#9032](https://github.com/nightscout/cgm-remote-monitor/pull/9032). The server's All Clear is **reproduced** 2026-12-25 with the simple alarm on `v15.0.9` (one cache module stubbed) and with both alarm types on `official/dev` `813db2c64`; synthetic readings. Page, Pushover and IFTTT effects are **read-derived**. Not a 16.0.0 regression. Fix proposed in [#9032](https://github.com/nightscout/cgm-remote-monitor/pull/9032) (head `9df46a44a`, open, from a fork, CI not yet approved to run, no review): the alarm is held until a reading can be judged, a snooze or a logged treatment. Points for its review are in the [path to the tag](../../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md#review-of-9032-2026-12-25). The multitenant producer calls the step without the readings, so it is not covered there. Queue `BFQ-299` |
| **BF-300** | **A saved profile can hold two different start times for one schedule entry.** Each entry holds its start as text (`time`) and as seconds (`timeAsSeconds`). The profile editor changes only the text, so after a row is moved the seconds are the old ones. Nightscout reads the text; Loop, LoopFollow, xDrip4iOS and AndroidAPS 4.x read the seconds, AndroidAPS 3.4 the text (read-derived), so an app that takes its profile from Nightscout can apply the rate at the old time. | `lib/profile/profileeditor.js` `GUIToObject`; no write path compared the two | **medium (dosing settings shown differently by two readers)** | yes | **open, found 2026-12-25** in the review of #9027's decision D-C3. **Reproduced** with the real editor code on `official/dev` `813db2c64`; `v15.0.9` has the same editor lines (read-derived). **fixed** on [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027) (open), `3b00538a6` and `091fade84`, pushed 2026-12-25: every API v1, API v3 and socket write of a profile stores both, equal ([decision](../../../releases/cgm-remote-monitor-16.0.0/decisions.md#security-fixes)). A profile stored earlier is corrected when it is next saved. In-process writes (nightscout-connect as a plugin) are not covered. Queue `BFQ-300` **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-301** | **The profile editor cannot handle a row that does not start on a half hour.** Its time lists offer half hours only. A row at 06:15 is sent without its text, a later row that is moved loses the move, and a row added after it is sent with no start at all. | `lib/profile/profileeditor.js` `fillTimeRanges`, `GUIToObject` | **medium (an edited dosing setting is not applied)** — profiles uploaded by an app with such a row, then edited in the browser | yes | **open, found 2026-12-25** by the independent check of BF-300's fix. **Reproduced** with the real editor code on #9027's branch. On `e5a8ebd2d` the save succeeds and the added row never applies; with BF-300's fix that save is refused (400) and the page says only "error" (that text read-derived), and a 06:15 row keeps its start. `v15.0.9` has the same list code (read-derived). Not a 16.0.0 regression. **fixed** on [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027) (open), `8f05f3232`, pushed 2026-12-25: a row's own time is offered in its list, a change that leaves a row no start before midnight is not made and says so, and a failed save shows the server's message. Queue `BFQ-300` **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-302** | **On the two days a year the clocks change, a profile's rates start an hour off after the change.** The start of an entry is compared with the seconds elapsed since local midnight, not with the wall clock. A 06:00 rate begins at 07:00 on the spring day and 05:00 on the autumn day (America/Los_Angeles, 2026). Display and calculations in Nightscout only; the pump follows its own schedule. | `lib/profilefunctions.js` `getValueByTime` | **low to medium** — two days a year, zones with daylight saving | yes | **fixed** (branch), not pushed, held until 16.0.0 is tagged (maintainer, 2026-12-27): `claude/post16-clock-change-schedule-20261227` (`c089d048d`) reads the wall clock; 15 of its 19 new tests fail before it, and 8.4 million lookups on ordinary days of 2026 in 597 zones are identical. Found 2026-12-25 in the review of #9027's decision D-C3. **Reproduced** at module level; synthetic profile. Not a 16.0.0 regression. Queue `BFQ-301` |
| **BF-303** | **A decimal comma typed in a dose field can be dropped: `7,5` becomes `75`.** The Careportal, Bolus Wizard and Loop remote forms use number inputs, so the browser reads the comma before Nightscout sees it. Depending on the browser's language, Chrome and Edge keep the digits only; Firefox leaves the field empty and the treatment is saved without the amount. The wrong value is shown in the confirmation dialog, with no warning. | `views/index.html` (the `type="number"` dose fields), read by `lib/client/careportal.js` and `lib/client/boluscalc.js` | **high (dosing: a tenfold amount recorded, sent to Loop, or used in a calculation)** — people who type a decimal comma in a browser whose language uses a point | yes | **open, found 2026-12-24** ([issue #9033](https://github.com/nightscout/cgm-remote-monitor/issues/9033)). The browser results are the reporter's and the PR author's, not re-run here. The same fields are on `v15.0.9` and `31137ec29` (read-derived). Not a 16.0.0 regression. Fix proposed in [#9037](https://github.com/nightscout/cgm-remote-monitor/pull/9037) (head `0bc7c5aec`, open, from a fork, CI not yet approved to run, no review): text fields that Nightscout reads itself; text that is not clearly one number is refused with a message. The PR leaves out the Combo Bolus split and the report, food and profile editors. Queue `BFQ-303` |
| **BF-308** | **A decimal comma typed in the profile editor cuts the value at the comma: a basal rate of `0,85` is saved as 0, an ISF of `2,5` as 2.** The rate, ratio, target and DIA fields are text fields, and the editor reads them only up to the comma. The save goes through. Unlike BF-303 it does not depend on the browser or its language. | `lib/profile/profileeditor.js` `GUIToObject` (`parseFloat` of each field) | **high (dosing settings stored wrong)** — anyone who types a decimal comma in the profile editor; an app that takes its profile from Nightscout reads the wrong value | yes | **fixed** (branch): `9fcac85a9` on `claude/rc16-small-fixes-20261227`, not pushed (2026-12-27); found 2026-12-26 while testing #9037, which leaves the profile editor out. **Reproduced** with the real editor on `31137ec29` plus #9036 and #9037 (neither changes it) in Chromium, Firefox and WebKit, against a stub server, for basal and ISF; targets, carb ratio and DIA are read the same way (read-derived). `v15.0.9` has the same lines (read-derived). Not a 16.0.0 regression. Queue `BFQ-303` |
| **BF-310** | **One food without a carbs value makes the bolus calculator count 0 g for every food chosen.** The total becomes "not a number", which the calculator then replaces with 0, so the carb part of the suggested insulin is missing. The carbs field shows `NaN` on red. | `lib/client/boluscalc.js:255-292, 437-460` on `31137ec29` | **medium** — a person using the food picker in the bolus calculator; needs a stored food with no carbs field. The food editor always writes a number, and no surveyed app leaves it out | yes | **fixed** (branch), not pushed, held until 16.0.0 is tagged (maintainer, 2026-12-27): `claude/post16-boluscalc-carbs-20261227` (`7618f81f6`) names the food and gives no suggestion; its 7 browser tests fail before it, three engines. The lane reproduced it in Chromium, with related forms: a quick pick without foods leaves the previous suggestion on screen, and carbs typed before adding a 0 g food are still counted. The carbs field was empty, not `NaN` on red. Left open: the Food Editor stores 0 g for a food saved with an empty carbs box (read-derived). Found 2026-12-27 while preparing BF-309. The sum is **reproduced** as a model of those lines, not in a browser; `v15.0.9` has the same lines. 16.0.0 makes such a food slightly easier to store: a food created with `carbs: null` keeps no field, where 15.0.9 stored the `null`, which counted as 0 for that food only. Proposed: name the food and ask for its carbs. Queue `BFQ-310` |
| **BF-312** | **A Loop remote command that Apple accepted can be reported to the caregiver as "Failed to send notification"** when Apple's answer is lost. The command can still reach the phone, so the reply invites the caregiver to send it a second time. | `lib/server/loop.js` (the failure branch after `provider.send`), `lib/api2/loop-notification-errors.js:25-27` on `31137ec29` | **high (a carbs or bolus command sent twice by hand)**: a second send uses a new one-time code, so Loop's refusal of a used code does not stop it. Needs a connection to Apple lost at the wrong moment | yes | **fixed** (branch), found 2026-12-27. **Reproduced** on `31137ec29` against a local stand-in for Apple; `v15.0.9` has the same texts and the same branch (read-derived). Not a 16.0.0 regression. Fixed with BF-311 on `claude/loop-single-send-20261227` (`9e0cbd9c7`, not pushed): the reply says whether the command was refused, was not sent, or may still arrive, within about 8 seconds. No live phone check yet. Queue `BFQ-312` |
| **BF-313** | **When a Loop push fails, the server log records the phone's push device token.** The failed delivery is logged whole, and it includes the token. | `lib/server/loop.js:169, 177, 182` on `9e0cbd9c7` | **low**: read only by someone with the server's logs; the token alone does not allow a push, which also needs the site's Apple key. Matters when logs are shared for support | yes | **open, found 2026-12-27** by the Loop single-send lane, which **reproduced** it; `v15.0.9` logs the same object (read-derived). Not proposed for 16.0.0. Proposed: log the reason and leave the token out. Queue `BFQ-313` |
| **BF-314** | **An alarm threshold that cannot be right turns alarms off, and the operator is not told.** Two forms. **A number out of range:** on a mg/dL site, `BG_TARGET_BOTTOM` of `3.9` (meant as mmol/L), `0` or a negative number leaves **no simple low alarm at all**, because the order check then moves `BG_LOW` below it; the only trace is a server log line. **Not a number:** a typo or a unit in the value (`55 mg/dl`) is enough, and nothing is logged. `BG_TARGET_BOTTOM`: no low alarm until the reading is below `BG_LOW`. `BG_LOW`: an urgent low is only a warning. `BG_TARGET_TOP`: no high alarm until the reading is above `BG_HIGH`. `BG_HIGH`: an urgent high is only a warning. | `lib/settings.js` `mapNumber` keeps the text, `processRawSettings` makes it `NaN` (`:287-290` on `31137ec29`), and `verifyThresholds` and `lib/plugins/simplealarms.js` compare with it, which is always false | **high**: a low alarm the person believes is set is missing or weaker. Needs a mistyped setting; the other levels keep working | yes | **fixed** (branch): `bcf9e5f13` on `claude/rc16-small-fixes-20261227`, not pushed: **notice only**, by the maintainer's decision; one admin notice and one log line at start, alarms unchanged. Using the default threshold instead stays open (2026-12-27); found 2026-12-27 by the multitenant heartbeat lane for the high side. **Reproduced** with the real settings and simple alarm modules on `v15.0.9` and `31137ec29`, same result, for all four settings, with readings of 45, 70, 120, 200 and 300 mg/dL and the other thresholds at their defaults; no log line about the setting. **Reproduced** the same way on both, same result, for numbers out of range: `BG_TARGET_BOTTOM` of 3.9, 0 and -5 (45 and 70 raise nothing), `BG_LOW` of 3.9, 0 and -5 (45 is only a warning; `3.9` is BF-86). With predictive alarms an unusable `BG_LOW` changes nothing, and an unusable `BG_TARGET_TOP` leaves a high without a direction (reproduced by the lane on `31137ec29`, not on `v15.0.9`). Not a 16.0.0 regression, not proposed for the tag. Same family as BF-67 and BF-86. Proposed, not ruled: a threshold outside 30 to 600 mg/dL, or not a number, takes the default and is named to the operator, as the multitenant branch does. Cost: a site that silences an alarm with `BG_LOW=0` or `BG_HIGH=1000` gets it back (the `ALARM_*` settings are the supported way), so it needs a release note. Gap in the notice (review, 2026-12-27, reproduced): it accepts 30 mg/dL and up, so a `BG_LOW` of 39 mg/dL (2.1 or 2.2 mmol/L) gives no notice although a reading of 39 then never sounds the urgent low; for 16.0.x. Queue `BFQ-314` |
| **BF-315** | **A decimal comma typed in the profile editor's carbs absorption rate can store ten times the rate: `20,5` is saved as 205 g/hour.** No message. The carbs on board then fall to 0 far too early, and the bolus calculator uses them when "use COB" is ticked (read-derived). | `views/profileindex.html` (`pe_hr`, a number input) and `lib/profile/profileeditor.js:564` (`parseInt`) on `77cda63eb` | **high (a dosing setting stored wrong)**: anyone who types a decimal comma there. English Chromium, Chrome and WebKit store 205, German ones 20, Firefox nothing. Also `20.5` is stored as 20 | yes | **fixed** (branch), found 2026-12-27. **Reproduced** on servers of `v15.0.9` and `77cda63eb`, same results, real key events, four browsers, two languages. With 60 g entered 90 minutes before, COB is 0 g at 205 g/hour and 35.9 g at 20.5. Not a 16.0.0 regression. BF-308's fix covers the other fields of the page, not this one. Fixed on `claude/post16-absorption-comma-20261227` (`b2d9861b4`), one commit on the small fixes branch, not pushed. In 16.0.0 by the maintainer's decision, 2026-12-27: the same commit is on the small fixes branch. Queue `BFQ-315` |
| **BF-316** | **A report filtered by food, notes or event type can leave out days without saying so.** The filter searches name no limit, so the server returns the newest 1,000 matches and the older days are missing from the report. | `lib/report/reportclient.js` (the three filter searches) with `lib/api/treatments/index.js:107` on `77cda63eb` | **medium**: a long date range with more than 1,000 matching treatments | yes | **open, found 2026-12-27** by the BF-305 lane, **read-derived**; `v15.0.9` has the same limit (`lib/api/treatments/index.js:87`, read-derived). The exclude filter in the same file already asks for 10,000 and says when that is reached. Queue `BFQ-316` |
| **BF-321** | **The page still skips a reading of 39 (LOW) when it places a treatment or grades an announcement.** A treatment entered during a LOW is drawn at the last higher reading, and after a fall straight to 39 an announcement can go out as information instead of urgent. | `lib/data/treatmenttocurve.js:30` on `168b3842b` (a local rehearsal merge); same on `31137ec29` | **low to medium**: display, and the level of an announcement; the low alarm itself is BF-298 | yes | **open, found 2026-12-27** by the independent review of the release branches, which **reproduced** it on the merge with #9031; `v15.0.9` has the same condition (read-derived). Same family as BF-298. Recommended for 16.0.x. Queue `BFQ-321` |
| **BF-322** | **A site that follows another Nightscout site loses the carbs of a meal entered with a pre-bolus time, so its carbs on board read too low.** API v1 stores such a meal as two records, the insulin and the later carbs. nightscout-connect copies both over API v1; storing the insulin half again derives a carbs record without an amount, which replaces the real one. A meal that API v3 or the socket stored as one record is split when copied, so its carbs stand late. The copy also loses `utcOffset`, after which AndroidAPS's repeat of such a treatment can be refused. | `lib/server/treatments.js:221-240` on `v15.0.9`, `:231-246` on `31137ec29`, with nightscout-connect's `nightscout` source | **high** (carbs on board too low, on the following site): sites that copy from another Nightscout site with nightscout-connect, for meals with a pre-bolus time. Of the apps read, only the Careportal sends one (read-derived). The source site is not affected | yes | **open, found 2026-12-27** by the multitenant treatment parity lane, which **reproduced** the loss of carbs on `v15.0.9` and `31137ec29` with synthetic data (30 g becomes 0); the code was read again on both for this entry. Not a 16.0.0 regression. **Fixed** (branch) for multitenant roles only, by a request header its connector sends. How long it lasts (reproduced by the independent review, 2026-12-27, both versions): a live meal with 15 minutes of pre-bolus shows 0 g on the copy and corrects itself at the next poll, about 5 minutes later; one with 2 minutes, or already past when following starts, stays at 0 g. Single-site options, not ruled: nightscout-connect tells the site that these are copies (the built-in connector stores directly, not over HTTP, so a header alone does not help; needs a connector release and a site that reads it), or API v1 derives no carbs record from an insulin half without carbs (then removing the carbs of a sent meal no longer clears them, so carbs on board could read too high: reproduced in all seven forms tried), or the review's proposal, that condition only for a record that also carries a stored `_id` (14 cases tried without that cost, not the test suite). The review advises no single-site change in 16.0.0, and its proposal for 16.0.x. Queue `BFQ-322` |
| **BF-323** | **A site that follows another Nightscout site misses insulin and carbs that were entered late or with an earlier time.** The connector asks the source only for treatments dated after the newest one it already copied, so anything dated earlier is never read. When the source runs a closed loop, a temporary basal is copied about every 5 minutes, so a meal entered as "10 minutes ago" is enough. Insulin and carbs on board are then wrong on the copy, and nothing says so. | nightscout-connect `lib/sources/nightscout.js` `sinceFor` and `fetchCollection` (`$gt` on `created_at`), the same rule in 0.1.0 (`v15.0.9`) and 0.1.1 (`31137ec29`) | **high** (missing doses and carbs on the following site): sites with `CONNECT_SOURCE=nightscout`. Without newer treatments on the source the same meal arrives. The source site is not affected | yes | **open, found 2026-12-27** by the independent review of the multitenant treatment parity lane. **Reproduced** for single sites by lane mt-follow-complete, with two real sites per version and the built-in connector, same result on `v15.0.9` and `31137ec29`: a meal of 2 U and 30 g entered 10 minutes back, and a bolus uploaded 8 minutes late, did not arrive in three more polls, a restart and two more polls. By the code nothing recovers them (read-derived). Not a 16.0.0 regression. A different cause from BF-322. The fix belongs in a nightscout-connect release, for 16.0.x, after BF-322. A fix for multitenant roles only is being built; its first form failed review and is being narrowed. For a later single-site fix, from that review: do not carry plain deletions, because one wrong answer from the source could then delete a day of copied doses, and do not let a refused treatment stop the readings. Reading the source's last 24 hours of treatments on every poll cost 0.03 s on a fast source with 370 treatments a day and 2.2 s on a slow one (measured by the lane). Queue `BFQ-323` |
| **BF-317** | **On clock-change days the API v2 summary gives the basal schedule wrong.** On the spring day an entry inside the skipped hour starts an hour late and a later entry can be missed for that day; on the autumn day entries in the repeated hour apply once. It also reads the schedule in the server's time zone, not the profile's (read-derived). | `lib/api2/summary/basaldataprocessor.js` on `77cda63eb` | **low**: two days a year, for readers of `/api/v2/summary` | yes | **open, found 2026-12-27** by the BF-302 lane. The spring day is **reproduced** on `77cda63eb` and `v15.0.9`, the autumn day on `77cda63eb`. Queue `BFQ-317` |
| **BF-318** | **In four languages the question before deleting old treatments in Admin Tools names another collection.** Italian, Brazilian Portuguese and Bulgarian name device status, Spanish names glucose entries; in Italian the question for entries names device status too. The heading above each button is right. | `translations/{it_IT,pt_BR,bg_BG,es_ES}.json`, key `Delete old documents from treatments collection?` on `31137ec29` | **medium**: an administrator can confirm one deletion and lose old insulin and carb records instead | yes | **fixed** (branch): `901b53009` on `claude/rc16-small-fixes-20261227`, not pushed: the same fault was also found and corrected in French, Hebrew, Dutch and Simplified Chinese; not checked by native speakers, not yet in Crowdin (2026-12-27); found 2026-12-24 by the author of [issue #9035](https://github.com/nightscout/cgm-remote-monitor/issues/9035). The texts are confirmed in the files of `v15.0.9` and `31137ec29`; the dialog was not run. Not a 16.0.0 regression. Translations come from Crowdin, so a fix is needed there too or the next import brings the text back. Queue `BFQ-318` |
| **BF-305** | **The reports page does not finish, and says nothing, when a filter search is refused or busy.** The notes and event-type filters have no failure handling, so a 400 or a 503 leaves the report incomplete without a message. | `lib/report/reportclient.js:368-419` on `31137ec29` | **low to medium** — a person filtering a report; since #9027 a 503 is also answered when two searches already run | yes | **fixed** (branch), not pushed, held until 16.0.0 is tagged (maintainer, 2026-12-27): `claude/post16-report-filter-failure-20261227` (`b1f0b5206`) says why the report stopped; also a ticked filter without a value, and failed profile reads, which had the same gap (**reproduced**: 16 browser tests fail before it, three engines). Found 2026-12-26 by the consumer review, **read-derived**; `v15.0.9` has the same calls without failure handling. Queue `BFQ-305` |

## 1b. Pre-release findings

Entries here **fail the register's first criterion** — they do not affect anyone running the
current release. They are recorded separately rather than by widening that criterion, because the
criterion is what makes the rest of the table mean something.

**Three kinds now live here, and the difference matters when you pick work up.** (a) Defects in
unmerged seam and tenancy branches — the original population, BF-18 to BF-27. (b) Defects in the
**modernization release train** — in a cut branch, or in the *description* of how the cuts combine
(BF-55, BF-56, BF-58 to BF-65). (c) **Gaps in shipping code that are not yet defects**: BF-53 and
BF-54 describe checks that do not exist, over behaviour that is correct today. Those last two would
be wrong to file in §1, because nothing is currently wrong for an operator — and wrong to leave
out, because the absence of the check is how a future change becomes wrong silently.

| id | defect | where | severity | status |
|---|---|---|---|---|
| **BF-21** | `bulkUpsert` on PostgreSQL takes no options argument, so the mode the caller sends is silently ignored and the write always merges. Nine call sites: **eight** send `{mode:'replace'}` and **one** — `lib/server/entries.js:168` — sends `{mode:'merge'}` deliberately, above a comment saying the two are *not* interchangeable, so "always replace" is not a safe fix: it would make `entries` start deleting stored fields | `lib/api3/storage/pgCollection/index.js` `bulkUpsert` (:286, :292) vs `lib/api3/storage/mongoCollection/modify.js:253-255` | **high** — a deleted field survives for good; the two backends drift apart with every write | open |
| **BF-22** | `updateOne` with a dotted field stores a nested object on MongoDB and a literal dotted key on PostgreSQL | `lib/api3/storage/pgCollection/index.js` + `lib/api3/generic/patch/operation.js:85` | **medium** — client-reachable via v3 `PATCH`; the PostgreSQL key is unreachable by any path lookup | open |
| **BF-23** | A duplicate-key error reaches the caller as the backend's own error class | both adapters | low — no shipping caller branches on it | open |
| **BF-25** | A credential carried in the request **body** is invisible to the tenant claim check, so tenant A's token authorises A's roles against tenant B's bound data | `lib/server/tenant-middleware.js` `presentedCredential` + `lib/authorization/index.js:40-50` | **high** — cross-tenant read *and write* with any client on default config | open |
| **BF-24** | `TRUST_PROXY=false` bypasses the guard that refuses a non-`host` `TENANT_HOST_HEADER`, letting a client choose its tenant with a header | `lib/server/env.js` `fromEnv` trust-marker check | **high** — gated on one operator config pairing, which is the pairing the guard exists to catch | open |
| **BF-26** | The HTTPS redirect rebuilds the URL from the already-rewritten `req.url`, dropping the tenant path prefix | `lib/server/app.js:132` | low–medium — availability; on by default in path mode | open |
| **BF-27** | `config()` returns one module-scope `env` object, and `setAPISecret()` deletes `API_SECRET` from `process.env` once read — so a second `config()` hands back an enclave that was never armed, and (before the rebind) disarmed the first caller's | `lib/server/env.js` module scope + `setAPISecret` | low — **not reachable in production**: one call site, `lib/server/server.js:33`. 62 test files call it | open |
| **BF-18** | Driver 7 doubles the getMore batch size when `.limit(0)` is set, abandoning `READ_OPTIONS` | `lib/storage/mongo-read-options.js` + driver 7.6.0 | medium — pre-release; compounds BF-14 | open |
| **BF-19** | `ORDER BY` reads the generated column, which orders differently from the document — breaking the DDL's own stated invariant | `lib/api3/storage/pgCollection/sql.js` `orderBy` | **high** — silently wrong order, and client-reachable via v3 `?sort=` | open |
| **BF-20** | `scalarize()` converts a `Date` bound to an ISO string, so a `Date`-valued filter matches nothing on MongoDB and everything on PostgreSQL | `lib/api3/storage/pgCollection/sql.js:27` | low — no shipping caller passes a `Date` | open |
| **BF-53** | **The documented test commands do not run the tests under review.** `npm run test:unit` (44 files) and `npm run test:integration` (89) together reach **107 of the 159** files in `tests/`, and `npm test -- tests/x.test.js` **appends** to the script's own glob rather than replacing it, so it runs the whole tree plus the named file twice | `package.json` scripts `test:unit` / `test:integration`, on `origin/dev` `a8888f0d` | **medium** — false confidence in review: `bf/food` returned 361 passing / 0 failing while never loading `tests/boluscalc.quickpick.test.js`, the only test for **BF-35**. Same for BF-36, BF-37 and the `dataloader` change on `bf/cache` | open — measured by expanding both brace lists with `shopt -s nullglob`. **Not a CI gap**: `main.yml` runs `test-ci`, which is `./tests/*.test.js`, all 159. Use `npm test` for these branches |
| **BF-54** | The two treatment-drag coordinate clamps — which bound a user-initiated rewrite of a treatment's `created_at` — have **no coverage**: both can be deleted with the D3 interaction suite fully green | `lib/client/renderer.js:766` and `:772-773` on `origin/dev` `74fc6619`. `v15.0.8` has the same clamps at `:764` and `:770-771`, written against `d3.event` because the D3 6 migration is not in it | **medium** — no defect in shipping behaviour; what is defective is the absence of any check that would notice if the clamps stopped working. A treatment's timestamp is what IOB and COB key off | open — **reproduced by deliberate breakage**: clamps removed, `tests/dependency-d3.test.js` still 24 passing / 0 failing. Instrumentation shows 25 drag invocations, all strictly inside the bounds, so the boundary is never reached. These are the exact lines the D3 6 event migration rewrote. A browser probe does catch it: deleting the clamps turns 2 of 19 of its checks red, and it finds 15.0.8 and dev identical on every drag measured ([browser evidence](../../60-research/modernization/rt-d3-and-alarm-browser-evidence-2026-09-22.md), 2026-09-22; the probe itself is untracked, so no gate runs it) |
| **BF-55** | Merging any of cuts 1-4 into `dev` **destroys the only test coverage for a bug fix shipping in 15.0.9**: cut 1 deletes `tests/clock-client.test.js` while `dev` adds 56 lines to it, and the Playwright replacement covers none of that behaviour. The production fix auto-merges silently; only its test disappears | `tests/clock-client.test.js` (deleted on `chore/retire-jsdom`, modified on `dev` by `06372e1d`) vs `tests/browser/clock-client.test.js` | **high** — the clock view is a screen someone reads at a glance to decide whether to act, and the fix is the low-and-falling concern face | **merged 2026-10-26** (cut 1, #8828; 15.0.9's clock concern cases ported to `tests/browser/clock-client.test.js` by `65248bed`). Measured 2026-10-27 on `dev` `8dbb60c2`: `grep -ciE 'concern\|falling'` 6 on the ported file (3 on 15.0.9's); the file 34 passing on Node 22.23.4; with the `falling &&` branch of `lib/client/clock-client.js` disabled and the bundle rebuilt, 21 passing, 13 failing, all concern cases (without the rebuild the stale bundle still passes 34). Earlier: open — measured: `merge-tree` reports `CONFLICT (modify/delete)`; `grep -ciE 'concern\|falling'` is **0** against the replacement with **3** on `dev`'s file as positive control. Taking either side is wrong: the deletion is right, the 56 lines must be ported |
| **BF-56** | Merging a cut into `dev` also **silently reverts dev-only changes**, because cuts 1-4 are each 133 commits behind `dev` (2026-09-22, `74fc6619`; queue RT-REBASE re-measures): the `nightscout-connect` pin rolls back from `234d47c8` to the v0.0.13 tag — past the commit that made connector debug logging opt-in, into the tree **BF-42** describes — `DEBUG_LOGGING` and `CONNECT_DEBUG` disappear, and `dev`'s bare connector `require` replaces cut 1's stand-down guard | `package.json` and `lib/server/bootevent.js` in the `dev` × `chore/retire-jsdom` merge; same shape for cuts 2, 3 and 4 | **medium** — taking either side of either conflict hunk wholesale is wrong, and one direction re-opens a credential leak | **closed 2026-10-26, did not occur**: every cut merged after merges of `dev`; on `dev` `8dbb60c2` the connector pin is `0.1.0` (lock `nightscout-connect-0.1.0.tgz`, no `v0.0.13`), `DEBUG_LOGGING` and `CONNECT_DEBUG` are in `lib/server/env.js`, and `bootevent.js` keeps the connector stand-down guard; `mongomock` was removed on purpose (`6a6dd7a5`, unused at `v15.0.9`). Measured by git reads, 2026-10-27. Earlier: open — measured with `merge-tree --write-tree` and by reading both conflict hunks out of the written tree. **Possible the train assumes a merge of `dev` into each cut first** — nobody has written that assumption down, which is the open question attached |
| **BF-57** | A behaviour change to **carbs-on-board reporting** is shipping in 15.0.9 with no line of its own in the release decision, because the release-readiness document files it under the D3 heading. At +49/−73 it is more than twice the size of the entire genuine D3 migration | `lib/plugins/cob.js`, commit `34e9b2da`; misattributed to `48075a18` by [release readiness](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/b362302b/docs/30-design/modernization/cgm-remote-monitor-release-readiness-2026-09-14.md) §2 | **unsettled** — the COB change itself was **not audited** and no claim is made that it is wrong. The defect asserted is that the largest chart-adjacent production change on `dev` is invisible to the release decision | open — measured: `48075a18` touches three files and `cob.js` is not one of them. COB feeds what a person reads when deciding about food and correction, so it warrants its own review line |
| **BF-58** | `Dockerfile` pins the **floating** `node:22-alpine` tag while `package.json` `engines` enforces a **patch** floor of `^22.23.2`, from cut 1 onward, with `runtime-policy.js` calling `process.exit(1)` on a mismatch | `Dockerfile` vs `package.json` `engines.node` + `lib/server/runtime-policy.js`, on `chore/retire-jsdom` and every cut above it | **high — the defect is the floor, not the image.** Measured 2026-09-21 with the policy stubbed out, cut 4 is 310 passing / 0 failing on 20.20.0, 22.12.0, 22.22.0, 22.23.2, 24.15.0 and 24.20.0 alike, and cut 1's Playwright suite is 21/0 on Node 20 — so `^22.23.2 \|\| ^24.20.0` rejects a working major line and eleven working patches for no measured reason. The visible symptom: `node:22-alpine` resolved to **v22.22.0** (2026-09-21), which violates `^22.23.2`, so the container's `runtime-policy.js` refuses to start: reproduced inside the image itself, exit 1. Every cut 1-5 Docker self-hoster | **merged 2026-10-26** (every cut on `dev`; measured 2026-10-27 on `dev` `8dbb60c2`: `NODE_FLOOR_REF=official/dev node tools/queue/gates/node-floor-consistency.js` 9 checked, 0 failing, Dockerfile `node:24.22.1-alpine` under `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1`; control `bce12ecc` 9 checked, 1 failing; queue `RT-NODE-FLOOR-TESTED`). Earlier: fixed 2026-09-21 on the local rebase branches `rt/cut1`…`rt/cut4` (`ed21961f` and its merges up the stack, not pushed): `engines.node` is `^22.12 \|\| >=24` on the maintainer's decision, which is the root change; the Dockerfile is untouched and `node:22-alpine` boots, verified inside the image. `tools/queue/gates/node-floor-consistency.js` is 9/9 green against each prepared cut and red against the published refs. Docker is the primary distribution path, so name the symptom in the release notes. **2026-10-25:** cut 1 merged into `dev` (`eb72a1d3`, #8828) with AndyLow91's `6a146a4c`, which sets `engines.node` to the patch floor `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1`, superseding the decided `^22.12 \|\| >=24`; the same branch's `32489dc5` pins the Dockerfile to `node:24.22.1-alpine`, so on `dev` no floating tag can fall below the floor. Cuts 2–5 still carry the old pair until their catch-up merges (read) |
| **BF-59** | From **cut 3 onward CI stops exercising the exact floor Node versions** the runtime policy enforces: the matrix goes from `['22.23.2','22','24.20.0','24']` to `['22','24']`, while the floor itself is unchanged | `.github/workflows/main.yml` on cuts 3, 4 and 5 | low — lost coverage, not a changed requirement: a regression precisely at the boundary the software refuses to start below would not be caught | **merged 2026-10-26** (every cut on `dev`; measured 2026-10-27 on `dev` `8dbb60c2` with the new `tools/queue/gates/node-floor-tested.js`: the floor `22.23.4` and the newest named major `26` are on `node-version` lines of `.github/workflows/main.yml`, 3 checked, 0 failing; control `ebb690cf`, cut 3's tip when this was filed, 3 checked, 1 failing. The default run tests 22.23.4 and 26; 24.22.1 and 26.12.1 run in the extended matrix only). Earlier: fixed 2026-09-21 on `rt/cut1`…`rt/cut4` (not pushed), by removing the subject: with `engines` at minor precision (`^22.12 \|\| >=24`) there is no patch boundary left to guard, so every job tests `['22','24']` and cut 3's divergence from cut 1 is gone. Measured by reading each ref's test-job matrix; `engines` byte-identical across all five cuts. **2026-10-25:** on `dev` `eb72a1d3` (cut 1 merged, patch floor `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1`) the test and browser matrices carry the exact floors `22.23.4`, `24.22.1` and `26.12.1` beside `22`, `24` and `26` (read from `.github/workflows/main.yml`) |
| **BF-60** | **Fifteen refs all declare `"version": "15.0.9"`** while enforcing two different Node floors — `>=20.x` on `dev` and the nine `bf/*` branches, `^22.23.2 \|\| ^24.20.0` on all five cuts — and one of those artefacts deletes two CGM ingestion paths. A support volunteer cannot triage "my 15.0.9 will not start" from the version string | `package.json` `version` at `origin/dev`, all five `chore/*` cut tips and all nine `bf/*` branches | **medium** — supportability. Compounded by cut 4's two migration shims emitting "retired in Nightscout 15.0.9" while, on the adopted train, 15.0.9 retires nothing | open — measured by parsing `package.json` at sixteen refs. The fix is one pre-release identifier per branch and should land **before** any of them is tagged |
| **BF-61** | Cut 4 turns a **missing `CONNECT_COUNTRY_CODE` into a total site outage** for every operator running the legacy MiniMed bridge — not a loss of ingestion but of the whole deployment, because a `bootError` installs `app.get('*', bootErrorView)` and returns before every router and before websocket setup. The same happens to anyone running `BRIDGE_*` and `MMCONNECT_*` together, which **works today** | `chore/mime-exposure-review:lib/server/mmconnect-connect-compat.js` with `bootevent.js:325-340`, `app.js:202`, `server.js:61` | **high** — and the shim itself states the country **cannot be inferred**, so no MMCONNECT operator can upgrade without manual reconfiguration, while no released version warns them | **fixed 2026-09-23** on local `rh/cut1-retire-legacy` (`c043fb2d`, not pushed), where the removal now lives (lifted onto cut 1), under the maintainer's decision of 2026-09-23 that **the hard stop is intended** — these settings are usually the site's primary data source, so a misconfigured one should show a page saying what to fix. On that branch the page's named fix is enough, the messages do not name 15.0.9, and the RT-5 gate checks "the boot error names the fix, and the fix boots": each stopping shape's named fix boots 200/401/401; the rewritten gate is green there and red on `rh/cut4` ([cut 1 lift](../../60-research/modernization/cut1-legacy-bridge-lift-2026-09-23.md)). **Reproduced** on cut 4 by executing the shipping shim under node in four env shapes and reading the three call sites |
| **BF-62** | Cut 4 accepts `DEXCOM_BRIDGE_USE_LEGACY` and **silently ignores it**, after `dev`'s own `DEPRECATION WARNING` told operators to set exactly that variable | `chore/mime-exposure-review:lib/server/bridge-connect-compat.js` (`bridgeUseLegacy` deleted) with the `bootevent.js` log line deleted | low — **not** a data-availability failure: Dexcom credentials are still migrated unconditionally, so ingestion continues. What is discarded is the operator's expressed intent | **fixed 2026-09-23** on local `rh/cut1-retire-legacy` (`c043fb2d`, not pushed) — the override is logged as ignored and Dexcom still migrates; regression test with break-it ([cut 1 lift](../../60-research/modernization/cut1-legacy-bridge-lift-2026-09-23.md)). Measured on cut 4 by diffing the shim against `dev`'s |
| **BF-63** | `booterror.js` **throws `TypeError` when a boot error carries no `err` key**, because `Object.getOwnPropertyNames(obj.err)` is evaluated as an argument before `pick()`'s null guard runs. Cut 4 adds the only two `bootErrors.push` sites in the tree that omit `err` — so the migration failure messages, which are the mitigation for **BF-61**, crash the page meant to display them and leave a generic 500 | `lib/server/booterror.js` (**unchanged from `dev`** — the renderer weakness is in shipping code today, awaiting a caller) reached from `chore/mime-exposure-review:lib/server/bootevent.js:330` and `:335` | **high** — the operator is told nothing at all, on the failure this batch most needs to explain | **partly released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); partly merged 2026-09-23: the renderer half is in `dev` via PR #8753 (merge `3a38c6f2`); the other site, cut 4's `pick.js`, is on the modernization branch only. **Reproduced**: five boot-error shapes through the renderer's own map with cut 4's `pick.js`. Both cut-4 shapes throw; three controls (the Mongo shape, the ENV Error shape, a real `Error`) render |
| **BF-64** | **The adopted release train specifies a combination of releases that cannot be built.** It ships cut 5 as a "dependency release" while holding cut 4 back behind a deprecation release — but cut 4 is an **ancestor** of cut 5, so that release would ship the CGM ingestion retirement one release early and *before* the deprecation release that exists to warn operators about it | [release readiness](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/b362302b/docs/30-design/modernization/cgm-remote-monitor-release-readiness-2026-09-14.md) §5 and every document repeating it. **No branch is wrong** — the description of how to combine them is | **high** — it silently ships the highest-blast-radius change in the programme ahead of its own warning | **closed 2026-10-26, superseded**: cuts 1-5 all merged into `dev` for one release, 16.0.0, so the cut-5-before-cut-4 combination no longer exists; `lib/plugins/bridge.js` and `mmconnect.js` are absent on `dev` `8dbb60c2` and present on `v15.0.9` (`git ls-tree`, 2026-10-27). Earlier: open — **reproduced**: `merge-base --is-ancestor` exits 0 (cut 5 is 154 commits past cut 4), and `lib/plugins/bridge.js`/`mmconnect.js` are present on `dev` and cut 3 and **absent** on cuts 4 and 5. Must be resolved before Release 4's contents can be written down. **Maintainer direction 2026-09-23:** mmconnect is deprecated and removed as early as possible (it does not work and carries deprecated dependencies), partly in the current cycle where appropriate; with RT-4 dropped, 15.0.9's notes are the deprecation notice, so holding cut 4 behind a separate release no longer applies. The removal is lifted onto cut 1 (local `rh/cut1-retire-legacy`, 8 cherry-picks); cut 4's remainder has no CGM-path removal, and a trial merge conflicts only in legacy files and manifests ([cut 1 lift](../../60-research/modernization/cut1-legacy-bridge-lift-2026-09-23.md)) |
| **BF-65** | The adopted train **ships the leaking connector to upgraders first**: cuts 1, 2 and 3 all pin `nightscout-connect` v0.0.13 — the tree **BF-42** describes — and are scheduled first as low-blast-radius releases, while cut 4, which carries most of the redaction, is held back longest | `package.json` on the three lower cut tips, against the adopted train | medium — an operator upgrading to cut 1 or 2 moves from a leaking connector to the same leaking connector | **merged 2026-10-26** (cuts 1-3 merged pinning `nightscout-connect` `0.1.0`). Measured 2026-10-27: the five cut heads, `dev` `8dbb60c2`, `master` and `v15.0.9` all pin `0.1.0`; `v15.0.8` and old non-cut branches still pin `v0.0.13`. Queue `RT-CONNECT-PIN-CUTS` gates `official/dev` and `official/master` with `v15.0.8` as the bad control. Earlier: open — the pins are measured; the ordering is **quoted** from the adopted train and was not re-derived. Cheap to remove: all three pin the v0.0.13 **tag**, so moving them to nightscout-connect `0.1.0` is the same one-line change as `dev`'s (PR #8762) |
| **BF-66** | The deployment **mints JWTs with no tenant claim**, so under `TENANCY_MODE=multi` with the default `requireTokenClaim` the tenant check refuses every token the deployment itself issues | `lib/authorization/index.js:289` (the only minting path besides `enclave.js:58`); `lib/server/tenant-middleware.js:139-151`, `:181-192`, `:208` | **medium** — **fails safe**, refusing rather than admitting, which is why it has gone unnoticed | open — **reproduced** by executing both modules with the exact payload line 289 mints: `credentialRefusal` returns "This credential does not name a Nightscout site."; the control with a `tenant` field proceeds. Must be fixed by the task that introduces the per-tenant signing key (T3.0), because that task chooses the payload |
| **BF-68** | `bf/coercion` excludes every non-value operator from type conversion, but **`$type`'s operand has a type of its own**: it takes a BSON type code or a string alias, so `find[sgv][$type]=2` must reach the server as the number `2`. Left as the string `"2"` it is rejected outright. `origin/dev` coerced it along with everything else and it worked, so excluding it turned a working request into an **HTTP 500** — a regression introduced by the fix | `lib/server/query-coercion.js` `NON_VALUE_OPERATORS`, on `bf/coercion` only | **low** — numeric BSON type codes in a v1 filter are rare, and `$type=number` (the alias spelling) was correct throughout | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-18 (PR #8737, merge `025f1310`; repaired inside `bf/coercion` by `operandReaderFor` in `f829ea11`, before the PR was opened; the reader takes a digits-only operand to a number and passes aliases through). **Reproduced** against live mongod 3.6.8 and 7.0.43, identical on both: `{$type: "2"}` → *"Unknown type name alias: 2"*, `{$type: 2}` → valid. Never in any release |
| **BF-88** | The modernization branch's `TRUST_PROXY`-unset default (`395f3207`, "Restore proxy compatibility by default") **does not reproduce today's client address** in four cases: an IPv6 entry after the first in a comma-and-space `X-Forwarded-For` chain, an IPv4 address with a non-numeric port suffix, a request with no socket remote address, and a request carrying more than one forwarding-header family (dev's precedence depends on which family earlier requests used; the branch's order is fixed) | `lib/server/client-ip.js` on `origin/chore/nightscout-modernization` `b1bdaca0` against `forwarded-for` on `origin/dev` `74fc6619` | **low** — edge-case inputs, but the address is the failed-authentication delay's key and the setting is presented as compatibility-preserving, so an upgrader has no warning | **merged 2026-10-26** (the 2026-09-23 decision applied: `lib/server/client-ip.js` and `tests/client-ip.test.js` are byte-identical at `v15.0.9` and `dev` `8dbb60c2`, with the same lock versions of forwarded-for, proxy-addr and ipaddr.js). Measured 2026-10-27: `v15.0.9`'s 63 client-ip cases pass on `dev`'s code; with the unset-`TRUST_PROXY` forwarded-for branch removed, 50 passing, 13 failing. Earlier: open — **decided 2026-09-23 (maintainer): the cuts keep 15.0.9's unset default** — `forwarded-for`, as on `dev`; `395f3207`'s fixed-precedence normalisation is not taken, and cut 5's four `tests/client-ip.test.js` expectations are replaced by 15.0.9's when the cuts are rebased (the rehearsal's resolution). **Reproduced** by a differential probe; `bf2/auth-hardening` `8b975b41` pins dev's behaviour for the unset default, and restoring `395f3207`'s `client-ip.js` there fails exactly 7 of 48 `tests/client-ip.test.js` cases (re-run 2026-09-22). No flag for the other normalisation: with `TRUST_PROXY` unset the forwarding headers come from any peer, so neither answer is a security boundary; an address list (`proxy-addr`) is the deterministic path. The unset path is revisited when `TRUST_PROXY`'s default is flipped |
| **BF-96** | The headless client test fixture passes the bundle loader an **un-normalised path** (`tests/fixtures/../../node_modules/...`), so `benv-shim.js`'s `delete require.cache[filename]` misses the key Node stored the bundle under. A second headless suite in the same mocha process gets the cached bundle from the first, and `$` is undefined. `careportal` was the only headless suite, so nothing showed it before BF-90's test | `tests/fixtures/headless.js` and `tests/fixtures/benv-shim.js` on `origin/dev` `74fc6619` | **low** — test-only; a new headless suite fails for a reason unrelated to its subject, or passes against a stale bundle. Nothing an operator runs is affected | open — **reproduced** 2026-09-23 while writing BF-90's `tests/client.alarm-no-reading.test.js`, which clears the resolved key itself, with a comment ([evidence](../../60-research/remedial/bf90-alarm-no-reading-2026-09-23.md) §3). Found, not fixed: the one-line shim change (`path.resolve`) is left for a separate change |
| **BF-158** | `tests/api.count-parameter.test.js`'s **"a read with count=0" block assumes an empty database**: its `before` inserts 3 records each into treatments, devicestatus, profile and activity and the tests assert exactly 3 back, but it clears those collections only in `after`. Documents left by an earlier run (a reused test database) make 6 of its tests fail | `tests/api.count-parameter.test.js` `describe('a read with count=0')` on `dev` `68262e86` (added in `516f971a`) | **low** — test-only; the suite fails on a reused database for a reason unrelated to the change under test. Nothing an operator runs is affected | **merged 2026-10-25** (PR #8838, commit `fb0e1217`, merge `2bc298b9` at 19:42:01Z; test only): the shape-handling file removes what it wrote, the count=0 block clears its four collections before seeding as well as after, and the clear flushes the runtime cache (found by peer session -b7); two runs on one database pass both times (the PR's runs). **Seen** 2026-10-03 by session -d4's BF-127 agent: 6 failures on a reused MongoDB container, all passing on an empty database. Fix is test-only: also clear the four collections in `before`. The maintainer wants it fixed so the test is not flaky (2026-10-02); whether it goes into 15.0.9 is not decided. Queue `BFQ-158` |
| **BF-162** | On `dev`, **an explicit `TRUST_PROXY` address list goes to `proxy-addr` 2.0.7, which is inside a published critical advisory** (GHSA-jqcg-44mw-7w3h, critical, CVSS 9.1: `proxy-addr >= 1.1.0, < 2.0.8`, fixed in 2.0.8; published 2026-10-05). Per the advisory, a trust subnet written as an IPv4-mapped IPv6 address with a short prefix, or any IPv6 subnet whose leading bits are zero, compiles to match every IPv4 address, so every client counts as a trusted proxy and its own `X-Forwarded-For` becomes its address. `compileTrust` accepts such an entry (it checks each entry with `isIP`, which reads it as IPv6) and passes the list to `proxyaddr.compile`. Nightscout uses the resolved address for the failed-login delay, the alarm and storage sockets and the status and notification routes, and Express uses the same trust for `req.secure`. Surfaced by `-d4`'s re-measured `npm audit` on 2026-10-06 (lockfile unchanged since run 021): 25 findings, 9 high, 1 critical; 12, 5 and 1 for production dependencies only | `lib/server/client-ip.js` `compileTrust` (`:35-53`, `proxyaddr.compile` at `:52`) on `dev` `1ad03e29`; `package.json` `"proxy-addr": "^2.0.7"` (a direct dependency, `:143`), locked at 2.0.7 and shared with Express 4.22.2 (`~2.0.7`) | **config-gated**: only a site that sets `TRUST_PROXY` to an address list containing such an entry; unset (the default), `true`, `false` or a hop count never reach `proxyaddr.compile`. Plain IPv4 entries such as `10.0.0.0/8` are not affected (the advisory's workaround). Not on `v15.0.8`: `TRUST_PROXY` and `client-ip.js` arrived on `dev` (`712c8854`, 2026-09-06), and 15.0.8 trusts every hop with `app.enable('trust proxy')`, which does not compile a subnet list. 2.0.7 is in 15.0.8's tree, so scanners flag it there too | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-10-07 (PR #8806, merge `43289dde`, head `7dd4f400`; CI and CodeQL green);: `proxy-addr` `^2.0.8` in `package.json` and the lockfile's one entry, no `overrides`, no code change; **measured in-process** on that branch: with 2.0.7 and either `::ffff:10.0.0.0/8` or `::/1` in `TRUST_PROXY`, an unrelated IPv4 client's own `X-Forwarded-For` is taken as its address, and with 2.0.8 it is not; the `/104` spelling behaves the same on both. One test in `tests/client-ip.test.js`, failing on 2.0.7; full suite 3564/0/4; `npm audit` (npm 10.9.8) 25 findings with 1 critical becomes 24 with none. Found 2026-10-06 by session -d4. Fix: move `proxy-addr` to 2.0.8, the same 2.x line, which Express's `~2.0.7` also accepts; as a direct dependency it can be raised in `package.json` and the lockfile without an `overrides` entry. **Decision 2026-10-07 (maintainer):** goes into 15.0.9. Queue `BFQ-162` |
| **BF-167** | **Nothing in `dev`'s suite pins which records devicestatus `remove()` deletes.** It filters with `stored_query_for`, which includes soft-deleted (`isValid: false`) records; changing it to `query_for` stops it deleting them and the suite stays green. Behaviour today is correct; this is kind (c), a missing check | `lib/server/devicestatus.js:185-190` (`query_for` / `stored_query_for`) on `dev` `43289dde` | **low** — test gap, nothing wrong for an operator today | **merged 2026-10-26** (PR #8845, commit `0edb1db9`, merge `900abf7a` at 11:34:16Z; test only). **fixed 2026-10-25** on branch `bf/16.0.0-record-identity` `0edb1db9` (**in PR #8845 to `dev`**, head `bf37858e` after merging `dev` `428b20b7`, pending push; the remote shows `539856ef`): a test that a v1 DELETE of device status by query also removes soft-deleted records. History: found 2026-10-07 by session -69's propagation-rehearsal agent. **Reproduced**: `tools/lab/seam-propagation/ds-remove-softdeleted.js` gives `deletedCount` 2 as shipped and 1 with the swap, while the full suite stays 3564/0. See the [seam propagation rehearsal](../../60-research/tenancy/seam-propagation-rehearsal-2026-10-07.md) §7 C3. Queue `BFQ-167` |
| **BF-97** | **On the connector 0.1.0 line, a Nightscout source that has a profile stalls every poll.** The Nightscout source re-fetches each profile with its source `_id` on every poll, so from the second poll the sink's insert fails with a duplicate key. Up to `v0.0.13` `lib/outputs/internal.js` logged that failure and resolved the batch; from `808ab1c` (2026-09-21) the write failure fails the whole poll, and the retry backoff grows toward its 30-minute cap. Nothing is lost, but the sink runs behind with no visible error. The failing insert also logs the whole profile document each time (that part is old, `v0.0.13` too) | connector `lib/outputs/internal.js` `safePersist` and `lib/outputs/nightscout.js` `recordingError` (`808ab1c`), on connector `dev` `fbd4e55` = `v0.1.0-dev.2`; not in `v0.0.13` or `234d47c` | **high** for the affected prereleases — a Nightscout-to-Nightscout sink ran 20–35 min behind for most of a 4 h 23 min run (55 min across an outage), with no error shown to followers. It never reached a Nightscout release: 15.0.8 pins `v0.0.13`, and `0.1.0` carries the fix | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-23 in connector `dev` via connector PR #79 (merge `977da8a`: `f6359b4`, `1d2ebc8`, `de3cee1`); connector: released in nightscout-connect `0.1.0` (npm, 2026-09-24); Nightscout `dev` pins `0.1.0` exactly via PR #8762 (merge `153e5658`), and pinned `0.1.0-dev.3` via PR #8759 (merge `feafa533`) before that. Never in a Nightscout release: 15.0.8 pins `v0.0.13`. **Reproduced** 2026-09-23 by a lab soak; the one-variable control (profiles excluded with `CONNECT_SOURCE_COLLECTIONS=entries,treatments,devicestatus`) polls a steady 5 min, and `v0.0.13` and `234d47c` stay current ([evidence](../../60-research/remedial/connector-0.1.0-dev.2-soak-2026-09-23.md)). The fix was lab-run as `9dbef9e` (`lib/` identical to `de3cee1`) for 80 min and for 46 min against the 15.0.9 candidate sinks ([evidence](../../60-research/remedial/connector-profile-sync.md)) |
| **BF-109** | On #8758, an API v3 **DELETE or PUT by identifier writes the v1 record when a v1/v3 pair exists**, and GET still shows the v3 copy. The pair is what a v3 PUT on a string-`_id` v1 record left on every release before #8758: `{_id: X}` plus `{_id: ObjectId, identifier: X}`. `filterForOne` gains `_id` branches; reads sort `identifier: -1` and return the v3 copy, but `replaceOne`/`updateOne`/`deleteOne` do not sort and take the v1 record. DELETE answers 200, marks the v1 record invalid, and GET keeps returning the v3 copy as valid; PUT replaces the v1 record and leaves two documents with `identifier: X` | #8758 `6d120fa2` `lib/api3/storage/mongoCollection/utils.js` `filterForOne` / `identifyingFilter`, used by `modify.js` | **medium** — pre-release; the delete looks done and the record stays; AndroidAPS 4.x addresses treatments this way. Not on 15.0.8 or `dev`, where the same requests hit the v3 copy | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `a2c7eb39`); found 2026-09-24 in the #8758 review (queue BFQ-109). **Reproduced**: probe P-ID-10, hex and non-hex identifiers, on `v15.0.8`, `dev` `ddd9b600` and `6d120fa2`; reverting only `utils.js` on `6d120fa2` restores `dev`'s P-ID-10 cells and loses #8758's P-ID-2 fix, so both come from the same lines ([lab](../../../tools/lab/object-id/results/object-id-2026-09-24.md)) |
| **BF-110** | On #8758, **deleting a record by its hex id also deletes its twin**: where a string record and the ObjectId copy a PUT on 15.0.8 or earlier added beside it both exist, `find[_id]` returns both and v1 `DELETE /treatments/<hex>` and websocket `dbRemove` remove both. #8758's own user advice, "If you see an old copy beside the one you edited, you can now delete it", removes the edited copy too. Editing the record merges the pair into one | #8758 `6d120fa2` `lib/server/object-id-forms.js` `matchEitherForm` via `query.js`, `treatments.js` `remove`, `websocket.js` `dbRemove` | **medium** — pre-release; the copy with the user's edit is lost with the stale one, through the careportal, the web UI's Remove and oref0's `ns-dedupe-treatments.sh`. How many twins exist in real data is not known (queue OID-PREVALENCE) | **decided 2026-09-24 (maintainer): behaviour kept** — a delete by hex removes both copies, as #8758's body already says ("Deleting such a record now removes it, including a copy left by an earlier edit"). No code change; the body's advice "you can now delete it" is to be reworded to "edit either one" (queue BFQ-110). Found 2026-09-24 in the #8758 review. **Reproduced**: probe P-ID-7 on all three builds; 15.0.8 and `dev` leave one record, `6d120fa2` leaves none; v3 DELETE is unaffected ([lab](../../../tools/lab/object-id/results/object-id-2026-09-24.md)) |
| **BF-113** | On #8758, `idForms` **accepts any 12-character string**, although its comment says anything but an ObjectId or a 24-hex string throws: driver 5.9's `new ObjectId('abcdefghijkl')` succeeds, so `idForms` returns that ObjectId, its hex and the string. `profile.save` and the food, activity and profile `remove` pass non-hex ids to it without the `isHexId` guard `staleStringForms` has, so a 12-character id would upsert and delete by forms it does not name | #8758 `6d120fa2` `lib/server/object-id-forms.js` `idForms`, `lib/server/profile.js` `save`, `food.js`/`activity.js`/`profile.js` `remove` | **low** — pre-release; the v1 routes refuse non-hex ids, so only in-process callers (the connector's internal output) reach it | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `dd2cf8f1`); found 2026-09-24 in the #8758 review (queue BFQ-113). **Reproduced** at the helper: `idForms('abcdefghijkl')` returns three forms on `6d120fa2` instead of throwing; the effect through `profile.save` and `remove` is read, not run |
| **BF-116** | On #8758, a **devicestatus POST that re-sends a status under the `_id` it is stored with answers 500, and every new status after it in the same POST is lost**. #8758 stores a 24-hex `_id` as an ObjectId, so a re-send now collides with the stored record; the insert is ordered, so it stops at the collision. 15.0.8 stored the re-send as a second, string copy and the rest of the batch | #8758 `ab7b22d6` `lib/server/devicestatus.js` `create` (`storeIdsAsObjectIds`, `insertMany` ordered) | **medium** — pre-release; loop status silently missing for a client that re-sends; a client that retries on 500 re-sends statuses already stored. No AID uploader in the corpus sends a devicestatus `_id` (Loop, Trio and AndroidAPS send none; corrected 2026-10-17, this said Loop sends `identifier`: NightscoutKit `4ec9fd12` `Models/DeviceStatus.swift:60-61` writes `identifier` only if set, and Loop's NightscoutService builds the status without it, `StoredDosingDecision.swift:149`; [consumer-impact survey](../../../reports/consumer-impact-15.0.9/clients-8758.md), Loop row (a)); a restore or echo tool would | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `c3a34bac`); found 2026-09-25 in the #8758 freeze pass (queue BFQ-116). **Reproduced** (corpus Q2b; ablation of `devicestatus.js` to `dev` restores 15.0.8's cells); the same 500 and loss already happen on 15.0.8 when the stored copy is a string |
| **BF-130** | On #8758, a **treatments POST batch can answer 200 and lose one of its items**. Where a treatment is stored with a string `_id` X, a batch `[{_id: X, …edit}, {no _id, same created_at and eventType}]` upserts the first by the ObjectId X (a new document), the second matches the string X copy by `created_at` + `eventType` and replaces it, and the batch's trailing delete of X's string forms then removes that document, which now holds the second item. 15.0.8 keeps both items | #8758 `ab7b22d6` `lib/server/treatments.js` `create` (batch path: `withStaleStringsRemoved` appends one `deleteMany` after all the `replaceOne`s) | **medium** — pre-release; a silent drop behind a 200; narrow reach (a string-stored treatment, and a batch that also carries a record deduplicated onto it by time and type). No corpus client is known to send that batch | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `6c3ccce6`); found 2026-09-25 in the #8758 freeze pass (queue BFQ-130). **Reproduced** by the review on 15.0.8 and `ab7b22d6`, and by the new test on `cb7d4110` (the second item lost); green on `6c3ccce6`, and removing the fix's index map fails two tests |
| **BF-131** | On #8758, **a record deleted by its `_id` through API v1 stays in the server's in-memory cache**: `DELETE /api/v1/{entries,treatments,devicestatus}/<id>` answers 200 and removes the document from MongoDB, but unfiltered reads (`entries.json?count=…`, `treatments.json?count=…`, `devicestatus.json?count=…`) and a newly opened web page keep being given it until the server restarts or the record leaves the cache window. `remove()` reports `opts.find._id` to the cache as the id removed, and #8758's `query_for` rewrites that value in place into an either-form filter, which no cached record equals. Websocket `dbRemove` of both copies of an id stored twice left one copy cached as well | #8758 `ab7b22d6` `lib/server/{entries,treatments,devicestatus}.js` `remove`, `lib/server/object-id-forms.js` `matchEitherForm` (in-place rewrite), `lib/server/websocket.js` `dbRemove`, `lib/server/cache.js` `removeFromArray` (first match only) | **high** — pre-release; a treatment deleted because it was a mistake (a bolus or carbs entry) keeps being shown on newly opened pages and to unfiltered API readers, and insulin and carbs on board computed from the cache can include it. 15.0.8 and `dev` `4f705217` remove it | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-25 (PR #8758, merge `4d9ecc3b`, head `f1e8398b`; fix `e9dbb1fb`); found 2026-09-25 by the 15.0.9 A/B soak (queue BFQ-131). **Reproduced**: `tools/lab/rc-soak/probe-deleted-entry.js` exits 1 on `ab7b22d6` and 0 on `92d08342` and `4f705217`; an ablation of `entries.remove` alone (`f76e6fd5`) exits 0; `tests/cache.remove-by-id.test.js` (6 cache cases) and one websocket case fail on `6c3ccce6` with the record still cached, and pass on `e9dbb1fb` |
| **BF-132** | On #8730 (the Crowdin translation sync opened 2026-09-21), **translations that dev corrected are put back**: Traditional Chinese **"ml" becomes 克 (grams) instead of 毫升 (millilitres)**, so a volume is shown as a weight, and "Carbs" loses its full form; Swedish "Days with food" reverts to English; a Russian status line loses its values' wording. Crowdin still holds the older strings, so the sync undoes dev's `9f249815` ("preserve existing Chinese and Swedish translations") | #8730 `f99c0e54` `translations/zh_TW.json`, `sv_SE.json`, `ru_RU.json`; dev `ecb63223` is correct | **safety-visible** — a wrong unit label in a diabetes UI for Traditional Chinese users; bounded to that language's display, no stored value changes | **merged 2026-10-26** (PR #8730, head `2b32fe67`, merge `89b7ebdd` at 15:31:40Z): the merged head does not revert `dev`'s corrected strings; every line it removes from `translations/` is an English placeholder it replaces with a translation, and `zh_TW` `ml` is 毫升 on `dev` (read from `git diff 89b7ebdd^1 89b7ebdd -- translations`). **open, found 2026-09-25** in the release-candidate pre-flight (tree `dd51bb8a`, 4 language tests fail in all six cells; dev passes them). **Reproduced**: `tests/language.test.js` on the merge, and read from the two JSON files. Not on dev or 15.0.8 |
| **BF-140** | On `dev` after #8758, **API v3 DELETE answers 404 for a record that API v3 GET returns**, when the record was stored through API v1 with an `identifier` of `null` or `""`. v3 reads show such a record with its `_id` as its identifier (`normalizeDoc` fills any falsy identifier), and GET finds it by `_id`; but the delete filter (`filterForEveryForm`) allows the `_id` fallback only when `identifier` is absent. So soft and permanent DELETE find nothing, the record stays valid, and after #8775 it keeps counting on the site (COB 30 g before and after an AndroidAPS-style v3 delete). Treatments and entries alike | `lib/api3/storage/mongoCollection/utils.js` `filterForEveryForm` (the absent-only fallback came with #8758's `cb7d4110`, for BF-117) against `normalizeDoc`; `lib/api3/generic/delete/operation.js` | **medium** — pre-release; a delete the client sees refused while the record keeps counting in COB/IOB; narrow reach: v1 treatments accept only a string or `null` identifier, and no client in the corpus sends `null` or `""` (AndroidAPS omits a null identifier; Nocturne write-back could send one only for a record without an id) | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8778 by AndyLow91, an outside contributor, merge `aa1111b2`, head `18141136`, fix `15f01f33`); not a programme branch. Present on `dev` from #8758's merge `4d9ecc3b` (2026-09-25) to `aa1111b2`; not on `v15.0.8`, whose delete used `filterForOne`. **Reproduced** 2026-09-26 ([probe](../../../tools/lab/triage-2026-09/api3-empty-identifier-delete.js), Node 22.23.2, MongoDB 7.0.43): exit 1 on `750801a9` (null and `""`: GET 200, soft and permanent DELETE 404, v1 still lists it, COB 30 → 30), exit 0 on `92d08342`, `aa1111b2` and `ff93fa94`; #8778's tests fail 14 of 31 on `750801a9` |
| **BF-141** | On `dev` after #8780 (BF-121), **the same API v1 treatment POSTed twice with `identifier: ""` is stored twice**. The fallback key treats `""` as no identity on the incoming write but matched a stored record without identity only where `syncIdentifier`, `id`, `uuid`, `NSCLIENT_ID` and `identifier` were `null` or absent, so a record stored with any of them as `""` was never matched by its re-send. The websocket `dbAdd` exact match uses the same helper and had the same gap (hidden by its similar match when the amounts are equal) | `lib/server/treatment-fallback-key.js` `fallbackQuery` (the no-identity clause), used by `lib/server/treatments.js` `upsertQueryFor` and `lib/server/websocket.js` `processSingleDbAdd` | **low** — pre-release; a duplicate treatment (double-counted carbs or insulin) from a client that sends an empty identity; no corpus client is known to send `""` | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 through PR #8781 by AndyLow91, an outside contributor (merge `ce7d754a`, fix `a28fcecb`), which also excludes array values from the no-identity clause (`$not: {$type: 'array'}`). Our PR #8782 (`bf/fallback-key-empty-identifier` `aaf67785`) was closed as superseded on 2026-09-26: all 89 tests of its `tests/api.same-time-treatments.test.js` pass on `ce7d754a` without its change. Present on `dev` from #8780's merge `ff93fa94` to `ce7d754a`; not on `v15.0.8`. **Reproduced** 2026-09-26 ([probe](../../../tools/lab/triage-2026-09/api3-empty-identifier-delete.js) re-send arm, Node 22.23.2, MongoDB 7.0.43): `""` stored 2 on `ff93fa94`, 1 on `92d08342` and on `aaf67785`; 29 new tests fail on `ff93fa94` |
| **BF-143** | On `dev` after #8780 (BF-121) on top of #8775 (BF-122), **an identical API v1 treatment re-POST without identity rewrites the stored record's `srvCreated`** to the time of the re-send (single POST and batch alike). #8775's replacement pre-read (`carryForReplace`) matches the stored documents against each write's filter in memory, and its `sameValue` treated a filter value `null` as not equal to an absent field; #8780's fallback key filters the five identity fields with `{$eq: null}`, which MongoDB matches against an absent field. So the pre-read found no stored record, `carry` stamped `srvCreated` as for an insert, and `replaceOne` then matched the stored record and kept its `_id` | `lib/server/srv-dates.js` `sameValue`/`matches` (from #8775 `1157a8de`) against `lib/server/treatment-fallback-key.js` `fallbackQuery` (from #8780 `ff93fa94`); reached through `lib/server/treatments.js` `upsert` and the batch path | **low** — pre-release; the record, its `_id` and its amounts are unchanged and `srvModified` moves as for any update; only the creation time the server reports moves. AndroidAPS maps `srvCreated` into its model (read; no use of it found) | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8781 by AndyLow91, an outside contributor, merge `ce7d754a`, fix `a28fcecb`). **Introduced by #8780's merge `ff93fa94`** (not by #8775 alone: `aa1111b2`, which has #8775 and not #8780, keeps `srvCreated`); not on `v15.0.8`, which writes no `srvCreated` on v1. **Reproduced** 2026-09-26 ([probe](../../../tools/lab/triage-2026-09/retry-keeps-srvcreated.js), Node 22.23.2, MongoDB 7.0.43): on `ff93fa94` the four no-identity v1 re-POST arms (single, one-item array, two-item array, carbs + insulin) move `srvCreated` by 30-41 ms, one record and `_id` kept; uuid and identifier re-POSTs, v1 PUT and socket `dbAdd` keep it; `aa1111b2` and `ce7d754a` keep it in every arm |
| **BF-144** | On `dev` after #8775 (BF-122), **API v3 history can miss a record written after a restart**. The shared server clock (`srv-dates` `next()`) never returns the same value twice, so a large v1 batch stamps `srvModified` up to one millisecond per document ahead of wall time; a reader that pages history to the end holds a cursor that far ahead. The clock lived only in the process: after a restart it began again from wall time, so a new write got a `srvModified` below the reader's cursor, and history (`srvModified > cursor`) never returned it. AndroidAPS pages this way | `lib/server/srv-dates.js` `next()` (from #8775 `1157a8de`), used by v1 writes and API v3 create/update/patch/delete | **medium** — pre-release; a record written after a restart that follows a large import is never delivered to a history-syncing client (AndroidAPS NSClientV3) until later writes pass the cursor; the window is the clock lead (about 26 s for 30,000 entries here) | **released `15.0.9`** (2026-10-21, tag `v15.0.9`, master `c6a0d8ed`); merged 2026-09-26 (PR #8781 by AndyLow91, an outside contributor, merge `ce7d754a`, fix `a28fcecb`): boot restores the clock from the latest numeric `srvModified` across the six v3 collections before any writer starts. **Introduced by #8775's merge `1157a8de`**; not on `v15.0.8`, whose v1 writes carry no `srvModified` (so they are not in history at all, BF-122) and whose v3 writes take wall time. **Reproduced** 2026-09-26 ([probe](../../../tools/lab/triage-2026-09/history-clock-restart.js), 30,000 v1 entries, Node 22.23.2, MongoDB 7.0.43): clock lead 25.2-26.4 s; after reading 30 pages and restarting, the v3 and v1 writes land 23.5-24.8 s below the cursor and history returns 0 records on `ff93fa94` and `aa1111b2`; on `ce7d754a` they land at cursor + 1 and + 2 and history returns both **Correction 2026-10-25:** `v15.0.8`'s v1 entries writes carry no `srvModified` only when the client sends none; a client-sent `srvModified` is stored verbatim (measured on `92d08342`), which is how BF-181's pinned clock reaches an upgraded `dev` |
| **BF-176** | **On cut 1 (#8828), a production install stops at boot when `IMPORT_CONFIG` is set: `Cannot find module 'axios'`. Server code also loads `lodash`, which is not declared at all.** `lib/server/bootevent.js` `augmentSettings` loads `axios` only when `IMPORT_CONFIG` is set, and `package.json` declares `axios` only under `devDependencies`. On `v15.0.9` and `dev` a production install still has it, because `minimed-connect-to-nightscout` depends on it and npm hoists that 0.34.0 copy to `node_modules/axios`. Cut 1 removes the MiniMed bridge, its lockfile marks `node_modules/axios` `dev: true`, and `npm ci --omit=dev` and the Dockerfile's `npm prune --omit=dev --omit=optional` leave no top-level `axios`. `lib/utils.js` requires `lodash/escape`; `lodash` 4.18.1 is supplied transitively (by `node-cache` and `jsonwebtoken` on all three refs), so nothing fails from it today. Kind (b), a defect in a release-train cut | `lib/server/bootevent.js:114` (`require('axios')` in `augmentSettings`) and `package.json` `devDependencies` on `806ff2f0` (#8828 head); `bootevent.js:140` on `v15.0.9` `c6a0d8ed` and `dev` `04d435eb`, where the hoisted copy hides it; `lib/utils.js:92` (`lodash/escape`) on all three | **medium** — pre-release; a site that sets `IMPORT_CONFIG` and installs the production way (Docker image, Azure's `npm install --production`, any `--omit=dev`) does not start on 16.0.0 as cut 1 stands; sites without `IMPORT_CONFIG` are unaffected | **merged 2026-10-25** (PR #8834, head `f3d73f43`, merge `93f152bd` at 17:44:48Z; not in any release): `dev` no longer has the boot crash. The window on `dev` was `eb72a1d3` (16:29:06Z) to `93f152bd`, and `dev`'s Docker image was published in between (push run 40211895500, *Publish to Docker Hub* 17:14:58Z to 17:15:18Z), so that image carries the crash; the next `dev` image, from `93f152bd` (run 40217943528, 17:53:31Z), does not. Fixed 2026-10-22 on local branch `bf/axios-runtime-dependency` `43ed462a` (one commit on `dev` `04d435eb`, not pushed; to go to `dev` as its own PR, which #8828 takes in its next catch-up: `axios` moves to `dependencies` at `^0.34.0` and `lodash` is declared as `4.18.1`, matching its override; 5 tests in `tests/dependency-axios.test.js` that fail without the declarations; full suite 3574/4/0). Cut 2 already moves `axios` (`d660e272`). **Reproduced** 2026-10-22 on `806ff2f0`; does not reproduce on `v15.0.9` (detail below). **2026-10-25: the exposure moved from cut 1 only to `dev` and the 16.0.0 line**: #8828 merged into `dev` as `eb72a1d3` before this fix; **reproduced** on `eb72a1d3` (exit 1 at `bootevent.js:114` with `IMPORT_CONFIG` set, under `npm ci --omit=dev` and the Dockerfile's commands); `dev`'s push CI published its Docker image (run 40211895500). No release carries it. The branch is now `f3d73f43` (merged with `eb72a1d3`), where every arm boots, pushed by the maintainer on 2026-10-25 as PR #8834 to `dev`. Queue `BFQ-176` |
| **BF-177** | **A glucose distribution report test added on 2026-10-25 fails on any machine outside UTC, because its stand-in for the profile's time zone uses the machine's zone.** `tests/glucosedistribution.test.js` "includes the first selected interval when earlier hours are excluded" builds 288 readings from 00:00Z and selects hour 1; the report keeps a reading when `profile.applyTimezone(moment(r.displayTime)).hour()` is selected, and the test's stub `applyTimezone` returns `moment(value)` in the machine's local zone. In America/Los_Angeles hour 1 is 09:00Z, so the mean is 213.5 where the test expects 117.5. The report itself applies the profile's time zone (`lib/profilefunctions.js` `applyTimezone`: `mom.tz(tz)` or a fixed offset), and the viewer's own zone only when the profile has none, which is how the hour filter is meant to work | `tests/glucosedistribution.test.js:116` (added in `ba5f7f4b`, the head of #8812) on `dev` `eb72a1d3`; the report's filter at `lib/report_plugins/glucosedistribution.js:251-252` | **low** — test only: `npm test` fails on a developer machine outside UTC; GitHub CI runs in UTC and passes. Nothing an operator runs is affected | **merged 2026-10-25** (PR #8838, commit `89d19b5b`, merge `2bc298b9` at 19:42:01Z; test only): the stand-in is a UTC profile, and two new cases run the report with a named profile zone, 213.5 for America/Los_Angeles, so the report is right and the test was wrong, **verified by running it** (the PR's runs, 8 passing in four zones). Found 2026-10-25 from the dependency refresh session's run on `dev` `eb72a1d3` (Node 24.22.1, MongoDB 7.0.43): passes with `TZ=UTC`, fails with `TZ=America/Los_Angeles`, "expected '213.5' to be '117.5'" (**reproduced** by that session). That the report is right and only the test is wrong is **read-derived** from the code, not run. Fix, **UNVERIFIED**: build the readings in the zone the stub uses, or make the stub apply a fixed zone. Queue `BFQ-177` |
| **BF-178** | **A browser test of the legacy reports hangs in hosted CI, almost always in Firefox (about one Firefox job in fourteen), and the extra wait added for it on 2026-10-25 cannot help, because the requests stop rather than slow down.** `tests/browser/legacy-reports.test.js` "should produce some html" refreshes the report three times. In the 109 completed CI runs from 2026-10-19 to 2026-10-25 it failed in 11 of 150 Firefox browser jobs, all on the third refresh (the treatments tab), which took 255–472 ms in seven sampled passing Firefox jobs; in 1 of 147 WebKit jobs, on a later refresh; and in none of 148 Chromium jobs. At the limit, 1–12 report requests were still open, with no browser error and no failed request. Separately, the shared fixture's route handler (`tests/browser/fixture.js` `withPage`) leaves a request pending forever, with no error anywhere, when `route.fetch` throws, which a planted unanswered response shows produces the same signature | `tests/browser/legacy-reports.test.js` `idle` (the 30-second wait from `12154df9`) and `tests/browser/fixture.js` `withPage` route handler, on `dev` `2bc298b9`; added with the jsdom retirement (`4b483865`, 2026-09-05) | **low** — test only: red CI on `dev` and on PRs, which teaches people to re-run and ignore red. Nothing an operator runs is affected | **open, found 2026-10-25**; cause **not found**. Hosted failures and rates **measured** from the Actions logs; no local reproduction in 51 Firefox runs (single, six in parallel, three full suites; Playwright 1.63.0). Two causes ruled out by running: Firefox's HTTP cache (every refresh sends all of its ~100 requests to the server) and a server keep-alive race (1–7 s idle timeouts, 15 runs). Request-stage trace and route-error abort on local `test/browser-request-stage-trace` `99627097` over `dev` `2bc298b9`, **not pushed**; red control: a planted unanswered response is reported as a `route.fetch` timeout at the routed stage. Queue `BFQ-178` |
| **BF-179** | **On `dev` after cut 2 (#8837), a production install fails: `postinstall` still runs `webpack`, which is now a devDependency.** `package.json`'s `postinstall` runs `webpack --mode production --config webpack/webpack.config.js && npm run-script post-generate-keys` with no guard. Cut 2 moved `webpack` and its loaders to `devDependencies`, so an install that leaves out development packages has no `webpack` when the script runs. Kind (b), a defect in a release-train cut | `package.json:47` (`postinstall`) and `devDependencies` on `dev` `b29f1bf7`; `v15.0.9` `c6a0d8ed` has the same `postinstall` with `webpack` under `dependencies` | **medium** — pre-release; any host that installs with `NODE_ENV=production`, `NPM_CONFIG_PRODUCTION=true` or `--omit=dev` cannot install `dev`. The first-party `Dockerfile` and `bin/azure-deploy.sh` install with development packages and prune afterwards (`npm ci --include=dev`, then `npm prune --omit=dev --ignore-scripts`; read), so they are not affected | **merged 2026-10-26** (PR #8844, cut 3, commit `200c1361`, merge `ad05e140` at 10:59:10Z; not in any release). **fixed 2026-10-25** on local branch `bf/179-omit-dev-install` `1cf70838` (one commit on `dev` `b29f1bf7`); cherry-picked onto cut 3 as `200c1361` and **in PR #8844 to `dev`** (session -f8's cut 3, `chore/compose-mongodb6`, 2026-10-25): `postinstall` runs `bin/postinstall.js`, which builds as before when the build tools are installed, keeps an already-built bundle with a warning when they are not, and otherwise exits 1 naming the fix (`npm ci --include=dev`, then `npm prune --omit=dev --ignore-scripts`). History: found 2026-10-25. **Reproduced** (Node v22.23.4): `npm ci --omit=dev` on `dev` `b29f1bf7` exits 127 with `sh: 1: webpack: not found`; the same command on `v15.0.9` `c6a0d8ed` exits 0 (control). Not in any release. Queue `BFQ-179` |
| **BF-182** | **On cut 3 (driver 7), boot against MongoDB 4.2 or older retries forever, with no HTTP server and no boot error page.** Driver 7 refuses servers below 4.4 and reports it as a `MongoServerSelectionError` ("… requires at least 9 (MongoDB 4.4)"). `isRetryableConnectionError` treats every `MongoServerSelectionError` except an authentication failure as retryable, so the connect loop backs off and retries indefinitely, and the only signal is the repeated retry line in the log. Kind (b), a defect in a release-train cut | `lib/storage/mongo-storage.js:48` (`isRetryableConnectionError`) on cut 3 `chore/compose-mongodb6` `ebb690cf` and `-f8`'s `wip/cut3-onto-16.0.0` `72c156fb` (driver 7.7.0); not on `dev` `b29f1bf7` (driver 5.9.2) | **high** — pre-release; a site on MongoDB 4.2 or older that upgrades to a release carrying cut 3 as it stands serves nothing: uploads fail, followers see no data, server alarms do not start, and only the host log says why | **merged 2026-10-26** (PR #8844, cut 3, commit `8f238fc5`, merge `ad05e140` at 10:59:10Z; driver 7 and the boot error page reached `dev` together; not in any release). **open, found 2026-10-25** (defaults-calendar lane, its C3-2). **Reproduced**: `mongo-storage.js` `init()` on `wip/cut3-onto-16.0.0` `72c156fb` against `mongo:4.2` (4.2.24) had not resolved after 45 s and was still retrying; the same code against `mongo:4.4` (4.4.24) connected in 28 ms; driver 5.9.2 (`dev`) against 4.2.24 connected in 32 ms. The maintainer asked for confirmation that compatibility with MongoDB 3.6 to 4.4 holds; a driver × server matrix is running, and this entry claims only 4.2.24 and 4.4.24. A fatal boot-error path is in progress by `-f8`'s cut 3 agent (`wip/cut3-onto-16.0.0` `99fa8b1e`, local, not pushed, not checked here). Queue `BFQ-182` **2026-10-25, matrix:** [MongoDB server matrix](../../60-research/modernization/mongodb-server-compat-matrix-2026-10-25.md): driver 7.7.0 refuses 3.6.23, 4.0.28 and 4.2.24 and passes the integration tier (2013/0/1) on 4.4.24 to 8.0.34; with the fix (`7b636ce6` on `wip/cut3-onto-16.0.0`, the rebased form of `99fa8b1e`) the refused servers get the boot error page (HTTP 500 at 32 to 50 s, process alive, no retry loop). **Decision 2026-10-25 (maintainer):** driver 7 in 16.0.0, MongoDB 4.4 or newer required to start. **2026-10-25: fix `8f238fc5` in PR #8844 to `dev`** (session -f8's cut 3, `chore/compose-mongodb6`, head `200c1361`). |
| **BF-185** | **The stress test tier leaves 10 `devicestatus` documents in the shared test database, so API v3 search tests that run after it, with no file in between that drops the database, find 20 documents where they expect 10.** The polluter is the stress tier; the victim is `tests/api3.search.test.js`, which assumed empty collections. The tier map's shuffled smoke sample exposes it | the stress tier files listed in `tests/tiers.json` (polluter) and `tests/api3.search.test.js` `before()` (victim), on `dev` `b29f1bf7` | **low** — test only: a red `test:smoke` or full local run depending on file order. Nothing an operator runs is affected | **merged 2026-10-26** (PR #8843, commits `b9b5ef29` and `57717695`, merge `720e60de` at 05:20:27Z; test only). **fixed 2026-10-25**, both sides, in PR #8843 to `dev` (session -b7's CI matrix PR, head `57717695`, awaiting review): victim `b9b5ef29` (`api3.search`'s `before()` empties devicestatus, entries, food, profile, settings and treatments; after the stress tier it passes 151) and polluter `57717695` (`concurrent-writes.test.js`'s "AAPS Sync Catch-up Simulation" `afterEach` removed only Correction Bolus treatments, leaving its devicestatus and entries records, and `XX_clean` never wiped devicestatus; both now clean up, and on MongoDB 7.0 the stress tier leaves devicestatus, entries and treatments at 0, where it left 10 devicestatus and 110 entries before). History: found 2026-10-25. **Reproduced** on `dev` `b29f1bf7` (MongoDB 8.0.34): `test:stress` then `api3.search` gives 28 failing, "expected 20 to be 10"; a `test:smoke` sample (seed 471535186) gave 33 failing, all in `api3.search`; again by session -b7 on MongoDB 7.0. The shuffle found other polluters of the same victim (`storage.shape-handling` among them). Queue `BFQ-185` |
| **BF-189** | **`tests/security.test.js` (API_SECRET) fails depending on which test files ran before it.** In a 38-file `test:affected` selection, "API_SECRET should fail when unauthorized" and "should work fine set" fail with `expected 401 to be 'ok'`; the file passes when run on its own | `tests/security.test.js:110` on `dev` `b29f1bf7` | **low** — test only: a red local run depending on file order; nothing an operator runs is affected | **open, found 2026-10-25** by session f4's cut-fixes lane. **Reproduced** in the BF-183 lane's selection (`test:affected --since official/dev --depth 4`) with the branch and with `dev`'s `storageSocket.js` alike (2 failing each time); passes alone. The polluter is not identified. Queue `BFQ-189` |
| **BF-192** | **The browser test of the populated reports page measured a drawn report against an empty-form heap ceiling (a test-measurement blind spot, not a product regression):** on `dev` `428b20b7`, `tests/browser/page-populated.test.js` "initializes populated reports and bounds retained V8 heap" failed with "reports: retained heap ~6.19 MB exceeds 4850000". Since #8542 the reports page draws its first report (AGP plus seven daily charts, 576 readings) as soon as the profile loads, so the test measured a drawn report, not an empty form | `tests/browser/page-populated.test.js` on `dev` `428b20b7`, after #8542 (reports-agp) | **low** — pre-release, test only: the browser tier was red on `dev`, cut 3 and cut 4; the page retains less than before after one or more Shows | **merged 2026-10-26** (PR #8843, commit `0a33b7c7`, merge `720e60de` at 05:20:27Z; test only). **fixed 2026-10-25** as `0a33b7c7` (session -b7), folded into **PR #8843** by the maintainer, pending push by the maintainer: the test waits for the first report (an svg under `#pluginchartplaceholders` and an empty `#info`), and the reports ceiling goes 4,850,000 → 6,800,000 bytes = 1.097 × the maximum of 7 samples (6,181,516–6,197,116), recorded in `docs/test-specs/page-bundles.md`. **Corrected 2026-10-25 by session -b7:** not a product regression. **Measured** (retained heap, before #8542 → after): loaded 4.43 → 6.19 MB; after one Show 9.24 → 7.18 MB; after five Shows 9.93 → 7.46 MB. Open note: both revisions grow slowly with repeated Shows (~170 KB per run before, ~70 KB per run after). History: found 2026-10-25 by session f4's lanes (Node 22.23.4: 6192136 and 6189568 bytes) and session -f8 (Node 24.22.1: `b29f1bf7` ~4.45 MB, `428b20b7` ~6.20 MB, cut 3 `12d1f645` ~5.94 MB, cut 4 `99b6f68b` likewise). `dev`'s CI did not show it: browser CI ran zero tests from #8839 until the runner fix `e767ce4e` in #8843. Not in any release. Queue `BFQ-192` |
| **BF-201** | **`npm run dev`'s nodemon watches nearly the whole repository, 1,502 Linux file watches, enough to help exhaust the per-user limit.** The configuration ignored only tests, node_modules and bin. On 2026-10-26 `tests/development-watch.test.js` failed with `ENOSPC: System limit for number of file watchers reached`, the per-user inotify limit, not a full disk | `package.json` `nodemonConfig` on `dev` `2dc0c1bc` (the same on `v15.0.9`) | **low** — developer tooling only: `npm start` and the Docker image never run nodemon | **merged 2026-10-27** (PR #8866, head `f6884342`, merge `b84871d7` at 19:42:55Z). Earlier: **in review 2026-10-27** in **PR #8866** (`5d9f84b5`, added to #8867 at the maintainer's request and #8867 merged into #8866 as `7a96b912`; prepared as `426d2835` by session -e4 at the maintainer's request through session -a7): nodemon watches `lib`, `views`, `translations`, `webpack` and `package.json`, the paths the server loads. **Measured** at `dev` `2dc0c1bc` from `/proc/<pid>/fdinfo`: 1,502 → 385 watches (`lib` and `views` alone 345; `node --watch-path` scoped the same way 346). The watch test passes; with the old configuration and the new expectations it fails at `docs/unlisted.js`. nodemon is kept (M24 addendum, `docs/test-specs/development-watch.md`). Queue `BFQ-201` |
| **BF-202** | **CI's MongoDB 8.0 jobs fail when GitHub runs them on a host with Linux 6.19 or newer, because MongoDB 8.0 refuses to start there.** MongoDB logs `MongoDB cannot start: Linux kernel versions 6.19 and newer has a known incompatibility with this version of MongoDB` (SERVER-121912, no fix version). Only some hosted runners have that kernel, so the jobs fail by chance: before the wait step, as hundreds of before-all hook timeouts over about 47 minutes | `.github/workflows/main.yml`: Run Tests (22.23.4, 8.0) and Maintained MongoDB (26, 8.0.29), runner image `ubuntu-24.04` 20261025.353 | **low** — CI only: a red job on an unrelated change, re-run to pass. Operators on MongoDB 8.0 are affected by the same MongoDB defect on such a kernel, independently of Nightscout | **mitigation merged 2026-10-27** (PR #8866, head `f6884342`, merge `b84871d7` at 19:42:55Z); the MongoDB defect itself stays open upstream. Found 2026-10-27 by session -e4. **Seen:** #8866's run 40532337252 (Maintained MongoDB, 212 failing, 2519 passing; no MongoDB log); #8867's run 40557880084 (Run Tests (22.23.4, 8.0), the MongoDB log above, while 8.0.29 in the same run started); #8866's run 40566855699 (both 8.0 jobs over 9 minutes in Run Tests against about 2¼ and 6 normally; cancelled by the next push). **Diagnosis aid** in PR #8866: `tools/wait-for-mongodb.js` fails within about 90 s with the container log, and prints the runner's kernel on success and failure (`e0cfbd0c`). **Kernel readings** (run 40569101512): both 8.0 jobs on `7.0.0-1017-azure` refused to start, 8.0.29 included; the 5.0 and 6.0 jobs on `6.17.0-1022-azure` passed. `ubuntu-24.04` image 20261026.354 moves the kernel 6.17 → 7.0. **Mitigated 2026-10-27** in PR #8866 as `f6884342`: the MongoDB 8.0 jobs run on `ubuntu-22.04` (Linux 6.8); on run 40569981396 both passed on `6.8.0-1064-azure` (Maintained MongoDB 4483 passing, 0 failing, 3 pending; Run Tests (22.23.4, 8.0) 2328 passing, 1 pending). Revisit when the runners' kernel is 7.0.14 or newer, or MongoDB supports 6.19+, and before `ubuntu-22.04` is retired. No supported MongoDB flag bypasses the check (MongoDB forum, 2026-03-31; the `GLIBC_TUNABLES` workaround is undocumented and reported not to help). Queue `BFQ-202` |
| **BF-203** | **An editor opening a cgm-remote-monitor file in a checkout inside a larger workspace watches every sibling worktree: 450,689 Linux file watches and 1.4 GB.** With no project file, the editor's TypeScript server puts the file in an inferred project at the workspace root. The per-user inotify limit was 65,536, so one such editor could exhaust it, as on 2026-10-26 (`tests/development-watch.test.js`, `ENOSPC`) | no `jsconfig.json` or `tsconfig.json` in `cgm-remote-monitor` on `dev` `7abe1cf6` (nor on `v15.0.9`) | **low** — developer tooling only: nothing the server, build or tests read | **merged 2026-10-27** to `dev` as `dcf20bfb` (**#8871**, 22:51:12Z, head `57f1d37c`). It was opened by the maintainer at 22:21:20Z, head `f28d40bb`; the maintainer's draft `e737d310` through session -a7, re-measured by session -e4): an 8-line `jsconfig.json` scoped by `exclude`. **Measured** with tsserver 5.9.3 started as an editor starts it, opening `lib/server/app.js`: 450,689 → 2,007 watches, 1.4 GB → 358 MB. A config at the alignment root or `externals/work` does not help (-a7). `npm test` 4700 passing, 0 failing, 3 pending. The editor-side companion of BF-201. Queue `BFQ-203` |
| **BF-225** | **A socket `dbAdd` re-send of a treatment that carries no `identifier` stores a second treatment when the stored one has an `identifier`.** An identical body with no `_id` or `identifier` re-sent over the socket after an API v3 create goes from 1 record to 2; with a UUID `_id` created over v1 or in-process, the socket copy lands under a string `_id`. These are the socket re-send cases that #8877 changed from one record to two: `treatments x v3 x ws` is documented as intended in #8877's PR body ("A record first written through API v3 and then re-sent over the socket without its identifier is now stored a second time. This matches what API v1 and in-process writes already did", with its matrix run showing that cell 1 to 2); the UUID `_id` cases (`idf-uuidid-same`) are not mentioned there. The trade-off: the smallest revert breaks BF-209's guard test (an entry with no client identity sent 1 s after an API v3 record is kept), so the choice is between a possibly duplicated treatment and a possibly lost one; fix scope pending the maintainer's choice (corrected 2026-10-31 by session -4e, which first described the whole change as contradicting #8877's scope) | the socket similar match in `lib/server/websocket.js` `processSingleDbAdd` since `cf3d4b8f` (#8877, BF-209/BF-211); matrix cells `treatments x v3 x ws` and `treatments x {v1,inproc} x ws idf-uuidid-same` | **safety** (dosing-relevant display): a duplicated insulin or carb treatment on the site shows doubled IOB/COB to caregivers; the dosing app's own data is not affected. Exposure read, not run: AndroidAPS's older socket client creates without an identifier; whether it re-sends a record first created over v3 or v1 (for example after switching its Nightscout client from v3 to v1) is not traced | **merged**. Read-derived on 2026-11-24: `official/dev` includes fix B (`b6e3d739`, #8888) and fix C (`2079501a`, #8890). The regression was introduced after v15.0.9. Historical fix scope (maintainer, 2026-10-31, via session -4e); fix scope decided: the maintainer chose B and C (2026-10-31, via session -4e): B, on `dev` (branch `bf/16.0.0-bf225-socket-duplicate`): the socket similar match also accepts a stored treatment whose `identifier` equals the one API v3 computes for the incoming body (device + date + eventType), fixing `treatments x v3 x ws`, while BF-209's case (an upload without identity 1 s after an AndroidAPS v3 record) still keeps both; C, on #8879 (a small rule commit): a UUID `_id` on a socket `dbAdd` treatment counts as its `identifier`, as v1's UUID handling does, so the two `idf-uuidid-same` cells become one record, replaced under decision B. Rejected: A (full 15.0.9 revert; brings back BF-209's lost treatment) and D (keep #8877's choice); both built and gated by session -4e on 2026-10-31: B **merged to `dev` 2026-11-01 01:29Z as `5376e6a7` (PR #8888, head `3bb6627f` = `b6e3d739` + a `dev` merge), not released** (1 matrix cell, as predicted), C as `2079501a` on #8879 `2d79d30b` (4 cells; ships in the compatibility follow-up PR). Measured 2026-10-31 by session -4e with the write-contract matrix (all defaults, MongoDB 7.0.43, two runs each): `v15.0.9` `c6a0d8ed` 1 record; `dev` `37b2280f` and #8879 `6960bfb7` 2 records; a bisect over 12 full matrix pins puts it first at `cf3d4b8f`. Not on any release. Queue `BFQ-225` |
| **BF-228** | **The tenant deletion ceremony refuses every request on a fully migrated lifecycle namespace**, because its ledger readiness check admits only two of the six tables the lifecycle candidate creates there (migrations 0003/0004 add four), so the relation inventory reports the others as unadmitted. Fails closed: nothing is deleted. The ceremony unit tests use a recording double that models only the two tables, so the unit tier could not see it | `lib/tenant-lifecycle/ceremony.js:27-31` (`ready()`, `assertRelationInventory` with `[tenant_lifecycle_requests, tenant_lifecycle_ceremony]`) on the multitenant preview branch `workspace/multitenant-20261102` `dc795bd1` (#8898, draft); not in `dev` or any release | **medium** — preview only: tenant deletion (and so the export/delete ceremony) is unusable on a correctly migrated deployment; no data loss | **fixed** on `codex/key-retention-20261110` `ed46cc43` (the check takes the full `LEDGER_TABLES` list), joined into `codex/m6b-join-20261110`; not pushed. Queue `MT-KEY-RETENTION` |
| **BF-229** | **Owner revocation can delete the last usable owner's subject, leaving a multitenant site with no owner.** The owner-plane `remove()` checks the acting owner's authority but never whether the target is the last usable owner (an active actor that can update, with an existing subject); two owners revoking each other concurrently each lock only their own target, so both deletes commit | `lib/subject-admin/postgres.js` `remove()` (owner-policy path) on the multitenant preview branch `workspace/multitenant-20261102` `b70ad83f` (#8898, draft); not in `dev` or any release | **medium** — preview only: a site can be left with no owner, recoverable only through operator ownership recovery; no data loss; single-tenant unaffected | **fixed** on `codex/m6b-followups-20261110` `65657a62` (locks every usable owner's subject in id order, refuses `SUBJECT_ADMIN_LAST_OWNER` 409); not joined, not pushed. Queue `MT-OWNER-LAST-GUARD` |
| **BF-230** | **The Compose restore driver fails every logical restore and leaves the tenant suspended.** Since key retention (`ed46cc43`), `restoreLogical` requires the retention ledger namespace; `deploy/multitenant/restore.js` does not pass it, so the restore refuses `LIFECYCLE_RETENTION_LEDGER_REQUIRED` inside the maintenance claim, after suspension. With the namespace passed, the deployment plan's `operator` identity has no grant on `tenant_lifecycle_key_retention` and fails `42501` at the same point | `deploy/multitenant/restore.js:111` (no `ledgerNamespace`) and the operator grants in `deploy/multitenant/config.js` on the multitenant preview branch `workspace/multitenant-20261102` `b70ad83f` (#8898, draft); `lib/tenant-lifecycle/key-retention.js:109`; not in `dev` or any release | **medium** — preview only: the shipped one-host restore path cannot restore a tenant, and the failed attempt leaves that tenant suspended (fail-safe) until the operator intervenes; no data loss; other tenants unaffected | **fixed** on `codex/admin-lifecycle-20261110` `66655756` (driver passes the control namespace; operator column grant in `565a96aa`, to port to nightscout-deploy); reproduced on `9ef3ffa4` (base `b70ad83f`); not joined, not pushed. Queue `MT-ADMIN-LIFECYCLE-FIT` |
| **BF-231** | **The realtime alarm consumer refuses, or leaves a request `attempting`, when the evaluator's own timers publish a new output during a selection.** Every evaluator cycle, time-only ones included, publishes a new output revision (`evaluator-runtime.js:82`); the recovery and time timers do not wake the consumer (`:169-170`); `producer.select` refuses `NOTIFICATION_PRODUCER_STALE` if the output changed between read and commit (`producer.js:21-46`). On the drain path the consumer records `EVALUATOR_CONSUMER_REFUSED` without re-queueing (`evaluator-consumers.js:37,49-53`); on the attempt path the request stays `attempting` until `attempt_until` (`component.js:79,83`; `postgres.js:125`) | multitenant evaluator preview on `workspace/multitenant-20261102` `b70ad83f` (#8898, draft); not in `dev` or any release | **medium** — preview only: at the deployed 1000 ms intervals alarm delivery was delayed (185-305 ms observed, up to one consumer poll) and health intermittently reported a refusal; read-derived worst case is a delay of the 10 s attempt timeout; with the native fixture's consumer timers a changed reading was never delivered | **fixed** on `codex/consumer-refusal-20261110` `956d0940`: stale re-selection (`1adb17f8`), revision only on content change, alarm repeat on the tenant heartbeat, targeted wake (decisions `evaluator-revision-on-content-change`, `alarm-repeat-clock`); measured at deployed intervals: 0 refusals, deliveries per active alarm 60/min → 1/min; not joined, not pushed. Queue `MT-CONSUMER-STALE-RESELECT` |
| **BF-232** | **A multitenant tenant cannot enable the stale-data alarm or other plugin alerts configured through extended settings.** The tenant environment copies only `extendedSettings.devicestatus.days` (`lib/server/tenant-app/environment.js:56-58`). The serving process silently drops `timeago.enableAlerts` (`preview-config.js:149`), which the timeago plugin requires (`lib/plugins/timeago.js:20`), and the evaluator refuses the whole tenant configuration when it is present (`evaluator-config.js:53-54`), so that tenant's evaluator does not start | multitenant preview on `workspace/multitenant-20261102` `b70ad83f` (#8898, draft); not in `dev` or any release; single-site unaffected | **medium** — preview only: a safety-relevant alarm available on a single site (no recent data) is unavailable to a multitenant tenant, and an operator who sets it stops that tenant's evaluator entirely; the same applies to the alert settings of iage, cage, sage, bage, errorcodes, upbat, pump, loop, openaps, xdripjs, bwp and treatmentnotify | **fixed** on `codex/tenant-extended-settings-20261110` `2f1ae027` (typed per-plugin catalogue of operator extended settings, fresh per tenant; credentials, dbsize and deployment settings not carried); reproduced on `b70ad83f` 2026-11-10; not joined, not pushed. Queue `MT-TENANT-EXTENDED-SETTINGS` |
| **BF-233** | **After a multitenant realtime restart, stock browser clients stay disconnected until reload.** Graceful shutdown disconnects every socket from the server side; socket.io reports `io server disconnect`, after which socket.io-client does not reconnect, and the stock browser adds no handler. With sockets attached, shutdown also overruns its 10 s bound (cause not yet traced) | multitenant preview lane heads `cb1b751d` and `6f31c94b` (#8898 line, draft); not in `dev` or any release; single-site shutdown not checked | **medium** — preview only: after any realtime restart every viewer of every tenant on that process sees no new data or alarms until the page is reloaded | **fixed** on `codex/perf-realtime-20261110` and joined in batch `codex/batch-join-20261111` `0392acf9` (not pushed): shutdown closes the transport instead of disconnecting each socket; overrun traced to server-disconnected polling sockets holding TCP sockets and timers. Reproduced 2026-11-10 (stock clients 0/N); after the fix stock clients 1000/1000 at 50 tenants and 2000/2000 at 1,000 tenants × 2 within 300 s. Queue `MT-PERF-REALTIME` |
| **BF-234** | **Registry provisioning can report an existing tenant while required durable rows are missing.** The retry predicate omits activity/settings/history and required key/checkpoint state | multitenant registry preview before `cced60f1`; not in a release | **medium** — incomplete tenants appear successfully provisioned and fail later in serving roles | **fixed** on the local M7 join: existing-state readiness requires the complete admitted set. Original mechanism read-derived; native repair-ablation red/restored. Queue `MT-TENANT-REGISTRY` |
| **BF-235** | **Registry realtime ignores persisted display preferences that HTTP reports correctly.** Its environment retains defaults instead of reading D15 tenant settings | multitenant registry realtime before `1c49ea6f2`; not in a release | **medium** — socket status can disagree with HTTP about units and presentation settings | **fixed** on the local M7 join: realtime uses the shared persisted settings reader. Reproduced HTTP/socket mismatch and semantic control; stored glucose remains mg/dL. Queue `MT-TENANT-REGISTRY` |


| **BF-236** | **Metadata-only configuration caches can retain stale hot-file authority and bypass a lowered byte bound.** Same-size in-place writes can retain the complete stat key; redundant outer caches also omit the current limit | unreleased M7 preview: realtime parsed-file cache and realtime/evaluator outer caches; reproduced on frozen `d5e2e874659155c952b5b5deb862f12f982ac02e` runtime | **medium** — static/lab configuration edits can remain stale; an operator's current file limit can be bypassed. Registry settings remain a separate database-backed path | **fixed** on local `codex/m7-join-20261111`, source `9f7e6bca2d39cb8d37fd9ac5918a9785eba0116e`: bounded read-through for hot files; controlled atomic placement uses one retained inode handle with explicit ownership/cleanup. Focused controls and registry cost checks pass; final joined acceptance pending. Queue `MT-CAPACITY-FIXES` |
| **BF-237** | **Lifecycle status can refuse while an actual storage constructor has not yet observed its database identity.** The live resource is registered before initialization, so synchronous datastore inspection sees a null identity; a restore can stop after suspension | unreleased multitenant preview, reproduced on core `d8d6b547bb17fc91e440bcab48f323a81a6cd66c` with actual shipping roles and a held PostgreSQL constructor | **medium** — intermittent maintenance refusal and a tenant left suspended; no release exposure claimed | **fixed** on local `codex/m7-join-20261111`, source `43b6b99d196e48eed2a228cdda9999b535eac7e9` plus `5487e4b9cde3adffcd8b8150d4db3056703899d9`: bounded admission cuts and one exact-actor re-observation preserve the independent SQL census. Real fresh-role restore remains a separate acceptance gate. Queue `MT-ENDPOINT-TRANSPORT` |
| **BF-238** | **Independent evaluator jobs inherit a closed operation-window context.** A due callback scheduled inside a completed clinical job carries its expired asynchronous parent into fresh admission | unreleased M7 evaluator preview; reproduced on core `d50502bb6126bda2bb0af384569e1d95de114f2f` with actual PostgreSQL and shipping roles | **high** — background evaluation can stop after its initial cycle, preventing subsequent alarm computation; no release exposure claimed | **fixed** on local core `195c932293f3abc648da8fbe4356bf7360acd002`: bounded owned/borrowed scheduling preserves fresh independent admission and active-parent reuse, refuses late callers, and credits resolved owned work. Focused/native controls pass; BF-239 is fixed locally with separately scoped paired clinical proof, while final joined acceptance remains open. Queue `MT-EVALUATOR-PARTITION` |
| **BF-239** | **Transient unavailable clinical models erase the durable alarm-repeat deadline.** Identical recovery is treated as a due repeat, creating another accepted normal effect before the configured heartbeat | unreleased multitenant evaluator/outbox producer; reproduced on core `195c932293f3abc648da8fbe4356bf7360acd002`, deployment `f0f91f43784bb708385bcd4074cdfbd490fc096d` | **high** — duplicate normal alarm effects can be handed off within seconds; no released-site exposure or device receipt claim | **fixed** on local core `cd4629159809fb3cffbc6f57626f98f3ffdbdda7`: preserve the known repeat deadline during temporary model unavailability. Original/red and repaired native controls plus independent safety review pass. Earlier cd462/0f paired clinical proof passes; final joined native and comprehensive acceptance remain open; no new ownership fence or write-path index. Queue `MT-EVALUATOR-PARTITION` |
| **BF-240** | **Private evaluator inspection rejects a valid empty registry.** The configured-tenant DTO minimum is one although dynamic registry boot accepts zero tenants | unreleased evaluator private module; reproduced schema/UDS boundary, with no native empty-role claim | **low** — inspection cannot report valid empty boot state | **fixed** on local core `195c932293f3abc648da8fbe4356bf7360acd002`: module v2 accepts configured count zero while preserving selector/member/byte bounds. Empty-summary UDS control passes. Queue `MT-EVALUATOR-PARTITION` |
| **BF-262** | **The multitenant page server renders the browser pages with a deployment theme, not the tenant's display settings.** `ui` renders core's `views/*.html` with `settings` = `{ theme: 'default' \| 'modern' }` taken from its own config (`UI_PUBLIC_CONFIG`, v1 per alias or v2 one value). A single site renders them with the resolved THEME, PALETTE and READINGS (`lib/server/app.js` `env.settings`; `lib/display-settings.js` `applyServer`). **Reproduced** at the template level (ejs 6.0.1, `views/index.html` at `3f66c984d`): the multitenant settings give `<html class="modern-ui theme-default">` or `theme-modern`, class names no stylesheet or client code uses, with no palette or readings class; a single site gives e.g. `modern-ui theme-immersive palette-default readings-dots`, and THEME=2014 gives the Classic page's class and fixed-scale viewport. **Read-derived:** after load the client re-applies the theme, palette and readings classes from the settings it receives (`lib/client/dashboard-theme.js`), so the visible difference is the first paint (default colours before a high-contrast or other palette applies) and the Classic page's viewport, which only the server sets; no browser was run. | `lib/server/serve/ui.js` (render settings), `lib/server/serve/ui-registry.js` (`theme` field), on `claude/stock-serving-pr-mt-20261218` `3f66c984d` | **low** — first-paint and Classic-viewport difference from a single site | **merged** 2026-12-18 to `dev` with PR #8994 (merge `8921ebaa2`, 19:02:41Z; fix commit `5a57584e4`), not released. Identified by ancestry: `git merge-base --is-ancestor 5a57584e4` is yes for `8921ebaa2` and no for the merges of #8989, #8991, #8992 and #8993 (queue `BFQ-262`, gate green). The fix (on the folded stack merge `7b080310d`; supersedes `296c71218`): `ui` reads the tenant's settings through the api's presentation reader and derivation (`presentation-environment.fromState`) and renders as a single site; the `theme` config field is removed. Reproduced red then green (unit and PostgreSQL 16.16 integration; stock-image smoke checks the stored theme on the page). Adds migration `0009_ui_display_settings.sql` (column grants on `tenant_settings` and `tenant_operator_policy` to `nightscout_ui`, under row-level security) as a forward-only migration tested from 0001–0008, as [C3(7)](../tenancy/contracts.md#c3-storage-catalogue) requires for a measured correctness defect after the freeze |
| **BF-263** | **The multitenant API answers a failed sign-in with no delay; a single site delays the next attempt from that client.** Multitenant roles start `preview-api.js` (`lib/server/serve/index.js:220-222` at `90ec9056b`), whose authorization (`lib/tenant-authorization/*`, `lib/server/tenant-app/legacy-authorization.js`) never uses the single-site delay (`lib/authorization/delaylist.js`, used by `lib/authorization/index.js`), so a wrong `API_SECRET` or token is refused at once, every time. Decision [failed-login-delay-core](../tenancy/multitenancy-decisions.md#failed-login-delay-core) (maintainer, 2026-11-13) requires the same delay as a single site, keyed on the real client address; its `TRUST_PROXY` half is built (`lib/server/serve/peer-trust.js`), the delay is not. **Read-derived** at `90ec9056b` (lane MT-SUITE-ROLLED: no multitenant suite measures a delay; every multitenant authorization fixture sets `authFailDelay: 0`); the decision's own measurement on deploy `3178cfd2` found 401 in 54-93 ms with no delay. The fix reuses the per-process single-site delay (`delaylist.js`); #9013's cross-replica shared limit is removed (maintainer, 2026-12-18, [single-site replicas proposal §5](../platform/single-site-replicas-proposal-2026-12-18.md#5-removed-mechanisms-to-reconsider-under-an-accepted-design)) and is not a dependency. **Scope, widened by the RC 16.0.0 security review (2026-12-18, read-derived):** the missing delay is wider than the REST API. The token exchange route, the admin-tools routes and the realtime socket sign-in (`lib/server/realtime/protocol.js:545-558` to `lib/server/realtime/private-api.js:66-76`) are also undelayed credential checks; a refused socket credential ends the socket, so each guess costs one connection. The branch fix covers the token exchange (`tenant-app/index.js:281`) and the admin-tools routes (`:294`) as well as the data APIs (read from the branch diff, 2026-12-21; only the data-API path has a red/green test). Multitenant only; not released. | multitenant role, not in any release | **fixed** on `claude/mt-failed-auth-delay-20261218` `4fa195b65` (on `official/dev` `813db2c64`; not pushed; the PR follows the 16.0.0 release, multitenant being beta): the api (data APIs, token exchange, admin tools; `lib/server/tenant-app/failed-auth-delay.js` wraps `delaylist.js`, waits before admission, address and credential keys scoped per tenant) and realtime socket sign-ins (`/` authorize and `/alarm` secret or JWT subscribes, waited in `lib/server/realtime/protocol.js` before the forwarded check; maintainer ruling 2026-12-21: realtime applies it itself, per process; private contract unchanged); keyed through `TRUST_PROXY` and `TRUST_PROXY_CLIENT_HEADER`. **Reproduced:** api integration test, `tests/realtime-failed-auth-delay.test.js` and two client-header cases red with the wiring removed, green on the fix; 62 unit files 601 passing, 36 multitenant opt-in files 388 passing, prcheck OK. Read-derived and left as is: the anonymous connection-time check does not wait (no credential); an api refusal for a non-admitted tenant counts as a failure; api and realtime keep separate per-process lists. Queue BFQ-263 2026-12-27: the branch to propose is `claude/mt-parity-join-20261227`, which holds this work and a correction (`b6be0f190`); the earlier branch does not go upstream on its own. |
| **BF-264** | **Records 15.0.9 accepted are refused by 16.0.0 with no setting, so copying data from an older site through the API drops them.** The clinical-field rule refuses what 15.0.9 read leniently: a time without an offset in `created_at`, `dateString` or `sysTime`; an epoch number in `created_at`; an empty or `null` `created_at` on treatments and device status (15.0.9 stamped it now); an entry `dateString` that is empty or one second or more from `date`; decimal-comma glucose text (`'6,8'`: 15.0.9 stored the record without glucose); a boolean `insulin` (stored as 1). The same refusal reaches API v3, where a POST with a valid `date` and a `created_at` without an offset answered 201 on 15.0.9 (it derived `created_at` from `date`) and now answers 400. The refusals are intended (maintainer ratified [C4(4)](../tenancy/contracts.md)); **the defect is the absent migration path for historical data.** No current corpus uploader sends these shapes (reproduced for every corpus shape tried). At risk are records an older site stored without normalising (15.0.9's socket `dbAdd` stored an offset-less time verbatim, and the same record is now refused on v1) and anything that passes source records through the API: nightscout-connect's `nightscout` source, any copy-my-old-site tool. A refused item in a mixed v1 batch answers 200 with a `Warning`; NightscoutKit marks a slot without `_id` as uploaded, so the item is dropped without an error (read-derived, `NightscoutClient.swift:493-503` at `4ec9fd1`). `mongodump` and `mongorestore` are unaffected. **Reproduced** (v1 POST, socket, v3; 400 on `8921ebaa2`, 200/201 on `v15.0.9`); the NightscoutKit reading is read-derived. **Decision-bearing.** Fix direction: an operator migration note (release notes, "Copying data from an older site"); optionally let the single-site import path reuse the existing `transfer: true` leniency (`lib/tenant-archive/transform.js:66`). For v3 only: skip the `created_at` check when `date` is the time authority, if the maintainer wants it. | `lib/server/clinical-fields.js:93-141`, applied by `lib/api/shared/batch-reply.js:118,159`, `lib/server/socket-write-handlers.js:328,598`, `lib/api3/shared/operationTools.js:214` (`official/dev` `8921ebaa2`) | **medium** — records from older or home-made sources are lost on copy; no corpus uploader affected | **open** — not in any release; `v15.0.9` is not affected; found by the RC 16.0.0 single-site review (2026-12-18, `official/dev` `8921ebaa2`, side by side with `v15.0.9` `c6a0d8ed` on MongoDB 7.0.50, synthetic data) (its F1, F4, F5); queue BFQ-264 |
| **BF-265** | **The treatments partial-refusal `Warning` blames `WRITE_VALIDATION` for a clinical-field refusal.** The warning builder excludes only the rules `identifier-format` and `resend`, so a clinical-field refusal on v1 treatments takes the legacy text "N of M treatments refused by WRITE_VALIDATION; see the refused member of each" even when `WRITE_VALIDATION` is unset (default `off`). An operator who reads it is pointed at a setting that is already off and that changes nothing; the release notes say the rule has no setting. Entries and device status use neutral wording. **Reproduced** (default environment, batch of two with one offset-less `created_at`: 200 with the warning; a single refused item gets the same header on a 400). Fix direction: add `clinical-field` to the exclusion so the generic count is used, with a test of the header. | `lib/api/treatments/index.js:190-200` (`official/dev` `8921ebaa2`) | **low** — misleading message, no data effect | **fixed** (branch): `fbe6ff3a4` on `claude/rc16-small-fixes-20261227`, not pushed (2026-12-27); the defect is not in any release; `v15.0.9` is not affected; found by the RC 16.0.0 single-site review (2026-12-18, `official/dev` `8921ebaa2`, side by side with `v15.0.9` `c6a0d8ed` on MongoDB 7.0.50, synthetic data) (its F2); queue BFQ-265 |
| **BF-266** | **`OIDC_FALLBACK_ROLES` accepts any role, including `admin`, with no refusal or warning.** A site that enables OIDC and sets a fallback role gives that role to every identity the provider authenticates that has no entry in the site's list. Any existing role name is accepted and nothing is logged. **Reproduced:** with an admin role as fallback the site starts, an unlisted subject signs in, and reads, writes and deletes are authorized; the management routes stay closed to it. Exposed: a site whose provider lets anyone open an account, with a fallback role set. The source README states the consequence in one bullet; nothing says it at start. Fix direction: refuse at start a fallback role whose permissions go beyond read (or require a second explicit setting), log one start line naming the consequence, and say it in the release notes next to the setting. | `lib/human-session/identity-list.js:98-99`, `lib/human-session/provision.js:33-35`, `lib/human-session/mongo.js:152-158` (`official/dev` `8921ebaa2`) | **medium** — only single sites that enable OIDC and set a fallback role; off by default | **fixed** (branch): `066f9a427` on `claude/rc16-small-fixes-20261227`, not pushed: the site does not start when a fallback role allows more than reading, judged by its stored permissions (2026-12-27); the defect is not in any release; `v15.0.9` is not affected; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its A1); queue BFQ-266 |
| **BF-267** | **Single-site OIDC hardening, four low findings (combined).** (a) The OIDC secrets are copied into `env.extendedSettings.oidc` (client secret, cookie key, signing key, identities, fallback roles); **reproduced** present server side and not served on any channel probed, so latent: a later plugin or diagnostic that serializes the extended settings would publish them. (b) The login and callback routes have no rate limit, so an unauthenticated caller can make the site call the provider's token endpoint with the site's client secret; **reproduced** that a callback makes one provider call and is refused; no data and no session are exposed, the exposure is the site's own sign-in availability if the provider throttles it. (c) One key, `OIDC_COOKIE_KEY`, both seals flow cookies and keys the CSRF value (**read-derived**; no attack follows; one derived key per use is usual and lets either rotate alone). (d) The source README says data sessions have no idle or absolute lifetime; the code gives 7 days idle and 30 days absolute (**read-derived** text mismatch; the code is the stricter). Fix directions: stop copying `oidc` into the extended settings and test it; a small per-address budget on the two routes or a note that the ingress owns it; derive one key per use; correct the README before operator notes quote it. | `lib/server/settings-from-env.js:64`; `lib/human-session/http.js:70-76,87,131-190`; `lib/human-session/README.md:134` against `lib/human-session/engine.js:13-16` (`official/dev` `8921ebaa2`) | **low** — latent or availability only; single sites that enable OIDC | **open** — not in any release; `v15.0.9` is not affected; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its A2 to A5); queue BFQ-267 |
| **BF-268** | **The multitenant admin plane has no credential and no `Host` check; reachability is its only boundary.** The operator listener is documented as "secured by unreachability". Whoever can open a connection to it can do every operator function (create and delete tenants, handle root secrets and connector secrets, issue a management session for any subject of any tenant, change owners, drive the legacy move). It is TCP only, bound to loopback by default, and loopback is not a per-user boundary (any local account or container sharing the network namespace reaches it); the role-to-role listener, by contrast, defaults to a Unix socket with owner-only permissions. A container or Kubernetes deployment must set `ADMIN_INSECURE_BIND_ACKNOWLEDGED=true` to use it, a setting `docs/multitenant-settings.md` does not list. Handlers need JSON or custom headers, which stops plain cross-site requests, but nothing validates `Host` (DNS rebinding not reproduced). **Read-derived.** Exposed: every tenant of a deployment. Fix direction: a Unix-socket option or a bearer or mTLS option for the admin listener, a `Host` allow-list, and the trust assumption stated in the operator notes. | `lib/server/serve/admin-preview.js:4-11`, `lib/server/serve/listeners.js:95-110,160-169`, `lib/server/serve/roles.js:117-118`, `lib/tenant-registry/rest.js:123,156-284` (`official/dev` `8921ebaa2`) | **medium** — critical impact, gated by network reachability | **open** — multitenant roles only; not in any release; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its B1); queue BFQ-268 |
| **BF-269** | **In HTTP mode the multitenant internal listener is unauthenticated, and the settings reference steers operators into HTTP mode.** With the internal listener given a network address, admission is network reachability only; realtime accepts an alarm delivery for any admitted tenant and fans the caller-supplied notification out to that tenant's alarm sockets (alarm, urgent alarm, clear, announcement) without tying it to a stored notification, so a peer on that network could show a false alarm or clear a real one on any tenant's displays. Role-to-role credential checks (a socket's API secret hash, token or human token) travel in request bodies over plain HTTP, and any host that reaches the api's internal listener can ask it to check credentials for any tenant host (an unthrottled check; see BF-263). The default is a Unix socket and the trust model is written in `docs/internal-service-api.md`, but `docs/multitenant-settings.md:101-108` tells operators to give the listener a network address so Prometheus can scrape `/metrics`, which puts the alarm and authority contracts on the metrics port. **Read-derived.** Fix direction: metrics and health on a port separate from the contracts, or an optional shared secret or mTLS for HTTP mode; realtime checks a delivered alarm against the stored request; state the isolation requirement in the operator notes. **Also (2026-12-21 review, read-derived):** the internal listener accepts a wildcard bind without an acknowledgement, where the admin listener refuses one (contract C6(7)); the fix is in lane branch `claude/sec16-mt-admin-20261221` (queue `BFQ-289`). | `lib/server/internal-api/listener-config.js:16-18`, `lib/server/internal-api/transport.js:6-7,45-53,158-166`, `lib/server/realtime/alarm-transport.js:7-19`, `lib/server/realtime/protocol.js:286,586,727-748`; `docs/multitenant-settings.md:101-108` (`official/dev` `8921ebaa2`) | **medium** — documented trust model; alarm integrity and credential checks if the internal network is not isolated | **open** — multitenant roles only; not in any release; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its B2 and B6); queue BFQ-269 2026-12-22: [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027) (`eee49e4ef`) makes an unacknowledged non-loopback bind log one warning at boot instead of refusing; the refusal stays behind an internal value for 16.0.x. The listener still has no credential: **open**. The warning is **merged 2026-12-26** (`31137ec29`). |
| **BF-270** | **Database backstops are missing for the evaluator and realtime policies and for device-status partitions.** (a) The evaluator and realtime database roles have permissive `USING (true)` policies on tenant settings, operator policy, activity and write-clock tables (and for the evaluator the notification and checkpoint tables), so for them tenant isolation rests on each query's `WHERE`; a query bug in realtime, the process that serves sockets, has no row-level-security backstop. Appears to be by design; the callers' queries were not audited, and whether `tenant_settings.environment` can hold secret material was not confirmed. (b) Device-status partitions carry no row-level security of their own (the default partition has none; day partitions are made with `LIKE`, which copies no policy), and the operator role holds a `SELECT` grant on the default partition, so a query that names the partition can read every tenant's device-status documents with no tenant bound; no reader of the grant was found, and the default partition's normal row count was not measured. **Read-derived.** Fix directions: narrow the grants to the columns the workers need or keep tenant-bound policies; drop the partition grant or enable and force row-level security on each partition. | `migrations/postgres/0008_grants.sql:295,452-480`, `migrations/postgres/0003_devicestatus.sql:144,162,208`, `scripts/seal-devicestatus.js:156-158` (`official/dev` `8921ebaa2`) | **medium** to **low** — defence in depth; no cross-tenant read was found through the shipped queries | **open** — multitenant roles only; not in any release; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its B3 and B4); queue BFQ-270 |
| **BF-271** | **API-secret verifiers are unsalted, unkeyed fast hashes.** The stored root verifier is SHA-256 over a constant label and the SHA-1 or SHA-512 of the API secret: no per-tenant salt, no deployment key, no work factor, minimum secret length 12. Anyone who obtains the rows (a backup, a replica, SQL as a role with `SELECT`) can guess offline, and tenants that chose the same secret share a verifier. Subject-token verifiers have 64-bit inputs and are not practically guessable. **Read-derived.** Fix direction: key the fingerprint per tenant (HMAC with a key derived from the deployment signing secret, as signing keys already are); lookups stay equality; verifiers need re-preparing. Until then, treat database backups as holding guessable API-secret fingerprints. | `lib/secrets/legacy-verifiers.js:5-6,15-24`, `migrations/postgres/0006_identity.sql:268-290` (`official/dev` `8921ebaa2`) | **low** to **medium** — needs read access to the rows | **open** — multitenant roles only; not in any release; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its B5); queue BFQ-271 |
| **BF-272** | **`TRUST_PROXY=true` and hop counts are accepted in a multitenant role and make every direct peer trusted.** Only the unset compatibility default is refused; the refusal text asks for addresses or CIDRs, the code does not enforce it. Tenant selection is not affected (forwarded headers never select a tenant and a conflict is refused), but realtime's origin comparison then reads client-supplied forwarded host and protocol headers, and client addresses become client-chosen for the per-address status limit. **Read-derived.** Fix direction: refuse `true` and hop counts when the setting is compiled; operators set `TRUST_PROXY` to the ingress addresses. | `lib/server/serve/peer-trust.js:21-27,35-40`, `lib/server/client-ip.js:22,26-28`, `lib/server/socket-origin.js:19-26` (`official/dev` `8921ebaa2`) | **low** — configuration hardening | **open** — multitenant roles only; not in any release; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its B7); queue BFQ-272 |
| **BF-273** | **Multitenant hardening notes, low and informational (combined).** Status route: the per-address limit is one in-memory bucket per api process with no tenant in the key. Realtime: authorization work runs before any per-socket bound, and `loadRetro` has no per-socket minimum interval (connection limits are left to the edge by decision). The `api` role's boot-error logging throws on an `Error` and prints string errors unredacted (the throw of the function alone was reproduced; that the role's startup therefore throws is read-derived; the role fails closed and the diagnostic is lost; not introduced by the series). Socket-edge forwards forwarded host and protocol headers without its own peer check (no impact found). Hash comparisons with `!==`; two commands skip the PostgreSQL TLS check and two echo an unknown argument. Start-up role check covers only superuser and bypass-RLS attributes of the login, not membership in the one bypass role or whether row-level security is still enabled; SECURITY DEFINER functions set a `search_path` without `pg_temp`. Unknown-host lookups share a two-connection registry pool (availability only). Global unique constraints reveal by a violation that a value exists in another tenant. A held advisory-lock client is not retired after a missed statement deadline (needs reproduction before it counts). All **read-derived** unless stated. | `lib/api/status.js:33-47`; `lib/server/realtime/protocol.js:525-591`; `lib/server/serve/api.js:26-31`, `lib/server/log-privacy.js:59-60`; `lib/server/serve/socket-edge.js:38-47`; `lib/server/serve/role-readiness.js:56-73`; `lib/tenant-registry/resolver.js:99-123`; `lib/storage/postgres-connection.js:439-445,483` (`official/dev` `8921ebaa2`) | **low** to informational | **open** — multitenant roles only; not in any release; found by the RC 16.0.0 security review (2026-12-18, `official/dev` `8921ebaa2`) (its B4a to B4c and B8 to B12); queue BFQ-273 |
| **BF-274** | **Nightscout's own connector writes bypass the clinical-field rule.** nightscout-connect running inside Nightscout stores through `ctx.*.create`, not through the rule that API v1, v3 and the socket apply (C4(4) states one rule set), so its `nightscout` source stored treatment and device-status records with no time offset, and an entry `sgv` sent as text stays text where every API converts it. The same tool run standalone over HTTP is refused for those records (a device-status batch of only such records answered 400 on every poll). Reproduced on `official/dev` `8921ebaa2` against MongoDB 7.0.50 ([client impact](../../../releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md)). Fix direction: route internal writers through the same normaliser, or record the exemption as a decision. Status: open. |
| **BF-275** | **xDrip+ treatments from phones whose language writes non-Latin digits are refused.** xDrip+ formats treatment and activity times with `new SimpleDateFormat(format)` and no locale (`DateUtil.java:56`, unchanged 2016 to HEAD), so on fa, ar, bn, mr, ne or my locales the time text carries non-Latin digits. 16.0.0 answers 400 to that PUT (reproduced); 15.0.9 stored the treatment with the receive time. Glucose entries are unaffected (`Locale.US`). The unmodified formatter also produced localized digits with literal UTC `Z` on an Android API 33 emulator with `fa-IR` and `ar-EG` (reproduced at formatter level). Consequence: the treatment is missing on Nightscout, so IOB and COB there and on followers read low. The local Nightscout branch at `f543cf857` translates Arabic-Indic and Persian digits in v1 treatment and activity `created_at` and retains the explicit-offset requirement. Independent HTTP and storage replay on MongoDB 7.0.50 reproduced the preserved instant, offset refusals and deployment opt-out `V1_LOCALIZED_TIMESTAMP_DIGITS=false`. The upstream xDrip+ branch uses `Locale.US` and its formatter produced ASCII on Android API 33. Status: **merged 2026-12-20** in [#9017](https://github.com/nightscout/cgm-remote-monitor/pull/9017) (merge `3f5e0414b`, head `316c24422`), not released. [client impact](../../../releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md) 2026-12-26: the fix covers Persian and Arabic-Indic digits only. Bengali, Devanagari and Burmese digits are refused with a 400 on `31137ec29` (reproduced, server side); whether Android writes them there is not known. xDrip+ sends its oldest treatment first, so one refused treatment also holds up every later one, and it deletes waiting items after 7 days (read-derived). Extending the fix is a maintainer decision ([consumer compatibility](../../40-migration/consumer-compatibility.md)). |
| **BF-276** | **DiaBLE entries whose time fraction is .9995 s or more are refused.** DiaBLE's `date` and `dateString` round differently, so at a fraction of .9995 s or more they differ by exactly 1000 ms and the one-second agreement rule refuses the entry: about 1 reading in 2,000 (reproduced, [client impact](../../../releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md)). 15.0.9 stored it. Consequence: an occasional missing glucose reading. Fix direction: compare at whole-second precision or allow strictly more than 1 s. Status: **fixed** (branch): `24b0a12a1` on `claude/rc16-small-fixes-20261227`, not pushed: a difference of exactly one second is accepted (2026-12-27). |
| **BF-289** | **Multitenant: the SECURITY DEFINER functions resolve names through a schema the seal role can create in.** A role that can create objects in that schema can shadow a name a definer function uses (contract C6(3)). | the PostgreSQL migrations that create the definer functions (`official/dev` `813db2c64`) | **medium** — beta, needs a role that can create objects in the schema | **open, found 2026-12-21** by the RC 16.0.0 security triage (its N2). **Read-derived.** Multitenant roles only; not on any release. Fix: `claude/sec16-mt-admin-20261221`; queue `BFQ-289` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `de8b5894f`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-290** | **Multitenant: step-up confirmation is missing on subject delete, settings replace and rollback, and pause.** Other destructive admin operations require it. | multitenant admin handlers (`official/dev` `813db2c64`) | **medium** — beta, needs an admin credential | **open, found 2026-12-21** by the RC 16.0.0 security triage (its N3). **Read-derived.** Multitenant roles only; not on any release. Fix: `claude/sec16-mt-admin-20261221`; queue `BFQ-289` **2026-12-22: fixed** on `sec16-release-blockers` ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), open, head `e41ee107c` on `official/dev` `813db2c64`), commit `e41ee107c`. BF-296 and BF-297 are fixed on it too (`c2a35ae36`, on the PR 2026-12-25). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-296** | **Multitenant: one stored record can stop the level evaluator process, and it stops again after each restart.** The stored-record guard added by [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027) removes a key that shadows an `Object.prototype` method from a nested object in place. In the level evaluator the projection reader shares records whose nested objects are frozen, so the removal throws; the guard rethrows writes into shared state instead of leaving the record out, and the throw is not handled, so the process exits. Alarm evaluation stops for every tenant served by that process. Single-site is not affected. | `lib/data/stored-record-guard.js` `ignoreShadowingKeys` and `isolate`, reached from `lib/data/dataloader.js` `admitted()` with the frozen documents of `lib/storage/projection-memory-read.js` (`shareDocuments`, see `lib/data/views/index.js`) | **high (availability)** — multitenant roles only (beta) | **open, found 2026-12-22** by the adversarial code review of [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027). **Reproduced** at loader level (real loader and real projection reader; Node 22.24.0): PR head `e41ee107c` exits with an uncaught `TypeError`, base `813db2c64` completes. The whole evaluator process was not run (read-derived). Introduced by the PR; not on any release or on `dev`. `tests/stored-record-guard.test.js` asserts the rethrow on purpose (the evaluator copies control). Fix direction: copy the frozen child before removing the key, or leave the record out instead of rethrowing. Blocks merging [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027); queue `BFQ-296` **2026-12-22: fixed** on the local branch `claude/sec16-release-blockers-20261221`, commit `d4454556c` on `e41ee107c` (on #9027 since 2026-12-23): the guard removes the key from the record's own copy of a refusing object, never from the shared one. New `tests/stored-record-shared-documents.test.js` (entry, treatment, device status through the real loader and shared reader): 4 of 5 fail without the fix, 5 pass with it. `npm test` 9861 passing, 0 failing; `npm run test:multitenant` 1153 passing, 0 failing (Node 22.24.0, MongoDB 8.0.40). The review probe completes on `d4454556c` (reproduced). **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-297** | **A standing announcement alternates with an All Clear on every data pass, and the All Clear can reach phones and apps.** The notice [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027) raises while treatments are left out or a plugin fails is an INFO announcement in group `Data status`. Each pass requests it again, and the notification step clears an active group that has no warning or urgent request, so passes alternate announcement, All Clear, announcement. The announcement goes to Pushover (about every 15 minutes, the repeat window) and IFTTT for as long as the cause lasts, which can be days. IFTTT's all-clear timer is shared by every group, so a real alarm's all-clear in that window can be dropped. AndroidAPS dismisses its Nightscout alarm notifications on any clear without checking the group (read-derived). Careportal announcements already alternate this way for their 10 minutes; the PR makes it last as long as the cause. | `lib/plugins/index.js` `requestDisplayNotice`; `lib/notifications.js` `process`, `processGroup`, `clearActive`; `lib/plugins/pushover.js`, `lib/plugins/maker.js` | **medium** — every site where a treatment is left out or a plugin keeps failing; worse with Pushover or IFTTT set | **open, found 2026-12-22** by the client-impact and code reviews of [#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027). Alternation **reproduced** by running the PR head's `lib/notifications.js` for six passes; Pushover and IFTTT rates and the AndroidAPS handling (`NSClientV3Service.kt`, `NsFrameHandler.kt`) **read-derived**. Not on any release. Goes with closure decision D-C5 (display only, or also push), which the PR body leaves open. Fix directions: send the standing notice to the display only, or do not clear a standing announcement between passes. 2026-12-23: decision D-C5 taken by the maintainer, an admin notice and a log line only, nothing on the display or the push channels; **fixed** by `c2a35ae36`, on #9027 (its head, CI green, 2026-12-25; not merged): a left-out record or a failed plugin raises one admin notice per reason (it says when insulin or carbs on board may be incomplete) and one log line; the failed plugin's browser pill still shows unavailable. Red control 4 failing on `d4454556c`, then 25 passing; npm test 9861 passing, 0 failing (MongoDB 8.0.40). A plugin failing in the multitenant views/evaluator path is logged with no admin notice (follow-up). Queue `BFQ-296` **merged 2026-12-26** ([#9027](https://github.com/nightscout/cgm-remote-monitor/pull/9027), merge `31137ec29`); not released. |
| **BF-304** | **A refused update over the live connection answers with a list, which AndroidAPS 3.4 cannot read.** An accepted update answers with an object. AndroidAPS 3.4 converts the reply to an object outside its error handling, so the error is uncaught, which on Android normally stops the app. | `lib/server/socket-write-handlers.js` (the refusal replies of `dbUpdate`, `dbUpdateUnset`, `dbRemove`); AndroidAPS 3.4 `NSUpdateAck.kt` | **medium** — AndroidAPS 3.4 on the live connection, only when an update is refused; its current uploads are not, with default settings. `WRITE_DELETED_EDIT=refuse` makes it reachable by an ordinary edit | no | **fixed** (branch): `09b92b161` on `claude/rc16-small-fixes-20261227`, not pushed (2026-12-27); found 2026-12-26 by the consumer review. The list reply is **reproduced** on `31137ec29` and was on `813db2c64` (read-derived); 15.0.9 accepts the same update. The app side is **read-derived**, not run on a phone. Proposed: keep the refusal, answer an object with `result`. Queue `BFQ-304` |
| **BF-306** | **A mistyped `WRITE_*` setting puts the whole site on an error page, and the server log does not say why.** Every request answers 500, uploads included; the page names the setting, the log does not, and the process keeps running where the README says it does not start. Mistyped values of some other settings (for example `no` for `QUERY_REGEX_REFUSE_UNSAFE`) are ignored without a warning. | `lib/server/write-settings.js` and the boot error page on `31137ec29` | **low** — an operator's typing error; data stops until it is corrected | no | **fixed** (branch): `7c37ef377` on `claude/rc16-small-fixes-20261227`, not pushed (2026-12-27); found 2026-12-26 by the settings review. **Reproduced** for `WRITE_RESEND`, `WRITE_DELETED_RESEND` and `WRITE_IDENTIFIER_INDEX`. New in 16.0.0. Queue `BFQ-306` |
| **BF-307** | **The log and README tell operators to run a tool the Docker image does not contain.** When stored records share an identifier, the index report names `tools/identifier-duplicates.js`; the `Dockerfile` copies nothing from `tools/`. | `lib/storage/identifier-index.js:190, 244`; `Dockerfile:36-47` on `31137ec29` | **low** — Docker sites with shared identifiers cannot list or resolve them without a source copy | no | **fixed** (branch): `6233df6b9` on `claude/rc16-small-fixes-20261227`, not pushed (2026-12-27); found 2026-12-26 by the upgrade and rollback review, **read-derived**. New in 16.0.0. Queue `BFQ-306` |
| **BF-309** | **An update that sends `null` for a number field leaves the old number in place and reports success.** API v3 `PATCH` and the live connection's `dbUpdate`. Text fields are cleared. Two rulings meet here: a `null` in an update removes the field (2026-10-26), and a `null` in a number field counts as absent (2026-11-26). | `lib/server/clinical-fields.js:157-161` on `31137ec29` | **low** — only AndroidAPS `dev` is known to send it, for a food's fat, protein, energy and glycemic index; the old value then returns to the phone (read-derived) | no | **fixed** (branch), found 2026-12-27 by the AndroidAPS review. **Reproduced** on `31137ec29`; 15.0.9 stores the value as sent, so a `null` replaces the number; an empty text and `false` did too, and 16.0.0 also ignores those. **Deferred to after 16.0.0** (maintainer, 2026-12-27). Proposed: on an update, `null` clears a number field; an empty text or `false` stays ignored. **Fixed 2026-12-27** on `claude/post16-null-clears-number-20261227` (`7bd96ee05`, stacked on the small fixes branch, not pushed): a `null` clears the number in both kinds of update; the record's own times and `utcOffset` still ignore it, and re-sends do not change. The rule still needs the maintainer's ruling. Queue `BFQ-309` |
| **BF-311** | **One Loop remote command can be sent to the phone up to four times.** The push library sends a push again after a brief error at Apple, and while doing so also repeats one that Apple took but did not answer. Nightscout does not set the library's resend limit, whose default is 3. | `lib/server/loop.js` (`new apn.Provider(options)`, no `connectionRetryLimit`) with `@parse/node-apn` 8.2.0 `lib/client.js` `retryRequest`, on `31137ec29` | **medium** (was high, corrected 2026-12-27): anyone using Loop remote commands, during a brief Apple error. Loop has two protections (read-derived, 3.14.9 and 3.15.0): it ignores a push with a `sent-at` it has already handled since it started, and it refuses a used one-time code for carbs and bolus. Repeats of one command carry the same `sent-at` (reproduced). So a current Loop should not act twice | no | **fixed** (branch), found 2026-12-27. **Reproduced** on `31137ec29` against a local stand-in for Apple: one bolus command arrived three times; four is the library's limit (read-derived). New since `v15.0.9`, whose library version 5.2.3 repeats only after an expired sign-in token, which Apple has refused (read-derived). Fixed on `claude/loop-single-send-20261227` (`9e0cbd9c7`, not pushed): each command is sent once. No live phone check yet. Queue `BFQ-311` |
| **BF-319** | **When Pushover takes more than 10 seconds to answer, acknowledging the alarm on the phone does not snooze Nightscout, and the phone rings again about every minute.** Nightscout gives up on the request, so it never learns the receipt that ties the acknowledgement to the alarm, and it treats the alarm as not sent. | `lib/server/pushover-client.js` `REQUEST_TIMEOUT_MS` (10000) with `lib/server/pushnotify.js` `sendPushoverNotifications` and `pushoverAck`, on `31137ec29` | **medium** (alarms): sites using Pushover, only while Pushover answers that slowly; how often that happens is not known. The alarm does arrive, and the snooze on the page is not affected (read-derived) | no | **open, found 2026-12-27** by the multitenant push review, which **reproduced** the repeats on a real single site with a stand-in for Pushover (rings at 1, 58, 118 and 178 s with 12 s answers). New since `v15.0.9`: **reproduced** with each version's real Pushover and push modules and a 12 s answer, `v15.0.9` accepts the acknowledgement and sends one message, `31137ec29` refuses it and sends a second. With a 1 s answer both accept it. The limit came with the replacement of the Pushover library (`e0ab50033`); the old library (1.2.3) sets none. Proposed, not ruled: a longer limit, which is one number; the multitenant review also tried a callback address that does not depend on the answer, as a later change. Queue `BFQ-319` |
| **BF-320** | **A Docker Compose site whose database began on MongoDB 4.4 can be left with a database that does not start after taking the 16.0.0 Compose file.** MongoDB 5.0 keeps the feature compatibility version (FCV) 4.4 until somebody raises it, and 6.0 refuses to start on it. The data is intact. The upgrade guide names FCV 5.0 as a prerequisite, but gives no command to check or set it and does not say what the failure looks like. | `docker-compose.yml:12` (`mongo:6.0.27`), `docs/upgrade-to-v16.md:48-50`, `docs/runtime-upgrade.md:161-178` on `31137ec29` | **high** (the whole site is down until repaired): Compose sites created with 15.0.7 or earlier, whose Compose file named `mongo:4.4`, and never given FCV 5.0. How many is not known. A site that keeps its database server is not affected | no | **open, found 2026-12-27** by the image and upgrade rehearsal. **Reproduced** with the official images: data from 4.4.30, then 5.0.32 (FCV still 4.4), then 6.0.27 exits 62 with `UPGRADE PROBLEM`; back on 5.0.32, setting FCV to 5.0 lets 6.0.27 start and the test record is kept. Compose named 4.4 up to `v15.0.7`, 5.0.32 in `v15.0.8` and `v15.0.9`. Not covered by the earlier rehearsals, which began on 5.0 data. Proposed for 16.0.0, not ruled: the commands, the symptom and the repair in the guide, a comment beside the image in `docker-compose.yml`, and a release note; the alternative is to leave Compose on 5.0.32. Queue `BFQ-320` |

### BF-18 · the read bound is abandoned on `.limit(0)`

`mongo-read-options.js` = `Object.freeze({batchSize: 1000})` exists because **driver 7 stopped
sending a default `batchSize`** — measured and confirmed: drivers 5 and 6 send `batchSize=1000`
unprompted, driver 7 sends none and lets the server fill to the 16 MB wire limit. The constant is
load-bearing, not cargo.

It stops holding when `.limit(0)` is also set. Requested `getMore` batch sizes, same constant:

```
v5.9.2    1000 x40                          holds
v6.21.0   1000 x40                          holds
v7.6.0    1000 2000 4000 8000 16000 32000   ABANDONED
```

**The `.limit(0)` path is BF-14's path and only BF-14's path.** `findFiltered` calls `.limit()`
only when a caller supplied one, and v1 supplies `opts.count ? parseInt(opts.count) : undefined`
— so `.limit(0)` is reached by `?count=0` and by any unparseable `?count=` (`NaN` →
`toSafeInt(NaN, 0)`). An absent `?count=` never calls `.limit()` and the bound holds. So the two
defects compound on the same request: `?count=0` removes the document limit *and* dismantles the
memory bound that would have made the resulting read survivable.

*Not shipped*: `origin/dev` has `mongodb ^5.9.2` and no `mongo-read-options.js`. Both arrive on
`chore/nightscout-modernization` (`b8fd24c6`). Caught before release.

*Fix*: none needed here. Fixing **BF-14** makes `.limit(0)` unreachable through the API and closes
this as a side effect. Recorded anyway because `findFiltered` is a published interface — a future
caller passing `limit: 0` re-opens it, and `toSafeInt(o.limit, 0)` makes `0` the fallback for
unparseable input. A defensive `if (limit > 0)` in `findFiltered` would also do it.

**With BF-14's fix (merged via PR #8738), stated narrowly.** `.limit(0)` is not reachable
through the v1 API, through the six v1 storage `list()` helpers, or through v3's `?limit=`
(BF-33). The driver-7 batch behaviour itself was **not** re-measured: `origin/dev` pins
`mongodb ^5.9.2` and has no `mongo-read-options.js`, so it cannot be observed there.

**`findFiltered` does not exist on `dev`**, so the suggested defensive guard has no landing site
on that branch. The `dev` equivalent is `lib/api3/storage/mongoCollection/find.js` `findMany`,
whose `toSafeInt(args.limit, 1000)` returns `0` for a literal `0` and then calls `.limit(0)`.
**That path was left alone** — `parseLimit` can no longer produce `0`, so it is unreachable from
the v3 API, but `findMany` is a published interface and a direct caller passing `limit: 0` still
gets an unbounded read. It belongs with whoever owns the seam's limit translation.

*Evidence*: [readOptions across the seam](../../60-research/tenancy/seam-readoptions-2026-09-15.md) §2,
`tools/qc/readoptions-arm.js`, three driver versions against a real mongod.

*Unexplained*: the doubling is measured on the wire, not traced to a line in the driver. That
establishes when it changed, not why.

### BF-19 · the index accelerator changes an answer in `ORDER BY`

The emitted DDL states its own invariant in capitals:

> **THE COLUMNS BELOW ARE AN INDEX ACCELERATOR. THE DOCUMENT IS THE RECORD.**
> Dropping every generated column must not change an answer.

`lib/storage/filter.js` holds that invariant on the `WHERE` side deliberately and demonstrably —
`$exists` always reads `doc #> '{path}'` because a column built from `->>` cannot tell an absent
key from an explicit null, and the randomised differential agrees 3000/3000.

`orderBy()` chooses between **the same two branches** and they do not order the same values the
same way. Identical values in two fields of the same documents, one with a generated column
(`sgv`) and one without (`noise`):

```
postgres sort sgv   (COLUMN)  005 004 003 002 006 001
postgres sort noise (jsonb)   005 004 002 006 001 003
mongod   both fields          004 005 006 001 002 003
```

Three orders where there should be one. The cause is that the typed column is SQL `NULL` for an
absent key, for an explicit null **and for every value of the wrong type**, collapsing three
distinct things into one bucket that then sorts together.

**Client-reachable**: v3's `parseSort` puts the client's unvalidated `?sort=<field>` first in the
chain, so `sql.js`'s own justification — *"every sort this code path issues is on a field that is
one type in practice"* — describes today's callers, not today's reachable requests.

*Corroborated independently.* [`tools/qc/typeguard-arm.js`](../../../tools/qc/typeguard-arm.js)
reached the same defect from the other direction, comparing one field across both branches and
mongod: on single-typed data the shipped translation matches mongod **exactly**, the only one of
five strategies that does; on mixed-typed data a string `sgv` sorts *first* where MongoDB sorts it
last. Two harnesses, two fixtures, one defect.

*Sizing holds the grade down, and it is a deadline rather than a reprieve*: the emitted manifest
flags no ambiguous field on `entries`, the only collection T2.5 implements. `NSCLIENT_ID` is
flagged on `devicestatus`, `profile` and `treatments` — so the exposure arrives **with T2.6**,
which is defined, deliberately unscheduled, in the
[execution plan](../tenancy/multitenancy-decisions.md) Phase 2.

*Fix* — **PRESCRIBED, NEVER RUN. Read this as a proposal, not a solution.** See
[the ordering design](../tenancy/nightscout-seam-ordering-translation.md) §3. Restricting sortable fields to
declared single-typed ones makes the adapter's existing assumption checkable; the alternative is a
type-bucketed sort key, which is real work and still does not handle arrays.

- The ordering design's §3 (*"Sub-problem B — cross-type ordering · open, and harder than it
  looks"*) carries a **recommendation (option O2) conditional on a corpus measurement**, not a
  settled decision.
- O2 is **client-visible**: a v3 request sorting on an undeclared field stops being answered. That
  is a behaviour change a migrating tenant must be told about, not a silent internal fix.

*Evidence*: [T2.5 backend verification](../../60-research/tenancy/t25-postgres-backend-verification-2026-09-15.md) §6,
`tools/qc/pg-backend-arm.js`; and [ordering design](../tenancy/nightscout-seam-ordering-translation.md) §3.1b.

### BF-20 · a `Date`-valued filter bound silently inverts

`scalarize()` converts a JavaScript `Date` to an ISO string before it reaches the adapter. A
`gte <Date>` bound against an ISO-string `created_at` therefore matches **nothing on MongoDB**
(BSON compares only within a type, and Date is not String) and **everything in range on
PostgreSQL** (where both sides are now text). This is divergence class B moved into the value
adapter, where `typedRef()`'s type-bracketing `CASE` cannot see it.

*Not reachable today*: every shipping caller of `findFiltered`, `count` and `deleteMany` was
checked — `lib/server/query.js` emits epoch numbers or ISO strings, never a `Date`. Recorded
because the adapter is a published interface and the next caller may not.

### BF-21 · `bulkUpsert` ignores the mode every caller asks for

`mongoCollection/modify.js` `bulkUpsert(col, ops, options)` takes an options bag whose `mode`
defaults to `'replace'`. `pgCollection/index.js` `bulkUpsert(ops)` **takes no options parameter at
all** and always writes in merge mode.

Measured on one stored document carrying `stale: 'was-here'`, upserted with a document that does
not carry it:

```
bulkUpsert(ops)                      mongod: stale removed   postgres: stale SURVIVES
bulkUpsert(ops, {mode:'merge'})      mongod: stale survives  postgres: stale survives   agree
bulkUpsert(ops, {mode:'replace'})    mongod: stale removed   postgres: stale SURVIVES
```

**Caller census.** Measured by reading each of the nine `bulkUpsert` call sites in `lib/` on
`crm-seam` `81a1f6ce` (read, not grepped: this codebase's leading-comma style puts the options
argument on the continuation line, so a `grep -rn bulkUpsert` hit shows only the opening line):

| mode passed | sites |
|---|---|
| `{mode:'replace'}` | `treatments.js:31`, `:120`; `activity.js:61`, `:102`; `food.js:64`, `:122`; `profile.js:101`; `authorization/storage.js:143` — **eight** |
| `{mode:'merge'}` | `entries.js:168` — **one**, deliberately |
| no options | **zero** |

- **The exception is the dangerous one.** `lib/server/entries.js:168` passes
  `{ mode: 'merge', ordered: true }` deliberately, above a comment saying the two modes are *not*
  interchangeable because that path was `updateOne`+`$set` and a wholesale replace would delete
  stored fields. "Always replace" is therefore not a safe fix: it would make the
  highest-write-volume collection start deleting stored fields.
- **Why it is dormant.** `lib/storage/postgres/generated/` holds `entries.sql` alone, so `entries`
  is the only collection with a PostgreSQL schema, and its single caller happens to request the one
  mode the PostgreSQL adapter hardcodes. The backends agree by coincidence.
- **`ordered: true` is silently dropped too**, by the same missing parameter. It agrees today only
  because the PostgreSQL loop happens to be sequential.
- **The code comment says the right thing and the code beneath it does the opposite.**
  `pgCollection/index.js:275-279`: *"`mode` carries the same difference it does on the other
  backend and **must not be defaulted away**"* — followed at `:286` by `bulkUpsert (ops)` with no
  options parameter and at `:292` by `write(asAst(op.filter), op.doc, 'merge')`, a literal.
- **Scope**: the silent merge reaches `profile` (basal rates, insulin sensitivity, carb ratios) and
  `authorization/storage.js` (subjects and roles), not only `activity` and `treatments`. Not
  separately reproduced on those collections; the mechanism is the one measured above.

**Eight of the nine shipping callers pass `{ mode: 'replace' }` explicitly** and the argument
reaches nothing.

The consequence is an **unremovable field**: any key a client deletes from a treatment, activity,
food, profile or subject document stays in the PostgreSQL row for good. Nothing errors, nothing
logs, and the two backends drift further apart with every write.

*Not yet live, and the deadline is known*: **the exposure arrives with T2.6**, the same deadline as
BF-19 (a defined, deliberately unscheduled task in the execution plan's Phase 2).

*Fix* — **PRESCRIBED, NEVER RUN.** Give the PostgreSQL `bulkUpsert` the same `(ops, options)`
signature and **thread the existing mode through**, or make it refuse a mode it cannot honour.
**Replace is already implemented**: `write(ast, doc, 'replace')` emits
`$N::jsonb || jsonb_build_object('_id', doc -> '_id')` and `replaceOne` already uses it, so the
change is a parameter and a literal. **Its smallness is an argument for doing it before a
migration, not after.**
Silently downgrading a replace to a merge is the one option that should not survive review.

> **A canary is worth more than the fix here**, because the fix is easy to apply and easy to apply
> *wrongly*: an assertion that every `bulkUpsert` call site's declared mode is the mode the adapter
> actually executes, run against both backends. Without it, "always replace" passes review.

*Evidence*: [the write path across the seam](../../60-research/tenancy/seam-write-path-2026-09-15.md) §2,
`tools/qc/write-arm.js`, 23 agree / 4 differ / 0 vacuous.

### BF-22 · a dotted field in `updateOne` stores two different documents

`updateOne(identifier, setFields)` becomes `$set` on MongoDB, where a dot is a **path**. The
PostgreSQL merge treats the same string as a **literal key**:

```
setFields = { 'nested.leaf': 7 }
  mongod     …,"nested":{"leaf":7},…
  postgres   …,"nested.leaf":7,…
```

The PostgreSQL document then holds a key no path lookup will find — not `doc #> '{nested,leaf}'`,
not a generated column, not a client walking the object.

*Reachability*: `lib/api3/generic/patch/operation.js:85` passes the client's PATCH body to
`updateOne`, so this is reachable through `PATCH /api/v3/<collection>/<identifier>` **subject to a
validation layer that was not audited** — which bounds the claim and should be checked before this
is graded any higher. `lib/api3/generic/delete/operation.js:86` passes a fixed
`{isValid, srvModified}` and is safe.

MongoDB's behaviour is not obviously correct either; a client sending `{"nested.leaf": 7}` may
have meant a literal key. The defect is that the backends answer differently and neither refuses.

### BF-23 · the duplicate-key error class crosses the seam

```
mongod     MongoServerError: E11000 duplicate key error collection: …
postgres   DatabaseError: duplicate key value violates unique constraint "entries_pkey"
```

Both refuse the duplicate, which is what matters. But an error class is a driver object, and the
seam exists so that driver objects do not reach callers. `err.code === 11000` is the standard
MongoDB idiom for "already exists" and would silently stop being true.

*Low on evidence*: `grep` for `11000`, `E11000` and `MongoServerError` across `lib/` finds no
caller branching on it. Recorded because the interface is published.

### BF-25 · a body-borne credential is invisible to the tenant claim check

`presentedCredential` decides whether a request carries a credential at all. It reads the
`Authorization` header, `?token=`, `?secret=` and the `api-secret` header — and **not**
`req.body`. Its own comment explains why, and the explanation is the defect:

> `req.body` is deliberately not consulted. This middleware mounts above the body parsers, so a
> token in a body is not visible yet … an opaque credential is exactly the case the
> `requireTokenClaim` default refuses.

It is not refused. `present = false` classifies the request as **anonymous**, and an anonymous
request is passed through. Later, `lib/authorization/index.js:40-50` reads `req.body.token` and
`req.body[0].token` (and the `secret` equivalents) and resolves them against the **process-wide**
`storage.subjects`. `lib/api/entries/index.js:43` mounts a body parser on exactly that route.

Measured on one middleware instance, victim host `bar`:

```
tenant foo's JWT as ?token=          -> 403
the IDENTICAL JWT in the JSON body   -> 200, bound to tenant bar, token intact
```

Same for an opaque access token, `{secret:…}` and `[{secret:…}]`. So tenant A's credential
authorises A's roles against **tenant B's** data — read and write.

*Verified independently at both halves before publishing*: `presentedCredential` does not read the
body, and `lib/authorization/index.js` does.

*Tempering, and it is real*: `fromEnv` already warns at boot that `TENANCY_MODE=multi` is not safe
to serve two people from until T3.3–T3.5 land. This is a pre-release defect on an unfinished mode,
not something shipping to self-hosters.

*The most dangerous part is the comment*, because it tells the next reader this case is already
handled. Fix the sentence even if the code takes longer.

*Regression test to write when fixing* — **not written**: start the real authorization stack with
two tenants' subjects and assert A's token cannot read B's entries. The two halves were established
separately — middleware pass-through measured live, process-wide subject resolution read from
source — and that end-to-end test is the gap.

> **D14 does not close this.** Per-tenant JWT signing
> closes the *signed-token* vector completely and demonstrably. **BF-25's actual vector is an
> opaque access token in the request BODY**, which carries no signature for a per-tenant key to
> fail: `presentedCredential` (`tenant-middleware.js:104-129`) deliberately does not read
> `req.body`, while `apiSecretFromRequest` (`lib/authorization/index.js:72-92`) and the token
> extractor (`:41-47`) do. A body-only credential returns `{present:false}`, passes the check, and
> resolves against the process-wide `storage.subjects` array. **Killing the bug class requires D14
> *and* scoping the subject store under RLS.** The code already knows this —
> `tenant-middleware.js`'s header says `requireTokenClaim` stays a knob *"now waiting on whichever
> task scopes the subject store"*.

*Evidence*: [tenant resolution, adversarial](../../60-research/tenancy/tenant-resolution-adversarial-2026-09-15.md) C1.

### BF-24 · `TRUST_PROXY=false` defeats the forwarded-host guard

> **BF-24 gates a deliverable.** Path-prefix multitenancy over websockets is only achievable by
> having the reverse proxy assert the tenant in a header derived from its own location block (T3.5
> in the execution plan) — which is precisely the mechanism this defect makes bypassable. Decided
> 2026-09-15 (maintainer): **land BF-24 before publishing the nginx recipe**, rather than ship a
> documented configuration that is known to be defeatable.

`fromEnv` refuses a `TENANT_HOST_HEADER` other than `host` with
`if (trust.legacyForwardedHeaders) throw`. That marker is only set on the **compatibility** trust
function — `TRUST_PROXY` unset or empty. `compileTrust('false')` returns a bare `() => false` with
no marker, so the guard never fires:

```
TRUST_PROXY=false  TENANT_HOST_HEADER=x-forwarded-host
Host: foo…   X-Forwarded-Host: bar…    ->  200, bound to bar
```

The client picks its tenant with a header, on another tenant's hostname. The pairing is
contradictory — trust nothing, then read a forwarded header — which is precisely what the guard
exists to catch.

*Fix* — **none prescribed.** A starting point, not tried: refuse the pairing at boot rather than at
request time, because a contradictory configuration is contradictory before any request arrives.

*Evidence*: same report, H3.

### BF-26 · the HTTPS redirect drops the tenant path prefix

`lib/server/app.js:132` builds `https://${host}${req.url}` and is mounted **below** the tenant
middleware, which has already stripped the prefix from `req.url`:

```
GET /foo/api/v1/entries?count=10
  -> Location: https://apex.org/api/v1/entries?count=10   (slug `api` -> 404)
```

`INSECURE_USE_HTTP` defaults false, so in path mode this is on by default. Availability rather
than isolation. *Fix*: use `req.tenantPathPrefix` or `req.originalUrl`.

*Evidence*: same report, M2.

## 1c. Missing capabilities

Not defects — **absent features** with a bounded, measured scope that ship to every operator and
are landable independently. Kept separate so §1's criterion ("a defect in the current release")
keeps meaning something.

| id | capability | where | scope | status |
|---|---|---|---|---|
| **CAP-01** | **Base-URL / sub-path mounting.** Nightscout cannot be served from a sub-path — `apex.org/nightscout/` behind an `nginx` `proxy_pass` — because nothing in the tree resolves URLs relative to a mount point | client call sites + redirect + Socket.IO client option | 6 client sites, 1 redirect, 1 socket option | open |
| **CAP-02** | **No importer, and no Mongo→PostgreSQL loader.** The outbound half is built — `exportTenant` is a streaming server-side cursor in one repeatable-read transaction that declares its covered-table list before any row — and there is no counterpart anywhere | `lib/admin/platform-store.js:386` (export exists) vs `lib/admin/`, `bin/`, `tools/` (no import) | one loader, plus whatever decides the BSON→jsonb transform (see BF-19/BF-20/BF-21) | open |

### CAP-01 · sub-path mounting

**There is no base-URL support at all.** No `baseUrl`, `basePath` or `SCRIPT_NAME` anywhere in
`lib/`, `views/` or `static/` — measured 2026-09-15. `env.settings.baseURL` exists but is used
only to build *outbound* callback URLs (`lib/plugins/pushover.js:45`), never for anything the
browser loads.

The long-standing reputation of this as a swamp is not borne out; the sites are enumerable:

| site | what it hardcodes |
|---|---|
| `lib/client/index.js:61` | `'/api/v1/status.json'` |
| `lib/client/careportal.js:398` | `'/api/v1/treatments/'` |
| `lib/client/boluscalc.js:544` | `'/api/v1/treatments/'` |
| `lib/client/boluscalc.js:598` | `'/api/v1/food/'` |
| `lib/client/hashauth.js:198` | `'/api/v1/verifyauth'` |
| `lib/client/adminnotifiesclient.js:17` | `'/api/v1/adminnotifies'` |
| `lib/server/app.js:132` | the HTTPS redirect rebuilds from `req.url` — **this is BF-26**, and it is the one part of CAP-01 that is a defect rather than an absence, so it can land first and on its own |
| Socket.IO client | connects to the default `/socket.io/` |

**This is a single-tenant capability and it is the wrong tool for tenant discrimination.** Getting
sub-path mounting right does not make path-prefix *tenancy* work over websockets, because a
Socket.IO handshake carries the engine path and that path is a client option — see T3.5 in the
[execution plan](../tenancy/multitenancy-decisions.md). Path-as-tenant needs the
proxy to assert the tenant in a header regardless of how good base-URL support becomes. Keeping
the two apart is what makes each of them small.

*Requested by*: the maintainer, as a long-standing goal predating this programme.


### CAP-02 · no importer, and no Mongo→PostgreSQL loader

**Measured 2026-09-15** on `crm-seam` `81a1f6ce`: grep across `lib/admin/`, `bin/` and `tools/`
for an importer, a loader, or a `mongoexport`/`mongodump` consumer outside vendored
`node_modules` returns nothing that loads data *in*. The one hit —
`tools/rehearse-database-upgrade.py:76`, which shells out to `mongodump` — is a Mongo→Mongo
5→6→7→8 upgrade and backup-restore rehearsal, not a seam loader. It is worth citing as prior
art for the rehearsal shape, and it is not the missing piece.

`exportTenant` was read verbatim, including the `onCollection` comment explaining why an export
must declare its own coverage before emitting rows.

**Why this is a capability and not a defect**: nothing is wrong; a thing that hosted-tenant
onboarding needs does not exist. It is filed because the execution plan currently lists per-tenant
export under "Endpoints (proposed, to be argued)" — it is **implemented** — and says nothing about
import, so the asymmetry is invisible to a reader of either document. The transform the loader
would use is itself unsettled: see the measured correction in
[the hosted migration plan](../../40-migration/mongodb-to-postgres-hosted-2026-09-15.md) §4.3, where
`scalarizeDoc` was shown to turn `Long`, `Decimal128`, `Binary`, `Int32` and `Timestamp` into jsonb
**objects**, which the generated columns then read as SQL `NULL` with no error.

*Blocks*: any hosted-tenant onboarding. *Related*: BF-19, BF-20, BF-21, T2.6.


## 2. Detail

### BF-69 · the quick-pick chooser is built once, from nothing, and never rebuilt — **merged 2026-09-23** (PR #8756)

Found 2026-09-17 by the maintainer in a browser.

The Bolus Wizard's quick-pick dropdown offers only `(none)`. The food records are present —
`client.sbx.data.food` holds them, and *Add food from database* lists them correctly, because
`fillForm` reads the sandbox at click time. The chooser does not, because it is populated once and
never again.

Measured 2026-09-17, dev-mode instances, identical 8-record seed, driven through Chrome:

| build | `sbx.data.food` | chooser after clicking the Bolus Wizard |
|---|---:|---|
| `a8888f0d` (dev) | 8 | `["(none)"]` |
| `rc/2026-09-dev-cycle` (8 units incl. `bf/food`) | 8 | `["(none)"]` |

**Mechanism.** `lib/client/index.js`:

```
:239  client.sbx = sandbox.clientInit(client.ctx, client.now);   // EMPTY
:323  client.boluscalc = require('./boluscalc')(client, $);      // -> loadFoodQuickpicks(), reads []
:596  client.sbx = sandbox.clientInit(...);                      // replaced, WITH data
:637  client.boluscalc.updateVisualisations(client.sbx);         // does NOT rebuild the chooser
```

`git grep loadFoodQuickpicks` finds the definition and **one** call site, at construction. So the
chooser is built from zero records before any data has arrived, and nothing rebuilds it.

> **SEQUENCING CONSTRAINT — this fix must not ship before `bf/food` (#8735).** Met: #8735 has been
> in `dev` since 2026-09-20.
>
> The same one-line change was applied to `a8888f0d` **without** `bf/food` and measured: the
> chooser then offered **eight** entries — every plain food plus the quick pick the user
> deliberately hid — and selecting them produced **five** `Cannot read properties of undefined
> (reading 'foods')` page errors.
>
> BF-35's dose consequence is latent today *only because this defect hides it*. Repairing the
> chooser alone converts a high-severity latent defect into a live one, in a bolus calculator.
> Ship BF-69 with BF-35, or after it — never before.

**What an operator sees.** The Bolus Wizard's quick pick list is empty, so saved quick picks cannot
be used at all; foods have to be added one at a time from the database instead. Nothing displays a
wrong number — the feature simply does not work. None of this is medical advice; if you rely on
quick picks for meal dosing, raise it with your care team as well as your settings.

**Merged 2026-09-23** via PR #8756 (merge `c11888ed`; branch `bf3/quickpick-rebuild` `83cfff14`, one
commit on `74fc6619`, which carries #8735; [evidence](../../60-research/remedial/bf69-quickpick-rebuild-2026-09-23.md)).
The chooser is rebuilt in `prepare()`, when the drawer opens, and nowhere else: an option's value is
an index into the quick-pick array, so rebuilding on a data update while a pick is selected would
move the index under the selection, which is BF-35's failure class. The `change` handler is bound
once at construction; a one-line version that only calls `loadFoodQuickpicks()` from `prepare()`
leaves the binding inside `loadFoodQuickpicks` and stacks one more handler per open (4 after 3
opens, measured). Suite 2394/0/3 on Node 20 and 22,
exactly +8. In a browser each pick enters its own carbs (45, 70, 20 g), hidden picks are not
offered, and BF-35's probes still pass. The Bolus Wizard is shown only when `SHOW_PLUGINS` lists
`boluscalc`, and only to a viewer who may create treatments. A food changed after a page has loaded
still does not reach that page until it reconnects: that is BF-93, not this entry.

### BF-01 · `count/entries/where` silently matches nothing — **merged 2026-09-18** (PR #8738)

`aggregate.js:21` calls `find_options(opts)` with **one argument**, so the collection's
`queryOpts` never arrive and `lib/server/query.js` falls back to its defaults — `dateField:
'date'`, no `useEpoch`. The two paths then inject different types for the same window:

```
list  path (useEpoch:true):  {"date":{"$gte":1789099222823}}              <- number
count path (defaults)     :  {"date":{"$gte":"2026-09-11T04:00:22.824Z"}} <- ISO string
```

`entries.date` is declared `number`, and **MongoDB compares only within a BSON type**, so the
injected two-day window excludes every document rather than bounding it. The endpoint returns
`200` with a count of zero.

*Evidence*: [seam interface](../tenancy/nightscout-storage-seam-interface-2026-09-14.md) §4.3.1, verified by
running `query.js` directly. Independently reconfirmed as a general class by the
[three-arm validation](../../60-research/tenancy/seam-filter-ast-three-arm-validation-2026-09-14.md) §3 class B.

*Fix, merged via PR #8738*: `bf/reads` `4772b983`. `aggregate()` now calls **`api.query_for(opts)`** — the same
function the matching list endpoint uses — rather than passing `queryOpts` as a second copy that
has to be kept in step. No fallback to `find_options(opts)`: a collection that registers
`aggregate` without a `query_for` should fail loudly, because a silent fallback is the defect.

*Reproduced live.* `GET /api/v1/count/entries/where` returned `200 []` with
20 entries stored. **`count/treatments/where` was affected too**, and worse: the defaults put the
window on `date` rather than on `created_at`, so the filter lands on the wrong field entirely.
And on **entries only**, a request that names its own bound (`?find[date][$gte]=`) was already
correct, because `default_options` happens to set `walker = {date: parseInt, sgv: parseInt}` — so
the defect fires on entries when the client supplies *no* date constraint, which is the default
and commonest shape. [Report](../../60-research/remedial/bf01-13-14-15-read-defects-2026-09-15.md) §1.

### BF-02 · `insulin` and `carbs` bounds truncated

**Merged 2026-09-18** via PR #8737 (merge `025f1310`); repaired by plan T0.5 on `bf/coercion` `f829ea11`, emitter `tools/nsschema/emit/coercion_emit.py`, write-up in [T0.5](../../60-research/remedial/t05-schema-driven-coercion-2026-09-15.md).

`treatments.js` coerces query values through a hand-maintained per-collection `walker`:

```js
walker: { insulin: parseInt, carbs: parseInt, glucose: parseInt, ... }
```

`specs/nsschema/treatments.model.json` declares `insulin` and `carbs` as `number`, not integer.
So `find[insulin][$gte]=1.5` becomes `{"insulin":{"$gte":1}}` — **a query for boluses of at
least 1.5 units returns boluses of 1.0 units.**

**This is a data-correctness defect with review implications.** Anyone using the API to review
therapy data — a report tool, a clinician export, a caregiver checking what was delivered —
gets records that do not match what they asked for, with no error. It warrants a release note
rather than a silent fix. It is not, in itself, advice about dosing, and nothing here should be
read as such; the point is narrower and worse — **the data returned does not answer the
question asked.**

**Measured**, not asserted: `treatments.insulin` was observed as **142,360 fractional values
against 2,791 integer ones** across 11 sites — 98 % of its non-null values are fractional. So
`parseInt` on the bound is not a rounding nicety.

*Evidence*: [execution plan](../tenancy/multitenancy-decisions.md) §3.4, and
[the coercion drift measurement](../../60-research/remedial/query-coercion-drift-2026-09-14.md) §2 Tier 1.

### BF-03 · Numeric filters that silently match nothing

**Merged 2026-09-18** via PR #8737 (merge `025f1310`), repaired by plan T0.5 on `bf/coercion` `f829ea11` — `devicestatus` (99 fields) and `profile` (10) are typed from the schema, as are the fields `entries` and `treatments` were missing. The fix drops `query.js`'s default walker for a collection that names a schema, which costs `activity` its numeric `date` filter: that is BF-106. Write-up in [T0.5](../../60-research/remedial/t05-schema-driven-coercion-2026-09-15.md).

**`food` and `activity` are not affected in the way this entry's title says:**

* **`food` reaches `lib/server/query.js` at no point.** `lib/server/food.js` exposes `list(fn)`, `listquickpicks(fn)` and `listregular(fn)` — none takes query options — and `lib/api/food/index.js` passes none. v1 `/food` accepts no filters at all, so there is no under-coercion to fix. (Its numeric fields are also `['number','string']` unions in the model, because the built-in client writes form-encoded; that is BF-16.)
* **`activity` has no numeric field to fix.** Its model has exactly two leaves, `_id` and `created_at`, both strings. The collection is open-bodied, so a deployment may hold numbers there, but nothing declares them and the table will not guess. It is wired to the table with a legitimately empty entry, so it starts working the day the model gains a field.

The walkers on 15.0.8:

| collection | `walker` |
|---|---|
| entries | 7 fields, all `parseInt` |
| treatments | `insulin carbs glucose` → `parseInt`; `notes eventType enteredBy` → regex |
| profile | `{}` — empty |
| **devicestatus, activity** | none of their own; they inherit `query.js`'s *default* walker, `{ date: parseInt, sgv: parseInt }`, because neither sets `walker` and `default_options` fills one in |
| **food** | none, and no query options reach it (above) |

A field with no `walker` entry stays a **string**, and MongoDB's type ordering means a numeric
field never matches a string bound. So on `devicestatus` and `activity` **every numeric filter
other than `date` and `sgv` matches nothing and returns 200**:

```
devicestatus  uploader.battery $lt=50   ->  {"uploader.battery":{"$lt":"50"}}   <- still a string
entries       delta            $gte=1.5 ->  {"delta":{"$gte":"1.5"}}            <- still a string
```

**Fixing this is user-visible in the good direction**: queries that silently returned nothing
start returning rows. Release-note it, so it arrives as a fix rather than as a surprise.

*Fix*: plan T0.5 — emit a coercion table from `specs/nsschema/*.model.json` (a sixth emitter,
`tools/nsschema/emit/coercion_emit.py`, `make schema-emit`) and drive the walker from it, instead
of four hand-maintained lists that drift. Merged via PR #8737.

**The gap is 158 disagreements** — 147 under-coercions, 8 over-coercions, 1 stale entry, and 2
collections with no model at all. Graded by corpus evidence in
[the coercion drift measurement](../../60-research/remedial/query-coercion-drift-2026-09-14.md) §2, because
they are **not** 158 equivalent bugs: `entries.sgv` is declared `number` but was observed as
895,418 integers and **zero** fractional values, so truncating its bound harms nobody today.

> **Three-arm validation.** T0.5 is a v1 bug fix and also a
> **precondition for the seam's backend-equivalence claim**: with correctly-typed values, all
> three arms agree 3000/3000; with mistyped ones, four divergence classes open, two of which
> produce *different data* depending on which backend a deployment runs.
> See [three-arm validation](../../60-research/tenancy/seam-filter-ast-three-arm-validation-2026-09-14.md) §4.

### BF-14 · `?count=0` is an unbounded read — **merged 2026-09-18** (PR #8738)

API v1 builds its limit in five places with one expression:

```js
limit: opts && opts.count ? parseInt(opts.count) : undefined
```

A truthiness test **on a string**, then `parseInt`. `'0'` is a non-empty string, so it passes the
test; `parseInt` yields `0`; and **MongoDB defines `.limit(0)` as "no limit"**. `?count=0` returns
the whole collection. Measured on a ten-document collection: `count=0` -> 10 rows.

Two more from the same expression: `count=-3` silently returns 3 documents (MongoDB reads a
negative limit as legacy single-batch semantics), and `count=1e2` returns **one** document
because `parseInt('1e2')` stops at the `e`.

Not a seam regression — `origin/dev` chains `this.limit(parseInt(opts.count))` and reaches the
identical driver call.

*Do not copy v3's validation*: v3's `parseLimit` bounds-checks the raw string with `isNaN`/`<=`
and then converts with `parseInt(_, 10)`; the two readings disagree, so `?limit=0x10` passes the
ceiling as 16 and arrives at the driver as `.limit(0)`. That is
**[BF-33](#bf-33--v3s-limit-has-the-same-hole--merged-2026-09-18-pr-8738)**, found while fixing this one.

*Fix, merged via PR #8738* (`bf/reads` `06b133a7`), in two layers: a `validateCount` middleware in
`lib/api/index.js` in front of every v1 route, and `lib/server/count.js`, one reading of the rule,
used by the six `list()` helpers and by `profile.list()`, so that a caller reaching the storage
modules directly cannot produce `.limit(0)` either. **No upper bound was introduced**, because the
census below records `count=100000` and `count=9999999` being sent deliberately. Measured before
the fix, 24 documents stored: `count=0` -> 24 rows, `count=abc` -> 24 rows, `count=1e2` -> 1 row,
`count=-3` -> 3, `count=0x10` -> 16 (v1's `parseInt` has no radix), `count=2.5` -> 2.

*The rule on `origin/dev` `153e5658`* (read from `lib/api/index.js` and `lib/server/count.js`;
PR #8738 as amended by PR #8748, merged 2026-09-23, and PR #8761, merged 2026-09-24):

- **Reads (`GET`/`HEAD`)**: `count` must be a whole number, 0 or greater, otherwise `HTTP 400`.
  `count=0` with a `find` that bounds one date field from both sides returns the whole window;
  `count=0` without such a window is dropped, so the endpoint's default applies (setting
  `API_V1_COUNT_ZERO_WINDOW`, default `true`; with it `false`, `count=0` returns `[]`). A whole
  number followed by `?` and other text, the shape oref0 sends, reads the number (setting
  `API_V1_COUNT_LEADING_NUMBER`, default `true`; with it `false`, `400`). Both tolerated shapes
  answer with a deprecation warning.
- **Deletes**: `count` must be a whole number, 1 or greater, otherwise `HTTP 400`.
- **Saves and updates** ignore `count`.
- `lib/server/count.js` answers a zero it is handed directly with no documents and never calls
  `.limit(0)`.

*Also relevant to the seam*: `findFiltered` falls back to `toSafeInt(o.limit, 0)`, and `0` is the
value that means unbounded. `findMany`, in the same file, defaults to `1000`.

*Evidence*: [limit and projection](../../60-research/tenancy/seam-limit-and-projection-2026-09-14.md) §2,
`tools/qc/shape-arm.js`, against a real mongod.

*Compounds with [BF-18](#bf-18--the-read-bound-is-abandoned-on-limit0)*: the same `.limit(0)`
that makes the read unbounded also makes driver 7 abandon `READ_OPTIONS`, so the batch size
doubles as the read runs. Fixing this entry closes that one — **narrowly**. See BF-18 for what was
and was not established.

**Graded high** because the answer differs by backend. Measured end to end through the shipping
`lib/server/entries.js` `list()`: `?count=0` returns **10 rows on MongoDB and 0 rows on
PostgreSQL** — an empty `200` on a glucose read. `?count=abc` behaves identically, because
`parseInt` yields `NaN`, which passes the `!== undefined/null` gate and reaches
`toSafeInt(NaN, 0)`. And `?count=-3` is a `2201W` — an HTTP 500 — against 3 rows on MongoDB.

*Reachability* (census, 2026-09-14): `tools/qc/v1_count_census.py` over 10 client projects:
**274 `count=` occurrences, no literal `count=0`**. 86 % are literals (`1 … 9999999`); 9 % are
computed at request time, which is where the exposure sits — nothing bounds a computed count away
from zero, and `oref0` has four such sites. An unbounded read is not a novel load for a server whose
clients already send `count=100000` and `count=9999999` deliberately; on MongoDB alone it returns
no wrong data. The later consumer survey found two clients that do send `count=0` or a count with
trailing text (GluPredKit and oref0), which is what PR #8761 tolerates
([consumer survey](../../60-research/remedial/consumer-impact-15.0.9-2026-09-23.md)).

### BF-15 · `?fields=` with a dotted path returns `{}` — **merged 2026-09-18** (PR #8738)

v3 projects in two stages. `storageProjection()` is handed to the driver, so MongoDB's
dotted-path rules apply and a **nested** document comes back. `applyProjection(doc)` then deletes
any **top-level** key not string-equal to something the client typed. A dotted request survives
stage one and is destroyed by stage two:

```
?fields=uploader.battery
  _id 1  from driver           {"_id":1,"uploader":{"battery":80}}
         after applyProjection {}          <- driver returned uploader; DESTROYED
```

The data is read, paid for, and discarded. The client gets `200` and an empty document.

`uploader.battery` is the canonical nested field in Nightscout and `devicestatus` is the
collection people query for it, so this is an ordinary request, not a contrived one.
Comma-separated top-level fields are unaffected, which is why it has gone unnoticed.

*Fix*: `applyProjection` must compare on paths rather than top-level keys — keep a key when any
requested field equals it or is prefixed by it plus `.`, and prune within the subtree. Either
that, or reject a dotted `fields` with `HTTP 400` rather than answering `200` with nothing.

*Fix, merged via PR #8738*: `bf/reads` `12207df3` — the first option, path comparison with subtree pruning.
The prune recurses into **array members** the way the driver's own dotted projection does, so
`?fields=foods.name` works as well as `?fields=uploader.battery`. Comma-separated top-level fields
take exactly the path they took before. Reproduced live before the fix: `200` with `{}`.
[Report](../../60-research/remedial/bf01-13-14-15-read-defects-2026-09-15.md) §4.

*Evidence*: [limit and projection](../../60-research/tenancy/seam-limit-and-projection-2026-09-14.md) §3.3,
produced by running the shipping `fieldsProjector.js` against real mongod documents.

*Checked*: the system fields `storageProjection` adds and `applyProjection` removes are **not**
dead work — `col.resolveDates(doc)` consumes them in between
(`lib/api3/generic/search/operation.js:46-47`).

### BF-29 · a misspelt or file-named `ENABLE` entry disables a plugin silently

```
lib/plugins/index.js:140   return enable && enable.indexOf(plugin.name) > -1;

lib/plugins/insulinage.js:9          name: 'iage'
lib/plugins/boluswizardpreview.js:11 name: 'bwp'
lib/plugins/cannulaage.js:10         name: 'cage'
```

`ENABLE` is matched against the **registered plugin name**, which for five of the alarm plugins
differs from the file name. An unknown entry produces no warning, no log line and no error — the
plugin is simply absent.

**Why this is a defect and not documentation.** The failure is invisible in exactly the direction
that matters: an operator who intended to enable an age or bolus-wizard alarm sees a working site
with that alarm permanently off. Nothing on the status page distinguishes "not enabled" from
"misspelt".

**Found independently twice**: two harnesses built to exercise these alarm plugins both measured
them as inert before the naming rule was noticed.

*Fix*: warn at registration for any `ENABLE` entry matching no plugin name, and suggest the
nearest registered name.

**Merged 2026-09-20** via PR #8739 (merge `7a5561f4`; `bf/alarms` `99e46a52`). Scanning every
plugin module `lib/plugins/index.js` requires and comparing the file name to the `name:` it
registers gives **six** mismatches, including `basalprofile` → `basal`. The warning is
suggestion-only on purpose: warning about *every* unmatched entry produces **six warnings on a
stock install**, because `ENABLE` also carries features that are not plugins (`delta`,
`devicestatus`, `food`, `cors`) and plugins registered on only one side of the client/server
split. A test walks `lib/plugins/*.js` and fails if a seventh mismatch is added without an entry
in the table.

*Evidence*: [alarm-critical slice](../../60-research/tenancy/alarm-critical-slice-2026-09-15.md),
[ns-evaluator spike](../../60-research/tenancy/ns-evaluator-spike-2026-09-15.md),
[BF-28/29/31 alarm delivery](../../60-research/remedial/bf28-29-31-alarm-delivery-2026-09-15.md) §2.

### BF-28 · `insulinage` can never raise an urgent alarm

One identifier, and the plugin's most important branch is dead:

```
lib/plugins/insulinage.js:92    if (insulinInfo.age >= insulinInfo.urgent) {
lib/plugins/insulinage.js:93      sendNotification = insulinInfo.age === prefs.urgent;

lib/plugins/cannulaage.js:87    if (cannulaInfo.age >= prefs.urgent) {
lib/plugins/cannulaage.js:88      sendNotification = cannulaInfo.age === prefs.urgent;
```

`urgent` is set on **`prefs`** (`:19`, `sbx.extendedSettings.urgent || 72`), never on
`insulinInfo`. So line 92 evaluates `age >= undefined`, which is always `false`, and the urgent
branch is unreachable — while line 93, one line below, reads `prefs.urgent` correctly. The three
sibling age plugins (`cannulaage`, `sageage`/`sensorage`, `batteryage`) all use `prefs.urgent` on
both lines.

**Consequence**: a person who has set an urgent insulin-reservoir age threshold never receives the
urgent notification. The warning branch is unaffected, so the failure is partial and quiet — the
plugin looks like it works.

*Found*: incidentally, during the `ns-evaluator` spike (T4.4), while ablating alarm producers —
not looked for. Pinned by a check in that harness: at 72 h the plugin requests nothing; at 48 h it
requests WARN.

*Fix*: `insulinInfo.urgent` → `prefs.urgent`. One identifier, and it matches three siblings.

This branch has never executed in any deployment, so repairing it starts emitting an URGENT level
that no operator has seen, on a threshold they may have set years ago. It is release-noted as a
behaviour change, not shipped as a typo fix.

**Merged 2026-09-20** via PR #8739 (merge `7a5561f4`; `bf/alarms` `8714093b`), with a release
note. Measured through the real sandbox at four ages: 72 h requested **nothing** before and the
URGENT overdue notification after. At **80 h**, and at every age past the threshold, the plugin
reported level **WARN** rather than URGENT before the fix, so the severity was wrong for as long as
the reservoir stayed overdue, not only during the hour the notification would have fired. **No grace period**, argued from evidence: the notification is already gated on the
operator having set `IAGE_ENABLE_ALERTS`, README documents `IAGE_URGENT` as issuing exactly this
warning, `cannulaage` has always fired on the identical default of 72, and a grace keyed on the
threshold having been set explicitly would leave the most exposed operators — the ones who
enabled alerts and trusted the default — exactly where the bug left them.

*Evidence*: [ns-evaluator spike](../../60-research/tenancy/ns-evaluator-spike-2026-09-15.md),
`tools/qc/ns-evaluator-arm.js`,
[BF-28/29/31 alarm delivery](../../60-research/remedial/bf28-29-31-alarm-delivery-2026-09-15.md) §1 and §4.

> **Two things a release note for this must state (from the semver review):**
>
> 1. **The push alarm is opt-in and OFF by default.** `iage.getPrefs` sets
>    `enableAlerts: sbx.extendedSettings.enableAlerts || false`, the notification is built only
>    under `if (prefs.enableAlerts && sendNotification && insulinInfo.minFractions <= 20)`, and
>    `IAGE_ENABLE_ALERTS` defaults to false. A note saying "operators will start receiving an alarm
>    they have never received" is **wrong for most households** — it reaches only deployments that
>    turned alerts on.
> 2. **What *does* reach everyone is the pill.** `insulinInfo.level = levels.URGENT` is assigned
>    inside the property producer, **outside** the `enableAlerts` guard, and `updateVisualisation`
>    reads it and sets `pillClass` to `urgent`. So on every deployment the on-screen Insulin Age
>    pill turns urgent-red once the reservoir passes `IAGE_URGENT`, with no opt-in. That is the
>    change to describe first, and it is a *visual* change, not a sound.
>
> **And the notification is requested only in one window, not continuously** —
> `sendNotification = insulinInfo.age === prefs.urgent` is exact equality and this fix did not
> touch it. That is **BF-52**, family-wide and older than this entry.

### BF-04 · No operator allowlist on API v1

`lib/server/query.js:157` builds the filter with `traverse` type-coercion, injects a date
constraint, and **returns it to the driver with no operator allowlist**. Whatever
`find[x][$op]` a client sends reaches MongoDB — `$where`, `$expr`, an unbounded `$regex`.

**Severity.** Measured on `origin/dev` `a8888f0d` against `mongod 7.0`: a caller-supplied
top-level `$where` operand reached the driver unchanged, and the driver **executes it**.
Server-side JavaScript is enabled by default in `mongod`, the top level of `find` is never walked
by the type coercer, and the route is gated only on `api:entries:read` — which
`AUTH_DEFAULT_ROLES=readable`, the shipped default, grants without a token. This is code execution
against the database, as well as ReDoS and full-scan exposure.

**Fix, merged 2026-09-18 via PR #8743** (merge `1a36f023`; `bf/operators`, queue item P0-K), two
commits split at the revert boundary: `3e8ce695` refuses `$where`/`$function`/`$accumulator` with
their own message and adds the shared 400 responder; `71506cf8` is the allowlist proper. The seam
branch's `fromMongo` (commit `68ffbd66`) repairs the same defect structurally — an AST that cannot
represent an unlisted operator is the allowlist — and
`lib/storage/assert-no-query-javascript.js` is carried across byte-identical at the same path, so
landing this ahead of the seam costs the seam branch nothing.

- **The accept set is the seam's, exactly** — `$eq $ne $gt $gte $lt $lte $in $nin $exists $regex`
  (`$options`) on a field, `$and`/`$or` at the top including the indexed form Trio sends. Not
  trimmed to the census's measured seven, because the census measured client *source*. Matching the
  seam makes this one narrowing instead of the first of two.
- **It refuses one operator that works on 15.0.8** — `$expr`, reachable through `/api/v1/profiles/`.
- **`$type` is allowed**, the one departure from the seam's set: `readTypeOperand()` (from #8737)
  makes `find[sgv][$type]=2` arrive as the number `2`, without which the request is an HTTP 500
  (measured against mongod 3.6.8 and 7.0.43; BF-68). `$type` executes nothing and reads nothing
  outside the document. When the seam lands its AST needs a `$type` node, or v1 narrows by one
  operator then. `$not` and `$text` stay refused. Report §2.2.
- **PR #8737 alone does not refuse `$where`.** `$where` is in that branch's `NON_VALUE_OPERATORS`
  table as an exemption from conversion, not a refusal. Top-level and `$or`-wrapped `$where` build
  byte-identically on `dev` and on `bf/coercion`; the only rows that differ are `$where` and
  `$regex` nested under a field, which `mongod` rejects, so the delta is inert.

**It does not close the reported NoSQL-injection advisory.** Of that advisory's three
proofs-of-concept only `$where` is refused. The other two are filed and reproduced with controls:
**BF-71** (the date window) is `low` and not a privilege boundary — the allowlisted, documented
`find[date][$gte]=0` returns the identical records on the identical authorisation, and every form
is 401 under `AUTH_DEFAULT_ROLES=denied`; **BF-72** (`$regex`) is an availability defect, measured
at 60–71 s of database CPU against a 22 ms control, and is open.

*Evidence*: {M} §6.5; seam interface §8.2;
[BF-04/BF-70 report](../../60-research/remedial/bf04-bf70-operator-allowlist-2026-09-18.md).

### BF-05 · Debug logging on the count request path — **merged 2026-09-18** (PR #8738)

```js
console.log('$match query', query);
console.log('AGGREGATE', groupBy);
```

Unguarded, on both `dev` (`a8888f0d`) and `chore/nightscout-modernization` (`0a4109f6`), so
every `/api/v1/count/*` request writes the constructed filter to stdout. Two problems: it is
noise the modernization branch's own quiet-logging work (`c2ac743c`) set out to remove, and a
filter can carry values a deployment would rather not have in its logs. **Route through the
existing logger at debug level, or delete.**

*Fix, merged via PR #8738*: `bf/reads` `3b588098` — **deleted**. `aggregate.js` has no `env` handle, so gating
them on `env.debug.logging` would mean threading `env` through a shared module for a debug print,
and `/api/v1/echo/*` already exists for inspecting how a query string becomes a filter.
[Report](../../60-research/remedial/bf01-13-14-15-read-defects-2026-09-15.md) §2.

*Same shape, not fixed*: `lib/authorization/storage.js:113` (present on `bf/auth` too, by grep) has an unguarded
`console.log('Loading', opts)` on the auth-storage read path. It logs query options rather than
user-supplied filter values, so it is left for an operator's judgement rather than given an id.

### BF-06 · Untyped `/api/v1/entries` read costs 42×

`?count=10` costs **0.83 ms** without `find[type]` and **0.02 ms** with it, for a byte-identical
response, because `ctx.cache.getData('entries')` deep-clones the whole 48-hour array before
anything is sliced. *Fix*: slice first, then clone the slice — the documents handed out are
still clones, so the defensive property is preserved. *Evidence*: {R} §12.2. Plan T0.2.

**Merged 2026-09-20** via PR #8740 (merge `49f562d8`; `bf/cache` `ddcdb1a8`). Re-measured baseline reproduced the figure exactly
(0.837 ms vs 0.020 ms, 42.0×). The untyped branch now reads through a new `cache.getDataRef`,
which returns a fresh array of the cache's own documents; the response is still cloned out of the
slice. **0.025 ms p50 at `count=10`, 0.7× the typed branch.** Byte-identity is asserted, not
argued: the same HTTP request is made twice, once with the old cloning read patched back in, and
the bodies compared. Write-up in
[T0.2/T0.3](../../60-research/remedial/t02-t03-cache-clone-2026-09-15.md).

### BF-07 · `cache.insertData` round-trips the whole retained array

> **Partially reverted on the modernization branch (measured 2026-09-21).** `chore/nightscout-modernization` `b1bdaca0` keeps `getDataRef`
> in `lib/server/cache.js` and both `lib/data/dataloader.js` callers, but its
> `lib/api/entries/index.js` reverted to `getData`. Measured: `origin/dev` has **7** occurrences
> of `getDataRef` under `lib/`, `b1bdaca0` has **6**, and the missing one is the
> `/api/v1/entries` read path — which is the path this entry is about. It came in through
> `e3b22034`, Andy Low's dev-into-modernization merge, where the same hunk collided with cut 3's
> independently-written `inMemoryPossible` gating. The locally prepared rebase branches
> (`rt/cut1`…`rt/cut4`, queue item RT-REBASE) keep all 7 and do not copy the revert. **Raise it
> against `e3b22034` before cut 5 ships**, because nothing downstream will notice: the function
> still exists, two of three callers still use it, and no test asserts the third.


`insertData` returns `getData()` — a JSON round-trip over the **whole** retained array, per
datatype, per cycle: **4.08 ms**, 65 % of the post-#8733 load cycle.
**Resolve `dataloader.js:204` first** — `if (!element.mills) element.mills = element.date` writes
to the element, so a shallow copy changes behaviour there. The measurement sizes the prize; it
does not license the patch. *Evidence*: {R} §12.3. Plan T0.3.

**Partly merged 2026-09-20** via PR #8740 (merge `49f562d8`; `bf/cache` `4f86bab1`) — **3.747 ms →
2.657 ms per cycle, not below 1 ms**, and the shortfall is a decision rather than an omission.

`dataloader.js:204` resolved first: **the write is dead.** All three
branches below it take `mills` from `element.date`, and the array is discarded when the loop
ends, so under the clone regime it wrote to a throwaway copy that nothing read. It is removed,
and a test runs a real load cycle and asserts the cached documents come back byte-for-byte as
they went in — it fails if the write returns.

The three call sites then split. **entries** performs no writes once the dead one is gone;
**treatments** hands its array to `idMergePreferNew`, which deep-clones what it is given and
never writes to it, so `insertData`'s clone was the first of two identical clones. Both read by
reference now (0.845 → 0.035 ms, 0.397 → 0.017 ms). **devicestatus keeps `insertData`**: its
caller rewrites `uploaderBattery` into `uploader` on every document and `mergeProcessSort` writes
`_id` and `mills` on top, on documents that then live in `ddata` for the life of the process.
That is 2.6 ms of the remaining 2.66, and taking it means proving no consumer anywhere in the
plugin tier writes to a device status document — a larger claim than this change would make.

The by-reference accessors are sound because **the cache already clones on the way in**:
`mergeCacheArrays` → `idMergePreferNew` → `JSON.parse(JSON.stringify(newData))`, so a normalising
clone on the insert path is redundant (deleting one turned no test red). Write-up, including the non-vacuity runs, in
[T0.2/T0.3](../../60-research/remedial/t02-t03-cache-clone-2026-09-15.md).

### BF-08 · No start jitter in `nightscout-connect` — **merged 2026-09-23** through the connector pin; released in nightscout-connect 0.1.0

**The start is a herd.** `run()` sends `START`, and the cycle machine walked
`Init → Ready → Operating` with no delay on any edge, so every actor in a pool issued its first
upstream request in the same instant. Measured at **400 actors** against a local mock: all 400
first contacts inside **216 ms**, busiest second **400**.

**The aligned poll interval is already jittered**, so a pool does not stay phase-locked on the
same five-minute boundary after the start. All four vendor drivers independently spell
`Math.floor(Math.random() * 18000)` into the timestamp they align to — `nightscout.js:161`,
`dexcomshare.js:233`, `librelinkup.js:182`, `minimedcarelink/index.js:662`. Over a 700-second
run at 400 actors the later cycles arrive as a **band about 15 s wide peaking at 30 requests/s**,
not as a spike. The first cycle is 13× that peak, which is the whole of the effect §6.2 saw.

So the unjittered moments are **the start**, and **the unaligned interval** — the branch taken
when a source declines to align at all, which is exactly the case where the vendor has produced
nothing new and the pool is already stepping together.

*Fix*: both are windows on the cycle machine rather than a constant copied into each driver
(`CONNECT_START_JITTER_MS`, `CONNECT_INTERVAL_JITTER_MS`). The aligned path is left alone: that
timestamp belongs to the driver, which already carries its own spread, and adding more would
push the fetch past the window the driver aimed at.

**No `cgm-remote-monitor` change is needed to set them**, and that was checked rather than
assumed: with `ENABLE=connect`, `lib/server/env.js`'s extended-settings pass turns
`CONNECT_START_JITTER_MS=60000` into `connect.startJitterMs = 60000` — already a `Number`, and
already the key `index.js` reads.

**Both default to `0`, so nothing changes for anyone who does not ask.** One connector is not a
herd; a self-hosted site would only be delaying its own first reading. This is the part of T0.4
that does *not* ship value to every existing operator — it ships a knob the hosted vendor pool
must set. What ships to every operator from that task is [BF-34](#bf-34--every-configured-retry-interval-was-discarded--merged-2026-09-23-through-the-connector-pin-released-in-nightscout-connect-010),
found while doing it.

With `CONNECT_START_JITTER_MS=60000` at 400 actors the busiest second goes **400 → 15**, and the
spread **216 ms → 59.7 s**.

**One finding a hoster has to know before relying on this.** Start jitter de-phases the *first*
cycle and nothing after it. From cycle 2 on, alignment re-anchors every actor to the data's own
shared boundary, so the pool re-locks and the 18-second driver window is what bounds the peak
again. Over the full 700-second run:

| 400 actors, 700 s | shipped | `START_JITTER_MS=60000`, `INTERVAL_JITTER_MS=60000` |
|---|---:|---:|
| first-contact spread | 211.6 ms | 59.5 s |
| busiest second, whole run | **400** | **34** |
| seconds carrying any traffic | 40 | 99 |
| upstream requests | 1600 | 1636 |

The peak falls 11.8×, and all of that comes from the start: the later bands peak at 30/s
shipped and 34/s jittered, which is the same number. **A pool that needs a permanently flatter
profile has to widen the driver's alignment window, not the start** — that is a change to the
four vendor drivers and is not in this fix.

*Evidence*: `tools/mt-bench/vcherd.js` (EXP-MT-048b) and `tools/mt-bench/results/exp-mt-048b-*.json`;
{R} §6.2 for the original reading.

### BF-34 · Every configured retry interval was discarded — **merged 2026-09-23** through the connector pin; released in nightscout-connect 0.1.0

`lib/backoff.js` built its options as `{ ...config, ...defaults }`. **The defaults go last, so
they win.** Every value a caller passed was silently thrown away.

Every shipped source configures one:

| source | frame retry asks for | cycle backoff asks for | both received |
|---|---:|---:|---:|
| `nightscout` | 10 s | 2.5 min | 256 ms |
| `dexcomshare` | 2.5 min | 2.5 min | 256 ms |
| `librelinkup` | 2.5 min | 2.5 min | 256 ms |
| `glooko` | 2.5 min | 2.5 min | 256 ms |
| `minimedcarelink` | 2.5 min | 2.5 min | 256 ms |

That is **586× faster** than written for four of them and 39× for the fifth. `use_random_slot`
went the same way: forced to `false`, so the random slot the module implements has never been
reachable by any caller, and a pool that fails together retries on the same millisecond.

**Measured**, 100 actors against a mock that refuses authentication: the same **800 requests**
in both arms, delivered across **3 seconds** by the shipped code and across **67 seconds**
after the repair. The busiest second goes 400 → 200, and the 200 that remain are the first
attempt, which is immediate by design — spreading *that* is BF-08's job, not this one.

**The precedence fix cannot ship alone**, and this is the part worth carrying:
`exponent_ceiling: 20` caps the *exponent*, not the delay. Honour the configured 2.5 minutes
and attempt 10 becomes 42 hours, attempt 12 becomes **7.1 days** and attempt 20 becomes 5 years. Fixing the merge order by
itself would trade a retry storm for a feed that never comes back — strictly worse for the
person wearing the sensor. So the same change adds `max_interval_ms`, and `lib/builder.js`
states both ceilings as a relationship to the loop's own cadence rather than as constants:

- **frame retry → one poll interval.** Waiting longer than the next scheduled cycle cannot
  help; the cycle would have re-fetched by then anyway.
- **cycle backoff → six poll intervals** (30 minutes on the five-minute cadence every source
  declares). This bounds how long a feed stays dark after a long vendor outage. **Six is a
  judgement, not a measurement**, and says so in the code.

Jitter modes are named — `none`, `full`, `equal` — and default to `equal`, which keeps half the
delay and spreads the rest. Full jitter can return ~0 on any attempt, which weakens the backoff
it is there to spread.

*Blast radius*: this changes retry timing for every operator running the connector, in the
direction the source authors wrote down. It is released in nightscout-connect 0.1.0 and reaches
Nightscout operators with 15.0.9, whose `dev` pins 0.1.0 exactly (PR #8762); **release-note it** — a vendor outage will now look
slower to recover, because it stops retrying in a burst that could not have worked.

### BF-09 · Socket dedup truthiness — the value at risk is a zero temp basal — **merged 2026-10-25** (PR #8797)

`websocket.js` tests truthiness rather than presence, so a **falsy** value is skipped as a match
key. No test covers it — the only values in `tests/websocket.*.test.js` are `insulin: 1` and
`carbs: 9/10/15/18`. **Recorded rather than guessed**: it may be intentional.

> **Graded medium on a corpus census.** A census
> over **277,690 treatment documents across 11 sites** found:
>
> | field | zero-valued | present | share |
> |---|---:|---:|---:|
> | `insulin` | **0** | 107,732 | 0 % |
> | `carbs` | **0** | 12,394 | 0 % |
> | **`absolute`** | **67,521** | 153,315 | **44.0 %** |
> | `duration` | 2,094 | 251,051 | 0.8 % |
> | `percent` | never appears | — | — |
>
> `absolute: 0` is the **zero temp basal** — the canonical AID suspend action. `duration: 0` is
> cancelling a temp. It is not an edge case.
>
> **Read as a bug, not intent**: the author built an explicit `selected`/fallback
> mechanism, so truthiness on `absolute` means the code treats a zero temp as "no value here",
> which is false in AID terms.
>
> **Two measured caveats, both pointing the same way.** A differential sweep of the shipped
> truthiness key against a presence key found **0 outcome divergences** across all 69,604 at-risk
> documents within the ±2 s window — and that null is **non-vacuous**: a four-case injection
> harness makes the comparison report 2 divergences and 2 controls agreeing, as designed. But the
> corpus is **stored data**, so it is survivorship-biased in exactly the direction that hides this
> defect: a treatment the defect swallowed as a false duplicate cannot appear in it. The null
> bounds collision frequency **among surviving records only**; the socket-path measurement below
> is what settles the behaviour.
>
> Also measured: the dedup window is `maxtimediff = times.secs(2).msecs`, i.e. **±2 seconds**
> (`lib/server/websocket.js:452`), which is why the divergence sweep had to be windowed.

**Cross-eventType match** (read 2026-09-23, reproduced by the measurement below). Leaving a falsy field out of the lookup
does more than lose it as a key. The lookup is built from whichever of `insulin`, `carbs`,
`percent`, `absolute`, `duration` and `NSCLIENT_ID` are truthy. On `v15.0.8`, `eventType` is added **only if
none of them were**; on `dev` since #8780 (BF-121) it is always part of the key. A zero temp basal therefore looks up on `duration` alone, and can match a
record of a **different** `eventType` with the same duration inside the window. A match drops the
incoming record and only refreshes the existing one's `created_at`. Only uploaders that write over
the socket without an `NSCLIENT_ID` take this path. The REST path has no window. The corpus sweep
above compared truthiness against presence, not across event types, so it did not measure this.
`tools/queue/gates/bf09-corpus-divergence.js` also undercounts, and needs fixing before it is
trusted for the measurement below.

**Maintainer decision, 2026-09-23: measure first, then decide.** The maintainer leans towards
treating zero as a real value, but recalls a temp-basal display problem when AAPS sends zero temps
seconds apart. `bec641ca`, a rendering change for AAPS temp basals, is the candidate for that fix.
Any fix here must not bring that problem back.

**Measured 2026-09-23** ([evidence](../../60-research/remedial/bf09-dedup-zero-measurement-2026-09-23.md)), on
`74fc6619` and `15.0.8` with identical output, by sending each case over an authorized socket as
`dbAdd` to the tree's real server and reading the collection back, under two arms: the shipped code,
and a copy where each numeric key test also accepts `0`. Treating zero as real fixes six cases —
a zero temp, a cancel, a 100 % temp, a zero bolus and zero carbs that the shipped dedup drops when
they follow a record of the same duration or time within ±2 s — and changes none of the four
controls. It does not fix a temp target that follows a zero temp of the same duration. The
cross-eventType match described above is reproduced by that case. `bec641ca` was a rendering change
(basal sampling) and does not touch dedup; `846bb690` has since replaced its per-second sampling
with sampling at every temp's start and end, and in every case the chart drew the stored records
exactly. So on what was measured, zero-is-real does not bring back the display problem; a dropped
zero temp is itself a shipped way to draw a temp the pump was not running. Stays open for the
maintainer's choice among the options in the evidence. A side finding while building the harness is
BF-94.

**2026-09-26, from BF-121's fix.** `bf/same-time-treatments` `fc821024` makes the socket's ±2 s
similar match always key on `eventType`, which fixes this entry's X1 and X2 cases (a zero temp
matching another `eventType`). Z2, Z5, P2, B2 and C2 remain. A BF-09 branch will conflict with
BF-121's on the similar-match lines.

*Evidence*: seam interface §4.4 (which cites the range as `535-568`; the code is at `538-566` on `v15.0.8` and `618-638` on `dev` `ca6fcfaf`).

### BF-10 · `mongod` fatal-asserts at the default file-descriptor limit

Docker's default `nofile=1024` is not enough for the collections and indexes Nightscout's own
test suite creates: WiredTiger hits `Too many open files` in `__wt_open` and `mongod` takes a
`fassert()` — **aborting the server**, not failing an operation.

This was reached by an ordinary test run, and matches EXP-MT-040b's finding at 50 tenant
databases. **So the fd ceiling is not a scale-only concern** — it is reachable by a self-hoster
running `mongod` in a container with default limits. It is the kind of failure that looks like data
loss to the person it happens to.

> **It has a code landing site.** `cgm-remote-monitor` **ships `docker-compose.yml` at the
> repository root**, with a `mongo:` service, on both `origin/master` and `origin/dev` (both
> `mongo:5.0.32` since `d91a9b4c`, 2026-03-17), and on 15.0.8 it **carries no `ulimits:` block**. A recursive grep for `ulimit` or `nofile` over the whole
> released tree, excluding `node_modules`, returns **nothing**.
>
> **Reproduced with the shipped file, 2026-09-22.** Starting only the `mongo` service from `origin/dev`'s own
> compose file gives `ulimit -n` 1024 inside the container, and mongod 5.0.32 aborted about 35 s into the
> **first** full suite run (WiredTiger error 24, `Fatal assertion 23089`, exit 14; one run, not repeated).
> The same service from `bf2/ops` `03fba725` gives 64000 and ran three consecutive full suites clean.
>
> So there is a one-block code landing site, in the file most self-hosters actually use: the fix is
> that file first and documentation second. **Merged 2026-09-23** via PR #8753 (merge `3a38c6f2`):
> `ulimits` on the bundled compose file's `mongo` service. Corroborating
> detail: five harnesses under `docs/60-research/` already pass
> `--ulimit nofile=64000:64000`, because their authors hit this and worked around it silently.

**Reproduced 2026-09-21 on `mongod 7.0.43`, unplanned.**
Running one branch's full test suite (`bf/auth`, ~2 200 tests) against a plain
`docker run -d mongo:7` with no `ulimits` killed the server outright. The sequence, from the
container log: the startup warning `Soft rlimits for open file descriptors too low`
(`currentValue: 1024, recommendedMinimum: 64000`), then during index creation
`__posix_directory_sync:135:/data/db/: directory-sync: open` with `error_str: "Too many open
files", error_code: 24`, then `Fatal assertion 23089 msgid 50853` at
`wiredtiger_util.cpp:772`, then `aborting after fassert() failure`. Container exit code **14**.

Three things this establishes. It is **not version-specific to the 4.4/5.0 images the
shipped compose files pin** — 7.0.43 does it too. **One ordinary test run is enough**; no tenant
scale, no 50 databases, which is how EXP-MT-040b had reached it. And the failure is a **dead
server, not a failed request**: two other worktrees pointing at that mongod then failed their
own suites with a `before all` hook timing out, which reads as a code regression and is not one.
The positive control is cheap and was run: the same image with
`--ulimit nofile=64000:64000` logs the warning **zero** times against **two** on the default.

**Measured 2026-09-23: how close a `dev`-based suite runs to the limit.** Sampling `mongod`'s open
descriptors (`/proc/1/fd`) every half second on a default-limit `mongo:7`, the full Node 20.20.0
suite of a `dev` `74fc6619`-based branch peaked at **995 of 1024** and passed. `dev` plus only a
connector pin change crossed it about 59 s in (1007, 1023, then exit 14, 28 tests failing
downstream), and it did so **with either connector installed**, so the connector is not the
cause. Whether a given `dev`-based branch passes on the default limit is therefore close to
chance. With `--ulimit nofile=64000:64000` the same branch passes 2386/0/3 with a sampled peak
of 989. Any suite result from a default-limit container that shows mass `before all` failures
should be re-run on a raised limit before it is read as a regression.

### BF-11 · `treatments.duration` and `rate` filters match nothing

**Merged 2026-09-18** via PR #8737 (merge `025f1310`); repaired by plan T0.5 on `bf/coercion` `f829ea11`, emitter `tools/nsschema/emit/coercion_emit.py`, write-up in [T0.5](../../60-research/remedial/t05-schema-driven-coercion-2026-09-15.md).

Measured against a real `mongod`: `find[duration][$gte]=30` returned **0 rows** before and **2 of 2** after.

Neither field has a `walker` entry, so a bound stays a string and MongoDB's type ordering means
it never matches a numeric field. `find[duration][$gte]=30` returns an empty list and HTTP 200.

`duration` is present on **91 % of treatment documents across 10 sites**, and **88 % of its
values are fractional**. `rate` is on 55 % of documents. These are temp basals — not an obscure
corner of the schema. Same root cause as BF-03 and fixed by the same change; listed separately
because "devicestatus has no coercion" undersells which fields are affected.

*Evidence*: [coercion drift](../../60-research/remedial/query-coercion-drift-2026-09-14.md) §2 Tier 1.

### BF-12 · `entries.rawbg` is a stale walker entry — **INVALID, closed 2026-09-15**

**This defect does not reproduce, and the entry above is struck through.** It was raised from a
mis-transcription of the walker, which this register and
`tools/nsschema/emit/coercion_emit.py` both carried.

`lib/server/entries.js` does not coerce `rawbg`. Its walker is:

```js
{ date, sgv, filtered, unfiltered, rssi, noise, mbg }
```

The entry is **`rssi`**. `git log --all -S"rawbg" -- lib/server/entries.js` returns **no commits
on any branch** — the string has never been in that file; `origin/chore/nightscout-modernization`
has `rssi` too. And `rssi` **is** in the model, as `integer`, with 32,098 observed values on one
site, so it is a *correct* walker entry, not a dead one.

The drift report now finds **zero ORPHAN rows** across every collection. The hand-maintained list
was missing entries — 148 of them — but it was not carrying stale ones, and the claim that the
drift "runs both ways" is not supported. Write-up: [T0.5](../../60-research/remedial/t05-schema-driven-coercion-2026-09-15.md).

### BF-13 · v3 paging loses documents when the sort chain ties — **merged 2026-09-18** (PR #8738)

`parseSort` appends `identifier`, `created_at` and `date` as tiebreaks. When **all** of them tie
— documents with no `identifier`, sharing one `created_at` and one `date`, as a bulk import
stamps them — the order is not total, MongoDB's blocking sort is not stable among equal keys, and
each `skip` re-runs the query. Measured: **7 of 12 documents never returned, two returned three
times**, deterministically.

**Not fixable by indexing**: only an index matching the sort exactly gives a stable `IXSCAN`, and
the sort's leading key is client-chosen (`?sort=`). Under every index set Nightscout creates the
plan is `SORT <- COLLSCAN`.

**Fires on the default path** — with no `?sort=` the chain is just the three tiebreaks, so an
ordinary paged read is exposed.

*Fix*: append `sort._id = sortDirection`. `_id` is always present and always unique, so the order
becomes total. Verified: 0/12 lost. Carry the same rule into the seam's ordering translation, or
it reappears on PostgreSQL.

*Precondition is specific and should not be overstated*: all three of no-`identifier`,
tied `created_at`, tied `date`. Any one of them differing makes it safe.

**Sized against the 11-site corpus** (~1.5 M documents) and it is **concentrated in
`devicestatus`** — expected tie-group straddles per full paginated sweep: `devicestatus` median
**23.5** (max 64), against `entries` 0.01, `treatments` 0.02, `profile` 0.09. Uploaders write
`devicestatus` in bursts sharing one `created_at`/`date`. So a client paging `entries` will
typically lose nothing, and a tool paging `devicestatus` to reconstruct controller behaviour
loses records silently — on the collection replay fidelity depends on.

*Evidence*: [ordering and pagination](../../60-research/tenancy/seam-ordering-and-pagination-2026-09-14.md) §3,
reproduced synthetically against `mongod` 7.0.43.

*Fix, merged via PR #8738*: `bf/reads` `5a5269a3` — `sort._id = sortDirection`. **Reproduced
through the real v3 HTTP path** (`GET /api/v3/devicestatus?limit=3&skip=N`): five of twelve
documents never returned, three returned more than once. The fixture is synthetic, not a capture
from a live site. The test file carries a separate assertion whose only job is to check
that the fixture really does tie on all three keys — with the fix reverted **and** the fixture's
`date` varied, the paging assertions pass vacuously, and that guard is the only thing that fails.
[Report](../../60-research/remedial/bf01-13-14-15-read-defects-2026-09-15.md) §3.

### BF-16 · `food.hidden` has no type; the server filter and the client disagree — **merged 2026-09-20** (PR #8735)

The `food` collection stores quick picks with a `hidden` flag, and the quick-pick list filters on
it. The two ends of that round trip do not agree on what the value is:

- `lib/server/food.js` `listquickpicks` queries `cmp('eq', 'hidden', 'false')` — the **string**
  `'false'`. Pre-existing upstream: released `cgm-remote-monitor` spells the same filter
  `{ 'hidden' : 'false' }` at `lib/server/food.js:146`, so this is not a regression from the
  storage-seam work.
- `lib/food/food.js:377` writes `foodquickpick[index].hidden = this.checked` — a **boolean**.
- `lib/food/food.js:69-73` `restoreBoolValue` reads it back as `record[key] === 'true'`, i.e. the
  client expects a **string** from storage.

It works today only by an accident of transport. The editor posts with
`$.ajax({ method: 'PUT', url: '/api/v1/food/', data: foodrec })` and **no `contentType`**, so
jQuery form-encodes; `wares.urlencodedParser` is `extended: true`, so every leaf arrives as a
string. `hidden: false` becomes `'false'`, which is what the filter matches and what
`restoreBoolValue` expects.

**The field therefore has no declared type. Its stored type is a property of the request, not of
the field.** A client that sends `application/json` with a real boolean stores a boolean, and
`{hidden: 'false'}` never matches it: that quick pick disappears from `/api/v1/food/quickpicks`
while remaining in `/api/v1/food/`. Nothing reports an error. The same holds for
`hideafteruse`.

*Fix*: give the field one type and accept both on read — match `$in: [false, 'false']` (or
normalise on write) rather than picking a side, since both spellings are already on disk
wherever a non-jQuery client has ever written. Do not "fix" the client to send JSON without
fixing the filter first; that is the change that breaks it.

**Secondary consequence, same root cause, reaching nobody.** Form encoding stringifies *every*
non-string value in a food document, not just the booleans — `carbs`, `portion`, `fat`, `protein`,
`energy`, `gi` and `position` — and `listquickpicks` sorts `{ position: 1 }`, so `'10'` orders
between `'1'` and `'2'`. That sort reaches no user:

* **The built-in editor never calls `/api/v1/food/quickpicks`.** It reads `/api/v1/food.json` and
  sorts the quick picks numerically itself — `lib/food/food.js:94`, `parseInt` on both sides.
* **Nothing else in the tree calls it either.** `3457de5b` (2017) moved the bolus calculator off
  that endpoint and onto `client.sbx.data.food`, and removed its only consumer.

The order users actually see was broken by a different mechanism — the bolus calculator does not
sort at all. That is [BF-35](#bf-35--the-quick-pick-chooser-resolves-the-wrong-record--merged-2026-09-20-pr-8735).

**Reproduced 2026-09-15**, over HTTP against a live MongoDB: a form-encoded write stores
`hidden: 'false'` and `position: '1'`; the same document sent as `application/json` stores `false`
and `2`. That is a test (`tests/api.food.quickpicks.test.js`), written as an assertion about the
*premise* rather than about the fix, so that if the transport ever stops doing this the filter can
be simplified.

*Fix*: one predicate, in `lib/food/quickpick.js`, used by every reader — because "accept both on
read" only works if all the readers agree on what both are.

| site | was | now |
|---|---|---|
| `lib/server/food.js` `listquickpicks` | `{ hidden: 'false' }` — the string only, so it hid every JSON-written pick **and** every record saved before the field existed | `{ hidden: { $nin: [true, 'true'] } }` — not-hidden is anything that is not one of the two spellings of true, which a missing field also satisfies |
| `lib/server/food.js` `listquickpicks` | `.sort({position: 1})` in the query | sorted after the fetch, numerically, because the query cannot coerce |
| `lib/food/food.js` `restoreBoolValue` | `record[key] === 'true'` — **turned a real boolean `true` into `false`**, silently un-hiding a hidden pick every time the editor loaded | `quickpick.isTrue(record[key])` |
| `lib/client/boluscalc.js` | did not consider `hidden` at all | hidden picks stay out of the chooser, either spelling |

`restoreBoolValue` is the only one of the four that was losing a user's setting rather than
failing to read it.

**The model does not change.** `specs/nsschema/food.model.json` declares `hidden` and
`hideafteruse` as `["boolean", "string"]` with `type_undetermined`, and that is still exactly
right: the fix does not settle the type, it makes every reader accept both, which is what an
undetermined type calls for.

**Schema-drift anchors.** `tools/nsschema/code_model.py` `SOURCE_ASSERTIONS` pins
`lib/server/food.js`'s quoted `'false'` and `lib/food/food.js`'s `record[key] === 'true';`. Since
2026-09-16 each of the two anchors accepts **exactly two spellings, the pre-fix one and the post-fix
one**, and `lib/food/quickpick.js` `isTrue` is in `SOURCE_ASSERTIONS_IF_PRESENT`, which arms itself
when the file appears in a source root. `make schema-code-drift` exits 0 against
`externals/work/crm-seam`, `externals/cgm-remote-monitor-official` and `externals/work/crm-bf-food`.
Ablated three ways, each break confirmed before the check was run: narrowing the filter to
`{ hidden: false }` fails; rewriting `restoreBoolValue` to `Boolean(...)` fails; renaming
`quickpick.isTrue` fails.

**Owed**: once `bf/food` (in `origin/dev` since 2026-09-20, PR #8735) is in both `SOURCE_ROOTS`,
delete the pre-fix arm of each anchor and move the `quickpick.js` entry into `SOURCE_ASSERTIONS`;
keeping the pre-fix arm after that lets a revert pass silently. The comment in
`tools/nsschema/code_model.py` says so at the site.

*Evidence*: `specs/nsschema/food.model.json` (`type_undetermined_why`);
`tests/api.food.quickpicks.test.js` (live), `tests/boluscalc.quickpick.test.js` (jsdom).

### BF-35 · The quick-pick chooser resolves the wrong record — **merged 2026-09-20** (PR #8735)

Found while checking BF-16's claim about the built-in editor. It is the more serious of the two
and it is not in the place BF-16 was looking.

`lib/client/boluscalc.js` `loadFoodQuickpicks` did this:

```js
quickpicks = [];
var records = client.sbx.data.food || [];
records.forEach(function (r) { if (r.type == 'quickpick') quickpicks.push(r); });
$('#bc_quickpick').empty().append(/* (none), value -1 */);
for (var i = 0; i < records.length; i++) {          // <- the WHOLE collection
  var r = records[i];
  $('#bc_quickpick').append($('<option>').val(i).text(r.name + ' (' + r.carbs + ' g)'));
}
```

The option's `value` is an index — and `quickpickChange` and `quickpickHideFood` both look that
index up in `quickpicks`, the **filtered** array. The loop builds it from `records`, the
**unfiltered** one. The two agree only when every food record is a quick pick.

**Reproduced** in jsdom with a food collection of one plain food and two quick picks:

| | shipped | fixed |
|---|---|---|
| options offered | `Apple (12 g)`, `Breakfast (45 g)`, `Lunch (70 g)` | `Breakfast (45 g)`, `Lunch (70 g)` |
| pick the one labelled `Breakfast (45 g)` | loads **Lunch** | loads Breakfast |
| pick the last option | **throws** `Cannot read properties of undefined (reading 'foods')` | loads Lunch |

The test names the record by putting a getter on `foods` — the property `quickpickChange`
reads — rather than by inspecting the GUI, because the question is which record was resolved,
not what was computed from it.

**Why it matters more than a mislabelled dropdown.** The selected quick pick's `foods` become
the carbohydrate total the bolus calculator works from. The label the user read and the carbs
the calculator used come from different records, and nothing reports a mismatch. This software
does not decide anyone's dose, but a calculator that answers for a meal the user did not pick is
the wrong kind of wrong. **A user seeing an unexpected number here should re-check it against
their own records and their care team's guidance, not assume the calculator is right.**

**Provenance.** `3457de5b` (2017-10-16, "use websockeets instead of rest api for food") moved
both loaders off the REST endpoints and onto `client.sbx.data.food`. In `loadFoodDatabase` the
author moved the type filter *into* the loop and it stayed correct. In `loadFoodQuickpicks` the
filter became a separate pass and the loop was left iterating the original array. Before that
commit the source was `/api/v1/food/quickpicks`, where every record *was* a quick pick and
`records` and `quickpicks` were the same array — so the code was right when it was written and
was made wrong by a change that did not look like it touched it.

**It has been in every release since.** A site whose food database holds only quick picks is
unaffected, which is why it survived: the food editor's own database is the thing that breaks it,
and a user who never adds a plain food never sees it.

*Fix*: build the options from `quickpicks`, and make `quickpicks` come from the one shared
selector (`lib/food/quickpick.js` `selectable`) so that "which quick picks, in what order" is
answered the same way on the server and in the client. Two behaviours change with it, both
restoring what the 2017 endpoint did and the move dropped: **hidden quick picks stop appearing**
in the chooser, and **the chooser is ordered by `position`** instead of by whatever order the
collection came back in.

*Ablation*: six reverts, each caught — the option loop (5 failures), the hidden filter (1), the
numeric comparator (1), `isTrue`'s boolean arm (3), the server filter (1), the server sort (1).

*Evidence*: `tests/boluscalc.quickpick.test.js`.

### BF-36 · The delta merge read past the end of the array it was splicing — **merged 2026-09-18** (PR #8734)

Found by auditing the eslint suppressions after BF-35, which surfaced under a
`security/detect-object-injection` suppression annotated "verified false positive": the line had
been correctly cleared of what the linter flagged, with the indexing bug beside it. There are 34
such suppressions in `lib/`; reading all of them found this one more.

`mergeTreatmentUpdate` walks the received items against the cached array while **splicing and
pushing that same array**, and captured the cached length once, before the walk:

```js
var m = cachedDataArray.length;           // captured once
for (var i = 0; i < l; i++) {
  var no = receivedDataArray[i];
  if (!no.action) { cachedDataArray.push(no); continue; }   // grows it
  for (var j = 0; j < m; j++) {                             // stale bound
    if (no._id === cachedDataArray[j]._id) {                // <- throws
      if (no.action === 'remove') { cachedDataArray.splice(j, 1); break; }   // shrinks it
```

```
mergeTreatmentUpdate(true,
  [{_id:'a'},{_id:'b'},{_id:'c'}],
  [{_id:'a', action:'remove'}, {_id:'not-in-cache', action:'update'}])
-> TypeError: Cannot read properties of undefined (reading '_id')
```

**It needs a splice followed by a miss**, which is why it has survived. Two removes do not do
it — the second matches and `break`s before reaching the stale index. An insert does not either
— `push` grows the array *past* the bound rather than below it. What does it is deleting a
treatment and editing another that is not in the client's two-day window.

**What the user sees.** The throw escapes `receiveDData` into `lib/client/index.js`
`dataUpdate`, which has no `try`/`catch`, so the rest of that handler is abandoned: the chart
stops advancing and treatments stop arriving until the page is reloaded. **It is not silent** —
`updateClock` runs on its own `setTimeout` chain, so the time-ago indicator keeps working and
marks the page stale. That is the difference between this and BF-35, and it is why this is
*medium*: the page stops telling you things rather than telling you a wrong thing. Nothing
recovers on its own.

*Fix*: read the bound fresh on each comparison. **`mergeDataUpdate`, thirty lines up in the same
file, already does exactly that**, and its purge walks backwards for the same reason — the two
functions had drifted apart, and both are now pinned so they cannot silently do so again. Both
were exported with the comment `//expose for tests` and had none; they have twelve.

*Ablation*: the shipped shape restored in `mergeTreatmentUpdate` (length captured once, outside
the outer loop, with the splice) fails exactly the two regression tests with exactly the
production error.

*What the rest of the audit found*: nothing. The other 32 suppressions index the array their
bound came from, or guard a keyed lookup with `hasOwnProperty`. The instructive contrast is in
`boluscalc.js` itself: the **food-database** chooser filters with `continue` inside one loop
over `foodlist` and appends `.val(i)`, so its index stays valid — while the **quick-pick**
chooser filtered into a second array and did not. Same file, same author, same pattern, opposite
outcome.

*Evidence*: `tests/receiveddata.merge.test.js`.

### BF-37 · A bare flag in the URL stops the page loading — **merged 2026-09-20** (PR #8736)

The third finding from the suppression audit, and the one that reaches the most people.

```js
location.search.substr(1).split('&').forEach(function(item) {
  // eslint-disable-next-line no-useless-escape
  params[item.split('=')[0]] = item.split('=')[1].replace(/[_\+]/g, ' ');
});
```

There is no check that `[1]` exists. Every one of these throws
`TypeError: Cannot read properties of undefined (reading 'replace')`:

| URL | why |
|---|---|
| `?debug` | a bare flag has no `=` |
| `?token=abc&` | the trailing `&` leaves an empty final segment |
| `?a=1&&b=2` | a doubled `&` leaves an empty middle segment |
| `?` | one empty segment |

**Where it is called is what makes it serious.** The first statement of
`lib/client/index.js` `client.init` is
`var token = client.browserUtils.queryParms().token;` — so the throw lands before anything is
wired up. No chart, no socket, no data; the page sits on its loading message with a `TypeError`
in a console the user is not looking at. It is also called from `playAlarm`, which is the worse
place to throw, but `init` gets there first.

*Fix*: a valueless parameter reads as the empty string — which is exactly what both existing
callers already treat as absence (`queryParms().token || clientToken`,
`queryParms().mute !== 'true'`) — and an empty segment is skipped rather than becoming an
empty-named key. **The split itself is untouched**, second-`=` truncation included, so a
well-formed URL parses byte-identically; a test asserts that specifically. That truncation is a
separate latent issue for any token containing `=`, and is deliberately left alone.

*Ablation*: removing the guard fails three of the five tests with the production error.

*Evidence*: `tests/browser-utils.queryparms.test.js`.

### BF-38 · `%1` ate `%10` — **merged 2026-09-20** (PR #8736), latent

`lib/language.js` `translate` substitutes `%1 … %n` by looping forwards and replacing each
globally. `%1` is a prefix of `%10`:

```
translate('%1|%9|%10|%11', {params: [...]})
  actual    one|nine|one0|one1
  expected  one|nine|TEN|ELEVEN
```

**Same class as BF-16's `position` sort** — a prefix relationship that behaves until you reach
ten, and then quietly produces a plausible-looking wrong answer.

**Latent, not live.** No shipped catalogue uses more than `%3`, so nothing is wrong in any
translation today. It would bite the first translator to write a tenth substitution, it would
bite silently, and it would look like the *translation file* was at fault rather than the
substituter — which is the expensive part.

*Fix*: substitute backwards, so `%11` and `%10` are consumed before `%1` can reach them.

*Evidence*: `tests/language.test.js`.

### BF-39 · `queryParms` turned an underscore into a space — **merged 2026-09-20** (PR #8736), no live effect

Follow-up to BF-37, which deliberately left the *value handling* alone.

The replacement was `/[_\+]/g → ' '`. **The `+` half is correct** — `+` means space in a query
string. **The `_` half is not correct in any encoding**, and it corrupts access tokens.

A token is `<subject name, \w only>-<16 hex>`, and `\W` stripping *keeps* underscores
(`lib/authorization/storage.js:190-191`), so a subject named `mom_phone` gets:

```
issued            mom_phone-89e148acdbbb4709
after queryParms  mom phone-89e148acdbbb4709
```

**Measured, not reasoned about.** Created that subject through
`/api/v2/authorization/subjects` against a live instance, read its token back, and authorised
with both spellings: **both return 200**. `findSubject` (`storage.js:279-289`) splits on `-`,
takes the **last** segment as the prefix, and matches `subject.digest.indexOf(prefix) === 0` —
so the corruption lands entirely in the part nothing reads.

**So this is not a live defect.** It is a corruption that happens to be
absorbed — the same shape as BF-16's quick-pick filter working only by an accident of transport.
Two ends disagree and a third thing hides it. The corruption is real, the leniency is real, and
nobody chose the pairing.

*Fix*: drop `_` from the class. It can only make values more faithful; the two parameters this
function is ever asked for are an access token and `mute`.

**Deliberately not fixed, and stated rather than implied:**

* **No `decodeURIComponent`.** It throws on a malformed percent sequence, and this function is
  called from the first line of `client.init` — which is exactly the throw **BF-37** exists to
  fix. Neither caller needs percent decoding. A correct-looking decoder here would reinstate
  BF-37 in a new costume.
* **The second-`=` truncation stays.** `item.split('=')[1]` still drops anything after a second
  `=`. A token cannot contain one — the name is `\w`, the digest is hex — so there is nothing to
  fix and something to record.

*Evidence*: `tests/browser-utils.queryparms.test.js`.


### BF-17 · A subject edit writes the access token into the database in plaintext

> **Fixed 2026-09-15** on `bf/auth` (`64db1f35`), carried by `bf2/auth-hardening`, in review as
> PR #8754 (head `e32f7a1c`). **Reproduced against a running instance** first — the chain below holds link for link on `dev`. One edit through the stock endpoints puts
> the token on disk, and the token read straight out of the collection authenticates (HTTP 200).
> The `notes` erasure reproduces in the same edit.
>
> `create` and `save` now build the document from the fields it owns rather than from the request
> body, and `reload()` drops the derived fields off a stored document before deriving them.
> `GET /subjects` now serves `notes`, because the durable fix does **not** fix the notes on its
> own: the client sends `notes: ''` since `GET` never gave it one, and a field whitelist writes
> that empty string faithfully. The notes fix has to be at the other end of the round-trip.
>
> **Rows already written still hold tokens, and clearing the field is not enough.** The token is
> deterministic in `_id`, `name` and the enclave key, so anyone who already read the collection —
> or a backup taken while it was in there — still holds a working credential after an `$unset`.
> Remediation is rotation, and it is the operator's decision. No migration was written. See
> [the report](../../60-research/remedial/bf17-bf30-auth-defects-2026-09-15.md) §2.3.
>
> **A rename is not a rotation.** Only the
> `abbrev` prefix of a token comes from `name`. `checkToken` splits on `-`, keeps the **last**
> segment, and matches it against `subject.digest`, which is `getSubjectHash(subject._id)` — a
> function of `_id` and the enclave key alone. **The name is never checked**, so an exposed token
> keeps authenticating after a rename. Measured at `lib/authorization/storage.js:326` on `bf/auth`
> and `:288` on `origin/dev`: not a branch artifact. Rotation means **delete-and-recreate** (new
> `_id`) or **`API_SECRET`**, and those are the only two.
> `tools/queue/gates/bf17-remediation-note.js` guards the operator documents against listing rename
> as a third option.
>
> **The stored row is not rewritten by the upgrade.** `reload()` drops the derived fields from the
> in-memory record only. The row clears when that subject is next saved through the admin path,
> because `save` writes an allow-list through `replaceOne` — a self-healing path that is
> **operator-driven, not automatic**.
>
> **Also**: `created_at` is not served by `GET /subjects` either, so an
> edit also gives the document a brand-new `created_at`. Data loss, not a security problem, and
> not fixed — one more field in the `pick` would round-trip it.


Found while deriving `specs/nsschema/auth_subjects.model.json`, by asking the narrow question
"which of these fields are actually stored?"

**`accessToken` is normally a derived value, not a stored one.** `lib/authorization/storage.js`
`reload()` recomputes it for every subject from the subject's `_id`, its `name` and the enclave
key. A stored subject document does not carry it.

Three steps put it there anyway, and each is reasonable on its own:

1. `lib/authorization/endpoints.js:38-42` — `GET /subjects` serves
   `pick(subject, ['_id', 'name', 'accessToken', 'roles'])`. Including the token is deliberate:
   the admin UI has to display it so an operator can copy it into a device.
2. `lib/admin_plugins/subjects.js:43` — the edit dialog sends the object it was given straight
   back, `data: subject`. It does not construct a payload of changed fields.
3. `lib/authorization/storage.js` `save` — `replaceOne({_id}, obj, {upsert: true})` replaces the
   document **wholesale** with the request body.

So changing a subject's name, or its roles, or its notes, writes the bearer token into the
subject's document as an ordinary string. Nothing warns, and the UI looks identical afterwards.

**Why this is worth more than the tidiness of it.** Derivation is what keeps the database from
being sufficient on its own: a reader of the stored documents alone — a backup, a replica, a
hosted MongoDB snapshot, a support export — cannot mint tokens without the enclave key. After any
subject edit, that separation is gone for that subject, and read access to the collection is read
access to a working credential. It converts a database-disclosure incident into a full API
compromise, silently and retroactively, for every subject an operator has ever edited.

Two related observations from the same reading, neither a separate entry:

- `accessTokenDigest` and `digest` are also derived and also not stored, but `GET /subjects` does
  not serve them, so they are not round-tripped. The exposure is `accessToken` alone.
- `auth_subjects.notes` has the mirror-image bug: it *is* stored, but `GET /subjects` does not
  return it, so the dialog populates its input from `undefined` and the wholesale PUT writes `''`
  back. **Any note an operator saves is erased by the next edit of that subject.**

*Fix*: the durable one is for `save` to write only the fields a subject document owns, rather
than the request body — which fixes the token and the notes together, and is the same shape of
fix as "don't replace a document with whatever a client sent". Stripping `accessToken` in the PUT
handler is the smaller change and closes the exposure; it leaves `notes` broken. Either way, a
deployment that has edited subjects already has tokens on disk, so a fix should also clear the
field on the next reload rather than only stopping new writes.

The chain was first read from the released `cgm-remote-monitor` source in
`externals/cgm-remote-monitor-official`, where every link is a literal, and then reproduced live
(above). **Not a regression from the storage-seam work** — the seam changed `save` from
`replaceOne` to a one-operation `bulkUpsert` with `mode: 'replace'`, which is the same wholesale
replacement.

*Evidence*: `specs/nsschema/auth_subjects.model.json` (`credential_warning`), which also records
that the field is `secret`/`credential` so no emitter or exporter can treat it as ordinary text.

### BF-30 · The auth-failure delay is keyed on something the caller chooses

> **Fixed 2026-09-15** on `bf/auth` (`a26ba416`), carried by `bf2/auth-hardening`, in review as
> PR #8754 (head `e549e1a6`, 2026-09-24). **Reproduced against a
> running server.** Full working in
> [the report](../../60-research/remedial/bf17-bf30-auth-defects-2026-09-15.md) §1. Three facts from
> that reproduction qualify the reading below:
>
> **1. `TRUST_PROXY` does not exist on `dev` or 15.0.8.** `lib/server/env.js:43` on `dev` is
> `env.HOSTNAME = readHostname();`; `TRUST_PROXY` and `createClientIP` were seam-branch constructs,
> and PR #8754 adds the setting. What `dev` does is weaker: `getRemoteIP` calls
> `forwarded(req, req.headers)` — `forwarded-for`'s third argument is the proxy whitelist and it is
> not passed, in **six** separate copies of that function (2026-09-15):
> `lib/authorization/index.js:10`, `lib/api3/security.js:11`, `lib/api3/alarmSocket.js:7`,
> `lib/api3/storageSocket.js:7`, `lib/server/websocket.js:9`, `lib/api/status.js:25`. So the
> address is client-controlled unconditionally, with nothing an operator can configure.
>
> **2. Keying on the credential alone is a net regression** (fix option 1 below, implemented and
> measured). It fixes the rotating-address case and removes the throttle from the case the
> shipping code did cover: a brute force varies the credential by definition, so a counter keyed
> only on the credential is fresh on every guess. Measured at 200 ms configured delay, four
> guesses from one fixed address: 200/200/200 ms shipping, 4/3/2 ms under credential keying.
>
> **3. The penalty does not accumulate even in the working case.** Per key the shipping code is a
> flat rate limiter (~200 ms every time, not 200/400/600), because `addFailedRequest` resets to
> `now + DELAY_ON_FAIL`. The defect is that the throttle never *engages*, not that it fails to
> grow.
>
> **The fix in PR #8754** (read from head `e32f7a1c`, `lib/authorization/index.js` and
> `delaylist.js`): the wait comes **before** the credential check, as in earlier releases (commit
> `f6f361b1`), so a request from a throttled address or credential learns nothing until the delay
> has passed. Failures are counted under two keys, the client address as this deployment resolves
> it and a salted digest of the attempted credential, and the longer wait applies. The list is
> bounded, with the two namespaces bounded separately so a flood of made-up credentials cannot
> evict the address entry throttling the flooder, and it is swept on a schedule (on `dev` the sweep
> was a `setTimeout` that ran once). The address key is only as good as `TRUST_PROXY`: with it
> unset, the default, the address still comes from request headers any caller can set, the
> behaviour is unchanged from 15.0.8, and a boot warning says the throttle does not protect against
> guessing until `TRUST_PROXY` is set. Commit `9c6cde72`, on the head, makes explicit `TRUST_PROXY` settings accept forwarded addresses that carry a port
> (the form Azure App Service is reported to send); unset is unchanged.

Found while verifying T3.1's decision to read `req.headers.host` rather than `req.hostname`.
That decision is correct, and checking *why* turned up a larger consequence of the same root
cause.

**`TRUST_PROXY` defaults to the empty string** (`lib/server/env.js:43`), and
`compileTrust('')` returns express's compatibility mode. Measured:

```
compileTrust('') trusts an arbitrary hop?  true
compileTrust('') trusts a second hop?      true
compileTrust('127.0.0.1') trusts it?       false
```

So by default the server believes any `X-Forwarded-For` it is handed. Measured again, through
the code that actually decides:

```
no header             -> 203.0.113.9      (the real peer)
client sets header A  -> 198.51.100.1
client sets header B  -> 198.51.100.2
```

**`lib/authorization/delaylist.js` keys purely on that string.** `addFailedRequest(ip)` and
`shouldDelayRequest(ip)` both index `ipDelayList[String(ip)]`, and `lib/authorization/index.js`
feeds them `data.ip` from `createClientIP(env.trustProxy)`. A caller that presents a different
forwarded address each time gets a **fresh key every time**, so the 5-second penalty
(`AUTH_FAIL_DELAY`) never accumulates and the throttle never engages. That throttle is the only
thing standing between an attacker and unlimited guesses at `API_SECRET` or a token.

**This is not simply "the default is wrong", and the fix is not "stop trusting".** Most
Nightscout deployments sit behind a platform proxy (Heroku, Railway, Azure) where the real peer
address *is* only available in `X-Forwarded-For`, and where the operator never configures
anything. A default that refused the header would report every request as coming from the
proxy — which collapses every user in a deployment onto one delay-list key and turns the
throttle into a self-inflicted denial of service. **The permissive default exists for a real
reason**; what is wrong is that a security control was keyed on a value that default makes
untrustworthy.

*Fix, in preference order:*
1. **Key the delay list on something the caller does not choose.** The credential being
   attempted is the obvious candidate — the point is to slow repeated guesses at *a secret*, and
   that key is identical whether the attacker rotates addresses or not. It also fixes the
   behind-a-proxy case, where today every user shares one key.
2. **Bound the list.** It is an unbounded object keyed by an attacker-controlled string, swept
   only once a minute; a burst of forged addresses grows it until the sweep. Secondary to (1)
   and the same root cause.
3. Narrow the `TRUST_PROXY` default with a documented migration — worth doing, but it is a
   deployment-compatibility change and it does not fix (1) for deployments that legitimately
   must trust the header.

Both measurements above are of the shipping functions in `externals/work/crm-seam`, called
directly, and the defect was then reproduced live (above); the chain from `data.ip` to `shouldDelayRequest` is
read from `lib/authorization/index.js:140-206`. **Not a regression from any work in this
programme** — `delaylist.js` and the `TRUST_PROXY` default both predate it.

*Related, not the same*: T3.1 avoids this class for tenant resolution by reading
`req.headers.host` directly and refusing to honour a configured alternative header unless
`TRUST_PROXY` is set. That is the pattern the fix above generalises.

**2026-12-18 (maintainer): the transport-peer wait is interim.** On `dev`, #9010 adds a third key
for unset `TRUST_PROXY`: the TCP peer, with a shared wait of at most 250 ms
(`lib/authorization/delaylist.js` `MAX_PEER_WAIT_MS`). It refuses nothing and holds no state across
processes. Measured (lab, one run per cell): with headers that vary per request, 15.0.9
evaluates about 1000 failed sign-ins per second. `dev` evaluates about 4 per second one request
at a time and about 79 per second with 20 in flight. #9013's MongoDB-shared quota and 429s on
top of it are removed on PR #9016 (open, one process per site). **Kept for 16.0.0; remove the
peer wait** once deployments declare their trust boundary: a `TRUST_PROXY` mode such as
`private` (loopback and private ranges) is the default, the deployment templates set the value,
and per-client and site-wide limits are enforced at the ingress. It is an application heuristic
for a platform concern.

### BF-31 · One request re-languages the whole process (alarm text is not affected)

Found while fixing a blind spot in `tools/qc/tenant-shared-state.js` (see
[the audit](../../60-research/tenancy/tenant-shared-state-audit-2026-09-15.md) §4a): the tool could not see
a singleton created by a factory and held at a call site, and `language` is the widest one in the
server.

`lib/server/server.js:34` builds **one** language instance for the process and passes it to
`bootevent`. `lib/api/googlehome/index.js:20-29` then does this inside a request handler:

```js
ctx.language.set(locale);
moment.locale(locale);
```

`language.set` assigns `language.lang` on that shared instance — it is a persistent mutation, not
a per-call option — and `moment.locale` is a global mutation of the library. So **one
authenticated request changes `language.lang` and `moment`'s global locale for every subsequent
request in the process**, until another request changes it back.

`lib/server/bootevent.js:212` sets `ctx.levels.translate = ctx.language.translate`, so level
names (`Urgent`, `Warning`) go through the same shared instance — but the catalogue is loaded once
at boot and never reloaded, so they do not change (measured, below).

**Severity.** The route is mounted only `if (ctx.googleHome)`
(`lib/api/index.js:74`), so it is opt-in, and the caller needs `api:*:read` — which in a family
deployment is everyone holding the token. The consequence is a cross-request state leak in the
assistants' own answers (relative times, speech code); alarm text is not affected.

*Fix*: the locale is a property of the **request**, not of the server. Resolve it per request and
pass it to the handler, rather than setting it on the shared instance; `moment.locale` has a
per-instance form (`moment().locale(x)`) that avoids the global. Under multitenancy this stops
being one deployment's bug and becomes a cross-tenant leak, which is why T3.3 named `language`
and `levels` as still-shared and did not attempt a fix — a correct one is a locale-keyed instance
cache, since a language file is 45–60 KB and one per tenant is the wrong shape.

~~*Not reproduced against a live server.*~~ **Superseded — reproduced 2026-09-15; see the block below. Kept as the original reading trail.** `language.set`'s persistence and the `levels.translate`
assignment were read and exercised directly; the Google Home route was not driven end to end.

**Reproduced 2026-09-15; merged 2026-09-20** via PR #8739 (merge `7a5561f4`; `bf/alarms`
`5dcf783f`). Alarm text is *not* affected. `language.set` assigns `lang` and `speechCode` and nothing
else; the translation catalogue is read once at boot by `loadLocalization` and is never reloaded
on the server, so `levels.toDisplay(URGENT)` still returns `Urgent` after a German request, as
does every other translated string. Measured before and after one `de-DE` request: `lang`
`en`→`de`, `speechCode` `en-US`→`de-DE`, and every relative time `an hour ago`→`vor einer Stunde`
— all three persisting into every later request. `require('moment') === require('moment-timezone')`
is `true`, so the global locale does reach `ctx.moment` and every plugin. But enumerating every
locale-sensitive `moment` format in the server tree puts **all** of them inside virtual-assistant
handlers: no notification message built in `lib/plugins` passes a date through `moment` at all
(`timeago` does not use it; the age plugins use `diff(...,'hours')`, a number; `pump`'s
`buildMessage` concatenates displays). So the real consequence is a cross-request state leak in
the assistant integration, **not alarm text**, and the severity is lowered accordingly.

**There are two routes**: `lib/api/alexa/index.js:28` carries the identical two lines. Both are
fixed.

**What was deliberately not done.** The prescribed fix — resolve the locale per request and pass
it to the handler — is blocked structurally: every virtual-assistant handler captures
`var moment = ctx.moment;` at plugin *init* (`ar2.js:18`, `loop.js:9`, `openaps.js:9`,
`xdripjs.js:6`, `bgnow.js:9`, `basalprofile.js:6`, `virtAsstBase.js:4`), so a per-request value
cannot reach a closure captured at boot without threading a locale through six plugins, several
of them alarm producers. That is wider than this entry's framing and is reported rather than
done. The fix removes both process-wide mutations; nothing that worked is lost, since
`language.set` never changed any text and the relative times were only ever in the caller's
language if that caller happened to be the most recent one. **The same wall applies to any
per-tenant `ctx`**: a per-tenant `ctx.moment`, `ctx.language` or `ctx.levels` cannot reach a
closure that captured the boot-time value.

*Evidence*: [BF-28/29/31 alarm delivery](../../60-research/remedial/bf28-29-31-alarm-delivery-2026-09-15.md) §3.

### BF-32 · type coercion was applied to operator operands — **merged 2026-09-18** (PR #8737)

Found while fixing BF-02/BF-03 (plan T0.5): `walk_prop` applied the walker's conversion to
**every leaf** of a field's query fragment, including operands that are not values drawn from the
field's domain. On `origin/dev`:

```
find[sgv][$exists]=true   ->  { sgv: { $exists: NaN } }
find[sgv][$regex]=^1      ->  { sgv: { $regex: NaN } }
```

> **`$exists=true` was not inverted.** MongoDB does not apply JavaScript truthiness. Measured
> 2026-09-15 against seven live `mongod` instances (3.6.8 and 7.0.43, identical on all seven):
> `{$exists: NaN}` returns the documents that **have** the field — MongoDB's numeric truthiness is
> `value != 0`, and `NaN != 0`. `{$exists: "false"}` and even `{$exists: ""}` are truthy for the
> same reason. So on 15.0.8 `find[sgv][$exists]=true` answers correctly, by accident; graded **low**.
>
> **Oracle limit**: `mingo`, the differential oracle decision D8 names, is a JavaScript
> reimplementation and applies JavaScript truthiness, so it reports `[2]` for `NaN` where MongoDB
> reports `[1]`. It remains fit for comparing *operator* semantics on well-typed operands; a claim
> about a malformed operand must be taken from a server.
>
> **What is defective, in two parts:**
>
> - **`$regex` was the real breakage.** Measured on the same server, `{notes: {$regex: NaN}}`
>   returns the error *"$regex has to be a string"* — an HTTP 500 — where `{$regex: 'ab'}` matches.
>   On a coerced numeric field, `find[sgv][$regex]=^1` is a 500 today and an empty 200 after the
>   fix. That is a real improvement.
> - **`$exists=false` returns the wrong documents on 15.0.8**, on every field: **BF-40**.

It was reachable on the 10 fields that carried a walker entry, which is why it had stayed
invisible: those are the fields most likely to be present anyway. Generalising coercion to 158
fields would have generalised this defect with it, which is how it surfaced. Coercing an operand
that is not a field value is wrong regardless of which way MongoDB happens to read the result.

*Fix*: merged with T0.5 via PR #8737 (merge `025f1310`). `lib/server/query-coercion.js` leaves `$exists`, `$type`, `$regex`,
`$options`, `$where`, `$expr`, `$text`, `$comment` and `$jsonSchema` operands alone, while still
converting every element of an `$in` list. Applied to explicit walker entries as well as
schema-driven ones, so the pre-existing case is fixed too.

*Evidence*: [T0.5](../../60-research/remedial/t05-schema-driven-coercion-2026-09-15.md) §4, reproduced against
the original file before the change.
**Not a regression from this programme** — both predate it.

### BF-33 · v3's `?limit=` has the same hole — **merged 2026-09-18** (PR #8738)

Found while fixing **BF-14**, whose entry says to copy v3's validation rather than invent one.
`lib/api3/generic/collection.js` `parseLimit` bounds-checks the raw string, then converts it with
a different reading of the same string:

| `?limit=` | `isNaN` / `<= maxLimit` sees | `parseInt(_, 10)` produces |
|---|---|---|
| `0x10` | 16 — passes | **0 — no limit** |
| `1e2` | 100 — passes | 1 |
| `2.5` | 2.5 — passes | 2 |

Measured live against 30 documents with `API3_MAX_LIMIT` set to 20:

```
?limit=0x10  ->  200, 30 rows   the whole collection, over the ceiling
?limit=1e2   ->  200,  1 row    a hundred were asked for
?limit=2.5   ->  200,  2 rows
```

So **an unbounded read is reachable through v3 by any client with read access**, and it bypasses
the ceiling that exists to prevent exactly that. `?limit=0`, `-3`, `abc` and `1e400` were already
`400` and still are.

*Fix, merged via PR #8738*: `bf/reads` `2ecfeb53` — test the digits the client actually wrote, and
bounds-check the number that will be used rather than a different reading of the same string.
`0x10`, `1e2` and `2.5` are now `400`.

*Duplication, on purpose*: this and `lib/server/count.js` (BF-14) express the same rule twice, so
that each commit lands or reverts alone. Both are in `dev`; they should now be unified — two
readings of one rule is the root cause of this whole family.

*Evidence*: [report](../../60-research/remedial/bf01-13-14-15-read-defects-2026-09-15.md) §6, reproduced
against a running server before the change.

## 2b. Detail — entries added 2026-09-15 (BF-40 … BF-67), and BF-27's missing section

These were raised by the ground-truth and verification passes of 2026-09-15 and later. **Each says
which kind it is** — reproduced, or derived from source.

### BF-40 · `$exists=false` returns the documents that *have* the field

MongoDB reads a non-numeric `$exists` operand by its own truthiness, not JavaScript's (`mingo`, the
D8 differential oracle, applies JavaScript's and gets this wrong; see BF-32). Measured 2026-09-15 against **seven live `mongod` instances — 3.6.8 and 7.0.43 — with
identical results on all seven**, over `[{_id:1, sgv:100}, {_id:2}]`:

| operand | documents returned | reading |
|---|---|---|
| `true` (boolean) | `[1]` | has the field |
| `false` (boolean) | `[2]` | lacks it |
| `0` | `[2]` | lacks it |
| `NaN` | **`[1]`** | **has it** — MongoDB's numeric truthiness is `value != 0`, and `NaN != 0` |
| `"true"` | `[1]` | has it |
| `"false"` | **`[1]`** | **has it** — a non-empty string is truthy |
| `""` | `[1]` | has it — *any* string is truthy, even the empty one |

**Non-vacuity**: the probe distinguishes. `false` and `0` return `[2]`; everything else returns
`[1]`. If it could not tell the branches apart, both columns would be equal.

So:

- **On today's release**, `find[sgv][$exists]=false` becomes `{$exists: NaN}` → returns the
  documents that **have** `sgv`. The exact opposite of the request, HTTP 200.
- **On every field the walker never touched**, the string `"false"` arrives untouched → same wrong
  answer. So this is wrong on *every* field today, not just the ten walker fields.
- **After `bf/coercion`**, the operand is left as `"false"` → **still** the wrong answer.
- `$exists=true` is answered correctly before *and* after, by two different accidents.

**Fix, merged 2026-09-18 via PR #8737** (merge `025f1310`; `bf/coercion` commit `b7234753`),
reproduced 2026-09-16. It is a pass over the **finished query**, keyed on the operator, so it is
independent of whether the field has a declared type; it also handles
`{$not: {$exists: "false"}}` and an operand inside `$or`. A fix inside `isValueLeaf` would not do:
`isValueLeaf` is only reached from inside `walk_prop`, which only runs for fields that have a
typer, and `madeUpField`, `notes` and every field of `activity` never enter it (measured).

**The empty string is left alone.** Four spellings are read —
`"true"`/`"1"` and `"false"`/`"0"`, case-insensitively. **The empty string is deliberately left
alone.** `?find[x][$exists]` with no value parses to `''`, and after **BF-37** that is reachable;
it is as easily "yes, I want this flag" as "no, I do not", and reading it either way would silently
invert somebody's query — which is this defect, committed in the other direction. Anything else
unrecognised passes through for the same reason.

**End-to-end, live, over two treatments (one with `insulin`, one without):**
`find[insulin][$exists]=false` returned the document **with** `insulin` before and the one
**without** after; `$exists=true` returns the same document either way.

**Why it shipped with the schema-coercion commit.** The fix needs the schema-coercion
commit ahead of it: on `origin/dev` the walker converts the operand to `NaN` before any later pass
can read it, and `NaN` is truthy too. With only the `$exists` commit, these stay inverted —

| still inverted | fixed |
|---|---|
| `entries.sgv`, `.filtered`, `.unfiltered`, `.rssi`, `.noise`, `.mbg`; `treatments.insulin`, `.carbs`, `.glucose` | `treatments.notes`, `.eventType`, `.enteredBy`, `.duration`; all of `devicestatus` |

— which is every field a `walker` names, and they are the fields anyone actually filters on.
(`notes` and its neighbours survive because `parseRegEx` returns non-regex input unchanged rather
than producing `NaN`.) So the two are one PR of two commits. `tests/query.operands.test.js` holds twelve
tests; it is in neither local brace list, so `npm test`.

### BF-41 · a reading dated in the future silently switches off the stale-data alarm (closed: does not reproduce)

**Closed 2026-09-23, invalid.** The arithmetic below is right, but it never runs on a future
reading: `lib/sandbox.js` `lastEntry` skips every entry later than `sbx.time` (`notInTheFuture`,
`556091bf`, 2015, in every tag from 0.10.0). Measured through the real sandbox on `74fc6619` and
`15.0.8`: a stale real reading plus one dated ahead still raises warn/urgent on the browser path
and the push alarm on the server path. The original queue gate stubbed `sbx.lastSGVEntry` and so
reproduced a state the shipping code never reaches; it was rewritten in `b248bb73`. No tolerance
setting is added (maintainer, 2026-09-23). The residual is BF-95. Write-up:
[bf41-future-reading-2026-09-23.md](../../60-research/remedial/bf41-future-reading-2026-09-23.md).

**The claim as registered** (kept so it is not raised again):

`lib/plugins/timeago.js`, read on `origin/dev`:

```js
:26   if (!lastSGVEntry || lastSGVEntry.mills >= sbx.time) { return; }   // before any sendAlarm
:97   function isStale (mins) { return sbx.time - lastSGVEntry.mills > times.mins(mins).msecs; }
```

For a reading stamped ahead of the server clock, `sbx.time - mills` is **negative**, so `isStale`
is false at every threshold, `checkStatus` returns `'current'`, and `lib/client/index.js:918-919`
— `alarmTimeagoWarn && status === 'warn' || alarmTimeagoUrgent && status === 'urgent'` — is false
too. Both alarm paths go quiet.

**Which path is on by default:**

| path | default | how a future reading silences it |
|---|---|---|
| **browser alarm** (`lib/client/index.js`) | **ON** — `alarmTimeagoWarn: true` / `alarmTimeagoUrgent: true`, 15 and 30 minutes (`lib/settings.js:27-30`) | `checkStatus` never leaves `'current'` |
| **server push notification** (`timeago.checkNotifications`) | **opt-in** — returns immediately unless `sbx.extendedSettings.enableAlerts` | the `mills >= sbx.time` early return at `:26` |

The claim was graded high because a future timestamp comes from a clock or timezone error at the
uploader — the class of fault most likely to have broken the feed in the first place. **BF-44** is
a shipping way to produce one.

**Visible symptom, for an operator-facing note**: the "minutes ago" pill reads `future` when more
than five minutes ahead and sticks at `1m` between zero and five (`timeago.inTheFuture`,
`timeago.almostInTheFuture`).

**Provenance: reproduced-negative, 2026-09-23.** `tools/remedial/bf3/bf41-real-sandbox.js` loads
`ctx.ddata.sgvs`, builds the sandbox with `serverInit` (push path, alerts on) and `clientInit`
(browser path) and asks both: with a real reading 40 minutes old plus one 2 hours ahead, both paths
go `urgent`; with one 20 minutes old plus one 3 minutes ahead, both go `warn`. Identical on
`origin/dev` `74fc6619` and `15.0.8`. With the `556091bf` filter replaced by `return true`, both
cases go `current` with no push — the registered symptom — and the controls do not move, so the
harness can see the defect when it is there.
([evidence](../../60-research/remedial/bf41-future-reading-2026-09-23.md))

**What does happen, measured.** (1) An uploader whose clock runs **ahead** makes each reading look
newer than it is once the wall clock passes its timestamp, so the stale-data alarm comes late by
about the size of the skew: with a clock one hour fast, the 15-minute warning comes about 75
minutes after the feed stops. That is BF-95. (2) When every loaded reading is in the future, or
none is loaded, `checkStatus` takes the no-reading branch and assumes `current`: no usable reading
means no alarm (not filed). Neither is the registered symptom.

**Decision (maintainer, 2026-09-23)**: closed as not reproducing (evidence §5, option 1); no
tolerance setting is added. A tolerance would loosen the alarm — a real reading 20 minutes old plus
one 3 minutes ahead warns today and would stop warning — and would change nothing in the
clock-ahead case. The evidence §7 text ships as a 15.0.9 known issue.

### BF-42 · the connector every operator runs logs credentials unconditionally

`origin/master` pins `nightscout-connect` at the **v0.0.13 tag tarball**. In that tree, measured by
a comment-stripping scanner over a `git archive` extraction: **112 live `console.*` sites in
`lib/` + `index.js`, 101 of which pass a non-literal argument**, and `grep -rniE "if *\(.*(debug|verbose)"`
returns **nothing** — no guard exists.

The most universal one is not source-specific:

```
index.js:54   console.log("INPUT PARAMS", spec, validated.config)
```

`validated.config` is the source's own validated credential object — `sharePassword` for Dexcom,
`carelinkPassword` for MiniMed, `linkUpPassword` for LibreLinkUp, the Glooko password for Glooko.
It prints at **every boot, for every source, before any network call**; `index.js:57` prints the
whole object again when the config is rejected. `lib/outputs/internal.js:88` is
`console.log("INTERNAL PERSISTENCE", batch)` on the embedded Nightscout path, where `batch` holds
entries, treatments, profiles and devicestatus — i.e. patient data.

**Redaction by pin, measured — and it does not improve monotonically with release order:**

| pin | carried by | live / dynamic `console.*` | state |
|---|---|---|---|
| **v0.0.13 tag** (`b394411`) | **`origin/master`** and cuts 1, 2, 3 | 112 / 101 | leaking, no guard |
| `234d47c8` | no current ref | 22 / 20 | **the leaking call sites are deleted**, not merely gated: an 18-file rewrite introducing `lib/logging.js` |
| `c962a13f` | cut 4 | — | the three redaction commits, **but LibreLinkUp still leaks** at `lib/sources/librelinkup.js` (9 live sites, 8 dynamic; auth headers, response bodies, the session object carrying `authTicket`, and the transformed glucose batch) |
| `b77e5bb` | cut 5 | 22 / 20 | contains both lines |
| `0.1.0` on npm (`latest`, released 2026-09-24; tag `v0.1.0` on connector `main` `4dde1ec`, code identical to `977da8a` = `v0.1.0-dev.3`) | **`origin/dev`** `153e5658` (exact pin via PR #8762) | not censused | carries `234d47c` and the three redaction commits; `test/privacy-canary.test.js` runs every source against a fake vendor whose credentials, tokens, cookies, bodies and errors carry one marker, and fails if the marker reaches any console method |

Two consequences of the table:

1. `234d47c8` **deletes** the leaking call sites rather than gating them behind a debug setting.
   **`master`'s pin is the leaking one**; `dev`'s pin carries the deletion.
2. Cut 4 does not have all the redaction: LibreLinkUp is unredacted there.

**Standalone output.** `lib/outputs/nightscout.js` is **not reachable from cgm-remote-monitor** —
the embedded path selects the `internal` output — so it affects standalone `nightscout-connect` CLI
users only. At `v0.0.13` it prints its configuration, which carries the Nightscout API secret; in
connector `0.1.0` it logs fixed debug messages only.

**Provenance: source census, not a live run.** No vendor account exists on this machine and the
connector's own evidence states none has been used. The census is non-vacuous in the one way that
matters: the same scanner returns 112/101 on the leaking tree and 22/20 on the redacted ones, and
it correctly reports cut 4's commented-out MiniMed block as 47 calls with **0** dynamic arguments,
so it distinguishes deletion from commenting-out.

**Fix**: pin the full connector release `0.1.0` by exact version from npm. `origin/dev` does (PR
#8762, merge `153e5658`, 2026-09-24), so the fix reaches Nightscout operators with 15.0.9; cuts
1-3 pin v0.0.13 (BF-65). See the
[connector pin consolidation](../../40-migration/connector-pin-consolidation-2026-09-15.md).

### BF-43 · a silent `overrides` constraint violation on the released artefact

`origin/master:package.json` sets `overrides['nightscout-connect'] = {"axios": "1.16.0"}` while
`nightscout-connect` v0.0.13 and `0.1.0` declare `dependencies.axios = "^1.18.1"`.
`semver.satisfies('1.16.0', '^1.18.1')` is **false**; `'1.20.0'` is true. `master`'s
`package-lock.json` confirms the override takes effect —
`node_modules/nightscout-connect/node_modules/axios` is 1.16.0.

`overrides` exists precisely to suppress the `ERESOLVE` that would otherwise reject this, so
nothing reports it. **The branches disagree four ways**:
`1.16.0` on master, `1.20.0` on dev and cuts 1-4, **absent entirely** on cut 5.

**Not reproduced as a runtime failure, and no specific axios API was identified** that the
connector uses and 1.16.0 lacks. The defect asserted is the silent constraint violation, not a
known break. Found by `tools/qc/connector-pin-agreement-gate.js` rule R5.

### BF-44 · two MiniMed implementations disagree about what time a reading happened

`nightscout-connect`'s CareLink source rewrites a reading's zone only when the field's own value
already ends in `([+-]\d\d:\d\d|Z)`; otherwise `reassign_zone` falls back to the identity function.
The retired `minimed-connect-to-nightscout` instead **guesses and applies the pump's UTC offset**
(`transform.js:41-85`, `guessPumpOffset`/`parsePumpTime`). The two therefore assign different
absolute times to the same reading.

**Reproduced**: both shipping implementations loaded side by side against identical payloads.
Three arms diverge by exactly the offset (UTC+2 → +2 h, UTC−7 → −7 h, UTC+5:30 → +6 h) and two
controls agree (UTC+0; and UTC+2 *with* a zone-bearing `lastConduitDateTime`).

**Three qualifications, all narrowing it:**

1. **The magnitude is not a clean function of the pump offset.** It is (pump offset − *server*
   timezone offset) whenever the payload's timestamp strings carry **no** zone designator — and the
   retired package's own recorded CareLink payloads use a zone-less format (`"Oct 17, 2015 09:09:14"`).
   Under `TZ=Europe/Berlin` the Berlin arm *agrees* and the UTC control *diverges*: the arm and
   control roles invert.
2. **Presence of `lastConduitDateTime` is necessary but not sufficient.** The regex is tested
   against the *item's own* field, not against `lastConduitDateTime`. A zone-bearing conduit time
   beside a zone-less `datetime` still diverges, unmitigated.
3. **The legacy side has two branches.** `parsePumpTime` forks on `MMCONNECT_SERVER === 'EU' || medicalDeviceFamily === 'GUARDIAN'`;
   only that branch subtracts the offset. On the default branch the legacy transform **throws
   `RangeError: Invalid time value`** on a Z-suffixed payload rather than producing the comparison
   value. The arm table reproduces only with `MMCONNECT_SERVER=EU`.

Also: `pump.clock` is not parsed at all — `deviceStatusEntry` assigns `data['sMedicalDeviceTime']`
verbatim, so a client doing `new Date(pump.clock)` can get `Invalid Date`.

**Why it matters**: a forward shift files readings in the future, which delays the stale-data
alarm by about the size of the shift (**BF-95**; BF-41's "goes quiet" does not reproduce). It is
graded low because the divergence needs readings from both paths and legacy mmconnect does not work
(maintainer, 2026-09-22). Coverage is thin in the way that hides it: `lastConduitDateTime`
appears **zero** times in `tests/fixtures/minimed-cutover.json` and in
`tests/connect-minimed-cutover.test.js`, and the one connector test that sets the field passes a
`Z`-suffixed value, which makes the rewrite a no-op — that test is a control, not coverage.

**Open question that decides active vs latent**: do real CareLink payloads omit
`lastConduitDateTime`, and do `sgs[].datetime` / `markers[].dateTime` / `sMedicalDeviceTime` carry
zone designators of their own? **Not reproduced against a real CareLink account.**

### BF-45 · the MiniMed boot stage has no Connect stand-down guard

Read in full on `origin/master` and `origin/dev`: `setupBridge` logs *"Skipping legacy
share2nightscout-bridge because nightscout-connect is handling Dexcom Share"* and returns.
`setupMMConnect` references Connect **nowhere**. The boot order is
`setupListeners → setupConnect → setupBridge → setupMMConnect`, so the connector has already
started by the time the MiniMed stage runs.

**Consequence for operator guidance**: any advice to "stage the new `CONNECT_*` settings before
removing the old ones" is safe for Dexcom and **unsafe for MiniMed**, because staging produces
concurrent double ingestion rather than a clean handover. Every document that carries that advice
generically needs the MiniMed exception.

**Derived from source**, not run as a live double-ingestion. Medium alone — the `sysTime`+`type`
upsert absorbs duplicate writes — **high in combination with BF-44**, where the two paths compute
different keys and nothing absorbs them.

### BF-46 · eleven API v3 variables nobody can look up, one family of which deletes data

`lib/api3/index.js:24-38` defines `setENVTruthy`, which reads `process.env[varName]` plus three
Azure/lowercase spellings **directly** — not through `lib/server/env.js`, not through
`lib/settings.js`. Call sites: `API3_SECURITY_ENABLE`, `API3_DEDUP_FALLBACK_ENABLED`,
`API3_CREATED_AT_FALLBACK_ENABLED`, `API3_MAX_LIMIT` (`:73-76`), `CI` (`:70`), and
`API3_AUTOPRUNE_<COLLECTION>` for the six registered collections (`devicestatus`, `entries`,
`food`, `profile`, `settings`, `treatments`).

`lib/api3/generic/collection.js:129-152` computes `deleteBefore = now − autoPruneDays × 24 h` and
calls `storage.deleteManyOr` **without awaiting the result**.

`grep -c API3_ README.md` is **0**. The same grep against `lib/server/env.js` and `lib/settings.js`
returns 0 each — so these names are invisible to every configuration census this programme has
run, and to every operator reading the documentation.

**The deletion path was read, not executed.** Severity is high on the combination: an undocumented
variable, reachable by a spelling nobody can look up, that irreversibly deletes a person's stored
glucose history, with the result unawaited so a failure is not even observed.

**Fix — UNVERIFIED.** Two parts, and the second is the load-bearing one: route these through
`env.js` so they appear in the configuration surface, **and document `API3_AUTOPRUNE_*` with what
it deletes and that it cannot be undone** before any hosted deployment sets it.

### BF-47 · an ordinary subject edit destroys stored fields, on today's release

The defect is on the current release, not introduced by `bf/auth`. On `origin/dev` and 15.0.8:

- `lib/authorization/endpoints.js:40` returns `pick(subject, ['_id','name','accessToken','roles'])`.
- `lib/admin_plugins/subjects.js` `PUT`s that object straight back.
- `lib/authorization/storage.js` `save()` does `collection.replaceOne({_id: obj._id}, obj, {upsert:true})`
  — a whole-document replace of the caller's object.

So editing a subject through the stock admin UI **already** destroys `notes`, `created_at` and any
field a third-party administration tool has stored. Silently, with no error, and not recoverable by
reverting code.

**What `bf/auth` changes, precisely** — it narrows the loss rather than introducing it:

- it **adds `notes`** to both the response and the allow-list, which *reduces* one case;
- it introduces `SUBJECT_FIELDS` / `ROLE_FIELDS` / `ownedFields()`, so a third-party tool can **no
  longer preserve its own fields by sending them in its own `PUT`** — previously it could, because
  `save()` wrote the caller's object as given.

Keeping the derived `accessToken`/`accessTokenDigest`/`digest` out of the database is correct and is
the point of that commit (BF-17). The narrower change that achieves the same security goal is to
delete only `DERIVED_SUBJECT_FIELDS` and pass unknown fields through.

**Derived from source on `origin/dev` and on `bf/auth`. Not reproduced against a deployment.**
**Maintainer decision 2026-09-23**: the allow-list is intended. A corpus check found no open-source
client that stores other subject fields; the one it found sends a misspelled field (BF-89). On
`dev` and 15.0.8 what remains is the admin page, which fetches subjects without `notes` and
`created_at` and saves the whole subject back, clearing both; `bf/auth` (PR #8754) serves `notes`,
and `created_at` is still lost (BF-17).

### BF-48 · four undocumented variables read straight from `process.env`

`lib/plugins/webhook.js:36-39` reads `WEBHOOK_PROTOCOL`, `WEBHOOK_HOST`, `WEBHOOK_PORT` and
`WEBHOOK_PATH` from `process.env`, bypassing `env.js`, the settings layer and `extendedSettings` —
which `findExtendedSettings` would populate as `extendedSettings.webhook` if the plugin asked.
`grep -c WEBHOOK_ README.md` is **0**.

The reads are *inside* `module.exports = function webhookPlugin() { … }`,
so they run when the factory is invoked (`lib/plugins/index.js:71` and `:106`), **not** at module
load. The conclusion survives — the reads are of `process.env`, not of `ctx`, so per-tenant
configuration still cannot reach them — but the fix is an ordinary call-site change, not a
module-load rewrite.

**Single-tenant impact**: undocumented and unconfigurable through any documented mechanism.
**Multi-tenant impact**: every tenant's webhook posts to the same host. Not reproduced against a
running instance.

### BF-49 · a security header with two spellings, and five dead settings keys

`lib/settings.js:48` defines the camelCase key `secureHstsHeaderIncludeSubdomains`, so the settings
layer's own `nameFromKey` produces **`SECURE_HSTS_HEADER_INCLUDE_SUBDOMAINS`** — which it accepts
and stores. `lib/server/env.js:114` reads **`SECURE_HSTS_HEADER_INCLUDESUBDOMAINS`** (no underscore),
and `lib/server/app.js:144` consumes `env.secureHstsHeaderIncludeSubdomains`.

Grep over `lib/`, `views/` and `static/` finds **zero** consumers of
`settings.secureHstsHeaderIncludeSubdomains`. `README.md:399` documents the *working* spelling, so a
README-follower is fine and a settings-dictionary reader is not.

The same dead duplication **without** a spelling divergence exists for `insecureUseHttp`,
`secureHstsHeader`, `secureCsp` and `secureHstsHeaderPreload` (`settings.js:49`) — five dead keys in
all, four of them security-related.

**Why it matters past tidiness**: a tenant-admin UI generated from the settings dictionary would
offer five settings that do nothing, one of them a security header. That is D7/D13 work reading a
list that lies.

### BF-50 · a documented variable nothing reads

`README.md:240` documents `MONGODB_COLLECTION` (default `entries`) as "The Mongo collection where
CGM entries are stored". Grep over `lib/` and `bin/` returns **no reader**; the code reads
`ENTRIES_COLLECTION` or `MONGO_COLLECTION` (`lib/server/env.js:211`). The only occurrence of the
string in the tree is the README line.

An operator who sets it gets the default and no error. **Fix: correct the README.** There is no
code landing site.

### BF-51 · the Azure template's Node knob is inert

`azuredeploy.json` declares a `WEBSITE_NODE_DEFAULT_VERSION` parameter and **references it nowhere**:
`parameters('WEBSITE_NODE_DEFAULT_VERSION')` occurs **0** times in the raw template text on
`origin/dev` and on `origin/chore/retire-jsdom`. The `appSettings` entry's value is the literal
string `8.11.1` on both refs, while the parameter's `defaultValue` is `16.16.0` on dev and `~24` on
cut 1.

So no Azure operator's Node version is controlled by the field that appears to control it, and cut
1's change of that default has no effect on a deployed site.

**Not reproduced against a live Azure deployment** — there is no Azure environment on this machine.
*Why deployments work today* is therefore an open question attached to this entry, not a finding:
the platform presumably ignores `8.11.1` as unavailable and falls back.

### BF-52 · the age plugins can only *ask* for their urgent alarm in one window

`lib/plugins/insulinage.js`, after BF-28's fix:

```js
:90   if (insulinInfo.age >= prefs.urgent)   { insulinInfo.level = levels.URGENT; …   // threshold
:92   sendNotification = insulinInfo.age === prefs.urgent;                            // equality
```

The **level** is continuous — correct for as long as the reservoir is overdue, and that is what
BF-28 fixed. The **notification request** is made only while `age === threshold` **and**
`minFractions <= 20`, so the window is minutes 0–20 of the threshold hour. The server evaluates on
every heartbeat (60 s) and every upload, so inside the window it asks about 20 times; the request
is lost only when nothing evaluates during those minutes (a restart or deploy, a sleeping host, a
stalled data load), and nothing later asks.

`git show 8714093b -- lib/plugins/insulinage.js` confirms the only production change on `bf/alarms`
is `insulinInfo.urgent` → `prefs.urgent` on the `>=` line; the `===` line is untouched. The shape
is the same in all four plugins (`insulinage`, `cannulaage`, `sensorage`, `batteryage`) and at all
three levels (info, warn, urgent), and the three siblings have shipped with it for years.

**Reproduced 2026-09-23** ([evidence](../../60-research/remedial/bf52-age-push-once-2026-09-23.md)):
a sequence test that drives each plugin the way `bootevent.js` does is red on `74fc6619` (17
failing) and on `15.0.8`.

**Decided 2026-09-23 (maintainer)**: the reminder is sent once even if the window is missed, which
makes the current behaviour a defect (graded `medium`). **Fixed** on local branch
`bf3/age-push-once` `896629f8` (not pushed): `lib/plugins/agenotify.js` remembers, per plugin
instance and per change event, which levels have been requested, and requests a missed level once.
Nothing that fires today stops firing. Suite 2410/0/3 on Node 20 and 22; with the fix reverted, 17
red. One `sensorage` test expectation changed because it asserted the defect, and the README's
`*_ENABLE_ALERTS` and `IAGE_URGENT` entries changed. For the reviewer: the record is in memory, so a
restart re-sends one reminder for an item already overdue, and the first check after upgrading
sends one for each overdue item. **Deferred (maintainer, 2026-09-23)**: not in 15.0.9; it ships in
a later release, paired with BF-92, after delivery through `pushnotify` and Pushover is measured.

### BF-53 · the documented test commands do not run the test under review

Two separate defects with one consequence.

**(a) The scripts do not cover the suite.** On `origin/dev` `a8888f0d` there are **159**
`tests/*.test.js`. `npm run test:unit` is a brace list resolving to **44** files;
`test:integration` to **89**. The union is **107**, leaving **52** files run by neither. Measured by
expanding both brace lists with bash `shopt -s nullglob` in a worktree at that commit and using
`comm -23` against the full glob.

Among the 52 are the only tests for this batch's own findings —
`tests/boluscalc.quickpick.test.js` (**BF-35**, high), `tests/receiveddata.merge.test.js` (BF-36),
`tests/browser-utils.queryparms.test.js` (BF-37) and `tests/dataloader.test.js` (the `bf/cache`
change). **Demonstrated in practice**: `bf/food`'s `npm run test:unit` returned 361 passing / 0
failing while never loading BF-35's test.

**(b) A single-file run is not a single-file run.** `npm test -- tests/x.test.js` **appends** the
argument to the script's own `./tests/*.test.js` glob, so it runs the whole tree *plus* the named
file, loaded twice. Two consequences: a per-file gate cannot be read red-or-green for its own
subject, and a "must fail today" gate reports failure for any unrelated reason — and the baseline
with no `mongod` running is already 6 failing.

**This is not a CI gap.** `.github/workflows/main.yml` runs `npm run-script test-ci`, which is
`mocha … ./tests/*.test.js` over all 159. The hole is in the local scripts and therefore in every
contributor's and every agent's loop.

**Also measured**: `npm run test:unit` is **not** database-free. With
no `mongod` reachable it fails 6 tests (`verifyauth` ×4, `API_SECRET` ×2) on pristine `dev`.

**Fix — UNVERIFIED.** Either make the two scripts partition the 159 files, or add a `test:file`
script that does not carry its own glob. Whichever is chosen, the check that it worked is a file
count, not a green run.

### BF-54 · the treatment-drag clamps are unexercised, and deleting them is invisible

```js
lib/client/renderer.js:766        Math.min(Math.max(0, event.x), chart().charts.attr('width'))
lib/client/renderer.js:772-773    Math.min(Math.max(0, event.y), chart().focusHeight)
```

*Line numbers are `origin/dev` `74fc6619`; `v15.0.8` has the clamps at `:764` and `:770-771`,
where they read `d3.event`.*

**Reproduced by deliberate breakage** on an isolated copy of `origin/dev`: replacing both with the
raw `event.x`/`event.y` — substitution confirmed applied, grep count 2 → 0 — leaves
`tests/dependency-d3.test.js` at **24 passing, 0 failing**.

**It is the second vacuity mode, and instrumentation says which.** The drag handler is invoked 25
times, but with only two `x` values (20, 400) and three `y` values (20, 150, 380), every one
strictly inside 0..900 and 0..399. The clamp executes on every call and its boundary is never
reached: the code distinguishes the branches; the corpus never exercises the property.

**Why the clamps are load-bearing.** The clamped `x` feeds
`newTime = new Date(chart().xScale.invert(x))`, and the drag-end handler with operation `Move`
emits `socket.emit('dbUpdate', {collection:'treatments', _id, data:{created_at: newTime.toISOString()}})`.
The same clamped `x`/`y` select the drop-zone operation — *Remove*, *Remove insulin*, *Remove
carbs*, *Move carbs*, *Move insulin* — via `isInRect`. **A treatment's timestamp is what IOB and
COB key off.** These are also the exact lines the D3 6 event-object migration rewrote
(`d3.event.x` → `event.x`), i.e. the least covered lines that migration touched.

**No defect in shipping behaviour was reproduced.** The clamps are present and correct today.

**Fix — UNVERIFIED but cheap**: two cases dragging to `x = -50` and `x = 1200`, asserting
`newTime` stays inside the chart window. Both currently pass with the clamps deleted, which is the
whole point.

**Coverage that does exist.** `tests/dependency-d3.test.js` is 218 lines driving the real renderer and chart against the D3 7
browser bundle, 24 passing, and verified non-vacuous by deliberate breakage at the migration's core
hazard — reverting mouseover handlers to the D3-5 signature is caught, breaking `d3.pointer` in
`chart.js` is caught. The real gap is narrower and sharper: jsdom's stubbed geometry (the fixture's
own comment says "jsdom has no SVG animated width/height"; `getBoundingClientRect` is stubbed to
900×600), plus these two clamps.

### BF-55 · merging a cut deletes the only test for a fix shipping in 15.0.9

`git merge-tree --write-tree origin/dev origin/chore/retire-jsdom` reports
`CONFLICT (modify/delete): tests/clock-client.test.js` — deleted on the cut, modified on `dev`.

`dev`'s commit `06372e1d` ("show concern for low and falling clock readings") changes
`lib/client/clock-client.js` (+5/−1) and adds **+56 lines of test** covering the low-and-falling
concern face across six falling directions, five non-falling directions, both unit systems and a
stale-reading case.

Cut 1's replacement `tests/browser/clock-client.test.js` is 116 lines covering face-component
construction and markup/XSS injection. `grep -ciE 'concern|falling'` returns **0** against it, with
`dev`'s file as positive control returning **3**.

`lib/client/clock-client.js` is **not touched by cut 1**, so the production fix auto-merges
silently and only its test disappears. **Resolving the conflict by taking either side is wrong**:
the deletion is correct (jsdom retirement) and the 56 lines must be ported into the Playwright
suite. Applies identically to cuts 2, 3 and 4, which all contain cut 1.

**Related and undercosted**: "run the modernization branch's browser suite against the release tree
— one CI run plus a cherry-pick of `tests/browser/`" is not a one-CI-run task. Cut 1 also deletes
`tests/dependency-d3.test.js`, `tests/fixtures/d3.js`, `tests/fixtures/d3-chart.js` and
`tests/client.renderer.test.js`, and its `tests/browser/chart-interactions.test.js` requires
`./fixture` (playwright-core), `./modules` (`buildModules`) and `./hooks.js`. Running it against
`dev` means porting the Playwright harness and its module-building fixture onto a tree that has
neither. It is still the strongest option.

### BF-56 · merging a cut silently reverts dev-only changes

Root cause: cuts 1-4 are each **133 commits behind** `origin/dev` `74fc6619` and conflict against
it in 7, 14, 16 and 18 paths (2026-09-22; queue `RT-REBASE` re-measures). The cut tips date to
2026-09-05/06, so a rebase has been needed since `dev` moved on 2026-09-09.

Two of the conflict hunks were read out of the written tree object:

| file | `dev` side | cut 1 side | taking either side wholesale |
|---|---|---|---|
| `package.json` lines 137-142 | `mongomock` + the `234d47c8` connector tarball | the **v0.0.13 tag** tarball | keeping cut 1's rolls the connector **back past the log-narrowing commit into the tree BF-42 describes** |
| `lib/server/bootevent.js` lines 328-347 | a bare connector `require` | a guard that skips the connector when no source is configured | keeping `dev`'s drops the guard |

Separately, an env census over `readENV*` in `lib/server/env.js` gives `master` 30 names and `dev`
32 — the delta being exactly **`CONNECT_DEBUG` and `DEBUG_LOGGING`**, both of which disappear from
an operator upgrading `dev` → cut 1. Reproduced by
`tools/qc/semver-surface-gate.js --base origin/dev --head origin/chore/retire-jsdom`, which reports
`env vars REMOVED (accepted-and-ignored risk)` and `nightscout-connect pin moved`.

**Not reproduced against a running deployment.** **It is also possible the train assumes a merge of
`dev` into each cut before release**, in which case this is a fact about the branches rather than a
defect in the plan. Nobody has written that assumption down, and that is the open question attached
to this entry.

### BF-57 · the largest chart-adjacent change on `dev` has no line in the release decision

`git show --numstat 48075a18` ("Migrate charts to D3 7") touches exactly three production files:
`lib/client/renderer.js` (+25/−25), `lib/client/chart.js` (+2/−2), `lib/report_plugins/daytoday.js`
(+3/−3). Release-readiness §2 attributes five files to it. The other two are not D3 work:
`lib/plugins/loop.js` is `893e50bb` and `lib/client/clock-client.js` is `06372e1d` — and
**`lib/plugins/cob.js` (+49/−73) is `34e9b2da`, "fix(cob): use the COB reported by the uploading
system"**. §2 presented per-file `master`→`dev` aggregates as one commit's diff.

The error cuts both ways. The genuine D3 blast radius is **smaller** than stated (3 files, 30
lines). But the mistake **buries** a separate, larger, unreviewed behaviour change: at +49/−73,
`cob.js` is more than twice the size of the entire D3 migration and currently has no line of its own
in the 15.0.9 release decision.

**The COB change itself was not audited and no claim is made that it is wrong** — which is exactly
why the severity is `unsettled`. The defect asserted is that it is invisible to the decision because
it is described as part of something else. It carries the stack's governance profile: single author,
no human review.

**Carbs-on-board feeds what a person reads when deciding about food and a correction.** It warrants
its own review line before 15.0.9 is cut.

### BF-58 · a floating base image against a patch floor

`Dockerfile` is `FROM node:22-alpine` for builder and runtime on `origin/dev` **and** on every
cut, while cuts 1-5 declare `engines.node = "^22.23.2 || ^24.20.0"` and
`lib/server/runtime-policy.js` calls `semver.satisfies(process.version, supported)` followed by
`process.exit(1)`, invoked from `lib/server/server.js` before configuration load. `origin/dev` is
unaffected — its floor is `>=20.x`.

**Reproduced 2026-09-21 inside the image**: the floating tag resolved to a 22.x patch below the
floor, so a container built from cut 1's own Dockerfile exits 1 at boot:

```
$ docker run --rm node:22-alpine node --version
v22.22.0
$ docker run --rm -v "$PWD":/app:ro -w /app node:22-alpine \
    node -e "require('./lib/server/runtime-policy.js')()"
ERROR: Node v22.22.0 is not supported. Nightscout requires Node ^22.23.2 || ^24.20.0.
exit 1
```

The same holds for all five cuts (measured across all five refs). Pushing to `dev` or `master`
fires `main.yml`'s `docker-build` job and publishes to Docker Hub, so merging a cut would *publish*
the non-booting image rather than merely fail CI. The boundary is exactly what it declares,
reproduced via `n exec` on six versions: 20.20.0, 22.12.0, 22.22.0 and 24.15.0 are refused;
22.23.2 and 24.20.0 boot, confirmed through `lib/server/server.js` (the `npm start` entry).

**The defect is the floor, not the image.** With `runtime-policy.js` stubbed to a no-op, measured
2026-09-21:

| Node | cut 4 unit suite | cut 1 Playwright suite |
|---|---|---|
| 24.20.0 | **310 passing / 0 failing** | — |
| 24.15.0 | **310 / 0** | — |
| 22.23.2 *(declared floor)* | **310 / 0** | — |
| 22.22.0 *(what `node:22-alpine` was)* | **310 / 0** | — |
| 22.12.0 | **310 / 0** | **21 / 0** |
| 20.20.0 | **310 / 0** | **21 / 0** |
| 18.20.8 | 295 / **15 failing** | — |

The only break is at 18, and all 15 failures are `ERR_REQUIRE_ESM` from `sanitize-html` requiring
the ESM-only `htmlparser2`; `require(esm)` is unflagged in 22.12 and backported to 20.19. So the
dependency-derived floor is about `^20.19 || ^22.12 || >=24`, and the declared floor excludes a
working major line and eleven working 22.x patches. `docs/runtime-upgrade.md`, from the same commit
(`a95c2ce5`, 2026-09-05), says the minimum patches *"reflect the supported release baseline at the
time of this change"*, and states the image should track *"the official major tag"*: the floor and
the documented image strategy are incompatible. The maintainer's position is that Node
compatibility has historically been good and over-restricting has harmed the project; fixing the
image tag alone would hide the finding. See queue item RT-NODE-FLOOR-TESTED.

**Fixed 2026-09-21** on the local rebase branches `rt/cut1`…`rt/cut4` (`ed21961f` and its merges up
the stack, not pushed): `engines.node` is `^22.12 || >=24` on the maintainer's decision, the
Dockerfile is untouched, and `node:22-alpine` boots, verified inside the image.
`tools/queue/gates/node-floor-consistency.js`, which reads both files out of the git object
database, is 9/9 green against each prepared cut and red against the published refs.

**Docker is the primary distribution path**, so the symptom — container starts, prints the
runtime-policy message, exits — should be **named in the release notes** of any release carrying a
patch floor, so an operator recognises it rather than assuming data loss.

**Partial mitigation in CI**: from cut 1 onward the `docker-build-pr` job builds the image and runs
`docker run --rm "$IMAGE" node -e "require('./lib/server/runtime-policy')(); …"` against it, plus a
start-up smoke test. The `docker-build` job that **publishes** to Docker Hub on `master`/`dev` has
no such step and builds with `no-cache: true`, so it re-resolves `node:22-alpine` at publish time
without re-validating.

### BF-59 · CI stops testing the floor it enforces

> **Measured 2026-09-21**: there is no regression at the boundary today. Cut 4's unit suite is
> **310 passing / 0 failing on 22.23.2** — the exact floor cuts 3-5 dropped from the matrix — and
> **310 passing on 24.20.0**; cut 1, whose matrix still carries both floors, gives the same count
> on each. Measured with `n exec`, mongod 7.0.43, against the locally rebased `rt/cut1`…`rt/cut4`
> (RT-REBASE). **Fixed 2026-09-21** on those branches (not pushed) by removing the subject: with
> `engines` at minor precision (`^22.12 || >=24`) there is no patch boundary left to guard, so every
> job tests `['22','24']`.

Read from each ref's `main.yml` test-job matrix: cuts 1 and 2 use
`node-version: ['22.23.2','22','24.20.0','24']`; cuts 3, 4 and 5 use `['22','24']`. The two version
numbers the software refuses to start below are exercised by **no test job** from cut 3 on.

`engines` is byte-identical across all five cuts, so this is **lost coverage rather than a changed
requirement**.

### BF-60 · fifteen refs, one version string, two Node floors

`git show <ref>:package.json` parsed at sixteen refs:

| refs | `version` | `engines.node` |
|---|---|---|
| `origin/master` | 15.0.8 | `>=20.x` |
| `origin/dev` and all nine `bf/*` branches | **15.0.9** | `>=20.x` |
| all five `chore/*` cut tips | **15.0.9** | `^22.23.2 \|\| ^24.20.0` |

Two artefacts claim the same version string with different runtime requirements, and one of them
deletes two CGM ingestion paths. An operator reporting "my 15.0.9 will not start" cannot be triaged
from the string.

**Compounded**: both cut-4 migration shims emit error text saying "retired in Nightscout 15.0.9",
while on the adopted train 15.0.9 is the bug-fix release and retires nothing — so an operator who
reads that message and checks the release notes finds a contradiction. (Precisely: the exact string
"retired in Nightscout 15.0.9" occurs three times; two further `bootevent.js` log lines say
"retired in 15.0.9".)

**Severity medium, not high, because no released artefact is affected today** — `master` alone is
released, at 15.0.8. The fix is one pre-release identifier per branch and it closes the problem
completely. It should land **before** any of these branches is tagged, not after.

### BF-61 · cut 4 takes the whole site down for an unprepared MiniMed operator

**Reproduced** by executing `chore/mime-exposure-review:lib/server/mmconnect-connect-compat.js`
under node in four environment shapes, using the real `env.extendedSettings.{bridge,mmconnect,connect}`
shape rather than flat process-env names.

| shape | result |
|---|---|
| `MMCONNECT_*` set, no `CONNECT_COUNTRY_CODE` | `{migrated:false, error:'…Set CONNECT_COUNTRY_CODE… The country cannot be inferred from MMCONNECT_SERVER.'}` → **boot error** |
| `BRIDGE_*` and `MMCONNECT_*` both set (**works today**) | bridge shim sets `connect.source='dexcomshare'`, then the mmconnect shim refuses: "cannot run alongside a different CONNECT_SOURCE" → **boot error** |
| two control shapes | clean |

**The consequence is worse than losing ingestion.** `setupConnect` pushes the error onto
`ctx.bootErrors`; `lib/server/app.js:202` then installs `app.get('*', bootErrorView)` **and
returns**, while `lib/server/server.js:61` returns before websocket setup. The deployment serves the
boot-error page for every route: no API, no sockets, no charts, no data.

Two things follow that no summary of cut 4 carries:

1. **No MMCONNECT operator can upgrade without manual reconfiguration**, because the shim itself
   states the country cannot be inferred — and `mmconnect-connect-compat.js` does not exist on `dev`
   or `master`, so no release warns them first. The only MiniMed warning shipping today is a generic
   "PLEASE CONSIDER nightscout-connect instead." naming no setting. (Dexcom is the opposite case:
   `bridge-connect-compat.js` is on master and dev already, and `dev` prints five `DEPRECATION
   WARNING` lines, one naming `DEXCOM_BRIDGE_USE_LEGACY`.)
2. **Concurrent multi-source CGM ingestion is removed** — two independent boot stages today become
   one `CONNECT_SOURCE` with nowhere for the second source to go.

**Decided 2026-09-23 (maintainer): the hard stop is intended.** These settings are usually a
site's primary source of data, so a misconfigured one should stop the site with a page that says
what to fix, the same convention `checkSettings` uses for `MONGODB_URI` and `API_SECRET`. What the
decision requires of the removal:

1. **The fix the page names must be enough.** The 15.0.9-rc rehearsal (`cut-rehearsal-on-15.0.9-rc-2026-09-23.md`
   §4.5) measured that setting `CONNECT_COUNTRY_CODE` still leaves the error page unless `connect`
   is also in `ENABLE`. Either the migration enables `connect` or the message names both.
2. **The messages must not say "retired in Nightscout 15.0.9".**
3. **BF-63's renderer guard** stays (in `dev` via PR #8753), so the page shows the message.
4. **The RT-5 gate's pass condition changes** from "no shape produces a boot error" to "each shape
   that stops the site names its fix, and applying that fix boots".

**Fixed 2026-09-23** on local `rh/cut1-retire-legacy` (`c043fb2d`, not pushed), where the removal
now lives (lifted onto cut 1): items 1, 2 and 4 are done; in the boot matrix each stopping shape's
named fix boots 200/401/401; the rewritten gate is green there and red on `rh/cut4`
([cut 1 lift](../../60-research/modernization/cut1-legacy-bridge-lift-2026-09-23.md)). RT-4, a
deprecation release keeping the legacy plugin running, was dropped 2026-09-23; the deprecation
notice is in 15.0.9's release notes.

### BF-62 · a setting the previous release told operators to set is now ignored

Cut 4 deletes `bridgeUseLegacy` from `bridge-connect-compat.js` and deletes the `bootevent.js` line
that logged it, so `DEXCOM_BRIDGE_USE_LEGACY` becomes accepted-and-ignored — after `dev`'s own
`DEPRECATION WARNING` instructed operators to set exactly that variable.

**Checked specifically, and it is the reason this is low and not high**: Dexcom credentials are
still migrated to Connect unconditionally, so **ingestion continues**. This is not a
data-availability failure. What is discarded is the operator's expressed intent, silently.

**Fixed 2026-09-23** on local `rh/cut1-retire-legacy` (`c043fb2d`, not pushed): the override is
logged as ignored and Dexcom still migrates; regression test with break-it
([cut 1 lift](../../60-research/modernization/cut1-legacy-bridge-lift-2026-09-23.md)).

### BF-63 · the page that reports a boot error crashes on cut 4's boot errors

`lib/server/booterror.js`'s error-line map calls `pick(obj.err, Object.getOwnPropertyNames(obj.err))`.
The argument is evaluated **before** `pick()`'s null guard runs, so a boot error with no `err` key
throws `TypeError: Cannot convert undefined or null to object`.

**Reproduced** by running the renderer's map over five boot-error shapes with cut 4's own
`lib/utils/pick.js`:

| shape | result |
|---|---|
| `{desc:'CONNECT_COUNTRY_CODE is required'}` | **TypeError** |
| `{desc, err:null}` | **TypeError** |
| `{desc, err:'econnrefused'}` (the Mongo shape) | renders |
| `{desc, err:['a','b']}` (the ENV Error shape) | renders |
| `{desc, err:new Error('x')}` | renders |

Three controls render and only the two cut-4 shapes throw.

**Provenance**: `git diff origin/dev origin/chore/mime-exposure-review -- lib/server/booterror.js`
is **empty**. The renderer is unchanged and pre-existing; what cut 4 adds is the only two
`bootErrors.push` sites in the tree that omit `err` (`bootevent.js:330`, `:335`) — 7 such sites on
master and dev, all passing `err`; 9 on cut 4.

**Filed §1b because the two reachable shapes exist only on the unmerged branch** — but note that the
renderer weakness itself is in shipping code today, awaiting a caller.

**Fix, both halves**: make the renderer defensive, with a regression test asserting that a
`desc`-only boot error renders as HTML, **and** pass `err` at both call sites. This matters more
than an ordinary crash because the message it destroys is the mitigation for **BF-61**. **Partly
merged 2026-09-23**: the renderer half is in `dev` via PR #8753 (merge `3a38c6f2`); the other site,
cut 4's `pick.js`, is on the modernization branch only.

### BF-64 · the adopted release train describes a set of releases that cannot be built

The train is: 15.0.9 first, then cut 1, then cut 2, then **3+5 combined as a dependency release,
with cut 4 held back** behind a deprecation release.

**Reproduced**: `git merge-base --is-ancestor origin/chore/mime-exposure-review origin/chore/nightscout-modernization`
exits **0**; cut 5 is 154 commits past cut 4. Operator consequence confirmed directly rather than
inferred — `git cat-file -e <ref>:lib/plugins/bridge.js` and `:lib/plugins/mmconnect.js` succeed on
`origin/dev` and cut 3 and **fail** on cut 4 and cut 5, while `lib/server/mmconnect-connect-compat.js`
appears at cut 4 and persists into cut 5.

So the "dependency release" would ship **the CGM ingestion retirement one release early, and before
the deprecation release that exists to warn operators about it** — the single change this programme
has most consistently said to slow down on. Corroborating symptom: the connector pin would move
*backwards*, cut 5 pinning `b77e5bb` and cut 4 `c962a13f`, which is an ancestor of it.

**No branch is wrong.** The defect is in the description of how to combine them. It must be resolved
before Release 4's contents can be written down, and every document repeating the train needs the
caveat until it is. Options: stop the train at cut 3; ship cut 5 and accept that the retirement
lands with it; or revert cut 4's deletions out of cut 5, which is the only option that is not a
prefix cut.

**Maintainer direction 2026-09-23**: mmconnect is deprecated and removed as early as possible (it
does not work and carries deprecated dependencies), partly in the current cycle where appropriate;
with RT-4 dropped, 15.0.9's notes are the deprecation notice, so holding cut 4 behind a separate
release no longer applies. The removal is lifted onto cut 1 (local `rh/cut1-retire-legacy`, 8
cherry-picks); cut 4's remainder has no CGM-path removal, and a trial merge conflicts only in
legacy files and manifests ([cut 1 lift](../../60-research/modernization/cut1-legacy-bridge-lift-2026-09-23.md)).

### BF-65 · the train ships the leaking connector to upgraders first

`git show <ref>:package.json` on the three lower cut tips: **all three pin
`refs/tags/v0.0.13.tar.gz`** — the tree BF-42 describes, with no redaction and no guard. The adopted
train ships cut 1 and cut 2 **first** as low-blast-radius releases and holds cut 4 — which carries
most of the redaction — back longest.

So an operator upgrading to cut 1 or cut 2 as they stand moves from a leaking connector to the same
leaking connector, in a release whose stated selling point is that it is low-risk.

**The pins are measured; the ordering is quoted** from release-readiness §5 and was not re-derived
here, so this entry is an inference from combining the two. It is cheap to remove either way: all
three pin the v0.0.13 **tag**, so moving them to the connector release is the same one-line change as `dev`'s,
with no incomparability to reason about.

### BF-66 · the deployment's own tokens fail its own tenant check

`lib/authorization/index.js:289` mints a JWT with the payload `{accessToken}` and nothing else.
`grep -rn signJWT lib/ bin/` returns only `enclave.js:58` and that line, so there is no other minting
path.

**Reproduced** by executing both modules on `crm-seam` `81a1f6ce` with exactly that payload:
`tenantClaim` returns `null` and `credentialRefusal` returns *"This credential does not name a
Nightscout site."* **Control**: the identical token with a `tenant` field added returns `null` from
`credentialRefusal`, i.e. proceeds.

**It fails safe** — refusing rather than admitting — which is why it has gone unnoticed, and why the
severity is medium rather than high.

**Fix — UNVERIFIED, and it belongs to T3.0**, because the task that introduces the per-tenant signing
key (D14) is the task that chooses the payload. Fixing it separately would mean choosing the claim
twice.

### BF-67 · an alarm threshold is quietly changed and only the server log says so

`lib/settings.js` `verifyThresholds()` enforces `bgLow < bgTargetBottom < bgTargetTop < bgHigh`. It
does not reject a violation — it **rewrites** the offending value to its neighbour ±1 and calls
`console.warn` twice:

```js
if (thresholds.bgHigh <= thresholds.bgTargetTop) {
  console.warn('BG_HIGH(' + thresholds.bgHigh + ') was <= BG_TARGET_TOP(' + thresholds.bgTargetTop + ')');
  thresholds.bgHigh = thresholds.bgTargetTop + 1;
  console.warn('BG_HIGH is now ' + thresholds.bgHigh);
}
```

Defaults are `bgHigh 260 / bgTargetTop 180 / bgTargetBottom 80 / bgLow 55`, in mg/dL.

**The reachable case is a unit mix-up, which is the commonest configuration error there is.** An
operator who thinks in mmol/L and sets `BG_HIGH=14` is asking for an urgent high at 14 — in mg/dL
that is below `bgTargetTop`, so it is silently stored as **181**. They believe they have set a high
alarm and they have set a different one. The same applies at the bottom: `BG_LOW=90` against the
shipped `bgTargetBottom` of 80 is stored as `bgTargetBottom - 1 = 79`. The guard is one-sided: a
`BG_LOW` *below* its neighbour, such as an mmol/L `3.9`, is not rewritten at all (BF-86).

**The guard is right; the silence is the defect.** Refusing a contradictory threshold set at boot
would be defensible, and so would correcting it — but not with the only evidence on stdout, where a
self-hoster on a hosted platform may never see it. Grep over `lib/client/` and `views/` finds **no**
surface that reports the rewrite; the person sees the corrected number as though they had chosen it.

**Reproduced** in-process by `tools/queue/gates/threshold-silent-rewrite.js`, which loads the
shipping `lib/settings.js` with three controls (shipped defaults, a converted mmol set, a consistent
mg/dL set — none rewritten) and fails on the two rewrites above.

**Fix — NONE PRESCRIBED.** Whether to refuse, to correct-and-announce, or to unit-check the input is
a maintainer decision with a safety dimension. What is not defensible is the current combination: change the
number, tell only the log.

**Hosted-tenancy consequence**: it surfaced while reviewing the per-tenant configuration spec, whose
proposed `CHECK` constraint on stored thresholds was described as a backstop. It is not one — a
partial override leaves the absent paths SQL `NULL`, the `AND` chain evaluates to `NULL` rather than
`FALSE`, and PostgreSQL accepts the row. So under hosted tenancy the row would be stored *and then*
silently rewritten by this function. The defect is in shipping single-tenant code today; the hosted
design inherits it unless T3.0 decides otherwise.

### BF-68 · `$type`'s operand is a type code, and exempting it from conversion broke a working request

A regression introduced and repaired inside `bf/coercion` before PR #8737 was opened. The reasoning
generalises: *"operands are not values, so leave them alone"* is very nearly right, and `$type` is
the exception.

`bf/coercion`'s first draft routed field values through a schema-driven converter and exempted
every operator whose operand is not a field value — `$regex`, `$options`, `$text` and `$type` — on
the ground that converting a regular expression to a number is nonsense. It is. But **`$type`'s
operand has a type of its own**: MongoDB takes either a numeric BSON type code or a string alias.

Measured against live `mongod` **3.6.8 and 7.0.43, identical on both**:

| query reaches the server as | result |
|---|---|
| `{$type: 2}` (number) | valid — selects string-typed values |
| `{$type: "2"}` (string) | **error: *"Unknown type name alias: 2"*** |
| `{$type: "number"}` (alias) | valid |

15.0.8 converts `$type` along with everything else, so `find[sgv][$type]=2` **works on the
shipping release**. Exempting it would have turned that request into an **HTTP 500**.

**Fix.** `operandReaderFor` in `lib/server/query-coercion.js` gives each non-value operator its own
reader rather than a blanket exemption. A digits-only `$type` operand becomes a number; anything
else — `number`, `string`, `objectId` — passes through as the string MongoDB expects. `$regex`,
`$options` and `$text` keep the blanket exemption, because for them it is correct.

**Severity is low.** Numeric BSON type codes in a v1 filter are rare, and the alias spelling was
correct throughout. **It never shipped**: it existed only between two drafts of `bf/coercion` and
was repaired in `f829ea11` before PR #8737 was opened (merged 2026-09-18, merge `025f1310`). It is
recorded because the next person to add an operator exemption needs to know that the blanket form
is wrong.

**Pinned by test.** `tests/query.operands.test.js` asserts both spellings, and the branch's own
non-vacuity check confirms adding `$regex` to the reader map fails exactly the `$regex` test.

### BF-27 · one `env` object, and a secret that deletes itself once read

`lib/server/env.js` builds its result onto a **module-scope** `env` object, so `config()` returns the
same object to every caller. `setAPISecret()` reads `process.env.API_SECRET` and then **deletes it
from `process.env`**, so the secret cannot be read a second time.

The two together mean a *second* `config()` call hands back an enclave that was never armed — and,
before the rebind, disarmed the first caller's.

**Not reachable in production**: there is exactly one call site, `lib/server/server.js:33`. It is
reachable in the test suite, where **62 files call `config()`**, which is how it was found.

**Why it stays in the register at `low` rather than being closed**: under `TENANCY_MODE=multi` the
"one process, one configuration object" assumption is the thing being removed, and a module-scope
singleton that self-destructs its own credential source is exactly the shape D15 exists to stop. It
is a live trap for T3.0's wiring step, not for an operator.

**No fix is prescribed** and none should be until T3.0 decides where configuration comes from, since
the obvious local fix — return a fresh object per call — changes what 62 test files share.


### BF-70 · the count endpoint took its aggregation pipeline from the URL — **merged 2026-09-18** (PR #8743)

> **DISCLOSURE FIRST. Read this paragraph before quoting the rest anywhere public.** This is an
> **unauthenticated read oracle over arbitrary collections**, live on the shipping release 15.0.8,
> and **this repository is public**. The fix is public in `dev` (PR #8743). The working
> reproduction is deliberately **not committed** — not here, not in the branch, not in the report;
> it is held outside version control. What is withheld is a copy-paste recipe against other
> people's deployments: describe the mechanism, never a request.

**Found 2026-09-18 while tracing BF-04's blast radius.**

`lib/server/aggregate.js` built its aggregation as

```js
[{$match: <find>}].concat(conf.pipeline || []).concat(opts.pipeline || [])
```

and `opts` is the caller's parsed query string — `count_records` at `lib/api/entries/index.js:519`
passes `req.query` straight to `storage.aggregate()`. So `GET /api/v1/count/:storage/where`
accepted arbitrary **aggregation stages** from the URL, not merely filter operators.

**Why that is a different class of problem from BF-04.** A `find` filter selects within the
collection the endpoint is about. An aggregation pipeline does not: it can read *other*
collections, and the count this module appends is returned under HTTP 200, which made the endpoint
an oracle over any collection in the database, including the auth collections.

- **Unauthenticated.** The route needs `api:entries:read`, which `AUTH_DEFAULT_ROLES=readable` —
  the shipped default — grants with no token.
- **Undocumented.** `pipeline` is in neither `swagger.yaml` nor `swagger.json` nor the README, and
  appears in no client in the [14-project census](../../60-research/tenancy/v1-operator-census-2026-09-14.md).
- **Unused in-tree.** `conf.pipeline` is `{}` at all three construction sites — `entries.js:216`,
  `treatments.js:437`, `devicestatus.js:160` — so nothing in this tree supplies one either.
- **Writes are blocked by accident, not design.** Write-capable stages are excluded only by the
  order in which the module assembles the pipeline. Nothing asserts that ordering.

**Reproduced 2026-09-18**, `reproduced` not `derived`: through the booted v1 app against
`mongod 7.0`, with no `api-secret` header, a value seeded into the auth collection was recovered
character by character from the count alone. The same probe against `bf/operators` `52b7b640`
returns HTTP 400 and recovers nothing — same machine, same database, same session.

**Fix**: the parameter is **refused with 400, not dropped**. Dropping it silently would answer a
different question under HTTP 200, which is the failure mode the whole `bf/operators` branch exists
to remove. `conf.pipeline` is kept, still works, and now gets a backstop pass through the
JavaScript guard, because it is the only remaining way a stage reaches the pipeline.

**Interaction with `bf/reads`**: that branch (BF-01, BF-05) edits the same function, so the two
conflict on this file. The conflict is mechanical, both edits compose, and the resolution is
written out in the report §4.2 rather than left to be rediscovered. Merged and measured: 2172
passing, 3 pending, 0 failing.

*Evidence*:
[BF-04/BF-70 report](../../60-research/remedial/bf04-bf70-operator-allowlist-2026-09-18.md) §3.
Merged 2026-09-18 via PR **#8743** (merge `1a36f023`); re-verified on the branch's `dev` merge
`9745cae2` — the probe still returns 400 and recovers nothing.


### BF-71 · the date window is dropped by any `dateString` key — and is not a control

The advisory calls this path its primary evidence and a full-history data dump. Run with a control,
it is a correctness defect and not a privilege boundary (below).

**The mechanism.** `enforceDateFilter()` applies its default bound only when nothing else has
constrained the date:

```js
if (!dateValue && !query.dateString && true !== opts.noDateFilter) {
  var minDate = Date.now( ) - opts.deltaAgo;
  query[opts.dateField] = { $gte: ... };
}
```

`dateValue` is `query[opts.dateField]`. The second test is a bare **presence check** on a different
field, so the operator involved is irrelevant — the default is dropped by `$ne`, by `$exists`, by
`$gte`, by `$regex`, by anything that puts a `dateString` key in the query. Refusing `$ne` would
not touch it, and no operator allowlist can: the key, not the operand, is what disables the bound.

**What it is not, measured.** `opts.deltaAgo` defaults to `TWO_DAYS * 2` at `lib/server/query.js:47`
under the comment `// TODO: discuss/consensus on right value/ENV?`. It is a paging default. The
control ran in the same process, on the same seed, against the same `mongod`:

| unauthenticated request | `readable` (shipped default) | `denied` |
|---|---|---|
| plain read, no filter | 200, **3 of 10** — window applies | 401 |
| **control** `find[date][$gte]=0` — allowlisted, documented | 200, **10 of 10** | 401 |
| `find[dateString][$ne]=x` | 200, **10 of 10** | 401 |
| `find[dateString][$exists]=true` | 200, **10 of 10** | 401 |
| `find[dateString][$regex]=.` | 200, **10 of 10** | 401 |

Three entries were seeded inside the window and seven outside it, the furthest 700 days back. The
control line is the finding: **an ordinary documented filter reaches the identical record set on the
identical authorisation.** And every form, the control included, is 401 once
`AUTH_DEFAULT_ROLES=denied` — authorisation runs before the query is built, so nothing here touches
it.

So the outcome the advisory describes is real — an unauthenticated caller can read the full history
of a default install — but the cause is not this code path. **The cause is that
`AUTH_DEFAULT_ROLES=readable` is the shipped default** (`lib/settings.js:39`, documented at
`README.md:243`), which means exactly that. Calling the `dateString` path a bypass implies a
boundary it is standing on, and there is no boundary: closing it would change nothing an operator
is exposed to.

**What is still worth fixing, and why it is `low` and not `none`.** Two ways of expressing the same
intent are not equivalent — one constrains the window and the other silently removes it — and the
asymmetry is invisible at the call site. A tenancy or quota layer that assumed `deltaAgo` bounded
the work a single anonymous request could cause would be wrong, and BF-72 is the case where the
size of that scan is what matters. Fix it as correctness: test `dateString` the way `dateValue` is
tested, or bound on whichever date field the query actually names.

*Reproduced* 2026-09-21 on `dev` `59430336`, booted v1 app, `mongod 7.0.43`, no `api-secret`
header, both role settings in one run. Probe held outside version control with BF-72's; nothing
about BF-71 itself is exploit-grade.

**Independently corroborated the same day** by
[the advisory auth-configuration matrix](../../60-research/remedial/advisory-auth-configuration-matrix-2026-09-21.md),
which booted one instance per configuration and tabulated fourteen anonymous requests across five
`AUTH_DEFAULT_ROLES` settings: `GET /api/v1/count/entries/where` answers 200 under `readable` and
**401 under `denied`**, as does every other v1 and v2 data route including `status.json`. It grades
this against the advisory it came from, `GHSA-r3gv-x7fw-j2v5`, and finds the `$where` half is what
survives.

### BF-72 · an unauthenticated `$regex` can spend minutes of database CPU

> **DISCLOSURE FIRST. Read this paragraph before quoting the rest anywhere public.** This is a
> **one-request unauthenticated denial of service against a default install**, live on the
> shipping release and on `dev`, and **this repository is public**. The mechanism is below; the
> three patterns that produce it are **deliberately not written down here**, and the probe is held
> outside version control twice over, as BF-70's is.

**Found 2026-09-21 while re-measuring the advisory's third PoC.** It is not the defect the advisory
describes there.

`$regex` (with `$options`) is in API v1's accept set **on purpose** — the 14-project client census
found real clients sending it, and a documented text-search affordance depends on it. So this is not an
injection and #8743 did not narrow it: the operator is meant to be there. What is missing is any
bound on the *pattern*. A caller-supplied string becomes a `mongod` regular expression with no
anchoring requirement, no length cap and no complexity limit, and `mongod`'s `$regex` implementation
backtracks. Evaluated across a collection scan, a short, suitably constructed pattern costs
superlinear time per document.

**Measured**, 20 000 seeded entries, `mongod 7.0.43`, one unauthenticated `GET` each, on
`/api/v1/count/entries/where`:

| request | wall time |
|---|---|
| control — same scan, no `$regex` | **22 ms** |
| benign anchored prefix `^a` | **29 ms** |
| nested-quantifier pattern A | **71 s** |
| nested-quantifier pattern B | **60 s** |
| nested-quantifier pattern C | **65 s** |

Stable across two independent runs. That is a **2 700×** amplification from a single short request
with no token, and it needs no unusual configuration: `AUTH_DEFAULT_ROLES=readable` is the shipped
default, the route needs only `api:entries:read`, and any v1 read path accepts the operator — the
count endpoint is convenient for measuring, not required. A real site's `entries` collection is far
larger than 20 000 documents.

**Why this is filed as availability and not exposure.** The collections a scan can reach —
`entries`, `treatments`, `devicestatus`, the three `prep_storage` admits — are already fully
readable on that default, and the API returns whole documents, so `$regex` reveals nothing a plain
read does not. Treating it as a data-extraction oracle, which is how the advisory frames PoC C,
overstates one half and misses the other. What it costs is the site's availability: Nightscout is
the screen someone looks at to decide about insulin, and a site that stops answering is the
failure that matters.

**Of the advisory's three PoCs this is the one that survives.** PoC A (`$where`) is closed by
#8743; PoC B is BF-71 and is not a boundary.

**On a fix, and what makes it hard.** The operator cannot simply be refused — clients use it, and
a documented search affordance depends on it. The candidates are a pattern length cap, requiring a
literal prefix, rejecting catastrophic-backtracking constructs, or moving to a linear-time engine; each trades
capability for cost and **none of them has been measured**, so no fix is claimed here. State:
reproduced, unfixed, and the remedy is a decision about the search affordance's contract.

*Reproduced* 2026-09-21 on `dev` `59430336`; unchanged on `origin/master` by inspection — the
allowlist admits `$regex` on both refs and the route exists on both — **not** separately timed
there.

**Severity context.** The two socket-surface disclosures that no configuration stops, measured
in [the advisory auth-configuration matrix](../../60-research/remedial/advisory-auth-configuration-matrix-2026-09-21.md),
are **BF-79** (`loadRetro`) and **BF-75** (`/alarm` delivery). Both disclose patient data and
outrank this availability defect; both are merged to `dev` and still present on 15.0.8.

### BF-73 · the production error page hands back a stack trace and absolute paths

> **DISCLOSURE FIRST.** This is live on the shipping release and on `dev`, and this repository is
> public. The mechanism below *is* the remedy — one commented-out line — so withholding it would
> withhold the fix. What is deliberately not written down is the request that triggers it, and the
> probe is held outside version control.

**Found 2026-09-21** while measuring `lib/server/purifier.js`'s size bounds for the two stored-XSS
advisories (GHSA-5mrq-gpqw-q5v5, GHSA-mjp4-84fw-gj4v). It is not either advisory's defect.

`lib/server/app.js` mounts express's `errorhandler` with its environment guard commented out:

```js
// Handle errors with express's errorhandler, to display more readable error messages.
var errorhandler = require('errorhandler');
//if (process.env.NODE_ENV === 'development') {
app.use(errorhandler());
//}
```

Byte-identical at `v15.0.7:343`, `v15.0.8:388` and `dev:388`. `errorhandler`'s HTML response
includes the exception message in the `<title>` and an `<ul id="stacktrace">` listing frames with
**absolute filesystem paths**. With `NODE_ENV=production` explicitly set, the instance still
returns it.

**Why it matters now.** The hardening that closes the two XSS
advisories added a new uncaught exception in `lib/server/purifier.js`, and that throw propagates
out of the v1 REST path uncaught (trigger held in the evidence doc's non-public probe). Measured on `dev` `59430336`: the response
body named `lib/server/purifier.js` by absolute path along with the deployment's directory
layout. So a fix for one class of defect created a convenient trigger for another.

**Scope, measured rather than assumed.** Seven malformed-query probes against the *unauthenticated*
v1 read surface on `dev` returned either 400 or a handled `{"status":500,"message":"Mongo Error"}`
JSON body — **none** leaked a stack. So this is not an unauthenticated finding on the evidence
gathered; it costs a write credential (`api-secret`, or a v3 token with create). No exhaustive
search for an unauthenticated trigger was made.

**Remedy, and why no patch is attached.** Restore the `NODE_ENV` guard, or replace `errorhandler`
with a handler that logs server-side and returns a bare 500. Either is one line. It is not written
here because the guard is **commented out deliberately and has been for at least seven years** —
`git log -L` carries the exact four lines, comment markers and all, through `7947e300` (2019-07-29,
"feat: API improvements", #4806), which only moved them. Somebody wanted the readable error page in
production, and restoring the guard takes that away from every operator who has been debugging with
it. That is a decision about the deployment's contract, not a typo, and it belongs to whoever owns
that contract. Filed, reproduced, unfixed.

**Addendum, measured 2026-09-25** on `v15.0.8` `92d08342` and on `bf/entries-unknown-id` `f79dc732`
(Node 22.23.2, MongoDB 7.0.43), while measuring BF-129. A second route to the same kind of
disclosure needs no crafted input: while MongoDB is unreachable, any read that reaches the database
answers a JSON 500 whose body carries the driver's error with its stack. It is not the HTML
`errorhandler` page, and the condition is an outage the requester does not control, but it
qualifies the scope paragraph above: that paragraph's seven probes were run with the database up.
The remedy is the same in kind (log the error server-side, answer a bare 500).

Evidence: [GHSA XSS pair verification](../../60-research/remedial/ghsa-xss-pair-verification-2026-09-21.md) §5.2 and §6.1.

### BF-74 · API v3 `settings` writes skip the purifier that every other collection gets

`lib/api3/shared/writePurifier.js` — added in `72a2257e`, the commit that closes
GHSA-mjp4-84fw-gj4v's root cause — declares:

```js
const PURIFIED_COLLECTIONS = [
  'devicestatus', 'entries', 'food', 'profile', 'treatments'
];
```

`lib/api3/index.js:67` enables six collections: those five **and `settings`**. `settings` is the
only enabled collection the purifier does not cover, and the file carries no comment explaining
the omission.

**Measured**, 2026-09-21, real v3 JWT against a booted instance of each ref, document read back
directly out of `mongod 7.0`:

| ref | `POST /api/v3/treatments` | `POST /api/v3/settings` |
|---|---|---|
| `v15.0.7` | `onerror` survives | `onerror` survives |
| `v15.0.8` | sanitized | **`onerror` survives** |
| `dev` `59430336` | sanitized | **`onerror` survives** |

The treatments column is the control that proves the purifier is wired up and working on those
refs; the settings column is the finding.

**Why this is low and not an XSS.** There is no first-party sink. `grep` over `lib/client/`,
`lib/report_plugins/` and `views/` finds **no consumer** of the v3 `settings` collection anywhere
in cgm-remote-monitor — it is storage that third-party apps write and read. Whatever they do with
it at render time is theirs. The finding here is the asymmetry, not a demonstrated execution.

**No fix is proposed, deliberately.** `settings` holds UI configuration, and `sanitize-html`'s
serializer rewrites entities; running it over configuration values could corrupt them in ways that
are worse than the gap. Whether to purify, to purify selectively, or to document the collection as
unsanitized is a decision about the collection's contract, and nobody has made it.

Evidence: [GHSA XSS pair verification](../../60-research/remedial/ghsa-xss-pair-verification-2026-09-21.md) §2.1, §4 and §6.2.

### BF-75 · the `/alarm` namespace broadcasts medical data to every socket connected to it

> **DISCLOSURE FIRST. Read this paragraph before quoting the rest anywhere public.** This is a
> **live unauthenticated disclosure of medical data on the shipping release 15.0.8**, with no
> released patched version (the fix is in `dev`, PR #8745), and **this repository is public**. The mechanism is below because an operator
> cannot act on a defect they cannot recognise and the fix is three lines they can read. The
> **probes, the seeding script and the harness are held outside version control** and are not
> reproduced here or in the evidence document.

**The mechanism.** `lib/api3/alarmSocket.js` accepts every connection to `/alarm` (`:36`), and
`emitNotification` (`:178`) delivers all five event classes with `self.namespace.emit(...)`. So
delivery depends on neither having subscribed nor being entitled to read.

`self.subscribe` (`:67`) is where the authorization lives, and it is correct — it resolves the
socket's credentials and computes
`perms.read = ctx.authorization.checkMultiple('api:*:read', auth.shiros)`. It then puts that
boolean in the response to the client and never consults it again. **What `subscribe` actually
gates is acknowledgement rights and nothing on the receive side.** That is the whole shape of the
defect: the decision exists, it is right, and the delivery path never asks for it.

**Measured, both refs, both arms**, all five classes driven through the real plugin paths —
threshold crossings via `POST /api/v1/entries` for `alarm`/`urgent_alarm`/`clear_alarm`, treatment
writes via `POST /api/v1/treatments` for `notification`/`announcement`. The socket in this table is
unauthenticated and **never sends `subscribe`**:

| ref | `AUTH_DEFAULT_ROLES` | anon v1 reads | all five classes received? |
|---|---|---|---|
| `v15.0.8` (= `origin/master`) | `readable` (shipped default) | 200 | **yes** |
| `v15.0.8` | `denied` | **401** | **yes** |
| `dev` `59430336` | `readable` | 200 | **yes** |
| `dev` `59430336` | `denied` | **401** | **yes** |

The 401 column is the control: in the hardened arm the REST surface genuinely refuses the same
anonymous caller, in the same process, at the same moment. In that arm the server even tells the
client `{"success":true,…,"read":false,"ack":false}` when it does subscribe — and then sends it
everything anyway.

**No shipped setting stops it**, measured rather than inferred: `AUTH_DEFAULT_ROLES=denied` no;
`AUTHENTICATION_PROMPT_ON_LOAD=true` no — it makes `subscribe` answer *"Missing or bad
accessToken"*, does not disconnect the socket, and does not change what `emit` reaches, exactly as
the advisory claims; `ENABLE=` (careportal off) removes only `notification` and `announcement`, by
removing the feature, and the three alarm classes still arrive. `lib/api3/index.js:113` constructs
the socket and `lib/server/app.js:294` mounts api3 unconditionally, so no flag removes the
namespace.

**What this is *not*, on the shipped default.** Every field of every payload was compared against
what the same anonymous caller gets from `treatments.json`, `entries.json` and `status.json` on a
`readable` install: dose, entering device, notes, event type, last SGV and all four thresholds are
already there, and `notifyhash`/`key` are sha1 over fields that are already there. **Nothing in the
socket payload is absent from the anonymous REST surface of a default install.** What the leak adds
on `readable` is timeliness — push instead of polling — plus one thing with no REST equivalent: a
server-labelled "this person is hypo *right now*" that a poller would have to re-derive. Hence 5.3
for the default and 7.5 for the hardened case, and the register grades the entry on the hardened
case because that is where a boundary is crossed.

**The main namespace was checked and is clean.** It has no notification path of its own;
`dataUpdate` is room-scoped behind the same `api:*:read`, and the only namespace-wide emit is an
integer viewer count. Measured on `v15.0.8` with `denied`: a socket that never sent `authorize`
saw `clients 1` and nothing else in 45 seconds while alarms and treatments were being generated.

**Affected range.** `git tag --contains 89d7eb679` gives `15.0.0` as the earliest, so the
advisory's `>=15.0.0` is correct and the first affected release is **15.0.0**.

**The fix.** Scope delivery to a room — the `DataReceivers` pattern from
`lib/server/websocket.js:791`, same permission string, not a second mechanism — and decide
membership on one question only: do this socket's resolved shiros include `api:*:read`? A helper
`applyReadEntitlement` joins or leaves `AlarmReceivers` accordingly, and the five emits target
that room.

**Decided 2026-09-21 (Ben West): shape B.** The socket is admitted at *connection* time if the deployment's anonymous default role already
permits reading — the same entitlement `AUTH_DEFAULT_ROLES` grants the REST surface to the same
anonymous caller — and re-evaluated on every `subscribe`. On `denied` the anonymous default
permits nothing, so the bypass closes exactly as under the stricter shape. On the shipped
`readable` default it permits everyone, so **a client that connects and never subscribes receives
what it has received since 15.0.0 and no client behaviour changes on the majority configuration**.

The rejected shape A required a successful `subscribe` on every configuration. It was rejected
because the marginal content disclosure on `readable` is measured at **zero**, so A removes no
disclosure there — only delivery — and because the `/alarm` protocol is in no swagger file and
nothing under `docs/`, so its third-party consumers cannot be enumerated and the failure mode if
one exists is a hypo alarm that silently stops arriving. Ben separately judged the web client to
be in practice the only consumer, which is the fact that would have argued for A, and chose B
anyway as insurance against that judgement being wrong.

Two properties of `ctx.authorization.resolve` were checked before calling it on every connection.
With neither secret nor token it takes the `!authAttempted` branch and **records no failed
request**, so an instance cannot throttle itself by accepting connections. It is `async` and
consults the failed-login delay list first, but with no delay pending no `await` executes and the
callback runs synchronously inside the connection handler — connecting is no slower. On an
address that *is* delayed the socket is simply admitted late, up to `AUTH_FAIL_DELAY`; that is
inherited by any room-scoped fix, is widened by B from subscribers to all clients, and is
recorded as a known cost rather than fixed here.

The part worth a reviewer's attention is not the server change, **and shape B does not remove
it**. `client.subscribeForAlarms` is called from exactly one place — the alarm socket's `connect`
handler — so **nothing re-subscribes after a viewer authenticates in the page**. A `denied`
instance still refuses the socket at connect, so *load → refused → prompt → enter secret* would
leave it in no room, receiving nothing, until it happened to reconnect. The fix therefore also
re-runs it from `hashauth.updateSocketAuth`. The source was already asking itself this at
`alarmSocket.js:150`: *"TODO: how will perms get updated after authorizing?"*

*Reproduced* 2026-09-21 on `v15.0.8` and `dev` `59430336` against `mongod 7.0.43`, in both
`AUTH_DEFAULT_ROLES=readable` and `AUTH_DEFAULT_ROLES=denied`, with the REST control in the same
run. Branch rebuilt on shape B at `012f1623` with **49 delivery cases and 2 ack cases**; the
delivery matrix now also pins a credential that resolves but may not read — a write-only token
and a no-permission token are refused the stream on `denied`, with the same tokens' 401 from
`/api/v1/entries.json` in the same run. **Five ablations**, each reproducing the specific wrong
outcome rather than a generic error, including one that reverts the connect-time admission and
turns exactly the five shape-B delivery cases red. Live positive control in both arms with
liveness asserted for every negative cell via the main namespace's `clients` event. Suite
2311 → **2362** passing, 3 pending, 0 failing. **Merged 2026-09-21** via PR #8745 (merge
`2b22c0ce`); origin's branch tip `a198e308` carries an integration merge of `dev` added on the way
in and was not re-measured.

Evidence: [GHSA-8849 alarm socket](../../60-research/remedial/ghsa-8849-alarm-socket-2026-09-21.md).

### BF-76 · a read-only token can silence every alarm on the instance, indefinitely

Found while fixing BF-75, in the same function, and **not part of GHSA-8849 as filed**.

`self.subscribe` has two branches. The web-client branch (`:137-149`) guards the `ack` handler with
`perms.ack = checkMultiple('notifications:*:ack', …)`. The native-client branch above it (`:83`)
registers the same handler with **no check at all**, and `resolveAccessToken` fails only when the
subject is unknown. So any token that names a real subject — including
`api:*:read`, including a role with no permissions — reaches
`ctx.notifications.ack(level, group, silenceTime, true)`.

That call is global: `lib/notifications.js:160-173` sets `alarm.lastAckTime` and
`alarm.silenceTime = time ? time : THIRTY_MINUTES` on the server's single alarm object, so every
viewer stops being alarmed, and acking URGENT recurses into WARN. `silenceTime` is taken straight
from the socket message with **no upper bound**.

*Reproduced* as a unit on `dev` `59430336`: a subscriber holding only `api:*:read` reached the
global ack; with the new guard removed, the ablation reproduces exactly that (`expected 1 to be
0`), and with it in place the read-only token is ignored while an admin token still works.

The authorization gap is fixed on `bf/alarm-socket-scope` as a separate commit, merged 2026-09-21
via PR #8745 (merge `2b22c0ce`). The unbounded `silenceTime` was left open then, as a product
decision about a safety function that should not ride along on an authorization fix. **Superseded
2026-12-16:** [#8976](https://github.com/nightscout/cgm-remote-monitor/pull/8976) (merge `5e3b5bf3b`)
bounds every acknowledgement by the alarm's configured duration on `dev`; not released.

Evidence: [GHSA-8849 alarm socket](../../60-research/remedial/ghsa-8849-alarm-socket-2026-09-21.md) §5a, §10, §11.

### BF-77 · the "readable by world" warning is switched off by the setting that widens access

Nightscout does not leave the shipped `readable` default unannounced. `lib/server/bootevent.js`
raises a **persistent** admin notice at boot:

```js
if (env.settings.authDefaultRoles == 'readable') {
  ctx.adminnotifies.addNotify({
    title: "Nightscout readable by world"
  , message: "Your Nightscout installation is readable by anyone who knows the web page URL. …"
  , persistent: true
  });
}
```

That is a good design: the default is permissive, and the product says so, every boot, to the
operator, with a link to the documentation for closing it.

**The deprecated `TREATMENTS_AUTH=off` defeats it.** `lib/server/env.js` implements that setting
by appending to the same string the warning tests:

```js
if (!readENVTruthy('TREATMENTS_AUTH', true)) {
  env.settings.authDefaultRoles = env.settings.authDefaultRoles || "";
  env.settings.authDefaultRoles += ' careportal';
}
```

`"readable careportal"` is not `"readable"`, so the compare fails and the notice is never raised.
Measured through `GET /api/v2/adminnotifies` with an admin credential, all three arms in one run,
on **v15.0.8** and again on `dev` `59430336`:

| configuration | resolved `authDefaultRoles` | anon read | anon `POST /api/v1/treatments` | notice |
|---|---|---|---|---|
| default | `readable` | 200 | 401 | **`notifyCount` 1, "Nightscout readable by world"** |
| `TREATMENTS_AUTH=off` | `readable careportal` | 200 | **200, record stored** | **`notifyCount` 0** |
| `AUTH_DEFAULT_ROLES=denied` | `denied` | 401 | 401 | `notifyCount` 0 |

Row 1 is the positive control — the notice does fire when it should. Row 3 is the negative
control — it correctly does not fire on a closed instance, so absence in row 2 is attributable to
the string compare and not to the notice being broken generally.

**Why this is worth a row of its own.** It grants no access. Everything row 2 allows is what the
operator asked for by setting `TREATMENTS_AUTH=off`. What is lost is the only signal they get,
in the configuration that is simultaneously world-readable and world-writable — and the signal is
lost *because* of the second half, which is the part that would have made a reader want the
warning more, not less.

**Merged 2026-09-21** via PR #8746 (merge `74fc6619`; `bf/readable-warning` `74731433`, off `dev`
`59430336`).

The decision moved out of `checkSettings` into a pure `worldReadableNotify(settings)` at module
scope in `lib/server/bootevent.js`, which returns the notice or `null` and is exported so a test
can reach it. It asks role membership through a new `lib/authorization/defaultroles.js`:

```js
function parse (value) { return (value || '').split(/[, :]/); }
function has (value, role) { return parse(value).indexOf(role) > -1; }
```

`lib/authorization/index.js:23` now reads through the same `parse`, so there is **one** reading
of the setting rather than two that can drift. That line is deliberately *not* a behaviour
change: the split is character-identical, empty element included, so `rolesToShiros` and
`permissionGroups` see exactly what they saw before. The empty element a leading separator
produces (`AUTH_DEFAULT_ROLES` unset plus `TREATMENTS_AUTH=off` → `' careportal'` → `['',
'careportal']`) never equals a role name, so `indexOf` needs no special case.

**The second notice** (wording approved by the maintainer 2026-09-21). Plain `readable` keeps its
existing title and message byte for byte. `readable careportal` gets:

> **Nightscout readable by world and open to treatment entry**
>
> Your Nightscout installation is readable by anyone who knows the web page URL, and it also
> accepts new treatment entries - carbs, insulin, notes and similar - from anyone who knows the
> URL, without a password. This happens when the careportal role is part of AUTH_DEFAULT_ROLES,
> either because you set it there or because the deprecated TREATMENTS_AUTH=off setting adds it.
> If this is not what you intended, please consider closing access by following the Nightscout
> documentation: https://nightscout.github.io/nightscout/security/#how-to-turn-off-unauthorized-access

One notice rather than two, because `lib/adminnotifies.js` aggregates by *message* and two
persistent entries would describe one configuration decision with one remediation link. The
claim is scoped to what `careportal` actually grants — `api:treatments:create`, so "treatment
entries", not "writable". The tone assumes the operator chose the setting on purpose: it names
both ways the role can arrive and says *if this is not what you intended*.

**`careportal` without `readable` is deliberately not warned about.** Today that combination
returns 401 to the anonymous write (BF-78), so a warning would be false. If BF-78 is resolved in
a way that changes it, `worldReadableNotify` is the single place that follows.

**Non-vacuity.** `tests/bootevent-readable-warning.test.js`, 20 cases in three groups: the
decision over every role list; the same decision against the string `lib/server/env.js` really
resolves, driving `config()` with the environment variables set, so the test fails if *either*
half of the pair moves; and the notice through the real `lib/adminnotifies`, counted once and
surviving the twelve-hour clean because it is persistent. Ablating by restoring `== 'readable'`
**inside the same seam** — so the failure cannot be a missing export — reproduces the original
symptom rather than noise:

```
1) warns on readable careportal, which is strictly wider:   expected null to exist
5) warns when TREATMENTS_AUTH=off widens the default:       expected null to exist
6) reaches the admin notify list for readable careportal:   expected 0 to be 1
```

7 failing, **13 still green** — every `denied` / stay-quiet case survives the ablation, which is
what makes the red attributable to this condition. Full suite 2311 → **2331** passing, 3 pending,
0 failing, +20 exactly.

**Re-measured live after the fix**, same four arms, `GET /api/v2/adminnotifies` with an admin
credential:

| configuration | resolved roles | anon read | anon `POST /treatments` | notice |
|---|---|---|---|---|
| default | `readable` | 200 | 401 | 1, **text unchanged** |
| `TREATMENTS_AUTH=off` | `readable careportal` | 200 | 200 | **1, wider text** |
| `AUTH_DEFAULT_ROLES=denied` | `denied` | 401 | 401 | **0, still silent** |
| `denied` + `TREATMENTS_AUTH=off` | `denied careportal` | 401 | 401 | **0, still silent** |

The last two rows carry as much weight as the second: a fix that made a hardened instance warn
about being world-readable would be worse than the defect, because it teaches operators to
ignore the notice. The anonymous `POST` still returns 200 on row 2 — this changes what is
*said*, not what is *allowed*.

*Found while building the configuration control for the five 2026-09 security advisories; see
[the configuration matrix](../../60-research/remedial/advisory-auth-configuration-matrix-2026-09-21.md).*

**A latent quirk found while testing this, not filed as its own row because it reaches no
operator.** `lib/server/env.js` `config()` is **not idempotent for this setting**: calling it
twice with `TREATMENTS_AUTH=off` yields `'readable careportal careportal'`, because
`eachSettingAsEnv` does not reset `authDefaultRoles` when `AUTH_DEFAULT_ROLES` is absent, so the
previous value persists and the append runs again. Production boots `config()` once, so nothing
ships broken. It is recorded here because it dictated how the new test resets state, and because
the fix on `bf/readable-warning` deliberately tolerates the repeated append — there is a test
case pinning that. Anyone refactoring `config()` toward reusability should know it first.

### BF-81 · two authorization-shaped settings, one boundary, and nothing that says which

Filed at the maintainer's request on 2026-09-21, after the week's work kept arriving back at the
same root.

**The two settings.**

| setting | default | what it actually does |
|---|---|---|
| `AUTH_DEFAULT_ROLES` | `readable` | **the access-control boundary.** Decides what an unauthenticated caller may do, on every API surface |
| `AUTHENTICATION_PROMPT_ON_LOAD` | false | decides whether the **web client is asked to log in**. Grants and denies nothing |

They sit thirty lines apart in the README, both sound like authentication, and nothing in the
documentation says that one is a boundary and the other is a prompt.

**Three consequences, each measured elsewhere in this register rather than asserted here.**

1. **An external reviewer's security patch keyed on the wrong one.** The reporter of GHSA-8849
   found a real unauthenticated-disclosure defect that nobody inside the project had, reported it
   responsibly, and wrote a fix. That fix gates on `AUTHENTICATION_PROMPT_ON_LOAD`, so on a
   hardened instance with that flag at its default it closes nothing — measured on their branch,
   a never-subscribing socket still received alarms while REST answered 401 in the same run. A
   reviewer who understood the subsystem well enough to find the defect still picked the wrong
   setting, which is the evidence that the naming is the problem.
2. **The `/alarm` protocol is not specified anywhere.** Not in `swagger.yaml`, not in
   `swagger.json`, nothing under `docs/`. Anyone who built a client against it read the wire. That
   is what made the BF-75 fix a judgement call rather than a lookup — the maintainer had to choose
   a shape without being able to enumerate who would break — and it is why the conservative shape
   was taken.
3. **`README.md:243` is false for the role an operator would most likely try.** It says
   `AUTH_DEFAULT_ROLES` accepts "`readable`, `denied`, or any valid role name". `careportal` is a
   valid role name and setting it alone does nothing at all (BF-78), silently.

**And a fourth, smaller one:** `TREATMENTS_AUTH=off` is documented (`README.md:247`) as adding the
`careportal` role, which is true, but not that it does so by *appending to `AUTH_DEFAULT_ROLES`* —
which is the mechanism behind BF-77 and is invisible to a reader of either entry alone.

**What would fix it** is documentation:

- state, next to both settings, that `AUTH_DEFAULT_ROLES` is the boundary and
  `AUTHENTICATION_PROMPT_ON_LOAD` is a client prompt that grants nothing;
- enumerate the shipped roles and their actual permissions — `denied` (none), `readable`
  (`*:*:read`), `careportal` (`api:treatments:create`), and the rest — rather than "any valid role
  name", and say which combinations are functional (see BF-78);
- say that `TREATMENTS_AUTH=off` appends to the role list rather than setting a separate flag;
- specify `/alarm` in the swagger documents, or state that it is internal and unsupported. Either
  is better than the current position, where third-party behaviour is defined by what the server
  happened to do.

**No branch.** This is prose in `README.md` and the swagger documents, and the wording is a
maintainer's to write.

*Related*: BF-75, BF-77, BF-78, and
[the reporter PR evaluation](../../60-research/remedial/ghsa-8849-reporter-pr-evaluation-2026-09-21.md),
whose closing section is the long-form version of this entry.

### BF-78 · `careportal` as a default role does nothing, and says nothing

`README.md:243` documents `AUTH_DEFAULT_ROLES` as taking "`readable`, `denied`, or any valid role
name". `careportal` is a valid role name — one of the five in `lib/authorization/storage.js` —
and it grants exactly one permission:

```js
, { name: 'careportal', permissions: [ 'api:treatments:create' ] }
```

But `lib/api/treatments/index.js` gates the **whole router** on reading, before any route is
reached:

```js
api.use(ctx.authorization.isPermitted('api:treatments:read'));   // :26
…
api.post('/treatments/', ctx.authorization.isPermitted('api:treatments:create'), post_response);  // :146
```

so a caller holding only `api:treatments:create` is refused at `:26` and never reaches `:146`.
Measured, anonymous `POST /api/v1/treatments`, on **v15.0.8** and `dev` `59430336`:

| `AUTH_DEFAULT_ROLES` | anonymous write |
|---|---|
| `readable careportal` — what `TREATMENTS_AUTH=off` produces | **200, stored** |
| `careportal` | **401** |
| `denied careportal` | **401** |
| `denied` | 401 |

**It fails closed, which is why this is `low` and not a security row.** Nothing is exposed. The
defect is that a documented setting is inert and silent: no boot error, no log line, no admin
notice. The operator intent it most naturally expresses — *close reads, but let a family member
enter carbs from the careportal without issuing a token* — is unreachable through the
configuration surface, and the operator has no way to discover that except by testing a write.

**It is the other half of BF-77.** The single combination in which `careportal` does anything is
`readable careportal`, and that is precisely the combination whose "readable by world" notice
BF-77 suppresses. An operator who wants anonymous careportal entry is therefore steered, by the
only route that works, into the configuration that stops warning them.

Three ways out, and the choice is a contract decision rather than a bug fix: give the role the
read permission its routes require; move the router-wide read gate below the create route; or
document that `careportal` only functions alongside `readable` and say so at boot when it does
not. Failing silently is the one option to rule out.

*Found while building the configuration control for the five 2026-09 security advisories; see
[the configuration matrix](../../60-research/remedial/advisory-auth-configuration-matrix-2026-09-21.md).*


### BF-79 · `loadRetro` serves the retained devicestatus window to any socket

> **DISCLOSURE FIRST. Read this paragraph before quoting the rest anywhere public.** This is a
> **live unauthenticated disclosure of medical-device telemetry on the shipping release 15.0.8**,
> with no released patched version (the fix is in `dev`, PR #8744), and **this repository is
> public**. The mechanism is below because
> an operator cannot act on a defect they cannot recognise and the fix is a handful of lines they
> can read. The **probes, the seeding script and the harness are held outside version control** and
> are not reproduced here or in the evidence document. All lab data was synthetic and canaried.

**The mechanism.** `lib/server/websocket.js:315`, identical on `v15.0.7`, `v15.0.8` and `dev`,
registers `loadRetro` at connection time and answers it immediately with
`socket.compress(true).emit('retroUpdate', { devicestatus: lastData.devicestatus })`. It reads no
authorization state of any kind. Every other handler in that closure — `dbAdd`, `dbUpdate`,
`dbUpdateUnset`, `dbRemove` — goes through `checkConditions`, which refuses on `!socketAuthorization`
at `:269`. `loadRetro` is the one *read* handler in the file and the one that skips it.

The decision it needed already exists. `socket.on('authorize')` (`:775`) calls `verifyAuthorization`
(`:119`), which resolves the socket's credentials through `ctx.authorization.resolve` and computes
`read = checkMultiple('api:*:read', shiros)`, then joins readers to `DataReceivers`. **Same shape as
BF-75**: the decision is computed correctly and the delivery path never asks for it.

**The attacker does not fight the authorization; they skip it.** Measured: `authorize` with a wrong
secret ends in `socket.disconnect()` and no data. So `authorize` is not a gate to pass — it is one
to walk around, and anyone auditing this namespace by attacking `authorize` will find it sound.
The cleanest single demonstration that this is CWE-862 is the third row below: a socket that sends
`authorize` **with no credentials** on a `denied` instance is told `{"read":false,…}` **by the
server** and is then handed the whole payload.

**Measured, three refs, both arms.** Seed: 1 730 synthetic `devicestatus` records over 72 h from two
devices (one legacy `openaps`-shaped, one modern `loop`-shaped), all canaried. The socket is
unauthenticated and **never sends `authorize`**:

| ref | `AUTH_DEFAULT_ROLES` | anon v1 reads | `retroUpdate`? | records |
|---|---|---|---|---|
| `v15.0.7` | `readable` (shipped default) | 200 | **yes** | 576 |
| `v15.0.7` | `denied` | **401** | **yes** | 576 |
| `v15.0.8` (= `origin/master`) | `readable` | 200 | **yes** | 576 |
| `v15.0.8` | `denied` | **401** | **yes** | 576 |
| `dev` `59430336` | `readable` | 200 | **yes** | 576 |
| `dev` `59430336` | `denied` | **401** | **yes** | 576 |
| `dev` + fix | `readable` | 200 | **yes** | 576 |
| `dev` + fix | `denied` | **401** | **no** | 0 |

The isolating control — the same unauthenticated socket that never emits `loadRetro` — saw only the
event `clients` in all eight rows. The disclosure is the handler's, not the connection's.

**Liveness control, because the fix's evidence is a negative.** A dead server also emits no
`retroUpdate`, and lab instances were observed being reaped by the harness. Every negative arm was
therefore re-run with the server relaunched under `setsid nohup` and four liveness assertions in
the same run: an HTTP response before and after (401 on a `denied` arm, never `000`), `connect`
succeeding, the `clients` event arriving on both the probe socket and a no-`loadRetro` control
socket, and — decisively — **the same process on the same port serving 570 canaried records to an
authorized reader seconds later**. It was alive, it held the data, and it refused the anonymous
socket. The positive rows need no such treatment, and the ablation runs in-process under mocha
with no external server to die.

**No shipped setting stops it**, measured rather than inferred, and the source agrees: every `env.*`
reference in `lib/server/websocket.js` is a collection name, `env.version`, `env.enclave` or
`env.settings.enable` for the `status` payload. Nothing reaches a handler registration.
`AUTH_DEFAULT_ROLES=denied` no; `status-only` no; `AUTHENTICATION_PROMPT_ON_LOAD=true` no — that
setting is read in `lib/api3/alarmSocket.js:113` and `lib/client/index.js:1166` and **nowhere in
this file**; `TREATMENTS_AUTH=off` no. The only knob that touches the path is `DEVICESTATUS_DAYS=2`,
which takes the leak from **576 records / 23.9 h** to **1 150 / 47.8 h**.

**The real bound, since the advisory only says `loadedMills` "does not constrain".** It does not —
every probe sent a non-zero `loadedMills` and got the whole window — but there **is** a bound and it
is worth a number. `lastData` is `ctx.ddata.clone()`; `ddata.devicestatus` comes from `ctx.cache`,
whose devicestatus **retention period is `ONE_DAY`** (`lib/server/cache.js:26-28`), `TWO_DAYS` under
`DEVICESTATUS_DAYS=2`. So: **the rolling 24-hour window, unbounded in record count** — not the full
history. Against a 72 h / 1 730 record seed it returned 576 records spanning 23.92 h.

That bound is the severity fact, because the **authenticated** initial load is *smaller*.
`authorize` → `dataWithRecentStatuses()` → `recentDeviceStatus()` (`lib/data/ddata.js:148`) trims to
the **10 most recent per device-and-type pair**. Same instance, same seed: an authorized reader's
`dataUpdate` carried **20** records; `loadRetro` to a socket that never authorized carried **576**.
**The unauthenticated path returns 28.8× more devicestatus than the authenticated one.**

**What this is *not*, on the shipped default.** Compared field by field against what the same
anonymous caller gets from `devicestatus.json?count=2000` on a `readable` instance: REST returned
**1 730** records to the socket's **574**; **0** socket record ids were absent from the REST answer;
**0** JSON field paths appeared only on the socket (one, `uploaderBattery`, appears only in REST,
because the runtime rewrites it away). The socket payload is a **strict subset** of the instance's
own documented public output. **On a default install the marginal disclosure is zero** — hence 0.0
there and 7.5 for the hardened case, and the register grades the entry on the hardened case, which
is the only place a boundary is drawn to cross.

**Beyond telemetry.** The payload carries identifiers as well as clinical data: `pump.pumpID`
(serial), `pump.manufacturer`, `pump.model`, `uploader.name` (the phone's name, frequently a
person's given name) and the `device` string (often a rig name or hostname). No credentials — the
collection has no such field — and no write primitive.

**No throttle.** One socket, 20 emits, 20 full responses, 12.4 MB in 12 s. A ~46-byte frame elicits
~618 KB, roughly 13 400×. Marginal only in the hardened arm; on `readable` the REST route already
offers the same caller a larger one.

**Affected range.** Grepping `lib/` at each tag: `loadRetro` is **absent from `0.8.1`, `0.8.2`,
`0.8.3` and `0.8.4`** and present from **`0.9.0`**, introduced by `18aa4295` (2016-10-09) and
`2cb597d3` (2016-10-10) and moved into `lib/server/` by `05157605` (2017-12-28). `0.9.0` is also the
first release carrying `DataReceivers` and `authDefaultRoles` (`a20f8e28`, `0f735d0a`), so the
handler and the authorization it fails to consult **shipped together**. The advisory's `>0.8.1`
declares three releases vulnerable to code they do not contain. **First affected: `0.9.0`.**

**The fix, and why it is not a second policy.** The requirement is asymmetric — `denied` must
refuse, `readable` must keep working, because most self-hosters run the documented public-read
default and closing this unconditionally would be a regression for them, not a fix.
`verifyAuthorization` called with an **empty message** already answers exactly "may an
unauthenticated socket read?": `ctx.authorization.resolve`'s `if (!authAttempted) → defaultShiros`
branch (`lib/authorization/index.js:161-170`) yields the `AUTH_DEFAULT_ROLES` shiros the REST
surface answers with. So the handler honours `socketAuthorization.read` when the socket authorized,
and otherwise resolves the same defaults `authorize` would have resolved for it, replying
`{result: 'Not permitted'}` — the string `checkConditions` already uses — when the answer is no.
**Nothing was reached for**; the machinery is in the same file, in the function `authorize` already calls.

`loadedMills` is deliberately **still ignored**. Honouring it is a behaviour change with client-side
consequences and does not belong in a security commit.

*Reproduced* 2026-09-21 on `v15.0.7`, `v15.0.8` and `dev` `59430336` against `mongod 7.0.43`, in
both `AUTH_DEFAULT_ROLES=readable` and `AUTH_DEFAULT_ROLES=denied`, with the REST control and the
no-`loadRetro` socket control in the same run. Fix and 4 regression cases on
`bf/ws-loadretro-auth` (`9765e8cd`), **merged 2026-09-21** via PR #8744 (merge `a9acd313`) at that
exact tip. The ablation turns the two negative cases red
printing `{retroUpdate: true, canary: true, records: 1}` — the symptom itself, canaried devicestatus
arriving at a socket the server had resolved as unable to read — while the two positive cases stay
green. Suite 2 311 → 2 315 passing, 3 pending, 0 failing.

Evidence: [GHSA-gjhc `loadRetro` report](../../60-research/remedial/ghsa-gjhc-loadretro-2026-09-21.md).

### BF-80 · the fix for BF-75 inherits the failed-login delay, and a household is one IP

**Merged 2026-09-26** via PR #8779 (merge `750801a9`, head `1b243f14`); not released, goes into 15.0.9.

This is not a defect in `bf/alarm-socket-scope`. It is a property of scoping alarm delivery to
an entitlement at all, and it is filed so that the cost of the BF-75 fix is recorded next to the
fix rather than discovered by an operator.

`authorization.resolve()` begins:

```js
const requestDelay = shouldDelayRequest(data.ip);
if (requestDelay) { await sleep(requestDelay); }
```

and `lib/authorization/delaylist.js` accumulates:

```js
if (now >= entry) { entry = now; }
ipDelayList[ipString] = entry + DELAY_ON_FAIL;     // DELAY_ON_FAIL = authFailDelay ?? 5000
```

so *n* failures close together push the deadline out by roughly 5 *n* seconds, and
`requestSucceeded` clears it. Before BF-75's fix, `/alarm` delivery consulted nothing, so no
delay could touch it. After the fix, delivery depends on a resolved entitlement, and the
resolution waits.

**Measured on the fixed build (`bf/alarm-socket-scope`, `AUTH_DEFAULT_ROLES=readable`, mongod
7.0), with the alarm always fired two seconds after the socket connected:**

| failed authentications from that IP first | first alarm event reached the socket at |
|---:|---|
| **0** (clean control) | **2.0 s** — i.e. immediately, as emitted |
| 1 | 4.9 s |
| 3 | 10.0 s |
| 6 | 15.0 s |

The clean control is what makes this a mechanism rather than a coincidence: the window is
absent at zero and grows with the count. It is deliberately reported as a *shape* — absent,
then growing — rather than as a threshold, because a fixed number measured on a loopback lab
would not survive the request path.

**Re-measured 2026-09-25 on `dev` `e3adc91d`** (which carries the BF-75 fix and #8754; mongod
7.0.43, Node 22.23.2, 75 runs), timing **alarm receipt** rather than admission. The figures in the
table above are admission times, not the time the alarm arrived.

- **Who is held back.** A device with valid web credentials (a JWT or the API secret), or an
  anonymous viewer on a readable site, that connects or reconnects to `/alarm` while its resolved
  address is in the failed-login delay. It is admitted only after that delay: about 5·(N−1) s
  after N overlapping failures, about 5 s for serial retries.
- **What it costs.** The socket misses the alarm as first emitted and receives it at the next
  re-emission (the heartbeat or the next reading): **45-56 s late for N = 1 to 10**, and **81.7 s**
  under `AUTH_DEFAULT_ROLES=denied` with N = 10.
- **Why valid credentials do not help.** The wait comes before the credential check
  (`lib/authorization/index.js:152-158`, deliberately), so a successful authentication does not
  shorten it.
- **Not affected.** Sockets from a different resolved address; sockets already in the room;
  `subscribe({accessToken})`, the path AndroidAPS uses (read, not run).
- **What counts as a failure.** A bad `Authorization: Bearer` token, a bad `api-secret` header, or
  bad socket credentials. A bad `?token=` query token does not count.
- **What anyone sees.** Each failure raises an admin-only "Failed authentication" notification
  naming the address. Nothing says that alarms are being held back.
- **Control.** On `v15.0.8` every scenario delivered the alarm in 0-2 ms, because the broadcast
  there checks nothing (BF-75).

**Why it matters more than the seconds suggest.** The delay list is keyed on the remote address.
A household behind one NAT address is one key. The realistic trigger is not an attacker but an
uploader or follower app configured with a stale API secret, retrying quietly: it poisons the
address, and the *browser* someone is watching for a hypo alarm is admitted late on every
reconnect. Nothing tells either party this is happening.

**Three ways out, and choosing is the point of this entry:**

1. **Do not apply the delay to a permission resolution that attempted no credential.** The
   anonymous path already takes the `!authAttempted` branch and records no failure; arguably it
   should not *serve* one either. Narrowest change, and it fixes the NAT case entirely, because
   the viewer being punished is the one who supplied nothing.
2. **Keep the delay but admit optimistically and re-evaluate**, so a socket is never silently
   outside the room while a decision is pending.
3. **Accept it and document it**, on the grounds that tens of seconds is small against a CGM's
   five-minute cadence. Defensible for `notification`, weaker for `urgent_alarm`.

Option 1 looks right and is deliberately not taken here, because it changes a brute-force
control and that belongs in its own change with its own review. PR #8754 (in `dev` since
2026-09-25, merge `4f705217`) keeps the wait before the credential check; the 2026-09-25
measurement above shows that devices with valid credentials are held back too, so option 1 alone
would not cover every affected viewer.

**Decision 2026-09-26 (maintainer): option 1.** A viewer that presents no credential is not held by
the failed-login delay. (The 2026-09-26 decision round numbered this option 2; the numbers here are
this section's.) The maintainer's reasoning: an anonymous viewer on a site that is readable should
be fine, and leaving it as it is would also have been acceptable, because a device that keeps
failing its logins is likely to be noticed and fixed. Options 2 and 3 were not chosen.

- A viewer that presents a credential (a JWT, the API secret, or socket credentials) keeps the
  delay, unchanged. A signed-in page or a device with valid credentials, behind an address in the
  delay, still receives an alarm late: 45-56 s in the 2026-09-25 measurement above.
- It narrows a brute-force control, so it goes in its own PR with its own review.

**Fixed 2026-09-26** on local branch `bf/alarm-anonymous-no-delay` `8e295769` + `cd2dfb1f` (worktree
`externals/work/crm-r2-fix-80`; two commits on `dev` `e3adc91d`, not pushed; Node 22.23.2, MongoDB
7.0.43):

- A `/alarm` subscribe that carries no credential (the secret, `jwtToken`, `token` and
  `accessToken` all absent, null or empty) is answered with the site's `AUTH_DEFAULT_ROLES`
  without the failed-login delay, through a new `authorization.resolveAnonymous`. `resolve()` and
  every HTTP path are unchanged, and #8754's test that an anonymous request waits still passes.
- **Measured on a booted server** with the default delay, after 3 failed logins from the viewer's
  address: an anonymous viewer on a readable site went from an ack at 9999 ms and no alarm within
  20 s (`e3adc91d`) to an ack at 1 ms and the alarm at 13 ms. An anonymous viewer on a denied site
  is answered in 1 ms with `read: false` and still receives no alarm, so BF-75's fix holds.
- Every subscribe that carries a credential, valid or not, is unchanged: ack after about 10 s,
  alarm at the next repeat (37.7 s on a readable site, 49.5 s on a denied one).
- Suite 3180/0/3; 10 new tests (`tests/api3.alarm-socket.anonymous-delay.test.js`), 4 of which
  fail on `e3adc91d`.
- **`cd2dfb1f`, the connect-time admission (maintainer, 2026-09-26).** The admission a socket gets
  when it connects to `/alarm` is also answered through `resolveAnonymous`, without the delay. On a
  readable site every `/alarm` socket, signed in, wrong credential or never subscribing, is in the
  delivery room at once and gets the alarm immediately (booted server: 10-14 ms after the
  upload), as on 15.0.8 and on any address outside the delay. A credential in a later subscribe is
  still checked only after the full delay (ack about 10 s), and a wrong one gains no permission and
  no ack right. On a denied site nothing changes: anonymous has no read, so an anonymous or
  never-subscribing socket receives nothing (none in 120 s), and a signed-in one receives the
  alarm after its subscribe resolves, at the next repeat. The test file has 18 cases (4 fail on
  `8e295769`); suite 3188/0/3 (twice, fresh database); BF-75/BF-76's tests pass.
- **Still waiting after the fix:** on a denied site, a signed-in viewer on an address in the
  delay; main-namespace chart data for a viewer on such an address (not alarms). Kept as before: a
  socket whose subscribe once succeeded keeps its room membership if a later subscribe fails,
  until it reconnects.

*Found while reviewing the BF-75 fix; see
[the alarm socket report](../../60-research/remedial/ghsa-8849-alarm-socket-2026-09-21.md) and
[the advisory response pack](./advisory-response-2026-09/README.md).*


### BF-85 · a CareLink no-reading marker holds off the high/low alarms

The CareLink source maps every element of the vendor's `sgs` array to a glucose entry, including
elements whose `sg` is `0`, which CareLink uses where there is no reading. The entry is stored with
`sgv: 0`. `lib/plugins/simplealarms.js` evaluates the high and low thresholds only when the newest
entry's `mgdl` is above 39, so while the zero is newest, no high/low alarm is evaluated.

**Read-derived.** Both halves were read on the refs named in the table; the end-to-end behaviour
has not been run, and how often CareLink emits a zero in the newest position is unknown. The
stale-data alarm's behaviour while the zero is newest is also unmeasured.

**Where the fix is.** Connector commit `8406edf` filters `sg === 0` and non-`SG` kinds before
mapping (connector PR #64, 2026-09-22). It is released in nightscout-connect `0.1.0` (npm,
2026-09-24), which Nightscout `dev` pins exactly (PR #8762, merge `153e5658`); it has been in
Nightscout `dev` through the connector prerelease pins since PR #8752 (2026-09-23). It reaches
Nightscout operators with 15.0.9. The fix is read-derived too: it has not been run against CareLink.


### BF-86 · an mmol/L low threshold on a mg/dL site is kept as-is, so the low alarm never fires

`verifyThresholds` corrects a threshold only when it is out of order *upward* (BF-67). A `BG_LOW`
of `3.9` on a mg/dL deployment is in order — it is below every other threshold — so it is stored
as 3.9 mg/dL with no warning. A glucose reading below 3.9 mg/dL does not occur, so the low alarm
cannot fire. The high-side equivalent is caught and rewritten (BF-67); the low side is not caught
at all.

**Reproduced** in-process by `tools/queue/gates/threshold-silent-rewrite.js` against the shipping
`lib/settings.js`, identical on `v15.0.8` and `origin/dev` `74fc6619`.

**Fix — none prescribed.** Rejecting or flagging a threshold outside the physiological range for
the configured units is the obvious shape, but it is a maintainer decision with a safety dimension
and should be designed together with BF-67.


### BF-89 · the connector's Nightscout source asks for a subject with no roles

`lib/sources/nightscout.js` posts `{name: 'nightscout-connect-reader', role: ['readable'], notes: …}`
to the source site's `/api/v2/authorization/subjects`. The shipping server stores the body as sent
(`lib/authorization/endpoints.js`, `createSubject(req.body)`), and it grants permissions from
`roles`, so the subject has none. `bf/auth`'s allow-list (BF-47) would drop `role` outright;
the result is the same. The connector then reads the subject back by name and uses its token.
That token grants only what anonymous access already does, so on a default `readable` source site
the source works anyway, and on a `denied` one it cannot read. Present since the source was first
written (`3b290e5`, 2023-04-05).

The allow-list stays: the maintainer decided on 2026-09-23 that it is intended (BF-47), so the fix
is on the connector side, `role` → `roles`, with a test.

**Reproduced and merged, 2026-09-23.** Connector commit `dea2bec` records an end-to-end run against
cgm-remote-monitor `74fc6619` with `AUTH_DEFAULT_ROLES=denied` and the connector's `forever`
sidecar copying into a second Nightscout: before the change the token carries no permissions and
every poll ends in HTTP 401 with no entries; after it the subject is stored with `roles:
['readable']` and the seeded entry arrives. With `AUTH_DEFAULT_ROLES=readable` nothing changes. It
merged into connector `dev` as PR #77 (`b4d8d29`), is released in nightscout-connect `0.1.0`
(2026-09-24), and is in Nightscout `dev` through the connector pin (PR #8759, 2026-09-23; exactly
`0.1.0` since PR #8762). A site where an earlier connector already created the subject keeps a
subject with no roles after upgrading, until that subject is given the readable role in the admin
tools or deleted.

### BF-90 · an alarm at a page with no reading throws in the client

`alarmSocket.on('alarm')` and `on('urgent_alarm')` decide whether to sound by `isAlarmForHigh()`
and `isAlarmForLow()`, both of which guard on `client.latestSGV`. With no reading loaded both are
false, so the handler takes the "disabled locally" branch, and that branch logs
`client.latestSGV.mgdl` without a guard. It throws a `TypeError`, and `chart.update(false)` is
skipped.

**Reproduced** in a real browser on `v15.0.8` and `origin/dev`, identically, first by the RT-D3 probe
run ([browser evidence](../../60-research/modernization/rt-d3-and-alarm-browser-evidence-2026-09-22.md)),
which had the server's `/alarm` delivery gate forced open.

**Reachable without forcing** ([evidence](../../60-research/remedial/bf90-alarm-no-reading-2026-09-23.md), 2026-09-23): any opt-in device alert (for example `PUMP_ENABLE_ALERTS`) at a site with no stored CGM
reading reaches it, on 15.0.8 and on `dev`; on 15.0.8 a page that may not read data also receives
alarms (BF-75). So it is not latent; graded **low — reachable**: the throw's own cost is the skipped
`chart.update(false)` and any listener on the same event registered after the page's own. **The
throw loses no alarm only because the page has already dropped the alarm, since with no reading it
presents no server alarm at all (BF-92).** That, not the throw, is the safety-relevant behaviour, and fixing the throw
does not change it.

**Merged 2026-09-23** via PR #8755 (merge `728351e3`; branch `bf3/alarm-no-reading` `92544d8f`,
one commit on `74fc6619`).
Two guards are needed in each handler, not one: the log argument, and `chart.update`, because a page
that has never received data has no chart and throws a second time once the first is guarded. The
alarm decision is unchanged. Suite 2390/0/3 on Node 20 and 22, exactly +4.

### BF-91 · connector `capture` mode cannot load its trace module for two sources

`lib/sources/nightscout.js:190` and `lib/sources/dexcomshare.js:243` both
`require('../../trace-axios')`. From `lib/sources/` that resolves to a repository-root file that
does not exist; the module is `lib/trace-axios.js`. Sources one directory deeper (`glooko/`,
`minimedcarelink/`) resolve the same string correctly. So `capture --source nightscout` (or
`dexcomshare`) crashes with `MODULE_NOT_FOUND`, on connector `v0.0.13` and `dev` `1946beb`.

**Reproduced** 2026-09-23 by running `capture --source nightscout`, and confirmed from the trees:
no `trace-axios` at either root. **Severity: low** — only the standalone `capture` command, used to
record test fixtures, loads it; the plugin path Nightscout embeds and `forever` mode never do.

**Fixed** on `fix/trace-axios-path` `894b132`, with a test that fails on any unresolvable relative
require; merged as connector PR #78 and released in nightscout-connect `0.1.0`.

### BF-92 · a page with no glucose reading never presents a server alarm, including device alarms

`lib/client/index.js` on `74fc6619` (the same on 15.0.8): `isAlarmForHigh()` (`:1196-1198`) and
`isAlarmForLow()` (`:1202-1204`) both begin with `client.latestSGV &&`, and the `alarm` and
`urgent_alarm` handlers compute `enabled` from them (`:1225`, `:1237`). With no reading loaded both
are false, so every server alarm takes the "disabled locally" branch. That includes alarms unrelated
to glucose — pump reservoir, loop, cannula and sensor age — which a site owner has switched on.

**Reproduced 2026-09-23** in a browser on 15.0.8 and `dev`, and on the BF-90 branch, with synthetic
data and no forcing: two ordinary pump-status uploads with `PUMP_ENABLE_ALERTS=true` made the server
emit one `alarm` and one `urgent_alarm`. With 12 in-range readings on the page, the title read
`URGENT: Pump Reservoir Low`, the page showed the urgent alarm and one audio element played. With no
reading, nothing was presented. ([evidence](../../60-research/remedial/bf90-alarm-no-reading-2026-09-23.md) §1, §4.)

**Severity: high.** A person who relies on an open Nightscout page for device alarms gets none
from a page showing `---`. It did not ride along on BF-90's crash fix. *No fix is prescribed.*
Operator guidance meanwhile: keep the alarms on the devices themselves switched on.

**Maintainer position 2026-09-23.** Non-glucose alarms (pump, loop, age) should present on a page
with no reading. The change ships in a later release, not 15.0.9, paired with BF-52; 15.0.9 carries
this as a known issue.

### BF-93 · food changes never reach an open page

`lib/data/calcdelta.js` builds the delta that is broadcast to open pages. Its `compressArrays` covers
`sgvs`, `treatments`, `mbgs`, `cals` and `devicestatus`, and `deleteSkippables` sends `profiles` as a
whole object. `food` is in neither list. A food or quick pick written through the API, or in the
food editor in another tab, therefore reaches a page only on a full load: connect or reconnect.

**Reproduced 2026-09-23** in a browser on 15.0.8, `dev` and `bf3/quickpick-rebuild` alike: a quick
pick added while the page was open did not arrive by broadcast, and did after a transport drop and
automatic reconnect ([evidence](../../60-research/remedial/bf69-quickpick-rebuild-2026-09-23.md) §4, §8.1). An edited
carb total on an existing quick pick takes the same path; it was not run separately.

**Severity: medium.** The stale list feeds the Bolus Wizard's carb entry, and with BF-69 fixed the
chooser shows exactly what the page holds, stale or not. *No fix is prescribed.*

### BF-94 · a kept profile instance can return a temp basal that has been replaced

`lib/profilefunctions.js:19` declares `prevBasalTreatment` at **module scope**, and
`tempBasalTreatment()` returns it whenever the time falls inside it (`:455-456`). Only
`profile.clear()` resets it; that runs when each instance is created (`:34`), and `updateTreatments()`
(`:292-311`) clears the cache but not this variable.

**Reproduced at module level 2026-09-23** on `dev` and 15.0.8, while building the BF-09 harness: with
a 1.2 U/h temp later cut by a zero temp, the same instance returned 1.2 after `updateTreatments` had
replaced its treatments (expected 0); a new instance created afterwards returned 0
([evidence](../../60-research/remedial/bf09-dedup-zero-measurement-2026-09-23.md) §3.2).

**Severity: unsettled.** The server builds a new instance on every tick and is not affected. The
browser keeps one `client.profilefunctions` and calls `updateTreatments` on each data update
(`lib/client/index.js:1366`), so a basal pill or chart lookup there could show a replaced temp.
**The browser was not measured.** Because the variable is module-scoped, any two instances in one
process also share it. *No fix is prescribed.*

### BF-95 · an uploader clock running ahead delays the stale-data alarm

Found while measuring BF-41. `lib/sandbox.js` `lastEntry` skips readings later than `sbx.time`,
which is why BF-41 does not reproduce. Once the wall clock passes a future-dated reading's
timestamp, that reading is no longer skipped and is used as if it were current.

| case | readings | reading used | server | push | browser |
|---|---|---:|---|---|---|
| F7 | uploader 60 min ahead, stopped 15 min ago | 0 | current | none | current |
| F8 | uploader 60 min ahead, stopped 76 min ago | −16 | warn | WARN | warn |

Measured with `tools/remedial/bf3/bf41-real-sandbox.js` on `origin/dev` `74fc6619` and `15.0.8`
`92d08342`, identical output. A correct clock warns at 15 minutes; this one first warns at 76.

**Why there is no obvious fix.** v1 entries record no server-receipt time
(`lib/server/entries.js:118-126` derives `sysTime` from the reading itself; read, not executed),
so the server cannot tell "sent late" from "dated ahead". An arrival-based check needs new data.
A notice for readings that arrive already ahead of the clock by more than a tolerance is one
option (write-up §5, option 3); the BF-41 decision of 2026-09-23 added no new warning, so this
needs its own design decision.

**Not measured:** whether any uploader produces F7/F8 in practice (BF-44 names one mechanism,
measured there), and a booted server or real browser.

**Operator text** (15.0.9 release notes, Known issues, from the BF-41 write-up §7): if the device
uploading your readings has its clock set ahead, the stale-data warning comes late.
([evidence](../../60-research/remedial/bf41-future-reading-2026-09-23.md) §2, §3, §7.)

**2026-10-25: the "no server-receipt time" premise no longer holds on `dev`.** Measured on `dev` `b29f1bf7` (Node
v22.23.4, MongoDB 8.0.34, booted server; session f4's `srvModified` lane): every live entries write path (v1 POST
single and array, websocket `dbAdd`/`dbUpdate`/unset, API v3 POST/PUT/PATCH/DELETE, connector output) stores
`srvModified` as a number from the server clock at receipt; a reading dated 60 minutes ahead does not move it; a
client-sent value is replaced, or refused with 400 on v3 PUT/PATCH. Treatments and devicestatus behave the same.
`srvModified` is the last write, `srvCreated` the first receipt. On `v15.0.9` this is read-derived. Caveat: one
stored future `srvModified` pins the clock ahead (BF-181), so an arrival check built on it inherits that. The
paragraph "Why there is no obvious fix" above stands as written on 2026-09-23. BF-95 stays needs-decision; the
maintainer chose to verify `srvModified` first (2026-10-25).

### BF-96 · the headless test fixture's bundle cache key is an un-normalised path

`tests/fixtures/headless.js` hands `tests/fixtures/benv-shim.js` a path of the form
`tests/fixtures/../../node_modules/...`. Node stores the loaded bundle in `require.cache` under the
resolved path, so the shim's `delete require.cache[filename]` deletes nothing. A second headless
suite in the same mocha process then receives the first suite's cached bundle, and `$` is
undefined in it. `careportal` was the only headless suite in the tree, so nothing had shown this.

**Reproduced 2026-09-23** while writing BF-90's `tests/client.alarm-no-reading.test.js` on
`origin/dev` `74fc6619`. That test clears the resolved key itself, with a comment
([evidence](../../60-research/remedial/bf90-alarm-no-reading-2026-09-23.md) §3). **Severity: low**,
test-only. The candidate fix is resolving the path in the shim (`path.resolve`); **UNVERIFIED**,
not run as a change of its own.

### BF-158 · the count=0 tests assume an empty database

`tests/api.count-parameter.test.js`, `describe('a read with count=0')`, seeds 3 records each into
treatments, devicestatus, profile and activity in its `before` and asserts `lengthOf(3)` on the
reads. It deletes those four collections in `after`, never in `before`, so whatever an earlier run
left in the database is read back too and 6 tests fail.

**Seen 2026-10-03** by session -d4's agent while running the full suite for BF-127 on a reused
MongoDB 7.0.43 container; on an empty database the block passes. **Severity: low**, test-only.
The fix is to clear the four collections in `before` as well as `after`. The maintainer asked
(2026-10-02) for it to be fixed so the test is not flaky; whether it goes into 15.0.9 is not decided.

**Merged 2026-10-25** through #8838 (`fb0e1217`; merge `2bc298b9`). Besides the clear in `before`,
`tests/websocket.shape-handling.test.js` removes what it wrote, and the clear emits a devicestatus
`remove` without `changes`, which flushes the runtime cache: boot fills the cache from whatever
devicestatus held and `deleteMany` does not evict it, so "devicestatus, served from the cache" failed
when devicestatus documents existed at boot (found by peer session -b7). Measured in the PR: the two
files twice on one database, `dev` 71 then 63 passing / 8 failing, the branch 71 both times; with 10
devicestatus documents present at boot (MongoDB 8.0.29), 1 failing without the flush on both of two
runs and 53 passing with it.

### BF-97 · on the connector 0.1.0 line, a source with a profile stalls every poll

The Nightscout source re-fetches every profile, with its source `_id`, on each poll. From the second
poll the sink's profile insert fails with a duplicate key. Through `v0.0.13`, `lib/outputs/internal.js`
caught the persist failure, logged `PERSISTED INTERNAL ERRORED`, returned `known` and resolved the
batch. `808ab1c` (2026-09-21) made `safePersist` log and rethrow `Nightscout internal write failed`,
so one duplicate profile now fails the whole poll and the backoff grows toward its 30-minute cap.

| arm | connector | poll median | newest reading behind, max / median |
|---|---|---:|---|
| K1 | `0.1.0-dev.2`, profiles synced | 25.3 min | 35 / 10 min |
| K3 | `0.1.0-dev.2`, profiles excluded | 5.0 min | 35 / 0 min (the outage only) |
| (g) | `v0.0.13` | — | never more than 5 min |

Measured 2026-09-23 over 4 h 23 min, synthetic data, with no records lost and no duplicates
([evidence](../../60-research/remedial/connector-0.1.0-dev.2-soak-2026-09-23.md)). Workaround on the
affected prereleases: `CONNECT_SOURCE_COLLECTIONS=entries,treatments,devicestatus`.

**Fixed in connector PR #79** (merge `977da8a`, 2026-09-23): `f6359b4` skips profiles the sink
already stores instead of failing the poll, `1d2ebc8` reads only the profiles a poll needs, and
`de3cee1` copies a changed source profile to the sink when the sink can replace it in place
(update-on-change works only against a sink that has PR #8758). Released in nightscout-connect
`0.1.0` (2026-09-24), pinned exactly by Nightscout `dev` (PR #8762). Lab-run: `9dbef9e`, whose
`lib/` is identical to `de3cee1`, ran 80 minutes on 2026-09-23 and 46 minutes against the 15.0.9
candidate sinks ([evidence](../../60-research/remedial/connector-profile-sync.md)).

### BF-98 · the BF-89 fix does not repair an existing reader subject

The connector finds its `nightscout-connect-reader` subject on the source by name and reuses it
without checking its roles, on `v0.0.13` (what 15.0.8 installs, `lib/sources/nightscout.js:75-77`)
and on `0.1.0-dev.2` alike. Released connectors create it with `role` rather than `roles`, so a source with
`AUTH_DEFAULT_ROLES=denied` keeps answering 401 after the upgrade. Reproduced 2026-09-23 in the soak's
control (c). The maintainer chose a warning over a repair (2026-09-23): the connector says once, in
plain words, which subject is wrong and how to fix it (add `readable`, or delete it so it is
re-created), and never writes to the source site. The warning is connector `f924de2`, merged via
connector PR #79 and released in nightscout-connect `0.1.0`; the 0.1.0 and 15.0.9 release notes
carry the same steps.

### BF-99 · a profile posted with its own `_id` cannot be edited, deleted or found by it

`create()` stores a 24-hex `_id` as a string; `save()`, `remove()` and `find[_id]` convert to
ObjectId. So on 15.0.8 and `dev`, a PUT of that profile inserts a second document beside the stale
one, and DELETE removes only the new twin. Nightscout-to-Nightscout connector sinks hold these copies
for every profile they have synced. The fix, in review as PR #8758 (`bf/object-id-crud` head
`6d120fa2`, commit `09566345`), stores hex `_id`s as ObjectId,
as `treatments.js` already does, and makes PUT, DELETE and `find[_id]` match both forms, so existing
string copies are replaced on their next edit rather than duplicated. A POST that re-sends an id
already stored as a string keeps today's duplicate-key refusal instead of adding an ObjectId copy.
Non-hex `_id`s are already refused with 400 by the v1 routes and are unchanged.

### BF-100 · devicestatus, food and activity store a hex `_id` as a string

The same create-without-conversion pattern, reproduced on both trees: devicestatus and activity
`find[_id]` return nothing, food and activity PUT add an ObjectId duplicate, and DELETE by id keeps
the string document in all three. Fixed in PR #8758 (`bf/object-id-crud` `6d120fa2`, commit
`80993afc`) by the same rule as BF-99, through one shared helper, `lib/server/object-id-forms.js`. devicestatus gets no create guard, because it would add a read to
every connector batch.

### BF-101 · API v3 id filters miss string `_id`s

`filterForOne` and `identifyingFilter` match only ObjectId, so a v1-stored string `_id` is
unreachable by v3 id lookup and dedup. Reproduced through the v3 routes; fixed in PR #8758
(`bf/object-id-crud` `6d120fa2`, commits `597e2899` and `44ac9047`) by one `$eq` branch per form of
the id, which keeps the `_id` index in use.

### BF-102 · treatments and entries stored by 15.0.6 or earlier with a hex `_id` string

REQ-SYNC-072 (15.0.7) made new treatments and entries store a hex `_id` as ObjectId, but did not
make lookups match the ones already stored as strings. PR #8758 commit `5581c5e4` moves
both collections onto the shared helper and matches both forms; the UUID-to-`identifier` rule is
unchanged. The non-hex rule still differs by collection (UUID to `identifier` for treatments and
entries; kept or refused with 400 elsewhere) and is documented, not unified.

### BF-103 · a split treatment drag stores the old time

"Move carbs" and "Move insulin" build the new record from the page's in-memory treatment, which already
carries `mills` and `date` at the original time plus `mgdl` / `scaled`. The server stores them, and
`ddata` keeps a stored `mills` rather than deriving it from `created_at`, so IOB, COB and the chart all
use the pre-move time. Found by hand in the 15.0.9 manual-check lab; identical on 15.0.8. The plain
Move sends only `created_at`, so it neither causes nor repairs the damage. Fixed on the browser side in
PR #8760 (merged 2026-09-24, merge `ddd9b600`): a split no longer copies the page-added fields, and a move or a Reports-editor
save clears them on the stored record, which repairs records split earlier. A raw v1 PUT can still leave a
stale `mills`; the server-side options were measured and not built
([fix evidence](../../60-research/remedial/bf103-split-drag-time.md)).

### BF-104 · a failed alarm subscription writes its credential to the server log

When a client subscribes to the API v3 `/alarm` socket and the credential it presents fails
authorization, `lib/api3/alarmSocket.js` logs that credential: the `accessToken`, the `jwtToken`, or
the whole subscribe message. The log is readable by whoever runs or supports the site, and by anyone
it is shared with. Reproduced on `dev` and `v15.0.8` by the backport triage
([triage](../../60-research/remedial/modernization-backport-triage-2026-09-22.md)); fixed on the
modernization branch by `31c354d8` and brought to `dev` unchanged by PR #8751 (merged 2026-09-23,
merge `4011193e`). Operators who have
shared server logs from a site whose alarm clients failed to authorize should treat those credentials
as exposed; the 15.0.9 release notes should say so.

### BF-105 · two shared v1 read routes check only the entries permission

`prep_storage` in `lib/api/entries/index.js` lets two routes under the entries router read from
`entries`, `treatments` or `devicestatus` according to a path parameter. The router is gated on the
entries read permission alone, so a credential scoped to entries reads the other two collections
through those routes. It matters only where anonymous read is denied and collection-scoped tokens are
issued. Reproduced on `dev` and `v15.0.8` by the backport triage
([triage](../../60-research/remedial/modernization-backport-triage-2026-09-22.md)); fixed on the
modernization branch by `d3ac8026` (a per-collection read check) and brought to `dev` unchanged by
PR #8751 (merged 2026-09-23, merge `4011193e`).

### BF-106 · the schema coercion drops activity's numeric `date` filter

**Merged 2026-09-26** via PR #8771 (merge `ab9c96e6`, head `20c197bb`); not released, goes into 15.0.9.

This is a cost of BF-03's fix (PR #8737), filed next to it so that it is not discovered by an
operator. On 15.0.8 a storage module that set no `walker` inherited `query.js`'s default,
`{ date: parseInt, sgv: parseInt }`. On `dev` the default is conditional:

```js
opts.walker = opts.collection ? { } : { date: parseInt, sgv: parseInt };
```

and every v1 storage now names its `collection`, so the schema is the only source of types. The
`activity` schema has no numeric fields, so a `date` or `sgv` bound on `/api/v1/activity` reaches
MongoDB as a string and matches no stored number. `devicestatus` loses the default for `sgv`
only; its schema types `date` and `mills`. `profile` set `walker: {}` on 15.0.8 already, and
`entries` and `treatments` are typed by their schemas, so none of the three changes.

**Reproduced 2026-09-23** in the consumer-replay lab (three builds side by side, mongod 7.0.43,
Node 22.23.2, seven seeded activity records with numeric `date`): `find[date][$gte]=<ms>` returns
7 on `v15.0.8` and 0 on `dev` `ddd9b600` and on the 15.0.9 candidate; the `find[created_at][$gte]`
control returns 7 on all three. The gate builds the query with each ref's own `query.js` and
`activity.js` and checks the bound's type, with `v15.0.8` as its control.

**Correction 2026-09-25: a delete is affected too.** The row first said no write or delete was
affected. That was wrong. On `dev` a bulk `DELETE /api/v1/devicestatus` with a `find[sgv]` bound
deletes nothing where 15.0.8 deleted the matching records, and a devicestatus `sgv` read filter has
regressed in the same way as activity's.

**Where it started.** The `SHIPPING_WALKERS` table in `tools/nsschema/emit/coercion_emit.py`
(the `devicestatus` and `activity` entries, about lines 161-168) records `"walker": {}` for both
collections. On 15.0.8 neither module set a walker, so both inherited the `{date, sgv}` default;
only `profile` set `walker: {}` (`lib/server/profile.js:97` on `v15.0.8`). That mis-transcription
is where BF-106 started. The emitter is not changed by the fix.

**Fixed 2026-09-25** on local branch `bf/activity-date-coercion` `20c197bb` (one commit on
`origin/dev` `e3adc91d`, not pushed; worktree `externals/work/crm-6a-fix-activity-date-coercion`).
In `lib/server/query.js`, when a collection is named and no walker is given, the default is
`legacyNumericDefaults(collection)`: `date` and `sgv` read as numbers through
`coercion.toNumber`, and only for a field the collection's schema does not type. A field the
schema types keeps the schema's type; other fields stay as they arrived. `lib/server/profile.js`
sets `walker: {}` again, as on 15.0.8. This restores the activity `date` and `sgv` filters and the
devicestatus `sgv` filter, including the bulk DELETE. The gate
`tools/queue/gates/bf106-activity-date-coercion.js` exits 1 on `e3adc91d` and 0 with
`--ref bf/activity-date-coercion`. 18 new tests (`tests/api.activity-date-coercion.test.js`, a
group in `tests/query.test.js`); full suite 3188/0/3 (Node 22.23.2, MongoDB 7.0.43).

No client in the survey filters activity by `date`, which bounds the impact; the survey reads
client source and cannot see filters built at runtime.

### BF-107 · a failed treatments query ends the process

Reported upstream as issue #8675; merged to `dev` via PR #8697 (merge `0ab266a3`) on 2026-09-06.
`serveTreatments` in `lib/api/treatments/index.js` receives `(req, res, err, results)` and never
checks `err`; on a failed query `results` is `null`, `results.forEach` throws, and the uncaught
`TypeError` exits Node. On `dev` the handler answers HTTP 500 with the JSON status body.

**Reproduced 2026-09-23** in the consumer-replay lab: a treatments read whose query the database
rejects ended the `v15.0.8` process on each of three runs; `dev` `ddd9b600` and the 15.0.9
candidate answered the same request 200. The request is not given here because the defect is live
on the shipping release; it is kept with the lab's private notes.

### BF-108 · a list of timestamps under the date field answers 500

`enforceDateFilter` (`lib/server/query.js`) rewrites each value under the date field to an ISO
string when it `isNaN`:

```js
let dateString = dateValue[key];
if (isNaN(dateString)) {
  dateString = dateString.replace(/…/, '$1+$2');
```

A `$in` list of two or more timestamps is an array, which `isNaN`, and an array has no `.replace`,
so the query builder throws and the request answers 500. A one-element list is coerced to a number
by `isNaN` and passes. xdripswift's bulk delete of readings (`NightscoutSyncManager.swift:794-806`
at `c268542e`) sends `find[type]=sgv&find[date][$in][]=<ms>…` in chunks of 50, so it has never
deleted anything; its range delete (`find[date][$gte]` with `find[date][$lte]`) works.

**Reproduced 2026-09-23** in the consumer-replay lab on `v15.0.8`, `dev` `ddd9b600` and the
candidate: GET and DELETE with 2, 5, 20, 21 and 50 values all answer 500, and the entries count is
unchanged; the one-value and range controls answer 200. The gate reproduces the same exception
from each ref's own `query.js`, with a one-value control.

**Fix shape, not measured:** apply the ISO rewrite only to string values, and map it over array
values.


### BF-109 · on #8758, API v3 writes by identifier hit the v1 half of a v1/v3 pair

Before #8758, API v3 could not see a v1 record whose `_id` was stored as a string (BF-101), so a v3
PUT by that id created a second record: `{_id: X}` from v1, with no `identifier`, and
`{_id: ObjectId, identifier: X}` from v3. Sites that ran such a PUT hold those pairs.

#8758's `filterForOne` matches `identifier: X` **or** `_id` in each form of X. The read path
(`find.js`, `findOneFilter`) sorts `{identifier: -1}` and returns the v3 copy. The write path in
`modify.js` passes the same filter to `replaceOne`, `updateOne` and `deleteOne` with no sort, and
MongoDB takes the first match in natural order, the older v1 record. `identifyingFilter` (the
create/update lookup) matches both too: its `identifier: {$exists: false}` branch does not exclude
the v1 record, which has no identifier.

**Reproduced 2026-09-24**, probe P-ID-10 in `tools/lab/object-id`, with a 24-hex and a non-hex X,
on `v15.0.8`, `dev` `ddd9b600` and `6d120fa2`:

| request | 15.0.8, dev | #8758 |
|---|---|---|
| GET | the v3 copy | the v3 copy |
| DELETE, then GET | v3 copy invalid; GET 410 | **v1 record invalid**; GET 200, v3 copy |
| PUT | v3 copy replaced; one record with `identifier: X` | **v1 record replaced**; two records with `identifier: X` |

Reverting only `lib/api3/storage/mongoCollection/utils.js` to `1f9a9d10` on `6d120fa2` restores
the `dev` cells above and also restores the 404s #8758 fixes (P-ID-2), so the fix and this defect
come from the same lines.

**Fix shape, not measured:** resolve the target once with the sorted `findOneFilter` and write by
that document's exact `_id`; or, when both halves match, prefer the one with `identifier`.

### BF-110 · on #8758, deleting a record by its hex id also deletes its twin

A PUT on 15.0.8 or earlier to a treatment whose `_id` is stored as a string upserted an ObjectId
copy and left the string record (BF-102). #8758 makes every lookup by that hex match both forms,
so `find[_id]` returns both, and a delete by the hex removes both: v1
`DELETE /api/v1/treatments/<hex>` (the careportal, oref0's `ns-dedupe-treatments.sh`) and the
websocket `dbRemove` (the web UI's Remove). An edit merges the pair: #8758's upsert by the ObjectId
deletes the string form.

The PR's plain-language copy tells users with such a pair that they "can now delete" the old copy.
On #8758 that deletes the edited copy with it.

**Reproduced 2026-09-24**, probe P-ID-7: `find[_id]` returns 1 record on `v15.0.8` and `dev`
`ddd9b600`, 2 on `6d120fa2`; after the v1 DELETE or `dbRemove`, 1 record is left on 15.0.8 and
dev and 0 on `6d120fa2`. The v3 permanent DELETE leaves 1 on all three.

**Decided 2026-09-24 (maintainer): (b), the behaviour is kept.** The options were (a) when both
forms are stored, delete only the string form and keep the ObjectId copy, or (b) keep the behaviour
and change the advice. #8758's body already says a delete removes "a copy left by an earlier edit",
so only its advice line changes, to: "If you see an old copy beside the one you edited, edit either
one: the two become one record with that edit. Deleting either one deletes both." How many sites
have twins is unmeasured (queue OID-PREVALENCE).

### BF-111 · `find[_id][$in]` misses string-stored records

`updateIdQuery` in `lib/server/query.js` converts each hex under `find[_id]` to an ObjectId,
including the leaves of an `$in` or `$nin` list. #8758's `matchEitherForm` replaces a plain
ObjectId equality with an `$in` of its forms, and leaves operator objects unchanged, so a list
still asks only for ObjectIds.

**Reproduced 2026-09-24**, probe P-ID-11: with one string-stored and one ObjectId-stored treatment,
`GET ...?find[_id][$in][]=<string>&find[_id][$in][]=<oid>` returns 1 and the DELETE of the same
list removes only the ObjectId record, on `v15.0.8`, `dev` `ddd9b600` and `6d120fa2`.

**Fix shape, not measured:** expand each hex leaf of `$in` to its forms, and each leaf of `$nin`
likewise, in `matchEitherForm`.

### BF-112 · an auth subject created with a hex `_id` cannot be deleted by it

`lib/authorization/storage.js` `create` inserts the posted subject as given, so a 24-hex `_id` is
stored as a string; `remove` deletes `{_id: new ObjectID(_id)}` only. `save` converts through
`normalizeRequiredObjectId`. Only an admin can create or delete subjects. The access token is a
digest of `_id.toString()`, which is the same for either form.

**Reproduced 2026-09-24**, probe P-ID-12: POST `/api/v2/authorization/subjects` with a hex `_id`
answers 200 and stores a string; DELETE `/api/v2/authorization/subjects/<hex>` answers 200 and the
subject is still stored, on `v15.0.8`, `dev` `ddd9b600` and `6d120fa2`.

**Fix shape, not measured:** `toStoredId` on create and `idForms` on remove, as #8758 does for
profile.

### BF-113 · on #8758, `idForms` accepts a 12-character string

`idForms(id)` builds `new ObjectID(id)` for anything that is not already an ObjectId. The header
says anything but an ObjectId or a 24-hex string throws. Driver 5.9 also accepts a 12-byte string:
`idForms('abcdefghijkl')` returns `[ObjectId('6162…6c'), '6162…6c', 'abcdefghijkl']` on
`6d120fa2` (run). `staleStringForms` guards with `isHexId`; `profile.save` and the `remove` of
food, activity and profile call `idForms`/`stringIdForms` on a non-hex id without that guard, so a
12-character id would delete by the derived hex as well (read, not run). The v1 routes refuse
non-hex ids with 400, so only callers inside the server reach it.

**Fix shape, not measured:** guard with `isHexId` before `idForms` at those call sites, or make
`idForms` throw on anything else, as its comment says.

### BF-114 · an AAPS open-ended loop disable keeps alerts off after the loop is back on

AndroidAPS uploads a change of running mode as an "OpenAPS Offline" treatment with a `mode`. A
disable with no end time is uploaded with an open-ended duration: 2147483647 minutes in the shape
PR #8568's tests use, and 10 years with `originalDuration` 0 in AAPS dev
(`plugins/sync/.../nsclientV3/extensions/RunningModeExtension.kt`, commit `ac61c43960`, read).
Turning the loop back on uploads a second record, `CLOSED_LOOP` (or `OPEN_LOOP`,
`CLOSED_LOOP_LGS`) with duration 0; the first record is not shortened.

`openaps.findOfflineMarker` (`lib/plugins/openaps.js`) reads each "OpenAPS Offline" record as
`[mills, mills + duration]` and returns the newest that contains the current time. The re-enable
record has no span, so the disable is returned. While it is, `statusLevel` does not compute the
"not looping" warning or urgent level, and `pump.js` does not raise pump alert levels. Nothing on
the page says alerts are off; the loop pill shows offline.

**Reproduced 2026-09-25** with [`tools/lab/aaps-offline/probe.js`](../../../tools/lab/aaps-offline/probe.js),
which runs the shipping `processTreatments` and `findOfflineMarker` on synthetic records: 5 hours
after a re-enable, the marker is on for both shapes on `v15.0.8` `92d08342` and `dev` `4f705217`.
Controls on every tree: a finite 60-minute disable 6 hours ago is off; an open-ended disable with no
re-enable is on. On PR #8568 `de8efff0` the released shape is cleared and the AAPS-dev shape is
not. Not run: a booted server, the alarm notification itself, or AAPS.

**Fix shape (PR #8568, measured above):** end an open-ended `DISABLED_LOOP` at the next running-mode
record from the same pump or uploader. It also needs the AAPS-dev shape (for example `mode`
`DISABLED_LOOP` with `originalDuration` 0 and a duration over some bound) and a test on the alert
level. The day-to-day report (`lib/report_plugins/daytoday.js`) draws the bar from the raw records
and would still show it open-ended.

### BF-115 · an entry or treatment with an unusable `_id` is stored with it, and one such value stops the server

entries and treatments are written with `updateOne`/`replaceOne` with `upsert: true`. An upsert that
inserts keeps the `_id` in the update or replacement, unlike `insertOne`/`insertMany`, where the
driver assigns one when the field is empty. `normalizeEntryId` and `normalizeTreatmentId` convert a
24-hex string and drop a non-hex string, and leave any other value in place. The upsert filter then
falls back to `sysTime` + `type` (entries) or `created_at` + `eventType` (treatments), and the
insert writes the value as the record's `_id`. For one value the request also answers 500, but the
record is already written. `ddata.processRawDataForRuntime` (`lib/data/ddata.js`, reached from
`dataloader.js`) converts every loaded `_id` with `toString`, so the next load throws and the
process ends; a restart loads the same record and ends again. `dataloader.js`, `calcdelta.js` and
API v3 `normalizeDoc` make the same assumption.

**Measured 2026-09-25** on `v15.0.8` `92d08342` and #8758 `ab7b22d6` (MongoDB 7.0.43, Node
22.23.2): a sweep of 21 create paths × 5 unusable values. Three paths store the crashing value (v1
POST `/entries`, POST `/treatments`, PUT `/treatments`); devicestatus, profile, food and activity
POST and PUT, websocket `dbAdd` and API v3 POST assign an ObjectId for it. v1 entries and
treatments also store three other unusable values with 200; websocket `dbAdd` stores two and API
v3 POST four, without a crash. Positive control: with the record removed, the server stays up.

**Fix (`17add44b`, local):** `object-id-forms.dropEmptyId` drops an `_id` that is empty or neither
a string nor an ObjectId (an ObjectId from another copy of `bson`, by `_bsontype`, is kept);
`normalizeEntryId` and `normalizeTreatmentId` call it. The four loaders accept a stored record
without an id, so a site that already holds one keeps running. Test: `tests/api.empty-id.test.js`.
Break-its: removing the call in either normalizer, or the `ddata` or `calcdelta` guard, fails a
named test. **Not fixed:** websocket `dbAdd` and API v3 POST, which store an unusable value without
a crash (queue BFQ-115 notes).

### BF-116 · on #8758, a devicestatus re-send fails the POST and loses the rest of the batch

#8758 stores a 24-hex devicestatus `_id` as the ObjectId it names and, once per batch, reads the
string forms of those ids so that a re-send of a string-stored record keeps the string and collides
(tests/api.devicestatus.resend-guard.test.js, "refused, as before"). A re-send of a record stored
with the ObjectId, which is every record #8758 creates, now collides too. `insertMany` is ordered,
so the POST answers 500 at the collision and nothing after it is stored. The same 500 and loss
already happen on 15.0.8 for a string-stored record; on 15.0.8 the far more common ObjectId-stored
record was stored again, as a string copy.

**Measured 2026-09-25** (corpus Q2b, reproduced by the review): `[re-sent, new]` → 500 with the new
status lost; `[new, re-sent]` → 500 with the new one stored; a re-send alone, in lower or upper
case → 500; on 15.0.8 each is 200 with a string duplicate. Swapping `lib/server/devicestatus.js`
back to `dev`'s gives 15.0.8's cells exactly. No AID uploader in the corpus sends a devicestatus
`_id`, and none sends `identifier` on devicestatus either (corrected 2026-10-17; this said Loop sends
`identifier`, but NightscoutKit `4ec9fd12` `Models/DeviceStatus.swift:60-61` writes it only if set and
Loop's NightscoutService `StoredDosingDecision.swift:149` does not set it). A Loop-shaped status posted twice plus a retry is stored three times on both builds.

**Fix (`c3a34bac`, local):** the read asks for every form of each id; a re-sent status is answered
with the `_id` it is stored under (the ObjectId copy when both exist) and not written; the same new
`_id` twice in a batch is stored once; the insert is unordered and accepts a duplicate-key error
only for a status sent with its own `_id` (a retry that raced its first POST), and fails on any
other error. #8758's resend-guard tests and CRUD matrix change from 500 to 200, marked `CHANGED
EXPECTATION`. Break-it: an ordered insert fails the race test.

### BF-117 · an API v3 DELETE of a record stored twice leaves one copy valid; on #8758 v3 takes the older copy

`utils.filterForOne(identifier)` matches the v3 document with that identifier and v1 records whose
`_id` is the identifier in any form, so it can match two copies of one record: the string `_id`
record and the ObjectId one an edit on 15.0.8 or earlier added beside it. `markAsDeleted` and
`deletePermanently` write one document (`writeFilter` → `updateOne`/`deleteOne`), so the other
copy stays valid and is returned by v1 time-window reads and v3 search. On #8758 v1 DELETE and
websocket `dbRemove` remove both copies (BF-110, decided). Which copy `findOne` and `writeFilter`
take is decided by a sort on `identifier` alone, which the two v1 copies tie on: on #8758 the string
copy in every trial, on 15.0.8 the ObjectId copy. On a real site the ObjectId copy is the one that
holds the edit, so on #8758 v3 GET shows, and PATCH and PUT write, the stale copy.

**Measured 2026-09-25:** corpus Q10/Q10b (both builds leave one copy valid; 15.0.8 the string one,
`ab7b22d6` the ObjectId one); review, 40 trials in each storage order on MongoDB 4.4 and 7: `ab7b22d6`
picks the string copy 40/40 for GET, PATCH, PUT and DELETE.

**Fix (`63dd716c`, local):** DELETE uses `updateEveryForm`/`deleteEveryForm` (`updateMany`/`deleteMany`
over `filterForOne`); `findOne`, `findOneFilter` and `writeFilter` sort `{identifier: -1, _id: -1}`,
which takes the ObjectId copy. Tests: `tests/api3.delete-every-form.test.js` (GET and PATCH in both
storage orders, soft and permanent DELETE, a control record); #8758's v1/v3 pair DELETE test and two
sort-pinning helper tests change, marked `CHANGED EXPECTATION`. Break-its: each of the four changes
reverted fails a named test; the read-sort test fails only with the ObjectId copy stored first,
which is why both orders run. **Not fixed:** v3 PUT/PATCH and websocket `dbUpdate` edit one or both
copies and leave two records, so #8758's advice "edit either one: the two become one record" holds
only for v1 PUT/POST (queue OID-V3-EDIT-MERGE, OID-WS-EDIT-MERGE).

### BF-130 · on #8758, a treatments batch can lose an item behind a 200

The batch path of `treatments.create` builds one `replaceOne` (upsert) per item and, for items
matched by `_id`, appends one `deleteMany` of the string forms of those ids at the end
(`withStaleStringsRemoved`). The stale delete assumes nothing else in the batch lands on a string
copy. An item without `_id` is matched by `created_at` + `eventType`, and can land on exactly that
string copy: it replaces it, and the trailing delete then removes it.

**Measured 2026-09-25** by the #8758 freeze review: seeded a treatment with string `_id` X; POST
`[{_id: X, edited}, {no _id, same created_at and eventType}]`: 15.0.8 stores both items;
`ab7b22d6` answers 200 and stores only the first.

**Fix (`6c3ccce6`, local):** each write matched by `_id` is followed directly by the delete of
that id's string forms, so a later item matched by time and type finds the one record and replaces
it, which is what a batch of two items with the same `created_at` and `eventType` does when no
string copy exists (the control test). The upserted ids are mapped back to their items past the
added deletes. Tests in `tests/api.object-id.treatments-entries.test.js`: the reproduction (red on
`cb7d4110`: the second item lost), the no-string-copy control, and each item answered with its
stored `_id`. Food and activity batches match only by `_id`, so a later item cannot land on
another item's string copy there.

### BF-131 · on #8758, a record deleted by `_id` stays in the in-memory cache

`entries`, `treatments` and `devicestatus` `remove(opts)` delete by `query_for(opts)` and then emit
`data-update` with `op: 'remove'` and `changes: opts.find._id`. `lib/server/cache.js` removes the
first cached record whose `_id == changes`, or, when `changes` is empty, drops what it holds and
reloads. On 15.0.8 `query.js` turns `find[_id]` into an ObjectId in place, and an ObjectId equals a
cached record's string `_id`. #8758's `matchEitherForm` then rewrites the same value in place into
`{$in: [ObjectId, hex, …]}` to match either stored form, so `changes` is that object, nothing in the
cache equals it, and the deleted record stays. The unfiltered v1 reads and the full data sent to a
newly opened page come from the cache; a filtered read goes to MongoDB and is correct. Websocket
`dbRemove` sends the id as asked, but #8758 makes it delete both copies of an id stored twice, and
the cache drops only the first match.

**Measured 2026-09-25** with the soak harness: run R8 (A/B, 48 h simulated) found 36 deleted records
sent to newly opened pages on the candidate and none on 15.0.8; the A/A control R7 found none.
`probe-deleted-entry.js` (30 readings, delete one by `_id`, read `entries.json?count=10` unfiltered
and filtered): exit 1 on `ab7b22d6`, 0 on `92d08342` and `4f705217`; with only `entries.remove`
changed to report the id as asked (`f76e6fd5`), exit 0.

**Fix (`e9dbb1fb`, local):** each `remove()` keeps the id as asked before `query_for` rewrites it,
and reports `object-id-forms.cacheRemoval(asked, deletedCount)`: the id when exactly one record was
removed and the id is a lower-case hex or another string, and nothing (so the cache reloads) when
more than one was removed, for an upper-case hex, or for an id that is not a string. Websocket
`dbRemove` uses the same rule. Tests: `tests/cache.remove-by-id.test.js` (helper rules; each
collection; an upper-case id; both copies of a twin) and one websocket twin case, all red on
`6c3ccce6` with the record still cached.

### BF-133 · the COB pill's "last carbs" can name an older carb entry — **merged 2026-09-26** (PR #8784, with BF-146)

`lib/plugins/cob.js` walks the treatments it is given and sets `lastCarbs` to each carb treatment
in turn, so `lastCarbs` is the last one in array order. The treatments array is usually sorted by
time, but not always after an edit. The soak (run R13 and dumps at ticks 45 to 63) saw `lastCarbs`
move from the newest carb entry (15 g) to an entry about 3 hours older (25 g) after that older entry
was edited, on 15.0.8, `dev`, #8758 `ab7b22d6` and `e9dbb1fb` alike; `ab7b22d6` switched one reload
earlier, which is the one A/B difference the soak flagged. This entry first said that the COB
total is computed from all carb entries and is unaffected; that does not hold (next paragraph).

**Cause (traced 2026-09-26/27 by RC run 019, `04a873ce`).** The array is out of time order
because a treatment written or edited through API v3 is held in memory without `mills` (BF-146):
the dataloader's sort compares `NaN` for it, and the result then depends on the order the records
came in. The trace found the last carb in array order not the newest in 828 of 914 reloads with a
carb entry on 15.0.8, every one of them with records lacking `mills`, and none without. The
earlier statement that the COB total is unaffected does not hold: the same disorder changes the
total (BF-146).

**Merged 2026-09-26** with BF-146 through PR #8784 (merge `ce30a94d`, head `d235bdf6`); the fix is
its first commit `db99bba4`. Not released; goes into 15.0.9. Its test "COB last carbs names the newest carbs after a v3 write and an edit of older
carbs" names the older entry on `699eb5fa` and on `v15.0.8` and the newest on `db99bba4` and
`ce30a94d`.
`cob.js` still takes the last carb entry in array order; picking the greatest `mills` there was
not added, because the array now follows time.

### BF-129 · a GET of an entry by an id that names no entry answers 500

**Merged 2026-09-26** via PR #8772 (merge `f1151832`, head `b18c4a1e`); not released, goes into 15.0.9.

`GET /api/v1/entries/:spec` treats a 24-hex `spec` as an id and calls `getEntry`. When nothing is
stored under it, the route sets `res.entries_err = "No such id: '<spec>'"` and continues, and the
formatter answers a set `entries_err` with HTTP 500. Every other v1 read that matches nothing
answers 200 with `[]`. #8758 (`a612a26f`) makes `isId` accept upper-case hex, as every other route
already did, so an upper-case id that 15.0.8 treated as a `spec` (200, `[]`) now reaches the 500.

**Measured 2026-09-25** by the #8758 freeze review on `v15.0.8` `92d08342` and `ab7b22d6`: 500 on
both for a lower-case unknown id; for an upper-case unknown id 200 `[]` on 15.0.8 and 500 on
`ab7b22d6`.

**Measured 2026-09-25** (Node 22.23.2, MongoDB 7.0.43):

| unknown 24-hex id | `v15.0.8` `92d08342` | `dev` `e3adc91d` | `bf/entries-unknown-id` `f79dc732` |
|---|---|---|---|
| lower-case | 500 | 500 | 200 `[]` |
| upper-case | 200 `[]` | 500 | 200 `[]` |

On 15.0.8 an entry stored under a lower-case hex *string* `_id` also answered 500 when fetched by
its id; #8758 fixed that. The consumer survey finds no corpus client that fetches an entry by id.

**Fixed 2026-09-25** on local branch `bf/entries-unknown-id` `f79dc732` (one commit on
`origin/dev` `e3adc91d`, not pushed; worktree `externals/work/crm-6a-fix-entries-unknown-id`).
Decided 200 `[]` over 404: when `getEntry` finds nothing the route answers 200 with `[]`, the
answer every other v1 read (including `find[_id]=<id>`) gives when nothing matches. A storage
error still takes `next(err)` and answers 500. The swagger description of the `spec` parameter
says so. 11 new tests (`tests/api.entries.unknown-id.test.js`); full suite 3181/0/3.

While measuring this, a second route to BF-73's kind of disclosure was found; it is recorded in
BF-73's addendum.

### BF-118 · mmol/L targets set without BG_HIGH are never converted, so low alarms cannot fire

`lib/settings.js` stores thresholds in mg/dL. On a site whose units are mmol it converts
them, but only under one test (`:290-296`, same on both refs):

```js
// Do not convert for old installs that have these set in mg/dl
if (settings.units.toLowerCase().includes('mmol') && thresholds.bgHigh < 50) {
  thresholds.bgHigh = Math.round(thresholds.bgHigh * constants.MMOL_TO_MGDL);
  thresholds.bgTargetTop = Math.round(thresholds.bgTargetTop * constants.MMOL_TO_MGDL);
  ...
```

Whether all four values are mmol/L is decided by `BG_HIGH` alone. The README describes each
of `BG_HIGH`, `BG_TARGET_TOP`, `BG_TARGET_BOTTOM` and `BG_LOW` as interpreting "units based on
DISPLAY_UNITS setting", and gives mg/dL defaults. An operator on an mmol site who sets only
the two target lines in mmol/L, which is the configuration in issue #7729, leaves `BG_HIGH` at
260. Nothing is converted. `verifyThresholds` then finds `bgLow` (55) above `bgTargetBottom`
(3.9) and rewrites it to `bgTargetBottom - 1 = 2.9`, logging two `console.warn` lines.

Because a threshold was set, `ALARM_TYPES` defaults to `simple` (`lib/settings.js:249-251`).
`simplealarms.compareBGToTresholds` compares the scaled reading with the scaled thresholds.
With a top target of 8.5 mg/dL, every real reading is "above target" and raises a WARN HIGH.
With `bgLow` at 2.9 mg/dL and `bgTargetBottom` at 3.9 mg/dL, no real reading is below either,
so neither the urgent-low nor the low branch can be reached.

**How this differs from BF-67.** BF-67 is the silent ±1 rewrite in `verifyThresholds`. Its
reachable case is an operator's unit mix-up on a mg/dL site (`BG_HIGH=14` stored as 181).
Here the rewrite of `BG_LOW` to 2.9 is a BF-67 rewrite, but it is a consequence and not the
cause. The site's units are set correctly, and the operator entered mmol/L as the README
describes. The values are wrong before `verifyThresholds` runs, because the conversion
skipped them. Any BF-67 fix (refuse, or correct and announce) would at most make this visible.
Refusing would reject a configuration the documentation supports. Correcting and announcing
would still leave the targets at 8.5 and 3.9 mg/dL. BF-67's own gate
(`tools/queue/gates/threshold-silent-rewrite.js`) does not cover this input. Its mmol control
sets all four values, including `BG_HIGH=14` (read).

**How this differs from BF-86.** BF-86 is an mmol/L value (`BG_LOW=3.9`) entered on a
**mg/dL** site. It is stored unconverted with no warning, because the site's units say mg/dL
and the one-sided guard does not catch a value below the band. That is operator error with no
feedback. Here the site is **mmol**, and Nightscout had the information to convert but keyed
the decision on the one threshold the operator did not set. The low-side outcome is the same
kind (a low alarm below any real reading). But this entry also produces a constant false
"Warning HIGH", which BF-86's input does not (BF-86 leaves the targets at their mg/dL
defaults). BF-86's suggested fix, flagging a threshold outside the physiological range for
the configured units, would catch 8.5 and 3.9 only if the range check ran on mg/dL values
before `verifyThresholds`. It would still not convert them.

So all three entries share one design decision (how Nightscout validates and interprets
threshold numbers), which is why the triage placed #7729 with BF-67 and BF-86. The trigger,
the operator's configuration and the fix differ, so this is filed as its own entry.

**Reproduced 2026-09-25** by `tools/lab/triage-2026-09/mmol-partial-thresholds.js`. Each arm
runs in a child process with a clean environment, using the tree's `lib/server/env.js` (the
boot path, including `DISPLAY_UNITS` → `units`). It then runs `lib/plugins/simplealarms.js`
through `lib/sandbox` `serverInit` and `lib/notifications` on one fresh reading at a time.

| arm | stored thresholds (mg/dL) high / top / bottom / low | warn lines | 45 mg/dL | 100 mg/dL | 300 mg/dL |
|---|---|---|---|---|---|
| `DISPLAY_UNITS=mmol BG_TARGET_TOP=8.5 BG_TARGET_BOTTOM=3.9` | 260 / 8.5 / 3.9 / 2.9 | 2 | **Warning HIGH** | **Warning HIGH** | Urgent HIGH |
| control: the same with `BG_HIGH=14 BG_LOW=3.0` | 252 / 153 / 70 / 54 | 0 | Urgent LOW | none | Urgent HIGH |
| control: `DISPLAY_UNITS=mg/dl BG_TARGET_TOP=153 BG_TARGET_BOTTOM=70` | 260 / 153 / 70 / 55 | 0 | Urgent LOW | none | Urgent HIGH |

The results are identical on `v15.0.8` `92d08342` and `dev` `4f705217`. The probe exits 1 on
both. The triage probe (`triage/wt-issues/p7729.js`, `eachSettingAsEnv` directly) gave the
same stored thresholds.

**Ablation.** A copy of `dev` where each threshold below 50 is converted on its own gives
260 / 153 / 70 / 55 for the partial set and "Urgent LOW" at 45, and the probe exits 0. This
shows that the probe can go green. It is not the recommended fix. A per-value "below 50"
test has its own edge cases (for example a mg/dL `BG_LOW` of 40 on an mmol site).

**Not run:** a booted server, the client's chart lines (read: they are drawn from the same
mg/dL thresholds, so near zero on an mmol chart), the `ar2` predictive alarms (not selected
when a threshold is set), and Pushover, IFTTT or other notification delivery.

**Fix shape (not measured):** decide the unit of each configured threshold from
`DISPLAY_UNITS` and the value, rather than from `BG_HIGH` alone. Or convert only the values
that were explicitly set when the site is mmol, keeping the "old installs set in mg/dL"
compatibility the comment refers to. Report on screen, not only in the log, when values are
rewritten or look like the wrong unit. This is the same maintainer decision with a safety
dimension as BF-67 and BF-86 and should be designed with them. Open PR #8522 addresses the
Bolus Wizard Preview and profile editor, not this (triage, read).

### BF-119 · `PUMP_WARN_ON_SUSPEND` never raises a warning

`PUMP_WARN_ON_SUSPEND=true` is meant to raise a WARN-level "Pump Suspended" notification while
the latest devicestatus reports the pump suspended. It never does.

**Mechanism.** In `lib/plugins/pump.js` (identical on `v15.0.8` `92d08342` and `dev` `4f705217`),
`checkNotifications` copies the preference onto the plugin object (`pump.warnOnSuspend =
prefs.warnOnSuspend`, `:85`) and calls `prepareData`, which calls `updateStatus(pump, result)`
(`:319`). There `pump` is a local variable, not the plugin, so the test at `:292` does not see
the setting and is false in normal operation. Inside the branch, `:293-294` assign `result.status.level` and `result.status.message`
before `result.status` has been created (it is first assigned at `:297`, which would also discard
the level). If the first mistake is repaired alone, `:293` throws `TypeError: Cannot set properties
of undefined (setting 'level')` for every suspended status. Both must be fixed together.

**The throwing path.** What a throw at `:293` does to the other pump notifications, and what
reaches it on 15.0.8, is held outside this public repository while it is live on the shipping
release (read-derived; the throw itself ran in-process). The fix below removes it.

**Reproduced 2026-09-25** with [`tools/lab/triage-2026-09/pump-suspend.js`](../../../tools/lab/triage-2026-09/pump-suspend.js),
which runs the tree's own `lib/plugins/pump.js`, `lib/sandbox.js` and `lib/notifications.js`
in-process (the `tests/pump.test.js` pattern), with one synthetic devicestatus and
`{ enableAlerts: true, warnOnSuspend: true }` as the plugin's extended settings. On `v15.0.8`
`92d08342` (its own lockfile's `node_modules`) and `dev` `4f705217`: the suspend arm raises **no
Pump notification** (exit 1).

**Controls** (both trees): reservoir 0.5 U, not suspended, raises level 2 "URGENT: Pump Reservoir
Low" (the harness sees Pump alarms); `warnOnSuspend` off with the pump suspended raises nothing.
**Break-it check:** on a scratch copy of `dev` `4f705217` with the fix sketch below applied, the
suspend arm raises level 1 "Pump Suspended", the probe exits 0 and `tests/pump.test.js` passes
(10 passing).

**Not run:** a booted server, the Pushover/IFTTT delivery of the notification, and any real
uploader. Which uploaders send `pump.status.suspended` was not surveyed.

**Fix shape (measured on a scratch copy only, not a branch):** pass `prefs` into `updateStatus`,
build `result.status` first, then set `level = levels.WARN` and `message = 'Pump Suspended'` when
the status is suspended and `prefs.warnOnSuspend` is on; drop the `pump.warnOnSuspend` assignment
in `checkNotifications`. Add a `tests/pump.test.js` case asserting the WARN notification, and one
asserting nothing with the setting off. It changes alarm behaviour only for sites that set
`PUMP_WARN_ON_SUSPEND=true`, which today get nothing.

### BF-120 · the clock view shows an old reading as current when its fetch fails

The clock page (`views/clockviews/clock.html`, bundle `lib/client/clock-client.js`) polls
`/api/v2/properties` every 20 seconds (`client.init`, `setInterval(client.query, 20 * 1000)`),
and it updates the time of day every second (`setInterval(updateClock, 1000)`). Everything
about the reading is drawn by `client.render()`: the value, the colour band, the age text
(`.ag`), the `stale` class, the "🤷" face, and the grey background with the dimmed arrow once
the reading is older than the face's stale threshold (13 minutes by default). `client.render()`
is called only from the success callback of that fetch. The error callback only calls
`console.error(err)`. So once fetches start failing, the face stays as it was at the last
success, for as long as they keep failing. Nothing on the face changes except the time of day.

The code is the same on both refs. `dev`'s only change to this file (#8699, the falling-low
face) moves `normalizeDirection` above the face choice and does not touch fetching or timers:
`git diff official/master official/dev -- lib/client/clock-client.js`.

**Which faces show what.** When a face asks for it (`y` in the first face parameter, or
`SHOW_CLOCK_LAST_TIME=true` for the built-in faces), the age text shows even when the reading
is fresh. Such a face keeps saying "Just now" or "N minutes ago" with N frozen. Without it
(the default, since `showClockLastTime` defaults to `false`), the age text appears only once
the reading is stale. So on the default faces a failing fetch removes the only warning there
is: the reading never turns grey and no age appears.

**Reproduced 2026-09-25** by `tools/lab/triage-2026-09/clock-stale-offline.js`. It runs the
shipping `clock-client.js` in the tree's own jsdom fixture (`tests/fixtures/benv-loader`) and
calls the real `client.init()`, with `setInterval` and `Date` driven by a manual clock and
`$.ajax` stubbed. The face is `cy13-sg40-ag6-tm10`. At t0 one fetch succeeds with a reading
taken at t0. The probe then advances 30 minutes, and the page's own timers fire (91 fetch calls counted).

| tree | arm | after 30 min: age text | `stale` class | background | exit |
|---|---|---|---|---|---|
| `v15.0.8` `92d08342` | fetches fail | "Just now" | no | `rgb(134, 207, 70)` (in range) | 1 |
| `v15.0.8` `92d08342` | control: fetches succeed, same reading | "30 minutes ago" | yes | grey | — |
| `dev` `4f705217` | fetches fail | "Just now" | no | in range | 1 |
| `dev` `4f705217` | control: fetches succeed, same reading | "30 minutes ago" | yes | grey | — |

In the same run the probe checks that the fetch timer fired and that the time-of-day text moved
(12:00 to 12:30), so a harness that never advanced time would exit 2, not 1.

**Ablation.** A copy of `dev` with the error callback changed to also call `client.render()`
turns the failing arm to "30 minutes ago", stale and grey, and the probe exits 0. This shows
that the probe can go green. It is not the recommended fix.

**Not run:** a real browser, a real network drop, or a booted server for this defect. The stub
calls jQuery's error callback directly, as a dropped connection does (read). A server that is
up but has no new readings is a different case: the fetch succeeds and the age does advance.
Also not run: #8186 (reading age out of sync), which may share this mechanism (triage: needs
information).

**Fix shape (not measured):** keep the age, stale state and face current without a successful
fetch. That means re-rendering from `latestProperties` on its own timer (for example alongside
`updateClock`) and on fetch error. Possibly the face should also show that the fetch is failing.
It is small, and `tests/clock-client.test.js` is the pattern for the test.

### BF-121 · two carb entries at the same time are stored as one

**Merged 2026-09-26** via PR #8780 (merge `ff93fa94`, head `f3eb68de`); not released, goes into 15.0.9.
Its no-identity rule did not treat a stored `""` as no identity: BF-141, fixed for 15.0.9.

**Mechanism.** `POST /api/v1/treatments` does not insert. It calls `replaceOne(filter, doc, {upsert: true})`,
with a filter from `upsertQueryFor` in `lib/server/treatments.js`: `identifier` if the record has
one, else `_id`, else `{created_at, eventType}`. The fallback is compared on the normalised ISO
string (`prepareData` converts `created_at`, or `eventTime` when sent, with `toISOString()`, keeping
milliseconds). A second carb entry with the same time and `eventType` therefore matches the first
and replaces the whole document. The survivor has the second entry's carbs and the first entry's
`_id`. The array form goes through `bulkWrite` with the same filter per item, and produces the same
result inside one request. Fields a client sends to tell its records apart (`syncIdentifier` from
Loop, `id` from Trio, `uuid` from xDrip+) are stored but not used for matching. The comment on
`normalizeTreatmentId` says `syncIdentifier` is "used for dedup in upsertQueryFor()". The code does
not do that.

Two more paths do the same:

- **API v3** (`lib/api3/generic/create/operation.js`) calls `resolveIdentifier`. When the client
  sends no `identifier`, the identifier is computed as a UUID v5 of `device + '_' + date + '_' +
  eventType` (`lib/api3/shared/operationTools.js:97`). Two entries with the same `device`, `date`
  and `eventType` get the same identifier, and the second POST becomes an update. The fallback
  dedup (`created_at` + `eventType`, only for records with no `identifier`, `setup.js:95`) also lets
  a v3 write replace a v1 record. That fallback was read, not run.
- **Websocket `dbAdd`** (`lib/server/websocket.js` `processSingleDbAdd`) looks up
  `NSCLIENT_ID`, or else exact `created_at` + `eventType`. On a match it returns the existing record
  and does not write the new one, so here it is the first entry that survives. It then applies the
  ±2 s "similar" match that BF-09 describes, which also drops a second entry with the same carbs
  and a different `eventType` 1 s later. That half is BF-09's, not a new finding.

A v1 write can also replace a record that API v3 created (arm `v3-then-v1`). The survivor has
lost the v3 record's `identifier`, `srvModified` and `srvCreated`, because `replaceOne` replaces the
whole document. An API v3 client that knows the record by its `identifier` cannot find it again,
and v3 history does not report the change (see the v1-history entry filed from issue #8244).

**Who sends two carb entries with the same time** (read; `externals/<client>` at the heads listed):

| client | path | time sent, precision | fields that tell entries apart | reachable? |
|---|---|---|---|---|
| Nightscout careportal and bolus wizard | v1 POST | `eventTime` from an `HH:mm` field when "other time" is ticked (`lib/client/careportal.js:327-329`, `lib/utils.js:84`, `lib/client/boluscalc.js:494-495`); otherwise the server's time in ms | none | **yes**: two back-dated entries of the same type at the same minute |
| Loop (`LoopWorkspace` `f841285`, NightscoutKit `4ec9fd1`) | v1 POST `/api/v1/treatments`; PUT for edits | `created_at` in whole seconds (`NightscoutKit/.../ISO8601DateFormatter.swift:16`, `NightscoutTreatment.swift:107`) | `syncIdentifier` (`NightscoutService/.../SyncCarbObject.swift:18-27`), not `identifier` | yes when two entries fall in the same second: the case in the issue, remote carbs with a picked time. LoopCaregiver (`CarbInputView.swift:294-296`) and LoopFollow (`LoopAPNSCarbsView.swift:551-553`) now add the current seconds to the picked minute "to avoid issue with NS", which makes a collision less likely but does not rule it out |
| Trio (`e41c9db37`) | v1 POST `/api/v1/treatments.json` | `created_at` in ms (`Formatters.swift:21`) | `id` (`CarbsStorage.swift:523`); fat/protein entries all carry the same `id` (`:564`) and are spaced minutes apart (`:174`, `:200`) | unlikely |
| AndroidAPS (`7e1d537d49`) | v3 POST | `date` in ms, now plus a whole-minute offset (`CarbsDialogViewModel.kt:126`, `:206`) | `identifier` null on first upload, so the server computes it; `device` not set for carbs (`NSCarbs.kt:11`), so it is computed from `undefined_<date>_<eventType>` | unlikely (same millisecond needed) |
| xDrip+ (`1ed760048`) | v1 PUT with `_id` derived from `uuid` (`NightscoutUploader.java:883-888`) | seconds | `_id` | no: matched by `_id` |
| xdripswift (`c268542e`) | v1 POST | `eventTime` in ms (`Date.swift:49`) | none on create | possible with the minute picker (`TreatmentEditorView.swift:159`) if seconds are zeroed; not traced |
| nightguard (`75404bd`) | v3 POST, v1 fallback | `created_at` in seconds, time is always now | none | unlikely |
| Nightscout chart drag ("Move carbs") | socket `dbAdd` (`lib/client/renderer.js:904-918`) | new time in ms | `_id` and `NSCLIENT_ID` removed | not assessed |

**What the reporter saw, and why** (read, matches the probe): Loop's first entry and its record in
Nightscout stay linked through Loop's object-id cache. The second POST matched that record, so the
response carried no new `_id` for the second entry. Deleting the older entry in Loop then deletes
the only Nightscout record, which holds the newer entry's carbs. The reporter's comment says this
happens (the second entry's edits and deletes have no effect in Nightscout). It was not run here. A
maintainer comment on the issue says the upsert on an identical `created_at` is intended. Whether to
change the key is a maintainer decision about API semantics.

**Who is affected.** Anyone who reads carbs from Nightscout instead of from the app that entered
them: the Nightscout COB and bolus wizard, reports (the Day to Day carb total in the issue),
caregivers and follower apps. The looping app that entered both entries keeps both and doses from
its own store. An app that takes carbs from Nightscout into its dosing takes the reduced amount.
AndroidAPS taking careportal carbs is the case in point, but it is also subject to the v1-history
gap filed from issue #8244 (read).

**Run.** `node same-time-carbs.js <tree> <port> <mongodb uri>` boots the tree's server against a fresh
MongoDB 7 database (`API_SECRET` set, `AUTH_DEFAULT_ROLES=denied`), writes each arm at its own hour,
and counts stored documents with the driver. On `v15.0.8` `92d08342`, `dev` `4f705217` and #8758
`ab7b22d6` (2026-09-25) the output was identical:

| arm | stored | survivor |
|---|---:|---|
| v1-single (Loop shape, two POSTs) | 1 | second (15 g) |
| v1-array (one POST, two items) | 1 | second |
| v1-careportal (`Meal Bolus`, no ids) | 1 | second |
| v3-noid (same device/date/eventType) | 1 | second |
| v3-then-v1 | 1 | the v1 entry; `identifier` and `srvModified` gone |
| ws-dbAdd | 1 | **first** (20 g) |
| ws-similar (1 s apart, same carbs, other eventType; BF-09) | 1 | first |
| control v1-1s | 2 | |
| control v1-identifier (distinct `identifier`) | 2 | |
| control v3-ids (distinct `identifier`) | 2 | |
| control ws-1s | 2 | |

Every write answered 2xx or a socket reply, and `/api/v1/status.json` answered 200 after the arms, so
a count of 1 is the server's choice, not a refused write or a dead server. The `v1-identifier`
control shows that the `created_at` + `eventType` fallback is the rule that collapses them:
`identifier` is tried first and keeps them apart. Exit 1 on all three trees.

**#8758.** It changes how `_id` forms are matched in `upsert`/`save` (`staleFormsFor`, `idForms`),
not the fallback key. The result is unchanged on `ab7b22d6`.

**Not run.** Loop, Trio, AndroidAPS or any client. The reporter's delete sequence. The v3
fallback-dedup direction (a v3 write replacing a v1 record). The chart-drag `dbAdd` path. PUT
through v1 (`save` uses the same `upsertQueryFor`, read).

**Fix shape (not measured).** Options, each a maintainer decision because it changes which v1 POSTs
update and which insert:
1. Add a client key before the time fallback: `syncIdentifier` when present (Loop), perhaps `id`
   (Trio, but its fat/protein entries share one `id`, so it cannot be used alone) and `uuid`
   (xDrip+). This keeps today's dedup for clients that resend without ids.
2. Add the amount (`carbs`, `insulin`) to the fallback key. A resend of the same entry still
   matches, and a different amount at the same time inserts. An edit through POST would then insert
   instead of update.
3. For v3, fold a client-sent `syncIdentifier` or the amount into the computed identifier.
A test for each: two POSTs at one time with different carbs store two; a resend of the same entry
stores one.

**Design measured 2026-09-25** on `dev` `e3adc91d` with a lab prototype, `lab/6a-fix-121`
`a8ca1798` (worktree `externals/work/crm-6a-fix-same-time-treatments`, local, not for pushing),
which switches between three fallback keys. Identity-aware matching fixes the Loop, v3-then-v1 and
similar-match arms, with no re-send regression across 19 client shapes. Adding the amounts to the
key fixes the remaining arms, but makes an AndroidAPS edit after a lost id a duplicate on v3 and on
the socket.

**Does it occur? Yes.** Issue #8185 is a real report: a caregiver sent Loop remote carbs of 16 g
and then 4 g, both back-dated to 7:40. The 16 g entry disappeared from Nightscout's chart, reports
and daily total, while Loop's own carbs on board kept 20 g.

**Decision 2026-09-26 (maintainer): option 3 of the measured design.**

- Identity-aware matching (the prototype's `safe` mode) for v1 writes and the websocket: a
  client's own id (`syncIdentifier`, `id`, `uuid`, `NSCLIENT_ID`) takes part in the match, and a
  write without one does not replace a record that has one.
- In addition, the carbs and insulin amounts join the `created_at` + `eventType` key, **only for
  v1 REST writes that carry no client identity**.
- AndroidAPS v3 writes and the websocket `dbAdd` get no amounts in their key, so the duplicate the
  full design made of an AndroidAPS edit after a lost id does not arise.

**Still stored as one after the fix (known issues, decided):**

- AndroidAPS through API v3: a bolus and carbs uploaded in the same millisecond, both with
  `eventType` `Meal Bolus`, get the same computed identifier and are stored as one.
- The careportal: two entries of the same type at the same minute with the same amount. Nothing in
  the record tells them apart from a resend, and no key design separates them.

**Fixed 2026-09-26** on local branch `bf/same-time-treatments` `fc821024` (worktree
`externals/work/crm-r2-fix-121`; one commit on `dev` `e3adc91d`, not pushed; Node 22.23.2, MongoDB
7.0.43, full suites on a fresh database). The key lives in `lib/server/treatment-fallback-key.js`
(new), used by `lib/server/treatments.js` and `lib/server/websocket.js`.

- **Rule.** The client's own identity (`syncIdentifier`, `id`, `uuid`, `NSCLIENT_ID`) must match,
  and a write without one matches only a record without one (v1 and the socket `dbAdd`). The carbs
  and insulin amounts join the `created_at` + `eventType` key for v1 writes without identity. The
  socket's ±2 s similar match always keys on `eventType`.
- **Fixed arms and cases.** v1-single, v1-array, v1-careportal, v3-then-v1 and ws-similar; the
  tconnectsync bolus plus extended bolus, careportal-then-Loop, and careportal 20 g then 15 g cases.
- **No re-send regression.** Every one of 22 measured re-send shapes stores what it stored before
  ([`same-time-resend-shapes.js`](../../../tools/lab/triage-2026-09/same-time-resend-shapes.js), new).
- **Left by design.** v3 without `identifier`; the socket `dbAdd` without identity, where an edit
  sent after a lost acknowledgement stays stale; an AndroidAPS v3 bolus and carbs in the same
  millisecond; and careportal entries at the same minute with the same amount, which cannot be
  told apart from a re-send.
- **Tests.** 18 new tests (`tests/api.same-time-treatments.test.js` and two changed files), 10 of
  which fail on `e3adc91d`; suite 3189/0/3.
- **Probe.** [`same-time-carbs.js`](../../../tools/lab/triage-2026-09/same-time-carbs.js) now prints
  a verdict per arm. The arms left by design (v3-noid, ws-dbAdd) are reported as known issues and
  do not decide the exit status; `--strict` counts them. It exits 1 on `e3adc91d` and 0 on
  `fc821024`.
- **Conflict with BF-122's branch.** `bf/same-time-treatments` conflicts textually with
  `bf/v1-writes-v3-history` (the requires at the top of `websocket.js` and one expectation in
  `tests/websocket.input-validation.test.js`). Resolved in a trial merge: 3215/0/3. BF-122's
  branch is to merge first.
- **Interaction with BF-09.** BF-09's X1 and X2 cases (a zero temp matching another `eventType`
  within ±2 s) are fixed by this change, because the similar match now keys on `eventType`. Z2,
  Z5, P2, B2 and C2 remain. A BF-09 branch will conflict with this one on the similar-match lines.

**Known issue, accepted (maintainer, 2026-09-26).** With BF-136's fix and this one both present,
an AndroidAPS v3 POST at the same `created_at` and `eventType` as a v1 record takes that record over
(it gains an `identifier`, by BF-136's rule). A later identical v1 re-send of the original record
then no longer matches, because it carries no identity and the record now has one, so it is
stored as a second record when the amounts are equal (with different amounts both are kept). It
needs all three conditions: the v1 record, the AndroidAPS write at the same millisecond and type,
and a later v1 re-send. No client in the corpus was found that does all three. It is a known issue
of 15.0.9, not a defect to fix for 15.0.9.

### BF-122 · API v1 writes never appear in API v3 history

**Merged 2026-09-26** via PR #8775 (merge `1157a8de`, head `4658b233`); not released, goes into 15.0.9.

**Mechanism.** `GET /api/v3/<col>/history/<ms>` (or with a `Last-Modified` header) builds its filter
from one field: `srvModified > ms` (or `>=`), sorted by `srvModified`
(`lib/api3/generic/history/operation.js:102`, `:113`). `srvModified` and `srvCreated` are
stamped only by the v3 handlers: create (`insert.js:25`), replace (`update/replace.js:29`) and
patch (`patch/operation.js:77`). The v1 storage modules write documents without it. That covers
`lib/server/treatments.js` `create`/`upsert`/`save`, `lib/server/entries.js` `create`
(`:94` on 15.0.8, `:92` on dev) and `lib/server/devicestatus.js` `create` (`:41` / `:42` /
`:73` on #8758). `git grep srvModified` over `lib/server`, `lib/api`, `lib/data` and
`lib/plugins` finds only query-coercion tables on dev and #8758, and nothing on 15.0.8. The
nightscout-connect data source running in-process calls the same `ctx.<kind>.create`
(`nightscout-connect/lib/outputs/internal.js:40`, read), so its records are affected too.

Plain v3 search and read do return v1 records. `Collection.resolveDates`
(`lib/api3/generic/collection.js`) fills `srvModified` from `created_at`/`date` on each document
it reads, but only in the response. History filters on the stored field, so the fill-in never
reaches it. The `v3/lastModified` endpoint, which AndroidAPS uses to decide whether to poll, takes
the larger of `srvModified` and the collection's date field (`lib/api3/specific/lastModified.js:16-35`).
So a v1 write does start a poll, and the history call it leads to returns nothing.

There are three ways in:

1. **v1 create** (POST): stored without `srvModified`, never in history.
2. **v1 update** (PUT `/api/v1/treatments`, `save`): `replaceOne` replaces the whole document. A v3
   record changed through v1 keeps its `identifier` but loses `srvModified`, unless the client
   sends the old value back. Either way it is not later than the reader's cursor, so the change
   never appears.
3. **v1 delete** (`DELETE /api/v1/treatments/<id>`, `deleteMany`, `lib/server/treatments.js:276`
   on 15.0.8): the document is removed. v3 DELETE instead marks it `isValid: false` with a new
   `srvModified`, which is how history tells a reader to delete its copy. A v1 deletion leaves a v3
   reader holding the record.

A v1 write also does not emit the v3 storage-socket events (`storage-socket-create` is emitted from
the v3 handlers only, `insert.js:47`, `replace.js:59`, `patch/operation.js:94`, read). So a v3
client in websocket mode misses them as well.

**Consumer: AndroidAPS NSClientV3** (`externals/AndroidAPS` `7e1d537d49`, read):

- Treatments: the first load pages `v3/treatments?created_at$gt=`. After that it polls
  `v3/treatments/history/<lastModified>`
  (`plugins/sync/.../nsclientV3/workers/LoadTreatmentsRunner.kt:50-54`;
  `core/nssdk/.../networking/NightscoutApi.kt:146-158`). The cursor is the `lastServerModified`
  of each response (`:57`), seeded from the last `created_at` at the end of the first load
  (`:70-72`, `:79-81`).
- Entries (glucose): the same pattern (`LoadBgRunner.kt:63-68`; `NightscoutApi.kt:121-125`),
  when Nightscout is the BG source or CGM data from Nightscout is accepted.
- Devicestatus: always `v3/devicestatus/history/<now − 7 min>` (`LoadDeviceStatusRunner.kt:32-33`).
- A date-based reload happens only after a manual full sync (`NSClientV3Plugin.kt:683-689`,
  started from `NSClientComposeContent.kt:105,119`), and it covers up to 100 days.
- In websocket mode, polling stops after the first load (`NSClientV3Plugin.kt:1132`).

The corpus AndroidAPS has only NSClientV3; the v1 socket NSClient is gone (the triage note on
issue #8097). Whether released AndroidAPS versions that still offer the v1 NSClient are affected
depends on which client the user picked. That was not checked.

**Who writes through v1** (read, `externals/<client>`):

| client | treatments | entries | devicestatus |
|---|---|---|---|
| Nightscout careportal and bolus wizard | v1 POST (`lib/client/careportal.js:398`, `boluscalc.js:544`); chart drag uses socket `dbAdd` (`renderer.js:904-918`), also without `srvModified` | – | – |
| Loop (NightscoutKit `4ec9fd1`) | v1 (`NightscoutClient.swift:13-15`) | v1 | v1 |
| Trio (`e41c9db37`) | v1 (`NightscoutAPI.swift:14-17`) | v1 | v1 |
| xDrip+ (`1ed760048`) | v1 PUT (`NightscoutUploader.java:130-149`); optional direct MongoDB | v1 | v1 |
| xdripswift (`c268542e`) | v1 (`NightscoutSyncManager.swift:54,58,61`) | v1 | v1 |
| oref0 (`d219baf9`) | v1 (`bin/ns-upload.sh:13`, `oref0-ns-loop.sh:235`) | v1 (`ns-upload-entries.sh:22`) | v1 (`oref0-ns-loop.sh:213`) |
| nightscout-connect (`04102f9`) | in-process `ctx.treatments.create` (`lib/outputs/internal.js:40,159-161`), or HTTP v1 (`lib/outputs/nightscout.js:109`) | in-process or v1 (`:63`) | in-process or v1 (`:161`) |
| AndroidAPS | v3 | v3 | v3 |
| nightguard (`75404bd`) | v3 POST, v1 fallback (`NightscoutService.swift:1950-1953`) | reads only | reads only |
| LoopFollow (`4a74b781`) | no treatment writes (v2 notifications for overrides) | reads only | reads only |

**Who is affected.** AndroidAPS users on NSClientV3 whose Nightscout also gets data written through
API v1. From the code (not run), after the first sync these users would not get:

- carbs, insulin, temp targets or notes entered in the Nightscout careportal or bolus wizard, or
  by a caregiver through it;
- glucose readings uploaded by xDrip+, xdripswift or nightscout-connect, when AndroidAPS takes
  its BG from Nightscout;
- any v1 edit or deletion of a record AndroidAPS already holds.

Any other tool that syncs by v3 history has the same gap, such as the reporter's copy tool (xDrip+
entries). Readers that use v1, or v3 search by date, are not affected. Loop and Trio are not
affected as readers, because neither reads v3.

**Run.** `node v1-writes-v3-history.js <tree> <port> <mongodb uri>` boots the tree's server against a
fresh MongoDB 7 database (`API_SECRET` set, `AUTH_DEFAULT_ROLES=denied`) and gets a v3 token from an
admin subject. It notes t0, writes the arms, and asks `history/<t0>` (for PUT and DELETE,
`history/<t1>`, taken after the records were created). On `v15.0.8` `92d08342`, `dev` `4f705217`
and #8758 `ab7b22d6` (2026-09-25) the output was identical:

| arm | in v3 history | also printed |
|---|---|---|
| treatments-v1 (POST) | **no** | v3 search finds it; stored without `srvModified` |
| entries-v1 (POST) | **no** | same |
| devicestatus-v1 (POST) | **no** | same |
| treatments-v1put (v3 record changed through v1 PUT) | **no** | change stored; `srvModified` removed; `identifier` kept |
| treatments-v1del (v3 record deleted through v1) | **no** | document gone, no tombstone |
| control treatments-v3 / entries-v3 / devicestatus-v3 | yes | |
| control treatments-v3del (v3 DELETE) | yes, `isValid: false` | |
| control v1+srvModified (the v1 treatment after `$set srvModified` in the database) | yes | shows `srvModified` is the missing key |

Every write answered 2xx and `/api/v1/status.json` answered 200 after the arms. Exit 1 on all three
trees.

**#8758.** It touches `entries.js`, `devicestatus.js` and `treatments.js` for `_id` forms. It sets no
`srvModified` (`git grep` on `ab7b22d6`). The result is unchanged.

**Not run.** AndroidAPS, or any client. The v3 storage socket. xDrip+'s direct-MongoDB path. Existing
records: every v1-written document in a live database lacks `srvModified`, which matters for any
backfill.

**Fix shape (not measured).** Stamp `srvModified` (and `srvCreated` on insert) in the v1 storage
layer for create, upsert, save and the socket `dbAdd`/`dbUpdate` paths. Make v1 delete either
soft-delete (`isValid: false` plus `srvModified`) or record a tombstone that history returns. That
changes what v1 readers get back, so it is a maintainer decision. Also decide what to do with
existing records. The issue lists the options: backfill `srvModified` from `created_at`/`date`, or
have history fall back to the date field for documents without it. The fallback would hand old
records to a reader whose cursor is earlier, which is what a first load does anyway. PR #8244's
reporter notes neither is complete when clients upload old data late. Tests: a v1 write, update and
delete each show in `history/<t>`, and a v3 record changed through v1 keeps a newer `srvModified`.

**Partly fixed 2026-09-25 (creates and updates)** on local branch `bf/v1-writes-v3-history`
`718efddc` (one commit on `origin/dev` `e3adc91d`, not pushed; worktree
`externals/work/crm-6a-fix-v1-writes-v3-history`). The same commit fixes BF-135.

- Every v1, websocket and in-process write stamps `srvModified`, and `srvCreated` on insert, for
  every collection API v3 serves (`lib/server/srv-dates.js`).
- A v1 PUT or `replaceOne` reads the record it replaces and keeps its `identifier` and
  `srvCreated`, so a v3 record changed through v1 stays the record a v3 client knows.
- Every writer, v3 included, takes `srvModified` from one server clock that never repeats or goes
  back in the process.
- The probe now finds the treatments, entries and devicestatus v1 arms and the v1 PUT arm in
  history. It still exits 1, only on the v1 DELETE arm: a v1 DELETE (and websocket `dbRemove`)
  still removes the record outright, so history has nothing to return.
- **The delete design was decided on 2026-09-26 (below).** The options were: (a) keep hard delete;
  (b) soft delete everywhere; (c) soft delete for single-record deletes; (d) hard delete plus a
  minimal tombstone.
- 26 new tests (`tests/api3.v1-writes-history.test.js`; 20 fail on `e3adc91d` with the original
  symptom), 24 break-it checks, full suite 3196/0/3 (Node 22.23.2, MongoDB 7.0.43). Three existing
  expectations changed, each marked in its file: two dedup tests in `tests/api3.create.test.js`,
  the dedup selectors in `tests/websocket.input-validation.test.js`, and the fake collection in
  `tests/storage.selector-hardening.test.js`.
- **Release note.** Careportal and caregiver carbs now reach AndroidAPS through v3 history. The
  same meal entered in both places may then appear twice on the phone.
- **Found while fixing, not filed.** v3 history can skip a write whose commit lands after a
  later-stamped write has been read: the stamp is taken before the commit, so there is a
  millisecond window. It affects v3 writes too, and is for after 15.0.9.

**Decision 2026-09-26 (maintainer): v1 DELETE keeps hard delete (option a).** The reason given:
people are likely to use AndroidAPS as the controller, not the careportal. AndroidAPS deletes are
soft (`isValid: false`); with BF-135's fix they stop counting on the site, and they reach other
AndroidAPS instances through v3 history. Consequences:

- A delete made through v1 or the websocket `dbRemove` (the careportal, Loop, Trio, xDrip+) still
  removes the record outright and never appears in v3 history. AndroidAPS keeps its copy and keeps
  counting it. The record has to be deleted in AndroidAPS as well.
- The Admin Tools and API purges keep freeing space, and no tombstones accumulate.
- The probe's v1 DELETE arm now measures the decision, not a pending defect: the record is
  expected to be absent from history, and the probe exits 1 on that arm alone. The branch's test
  "a v1 DELETE still removes the record, and history does not report it" pins it; since
  `dbc4c5fc` its name and comment record the decision (hard delete kept).
- What AndroidAPS takes from history depends on its own settings (AndroidAPS `7e1d537d49`, read).
  On a looping phone, carbs and insulin from Nightscout, and their deletions, are applied only when
  NSClient's "accept carbs" and "accept insulin" settings (`ns_receive_carbs`,
  `ns_receive_insulin`) are on; both default to off (`core/keys/.../BooleanKey.kt:224-225`). The
  AAPSClient (follower) build always applies them and hides the two settings
  (`showInNsClientMode = false`; `NsIncomingDataProcessor.kt:163-167`,
  `StoreDataForDbImpl.kt:420-426`). A full sync applies them too.

**Branch head `d45987f7`** (2026-09-26): one test commit on `718efddc`, touching only
`tests/soft-deleted.jl1.test.js`: a v1 profile search by date leaves out a deleted profile with
the same date, and returns it when `find[isValid]=false` is asked for. 30 new tests across the two
files; full suite 3200/0/3 (Node 22.23.2, MongoDB 7.0.43).

**Branch head `dbc4c5fc`** (2026-09-26): renames the pinned v1 DELETE test and its comment to
record the decision; no other change, so the suite figure on `d45987f7` stands.

### BF-123 · an AndroidAPS Profile Switch percentage is ignored in what Nightscout shows

**Merged 2026-09-26** via PR #8774 (merge `f0174d05`, head `9d2e9c24`); not released, goes into 15.0.9.

**What AAPS uploads (read, AndroidAPS `7e1d537d49`).** `PS.toNSProfileSwitch`
(`plugins/sync/src/commonMain/kotlin/app/aaps/plugins/sync/nsclientV3/extensions/ProfileSwitchExtension.kt:52-78`)
builds the upload from the running Profile Switch:

- `profile`: the customised name, for example `"Default (150%)"` or `"Default (150%,2h)"`
  (`core/objects/.../extensions/ProfileSwitchExtension.kt` `getCustomizedName`). The original
  name goes in `originalProfileName`.
- `percentage` (Int) and `timeShift`, sent as `timeshift`
  (`core/nssdk/.../mapper/TreatmentMapper.kt:517-543`,
  `core/nssdk/.../remotemodel/RemoteTreatment.kt:101-102`). **AAPS's `timeshift` is in
  milliseconds** (`core/data/.../model/PS.kt:22`), and Nightscout's CircadianPercentageProfile
  code treats it as hours.
- `profileJson`: built from a copy with `timeshift = 0` and `percentage = 100`
  (`ProfileSwitchExtension.kt:54-57, 70`: "ProfileSealed.PS doesn't provide unmodified json ->
  reset it"). So it is the **unscaled** profile. Its schedule entries carry `time`,
  `timeAsSeconds` and `value` (`ProfileSealed.kt:397-410`).
- `duration` (minutes), `durationInMilliseconds`, `originalDuration`.
- No `CircadianPercentageProfile`. The string is absent from the AAPS tree
  (`git grep CircadianPercentageProfile` finds nothing). The last commit touching it is
  `5747f97201` (2021-05-03), from the era of the old CircadianPercentageProfile plugin.

AAPS also uploads an "Effective Profile Switch" as eventType `Note`, with a `profileJson` of
the effective profile (`EffectiveProfileSwitchExtension.kt`, `toNSEffectiveProfileSwitch`).
Nightscout's profile code reads only Profile Switch treatments, so this record does not
reach it (read).

**What Nightscout does (both refs).** `activeProfileTreatmentToTime` finds the switch and
injects its `profileJson` into the store under `profile@@@@@mills`, so the switch's profile
becomes active. `getValueByTime` then scales only when

```js
var isCcpProfile = !spec_profile && activeTreatment && activeTreatment.CircadianPercentageProfile;
```

(`lib/profilefunctions.js:128`). With the flag it multiplies basal by `percentage/100` and
divides ISF and carb ratio by it. Without the flag it returns the stored value. An AAPS switch
never has the flag, so the unscaled `profileJson` is reported as is. The profile pill shows
"Default (150%)", and the basal beside it is the 100% rate.

`dev`'s changes to `lib/profilefunctions.js` (#8701 and the `hasOwnProperty` hardening)
precompute `timeAsSeconds` for embedded schedules and tighten the store lookup. They do not
touch the percentage logic: `git diff official/master official/dev -- lib/profilefunctions.js`.

**Reproduced 2026-09-25** by `tools/lab/triage-2026-09/profile-switch-percentage.js`. It
calls the tree's `lib/profilefunctions.js` in-process. The stored profile "Default" has
timezone UTC, basal 1.0 U/h, ISF 50 and IC 10. There is one Profile Switch 1 hour ago,
120 minutes long, and the probe reads the values now.

| arm | active profile | basal / totalbasal (U/h) | ISF | IC | result |
|---|---|---|---|---|---|
| no switch (control) | Default | 1.0 / 1.0 | 50 | 10 | as expected |
| AAPS shape, 150%, no flag | "Default (150%)" | **1.0 / 1.0** | **50** | **10** | defect |
| same + `CircadianPercentageProfile: true` (control) | "Default (150%)" | 1.5 / 1.5 | 33.33 | 6.67 | percentage applied |
| AAPS shape + 0.4 U/h absolute temp (info) | "Default (150%)" | 1.0 / **0.4** | 50 | 10 | temp shown correctly |

The results are identical on `v15.0.8` `92d08342` and `dev` `4f705217`. The probe exits 1 on
both. The `profileJson` carries `timeAsSeconds`, as AAPS's does, so the 15.0.8 run does not
depend on #8701.

**Also measured (info arm, not this defect).** Nightscout's own CircadianPercentageProfile
`timeshift` has no effect on the schedule. A flagged 100% switch with `timeshift` 0 or 2 on
a stepped basal reads the same value at 11:00 UTC (2.0; a 2-hour shift would give 3.0 or
1.0), on both refs. `getValueByTime` shifts `time` (by `offset * hours(offset)`, which
squares the hours) but then looks up the schedule at the unshifted `minuteTime` (`:133-147`).
So applying `timeshift` for AAPS is not a matter of adding the flag. The unit differs
(AAPS sends milliseconds), and the existing shift code does not shift.

**Other clients (read).** Loop (LoopWorkspace `f841285`, NightscoutKit) and Trio (`e41c9db37`)
send no Profile Switch treatments. Loop uploads overrides as "Temporary Override" with
`insulinNeedsScaleFactor` (`NightscoutKit/Sources/NightscoutKit/Models/Treatments/NightscoutTreatment.swift:21`,
`LoopWorkspace/NightscoutService/NightscoutServiceKit/Extensions/OverrideTreament.swift:59`).
Nightscout shows that factor in the treatment tooltip and the treatments report
(`lib/client/renderer.js:261`, `lib/report_plugins/treatments.js:359-360`) but does not
apply it to the displayed basal. That is a separate question and is not measured here. Trio
uploads overrides as `Exercise` with duration and notes, and no percentage
(`Trio/Trio/Sources/Models/NightscoutExercise.swift`). xDrip only reads AAPS Profile Switches
(`xDrip/app/src/main/java/com/eveningoutpost/dexdrip/profileeditor/ImportAapsProfile.java:48-52`).

**Ablation.** A copy of `dev` that also applies `percentage` (and not `timeshift`) when the
active switch has a `profileJson` makes the AAPS arm read 1.5 / 33.33 / 6.67, and the probe
exits 0. This shows that the probe can go green. It is not the recommended fix.

**Not run:** AAPS itself, a booted server, the browser pill and chart, the Bolus Wizard
Preview output, and the reports. `lib/report_plugins/daytoday.js` and `loopalyzer.js` also
call `getTempBasal` (read). So the issue's statement that reports were right is not
explained here, and the triage note that reports use other data is not confirmed.

**Fix shape (not measured):** treat a Profile Switch whose `profileJson` is present and whose
`percentage` is not 100 as scaled, as `CircadianPercentageProfile` switches are, and leave
`timeshift` alone until its unit (AAPS milliseconds against Nightscout hours) and the broken
shift lookup are settled. Whether other uploaders' `profileJson` is already scaled is a
compatibility question (none in the corpus was found sending a percentage). Small to medium,
with a `profilefunctions` unit test in the pattern of
`tests/profile-switch-preprocessing.test.js`. *(Superseded by the fix below, which applies
`timeshift` the way AndroidAPS 3.x does.)*

**Fixed 2026-09-25** on local branch `bf/profile-switch-percentage` `5a895b49` (one commit on
`origin/dev` `e3adc91d`, not pushed; worktree `externals/work/crm-6a-fix-profile-switch-percentage`).
A switch of the AndroidAPS 3.x shape (an embedded `profileJson`, a numeric `percentage`, `timeshift`
in milliseconds, no `CircadianPercentageProfile`) is read as AndroidAPS reads it: basal ×
pct/100, ISF and carb ratio × 100/pct, targets and DIA unscaled, and every schedule looked up at
t − (timeshift truncated to whole hours), wrapped to one day (AndroidAPS `7e1d537d49`,
`BlockExtension.kt:14-18`, `ProfileSealed.kt:77`, `:324-365`). Requests for a named profile are
not adjusted. The probe exits 1 on `e3adc91d` and 0 on the branch; 35 new tests
(`tests/profile-switch-percentage.test.js`); full suite 3205/0/3 (Node 22.23.2, MongoDB 7.0.43).
Not checked in a browser (the chart's basal line, the reports).

**Left for the maintainer: the `CircadianPercentageProfile` path**, which is unchanged. Its
intended timeshift direction (t + offset, AAPS 2.x) is the opposite of AAPS 3.x's (reversed in
AndroidAPS `37e3c4532a`), and, as measured above, it never applies the shift anyway.
**Decision 2026-09-26 (maintainer):** leave it as it is; it is not a defect to fix.

### BF-124 · the treatment tooltip converts a BG that is already in display units

**Mechanism.** Treatments with carbs, insulin, protein or fat are drawn by
`renderer.drawTreatment`, whose `mouseover` handler is `treatmentTooltip` inside
`appendTreatments` (`lib/client/renderer.js:638-645` on `v15.0.8` `92d08342`, `:641-648` on `dev`
`4f705217`). It starts from `treatment.glucose` and, when `client.settings.units !=
client.ddata.profile.getUnits()`, multiplies by 1/18 (display mmol) or 18 (display mg/dL). The
record's own `units` field is not consulted, so the conversion is right only when the record
happens to be in the profile's units. The careportal saves a BG with `units:
client.settings.units`, the display units (`lib/client/careportal.js:321`, `gatherData`), so an
entered BG is converted a second time exactly when display and profile units differ. BG Check
records (no carbs or insulin) are drawn by `addTreatmentCircles`, whose tooltip prints
`d.glucose` as stored, which matches the report's observation that BG Check entries look right.
The report's two affected sites being the ones fed by Loop is consistent with an mg/dL profile
under an mmol/L display (read-derived; the sites were not examined).

**Reproduced 2026-09-25** with [`tools/lab/triage-2026-09/tooltip-bg-units.js`](../../../tools/lab/triage-2026-09/tooltip-bg-units.js),
which draws a Meal Bolus (10 g carbs, a BG) with the tree's own `renderer.drawTreatment` in a jsdom
document (the tree's `tests/fixtures/secure-jsdom.js` and `dom-globals.js`, as
`tests/stored-output-sinks.test.js` does for this tooltip), dispatches `mouseover` and reads the
"BG:" value. d3 comes from the tree: 5.16.0 for `v15.0.8` (its own lockfile's `node_modules`),
7.9.0 for `dev`. Identical results on both:

| case | display | profile | stored | tooltip BG |
|---|---|---|---|---|
| **arm** | mmol | mg/dl | 5 mmol | **0.3** (want 5) |
| **arm** | mg/dl | mmol | 90 mg/dl | **1621** (want 90) |
| **arm** | mmol | mmol | 90 mg/dl | **90** (want 5) |
| control | mmol | mmol | 5 mmol | 5 |
| control | mg/dl | mg/dl | 90 mg/dl | 90 |
| control, converted | mmol | mg/dl | 90 mg/dl | 5 |
| control, BG Check dot | mmol | mg/dl | 5 mmol | 5 |

**Break-it check:** on a scratch copy of `dev` `4f705217` where the tooltip converts from
`treatment.units` (falling back to the profile's units when a record has none), the three arms
show 5, 90 and 5, the controls are unchanged, and the probe exits 0.

**Not run:** a real browser, the chart position of the bubble (the triage reading is that it is
correct; not measured), the day-to-day and treatments reports, and a survey of which uploaders
write `units` on treatments other than the careportal.

**Fix shape (measured on a scratch copy only):** in `treatmentTooltip`, take the source units
from `treatment.units` when present (normalising `mmol`/`mmol/L` and `mg/dl`/`mg/dL`), else from
the profile, and convert only when they differ from the display units. Add a jsdom test beside
the existing tooltip test in `tests/stored-output-sinks.test.js` or in
`tests/client.renderer.test.js`.

### BF-125 · IFTTT Maker events use translated level names; a failed call re-sends the alarm every check

**Merged 2026-09-26** via PR #8773 (merge `e759a989`, head `54bf05d2`); not released, goes into 15.0.9.

**Half 1, the event name.** `lib/server/pushnotify.js` `sendMakerEvent` (`:124-144`) builds the
event with `level: levels.toLowerCase(notify.level)` (`:131`). `lib/levels.js` `toLowerCase`
returns `toDisplay(level).toLowerCase()`, and `toDisplay` runs the English label through
`levels.translate` (`:17-37`), which `lib/server/bootevent.js` points at the site's language
(`:218` on `v15.0.8`, `:247` on `dev`). `lib/plugins/maker.js` `makeRequests` (`:82-97`) then
triggers `ns-event`, `ns-<level>` and `ns-<level>-<plugin>`. Node percent-encodes the non-ASCII
path, so the request is sent, but with an event name no applet written from the documentation
listens for.

**Half 2, the resend.** `emitNotification` stores the alarm's dedup key with a 30-second TTL before
sending (`:50`). Only the success callbacks of the Pushover send (`:100`) and of the Maker send
(`:141`) extend it to 15 minutes. `maker.makeKeyRequest` reports an error only when the HTTPS
request itself errors (any HTTP response counts as success), and `async.series` stops at the first
error. So when a Maker call errors, and Pushover is not configured, the key expires after 30 s and
the same alarm goes out again at the next evaluation: the "every minute" in the report. The
reporter's log shows `ns-event` sent and no `ns-<translated>` line, consistent with the second
call failing; what made it fail there (their Node version, or IFTTT's answer to a non-ASCII event
name) is not established.

**Reproduced 2026-09-25** with [`tools/lab/triage-2026-09/maker-language.js`](../../../tools/lab/triage-2026-09/maker-language.js),
which wires `lib/language`, `lib/levels`, `lib/plugins/maker` and `lib/server/pushnotify` the way
`bootevent.js` does and emits a WARN alarm from `simplealarms`. Nothing reaches IFTTT: `https.get`
is replaced by an `http.get` of the same URL to a stub on 127.0.0.1, which records the event name.
Identical on `v15.0.8` (its own lockfile's `node_modules`) and `dev` `4f705217`:

| arm | triggers |
|---|---|
| `en` (control) | `ns-event`, `ns-warning`, `ns-warning-simplealarms` |
| `ru` | `ns-event`, `ns-осторожно`, `ns-осторожно-simplealarms` |
| `de` | `ns-event`, `ns-warnung`, `ns-warnung-simplealarms` |

| resend arm (same alarm at t = 0 / 45 s / 16 min) | triggers sent |
|---|---|
| stub answers 200, `en` (control) | 3 / 0 / 3 |
| stub answers 200, `ru` | 3 / 0 / 3 |
| stub resets the connection, `en` | 1 / 1 / 1 |

Language count: on `v15.0.8`, 28 of the 29 non-English languages translate "Warning" or "Urgent"
(Slovenian cannot be loaded there, its file name is wrong; fixed on `dev` by `470365b2`); on `dev`,
30 of 30. **Break-it check:** on a scratch copy of `dev` `4f705217` with the event level taken
from an untranslated map, `ru` and `de` give `ns-warning` and the probe exits 0.

**Not run:** a real IFTTT call, Pushover, older Node versions (the engines field is `>=20`), and a
booted server.

**Fix shape (half 1 measured on a scratch copy only):** name Maker events from an untranslated
level key (`urgent`, `warning`, `info`, …) and keep the translated label only in `value1`/`value2`.
For half 2, decide whether a failed Maker call should hold the key for longer than 30 s (for
example, the snooze period), so a failing integration does not re-send every check;
`tests/pushnotify.test.js` with `language.set('ru')` is the pattern. Sites that renamed their
applets to the translated event names would need a release note.

**Half 1 fixed 2026-09-25** on local branch `bf/maker-level-names` `2f50ada9` (one commit on
`origin/dev` `e3adc91d`, not pushed; worktree `externals/work/crm-6a-fix-maker-level-names`). A new
`levels.toKey` returns the untranslated lower-case level (`urgent`, `warning`, `info`, `low`,
`lowest`, `none`, `unknown`), and `sendMakerEvent` names the event from it, so `en`, `ru` and `de`
sites send identical event names; `value1`/`value2` keep the translated title and message. The
probe exits 1 on `e3adc91d` and 0 on the branch. 11 new tests (`tests/maker-level-names.test.js`);
full suite 3181/0/3 (Node 22.23.2, MongoDB 7.0.43).

**Half 2 kept by decision.** The 2015 commits `f805633f` and `ea745065` say a failed send is
retried, which is what the 30-second key does. The branch's tests now pin that behaviour (a failing
stub is retried), so a change to it is a visible decision. **Decision 2026-09-26 (maintainer):**
keep it. A failed Maker call keeps being retried about every 30 s, so the entry is recorded fixed.
With more than one Maker key, the retry does not cover a key that fails while another succeeds
(BF-137).

**Release note needed.** A site that renamed its IFTTT applets to the translated event names must
rename them back to `ns-warning`, `ns-urgent` and `ns-<level>-<plugin>`.

### BF-126 · a nameless authorization subject ends the server at every boot

**Mechanism.** Authorization subjects live in the `auth_subjects` collection. After any subject
write, and once during boot (`setupAuthorization`), `storage.reload()` lists the subjects and, when
`API_SECRET` is set, derives each one's access token: a prefix built from
`subject.name.toLowerCase()` and a digest of its `_id`. Nothing on the write path requires a
`name`: `storage.createSubject` stores the body it is given (on `dev`, after #8754, only the fields
in `SUBJECT_FIELDS` — `name`, `roles`, `notes`, `created_at` — but none is required). For a row
without `name`, the token derivation throws `TypeError: Cannot read properties of undefined
(reading 'toLowerCase')`. The throw happens inside the MongoDB driver's callback, where nothing
catches it, so the process exits. Every later boot reads the same row in the same place and exits
the same way. The admin page is not the path: its form sends the input's value, which is always a
string (`lib/admin_plugins/subjects.js:121`, read).

Lines: `v15.0.8` `92d08342` — `lib/authorization/storage.js` `reload` `:161`, throw at `:190`,
`createSubject` `:130`; `lib/authorization/endpoints.js` `:44`. `dev` `4f705217` —
`storage.js` `reload` `:220`, throw at `:256`, `createSubject` `:189`, `SUBJECT_FIELDS` `:51`;
`endpoints.js` `:48`.

**Reproduced 2026-09-25** with a probe held outside this repository (the defect is live on 15.0.8),
which boots the tree's `lib/server/server.js` against a fresh MongoDB 7 database (random
`API_SECRET`, `AUTH_DEFAULT_ROLES=denied`, bound to 127.0.0.1) and authenticates as admin. On both
`v15.0.8` (its own lockfile's `node_modules`) and `dev` `4f705217`:

| step | `v15.0.8` | `dev` `4f705217` |
|---|---|---|
| server answers `/api/v1/status.json` | 200 | 200 |
| control: create a subject with a name, then status 3 s later | 200, 200 | 200, 200 |
| create a subject without a name | connection reset; process exit code 1; `TypeError … 'toLowerCase'` at `storage.js:190` | same, at `storage.js:256` |
| nameless rows in `auth_subjects` | 1 | 1 |
| restart on the same database | no 200 within 30 s; exit code 1, same `TypeError` | same |
| remove the row in MongoDB, restart | 200 | 200 |

The last row is the liveness check: the probe tells a dead server from a live one in the same run.
**Break-it check:** on a scratch copy of `dev` `4f705217` with the token prefix computed from
`String(subject.name || '')`, the same request answers 200 and the server stays up (probe exit 0).

**Not run:** a role without a `name` (the roles list is sorted with `a.name.localeCompare` at
`:180` / `:239`, which would throw the same way; read-derived), a subject whose `name` is not a
string (also read-derived), and hosting platforms' restart behaviour (the outage lasts until the
row is removed however often the platform restarts the process).

**Fix shape (not measured beyond the one-line guard above):** refuse a subject or role without a
non-empty string `name` in `create()` and `save()` with a 400, and make `reload()` skip and log a
malformed row instead of throwing, so an existing bad row cannot keep a site down.
`tests/authsubjects.test.js` is the pattern for the test.

### BF-127 · clock views opened from the menu are blank for a token viewer on a denied site

A viewer given a token link (`/?token=<subject token>`) reads the main page because
`lib/client/index.js` takes the token from the page address (`browserUtils.queryParms().token`)
and uses it for `/api/v1/status.json` and an authorization request. The token stays in the
address and in memory (`client.authorized`). It is not written to storage.

The Clock menu (`views/index.html:175-179`) links to `/clock/<face>` with no query string, and
nothing in `lib/client/` rewrites those links (`git grep -E "clockcolorlink|bgclocklink|clocklink"
origin/dev -- lib/client` finds nothing). The clock page then:

1. Loads `/api/v1/status.js`, with `?secret=` if `localStorage` holds `apisecrethash`, or
   `?token=` from its **own** address (`views/clockviews/clock.html:36-56`). Otherwise it
   sends no credentials. `client.init()` runs only in that script's `onload`
   (`clock.html:59-61`), and there is no `onerror` handler.
2. Fetches `/api/v2/properties` the same way (`lib/client/clock-client.js:35-63`). A failed
   fetch only logs (see the #7036 entry), so nothing is ever drawn.

On a denied site a page opened from the menu has no credentials, so step 1 is refused. The
script's `onload` does not fire for a 401, so the clock never starts (read: browser
script-loading behaviour, not run in a browser). Even if it did, step 2 would be refused, and
the probe measures that step. A viewer who signed in with the API secret is not affected,
because the secret hash is in `localStorage`, which the clock reads.

**Reproduced 2026-09-25** by `tools/lab/triage-2026-09/clock-token-link.js`:

- **Server arm.** Two servers were booted, one per tree, against a fresh MongoDB 7.0
  container. Settings: `AUTH_DEFAULT_ROLES=denied`, `ENABLE=careportal`, a random API secret.
  On each, a subject with the `readable` role was created and one reading was posted.
  Results, identical on `v15.0.8` `92d08342` and `dev` `4f705217`:

  | request | no token | with the subject's token |
  |---|---|---|
  | `GET /clock/clock-color` | 200 | 200 |
  | `GET /api/v1/status.js` | 401 | 200 |
  | `GET /api/v2/properties` | 401 | 200 (the reading) |

  The main page `/?token=…` served on both trees carries the four clock links as plain
  paths.

- **Client arm.** This runs the shipping `clock-client.js` in the tree's jsdom fixture, with
  `$.ajax` stubbed as a denied site: success only when the URL carries the token, and a 401
  error otherwise. The page URL is taken from the tree's own `views/index.html` menu link.
  The arm tested is the page at `/clock/clock-color`: one request with no token, and nothing
  drawn (`.sg` empty, `#inner` has no children). The control is the page at
  `/clock/clock-color?token=…`: one request with the token, and the value drawn (`120`).
  Both trees exit 1.

The token used was generated for the run in a throwaway database, was never printed, and was
deleted with the container.

**Not run:** a real browser, so step 1's `onload` behaviour for a 401 is read, not measured.
Also not run: the `/clock/config` face, and a site with `AUTH_DEFAULT_ROLES=readable`, where
the clock needs no token and works.

**Fix shape (not measured):** carry the token that opened the main page into the clock
links, for example by appending the current `token` query parameter to the `#…clocklink`
hrefs when the menu is built. A second option is for the clock to use the same credential
the main page resolved. Either way, give the clock a visible message when its fetch is
refused. It is small, with a client test in the `tests/clock-client.test.js` pattern.
Whether a token should be copied into further URLs (and so into history and referrers) is a
maintainer decision. The token is already in the main page's own URL.

### BF-128 · `/pebble?units=mgdl` on an mmol site returns the delta in mmol

**Merged 2026-09-26** via PR #8777 (merge `d613c35f`, head `4864d679`); not released, goes into 15.0.9.

**Mechanism.** In `lib/server/pebble.js` (identical on `v15.0.8` `92d08342` and `dev` `4f705217`)
the route's middleware sets `req.mmol = (req.query.units || env.settings.units) === 'mmol'`
(`:177`). The reading is scaled from `req.mmol` (`mapSGVs`, `:35-59`), so `?units=mgdl` gives
mg/dL. The delta comes from the `bgnow` plugin's `delta.scaled`, which is scaled by the sandbox's
`settings.units` (`lib/plugins/bgnow.js:171`). `prepareSandbox` (`:143-154`) copies the site's
settings and sets `units = 'mmol'` when `req.mmol` is true (`:146-148`), but leaves the site's
units in place otherwise. On an mmol/L site (`DISPLAY_UNITS` containing "mmol", normalised to
`mmol` by `lib/server/env.js:201-202`) asking for mg/dL, the delta stays in mmol/L, and because
`req.mmol` is false it is not passed through `toFixed(1)` either, so it is a bare number.

**Reproduced 2026-09-25** with [`tools/lab/triage-2026-09/pebble-units.js`](../../../tools/lab/triage-2026-09/pebble-units.js),
which runs the tree's own pebble middleware and handler in-process with a ctx built the way
`bootevent.js` builds it (language, levels, the server plugin registry) and two readings 5 minutes
apart, 92 then 90 mg/dL. Identical on `v15.0.8` (its own lockfile's `node_modules`) and `dev`
`4f705217`:

| case | `sgv` | `bgdelta` |
|---|---|---|
| **arm:** mmol site, `?units=mgdl` | `"90"` | `-0.1` (want `-2`) |
| control: mmol site, no `units` | `"5.0"` | `"-0.1"` |
| control: mg/dL site, `?units=mmol` | `"5.0"` | `"-0.1"` |
| control: mg/dL site, no `units` | `"90"` | `-2` |

**Break-it check:** on a scratch copy of `dev` `4f705217` with `prepareSandbox` setting the units
in both directions, the arm gives `sgv "90"`, `bgdelta -2` and the probe exits 0.

**Not run:** a booted server (authorization and the HTTP layer were not exercised; the probe
calls the middleware and handler directly), `tests/pebble.test.js` (it boots against MongoDB), and
any watch face. The IOB/BWP/COB fields `/pebble` adds were not checked for the same mismatch.

**Clients (read).** No client in the corpora under `externals/` calls Nightscout's `/pebble`;
xDrip serves its own `/pebble` locally
(`externals/xDrip/app/src/main/java/com/eveningoutpost/dexdrip/webservices/WebServicePebble.java`,
read). The callers are watch faces and similar outside the corpora, so how many sites are
affected is unknown. A past maintainer comment on the issue suggested deprecating the endpoint.

**Fix shape first written here, now known to be unsafe:** in `prepareSandbox`, set
`clonedEnv.settings.units = req.mmol ? 'mmol' : 'mg/dl'`. It fixes the delta, but the Bolus Wizard
Preview fields `/pebble` adds then compare a mg/dL reading with the site's mmol/L profile: on an
mmol/L site asked for mg/dL it gives `bwp` `"20.32"` where the site's own value is `"-0.96"`
(measured 2026-09-25). Do not use it.

**Fixed 2026-09-25** on local branch `bf/pebble-delta-units` `aa224c69` (one commit on
`origin/dev` `e3adc91d`, not pushed; worktree `externals/work/crm-6a-fix-pebble-delta-units`).
`addDelta` takes `delta.mgdl` unless mmol is requested, and `delta.scaled` (mmol, as before) when
it is. The sandbox units are not changed, so `bwp`, `bwpo`, `iob` and `cob` are computed exactly as
before. The probe exits 1 on `e3adc91d` and 0 on the branch. 21 new tests
(`tests/pebble-units.test.js`: site mg/dL or mmol × no units, `?units=mgdl`, `?units=mmol` ×
rising, falling, flat; the legacy 0 with no delta; the BWP, IOB and COB fields unchanged by
`?units` on an mmol site); full suite 3191/0/3 (Node 22.23.2, MongoDB 7.0.43).

**Filed 2026-09-26.** Two further observations from the fix are now entries of their own:

- **BF-138**: on an mg/dL site asked for `?units=mmol`, `/pebble` computes the Bolus Wizard Preview
  in an mmol sandbox against the mg/dL profile (`bwp` `-2.17` where the site's own value is
  `-0.96`). `aa224c69` does not change this.
- **BF-139**: a shared-state mechanism, in which the values one `/pebble` request scales can
  persist on data shared with later requests. Mechanism only.

Maintainer decision 2026-09-26: both are fixed in 15.0.9 on this branch, in one PR with BF-128.
Both are fixed on the branch (`b58b937c` BF-139, then `b3db0f36` BF-138; see their sections). One
of `aa224c69`'s tests expected `bwpo` to be unchanged by `?units` on an mmol site; with BF-138's
fix `bwpo` follows `?units=mgdl`, so that expectation was changed by design. Suite on `b3db0f36`
3216/0/3.

### BF-132 · on #8730, the Crowdin sync reverts translations dev corrected

#8730 (`crowdin_incoming`, head `f99c0e54`, opened 2026-09-21 by the Crowdin integration) carries
Crowdin's current strings. Dev's `9f249815` corrected several of them in the repository, and
Crowdin was not updated, so merging #8730 puts the older strings back.

**Reproduced 2026-09-25** in the release-candidate pre-flight (dev `ecb63223` + #8758 and its fixes
+ #8568 + #8419 + #8730, tree `dd51bb8a`): four tests in `tests/language.test.js` fail in all six
Node × MongoDB cells and pass on dev: `expected '克' to be '毫升'` (zh_TW "ml"), `expected '碳水' to be
'碳水化合物'` (zh_TW "Carbs"), `expected 'Days with food' to be 'Dagar med mat'` (sv_SE), and the Russian
status-line substitution. Read from the files: `git show refs/triage/pr-8730:translations/zh_TW.json`
has "ml": "克"; dev has "毫升".

**Fix shape (not measured):** correct the strings in Crowdin to match dev, then let Crowdin
refresh #8730, or close it and take the next sync. A commit pushed to `crowdin_incoming` would be
overwritten by the next sync.

### BF-134 · every Loop remote command leaves an APNs connection open

`lib/server/loop.js` `sendNotification` built `new apn.Provider(options)` near its start and
called `provider.send(...)` at the end, without ever calling `provider.shutdown()`. In
`@parse/node-apn` 5.2.3 a Provider's Client opens an HTTP/2 session to APNs on first send and
keeps it open with a heartbeat ping every 60 s (`config.heartBeat` 60000, an `unref`'d
`setInterval` in `lib/client.js`), until `shutdown()` clears both. On a server GOAWAY the library
destroys the session but not the client, so the interval, which holds the client and its signed
token, stays.

**Reproduced 2026-09-25** on `v15.0.8` `92d08342` and `dev` `4d9ecc3b` with [`tools/lab/apns-shutdown/probe.js`](../../../tools/lab/apns-shutdown/probe.js), which points
`loop.js` at a local HTTP/2 APNs stand-in (as the #8419 tests do) and counts sessions and live
heartbeat intervals: after 1, 5 and 20 remote commands, 1, 5 and 20 of each remain; after the
stand-in sends GOAWAY, 0 sessions remain but 20 intervals are still live. Controls: one push
leaves 1 session; an explicit `shutdown()` leaves 0. A remote bolus that `loop.js` refuses after
its checks still built a provider (1 interval). With no Loop settings at all, the call throws
before building one. The same probe exits 0 on `bf/loop-apns-shutdown`. Not run: real APNs, and a
long-running process's memory (session -6a's soak saw a higher resident size on the candidate, one
sample, not attributed).

**Found** from #8419's new test hang: `fakeAPNServer.close()` waits for open sessions; Node 24
closes idle ones itself, 20 and 22 do not.

**Fix (on `bf/loop-apns-shutdown`, `8046336d`):** build the provider just before the send and call
`provider.shutdown()` in a `finally` on the send; refused commands no longer build one.
`tests/loop-apns-connections.test.js` counts open sessions after three commands, after a refused
push, and providers built for a refused bolus; all three fail on dev's `loop.js`. Full suite
3120/0/3 vs dev 3117/0/3 (Node 22.23.2, MongoDB 7.0.43).

### BF-135 · a record AndroidAPS deletes keeps counting in COB, IOB and the chart

**Merged 2026-09-26** via PR #8775 (merge `1157a8de`, head `4658b233`); not released, goes into 15.0.9.

**Found 2026-09-25 by the journey lab** as JL-1
([journey lab §JL-1](../../60-research/remedial/journey-lab-15.0.9-2026-09-25.md),
[journey map §B5](../../60-research/remedial/journey-map-15.0.9.md)).

**Mechanism.** AndroidAPS deletes by soft delete. Through API v3 it sends a DELETE, and the server
sets `isValid: false` on the record; through its v1 client it sends a websocket `dbUpdate` that
sets `isValid: false`. API v3 search and history honour the flag. Nothing else does: v1 reads
still return the record, and the data loader, and with it COB, IOB and the chart, the server
cache, `/api/v1/profile/current` and `/api/v2/properties`, keep counting it. Outside API v3, the
only `isValid` check is for `OpenAPS Offline` (`lib/data/ddata.js:351`, the same on `v15.0.8` and
`dev` `e3adc91d`). Any API v3 client's DELETE is a soft delete, so the same holds for it.

**Reproduced** on `v15.0.8` `92d08342` and `dev` `e3adc91d` in the journey lab, on a site with no
device status so that COB comes from treatments: AndroidAPS-shaped carbs of 40 g (v3 POST) give
COB 40; after the AndroidAPS v3 delete, COB is still 40. The same happens through the AndroidAPS
v1 socket `dbUpdate`. Control (run on `e3adc91d` only): a v1 DELETE of the same record by `_id`
leaves no COB. It exists on
15.0.8, so it is not a 15.0.9 regression. IOB was covered by the fix's tests; the chart glyph and
the report totals were read, not run.

**Severity.** Safety, dosing-relevant display: Nightscout's COB and IOB, and what it hands to
followers, are overstated by the deleted amount, with no error. Check COB and IOB in the app that
doses. This is not medical advice.

**Decision 2026-09-25 (maintainer):** fixed in 15.0.9, with BF-122, on the same branch.

**Fixed 2026-09-25** on local branch `bf/v1-writes-v3-history` `718efddc` (the BF-122 commit; one
commit on `origin/dev` `e3adc91d`, not pushed). `lib/server/soft-deleted.js`: a record with
`isValid: false` counts as deleted everywhere except v3 search and history: v1 list, count and
single-entry reads, `profile/current`, food lists, the data loader's loads (COB, IOB, the chart,
the websocket data), the cache (an update to `isValid: false` evicts the record), and the
websocket `dbAdd` dedup lookups. A read that names `isValid` in `find` gets what it asks for. A v1
DELETE still removes soft-deleted records. An entry re-sent for a deleted reading is stored
again, as a treatment and a v3 POST are. COB goes from 40 to none on both delete paths
(`tests/soft-deleted.jl1.test.js`, which also covers IOB, a deleted profile, glucose reading,
device status and food, and the cache).

### BF-136 · API v3 refuses an AndroidAPS write that lands on a record written through v1

**Merged 2026-09-26** via PR #8776 (merge `13f235e9`, head `962d189b`); not released, goes into 15.0.9.

**Mechanism.** A v3 POST with no `identifier` looks for an existing record by the collection's
fallback fields (treatments: `created_at` + `eventType`, `lib/api3/generic/setup.js:95`) and, when
it finds one, becomes an update of that record (`lib/api3/generic/create/operation.js:43`, `:52`,
`isDeduplication: true`). The update validator (`lib/api3/generic/update/validate.js:21-43`) lists
`identifier`, `date`, `utcOffset`, `eventType`, `device`, `app`, `srvCreated`, `subject`,
`srvModified`, `modifiedBy` and `isValid` as fields a client may not change, and exempts only
`identifier` during deduplication. A record written through v1 has no `app`, `device` or
`isValid`; a careportal-shaped one has no `date` either. An AndroidAPS record has them, so the
comparison fails and the POST is answered 400.

**Corrected 2026-09-26** (measured while fixing; the first version of this section said the
refusal was always on `app`):

- A careportal-shaped v1 record is refused on `date`, because careportal records have no `date`.
  The refusal is on `app` ("Field app cannot be modified by the client") only when the v1 record
  carries a `date`.
- A v3 PUT of a v1-born record is refused on `date`, whether or not `app` is sent.
- A v3 PATCH carrying `isValid: true`, which AndroidAPS sends on every update, is refused with
  "Field isValid". So every AndroidAPS edit of a v1-born record was silently dropped, for example a
  careportal temp target that AndroidAPS changes.
- Deletes are not affected.

**What AndroidAPS does with the 400** (AndroidAPS `7e1d537d49`, read): `NSClientV3Plugin.kt:1019`
logs "◄ FAIL" and falls through, and `DataSyncSelectorV3.kt:256` advances the upload cursor, so
AndroidAPS treats the 400 as final and does not retry the record (a 404 is retried; a 400 is not).
The entry stays on the phone and never reaches Nightscout.

**Reproduced 2026-09-25** on `v15.0.8` `92d08342` and `dev` `e3adc91d`: a v1 treatment
(`Meal Bolus`, 20 g carbs) at time T, then a v3 `Meal Bolus` at T from app `AAPS` with no
identifier. The v3 write was answered 400 and the stored record stayed the v1 one. The v3 PUT
refusal was measured on both builds (also recorded under OID-V3-EDIT-MERGE).

**Severity.** Safety, dosing-relevant data loss in Nightscout: the AndroidAPS entry is missing from
Nightscout's COB, IOB, chart, reports and what followers see, and nothing on the site says so. The
phone's own dosing is unaffected, because AndroidAPS keeps its own record. It needs the same
`created_at` and `eventType` as a record written through v1, for example the same meal entered in
the careportal and on the phone for the same time. BF-122's fix, which sends careportal entries to
AndroidAPS, makes it more likely that both exist.

**Decision 2026-09-26 (maintainer):** fixed in 15.0.9.

**Fixed 2026-09-26** on local branch `bf/api3-app-field-v1-records` `df6c04bc` (worktree
`externals/work/crm-r2-fix-136`; one commit on `dev` `e3adc91d`, not pushed; Node 22.23.2, MongoDB
7.0.43):

- **Rule** (`isSameAsStored` in `lib/api3/generic/update/validate.js`, used by the POST dedup, PUT
  and PATCH): a field the stored record lacks is accepted when it contradicts nothing. `app` and
  `device` take their first value; `isValid: true` is accepted and `false` stays refused; `date`
  is accepted only if it equals the stored `created_at` instant. `identifier`, `utcOffset`,
  `eventType` and the server fields stay strict.
- **Probe** [`api3-app-field.js`](../../../tools/lab/triage-2026-09/api3-app-field.js): exit 1 on
  `v15.0.8` `92d08342` and `dev` `e3adc91d` (3 of 13 arms refused), exit 0 on `df6c04bc` (13 of
  13); its 15 controls pass on all three.
- **Tests.** 16 new tests (`tests/api3.v1-record-immutable-fields.test.js`), 9 of which fail on
  `dev`; suite 3186/0/3, and 3212/0/3 merged with BF-122's `718efddc`.
- **Trade-off, pinned by a test.** With the fix, the v3 fallback dedup (`created_at` +
  `eventType`, amounts not compared) replaces a v1 record at the same millisecond: careportal
  20 g becomes the AndroidAPS 30 g, and the careportal `notes` and `enteredBy` are lost. Before the
  fix the AndroidAPS entry was lost instead. Rare, because careportal times are whole minutes.
  With BF-121's fix as well, a later identical v1 re-send of the taken-over record no longer
  matches it and is stored again. Accepted by the maintainer 2026-09-26 as a known issue of
  15.0.9, not a defect to fix for it (BF-121's detail).

### BF-137 · several IFTTT Maker keys break the order of an alarm's calls and the retry

**Mechanism.** `MAKER_KEY` (and `MAKER_ANNOUNCEMENT_KEY`) may hold several keys separated by spaces
(`lib/plugins/maker.js:10-14`). `makeRequests` (`:82-97`) sends three events per alarm, `ns-event`,
`ns-<level>` and `ns-<level>-<plugin>`, as three steps of `async.series`, which expects each step
to call back once. `makeKeyRequests` (`:98-104`) calls `makeKeyRequest` for every key with the same
callback, so a step with N keys calls back N times. In `async` 0.9.2 (the version `package.json`
pins with `^0.9.2`), each extra callback starts the next step again and calls the final callback
again.

The final callback is `sendMakerEvent`'s (`lib/server/pushnotify.js:124-144`). A success extends
the alarm's dedup key from 30 s to 15 minutes (`:141`); an error leaves the 30-second key, which
is BF-125's retry. With several keys, one key's success extends the key even when another key's
call failed, so the failed key is not retried for 15 minutes.

**Reproduced in-process 2026-09-25** with two keys against a local stand-in for IFTTT: an alarm made
6 requests in interleaved order, and the final callback ran 4 times. The reproduction script was
in a scratch directory and was not retained. The missed retry follows from the 15-minute key and
is read, not run. `lib/plugins/maker.js` and `pushnotify.js` are identical on `v15.0.8` `92d08342`
and `dev` `e3adc91d` (`git diff` is empty); `bf/maker-level-names` does not touch `maker.js`.

**Severity.** Low: an alarm to one of several Maker keys can be missed for up to 15 minutes when
that key's call fails, and the three events arrive out of order. Bounded to sites with more than
one Maker key.

**Decision 2026-09-26 (maintainer):** after 15.0.9.

**Fix shape (not measured):** have `makeKeyRequests` call back once, after every key's request has
answered (for example with `async.each`), and report an error if any key failed, so the retry
covers the failed key. A `tests/maker.test.js` case with two keys and a failing stub.

### BF-138 · `/pebble` in the other units computes the Bolus Wizard Preview against the wrong settings

**Merged 2026-09-26** via PR #8777 (merge `d613c35f`, head `4864d679`); not released, goes into 15.0.9.

**Mechanism.** `/pebble` adds the Bolus Wizard Preview fields `bwp` and `bwpo` from the `bwp`
plugin run on its own sandbox (`lib/server/pebble.js:95-99`). `prepareSandbox` (`:143-154`)
switches that sandbox to mmol/L when the request asks for it (`:146-148`), but the profile's
sensitivity and targets stay in the site's units. On an mg/dL site asked for `?units=mmol`, the
plugin compares an mmol/L reading with mg/dL settings.

**Reproduced in-process 2026-09-25** on `v15.0.8` and `dev`, through the pebble middleware and
handler as for BF-128: sensitivity 70, targets 90-126, 1 U given 30 minutes before. The site's own
values are `bwp` −0.96 and `bwpo` 23; `?units=mmol` gives `bwp` −2.17 and `bwpo` −61.8. On an
mmol/L site asked for mg/dL, `bwpo` stays in mmol/L next to an mg/dL reading, unlabelled.
`bf/pebble-delta-units` `aa224c69` does not change either.

**Corrected 2026-09-26 on a booted server.** The usual wrong output on an mg/dL site asked for
mmol is `bwp` −0.96, right by coincidence, with `bwpo` 23.2: an mg/dL number in an mmol response.
That is because of BF-139. The −2.17 / −61.8 pair appears only in-process on fresh data, or between
a data load and its evaluation. On an mmol/L site asked for mg/dL, `bwpo` stayed in mmol/L (1.3)
next to an mg/dL reading.

**Severity.** Safety, dosing-relevant display on a watch face: the bolus wizard preview is wrong in
size and sign, and nothing marks it. Bounded to clients that ask `/pebble` for the units the site
does not use. This is not medical advice; a dosing decision belongs to the app that doses.

**Decision 2026-09-26 (maintainer):** fixed in 15.0.9, with BF-128 and BF-139 on
`bf/pebble-delta-units`, one PR. The fix must not switch the sandbox units the other way:
BF-128's detail shows that gives a wrong `bwp` too.

**Fixed 2026-09-26** on local branch `bf/pebble-delta-units` `b3db0f36` (on `b58b937c`, BF-139,
and `aa224c69`, BF-128; not pushed; Node 22.23.2, MongoDB 7.0.43). `iob`, `cob` and `bwp` are
computed in a sandbox in the site's units; `bwpo` is converted to the requested units; `bwp`, an
insulin amount, is not converted. Across 18 combinations of site units and request, only `bwp` and
`bwpo` change, in the two mismatched combinations, plus BF-128's delta. One BF-128 test
expectation changed by design: `bwpo` now moves with `?units=mgdl`. Suite on `b3db0f36` 3216/0/3,
25 new tests (4 for BF-139, 21 for BF-138).

### BF-139 · a `/pebble` request can leave glucose values scaled in its units for other readers

**Merged 2026-09-26** via PR #8777 (merge `d613c35f`, head `4864d679`); not released, goes into 15.0.9.

Described by mechanism only: it is live on 15.0.8.

**Mechanism (read).** The sandbox a `/pebble` request builds works on the server's data through
`ddata.clone()`, which is a shallow copy (`lib/data/ddata.js:109-111`): the reading objects are
the server's own. `sbx.scaleEntry` (`lib/sandbox.js:258-268`), which `bgnow` calls for each reading
(`lib/plugins/bgnow.js:85`), writes `entry.scaled` onto the reading when it is not already set. A
request whose units differ from the site's (`prepareSandbox`, `lib/server/pebble.js:143-154`) can
therefore leave the readings carrying a `scaled` value in its units, and until the next data load
replaces those objects, other readers of the same objects can see values in the wrong units. The
code is the same on `v15.0.8` `92d08342` and `dev` `e3adc91d`.

**Reach (2026-09-26).** It reaches the server's own alarm evaluation (reproduced on a booted
server 2026-09-26). The evaluation after a data load reads a `scaled` value left by a `/pebble`
request in other units, so it could judge a reading in the wrong units and raise a false low
alarm; values shown by `/api/v2/properties`, Alexa and Google Home could be wrong until the next
data load. Severity raised to **safety** (alarm integrity).

**Disclosure decision 2026-09-26 (maintainer):** public PR, with the mechanism and outcome in the
body and no reproduction recipe (no request pattern, timing, permission or trigger values), the
BF-70 / #8743 precedent. Reproduction detail stays out of the public repo while 15.0.8 is the
current release.

**Decision 2026-09-26 (maintainer):** fixed in 15.0.9, with BF-128 and BF-138 on
`bf/pebble-delta-units`, one PR.

**Fixed 2026-09-26** on local branch `bf/pebble-delta-units` `b58b937c` (on `aa224c69`; not
pushed): the `/pebble` sandbox gets its own copies of the readings, without a stored scaled
value, so a `/pebble` request no longer writes onto the server's readings.

### BF-140 · on `dev` after #8758, API v3 cannot delete a v1 record whose identifier is null or ""

**Merged 2026-09-26** via PR #8778 (AndyLow91, outside contributor; merge `aa1111b2`, head
`18141136`, fix `15f01f33`); not released, goes into 15.0.9. Filed from the PR, credited to its
author; the programme reproduced it independently and reviewed the fix.

**Mechanism.** API v1 stores a treatment with the `identifier` it is sent when that is a string or
`null` (`validateDedupFields` in `lib/server/treatments.js` refuses any other type); v1 entries and
devicestatus store any value. API v3 reads pass every record through `normalizeDoc`, which replaces
a falsy `identifier` (absent, `null`, `""`, `0`) with the `_id`, so a client listing or getting such
a record addresses it by its `_id`. GET and the pre-delete check use `filterForOne`, which matches by
`_id` whatever the identifier is. The delete itself (`deleteEveryForm` / `updateEveryForm`) uses
`filterForEveryForm`, which #8758's `cb7d4110` (for BF-117) restricted to records **without** an
`identifier` field, so that a record with an identifier of its own is not reached through its
`_id`. A stored `null` or `""` is a field, so the delete matched nothing and answered 404.

**Reproduced 2026-09-26** with
[`api3-empty-identifier-delete.js`](../../../tools/lab/triage-2026-09/api3-empty-identifier-delete.js)
(Node 22.23.2, MongoDB 7.0.43; a booted server, synthetic records, v1 POST then v3 by `_id`):

| tree | identifier absent (control) | `null` | `""` | exit |
|---|---|---|---|---|
| `v15.0.8` `92d08342` | GET 200, soft 200, permanent 200 | same | same | 0 |
| `dev` `750801a9` (before #8778) | GET 200 (= `_id`), soft 200, permanent 200; v1 lists 1 → 0; COB 30 → 0 | GET 200 (= `_id`), **soft 404, permanent 404**, record kept and valid; v1 lists 1 → 1; **COB 30 → 30** | same as `null` | 1 |
| `dev` `aa1111b2` (#8778) and `ff93fa94` | as before | soft 200, permanent 200; v1 lists 1 → 0; COB 30 → 0 | same | 0 |

The same holds for an entry stored with `null` or `""` (soft DELETE 404 on `750801a9`, 200 on the
others). On `v15.0.8` a soft delete does not hide the record from v1 or COB at all (BF-135); after
#8775 it does, which is what makes a refused delete matter: an AndroidAPS delete of such a record
(AndroidAPS NSClientV3 deletes by v3 soft DELETE, addressing a v1 record by the `_id` v3 returned)
would be logged as failed and the carbs or insulin would keep counting on the site. #8778's own test
file fails 14 of 31 tests on `750801a9` and passes on `aa1111b2`.

**Reach (read, 2026-09-26).** No client in `externals/` writes `identifier: null` or `""` in normal
operation. AndroidAPS serialises with `explicitNulls = false`, so a null identifier is omitted
(`core/nssdk/.../NsSdkJson.kt`); it would echo `""` only if the server returned `""`, which
`normalizeDoc` never does. Nocturne's v1 write-back sends `identifier` as an alias of its id and
could send `null` or `""` only for a record without one. nightscout-connect sends a non-empty
identifier; Loop/NightscoutKit, Trio, xDrip+, xdripswift, nightguard and the others omit it. AndroidAPS
is the only corpus client that deletes through API v3 (soft, without `?permanent`).

**Review of the fix.** The fallback now matches `identifier: {$in: [null, ""], $not: {$type:
"array"}}` beside `_id` equal to a form of the requested identifier. `$in: [null]` also matches an
absent field, so the old case is kept. Every fallback clause still pins `_id` to the requested value,
so no unrelated record can match; the array exclusion only decides whether the record whose `_id`
was asked for is reached, and #8778 pins that an array identifier (for example `["", "other"]`)
keeps its record out of the `_id` fallback. The guard that motivated `cb7d4110` holds: a record with
its own identifier is still not deleted through its `_id` (404, soft and permanent, on `aa1111b2`
and `ff93fa94`; `v15.0.8` deleted it). It is consistent with #8775's `lib/server/soft-deleted.js`
(the refused delete was the only reason such a record kept counting) and does not touch #8776's
`validate.js` rule, which keeps `identifier` immutable on update.

**Left, measured on `ff93fa94`; filed 2026-09-26 as BF-142 and BF-141.** (1) A record whose stored identifier is `0` or an array
(`[null]`, `[""]`, `["", "other"]`), which v1 entries and devicestatus accept, is still returned by
v3 GET under its `_id` and refused by v3 DELETE with 404: `normalizeDoc` treats `0` as empty and the
fallback does not, and an array is excluded by design. No client is known to write these. (2) With
#8780 (BF-121), a v1 treatment re-sent with `identifier: ""` is stored twice (the same POST twice:
2 records on `ff93fa94`, 1 on `v15.0.8`, `750801a9` and `aa1111b2`): `treatment-fallback-key.js`
keys a write without identity on `identifier: null`, which matches an absent or `null` field but not
`""`, while `upsertQueryFor` treats `""` as no identifier. `null` and absent re-sends are unchanged.
Whether `""` should count as no identity everywhere, as #8778 now does for deletes, is for the
maintainer. Decided 2026-09-26: (2) is BF-141, fixed for 15.0.9; (1) is BF-142, after 15.0.9 (reversed the same day: BF-142 is fixed for 15.0.9).

### BF-141 · on `dev` after #8780, a treatment re-sent with an empty identity is stored twice — **merged 2026-09-26** (PR #8781)

**Merged 2026-09-26** through PR #8781 (AndyLow91, merge `ce7d754a`, fix `a28fcecb`); not
released, goes into 15.0.9. Found in the review of #8778 (BF-140). Never released: present on `dev`
from #8780's merge `ff93fa94` to `ce7d754a`. Our fix, `bf/fallback-key-empty-identifier`
`aaf67785` (PR #8782), was closed as superseded on 2026-09-26.

**#8781's rule.** The no-identity clause matches each of the five fields with
`{$in: [null, ""], $not: {$type: 'array'}}`: the same forms as ours, and it also refuses a stored
array such as `["", "abc"]`, which `$in` would otherwise match through its `""` element although
the record has a real identity. #8775's in-memory pre-read (`srv-dates` `matches`) learned the same
selector in that PR (see BF-143). Measured 2026-09-26 (Node 22.23.2, MongoDB 7.0.43): #8782's
`tests/api.same-time-treatments.test.js` (89 tests, the 71 for BF-141 among them) passes 89/0 on
`ce7d754a` without #8782's change.

The rest of this section is the record of our fix as it stood before #8781.

**Mechanism.** BF-121 made the API v1 and websocket fallback key (`created_at` + `eventType`)
identity-aware in `lib/server/treatment-fallback-key.js`. A write that carries none of
`syncIdentifier`, `id`, `uuid`, `NSCLIENT_ID` — where `present()` counts absent, `null` and `""`
alike as none — matches only a record without identity, and `upsertQueryFor` sends a write whose
`identifier` is `""` to that fallback (`if (obj.identifier)`). But the stored side of the rule was
`{field: {$eq: null}}` for those four fields and `identifier`, which matches `null` or absent and
not `""`. v1 stores `identifier: ""` as sent, so the second POST of the same record did not match
the first and was inserted. The same holds for a record stored with any of the four client fields
as `""`. The websocket `dbAdd` exact match builds its query with the same helper; its similar match
(same amounts within 2 s) hid the gap for an identical re-send, but not for a re-send with another
amount, which the no-identity exact match answers with the stored record.

**Fix.** The no-identity clause now matches each of the five fields with `{$in: [null, ""]}`
(a fresh object per query; the list is the server's own, not client input). A write without
identity therefore matches a stored record whose field is absent, `null` or `""`, as a `null` write
already matched `null` or absent. A write with a non-empty identity is unchanged: that value must be
equal, so a real identity and `""` are still two records. API v3 is not changed.

**Measured 2026-09-26** (Node 22.23.2, MongoDB 7.0.43 in a dedicated container):

- `tests/api.same-time-treatments.test.js`, new describe "an empty identity is no identity
  (BF-141)", 71 tests: every stored form (absent, `null`, `""`) by every re-sent form for the five
  fields through v1; a record inserted with `""` before the change; the socket exact match for four
  fields by three stored forms; controls (a real identity kept apart from `""` both ways, an API v3
  record not replaced, different carbs with `""` kept as two, a socket write with a real `id` not
  answered by a record with `id: ""`). 29 fail on `ff93fa94` (2 records where 1 was expected; 3
  where 2), all pass on `aaf67785`. Reverting only the query line turns the same 29 red.
- Two literal-selector expectations change, marked in the tests
  (`tests/storage.selector-hardening.test.js`, `tests/websocket.input-validation.test.js`).
- Full suite on `aaf67785`, fresh database: 3467 passing / 0 failing / 3 pending (`ff93fa94`:
  3396/0/3; +71).
- [`same-time-resend-shapes.js`](../../../tools/lab/triage-2026-09/same-time-resend-shapes.js)
  `ff93fa94` against `aaf67785`: every row the same (I8185, D01, D04 and D05 kept 2; R01 to R21
  unchanged; R18, D02 and D03 as before); exit 0.
  [`same-time-carbs.js`](../../../tools/lab/triage-2026-09/same-time-carbs.js): the same output on
  both, exit 0.
- [`api3-empty-identifier-delete.js`](../../../tools/lab/triage-2026-09/api3-empty-identifier-delete.js):
  the only difference between `ff93fa94` and `aaf67785` is the `""` re-send line (stored 2 → 1);
  `v15.0.8` `92d08342` stores 1 for every shape.

**Reach (read).** No client in the corpus is known to send an empty `identifier` or client id;
`null` and absent re-sends were not affected.

### BF-142 · on `dev` since #8758, API v3 cannot delete a record whose identifier is 0 or an array

**Fixed 2026-09-26** on local branch `bf/api3-delete-nonstring-identifier` `1c3aeb8c`, one commit
on `official/dev` `ce7d754a` (not pushed), for 15.0.9. Filed the same day as deferred past 15.0.9;
the maintainer reversed that on 2026-09-26. Found in the review of #8778 (BF-140); point (1) of that
section's "Left" paragraph.

**Mechanism.** API v1 entries and devicestatus store any `identifier` value they are sent, including
`0` and arrays; v1 treatments refuse a non-string one. API v3 reads pass every record through
`normalizeDoc`, which shows a falsy identifier (`0` included) as the `_id`; GET and the pre-delete
check use `filterForOne`, which matches the `_id` whatever the stored identifier is. The delete
itself uses `filterForEveryForm`, which reaches a record through its `_id` only where `identifier`
is absent (#8758's `cb7d4110`, for BF-117, so that a record with an identifier of its own is not
deleted through its `_id`), and since #8778 also `null` or `""`, excluding arrays by design. A stored
`0` or array is neither, so soft and permanent DELETE match nothing and answer 404; the record stays
valid.

**15.0.8.** Its v3 delete used `filterForOne` for the existence check and the delete, so any record
addressed by its hex `_id` was reached whatever its identifier (the same rule that let it delete a
record with an identifier of its own, which BF-117 removed). Read at `92d08342`
(`lib/api3/storage/mongoCollection/utils.js` `filterForOne`, `modify.js` `deleteOne`/`updateOne`)
and run.

**Reproduced 2026-09-26** with
[`api3-empty-identifier-delete.js`](../../../tools/lab/triage-2026-09/api3-empty-identifier-delete.js)
(its printed-only arms; Node 22.23.2, MongoDB 7.0.43):

| tree | treatments inserted directly: `[null]`, `["","other"]`, `0` | v1 entries and devicestatus: `0`, `[null]`, `[""]` |
|---|---|---|
| `v15.0.8` `92d08342` | GET 200, soft DELETE 200, isValid false | GET 200, soft DELETE 200, isValid false |
| `dev` `ff93fa94` (and `aaf67785`) | GET 200, **soft DELETE 404**, record kept | GET 200, **soft DELETE 404**, record kept |

**Reach (read).** No client in the corpus is known to write these identifier shapes; AndroidAPS,
the only corpus client that deletes through v3, sends string identifiers and omits a null one.

**Fix (`1c3aeb8c`).** `filterForEveryForm`'s `_id` fallback takes exactly the stored identifiers
`normalizeDoc` (`!doc.identifier`) replaces by the `_id`: absent or `null`, `""`, `0` (any numeric
zero, `-0` included), `false` and `NaN` (`{$in: [null, "", 0, false, NaN]}`). The values
`normalizeDoc` keeps are the record's own identifier, which v3 GET shows, and stay out of the
fallback as before: a non-empty string (BF-117), arrays (#8778; `$in` would otherwise match their
elements) and Decimal128 (the driver returns it as an object, which is truthy). Every fallback
clause still requires the `_id` to be a form of the requested id. Storage, reads, PUT and PATCH are
unchanged. The rule, stated as the tests pin it: when v3 GET shows the `_id` as a record's
identifier, soft and permanent DELETE by that `_id` find it; when GET shows a stored identifier,
DELETE by the `_id` does not.

**Tests** (`tests/api3.delete-every-form.test.js`, 30 new, real MongoDB 7.0.43, Node 22.23.2). Soft
and permanent DELETE of treatments (seeded directly with `0`, `-0`, `false`, `NaN`), entries and
devicestatus (written through API v1 with `0` and `false`; JSON cannot carry `-0` or `NaN`) after
GET shows the `_id` as the identifier: 16, all red on `ce7d754a` with GET 200 then DELETE 404.
Records whose own identifier is `[null]`, `[""]`, `["","other"]`, `[0]`, Decimal128 `0` or a
string are refused through their `_id`, soft and permanent: 12, green on both. A DELETE of one
record leaves records with identifier `null`, `""`, `0`, `false`, `NaN`, `[null]`, `[""]`,
`["","other"]`, `[0]` or none under other `_id`s untouched: 2 (red on `ce7d754a` only because the
target, stored with `0`, is refused). Break-its, one at a time: without `0` in the list 10 red,
without `false` 6, without `NaN` 2, without the array exclusion 12 (#8778's four array tests and
eight new ones), without the Decimal128 exclusion 2, without the `_id` clause 4 (the two bystander
tests and two BF-117 twin tests). Full suite 3458/0/3 on a fresh database (`ce7d754a` 3428/0/3).

**Probe on three trees** (same probe, Node 22.23.2, MongoDB 7.0.43):

| stored identifier | `v15.0.8` `92d08342` | `dev` `ce7d754a` | fix `1c3aeb8c` |
|---|---|---|---|
| `0`, `false` (treatments direct; entries and devicestatus through v1) | GET shows `_id`; soft and permanent DELETE 200 | GET shows `_id`; DELETE 404 | GET shows `_id`; DELETE 200 |
| `[null]`, `[""]`, `["","other"]` (same collections) | GET shows the array; DELETE 200 | GET shows the array; DELETE 404 | GET shows the array; DELETE 404 |
| absent, `null`, `""`; a record with its own string identifier | DELETE 200; the string-identifier record is deleted through its `_id` | DELETE 200; the string-identifier record 404 (BF-117) | the same as `ce7d754a` |
| bystanders under other `_id`s | - | untouched | untouched |

The fix differs from `v15.0.8` only for arrays and the string identifier, the records whose
identifier v3 GET shows as stored. No v3 read shows such a record's `_id`, so a v3 client cannot
learn the id it would delete by. If the maintainer wants arrays deletable by `_id` as on 15.0.8,
that is a change to the exclusion, and it would also delete the record in #8778's array test.

**Left, not changed here (read and run on all three trees).** API v3 PATCH and PUT by the `_id` of
a record stored with identifier `null`, `""` or `0` do not find it: they use `identifyingFilter`,
whose `_id` fallback needs the identifier absent (read, so any falsy identifier; run for `null`,
`""` and `0`). PATCH answers 404 and PUT inserts a second record (201, two stored), while GET shows
that `_id` as the identifier. The same on `v15.0.8` `92d08342`, `ce7d754a` and `1c3aeb8c`, so not a regression; filed as BF-145 (after 15.0.9).

### BF-143 · on `dev` after #8780, an identical treatment re-send rewrites `srvCreated` — **merged 2026-09-26** (PR #8781)

**Merged 2026-09-26** through PR #8781 by AndyLow91, an outside contributor (merge `ce7d754a`, fix
`a28fcecb`); not released, goes into 15.0.9. Present on `dev` from #8780's merge `ff93fa94` to
`ce7d754a`; never released.

**Mechanism.** Since #8775 (BF-122), a v1 treatment write keeps the stored record's `srvCreated`
by reading the stored documents its `replaceOne` filters name before the write
(`srv-dates` `carryForReplace`), one query per 500 items, and deciding in memory which stored
document each filter names (`matches`, `sameValue`). `sameValue(stored, want)` returned false
whenever either side was `null` or absent. #8780 (BF-121) gave a write without identity a filter
that includes `{$eq: null}` for `syncIdentifier`, `id`, `uuid`, `NSCLIENT_ID` and `identifier`
(and for `carbs` or `insulin` when the write has none). MongoDB's `{$eq: null}` matches an absent
field; the in-memory match did not, and it answered "no match" rather than "ask MongoDB", so no
stored record was found. `carry` then stamped `srvCreated` as for a new record, and `replaceOne`,
which MongoDB evaluates, matched the stored record and replaced it with the new `srvCreated`. The
stored `_id` is kept, since `replaceOne` does not change it.

**Not affected.** A write that carries an identity (its filter names only present values), a v1
PUT (its filter is the `_id`), and the socket `dbAdd` (it updates with `$set`, not a replacement).
Measured below.

**Fix (#8781).** `sameValue` treats a wanted `null` as equal to an absent field, as MongoDB does;
`matches` evaluates the new empty-identity selector (BF-141) in memory, and hands any array
comparison back to MongoDB.

**Reproduced 2026-09-26** with
[`retry-keeps-srvcreated.js`](../../../tools/lab/triage-2026-09/retry-keeps-srvcreated.js)
(Node 22.23.2, MongoDB 7.0.43 in a dedicated container; synthetic 20 g treatments; each arm writes
once, reads the stored document, waits 20 ms and re-sends):

| arm | `v15.0.8` `92d08342` | `aa1111b2` (#8775, not #8780) | `ff93fa94` (before #8781) | `ce7d754a` (after) |
|---|---|---|---|---|
| R1 v1 POST, no identity; identical re-POST | 1 record, `_id` kept, no `srvCreated` | kept | **`srvCreated` +41 ms**, `_id` kept | kept |
| R2 the same, re-POST as `[it]` | no `srvCreated` | kept | **+31 ms** | kept |
| R3 the same, re-POST as `[it, a new one]` | no `srvCreated` | kept | **+30 ms** | kept |
| R4 carbs + insulin, no identity; re-POST | no `srvCreated` | kept | **+37 ms** | kept |
| R5 with `uuid`; re-POST (control) | no `srvCreated` | kept | kept | kept |
| R6 with `identifier`; re-POST (control) | no `srvCreated` | kept | kept | kept |
| R7 v1 PUT of the document v1 GET returns | no `srvCreated` | kept | kept | kept |
| R8 v1 PUT without `srvCreated`/`srvModified` | no `srvCreated` | kept | kept | kept |
| R9 socket `dbAdd` identical re-send | no `srvCreated` | kept | kept | kept |

Every arm on every tree stores one record and keeps its `_id`; `srvModified` moves on every v1
re-send and not on the socket re-send, on all three `dev` trees. Probe exit 1 (a FAIL row on
`ff93fa94` only).

**Against #8781's description.** It says retries "retain the original `_id` and `srvCreated`". In
these arms the `_id` was never lost on `ff93fa94`; only `srvCreated` moved. A lost `_id` (a second
record) is the empty-identity case, BF-141. It dates the regression to "after #8775 and #8780": it
needs both, and `aa1111b2` (after #8775, before #8780) does not show it.

**Reach (read).** AndroidAPS maps `srvCreated` into its model; no use of it in a decision was
found. The creation time is informational; history and sync use `srvModified`.

### BF-144 · on `dev` after #8775, a restart after a large import can hide new records from API v3 history — **merged 2026-09-26** (PR #8781)

**Merged 2026-09-26** through PR #8781 by AndyLow91, an outside contributor (merge `ce7d754a`, fix
`a28fcecb`); not released, goes into 15.0.9. Present on `dev` from #8775's merge `1157a8de` to
`ce7d754a`; never released.

**Mechanism.** #8775 (BF-122) gave every server write a `srvModified` from one process-wide clock,
`srv-dates` `next()`, which never returns a value twice and never goes back: two writes in the same
millisecond get consecutive values, so a v1 batch of N documents ends about N ms ahead of wall
time, and later writes continue from there. API v3 history returns records with
`srvModified > cursor`, and a reader (AndroidAPS NSClientV3) takes the largest value it received
as its next cursor. Within one process that is safe. But the clock was only a variable: after a
restart it began again from wall time, which could still be behind the cursor a reader had taken
from the batch. A record written then got a `srvModified` below that cursor, and history never
returned it.

**Fix (#8781).** At boot, before authorization, uploaders and the API start, the clock is set from
the largest numeric `srvModified` stored in the six v3 collections (entries, treatments,
devicestatus, profile, food, settings; configured collection names honoured; one indexed read per
collection). A failure of that read is a boot error. Later writes continue above it.

**Reproduced 2026-09-26** with
[`history-clock-restart.js`](../../../tools/lab/triage-2026-09/history-clock-restart.js) (Node
22.23.2, MongoDB 7.0.43 in a dedicated container; synthetic sgv entries): 30,000 entries through
v1 in three back-to-back requests of 10,000 (the v1 maximum), v3 entries history read to the end
by ETag (`limit=1000`), SIGTERM, restart on the same database, one entry through v3 and one through
v1, history read from the saved cursor.

| tree | clock lead after the batch | history read | writes after restart, relative to the cursor | history from the cursor |
|---|---|---|---|---|
| `v15.0.8` `92d08342` | none: v1 entries get no `srvModified` | 0 records (v1 records are not in history, BF-122) | v3 write at wall time | v3 record only; not the defect's precondition |
| `aa1111b2` (#8775) | 26,423 ms | 30 pages, 30,000 records | v3 −24,763 ms, v1 −24,755 ms | **0 records** |
| `ff93fa94` (before #8781) | 25,201 ms | 30 pages, 30,000 records | v3 −23,553 ms, v1 −23,547 ms | **0 records** |
| `ce7d754a` (after) | 25,592 ms | 30 pages, 30,000 records | v3 +1 ms, v1 +2 ms | both records |

Restarts took 0.8-1.0 s. The writes happened 23.6-24.8 s before wall time reached the cursor, so
the window after such a restart is as long as the clock lead; a batch of 60,000 gave a lead of
53 s. Probe exit 1 (FAIL rows on `aa1111b2` and `ff93fa94`).

**Against #8781's description.** None found. Its reproduction (30,000 readings, all history pages,
restart, a v3 write; history empty before, returning it after) is what the probe shows, and the v1
write behaves the same.

**Left (read).** A reader whose cursor is ahead of every stored `srvModified` (a hard-deleted
record's, or a clock rollback with a cursor from another server) is outside the restored value;
#8781 says it does not change the hard-delete and pre-commit history semantics.

**Correction 2026-10-25.** The table's `v15.0.8` row ("v1 entries get no `srvModified`") holds only when the
client sends none: `v15.0.8` stores a client-sent `srvModified` on a v1 entries POST verbatim (measured on
`92d08342` with MongoDB 8.0.34 by session f4's `srvModified` lane). The restore above then carries that value
forward on upgrade; that is BF-181.

### BF-145 · API v3 PATCH and PUT by the shown id miss a record whose identifier is null, "" or 0

**Mechanism.** API v3 shows a record's `_id` as its `identifier` when the stored identifier is falsy (`normalizeDoc`, `!doc.identifier`). DELETE now finds such a record by that id (`filterForEveryForm`, BF-140 and BF-142). PATCH and PUT use a different helper, `identifyingFilter` (`lib/api3/storage/mongoCollection/utils.js`, used by `modify.js`), whose `_id` fallback applies only when the identifier field is absent. For a record stored with `null`, `""` or `0`, PATCH by the shown id matches nothing and answers 404; PUT matches nothing and inserts a new record, so two are stored.

**Measured** 2026-09-26 by the BF-142 fix work on `v15.0.8` `92d08342`, `dev` `ce7d754a` and `1c3aeb8c` (Node 22.23.2, MongoDB 7.0.43): identical on all three, for `null`, `""` and `0`. Not a regression from 15.0.8.

**Reach.** No client in the corpus is known to write these identifiers in normal use; AndroidAPS omits a null identifier and edits through PATCH by the identifier v3 gave it.

**Fix shape (not built).** Give `identifyingFilter` the same falsy-identifier rule as `filterForEveryForm`, keeping BF-117's guard (a record with its own non-empty identifier is not reachable through its `_id`) and the requirement that `_id` equals a form of the requested id. Decide separately whether a PUT to such an id should replace the record.

**Decision 2026-09-26 (maintainer):** file for after 15.0.9.

### BF-146 · API v3 treatments are held in memory without `mills` — **merged 2026-09-26** (PR #8784)

**Merged 2026-09-26** through PR #8784 (merge `ce30a94d`, head `d235bdf6`; commits `db99bba4`
treatments and `d235bdf6` device status); not released, goes into 15.0.9. RC run 020 on
`ce30a94d`: 3473/0/3 in six cells (Node 20, 22, 24 × MongoDB 4.4, 7.0), the 15 new titles the only
difference from `699eb5fa`; `tools/lab/rc-soak/probe-v3-late-mills.js` exits 0 on `ce30a94d` and 1
on `699eb5fa` and `v15.0.8`, where a late v3 bolus leaves IOB at 0, late v3 carbs leave COB at 0 and
a late v3 device status is missing from the default v1 read, all three present after a restart.

**Mechanism.** Every v1 write path in `lib/server/treatments.js` emits its documents to the
server's cache through `ddata.processRawDataForRuntime`, which adds `mills` (from `created_at`)
and `endmills` (from a duration). The API v3 storage wrapper
(`lib/api3/storage/mongoCachedCollection/index.js`, `updateInCache`) emitted the stored document
as it is. The cache keeps such a record (its age falls back to `date`). The dataloader builds the
treatments from the cache and, once the cache holds enough treatments, refetches from MongoDB only
its most recent minutes; a record inside that window comes back with `mills` and replaces the
cached copy, a record dated before it does not. So a late v3 upload, or a v3 edit (PUT or PATCH)
of an older record, is held without `mills` until restart or until it leaves the cache's retention.

- `lib/plugins/iob.js` counts a treatment only when `mills <= time` and `cob.js` only when
  `mills < time`: the record counts in neither.
- The dataloader sorts the treatments with `a.mills - b.mills`; with one record lacking `mills`
  the comparator returns `NaN` and the array is not in time order. `cob.js` takes "last carbs"
  in array order (BF-133) and chains each carb entry's decay on the one before it in array order,
  so an already absorbed entry processed after a newer one is counted again.
- The page data the websocket sends to the browser is the same array, so the browser's own IOB
  and COB (the same plugins) are affected in the same way.

**Measured 2026-09-26** (Node 22.23.2, MongoDB 7.0.43, fresh test databases), with the branch's
test file on three trees: `v15.0.8` `92d08342`, `dev` `699eb5fa` and `bf/api3-cache-derived-fields`
`db99bba4`. On both unfixed trees, with enough treatments held for the incremental load: a late
v3 bolus gives treatment IOB 0 and late v3 carbs COB 0 (the same on the page data sent over the
socket, and after a v3 PATCH and PUT of an older bolus); with mixed v1 and v3 writes the loaded
treatments come out in reverse time order; with an older (absorbed) and a newer carb entry and one
late v3 record, "last carbs" names the older entry and COB is 34.5 g where the same records in time
order give 10 g. A v1 bolus of the same age and a v3 bolus dated now are counted on every tree. On
`db99bba4` all nine tests pass.

**Other v3-cached collections (checked).** The cache holds treatments, entries and device status.
Entries: the dataloader builds each reading's `mills` from `date`, and v1's in-memory entries read
sets `mills` from `date`; measured with a late v3 reading and more held readings than the default
read, the reading is in its place in `GET /api/v1/entries` and in the page's glucose data, so
entries are passed on as before. Device status: the dataloader adds `mills` to its own copy, so the
pills and the page data are not affected; but `GET /api/v1/devicestatus` served from memory (no
query other than `count`) sorts the cached records by `mills` (missing counts as 0), so a late v3
device status is placed after every record that has one. Measured on `699eb5fa` and `v15.0.8`:
with 24 held v1 statuses, a v3 status newer than all of them was missing from the default read;
with the whole held set requested it came back last instead of first.

**Fix.** The v3 wrapper passes treatments and device status through
`ddata.processRawDataForRuntime` before emitting them, so they enter the cache exactly as a v1
write's do. Nothing stored changes: the helper derives on a copy (the v1 paths store no `mills`
either). In `GET /api/v1/treatments` served from memory, a v3 record now carries `mills` (and
`endmills` or a derived `duration` where the v1 helper adds them), as v1-written records there
already do; its order is unchanged, since the cache already ordered it by `date`. In
`GET /api/v1/devicestatus` served from memory, a v3 status carries `mills` and takes its place by
time; the set of records for a given count is otherwise the same, and a late v3 status can now be
inside the count where it was left out. Device status was added on 2026-09-26 (maintainer
decision, for consistency with the v1 paths).

**Tests.** `tests/api3.cache-derived-fields.test.js`, 15 tests on a real MongoDB. Red on
`699eb5fa` and `v15.0.8` (10): a late v3 bolus in IOB, late v3 carbs in COB, a late v3 bolus after
PATCH and PUT, the page data over the socket, time order with mixed v1 and v3 writes, "last
carbs" after an edit (BF-133), the COB total against the time-ordered one; a late v3 status in
the default v1 device status read, the whole held set read in time order, and the same with
`DENORMALIZE_DATES` on (which rewrites `created_at` in place on the cached records; `mills` still
matches the record's time over repeated reads). Green on all trees (5): a v1 bolus of the same
age, a v3 bolus dated now, a v1 status of the same age in its place, a v3 status dated now first,
and the page data holding the late v3 status with its time. Break-it: deriving the fields and then
dropping `mills` gives the same red (7 for treatments, 3 for device status); deriving them only on
create turns the PATCH/PUT test red; leaving device status out (`db99bba4`) gives the 3 device
status tests red. Full suite 3473/0/3 on a fresh database (`699eb5fa` 3458/0/3; `db99bba4`
3467/0/3), no existing test changed. Treatment probes (`same-time-carbs`,
`same-time-resend-shapes`, `retry-keeps-srvcreated`, `v1-writes-v3-history`) give the same output
on `699eb5fa`, `db99bba4` and `d235bdf6`; `v1-writes-v3-history` exits 1 on its v1 DELETE arm on
all of them.

**Not measured.** Chart placement (the renderer uses a record's own `date` before `mills`),
temporary basals from v3 in the basal display, and reports (which read MongoDB, not the cache).
Older releases: the v3 wrapper emits the stored document since 14.1.0 (read, not run).

### BF-147 · two overrides hold `ajv` and `request`'s `form-data` inside advisory ranges

`overrides["ajv@^6.0.0"] = "6.12.6"` was set by `907fc5b4` ("Fix dev-mode bundle after PR #8518 merge: scope ajv overrides by version", 2026-05-14). GHSA-2g4f-4pwh-qvx6 (ReDoS with the `$data` option) was published on 2026-02-11 and ajv 6.14.0, its fix for the 6.x line, on 2026-02-20, so the value was inside the advisory's range when it was written. `overrides.request["form-data"] = "2.5.5"` came with `5ab0af7a` (2026-05-10), when 2.5.5 was the newest 2.x; form-data 2.5.6 was released on 2026-06-12 and GHSA-hmw2-7cc7-3qxx (CRLF injection through multipart field names and filenames) was published on 2026-06-15, so this pin went stale after it was written. Both are on `v15.0.8` and on `dev` `295f1177`.

Because `overrides` takes precedence over every declared range, `npm audit` cannot propose the patch releases: it reports `form-data` (and through it `request`, `minimed-connect-to-nightscout` and `share2nightscout-bridge`) as having no fix, and the `ajv` finding (with `har-validator`, `schema-utils`, `style-loader`, `eslint` and `@eslint/eslintrc`) as needing `style-loader` 4, a major. Nothing reports that the override is the cause. This is the BF-43 and BF-87 mechanism a third time.

**Reach.** `ajv` 6 is loaded by webpack loader option validation (`schema-utils`), by `eslint`, and by `har-validator` inside `request`. The webpack schemas are the repository's own configuration. `form-data` 2.x is reached only through `request`, which only `minimed-connect-to-nightscout` (mmconnect) and `share2nightscout-bridge` load; in 15.0.9 the bridge runs only with `DEXCOM_BRIDGE_USE_LEGACY=true` (`lib/server/bootevent.js`, `lib/server/bridge-connect-compat.js`). Neither package builds a multipart body (read from `node_modules/share2nightscout-bridge/index.js` and `node_modules/minimed-connect-to-nightscout/nightscout.js`). Exploitability through Nightscout is **not measured**; severity **low**.

**Merged 2026-09-27** via PR #8786 (merge `7000eb18`, 20:40Z; head `64a9cc13` on `bf/override-advisory-pins`, one commit on `295f1177`). `npm audit --package-lock-only` on `origin/dev` `7000eb18`: 7 (7 moderate), 5 with `--omit=dev`. The fix as run before the push: override values `6.14.0` and `2.5.6`, then `npm update browserslist baseline-browser-mapping postcss-selector-parser` (their fixes are inside the declared ranges; the lockfile is stale, no override is involved). `npm audit --package-lock-only` goes from 17 (1 low, 13 moderate, 3 high) to 7 (7 moderate). Nine lockfile versions change, all patch or minor: `ajv` 6.12.6 → 6.14.0, `request/node_modules/form-data` 2.5.5 → 2.5.6, `browserslist` 4.28.2 → 4.29.1, `baseline-browser-mapping` 2.10.29 → 2.11.26, `postcss-selector-parser` 7.1.1 → 7.1.6, and `caniuse-lite`, `electron-to-chromium`, `node-releases`, `update-browserslist-db` with them. `npm ci` and the bundle build succeed (webpack 5.106.2, 3 warnings, as in RC runs 018 to 020); the full suite is 3473 passing, 0 failing, 3 pending on Node 24.15.0 with MongoDB 7.0.43 (a dedicated container, version read with `db.version()`), the same as RC run 020. Only one Node/MongoDB cell was run. The commit adds `tests/dependency-overrides.test.js`, which checks the resolved `ajv` 6 copies (under `har-validator`, `style-loader`'s `schema-utils` and `eslint`) and `request`'s `form-data`, and that `form-data` escapes line breaks in multipart field names and filenames: 5/5 on the branch, 0/5 on `295f1177`'s installed tree, each failing on the old version or the unescaped header. It was written after the suite run and was run on its own.

**On the modernization line** the question disappears: `rh/cut2` `02205d91` has neither finding, and `rh/cut4` `135faa3b`, `rh/cut35` `cd93d8e8` and cut 5 `b1bdaca0` audit at 0 including dev dependencies.

A gate that fails when an `overrides` value satisfies a published advisory range would have caught BF-87 and this entry; `tools/qc/connector-pin-agreement-gate.js` (which found BF-43) checks declared ranges only.

### BF-164 · writes outside API v3 never reach the v3 storage socket

**Reproduced 2026-10-07** on `dev` `43289dde` and `v15.0.8` `92d08342` by `tools/qc/write-contract-matrix.js`, which
boots the shipping module and subscribes a real client to `/storage`. Every v1, socket and in-process write cell
recorded `wire: none` (0 of 190 on `dev`); v3 create in the same run recorded `wire: create`, which is the
control that the subscriber was live and listening. The emitters are the v3 handlers only (row, *where*).

BF-122 made these writes visible to API v3 history by stamping `srvModified` on every path; a client that polls
history therefore sees them. A client that relies on the socket instead does not. **Consumer, read, not run:**
AndroidAPS NSClientV3 defaults `ns_use_ws` on and stops polling after its first load, so on a site that also
takes v1 writes (careportal, Loop, Trio, xDrip+, nightscout-connect) it would miss those treatments, readings
and temp targets until it reloads. Fix direction: one change event per write from every path, which is item 5
of `WRITE-CONTRACT` (plan §4.1); a narrower fix on `dev` emits the storage-socket event from the shared
`data-update` path. Evidence: [write-contract spec](../tenancy/write-contract-spec-2026-10-07.md) §1.5, §7 C4.

**Reclassified 2026-10-12 (maintainer): under question, not a defect to fix yet.** The AndroidAPS authors
indicate the v3-only emission may be intended, because API v3 validates what it accepts and v1 does not.
Against that, read on `dev` `fade2299`: v3 reads and v3 history already return records from every path
(BF-122), so the omission changes when AndroidAPS sees a v1 record, not whether [contradicted 2026-10-25 for websocket-mode AndroidAPS, below]; and the header of
`lib/api3/storageSocket.js` (from #4250, 2019) calls it a *"broadcaster of any storage change"*. Two things
settle it: a lab run of AndroidAPS NSClientV3 in websocket mode timing the arrival of a v1-written carb (never,
on reconnect, or after a reload interval), and the AndroidAPS authors' answer to whether the storage socket
announcing v1, socket and careportal writes would help or harm them. Until then the write contract does not
change the emissions (spec §6 Q6).

**Re-measured 2026-10-27** on `dev` `dcf20bfb` (session -4f, same lab, MongoDB 8.0.34): all 11 cells as in the
table below, so the seam slices and #8854 changed nothing here. The AndroidAPS cursor rule is unchanged on its
`dev` `22fb0eeac2` (read). The maintainer's 2026-10-27 framing: AndroidAPS receiving only API v3 writes
over the socket is intended by its authors, because API v1 accepts loosely typed records that v3 was meant to
eliminate. What remains is that the same record *is* delivered through catch-up history unless a v3 write in
that collection lands first. Delivery therefore depends on timing, not on a v3-only rule.

**Lab, 2026-10-25** (session f4's API v3 contract lane; `dev` `b29f1bf7`, Node v22.23.4, two real servers,
nightscout-connect 0.1.0 writing into one of them, MongoDB 8.0.34). The client follows AndroidAPS's websocket
mode as read from its source: subscribe; a catch-up history round on every (re)connect; no polling while the
socket is up; each pushed frame sets the collection's history cursor to that document's `srvModified`
(`ws/NsFrameHandler.kt:105-111`). AndroidAPS itself was not run.

| write path | socket up, 45 s | reconnect, no v3 write in that collection between | reconnect after a v3 write in that collection |
|---|---|---|---|
| v3 create (control) | received in 0.01–0.05 s | — | — |
| v1 (the careportal's path) | not received | received through catch-up history | **not received**; the record is in v3 history |
| main socket `dbAdd` | not received | received through catch-up history | **not received**; the record is in v3 history |
| nightscout-connect (in process) | not received | received through catch-up history | **not received** |

The pushed v3 frame moves the cursor past the earlier record's `srvModified`, and the catch-up round asks for
history after the cursor, so the earlier non-v3 record is delivered only by a full sync. On a site where the
master uploads through API v3, a websocket-mode follower can therefore miss careportal, v1-uploader and
connector records, not only receive them late; the 2026-10-12 line above is contradicted for that mode. The
question to the AndroidAPS developers is drafted (one combined note with BF-152's, not sent). No code change
yet (maintainer, 2026-10-25).

**Decided 2026-10-25 (maintainer, "plan C").** `/storage` stays v3-only for now. Records from the other write
paths will be announced on it only after write checks (log mode, `MOD-WRITE-VALIDATION`) cover every write
path, and then only records that pass the type checks; there is no unfiltered broadcast. The evidence is
session f4's AndroidAPS-side safety research, at mechanism level: records from the other paths already reach
AndroidAPS through history; some of them cannot be decoded by AndroidAPS; and a pushed frame that AndroidAPS
3.4.2.6 cannot decode is expected to end the app process (read-derived, not run). The note to the AndroidAPS
developers is now drafted as a public issue and a private report; neither is sent. Queue state: blocked on
that coverage; the filter and path-naming details are still open for decision.

### BF-165 · a treatment re-send matched by its fallback key is answered without `_id`

**Reproduced 2026-10-07**, both refs: matrix cells `treatments v1 resend-identity` and `treatments inproc
resend-identity` answer `200` with one document carrying no `_id`; the `data-update` document lacks it too,
and `cache.js` keeps only documents with `_id` (read). **Consumer, read, not run:** NightscoutKit stores
`"NA"` when the reply has no `_id`, and skips a later `PUT`/`DELETE` for that id, so Loop cannot later edit or
delete the retried entry on the site. Fix direction: answer with the stored record (its `_id` and
`identifier`), which is the identical-re-send rule proposed in the
[write-contract spec](../tenancy/write-contract-spec-2026-10-07.md) §3. Evidence: §7 C3.

### BF-166 · a profile re-sent with its own `_id` answers 500

**Reproduced 2026-10-07**, both refs: `profile v1 resend-hex` answers HTTP 500 and `profile inproc resend-hex`
raises a duplicate-key error; nothing is stored twice. BF-116 fixed the same shape for devicestatus (200, nothing
written). Evidence: [write-contract spec](../tenancy/write-contract-spec-2026-10-07.md) §7 C7.

### BF-167 · devicestatus `remove()`'s filter is not pinned by any test

**Reproduced 2026-10-07** on `dev` `43289dde`: with two matching records, one soft-deleted,
`tools/lab/seam-propagation/ds-remove-softdeleted.js` reports `deletedCount` 2; swapping `stored_query_for` for
`query_for` in `remove()` gives 1, and the full suite stays 3564/0. The fix is test-only: assert that `remove()`
deletes soft-deleted records too. Evidence: [seam propagation rehearsal](../../60-research/tenancy/seam-propagation-rehearsal-2026-10-07.md) §7 C3.

### BF-169 · API v3's swagger says clients must not supply `identifier`; the server keeps one

**Reproduced 2026-10-17** at module level on `v15.0.8` `92d08342` and `dev` `fade2299`: `resolveIdentifier` from
`lib/api3/shared/operationTools.js`, given a document with `identifier: "client-supplied-0001"`, keeps it and calls
`console.warn` once; given the same document without one, it sets the UUID v5 that `calculateIdentifier` returns.
Create's validation (`generic/create/validate.js:19`) requires only a non-empty string. Not run over HTTP.
`lib/api3/doc/` and `README.md` at `fade2299` do not repeat the sentence. Fix: in both swagger files, say the
server computes an identifier from `device`, `date` and `eventType` when the client sends none and keeps one the
client sends; keep the immutability note. Documentation only.

### BF-170 · API v3 stores a client's 24-hex body `_id` as a string

**Mechanism.** API v3 create (`lib/api3/generic/create/operation.js:35-37` at `v15.0.8` `92d08342` and `dev`
`fade2299`) purifies the body, parses the date and resolves `identifier`, then either replaces a matched record or
inserts (`:55`). `insert.js` adds server dates and `subject` and calls `col.storage.insertOne(doc)`;
`mongoCollection/modify.js:12-21` passes the document to MongoDB's `insertOne` unchanged. No step reads `_id`, so a
24-hex body `_id` is stored as that string, in the case it was sent. v3 addresses records by `identifier` and never
returns `_id`, so a v3 client sees nothing wrong.

**Reproduction.** `tools/lab/record-identity` ([results 2026-10-18](../../../tools/lab/record-identity/results/record-identity-2026-10-18.md)),
cases "v3 treatments POST: 24-hex _id in body, no identifier" and "v3 treatments POST: identifier + 24-hex _id in
body": `201`, stored `n=1 [_id:string=sent …]` on both builds. The write-contract matrix
(`tools/qc/results/write-contract-matrix/`, `v15.0.8-92d08342.json` and `dev-43289dde.json`) has the same for
entries, treatments, devicestatus, profile and food: `<col> v3 resend-hex` stores `str`, `<col> v3 resend-upper`
stores `STR` (upper-case string).

**15.0.8 against `dev`.** The write is the same on both. What differs is v1 afterwards, and that is **read, not
measured**: on 15.0.8 `find[_id]=<hex>` becomes an ObjectId equality (`lib/server/query.js:95-123`, `131-134`), so it
misses the string record, as the by-id routes that convert with `ObjectID()` do (the BF-99 to BF-102 pattern; the
lab's "devicestatus v1 GET find[_id]=<hex>" case measures that miss on 15.0.8 for a string stored by v1). On `dev`,
`matchEitherForm` (`lib/server/object-id-forms.js:108-113`) widens that equality to the ObjectId, the lower-case hex
and the spelling asked, so v1 finds the record, except an upper-case string asked for in lower case (the module's
stated limit). On `dev` this is the one HTTP path that still creates string `_id`s; the module's header says
upper-case ones exist only from older releases.

**Reach.** Low. No client in the corpus sends `_id` to API v3 (write-contract note §7, C1). The Loop reply's rule 1
says a client-created ObjectId `_id` holds over API v1 only; on v3 a client uses `identifier`.

**Fix direction, options, not decided.** (a) v3 create converts a 24-hex body `_id` to the ObjectId it names, as v1
does on `dev` since #8758 (`object-id-forms.toStoredId`); natural in the one storage-level rule of
`OID-STORAGE-HELPER`. (b) v3 refuses a body `_id` with 400, as the field is not part of its contract. (c) v3 drops a
body `_id` and lets MongoDB assign one. (a) keeps every stored byte except the `_id` type and case; (b) refuses an
input that answers 201 today. Either way, C2 of the same note (a `{"$oid": …}` body `_id` answers 500) is the same
code path.


### BF-171 · a bearer token whose subject was deleted stops the server — **merged 2026-10-20** (PR #8815)

**Mechanism.** A JWT is signed with the key `lib/server/enclave.js:30` reads from
`node_modules/.cache/_ns_cache/randomString`, written at install or bundle time, so a restart keeps it and a
rebuild replaces it; tokens live 8 h (`:59`). The JWT carries the subject's access token. `authorization.resolve`
(`lib/authorization/index.js` on `v15.0.8` `92d08342`; `dev` `fade2299` in brackets) verifies the JWT, and
whenever it verifies, counts the request as a success and returns what `resolveAccessToken` returns (`:202-206`;
`:207-211`). `resolveAccessToken` returns `null` when no stored subject has that access token (`:231`; `:255`).
Every caller then reads `.shiros` from that `null`: API v1's `isPermitted` (`:260`; `:284`), the websocket
`authorize` handler (`lib/server/websocket.js:135`; `:142`), the alarm socket subscribe
(`lib/api3/alarmSocket.js:131-132`; `:233-234`) and `verifyauth` and `adminnotifies` through `resolveWithRequest`.
The throw happens inside the `async` `resolve` (or the `async` `check`), so it is an unhandled rejection, which
stops the process on Node 15 and later. API v3 checks the result before reading it and answers 403.

**Why it loops.** Boot loads the subjects before the server listens (`lib/server/bootevent.js` `setupAuthorization`,
then `lib/server/server.js` `listen`), so a restart comes up cleanly. A client that keeps its JWT (followers'
apps poll every few minutes) sends it again and the server stops again. The client cannot get a new token,
because its subject is gone, so the loop ends when the token expires (at most 8 h after it was issued), when the
client is stopped, or when a rebuild replaces the signing key.

**Two triggers.** The database is dropped or restored without its subjects, then the server restarts without a
rebuild (issue #8225); or an admin deletes a subject, that is, revokes a token, while the server runs. The second
needs nothing unusual.

**Reproduced 2026-10-20** on a dedicated MongoDB 7.0.43 container, Node 24.15.0, `AUTH_DEFAULT_ROLES=denied`
(the probe is held outside version control):

| build | API v1 request with the token | after a restart, 3 times | websocket `authorize` | API v3 |
|---|---|---|---|---|
| `v15.0.8` `92d08342` | server exits | exits each time | not run | 403 |
| `dev` `fade2299` | server exits | exits each time | server exits | 403 |
| #8815 `93a74ce5` | 401, server up | 401 each time | refused, server up | 401 |

Each exit logs `TypeError: Cannot read properties of null (reading 'shiros')` from `isPermitted`. #8815's three
tests in `tests/api.security.test.js`, copied onto `fade2299`, fail there (two time out, one fails its
assertion) and pass on `93a74ce5` (19 passing).

**Since when.** Read, not run: before #6596 (`7fe8e321`, 2020-12-11, first released in 14.1.0 on 2021-01-06)
`resolve` handed a missing subject to its callback as an error, and `isPermitted` read the shiros of
`resolveSubjectAndPermissions`, an empty list, so the request fell back to the default roles. 14.0.7's lockfile
no longer installs, so it was not run. From 14.1.0 the defect is present in every release; on Node 12 and 14,
the supported runtimes then, an unhandled rejection only warns, so the request hung instead of stopping the
server. 15.0.0 (2023-10-18) supports Node 16, and `dev` requires Node 20 or later.

**Fix.** #8815: `resolve` accepts the token only when `resolveAccessToken` finds a subject; otherwise it takes the
existing failed-credential path (the failed-request delay for that address, the "Failed authentication" admin
notification, `'All validation failed'` and `{}`), so callers get the same answer as for a wrong token. API v3
answers 401 instead of 403 for such a token. Not done there, and not needed for the fix: a guard in each caller
against a result without `shiros`, and wording in the admin notification for a token whose subject is gone.

### BF-172 · the Bolus Wizard Preview mixes profile units with display units — **merged 2026-10-25** (PR #8819), known issue of 15.0.9

**Mechanism.** `boluswizardpreview.calc` (`lib/plugins/boluswizardpreview.js`, identical on `v15.0.8` `92d08342`
and `dev` `4bca2ac2`) takes the last reading scaled to the site's display units (`sbx.lastScaledSGV()`,
`:153`) and subtracts `iob * profile.getSensitivity()` (`:167`), then compares the outcome with
`getHighBGTarget()` and `getLowBGTarget()` and divides by `getSensitivity()` (`:178-197`). The profile
functions return the values as the profile stores them, in the profile's own `units`; nothing in the plugin
converts them. When the two units are the same, as on most sites, the arithmetic is right. When they differ, the
sensitivity and targets are off by the mg/dL↔mmol/L factor (18.0156), so the estimate, the "aiming at" target
line (`:304`), the target line (`:252`) and the BWP warning, whose high-target test (`:89`) uses the same
unconverted target, are wrong.

**Reproduced 2026-10-21**, in the plugin's own unit harness (`tests/boluswizardpreview.test.js`, which runs the
real plugin, sandbox and profile functions), Node 24.15.0, not in a browser: #8819's new test, copied onto each
tree, sets an mmol/L profile (sensitivity 3, targets 5 to 7) on an mg/dL site with a 250 mg/dL reading and
1.0 U on board.

| tree | estimate | test |
|---|---|---|
| `v15.0.8` `92d08342` | 80 U | fails (expected 1.29 U ± 0.01) |
| `dev` `4bca2ac2` | 80 U | fails (expected 1.29 U ± 0.01) |
| `dev` `4bca2ac2` with #8819's `boluswizardpreview.js` | 1.29 U | passes (14 passing) |

The reverse case (an mg/dL profile on an mmol/L site) was read, not run.

**Since when.** Read, not run: the plugin has never converted profile units; it is not a 15.0.9 regression.
BF-124 (#8801, tooltip BG) and BF-138 (#8777, `/pebble`) fixed the same kind of unit mix elsewhere.

**Disposition.** Known issue of 15.0.9 by the maintainer's decision of 2026-10-21; #8819 converts the
sensitivity and both targets to the display units before use, as `lib/plugins/basalprofile.js` does for
sensitivity. It is based on `fade2299` and needs `dev` merged in before it lands.

**Since when, by history (added 2026-10-21).** The plugin arrived in 0.8.0 (`c298320d`, 2015-05-24);
profiles gained `units` later in the same release (`26a0d40c`, 2015-07-13, `getUnits`). The plugin
was written when the profile's values were the site's units and was never changed when the label
arrived. The same kind of mix was fixed one consumer at a time in `basalprofile.js` (#5102, 2019),
`lastEnacted.bg` (`a4e05a16`, 2024), the treatment tooltip (BF-124) and `/pebble` (BF-138); the
Careportal Bolus Wizard has it still (BF-173).

**Review notes on #8819 at `18319a9f` (read, and run where stated).**

- `getUnits(sbx.time)` passes a time where `getUnits` takes a profile name. Today the name is ignored
  (BF-174), so it has no effect. With BF-174's fix the number is not a name in the store and falls back
  to the active profile, so #8819's test still passes: run 2026-10-21 on a scratch merge of
  `bf/profile-spec-honoured`, `bf/boluscalc-profile-units` and #8819 on `dev` `4bca2ac2`, 266 passing
  across the profile, bolus calculator, Careportal, BWP, IOB, COB and plugin suites. Dropping the
  argument is clearer.
- Converted values are not rounded, so the pop-up would show a target such as `90.078` and a
  sensitivity such as `-54.0468 mg/dl/U`. `basalprofile.js` and BF-173's fix round to 1 mg/dl or
  0.1 mmol/L.
- The reverse case (an mg/dl profile on an mmol/L site) has no test.
- It fixes one of the two calculators; BF-173 is the other. The boundary these three share is the
  subject of the [glucose units design note](../platform/glucose-units-at-the-profile-boundary-2026-10-21.md).

### BF-173 · the Careportal Bolus Wizard mixes profile units with display units — **merged 2026-10-25** (PR #8825), a known issue of 15.0.9

**Mechanism.** `boluscalc.gatherBoluscalcData` (`lib/client/boluscalc.js`) loads
`getLowBGTarget`, `getHighBGTarget` and `getSensitivity` for the chosen profile (`:361-372`) and uses
them against `record.bg`, which is in the display units: the sensor reading is scaled by
`client.utils.scaleMgdl` (`:71`) and a typed value is taken as entered. The correction is
`(bg - target) / isf` (`:409-420`). When the profile's `units` differ from `client.settings.units`
(each viewer's setting, starting from the site's `DISPLAY_UNITS`) the targets and sensitivity are off
by the mg/dl to mmol/L factor. The result is shown as the suggested insulin and saved in the
`Bolus Wizard` treatment with the values used.

**Reproduced 2026-10-21** in the headless client (`tests/fixtures/headless.js`, which loads the
webpack bundle built from the tree under test, jsdom, Node 24.15.0; not a browser). Each tree's bundle
was built from its own source; a first run that used another tree's bundle through a shared
`node_modules` was discarded. Display units set on the client, a 250 mg/dl reading, no IOB, no carbs:

| display units | profile | BG entered | `v15.0.8` `92d08342` | `dev` `4bca2ac2` | `dev` + fix `ee0cc4f7` | right answer |
|---|---|---|---|---|---|---|
| mg/dl | mg/dl, sens 54, 90–126 | 250 | 2.30 U | 2.30 U | 2.30 U | 2.30 U |
| mmol | mmol, sens 3, 5–7 | 13.9 | 2.30 U | 2.30 U | 2.30 U | 2.30 U |
| mg/dl | mmol, sens 3, 5–7 | 250 | **81 U** | **81 U** | 2.30 U | 2.29 U |
| mmol | mg/dl, sens 54, 90–126 | 13.9 | **−1.41 U** | **−1.41 U** | 2.30 U | 2.30 U |

The fix converts to the display units and rounds to 1 mg/dl or 0.1 mmol/L, as `basalprofile.js`
does and as the values are shown, so the mmol/L-profile case gives 2.30 U (sensitivity 54, target 126)
where the unrounded arithmetic gives 2.29 U.

**Since when.** The calculator arrived in 0.9.0 (`71b09361`, `d0cb934e`, 2015) and has never
converted units (`git log -S MMOL_TO_MGDL -- lib/client/boluscalc.js` finds only the fix).

**Fix.** `bf/boluscalc-profile-units` `ee0cc4f7`, one commit on `dev` `4bca2ac2` (+11 in
`boluscalc.js`; 4 tests added to `tests/careportal.test.js`, which already hosts the calculator's
tests and its headless setup; a separate headless test file breaks the next headless suite in the same
mocha process). Break-it: on a bundle without the fix the two mismatch tests fail (`expected 3 to be
54`, `expected 54 to be approximately 3`) and the two same-unit controls pass. 257 passing across the
profile, bolus calculator, Careportal, BWP, basal profile, IOB, COB, plugins, profile editor, units,
sandbox, Loop and OpenAPS suites. Not pushed; worktree `externals/work/crm-bf173`.

### BF-174 · the bolus calculator's profile picker is ignored — **merged 2026-10-25** (PR #8826), a known issue of 15.0.9

**Mechanism.** `profile.getCurrentProfile(time, spec_profile)` (`lib/profilefunctions.js:200-220` on
`dev` `4bca2ac2`) takes the profile from `activeProfileToTime(time)` and uses `spec_profile` only in
its cache key. `getValueByTime`, and so `getSensitivity`, `getCarbRatio`, the targets and `getDIA`,
and `getUnits`, all go through it. The bolus calculator passes the picker's value as `spec_profile`
(`lib/client/boluscalc.js:347-367`, and to `iob.calcTotal` and `cob.cobTotal`), saves it as
`record.profile`, and gets the active profile's values whichever profile was chosen. No other caller
passes a name.

**Since when.** 0.9.0 (`d0cb934e`, 2015-10-30) read `spec_profile || activeProfileToTime(time)`.
#5572 (`802d9868`, 2020-06-12) returned `spec_profile` itself, the name rather than the profile;
#5729 (`7283560e`, 2020-07-02, "Fix for boluscalc issue") removed that branch. Both are first in
14.0.0. Read from history, not run on those releases.

**Reproduced 2026-10-21** in the headless client, as BF-173: two profiles in the store (`Default`
sensitivity 54, carb ratio 10; `Other` 27 and 5), `Other` chosen. On `v15.0.8` `92d08342` and
`dev` `4bca2ac2` the record says `profile: 'Other'` with `isf: 54`; with the fix, `isf: 27`, `ic: 5`
and a correction of 4.59 U.

**Fix.** `bf/profile-spec-honoured` `292f909a`, one commit on `dev` `4bca2ac2` (+5/−1 in
`profilefunctions.js`; `tests/profile.spec-profile.test.js`, 5 tests; 2 tests in
`tests/careportal.test.js`). A string that names a store entry is used; anything else, including a
name not in the store and a number, gives the active profile as before. Break-its: without the fix
the named-profile unit test fails (`expected 54 to be 1.5`) and the picker test fails
(`expected 54 to be 27`); the controls pass. 260 passing across the same suites as BF-173. Not pushed;
worktree `externals/work/crm-bf174`.

**Effect of the fix, read.** `getValueByTime` skips the CircadianPercentageProfile and AndroidAPS
profile-switch adjustments whenever `spec_profile` is set, and the bolus calculator always sets it, so
the calculator already uses the unadjusted profile today; the fix does not change that. Whether the
calculator should apply an active switch's percentage is a separate question, not run.


### BF-175 · temp targets converted from mmol/L only on an exact `'mmol'` — **closed 2026-10-25**, not a defect

**Mechanism.** `ddata.processTreatments` converts temp targets with `convertTempTargetTreatmentUnites`
(`lib/data/ddata.js:455-485` on `dev` `04d435eb`). It converts `targetTop` and `targetBottom` from mmol/L
to mg/dL when `t.units == 'mmol'` (`:466`), an exact comparison, so a record whose units are spelled
`mmol/L` takes the other path. That path converts any record with a target below 20, whatever its units
say, and marks it mg/dL. A temp target in mmol/L is below 20 in practice, so the fallback reaches the same
result. The same comparison is at `:320` on `v15.0.8` `92d08342`.

**Status.** Read, not run. Found 2026-10-21 next to BF-157, which has the same exact comparison in the chart
and report and is fixed on `bf/treatment-bubble-units` `a9c6b3d1`; that branch does not change `ddata.js`.
Whether any record escapes both the comparison and the fallback is not established, so the queue item
`BFQ-175` is `unsettled`.

**Measured 2026-10-25, closed as not a defect.** On `dev` `b29f1bf7` (Node v22.23.4, in process, no
MongoDB), 51 temp targets through `ddata.processTreatments`, by unit spelling:

| units sent | targets | result |
|---|---|---|
| `mmol` | any pair, including 20 and above | correct |
| `mmol/L`, `mmol/l`, `MMOL` | either target below 20 | correct, through the below-20 fallback (`:478`) |
| `mmol/L`, `mmol/l`, `MMOL` | both 20 or above (360 mg/dL and up) | **wrong**: left unconverted (6 cases) |
| `mg/dl`, `mg/dL` | both 20 or above | correct |
| `mg/dl`, `mg/dL` | either below 20 | **wrong**: multiplied by 18.016 (8 cases) |
| none | any | ambiguous by construction; below 20 is read as mmol/L |

The run's table (`before.md`) marks 14 of the 51 wrong; the lane's hand-back summary said 12.

**Which clients write temp targets, by reading.** AndroidAPS sends `"mg/dl"` within 72–180.16; Trio sends no
units, in mg/dL, or mmol/L values below 20 that the fallback converts correctly; nightguard sends `"mg/dl"`; the
careportal sends `mmol` or `mg/dl` and caps targets at 18 mmol/L. Loop, xDrip+ and nightscout-connect write no
temp targets. No client produces a wrong row. The converted value is read only by the chart's temp-target bars
and tooltip (`lib/client/renderer.js:477`, `:328-334`); no plugin reads it. The careportal flow showed a
separate defect, a double conversion when a hidden BG value is left filled: BF-180.

### BF-176 · `axios` is only a devDependency and `lodash` is undeclared, so a production install of `dev` (cut 1 merged) stops at boot with `IMPORT_CONFIG` — **merged 2026-10-25** (PR #8834), pre-release

**Mechanism.** `augmentSettings` in `lib/server/bootevent.js` runs `require('axios')` only when
`IMPORT_CONFIG` is set (`:140` on `v15.0.9` `c6a0d8ed` and `dev` `04d435eb`, `:114` on cut 1 `806ff2f0`).
`package.json` lists `axios` only under `devDependencies` on all three. Production installs keep only
runtime dependencies: the Dockerfile runs `npm ci --cache /tmp/empty-cache --omit=optional --force` and
then `npm prune --omit=dev --omit=optional`; `bin/azure-deploy.sh` runs `npm install --production`.
On `v15.0.9` and `dev`, `minimed-connect-to-nightscout` (and its `axios-cookiejar-support`) depend on
`axios`, so npm hoists that copy to `node_modules/axios` (0.34.0, by the `overrides` pin) and the
lockfile does not mark it dev. `nightscout-connect`'s own `axios` 1.20.0 is nested under its directory
and cannot be found from `lib/server`. Cut 1 removes the MiniMed bridge; its lockfile marks
`node_modules/axios` `dev: true`, and `npm ls axios --omit=dev` shows only the nested 1.20.0.

**Reproduced 2026-10-22** (Node 24.15.0, npm 11.12.1, MongoDB 7.0.43 in a container, a fresh test
database per arm, a generated `API_SECRET`, `NODE_ENV=production`; `IMPORT_CONFIG` pointed at a local
HTTP server that served `{"settings":{"customTitle":…,"theme":"colors"},"extendedSettings":{…}}`; the
effect read from `/api/v1/status.json`):

| tree | install | `IMPORT_CONFIG` | exit | boot log | imported settings |
|---|---|---|---|---|---|
| `v15.0.9` `c6a0d8ed` | `npm ci --omit=dev` | unset | running | `Listening on port …` | n/a (defaults) |
| `v15.0.9` | `npm ci --omit=dev` | set | running | `Getting settings from …`, `extending settings with { customTitle: …, theme: 'colors' }` | applied |
| `v15.0.9` | Dockerfile's two commands | set | running | as above | applied |
| `v15.0.9` | full `npm ci` (control) | set | running | as above | applied |
| `v15.0.9`, `node_modules/axios` moved aside by hand | `npm ci --omit=dev` | set | 1 | `Executing augmentSettings`, then `Error: Cannot find module 'axios'` from `bootevent.js:140` | — |
| cut 1 `806ff2f0` | `npm ci --omit=dev` | unset | running | `Listening on port …` | n/a |
| cut 1 | `npm ci --omit=dev` | set | **1** | `Error: Cannot find module 'axios'` from `bootevent.js:114` | — |
| cut 1 | Dockerfile's two commands | set | **1** | same | — |
| cut 1 | full `npm ci` (control) | set | running | `extending settings with …` | applied |
| cut 1 with `axios` moved to `dependencies` | `npm ci --omit=dev` | set | running | `extending settings with …` | applied |
| fix branch `43ed462a` (on `dev`) | `npm ci --omit=dev` | unset / set | running | `Listening on port …` / `extending settings with …` | n/a / applied |

The failure is a crash, not a silent skip: the `require` is outside the promise chain whose `catch`
records a boot error. `dev` `04d435eb` differs from `v15.0.9` in `package.json` and the lockfile only by
the version string, so it was not re-run. The hand-removed arm shows what the crash looks like on 15.0.9;
it is not a state any 15.0.9 install reaches.

**Fix.** Local branch `bf/axios-runtime-dependency` `43ed462a` on `dev` `04d435eb` (not pushed). Route,
2026-10-22: its own PR to `dev`, which #8828 takes in its next catch-up merge of `dev`. `axios` moves to
`dependencies` at `^0.34.0`; `lodash` is declared as exactly `4.18.1`, the version the existing `overrides`
entry pins (a caret range fails `npm install` with `EOVERRIDE`, and the override stays as it is). The lockfile
changes its root lists and one flag: npm marks `node_modules/@types/tough-cookie` `"dev": true` when it
recomputes the tree. That package is TypeScript declarations only (`index.d.ts`); its only dependents are the
root `devDependencies` and a `peerDependency` of `axios-cookiejar-support`, which npm does not follow under
the repository's `legacy-peer-deps=true`; cut 1's lockfile already carries the same flag. Five tests in
`tests/dependency-axios.test.js` check that every package `bootevent.js` loads, and `lodash` for
`lib/utils.js`, is under `dependencies`; two fail on the axios-only commit without `lodash`, and the axios
ones fail on `04d435eb`. Full suite 3574/4/0 (baseline 3569/4/0). With `npm ci --omit=dev` on `43ed462a`,
`IMPORT_CONFIG` boots and applies the imported settings, and `npm ls --omit=dev` lists `axios@0.34.0` and
`lodash@4.18.1` at the top level. The branch conflicts with `806ff2f0` in `package.json` and
`package-lock.json`; on cut 1 the move also drops the `dev` flag from `node_modules/axios` and
`node_modules/proxy-from-env`.

**lodash, measured.** Undeclared on `v15.0.9`, `dev` and `806ff2f0`. `npm ls lodash --omit=dev`: on `v15.0.9`
it comes through `@parse/node-apn` → `jsonwebtoken`, `minimed-connect-to-nightscout` and `node-cache`; on
`806ff2f0` through `jsonwebtoken` and `node-cache`. Nothing fails from it today; the declaration keeps it in a
production install if those packages drop it.

**Gate.** `tools/queue/gates/runtime-requires-declared.js` scans every literal `require` in server code
(`server.js`, `bin/*.js`, `lib/**` except the browser-only `lib/client`, `lib/report` and `lib/report_plugins`)
and requires each package to be under `dependencies`. `webpack-dev-middleware` and `webpack-hot-middleware` are
allowed only inside `lib/server/app.js`'s `NODE_ENV === 'development'` block. On `v15.0.9`, `dev` and
`806ff2f0` it reports `axios` and `lodash`, nothing else; on the fix branch 45 checked, 0 failing. Its control
also appends a stray `require('webpack-hot-middleware')` outside that block and the gate goes red. Cut 2
(`d660e272`) moved `axios` independently, found by its `tools/validate-pruned-runtime.js`; the gate still
reports `lodash` there, and `webpack` as a devDependency required inside the development block
(`lib/server/app.js:340`), which is for cut 2's catch-up.

**2026-10-25: reproduced on `dev` `eb72a1d3`**, after #8828 merged before the fix (Node 24.22.1, npm 11.19.1,
MongoDB 7.0.43; the BF-176 session's run). With `IMPORT_CONFIG` set, the Dockerfile's install commands and
`npm ci --omit=dev` both exit 1 with `Cannot find module 'axios'` at `bootevent.js:114`; unset, both boot; full
`npm ci` with it set boots and applies the imported settings. `dev`'s push CI (run 40211895500) published the
`dev` Docker image, so the image carries it; no release does. The fix branch `bf/axios-runtime-dependency` is
`f3d73f43` (`43ed462a` plus a merge of `eb72a1d3`; 0 behind, 2 ahead, 3 files; PR #8834 to `dev`, opened 2026-10-25): every arm boots
with the imported settings applied. Tests with `TZ=UTC`: the branch 3384/3/0, `dev` 3379/3/0;
`tests/dependency-axios.test.js` 30 passing on the branch, 4 failing with `dev`'s `package.json`. The gate on
`eb72a1d3`: 41 checked, 2 failing (`axios`, `lodash`); on the branch 0 failing.

### BF-177 · a glucose distribution report test depends on the machine's time zone — **merged 2026-10-25** (PR #8838), test only

**Seen 2026-10-25** by the dependency refresh session on `dev` `eb72a1d3` (Node 24.22.1, npm 11.19.1,
MongoDB 7.0.43): `npm test` is 3378 passing / 3 pending / 1 failing in America/Los_Angeles, and the
failure is `glucosedistribution report includes the first selected interval when earlier hours are
excluded`, "expected '213.5' to be '117.5'"; with `TZ=UTC` it passes (3379/3/0 on `dev` in the BF-176
session's UTC run). The case was added by `ba5f7f4b` ("test(reports): cover distribution counts and
statistics"), the head commit of #8812 (cpruijsen, issue 7659, merged 2026-10-25 as `bb56989c`).

**Mechanism, read.** The test makes 288 readings five minutes apart from `2025-01-01T00:00:00Z` with
values 100 to 387 and selects only hour 1. The report keeps a reading when
`enabledHours[profile.applyTimezone(moment(r.displayTime)).hour()]` is set
(`lib/report_plugins/glucosedistribution.js:251-252`). The test's client stub defines
`applyTimezone(value)` as `moment(value)`, which takes the machine's local zone. In UTC, hour 1 holds
readings 12 to 23 (values 112 to 123, mean 117.5); at UTC−8 it holds readings 108 to 119 (values 208 to
219, mean 213.5), which is the failing value.

**The report, read-derived.** `lib/profilefunctions.js` `applyTimezone` converts to the profile's time
zone (`mom.tz(tz)`, or `utcOffset` for a fixed offset) and returns the moment unchanged when the profile
has none, so the hour filter follows the profile's zone, or the viewer's browser zone without one. That
is the intended reading of "filter by hours"; no wrong number in the report itself was found. Not run
in a browser.

**Fix, UNVERIFIED.** Test only: build the readings at local times (for example from `moment('2025-01-01T00:00')`),
or make the stub apply a fixed zone (`moment.utc(value)` or `moment(value).utcOffset(0)`), and run the file
under two `TZ` values. Queue `BFQ-177`.

**Merged 2026-10-25** through #8838 (`89d19b5b`; merge `2bc298b9`). The case's stand-in is now a UTC
profile, and two new cases run the report with the real `lib/profilefunctions.js` and a named profile
zone: America/Los_Angeles gives 213.5 (the original failure's number) and Pacific/Auckland 249.5. The
file passes, 8 cases, under `TZ=UTC`, America/Los_Angeles, Pacific/Auckland and Asia/Kolkata; with the
old stand-in the original case fails in the three non-UTC zones, and with the report reading the hour
in UTC both new cases fail in every zone (the PR's runs). That **verifies by running it** that the
report applies the profile's zone and only the test was wrong; the read-derived paragraph above stands
confirmed. A profile with no time zone (the browser's zone) is not exercised.

### BF-178 · the legacy reports browser test hangs in hosted CI, almost always Firefox — open, cause not found, test only

**Seen 2026-10-25** in the GitHub Actions history of `nightscout/cgm-remote-monitor`, while checking
why `dev`'s CI was red. In the 109 completed runs of "CI test and publish Docker image" created from
2026-10-18 (the first is 2026-10-19), browser jobs are 426 success, 19 failure, 17 cancelled: Firefox
18 of 150, WebKit 1 of 147, Chromium 0 of 148. Eleven of the Firefox failures are this case,
`legacy reports in a real browser` "should produce some html": `dev` `a20469dc` (three jobs),
`dev` `93f152bd`, `deps/16.0.0-security-refresh` `341b843a` (two), `wip/dev-security-fixes`
`be806a57` and `e0872924`, and `chore/retire-jsdom` `13507b38` (three, at the earlier 15-second
limit). The other seven Firefox failures are six browser-launch failures on one `chore/retire-jsdom` commit
(`76c73056`) and one hashauth "Target page, context or browser has been closed" (`15a84907`). The WebKit failure is this case too (`chore/retire-jsdom` `6a146a4c`, 2026-10-25,
15-second limit), with the same signature but on the refresh after a saved treatment edit
(`legacy-reports.test.js:173` there), not the third.

**What the failure is.** The case refreshes the report for 2015-08-08 to 2015-09-07 three times;
`idle` waits for `$.active === 0`, the Show button and an empty `#info`. In the failing jobs the first
two refreshes finish (about 6 s each, mostly rendering) and the third, the treatments tab
(`tests/browser/legacy-reports.test.js:149` on `a20469dc`, `:148` on `13507b38`; all eleven Firefox
failures), times out at 30 s with
`"active"` 1 to 12 and `#info` stuck on "Loading device status data of 2015-08-xx", `errors: []` and
`failures: []`. In seven sampled passing Firefox jobs the third refresh took 255–472 ms, and in
four sampled Chromium and WebKit jobs 313–343 ms. So the requests stop; they are not slow. `12154df9` ("test: allow
bounded Firefox month-report completion", 2026-10-25) raised the wait from 15 to 30 s on the reading
that Firefox was still making progress; failures continued at 30 s.

**Ruled out by running** (local, `dev` `2bc298b9`, Node 24.15.0, Playwright 1.63.0, Firefox build
1543, 16 cores). No failure in 51 Firefox runs: 15 of the case alone; 18 six at a time (the first two
refreshes slowed to 10–13 s, the third stayed under 0.6 s); 15 with the fixture server's
`keepAliveTimeout` set to 1, 3, 5, 6 and 7 s; three full Firefox browser suites in parallel (457
passing each). A per-refresh count of requests reaching the fixture server is the same in Firefox and
Chromium on every refresh (treatments 35, entries 31, devicestatus 31, profiles 3), so the browser's
HTTP cache is not answering any of them. Not tried: the hosted runner's Playwright Noble container
image itself.

**A fixture defect found on the way, reproduced.** Every page request goes through `withPage`'s
`context.route` handler, which calls `route.fetch({timeout: 5000})` and then `route.fulfill`. If the
handler throws, Playwright rethrows from its route event listener and nothing aborts or continues the
route, so the request stays pending in the page and no failure is recorded anywhere. Planting one
unanswered device-status response on the third refresh produces exactly the hosted signature
(`active` 1, `#info` stuck, no errors, no failures) in Firefox and Chromium. That does not show the
hosted hang is a fixture timeout; it shows the current diagnostics cannot tell.

**Instrumentation, local, not pushed.** `test/browser-request-stage-trace` `99627097` over `dev`
`2bc298b9` (in `externals/cgm-remote-monitor-official`): `withPage` records each unfinished request's
last stage (issued, routed, fetched, fulfilled) and route and browser request errors, and returns them
as `traffic()`; the legacy report fixture records server requests without a finished response; a
completion timeout's message carries all three. A throwing route handler now records the error and
aborts the request, so the page sees a failure. Red control: with the planted unanswered response the
message names the request, stage `routed`, "route.fetch: Timeout 5000ms exceeded", and the same request
as unanswered by the server (4 of 5 planted runs exactly so; one run instead reported several requests
failed with `NS_ERROR_FAILURE` and none unanswered, not explained). Without the plant: Firefox and
Chromium full browser suites 457 passing each; WebKit not run locally (host libraries missing).
`docs/test-specs/browser-tests.md` gains the account above. **The next hosted failure will say whether
the stuck requests never reached the route handler, stalled in `route.fetch`, or were fulfilled and
never delivered.**

**Fix, UNVERIFIED.** None until the trace names a stage. Raising the wait again is not a fix. Queue
`BFQ-178`; the branch belongs in a test-themed PR (the test tier PR #8839, or the next test hygiene
PR), not one of its own.
### BF-179 · `postinstall` runs `webpack`, now a devDependency, so a production install of `dev` fails — merged 2026-10-26 (#8844), pre-release

**Mechanism.** `package.json:47` on `dev` `b29f1bf7`: `"postinstall": "webpack --mode production --config
webpack/webpack.config.js && npm run-script post-generate-keys"`, with no guard. Cut 2 (#8837) moved `webpack`
and its loaders from `dependencies` to `devDependencies`. An install that leaves out development packages
(`npm ci --omit=dev`, `npm install --production`, `NODE_ENV=production` or `NPM_CONFIG_PRODUCTION=true`) still
runs `postinstall`, and `webpack` is not installed. `v15.0.9` `c6a0d8ed` has the same script with `webpack` under
`dependencies`.

**Reproduced 2026-10-25** by session f4 (Node v22.23.4):

| tree | command | exit | output |
|---|---|---|---|
| `dev` `b29f1bf7` | `npm ci --omit=dev` | 127 | `sh: 1: webpack: not found` |
| `v15.0.9` `c6a0d8ed` (control) | `npm ci --omit=dev` | 0 | — |

**Reach, read.** The first-party `Dockerfile` (`npm ci --include=dev …` then `npm prune --omit=dev --omit=optional
--ignore-scripts`) and `bin/azure-deploy.sh` (`npm ci --include=dev`, then `npm prune --omit=dev --ignore-scripts`)
install development packages before the build, so they are not affected. Third-party guides and hosts that install
production-only are (defaults calendar, D4). Not in any release.

**Fix, UNVERIFIED.** Guard `postinstall` (skip the build when `webpack` is absent and a built bundle is present),
or ship the prebuilt bundle. Queue `BFQ-179`.

### BF-180 · a careportal temp target on an mmol/L site is converted twice when the hidden BG field holds a value — open, safety-relevant

**Mechanism.** On an mmol/L site the careportal's normalisation converts the temp target's `targetTop` and
`targetBottom` to mg/dL (`lib/client-core/careportal/normalize-treatment.js:66-70`), but the record still carries the
site's units, `mmol` (`lib/client/careportal.js:321`). The Temporary Target form hides the BG field; `filterInputs`
resets other hidden fields but not `#glucoseValue` (`careportal.js:145-161`), and `gatherData` reads it (`:305`).
The v1 `prepareData` removes `units` only when no glucose is given (`lib/server/treatments.js:566-570`). With a
leftover glucose the record is stored with mg/dL numbers labelled `mmol`, and `ddata.js:466` multiplies them by
18.016 again for the chart.

**Reproduced 2026-10-25 through the real functions, not in a browser** (`dev` `b29f1bf7`, Node v22.23.4, no
MongoDB; the careportal flow run by session f4's BF-175 lane):

| site | typed | BG field | posted (bottom, top, units) | stored | charted (`ddata`) |
|---|---|---|---|---|---|
| mmol/L | 5.5/5.5 | empty | 99.09, 99.09, `mmol` | 99.09, 99.09, units deleted | 99.09 mg/dL |
| mmol/L | 4,4/8 | empty | 79.27, 144.12, `mmol` | units deleted | 79.27/144.12 mg/dL |
| mg/dL | 80/140 | empty | 80, 140, `mg/dl` | units deleted | 80/140 mg/dL |
| mmol/L | 5.5/5.5 | 6.1 | 99.09, 99.09, `mmol` | 99.09, 99.09, **`mmol`** | **1785.09 mg/dL** |

**Consumers, read, not run.** AndroidAPS (`externals/AndroidAPS` `7e1d537d`) converts a treatment whose units are
`mmol` by ×18 (`core/nssdk/src/commonMain/kotlin/app/aaps/core/nssdk/localmodel/treatment/NSTreatment.kt`
`asMgdl`), giving about 1784 mg/dL here, and drops a temp target outside 72–180.16 mg/dL with only a debug log line
(`plugins/sync/src/commonMain/kotlin/app/aaps/plugins/sync/nsclientV3/NsIncomingDataProcessor.kt:172-179`). The
target the user entered in Nightscout never reaches AndroidAPS, and nothing on either side says so. Other clients
read the raw numbers with a `mmol` label. `v15.0.9` has the same code by reading.

**Fix.** Both options, on local branch `bf/16.0.0-client-alarms` `bb1ad38e` (head `b7bf55e8`, not pushed): the
careportal clears the hidden glucose field and labels converted targets `mg/dl`. **2026-10-25, later:** reproduced in a
real browser on `dev` `b29f1bf7` and on `v15.0.9` `c6a0d8ed` (1785.09 charted) by session f4's alarms lane; severity set
to medium (silently ignored by AndroidAPS, charted far off-scale). What other uploaders do with a refused write, if
Nightscout were to refuse such a record, is in the [upload-refusal note](../../60-research/remedial/upload-refusal-client-behaviour-2026-10-25.md). Queue `BFQ-180`.

### BF-181 · one future `srvModified` pins the shared write clock ahead, across restarts — open

**Mechanism.** `lib/server/srv-dates.js`: `next()` returns `max(Date.now(), last + 1)`; at boot `restore()` (BF-144's
fix, `a28fcecb`, in `v15.0.9`) seeds `last` from the largest numeric `srvModified` stored in entries, treatments,
devicestatus, profile, food and settings. One stored value in the future therefore lifts every later write to just
above it. Those writes are future-stamped too, so deleting the first record does not release the pin; only removing
every future-stamped record does. On `dev` every live entries write path replaces or refuses a client-sent
`srvModified` (BF-95's 2026-10-25 note), but `v15.0.8` stores one sent on a v1 entries POST verbatim, so an upgraded
database can already hold one.

**Reproduced 2026-10-25** (session f4's `srvModified` lane; `dev` `b29f1bf7` and `v15.0.8` `92d08342`, Node v22.23.4,
MongoDB 8.0.34, booted server, `AUTH_DEFAULT_ROLES=denied`):

| arm | result |
|---|---|
| `dev`: one record stored with `srvModified` +24 h | later writes stamped 86,400,000 ms ahead |
| `dev`: that record deleted, server restarted | later writes still ahead (the writes since carry the pin) |
| `v15.0.8`: v1 entries POST with a client `srvModified` of 2100-01-01 | stored verbatim |
| `dev` booted on that database | new writes stamped at 2100-01-01 |

**Not measured.** The effect on API v3 history cursors (AndroidAPS takes the largest `srvModified` it received as its
cursor), treatments and devicestatus written by 15.0.8, a `v15.0.9` boot on such a database, and a real clock step.
Also seen, not filed: API v3 read and search report `srvModified = date` for a record stored without one, and
`/lastModified` for entries reports the newest of `srvModified` and `date`, so a future-dated reading shows as the
future. No fix prescribed. Queue `BFQ-181`.

### BF-182 · on cut 3 (driver 7), boot against MongoDB 4.2 or older retries forever — merged 2026-10-26 (#8844), pre-release

**Mechanism.** Cut 3 moves the MongoDB Node driver from 5.9.2 to 7 (`package.json` `^7.6.0`; 7.7.0 on
`wip/cut3-onto-16.0.0`), whose minimum server is 4.4. Against an older server, server selection fails with a
`MongoServerSelectionError` whose message says the server "requires at least 9 (MongoDB 4.4)".
`isRetryableConnectionError` (`lib/storage/mongo-storage.js:48`) returns true for every
`MongoServerSelectionError` that is not an authentication failure, so boot backs off and retries without end. The
HTTP server never listens and no boot error page is shown; the host log repeats the retry line. Kind (b).

**Reproduced 2026-10-25** (session f4's defaults-calendar lane, entry C3-2; probe `driver-floor.js` and `init()`):

| code | server | result |
|---|---|---|
| `wip/cut3-onto-16.0.0` `72c156fb`, driver 7.7.0, `mongo-storage.js` `init()` | `mongo:4.2` (4.2.24) | not resolved after 45 s, still retrying |
| same | `mongo:4.4` (4.4.24) | connected in 28 ms |
| `dev`, driver 5.9.2 | 4.2.24 | connected in 32 ms |

The maintainer asked for confirmation that compatibility with MongoDB 3.6 to 4.4 holds. The driver × server matrix
([MongoDB server matrix](../../60-research/modernization/mongodb-server-compat-matrix-2026-10-25.md)) answers it: driver 7.7.0 refuses 3.6.23, 4.0.28 and 4.2.24; 4.4.24 to 8.0.34 boot and pass the
integration tier. Not on `dev` and not in any release.

**Fix.** `-f8`'s cut 3 agent is adding a fatal boot-error path: `wip/cut3-onto-16.0.0` `99fa8b1e` ("BF-182: stop
retrying at boot when the driver refuses the MongoDB server", `lib/storage/mongo-storage.js` and
`tests/mongo-storage.retry.test.js`), local, not pushed, not checked by this entry. Queue `BFQ-182`.

### BF-183 · the API v3 storage socket logs the supplied credential on a failed authorization — merged 2026-10-26 (#8847)

**Mechanism.** `lib/api3/storageSocket.js` `subscribe`: when `resolveAccessToken` fails it logs the `accessToken`
from the subscribe message (`:63`), and when the message carries no token it logs the whole message (`:76`). The
server log then holds the credential a client sent, valid or not. `lib/api3/alarmSocket.js` has the same two paths
and redacts them on `dev`; cut 4 changes the lines in `alarmSocket.js` only. Same code in `storageSocket.js` on
`dev` `b29f1bf7` and `v15.0.9` `c6a0d8ed`.

**Status.** Reproduced live and fixed 2026-10-25 on local branch `bf/183-storage-socket-log-redaction` `f6704b8a`
(for cut 4): the alarm socket's redacted wording; `tests/api3.storage-logging.test.js`. Severity low: reading it needs
access to the host's logs. Queue `BFQ-183`.

### BF-184 · API v3 `/status` reports only wildcard permissions — open

**Mechanism.** `lib/api3/specific/status.js` builds `apiPermissions` with `for (let col in cols)` (`:43`), which
iterates the keys of the collections map, and `permsForCol` checks `'api:' + col.colName + ':<verb>'` (`:17-31`).
`colName` of a key string is `undefined`, so each check is against `api:undefined:<verb>`, which only a wildcard
permission matches. The same loop is on `v15.0.9` and `v15.0.8`.

**Reproduced 2026-10-25** on `dev` `b29f1bf7` by session f4's API v3 contract lane (in-process, the API v3 test
fixture, three tokens):

| token's permissions | `apiPermissions` |
|---|---|
| `api:treatments:read` only | `{}` |
| `api:*:read` | `r` for every collection |
| `api:*:*` | `crud` for every collection |

**Reach, read.** AndroidAPS does not rely on it for settings rights (`NSAndroidClientImpl.withSettingsRights`).
Severity low. Fix, **UNVERIFIED**: iterate the map's values, or use the key as the collection name. Queue `BFQ-184`.

### BF-186 · API v3 logs a whole record when a client's `identifier` differs from the computed one — merged 2026-10-26 (#8845)

**Mechanism.** `lib/api3/shared/operationTools.js` `resolveIdentifier`, `:126-127` on `dev` `b29f1bf7` (`:119-120` on
`v15.0.9`): when the client's `identifier` is not the UUID v5 the server would compute, it logs a warning with both and
then `console.log(doc)`, the whole record. Since BF-169's wording, sending one's own `identifier` is the documented path,
so every such write puts health values into the server log. Found by session f4's identity lane, read and seen in the
test output. **Fix** `b34f6703` on `bf/16.0.0-record-identity`, in PR #8845 to `dev`. Queue `BFQ-186`.

### BF-187 · an over-long entries pattern segment answers 500 — open

**Mechanism.** BF-151's guard on `/api/v1/times`, `/api/v1/times/echo` and `/api/v1/slice` parses the segment with
`braces.parse` before counting the patterns it expands to. `braces` refuses input over its own maximum length with a
`SyntaxError`, which nothing catches before the error handler, so the reply is 500. A malformed request should get 400.
Reproduced on `dev` code; `v15.0.9` has the same guard by reading. Mechanism only in this repository, because the routes
are covered by a private advisory (BF-161). Queue `BFQ-187`.

### BF-188 · no client bundle, unexplained boot exit — open

**Mechanism.** `lib/server/app.js` resolves the bundle directory with `require.resolve` (`resolvePath`, `:19`) while
creating the app (`:362` on `dev` `b29f1bf7`). If the bundle was never built, boot ends with
`Error: Cannot find module '/node_modules/.cache/_ns_cache/public'` and a stack through `bootevent.js`. Reproduced by
session f4's cut-fixes lane on `bf/179-omit-dev-install` `1cf70838`. A clearer boot error would name the bundle and the
build command; BF-179's fix already stops such an install at `postinstall` with a message. Queue `BFQ-188`.

### BF-189 · `tests/security.test.js` fails depending on file order — open, test only

In the 38-file selection `test:affected --since official/dev --depth 4` (the BF-183 lane), two API_SECRET cases fail with
`expected 401 to be 'ok'` (`tests/security.test.js:110`), with the BF-183 change and with `dev`'s file alike; the file
passes alone. The test that leaves the state behind is not identified. Queue `BFQ-189`.

### BF-190 · an alarm on a page without a current reading cannot be silenced — merged 2026-10-26 (#8842)

**Mechanism.** `lib/client/index.js` `clearCurrentSGV` (`:656` on `dev` `b29f1bf7`) removes the `alarming urgent
warning` classes on every redraw (at least every 15 s and on new data) when there is no current reading. The alarm
sound loops on, but the BG button opens the silence menu only while the page is alarming. Measured with BF-92's
presentation change: `alarming: false, playing: 1`. On `v15.0.9` (read): a page whose latest reading is more than 15
minutes old. **Fix** on local branch `bf/16.0.0-client-alarms` `5fb199b3`: the classes stay while an alarm is in
progress; `stopAlarm` is the only path that removes them. Queue `BFQ-190`.

### BF-191 · a stored treatment can stop the server process — open, mechanism only

**Mechanism.** A record stored with an unexpected field type through a write path that does not check types can stop the server process, and the stored record keeps doing so after a restart until it is removed. Writing it needs a credential with treatment write access. Found 2026-10-25 by session f4's AndroidAPS-safety lane; reproduced on `dev` `b29f1bf7` and `v15.0.9` `c6a0d8ed`. Severity: availability, high (persistent), needs a credential. **Status.** Open; fix in
preparation on a local branch, to ship in 16.0.0 (maintainer decision 2026-10-25), through the maintainer's private
advisory process. 2026-10-25: a second record kind of the same class was found and is covered by the same fix; the fix is prepared on a local branch (private) and API v1's refusal of such a record will answer 400 with its message instead of 500 (maintainer decision 2026-10-25). 2026-10-25: the fix also refuses such values on write for the second record kind, and tolerates on read a related field that working sites may hold (maintainer decision). **DISCLOSURE:** live on `v15.0.9`, so this entry describes the mechanism only, as for BF-72; the
reproduction is held outside version control. Queue `BFQ-191`.


### BF-192 · the populated reports browser test measured a drawn report — merged 2026-10-26 (#8843), test-measurement blind spot

**What failed.** `tests/browser/page-populated.test.js` "initializes populated reports and bounds retained V8 heap"
loads the reports page with data and compares the V8 heap it retains with a ceiling. On `dev` `428b20b7` it failed:
"reports: retained heap ~6.19 MB exceeds 4850000" (session f4's lanes, Node 22.23.4: 6192136 and 6189568 bytes;
session -f8, Node 24.22.1: `b29f1bf7` ~4.45 MB, `428b20b7` ~6.20 MB, cut 3 `12d1f645` ~5.94 MB, cut 4 `99b6f68b`
likewise). Browser CI ran zero tests from #8839 until the runner fix `e767ce4e` in #8843, which is why `dev`'s CI
did not show it.

**Corrected 2026-10-25 (session -b7): not a product regression.** Since #8542 the reports page draws its first
report (AGP plus seven daily charts, 576 readings) as soon as the profile loads, so the populated test measured a
drawn report, not an empty form. Measured, before #8542 → after: loaded 4.43 → 6.19 MB; after one Show
9.24 → 7.18 MB; after five Shows 9.93 → 7.46 MB. **Fix** `0a33b7c7`, folded into PR #8843 by the maintainer and
pending his push: the test waits for the first report (an svg under `#pluginchartplaceholders` and an empty
`#info`), and the reports ceiling goes 4,850,000 → 6,800,000 bytes = 1.097 × the maximum of 7 samples
(6,181,516–6,197,116), recorded in `docs/test-specs/page-bundles.md`. **Open note:** both revisions grow slowly
with repeated Shows (~170 KB per run before, ~70 KB per run after). Queue `BFQ-192`.

### BF-193 · the realtime socket and other write paths log every record written through them — merged 2026-10-27 (#8856), reproduced by its test

**Mechanism.** `lib/server/websocket.js` logs `LOG_WS + '<handler> client ID: '`, the socket client id and the whole
`data` argument at the top of the `dbUpdate` (`:368`), `dbUpdateUnset` (`:440`), `dbAdd` (`:508`) and `dbRemove`
(`:827`) handlers on `dev` `47723cda`, before the collection or permission checks. Every record a client writes over the
socket therefore reaches the server log with its health values. The same lines are on `v15.0.9` (`:816` for
`dbRemove`). Found 2026-10-26 by a read-only compatibility audit. It is the socket's counterpart of BF-186, which #8845
fixed for API v3. Other lines that log whole records on `dev` `47723cda`: the socket's two `Got results` lines and nine
refusal lines; the v1 treatments `POST` (`lib/api/treatments/index.js:146`) and `PUT`; `Profile saved`
(`lib/api/profile/index.js`); `Activity measure saved` (`lib/api/activity/index.js`); `lib/server/profile.js`'s save
error; `lib/data/treatmenttocurve.js`; `lib/profilefunctions.js`; and the `treatmentnotify` and `loop` plugins.

**Decided 2026-10-26 (maintainer): debug-gated payload logging through one gate.** The gate is the existing
`DEBUG_LOGGING` (`env.debug.logging`), with no new setting. The summary (operation, collection, client, record
reference, and `eventType` or the item count) is always logged; the record only with `DEBUG_LOGGING` on. Refusal lines
may come from an unauthenticated caller, so they are bounded and redacted.

**Fixed 2026-10-26** on branch `bf/16.0.0-log-privacy` `8ae43eb4`, one commit on `dev` `47723cda`, in draft PR #8856
to `dev` (opened 2026-10-26 by the maintainer, head `8ae43eb4`). Every site above logs through `recordForLog` in `lib/server/log-privacy.js`, beside `urlForLog` and
`errorForLog`; plugins and the profile conversion read the same setting from the sandbox. With `DEBUG_LOGGING` on, a
refusal line's payload has credential-named fields replaced and credential values redacted, and the line is bounded to
8192 characters, as `errorForLog` does. The README's `DEBUG_LOGGING` entry says debug logs then contain health data.
Runs on the branch (Node 22.23.4): `npm test` 4289 passing, 1 failing, 3 pending, where the failure is environmental
(`tests/development-watch.test.js`, `ENOSPC` on file watchers); `npm run test:all` 4617 / 1 / 3, the same failure. The
new test fails 6 of 7 cases with the source reverted. A trial merge with #8854 `fa22d573` is clean. Log lines change text,
so anything parsing `WS: dbAdd client ID:` or `Treatment saved` sees the summary format.

**Open follow-up, read-derived, not filed as an id.** Storage error lines that log whole MongoDB error objects
(`lib/server/treatments.js:173`, `:284` and `:452`, `lib/server/entries.js:208` on `dev` `47723cda`) may include the
document that failed to write. Not covered by the branch; unverified. Queue `BFQ-193`.

### BF-194 · API v1 drops the units of a temp target with no glucose value — merged 2026-10-27 (#8872), reproduced

**Mechanism.** API v1's `prepareData` (`lib/server/treatments.js:639-643` on `dev` `47723cda`, `:566-570` on
`v15.0.9`) deletes `glucose`, `glucoseType` and `units` when `glucose` is 0 or not a number. A Temporary Target carries
no glucose, so its `units` is removed before `WRITE_VALIDATION` (#8841) checks it. Its targets keep the numbers sent, so
targets sent in mmol/L are stored as bare numbers that read as mg/dL. **Reproduced 2026-10-26** by the client replay in
the [16.0.0 integration record](rc-16.0.0-integration-record.md) R15: a v1 Temporary Target with `units` `mmol/L` and
6.0 is stored with `units` undefined on `v15.0.9` and on `dev` under every `WRITE_VALIDATION` mode; an `mmol` batch item
with mg/dL numbers is stored under `reject` for the same reason. BF-180, the careportal case, goes through the same
lines. The fix needs a maintainer decision (keep, convert or refuse). Queue `BFQ-194`.

**Fixed 2026-10-27** on local branch `bf/16.0.0-tt-units` as `7b74110c` ("Store a Temporary Target in mg/dL, labelled
mg/dl, on every write path (BF-194)"), one commit on `dev` `ca1652d6`, merged with `dev` `dcf20bfb` as `355b4f14` and opened as PR #8872 to `dev` on 2026-10-27, **merged** the same day as `db3b9e4e` (23:45Z). Decided 2026-10-27 (maintainer):
convert and always label. One helper, `lib/treatmentTargetUnits.js`, runs after each path's `WRITE_VALIDATION` step on
API v1 POST and PUT and the in-process calls (through `prepareData`), API v3 POST, PUT and PATCH, and the socket's
`dbAdd` and `dbUpdate`. Targets labelled `mmol` or `mmol/L` are multiplied by `MMOL_TO_MGDL` unless one is above 30;
unlabelled targets are converted when one is below 20, the rule `lib/data/ddata.js` applies at read time; the label is
then `mg/dl` (the server's canonical spelling and AAPS's exact `GlucoseUnit.MGDL` text). Stored records are not
migrated. Red control: the new tests over `ca1652d6`'s `lib/` fail 45, each a value or label left unconverted.
`npm test` 4750 passing, 0 failing, 3 pending; `test:all` exit 0 (Node v22.23.4, MongoDB 7.0).

### BF-195 · a stale profile is pushed over the socket after a profile re-send — merged 2026-10-27 (#8859), reproduced

**Mechanism.** When a profile is re-sent and merged into a stored one, `lib/server/profile.js` emits `data-received`
(`:171` on `dev` `47723cda`, `:90` on `v15.0.9`) before the merge write has finished. The data reload that the event
triggers can therefore read the profile as it was, and the socket's `dataUpdate` carries that old profile to connected
pages and followers; the stored profile is correct, and the next update corrects what they show. **Reproduced
2026-10-26** by the Q1b study, 2 of 2 runs on `dev` `47723cda` and on lab branch `lab/q1b-null-removes` `63c33a0e`: a socket client received the earlier
profile after a re-send. `v15.0.9` by reading. Fix direction, **UNVERIFIED**: emit the event once the write has completed.
It lands with the Q1b change (a `null` in an update removes the field) on branch `bf/16.0.0-null-removes`, in progress.

**Fixed 2026-10-26** on branch `bf/16.0.0-null-removes` as `1bdce62c` ("Announce a profile write after it finishes, not
when it starts"), in draft PR #8859 to `dev` (opened 2026-10-26 by the maintainer, head `fc170a4c`; five commits over
`dev` `47723cda`: `ID-SIMPLE-MATCH` `8d0f9a22`, Q1b `913d0895`, this fix `1bdce62c`, the merge `cf2a2a67` and the
devicestatus `identifier` rule `fc170a4c`). The profile path emits `data-received` once the write has completed.
Measured by session -66: `npm test` 4375 passing, 0 failing, 3 pending and `test:all` 4703 passing, 0 failing, 3 pending (re-run on `fc170a4c` 2026-10-26 on Node 22.23.4 and MongoDB 5.0; the first run, before push, had 1 environmental failure, `tests/development-watch.test.js` `ENOSPC` on the host's file-watcher limit). Queue `BFQ-195`.

### BF-196 · API v1 `/notifications/ack` refuses with 500, not 401 — open, reproduced

**Mechanism.** `ctx.authorization.isPermitted('notifications:*:ack')` refuses a caller by calling
`res.sendJSONStatus` (`lib/authorization/index.js:294`). The notifications router
(`lib/api/notifications-api.js`) is an `express.Router` that never installs `wares.sendJSONStatus`,
so the refusal throws `TypeError: res.sendJSONStatus is not a function` and the error handler answers
500. The refusal holds: the handler does not run and nothing is acknowledged. **Reproduced 2026-10-26**
by the route audit for cgm-remote-monitor PR #8858 on its branch `d46ef808` (`dev` `c08cbe03` plus
documents), with `AUTH_DEFAULT_ROLES=denied` and `readable`: no credential → 500, API secret → 200.
`v15.0.9` by reading (`:24`, same router). PR #8858's API v1 document states the 500 as it is. Fix
direction, **UNVERIFIED**: install `wares.sendJSONStatus` on the router. Queue `BFQ-196`.

### BF-197 · API v1 `/echo/{storage}` answers 500 for an unknown storage name — open, reproduced

**Mechanism.** `echo_query` (`lib/api/entries/index.js`, `:368-382` on `d46ef808`, `:437-451` on
`v15.0.9`) builds its answer from `ctx[storage].query_for(query)` with no check that `ctx[storage]`
is a storage layer, so `/api/v1/echo/notastore` throws a `TypeError` and is answered 500. The route
needs read access and returns only the query it would run. **Reproduced 2026-10-26** on `d46ef808`
with the API secret; `v15.0.9` by reading. Fix direction, **UNVERIFIED**: answer 404 for a name that
is not a storage layer. Queue `BFQ-196`.

### BF-198 · API v1 delete-by-id for profile, food and activity ignores storage errors — open, read

**Mechanism.** `DELETE /api/v1/profile/{id}` calls `ctx.profile.remove(id, function ( ) { res.json({ }); })`
(`lib/api/profile/index.js:193-194` on `d46ef808`, `:176-177` on `v15.0.9`): the callback takes no
error argument, so a failed delete is answered 200 `{}`. `lib/api/food/index.js:117-118` and
`lib/api/activity/index.js:114-115` follow the same pattern. Found 2026-10-26 by the route audit for PR #8858;
read, not run, because it needs a storage fault. Fix direction, **UNVERIFIED**: pass the error on with
`next(err)`, as the treatments and entries deletes do (`lib/api/treatments/index.js:173-177`). Queue `BFQ-196`.

### BF-199 · the README's API v1 default read window says two days; the server reads four — open, reproduced

**Mechanism.** `lib/server/query.js:46-49` sets `opts.deltaAgo = TWO_DAYS * 2` when a query has no
date filter, so API v1 reads (and deletes without a date filter) cover four days. The README's
*Nightscout API* section says "the most recent 10 values from the last 2 days" (`README.md:220` on
`d46ef808`, `:210` on `v15.0.9`). **Reproduced 2026-10-26** on `d46ef808`: the echo query shows
`$gte` now − 345,600,000 ms. BF-71's detail measures the same default from the tenancy side.
PR #8858's API v1 document says four days; the README sentence is outside that PR. Queue `BFQ-196`.


### BF-200 · on `dev`, an unusable time on API v2's data-snapshot route stops the process — merged 2026-10-27 (#8868)

**Mechanism.** `/api/v2/ddata/at/:at` turns `at` into a date with moment and hands it to
`dataloader.update` without a check (`lib/data/endpoints.js:56-60` on `dev` `2dc0c1bc`). A value moment
cannot parse becomes an Invalid Date, `ddata.lastUpdated` becomes NaN, and each loader's
`new Date(...).toISOString()` throws; a time at the edge of the Date range does the same through the
profile-switch loader's 372-day look-back. On `v15.0.9` the first throw happens while the request
handler is still running, Express answers 500, and `async.parallel` starts no further task. On `dev`,
`lib/utils/callback-tasks.js` (from `26d0908a`, 2026-09-06) has already advanced its cursor when a task
throws, so the next storage callback starts `loadProfileSwitchTreatments`, whose throw at
`lib/data/dataloader.js:346` nothing catches, and the process exits. The only path that brings a
caller-supplied time to the loader is this route; `bootevent.js:375` passes `Date.now()`.
**Reproduced 2026-10-27** on `dev` `2dc0c1bc`, `feat/storage-writes` `38b910d7` and `v15.0.9`
`c6a0d8ed` (not affected: 500, process alive). Fix on `bf/16.0.0-ddata-at-crash` `434c0157`:
the route answers 400 for an unparseable time, and `update()` reports an error before changing ddata
or querying when the time or its look-back is outside the Date range; responses for valid times are
byte-identical (four times compared on one seeded database). Removing either half fails its tests.
Follow-up, **UNVERIFIED**: make `callback-tasks.parallel` stop starting tasks after a synchronous
throw, as `async` did.

### BF-201 · nodemon watches nearly the whole repository — merged 2026-10-27 (#8866), developer tooling only

**What happened.** `package.json`'s `nodemonConfig` ignored `tests/*`, `node_modules/*` and `bin/*` and watched everything
else: 1,502 inotify watches at `dev` `2dc0c1bc`. On 2026-10-26 `tests/development-watch.test.js` failed with `ENOSPC:
System limit for number of file watchers reached`, the per-user Linux watch limit rather than disk space. The
maintainer raised the machine's limit and asked for development tooling to use fewer watches.

**Fix** in PR #8866 as `5d9f84b5` (from #8867, merged into #8866 as `7a96b912`; prepared as `426d2835` off `dev` `2dc0c1bc`): nodemon watches `lib`,
`views`, `translations`, `webpack` and `package.json` (385 watches). The server reads the last three at startup
(`lib/server/server.js` loads the localization, `lib/server/app.js` requires the webpack configuration, `lib/server/env.js`
reads `package.json`). `static/` is left out: it is served as files, and in development webpack-dev-middleware rebuilds
the client bundle inside the running server. The watch probe's fixture gains `views`, `translations` and `docs` files;
the test fails at `docs/unlisted.js` with the previous configuration. `npm test` 4483 passing, 0 failing, 3 pending (Node 22.23.4,
MongoDB 8.0.34). Queue `BFQ-201`.

### BF-202 · CI's MongoDB 8.0 jobs fail on runners with Linux 6.19 or newer — mitigation merged 2026-10-27 (#8866), CI only

**What happens.** MongoDB 8.0 refuses to start on Linux 6.19 and newer ([SERVER-121912](https://jira.mongodb.org/browse/SERVER-121912),
no fix version; the issue is in MongoDB's memory allocator). GitHub's hosted runners are moving to that kernel one host
at a time, so a MongoDB 8.0 job fails when it lands on one, and the same job passes on a re-run that lands elsewhere.
Without a readiness check every database test then timed out in its before-all hook: #8866's run 40532337252 took 47
minutes to report 212 failing. #8867's run 40557880084 printed MongoDB's own refusal through the new wait step, while
the 8.0.29 job in the same run started.

**Diagnosis aid.** PR #8866 carries `tools/wait-for-mongodb.js`, which fails within about 90 s with the container log,
and prints the runner's kernel on success and failure (`e0cfbd0c`). On run 40569101512 both 8.0 jobs ran on
`7.0.0-1017-azure` and refused to start, 8.0.29 included, so holding an older 8.0 patch would mean going back to about
8.0.4; the 5.0 and 6.0 jobs on `6.17.0-1022-azure` passed. `ubuntu-24.04` image 20261026.354 moves its kernel from 6.17
to 7.0; `ubuntu-22.04` is on 6.8.

**Mitigation** in PR #8866 as `f6884342`: the MongoDB 8.0 jobs run on `ubuntu-22.04`. On run 40569981396 both passed
on `6.8.0-1064-azure`. Revisit when the runners' kernel reaches 7.0.14 (MongoDB lifts its refusal there), when MongoDB
supports 6.19 and newer, or before GitHub retires `ubuntu-22.04`. MongoDB documents no flag that bypasses the check.
MongoDB 5.0 and 6.0 jobs are not affected. Operators running
MongoDB 8.0 on such a kernel meet the same MongoDB defect, independently of Nightscout. Queue `BFQ-202`.

### BF-203 · an editor watches every sibling worktree without a jsconfig.json — merged 2026-10-27 (#8871), developer tooling only

**What happens.** An editor's TypeScript server, opening a file from a `cgm-remote-monitor` checkout that has no
`jsconfig.json`, puts it in an inferred project at the workspace root. When that checkout sits inside a larger
workspace (here the alignment repo, with many worktrees under `externals/work/`), the project watches all of it:
450,689 inotify watches and 1.4 GB, measured with tsserver 5.9.3 started with `--useInferredProjectPerProjectRoot`,
JavaScript enabled for inferred projects and the workspace as project root. The per-user limit was 65,536 (raised
to 524,288 on 2026-10-26), so one editor could exhaust it.

**Fix** in PR #8871 (`tooling/jsconfig-watch-scope` `f28d40bb`): an 8-line `jsconfig.json` (module `commonjs`,
target `es2022`, `checkJs` false; `exclude` `node_modules`, `coverage`, `.nyc_output`, `tmp`). The same probe: 2,007
watches and 358 MB. `exclude` only, so new folders are covered. Nothing the server, build or tests read changes. The
editor-side companion of BF-201. Queue `BFQ-203`.

### BF-204 · API v2's data-snapshot route returns the live 48 hours, not data framed at the requested time — merged 2026-10-28 (#8873), reproduced

**Mechanism.** The route reloads data framed at the requested time, but the reload goes through the shared
in-memory cache: the framed results are merged into the live cache and the whole cache is returned. The
cache keeps 48 hours measured from the current time, so the answer is the live window, and framed results
older than that window are dropped. **Reproduced 2026-10-27** on `dev` `db3b9e4e` by session -65's ST-VIEWS
census (MongoDB 7.0.43, synthetic fixture, clean cache). `v15.0.9` has the same shape by reading. Distinct from
BF-200 (an unusable time stopping the process), which is fixed. Fix direction, **UNVERIFIED**: a framed
snapshot reads into its own structure rather than the shared cache; ST-VIEWS' bounded views are the natural
home. Evidence: `docs/60-research/platform/st-views-census-2026-10-27.md` §4 item 1 (branch `lab/views-census`).

### BF-205 · same-timestamp records are ordered differently between in-memory loads — merged 2026-10-28 (#8873), reproduced

**Mechanism.** The loader runs its queries in parallel and appends results as each finishes; the sort by
`mills` is stable, so records with equal `mills` keep the finish order, which varies. **Reproduced** by the
ST-VIEWS census: a Sensor Start and a Meal Bolus with equal `mills` swapped between loads. **Read-derived, not
reproduced:** `processDurations` keeps the first record per `mills`, so which of two same-time duration
records (temp basal, temp target, profile switch) from different queries survives could vary between loads.
Fix direction, **UNVERIFIED**: a total order (for example `mills`, then a stable key). Evidence: census §4
item 2.

### BF-206 · a device IOB without a timestamp is dated now — merged 2026-10-28 (#8873), reproduced

**Mechanism.** `iob.fromDeviceStatus` dates an OpenAPS or Loop IOB by its `timestamp` field, and an absent
field becomes the current time, so the record passes the 30-minute recency check whatever the device
status's own `created_at` says. **Reproduced** as nondeterminism on a corpus fixture (the IOB time differs
by milliseconds between two loads). *(Corrected 2026-10-27: the recency check uses
the device status's own time, so an old status cannot pass as current. What does happen, reproduced by a unit
test: within the 30-minute window an untimestamped IOB, dated now, sorts as newest and wins over a newer
timestamped one, for OpenAPS and Loop. IOB feeds the bolus wizard preview (`bwp`) and its high-alarm snooze.)* **On a real payload shape (2026-10-28):** #8873's CI failed on the captured AndroidAPS IOB pill
golden (`tests/client-core/pill-goldens.test.js`, outside `npm test`'s glob). Those device statuses, sanitised
from a real export, carry no IOB time, so on `dev` every IOB in the window is dated now, in array order, and the
pill shows the oldest recent status's IOB and basal instead of the newest. The committed golden had recorded
the bug; it is regenerated with the fix (`1c50c29a`). Current AndroidAPS source writes the time, so this affects
some uploads, not all. Fix direction,
**UNVERIFIED**: fall back to the device status's `created_at`. Evidence: census §4 item 5.

### BF-207 · sensor age keeps the earliest of a same-hour burst of Sensor Starts — merged 2026-10-28 (#8873), display only

**Mechanism.** `sensorage.js` walks the Sensor Start (and related) events and replaces the one it holds only
when the new event's whole-hour age is strictly smaller. Events within the same whole hour have equal ages,
so the first one found, the earliest, stays. **Observed** on a corpus fixture by session -65's ST-VIEWS census:
four Sensor Starts within 9 s, earliest kept; the emitted alarms were identical on every fixture. *(Corrected 2026-10-27: the
read-derived claim that a burst crossing a whole-hour boundary would move the `sage` WARN and URGENT alarms was
wrong. Across the boundary the newer start already wins, with the smaller age; within one hour every start has
the same whole-hour age, which the alarms use. The defect is display only: the shown date, notes and minute
fractions.)* **Intended behaviour (maintainer, 2026-10-27, decided in session
-65 and relayed): the newest Sensor Start is the correct one.** ST-VIEWS' bounded view therefore differs from
today's resident value here by design. Fix direction, **UNVERIFIED**: prefer the newer event on equal whole-hour
age. Alarm path: any fix is checked against the alarm fixtures. Evidence: census §4 item 4.

**BF-204 to BF-207, merged 2026-10-28** to `dev` as `e1f7ac41` (#8873, head `1c50c29a`); built 2026-10-27 on branch `bf/16.0.0-views-data` (session -65; `6b47afa9`,
`df95900f`, `675560ab`, `80a414c7` on `dev` `db3b9e4e`; `npm test` 4759/0/3 against `dev`'s 4750, as reported by
-65; the four new test files re-run by session -4f: 39 passing on the branch, 7 failing with `lib/` at `db3b9e4e`).
Corrections from running the fixes: BF-205's duration consequence and BF-206's newest-wins consequence are now
reproduced by unit tests; BF-206's recency check uses the device status's own time, so an old status cannot pass
as current; BF-207's alarm consequence was wrong, and it is display only.

### BF-208 · an API v1 delete by a non-hex id can answer 200 without removing anything — open, measured

**Measured 2026-10-27** on `dev` `db3b9e4e` by the write-contract matrix's new forms (`harddelete-custom`,
`harddelete-num`; records written straight to MongoDB with a custom string or numeric `_id`, then deleted
through each path). On API v1, **entries** answers 200 with a delete count for both, emits a removal reload,
and the record stays: the path segment is read as an entries query, not an `_id` (read). **Treatments** with
a numeric `_id` answers 200, emits a removal for that id, and the record stays; a custom string id is
deleted. Devicestatus, profile, food and activity answer 400. API v3's permanent delete answers 404 for a
numeric `_id`. The socket's `dbRemove` and in-process removes delete both forms. Exposure: the API paths the
client survey covers do not create such ids; imports and scripts can. Fix direction, **UNVERIFIED**: a delete
that matched nothing answers as not found, and emits nothing. Related: BF-198.

### BF-212 · a chart-drag split leaves two records with one client identity, and a re-send can overwrite one — open, reproduced on `dev`

**Reproduced 2026-10-29** on `dev` `e1f7ac41` with synthetic data, by a local probe that replays the socket
messages the chart sends for "Move insulin" (crm `probe/split-ident-2026-10-29` `95570d41`). The original
record loses the moved field through `dbUpdateUnset`, and the new half is stored through `dbAdd` from
`splitRecord`'s copy, which keeps every client identity field except `NSCLIENT_ID`. Two effects:

- **Shared identity.** Two stored records carry one `syncIdentifier` or `identifier`. API v3 reads and
  deduplication by `identifier` resolve to the new half; a v1 upsert by `identifier` replaces the original
  and replies with the new half's `_id`, so the reply names a record other than the one written.
- **Double count on re-upload.** A client that still holds the original re-uploads it in full; the upload
  matches the original and writes the moved insulin back, while the new half also holds it. The chart and
  its IOB then count that insulin twice.
- **Overwrite of a shared-identifier record [M].** Measured by session -4f's write-contract matrix
  extension (QC-MATRIX-IDF, pin `tools/qc/results/write-contract-matrix/dev-e1f7ac41-idfirst.json`,
  `dev` `e1f7ac41`), with two stored treatments A and B sharing one `identifier`, B two minutes later
  with another amount. On API v1 and in-process, a re-send of B lands on A, the older `_id`: A is
  overwritten with B's body, so two records hold B's body and A's amount is lost. A re-send of A also
  lands on A. On API v3 the lookup picks B instead, and a re-send of A is refused with 400. The split
  is one way two records come to share an `identifier`.

Control: the same run with the copy stripped of `syncIdentifier`, `id`, `uuid` and `identifier` removes the
shared-identity effects and leaves the double count, so the two need separate fixes. Not run on `v15.0.9`,
where `splitRecord` is the same code (read). Fix direction, **UNVERIFIED**, from the maintainer's direction of
2026-10-29: a lossy edit of a record that carries a client identity asks for a manual confirmation. Related:
BF-103, BF-209.

### BF-217 · an override with no reservoir value throws in the pump plugin — merged to `dev` (#8880)

**Reproduced 2026-10-30** by `tests/pump-level-override.test.js` on `dev` `991b0654`: a non-Omnipod pump status
carrying `reservoir_level_override` with no reservoir value throws in `prepareData`; the plugin runner catches it,
and no pump pill or pump alarm appears while that status is the newest. Fixed in the BF-213 commit `0e5c25be`.

### BF-213 · the URGENT pump reservoir alarm is refused when the level comes from `reservoir_level_override` — merged to `dev` (#8880)

**Reproduced 2026-10-30** by the ST-VIEWS replay lab (crm `lab/views-replay` `b4762955`, local) on one corpus
export, on both the resident path and the bounded view, so it is not a view difference. The refusal is
reproduced; the cause is read from code: `prepareData` in `lib/plugins/pump.js` takes the level from
`reservoir_level_override` when the status carries no reservoir message and leaves `title` undefined, and
`requestNotify` refuses an incomplete request. Fix being built with a synthetic red control on
`bf/16.0.0-alarm-display`. Not run on `v15.0.9`.

### BF-214 · a device-status delete by query leaves its cache empty until the next heartbeat — merged to `dev` (#8880)

**Measured 2026-10-30** by session -7d's cache catch-up lab on `dev` `991b0654` (5 reps, about 56 s until
consistent with the lab's 120 s cadence; on a site the gap is what remains of the 60 s heartbeat unless another
write comes first, read). `lib/server/devicestatus.js` `remove()` emits `data-update` (op `remove`, no
changes) but no `data-received`, which the entries and treatments removes emit. A delete by `_id` names its
record and does not trigger it (read). Fix direction, **UNVERIFIED**: emit `data-received` as the other removes
do, keeping BF-211's per-collection flush. Related: BF-93, BF-195, BF-211.

### BF-215 · a numeric `identifier` on a v1 treatment answers 500 — open

**Measured 2026-10-30** by session -4f's QC-MATRIX-IDFMT cell `treatments v1 idfmt-number-single` on `dev`
`991b0654`: 500, nothing stored. Entries, device status, profile, food and activity store it; API v3 answers
400. Fixed in ID-FIRST-MATCH slice 2 (#8879) under the `WRITE_IDENTIFIER` setting.

### BF-216 · two apps sending the same placeholder `identifier` share one record — open

**Measured 2026-10-30** by the QC-MATRIX-IDFMT `*-twoapp` cells on `dev` `991b0654` (pin
`tools/qc/results/write-contract-matrix/dev-991b0654-idformat.json`): when the second write lands on API v1
or in-process, entries merge, a treatment overwrites the other app's, and a device status is answered 200 and
not stored. The socket keeps both, API v3 refuses the second with 400, and profile, food and activity keep
both. Fixed in ID-FIRST-MATCH slice 2 (#8879) with the placeholder list decided by the maintainer on
2026-10-30. Not run on `v15.0.9`.

### BF-228 · the deletion ceremony's ledger check admits two of six lifecycle tables — fixed on a preview branch, not pushed

**Mechanism.** `ready()` in `lib/tenant-lifecycle/ceremony.js` first checks that the ledger
namespace's `schema_migrations` equal the lifecycle candidate catalogue, then asks
`assertRelationInventory` to confirm the namespace holds exactly the expected relations. It passes
only `tenant_lifecycle_requests` and `tenant_lifecycle_ceremony`. The candidate's migrations 0003 and
0004 create four more tables in the same namespace (operation windows and restore control), so on a
namespace migrated with the whole catalogue the inventory finds relations it was not told about and
the ceremony refuses with `LIFECYCLE_RELATION_UNADMITTED`. The two checks together cannot both pass
once 0003/0004 exist.

**Reproduced 2026-11-10** by the MT-KEY-RETENTION lane: a native probe on base `dc795bd1` against
PostgreSQL 16 with the full candidate applied refused `requestDeletion` with
`LIFECYCLE_RELATION_UNADMITTED: lifecycle.tenant_lifecycle_operations`; the same probe on the lane
head `ed46cc43` is accepted. Reverting the fix on the lane head turns 20 unit and 5 native cases red
with the same code, and restoring it returns 31 and 6 passing.
[Evidence](../../../reports/tenancy/key-retention-2026-11-10/README.md).

**Why it was not seen.** The ceremony's unit tests run against a recording double of the database
that models only the two tables, and the native suites that applied the full catalogue did not call
the ceremony. The lane's native suite now does.

**Fix.** The readiness check takes `LEDGER_TABLES` from `lib/tenant-lifecycle/key-retention.js`,
which lists every table the candidate creates (including the new key-retention table from
migration 0005). Status: fixed on the lane branch and joined into the M6b candidate; it reaches #8898
when the maintainer pushes that candidate. Never in `dev` or a release, so operators are not
affected.

### BF-229 · owner revocation can remove the last usable owner — fixed on a preview branch, not pushed

**Mechanism.** On the owner-policy path, `remove()` in `lib/subject-admin/postgres.js` verifies that
the acting owner may revoke subjects (decision `owner-may-revoke-subjects`) and locks the target
subject. It never asks whether the target is the site's last usable owner. With one owner, a revoke
of that owner's subject succeeds; with two, each owner revoking the other locks a different row, so
both deletes commit and no usable owner remains.

**Reproduced 2026-11-10** by the M6b follow-ups lane on `b70ad83f` against PostgreSQL 16, in
`tests/owner-subject-policy.integration.test.js`: 23 passing, 2 failing (the last-owner delete
returned `200` where `409` was expected; the concurrent race ended `applied, applied`). The race is a
real interleaving: a holder connection takes `LOCK TABLE audit IN SHARE MODE` and the test waits
until `pg_stat_activity` shows both sessions blocked before releasing. With the fix: 25 passing,
0 failing. Removing the guard reproduces both failures; keeping the guard but removing the owner lock
fails only the race. [Evidence](../../../reports/tenancy/m6b-followups-2026-11-10/README.md).

**Fix.** Before locking the target, `remove()` locks every usable owner's subject in subject-id order
and refuses with `SUBJECT_ADMIN_LAST_OWNER` (HTTP 409) when the target is the only one. Revoking a
co-owner, or one's own subject while another owner remains, still works. The legacy writer (no
`ownerPolicy`) is unchanged; it is not reachable through any shipped composer and its handling is a
pending maintainer decision. Status: fixed on `codex/m6b-followups-20261110` `65657a62`, not yet
joined into a #8898 candidate. Never in `dev` or a release, so operators are not affected.

### BF-230 · the Compose restore driver fails inside the claim and leaves the tenant suspended — fixed on a preview branch, not pushed

**Mechanism.** Key retention (`ed46cc43`, joined into `b70ad83f`) made `restoreLogical` require the
retention ledger namespace and refuse `LIFECYCLE_RETENTION_LEDGER_REQUIRED` without it
(`lib/tenant-lifecycle/key-retention.js:109`). The Compose restore driver
(`deploy/multitenant/restore.js:111`) still calls `restoreLogical` without `ledgerNamespace`. The call
runs inside the maintenance controller's claim, after the tenant is suspended, so the refusal leaves the
tenant suspended, which is the controller's fail-safe for an incomplete restore. Passing the namespace
exposes a second gap: the deployment plan's `operator` identity holds no grant on
`tenant_lifecycle_key_retention`, and the restore fails `42501 permission denied` at the same point.

**Reproduced 2026-11-10** by the admin-lifecycle lane in its native suite on `9ef3ffa4` (base
`b70ad83f`; the lane's changes do not touch the driver or the operator grants), PostgreSQL 16. A probe
that passed the namespace and gave the operator a test-only `SELECT, UPDATE(phase, restored_at)` on that
table ran the logical restore of tenant A to `activated` with the admin role connected (replaced 1,
deleted 1; tenant B unchanged). The probe is evidence, not the fix.
[Evidence](../../../reports/tenancy/admin-lifecycle-2026-11-10/README.md).

**Why it was not seen.** The operation-window acceptance family ran on heads before key retention, and
the key-retention lane's native suites called the ceremony and destruction, not the Compose restore
driver.

**Fix.** The driver passes `ledgerNamespace: config.control.namespace` (`66655756`). The operator
identity gets the columns the two restore-path statements use and nothing else:
`SELECT(request_id, tenant_id, phase, retained_at, retain_until), UPDATE(phase, restored_at)` on
`tenant_lifecycle_key_retention` (`565a96aa`); it cannot read key names or references. Regression test:
the shipped `restore()` with the admin role connected reaches `activated` (replaced 1, deleted 1; A equals
its capture, B unchanged, retention record `restored`). Controls: driver without the namespace, grant
removed, and each of four grant columns removed, all refuse with the tenant left suspended. Status: fixed
on `codex/admin-lifecycle-20261110`, not yet joined into a #8898 candidate. Never in `dev` or a release,
so operators are not affected.

### BF-231 · evaluator timer publications make the alarm consumer refuse or stall — fixed in part on a preview branch

**Mechanism.** Each evaluator cycle, including a time-only one, publishes a new output revision
(`lib/server/serve/evaluator-runtime.js:82`), and the recovery and time timers do not wake the realtime
consumer (`:169-170`; only the acquire/tick wrapper does, `evaluator-preview.js:49-52`). The notification
producer requires the evaluator output to be unchanged between selecting and committing
(`lib/tenant-notifications/producer.js:21-28`, checked at `:32` and `:46`). A timer publication inside that
window refuses the selection `NOTIFICATION_PRODUCER_STALE`. On the drain path the consumer sets
`EVALUATOR_CONSUMER_REFUSED` and does not re-queue (`evaluator-consumers.js:37,49-53`); on the attempt
path the request is already committed `attempting` (`component.js:79`) and is picked up again only after
`attempt_until` (`postgres.js:125`).

**Reproduced 2026-11-10** on `b70ad83f` (consumer-refusal lane, PostgreSQL 16). The failure is locked to
the test's own timer phase, which is why it first looked interval-bound. At the deployed intervals
(`deploy/multitenant/config.js:96-103`: evaluator and consumer 1000 ms, attempt timeout 10 s) with random
phase, 5 of 10 runs showed a refusal and all deliveries completed late (185-305 ms). Two
controlled-interleaving unit cases in `tests/notification-producer.test.js` go red on `b70ad83f`, green with
the fix, red under the control (no re-selection). [Evidence](../../../reports/tenancy/consumer-refusal-2026-11-10/README.md).

**Fix (stale path).** `producer.select` re-runs the selection on `NOTIFICATION_PRODUCER_STALE` up to three more
times, then refuses as before; freshness checks are unchanged (`1adb17f8`). **Open (freshness-gate path).**
`eligible()` requires the same `outputRevision` across its two selections (`component.js:38-43`); a time-only
publication between them cancels or defers the attempt (`:83`, `:92`), and nothing wakes the consumer to
retry. Under 150 ms churn a changed reading was delivered in 3/5 to 5/6 runs with the fix. The options are
waking the consumer on timer publications, or comparing emitted effects instead of revisions; a maintainer
decision. Never in `dev` or a release, so operators are not affected.

### BF-232 · the tenant environment drops plugin extended settings, so the stale-data alarm cannot be enabled — fixed on a preview branch, not pushed

**Mechanism (read-derived).** `lib/server/tenant-app/environment.js` builds each tenant's settings from the
tenant's values and copies, of all extended settings, only `devicestatus.days` (lines 56-58). The timeago
plugin raises the stale-data alarm only when `extendedSettings.timeago.enableAlerts` is set
(`lib/plugins/timeago.js:20`), so a multitenant tenant cannot turn it on; a single site can. Other plugins that
read extended settings for their alerts are likely affected the same way; not yet surveyed.

**Reproduced 2026-11-10** on `b70ad83f` (extended-settings lane): with `extendedSettings: {"timeago":{"enableAlerts":true}}`
the evaluator refuses the configuration ("invalid explicit evaluator preview configuration", `evaluator-config.js:53-54`)
and the serving process drops it (`preview-config.js:149`; tenant `extendedSettings` is `{}`); with the setting forced
into the environment the same evaluator raises "Stale data, check rig?", so the harness is not the cause.
[Evidence](../../../reports/tenancy/tenant-extended-settings-2026-11-10/README.md).

**Fix.** `environment.js` carries a frozen, typed catalogue of plugin extended settings (the names a single site reads
from `<PLUGIN>_<SETTING>`), copied into a fresh object per tenant; the status route shows them as a single site does;
the evaluator refuses unknown or mistyped keys. Provider credentials (pushover, maker, loop push keys), connect/bridge
integrations, `cors` and the D22 `dbsize` floor are not carried. Per the adopted owner surface
(`owner-settings-projected-catalogue`) these remain operator-supplied. Tenant A's alarm fires and B's does not; controls
for a dropped projection, a shared object leaking A into B, and unknown keys accepted all go red. Status: fixed on
`codex/tenant-extended-settings-20261110`, not yet joined. Never in `dev` or a release, so operators are not affected.

### BF-233 · after a multitenant realtime restart, stock browser clients stay disconnected — fixed on a preview branch, not pushed

**Mechanism (reproduced 2026-11-10, realtime perf lane).** On graceful shutdown the multitenant realtime role
disconnects every socket from the server side (`lib/server/realtime/protocol.js` shutdown path). socket.io reports
that to the client as `io server disconnect`, after which socket.io-client does not reconnect by design, and the stock
browser adds no handler. Every viewer of every tenant on that process therefore stays dark until the page is
reloaded. Measured on the Compose reference: after a realtime restart, stock clients recovered 0 of N on both the
base `cb1b751d` and the perf head `6f31c94b`; clients that reconnect on their own recovered 1000/1000 in 32.8 s.
Single-site shutdown behaviour was not checked. A second symptom on the same path, not yet explained: with sockets
attached, graceful shutdown overruns its 10 s bound (`still open 10000 ms after SIGTERM`).
[Evidence](../../../reports/tenancy/perf-realtime-2026-11-10/README.md).

**Fix.** Shutdown closes the transport (`io.close()`) instead of a server-initiated disconnect, so the client sees a
transport close and reconnects; no client change. The overrun came from server-disconnected polling sockets keeping TCP
sockets and timers open. Status: fixed on the preview branch and joined at `0392acf9`, not pushed; never in `dev` or a
release, so operators are not affected.

### BF-234 · registry retry accepts an incomplete existing tenant — fixed on a preview branch

**Mechanism (read-derived; native repair-ablation reproduced).** The original registry
provisioning retry predicate does not require all the durable rows needed by serving
roles. It can return existing when activity, D15 settings/history, or required public
key/checkpoint state is absent. This is an unreleased multitenant-preview path.

The repair at `cced60f1` checks the complete required set before reporting success.
Disabling only that new completeness decision makes the native missing-state assertions
fail; restoring it passes. This is a repair ablation, not a pristine-original native
run. Initial activity-fixture foreign-key setup failure is excluded from evidence.
[Source attribution and controls](../../../reports/tenancy/registry-connector-2026-11-12/README.md).
Status: fixed on local `codex/m7-join-20261111`; deployment and final joined acceptance
remain pending. No release exposure is claimed.

### BF-235 · registry realtime ignores persisted display preferences — fixed on a preview branch

**Mechanism (reproduced).** Registry realtime builds its environment from constant
settings while the HTTP API reads persisted D15 settings. A valid saved mmol/L display
preference is reported by HTTP, but realtime reports the default mg/dL preference.
The discrepancy concerns display configuration: canonical glucose readings and stored
thresholds remain mg/dL; this repair does not rewrite glucose readings.

`1c49ea6f2` requires realtime's read-only tenant-settings capability and applies the
shared persisted presentation reader. Native checks compare actual HTTP status and
socket dataUpdate status, tenant isolation, changed identity and missing-state refusal.
A constant-environment mutation reproduces the mismatch and restored source passes.
[Exact-source evidence](../../../reports/tenancy/registry-connector-2026-11-12/README.md).
Status: fixed on local `codex/m7-join-20261111`, not released; final joined deployment
and client acceptance remain pending.


### BF-236 · hot-file caches miss changed bytes and the current bound — fixed on a preview branch

**Mechanism (reproduced).** A nanosecond stat key is not a content identity: an
actual same-size in-place write can change bytes while device, inode, size,
modification/change times and mode remain equal. The frozen realtime cache returns
old parsed authority in that case. Realtime and evaluator outer caches also omit
the current byte limit, allowing the inner bounded reader to be skipped.
[Original platform witness](../../../reports/tenancy/realtime-cache-collision-2026-11-12/README.md).
The evaluator defects are separately reproduced against exact D5 modules, rather
than attributed to the later descriptor repair.

The final cache source `9f7e6bca2d39cb8d37fd9ac5918a9785eba0116e` preserves arbitrary
in-place edit freshness for legacy hot files with bounded read-through and parsing
only changed bytes. Production registry paths keep their authoritative database
reads and avoid per-tenant boot-file reads/scans. Only controlled atomic placement
publication opts into a metadata cache; one owned descriptor pins the accepted
inode against reuse. Explicit stop/refusal/replacement and failed-config paths
release it; secondary evaluator parses borrow the boot-owned transport.
[Repair, resource-ownership controls and evaluator follow-up](../../../reports/tenancy/realtime-cache-repair-2026-11-12/README.md).
Status: fixed on a local preview branch, not merged or released; full joined
acceptance remains pending. No glucose or threshold persistence change.

### BF-237 · lifecycle snapshot races storage initialization — fixed on a preview branch

**Mechanism (reproduced).** Actual realtime status can return unavailable just
after a successful invalidation. An actual PostgreSQL constructor held between
backend connection and role/datastore observation reproduces a null live-record
identity; releasing initialization restores the same identity. This is an
unreleased multitenant lifecycle path, not a malformed client request.
[Exact source, actual role symptom and native discriminator](../../../reports/tenancy/cohort-constructor-snapshot-2026-11-12/README.md).

Source `43b6b99d196e48eed2a228cdda9999b535eac7e9` waits for every initializer in one
explicit record-set cut under a monotonic bound. A later constructor does not
extend that cut or block healthy tenant traffic. The unchanged SQL census may
trigger one further peer observation; it accepts only exact original actor
PID/role/birth tuples with every source/window/placement/datastore pin rechecked.
The `5487e4b9cde3adffcd8b8150d4db3056703899d9` follow-up preserves initial admitted
evidence when an actor closes during that refresh. Failed, timed-out, mismatched
and persistent unknown actors still refuse; there is no unknown-role exception,
retry loop or global database-fence claim.
Status: fixed on a local preview branch, not released. Focused/native constructor
controls pass; fresh shipping-role restore under continuing B traffic and final
joined acceptance remain separate gates. Earlier suspended diagnostic state is
retained rather than silently reopened.

### BF-238 · evaluator independent scheduling inherits a closed parent — fixed on a preview branch

**Mechanism (reproduced).** A due callback created inside the evaluator's clinical
operation-window body retains its asynchronous parent context. After that body
closes, the callback's fresh admission is refused with
`LIFECYCLE_WINDOW_SCOPE_INVALID`, masked as `EVALUATOR_WINDOW_REFUSED`. Actual
PostgreSQL/window/runtime and an independent recording-port probe each stop after
one successful body. A test-owned boot resource around only the due callback
allows repeated bodies while the unchanged guard still refuses ordinary late
application work. [Immutable original source, actual-role failure and controls](../../../reports/tenancy/evaluator-trusted-scheduling-2026-11-12/original/README.md).

An actual clinical-alarm probe timed out with valid current settings and healthy
membership; the membership-two to membership-three move was not issued. The
capture does not attribute every canceled notification solely to this mechanism.
The algorithmic memory-projection comparison is a separate coverage scope and
cannot clear this scheduling defect.

Status: fixed on local core `195c932293f3abc648da8fbe4356bf7360acd002`, not released.
[Repair and failed-prototype controls](../../../reports/tenancy/evaluator-trusted-scheduling-2026-11-12/repair/README.md)
preserve active same-parent coalescing and strict expired/foreign-caller refusal,
with four bounded owned/borrowed ticket slots. A pre-existing independent-job
parent join now refuses before mutation instead of hanging. Boot contexts refuse
ambient authority; the original operation-window execute body is byte-identical.
Native lifetime-pool-max-one and separate outbox-pool-max-one checks pass.
[Independent review and observer](../../../reports/tenancy/evaluator-trusted-scheduling-2026-11-12/independent-review-and-observer/README.md)
and [actual bounded listener qualification](../../../reports/tenancy/evaluator-trusted-scheduling-2026-11-12/native-listener-195c-f0f91/README.md)
prove ongoing completed work within their explicit scopes. Inspection does not
drive work, borrowed/no-window cycles earn no strict completion credit, and foreign
rows remain observable. Separate BF-239 is now fixed locally; its causal and paired
clinical proofs retain their source scopes. Final joined acceptance and capacity remain pending.

### BF-239 · unavailable models discard the alarm-repeat deadline — fixed on a preview branch

**Mechanism (reproduced).** The durable producer retains prior output and alarm
state during clinical-model unavailability but removes its repeat deadline.
Identical eligible recovery is no longer fresh output, yet its missing deadline
is treated as already due. Actual accepted duplicate normal effects after an
evaluator membership transition match the exact source repeat-without-clock origin.
One tenant's identical effects are 4,438 ms apart without a new clinical write;
the other has a legitimate changed reading plus identical new-payload effects
543 ms apart, against a 60-second heartbeat. These are not cancelled requests or
control clears. No device receipt is inferred from accepted routing handoff.
[Original failed paired boundary and typed source-origin match](../../../reports/tenancy/evaluator-effect-idempotency-2026-11-12/original/README.md).

[Independent actual reducer scenarios](../../../reports/tenancy/producer-repeat-cause-2026-11-12/independent-reducer-195c/README.md)
reproduce the unavailable-to-identical transition and isolate retention of the
known clock, with ACK/clear, normal empty output, configuration reset and genuine
due-repeat controls. The [actual PostgreSQL/window/outbox warm-gap discriminator](../../../reports/tenancy/evaluator-effect-idempotency-2026-11-12/native-cause-and-repair/README.md)
reproduces the early identical effect before repair and passes on local core
`cd4629159809fb3cffbc6f57626f98f3ffdbdda7`. It retains a genuine repeat at its
original deadline. The [independent repair review](../../../reports/tenancy/producer-repeat-cause-2026-11-12/independent-repair-cd462/README.md)
preserves unavailable-effect refusal, ACK/clear, configuration and due-repeat
behavior. No per-tenant ownership fence or write-path index was added.

Status: fixed on a local preview branch, not merged or released. The failed
source/image/state remain retained. [Remote comprehensive campaign C](../../../reports/tenancy/m7-core-acceptance-2026-11-12/cancelled-before-tests-c/README.md)
was cancelled before tests and cleaned up. Coordinator independently runs both
registered native causal suites together on cd462: five passing, zero pending,
zero failing, with owned fixture cleanup. The [subsequent cd462/0f paired clinical
qualification](../../../reports/tenancy/evaluator-effect-idempotency-2026-11-12/fresh-paired-qualification/README.md)
passes its exact scope. Final joined native and comprehensive acceptance remain open;
prior or focused repair qualification does not replace those gates. The corrected clinical oracle permits the
intentional changed payload while refusing early identical accepted effects.

### BF-240 · empty-registry evaluator inspection is schema-refused — fixed on a preview branch

**Mechanism (reproduced at the schema/transport boundary).** Dynamic registry
boot permits zero configured tenants, but private evaluator inspection previously
required at least one in its configured-state DTO. Empty-summary observation is
therefore refused despite a valid state. This is not an observed native empty-role
startup failure. The [prior-schema red and actual UDS empty-summary control](../../../reports/tenancy/evaluator-trusted-scheduling-2026-11-12/repair/README.md)
keep that coverage distinction explicit.

Status: fixed locally in `195c932293f3abc648da8fbe4356bf7360acd002` through the
v2 private DTO. Zero configured tenants is described honestly; selector, member,
source and response limits are unchanged. No public client or clinical protocol
is relaxed; final acceptance remains pending.

## 3. How to use this register

1. **Anything found while doing multitenancy work that is also broken today gets an entry
   here**, at the time it is found, with its evidence link. The register is the mechanism that
   keeps that promise.
2. **Prefer landing these independently.** Each one is small, each ships to every current
   operator, and none needs a tenancy decision.
3. **Release-note the behaviour changes.** BF-02 and BF-03 change what queries return. That is
   the point, and it should arrive as a documented fix. The note is in
   cgm-remote-monitor's `CHANGELOG.md` under `[Unreleased] / Fixed`, naming the collections and
   fields whose results change, with before/after examples.
4. **Keep severities honest.** "Wrong answer with HTTP 200" is worse than "slow", and both are
   worse than "noisy". The table is sorted by that, not by effort.
5. **Allocate an id by reading the highest in §1/§1b at the moment you write it** — never the one
   your brief quoted, because concurrent sessions file here.
6. **Check it is not a restatement before you file it.** BF-12 is closed as `invalid` and is kept
   rather than deleted precisely because a deleted wrong entry gets raised again. Several of the
   entries filed on 2026-09-15 began as separate proposals and were merged into one, or folded into
   an existing entry as an amendment — the bulkUpsert scope findings amend BF-21 rather than taking
   ids, and three separate "everything says 15.0.9" proposals became one BF-60.
7. **Put it in §1 or §1b by the ships-to-operators-today test, not by how important it feels.**
   §1 means *present in what an operator runs today*, which is `master` / 15.0.8 — not `dev`, not a
   cut branch, not an unmerged `bf/*` branch. That test is the only thing making §1 mean anything,
   and widening it would cost more than the entries it would admit.
8. **Say whether a prescribed fix has been run.** An unrun prescription is marked **UNVERIFIED**
   in place rather than left to look settled.

## 4. Where this file sits

| document | relationship |
|---|---|
| [execution plan](../tenancy/multitenancy-decisions.md) | the reasoning, the decisions and the task definitions. Its §0 is the map of every other document |
| `queue/work-queue.yaml`, [`queue/QUEUE.md`](../../../queue/QUEUE.md), [`queue/README.md`](../../../queue/README.md) | **authoritative for item STATE**, because its state is measured by a gate rather than asserted by an editor. This register is authoritative for **defect facts and ids** |
| [PR sequencing](phase0-pr-sequencing-2026-09-15.md) | how the ten Phase 0 branches land |
| [maintainer release brief](maintainer-release-brief-2026-09-15.md) | the same batch, presented as one decision |
| [semver and release versioning policy](../modernization/semver-and-release-versioning-policy-2026-09-15.md) | what version number each of these fixes forces |

> **One gap in that policy is worth knowing while reading this file.** Its surface ladder has no
> question for **what the client computes and shows a person**, so **BF-35** — the bolus
> calculator's quick-pick chooser resolving the wrong record, graded **high** here — classifies as a
> *patch* under it and carries no operator-facing note obligation at all. The HTTP bytes are
> identical and the defect is entirely in the browser. BF-36 is the same case. The policy document
> records this as an open decision rather than silently adopting a fix; it is flagged here so that a
> severity in this register is not quietly downgraded by a version number somewhere else.

### BF-87 · the `qs` override holds the connector below its range and pins the server's query parser

`overrides.qs = "6.15.1"` and `overrides.request.qs = "6.15.1"` were added by `5ab0af7a` ("Remediate runtime dependency CVEs", 2026-05-10), when 6.15.1 was the remedy. Since then the connector raised its own floor to `^6.15.3` and three advisories were published whose ranges include 6.15.1. `overrides` suppresses the `ERESOLVE` that would report the connector's range, so nothing says so — the BF-43 mechanism with a different package. Because the override is at the root, the single resolved copy is also the one express's and body-parser's query-string parsing uses, so the question is wider than the connector.

**Not reproduced as a runtime failure or an exploit.** What is asserted is the silent range violation and the advisory ranges.

**Merged 2026-09-23** via PR #8749 (merge `9fd4600e`; `bf/qs-6.16` `46b20b38`): both override values are 6.16.0, the only version outside all three ranges. The documented query shapes parse identically and the suite is unchanged; only malformed bracket keys change. It changes the parser every request passes through.

### BF-227 · a no-longer-held Pushover receipt makes a handled callback answer 500 — merged to dev (#8895), not released

The callback route maps `pushoverAck`'s false return to HTTP 500 on 15.0.9.
Receipts can expire, be cancelled, disappear on restart, or be removed after
acknowledgment. A later callback is a no-op, not a server failure.

**Fixed on dev, 2026-11-01:** #8895 merged at 17:45:01Z as `bb85d10f`.
The route calls the existing handler and answers 200 when it returns normally.
A known receipt still acknowledges the active alarm exactly once and removes
the receipt. The unknown-receipt diagnostic is unchanged. Body-parser errors
and a handler exception are not converted to success.

**Evidence:** the final merged route and tests at dev `61eb3733`:
`externals/cgm-remote-monitor/lib/api/notifications-api.js:13-17`,
`externals/cgm-remote-monitor/tests/notifications-api.test.js:90-140`;
retained diagnostic
`externals/cgm-remote-monitor/lib/server/pushnotify.js:87-88`.
Recorded local results: 54 focused / 59 integration-tier tests passed on
Node 22.23.4 / MongoDB 8.0.29; lint, tier-map and whitespace checks passed.
Both integrated CI and CodeQL runs passed. No live delivery/phone acceptance
is claimed. Latest release remains 15.0.9; queue `BFQ-227` is
`merged-upstream`, with `ships_to_operators_today: true` meaning the defect
is present on that release, not that dev's fix has shipped.

### BF-88 · the modernization branch's `TRUST_PROXY`-unset default changes the client address in four cases

`395f3207` ("Restore proxy compatibility by default", `lib/server/client-ip.js` on
`origin/chore/nightscout-modernization` `b1bdaca0`) does not reproduce the address `forwarded-for`
gives on `origin/dev` `74fc6619` in four cases: an IPv6 entry after the first in a comma-and-space
`X-Forwarded-For` chain; an IPv4 address with a non-numeric port suffix; a request with no socket
remote address; and a request carrying more than one forwarding-header family (dev's precedence
depends on which family earlier requests used; the branch's order is fixed).

**Reproduced** by a differential probe. `bf2/auth-hardening` `8b975b41` pins dev's behaviour for the
unset default, and restoring `395f3207`'s `client-ip.js` there fails exactly 7 of 48
`tests/client-ip.test.js` cases (re-run 2026-09-22). **Severity: low** — edge-case inputs, but the
address is the failed-authentication delay's key and the setting is presented as
compatibility-preserving, so an upgrader has no warning.

**Decided 2026-09-23 (maintainer):** the cuts keep 15.0.9's unset default, `forwarded-for` as on
`dev`; `395f3207`'s fixed-precedence normalisation is not taken, and cut 5's four
`tests/client-ip.test.js` expectations are replaced by 15.0.9's when the cuts are rebased. No flag
for the other normalisation: with `TRUST_PROXY` unset the forwarding headers come from any peer, so
neither answer is a security boundary; an address list (`proxy-addr`) is the deterministic path.
The unset path is revisited when `TRUST_PROXY`'s default is flipped.
