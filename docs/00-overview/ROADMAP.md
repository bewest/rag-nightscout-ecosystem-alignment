# Roadmap for cgm-remote-monitor

*Contributor guide, updated 2026-12-18. Use this page for work order,
[programme status](PROGRAMME-STATUS.md) for the current state and
[review routing](NEEDS-A-HUMAN.md) for decisions.*

<a id="1-1509-is-released-the-next-development-cycle"></a>
<a id="1-1600-the-development-cycle-after-1509"></a>

<a id="1-close-the-single-tenant-1600-candidate"></a>

## 1. Close the 16.0.0 candidate

1. Identify the exact `official/dev` commit and image under test in the [release contents](../../releases/cgm-remote-monitor-16.0.0/contents.md). The [release decisions](../../releases/cgm-remote-monitor-16.0.0/decisions.md) define its scope.
2. Record the final-tree checks and the remaining live alarm, rig/cohort and rollback observations against that build. The [testing notes](../../releases/cgm-remote-monitor-16.0.0/testing-notes.md) give the evidence to capture. The [integration record](../30-design/remedial/rc-16.0.0-integration-record.md) identifies the builds covered by earlier runs.
3. Complete the private pre-tag work through the maintainer, repeat affected checks on the resulting tree, and complete staging and release review. Record the tag and verification at publication.

The prior train, `RT-0`, shipped as [15.0.9](../../releases/cgm-remote-monitor-15.0.9/contents.md).
Its queue dependencies are retained here for readers following that release.

<!-- BEGIN GENERATED: release-waits -->

| id | what | claimed state | waiting for | PR |
|---|---|---|---|---|
| &mdash; | nothing open blocks `RT-0` | | | |

<!-- END GENERATED: release-waits -->

## 2. Modernization: the release train

The browser and runtime cut (#8828), the build/runtime split (#8837), the MongoDB
cut (#8844) and the modernization merge (#8605) are ancestors of the 16.0.0 candidate.
The [versioning policy](../30-design/modernization/semver-and-release-versioning-policy-2026-09-15.md#83-the-release-train)
retains the rationale for their sequencing. The queue below includes follow-up
work. The `RT-16-RELEASE` row identifies its declared pre-tag dependencies.

A wave groups items by their outstanding dependencies. Wave 1 has no open
predecessor. Higher waves follow their latest open predecessor.

<!-- BEGIN GENERATED: road-release-train -->

| wave | id | what | claimed state | waits on |
|---:|---|---|---|---|
| 1 | `BFQ-264` | BF-264 - records 15.0.9 accepted are refused by 16.0.0: decide the migration pat | `needs-decision` | &mdash; |
| 1 | `BFQ-265` | BF-265 - the treatments partial-refusal warning names WRITE_VALIDATION for a cli | `in-flight-upstream` | &mdash; |
| 1 | `BFQ-266` | BF-266 - OIDC_FALLBACK_ROLES accepts admin-level roles with no refusal or warnin | `in-flight-upstream` | &mdash; |
| 1 | `BFQ-267` | BF-267 - single-site OIDC hardening: secrets copied into extended settings, no r | `not-started` | &mdash; |
| 1 | `BFQ-274` | BF-274 - Nightscout's own connector writes bypass the clinical-field rule | `not-started` | &mdash; |
| 1 | `BFQ-276` | BF-276 - DiaBLE entries at a .9995 s fraction are refused | `in-flight-upstream` | &mdash; |
| 1 | `MOD-UNITS-CANONICAL` | Canonical units at write: spelling only (N1) or mg/dL plus the original (N2), an | `needs-decision` | &mdash; |
| 1 | `MOD-WRITE-VALIDATION-READ` | Flag stored records that break a write-validation rule on API v3 reads (read-sid | `needs-decision` | &mdash; |
| 1 | `OID-STORAGE-HELPER` | One storage-level rule for writes by _id instead of six hand-written copies | `not-started` | &mdash; |
| 1 | `OID-V3-EDIT-MERGE` | API v3 PUT and PATCH of a record stored twice by _id leave both copies; make an  | `not-started` | &mdash; |
| 1 | `OID-WS-EDIT-MERGE` | Websocket dbUpdate of a record stored twice by _id edits both copies and leaves  | `not-started` | &mdash; |
| 1 | `RT-16-LIVE-ALARMS` | 16.0.0 pre-tag check: live Pushover and APNs delivery on dev | `not-started` | &mdash; |
| 1 | `RT-16-RIG-SOAK` | 16.0.0 pre-tag check: a real-rig soak on dev | `in-progress` | &mdash; |
| 1 | `RT-16-TOKEN-8829` | Nonblocking restricted-token browser report: environment comparison and reproduc | `not-started` | &mdash; |
| 1 | `RT-BOOTERROR` | BF-63 - the page that reports a boot error crashes on cut 4's boot errors | `gate-not-met` | &mdash; |
| 1 | `RT-BUNDLE-THEME-SPLIT` | Load the modern theme's client code only when it is chosen (page-bundle budget o | `not-started` | &mdash; |
| 1 | `RT-JSDOM-REST` | Retire the whole-bundle jsdom harness that cut 1 keeps; secure-jsdom stays as th | `not-started` | &mdash; |
| 2 | `OID-MIGRATION` | Opt-in migration that stores every string _id as the ObjectId it names, then ret | `not-started` | `OID-PREVALENCE` |
| 2 | `RT-16-RELEASE` | Release 16.0.0 | `in-progress` | `RT-16-LIVE-ALARMS`, `RT-16-RIG-SOAK` |

<!-- END GENERATED: road-release-train -->

## 3. Multitenant

Multitenant roles ship in 16.0.0 as beta (maintainer, 2026-12-18). Use the
[component contracts](../30-design/tenancy/contracts.md) for current rules and the
[decisions in force](../30-design/tenancy/decisions-in-force.md) for role ownership,
writer-driven updates, storage and restore policy. The [16.0.0 colophon](../../releases/cgm-remote-monitor-16.0.0/colophon.md)
records what the merged series' tests measured; earlier candidates are in the [execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) as last tracked. The work is now the
PR series #8989, #8991, #8992, #8993 and #8994, merged to `dev` on 2026-12-18 (`8921ebaa2`, not released), with the stock core image
running every serving process (decision option A, 2026-12-17). Next: BF-263 after the release; the 5k to 10k benchmark is tracked separately.

For a capacity claim, match the application, deployment and harness to the run,
then read its workload, completed interval, connector results and recovery evidence.
A passing point applies to that configuration. The [multitenant execution log](https://github.com/bewest/rag-nightscout-ecosystem-alignment/blob/1a3e8fdf12/docs/30-design/tenancy/execution-log.md) (as last tracked, 2026-12-18)
and [production critical path](../30-design/tenancy/production-critical-path.md) give the
remaining admission criteria.

<!-- BEGIN GENERATED: road-tenancy -->

| wave | id | what | claimed state | waits on |
|---:|---|---|---|---|
| 1 | `A7A-7` | §7a item 7 - the clock question | `unsettled` | &mdash; |
| 1 | `ARCH-SQLITE-SPIKE` | Deferred low priority: hypothetical SQLite and cell adapter probe | `not-started` | &mdash; |
| 1 | `BFQ-263` | BF-263 - the multitenant API delays the next sign-in after a failed one, as a si | `in-progress` | &mdash; |
| 1 | `BFQ-268` | BF-268 - the multitenant admin plane has no credential and no Host check | `needs-decision` | &mdash; |
| 1 | `BFQ-269` | BF-269 - the multitenant internal listener is unauthenticated in HTTP mode and t | `needs-decision` | &mdash; |
| 1 | `BFQ-270` | BF-270 - database backstops missing for evaluator and realtime policies and for  | `not-started` | &mdash; |
| 1 | `BFQ-271` | BF-271 - API-secret verifiers are unsalted fast hashes | `not-started` | &mdash; |
| 1 | `BFQ-272` | BF-272 - TRUST_PROXY=true and hop counts are accepted in a multitenant role | `not-started` | &mdash; |
| 1 | `BFQ-273` | BF-273 - multitenant hardening notes, low and informational (status limit key, r | `not-started` | &mdash; |
| 1 | `BFQ-CAP02` | CAP-02 - no importer, and no Mongo to PostgreSQL loader | `in-progress` | &mdash; |
| 1 | `DEPLOY-IDP-PROFILE` | M6c: Authentik identity-provider profile over HTTPS with synthetic people | `not-started` | &mdash; |
| 1 | `DEPLOY-TRUST-PROBES` | M6c: live spoof, conflict and outage probes against the Compose edge and Vault;  | `not-started` | &mdash; |
| 1 | `DISPLAY-MEAL-GROUP` | Show a bolus and its carbs as one meal in the display layer; storage de-duplicat | `not-started` | &mdash; |
| 1 | `ID-BATCH-RESULTS` | Release 2 (minor): per-item results in v1 batch replies; one bad item no longer  | `in-progress` | &mdash; |
| 1 | `ID-CONVENTIONS` | Identifier conventions: one URL-form identifier template per record kind and sou | `in-progress` | &mdash; |
| 1 | `ID-NATURAL-KEY` | Natural keys for re-sends that carry no identifier: device status and profile, w | `not-started` | &mdash; |
| 1 | `ID-RESEND-SWITCH` | A site setting plus per-client D20 quirks that opt a client into keep-first or r | `not-started` | &mdash; |
| 1 | `ID-V1-LOOKUP` | Release 2 (minor): v1 GET and DELETE by any identifier, without the default time | `blocked` | &mdash; |
| 1 | `ID-VALIDATE` | Release 2 (minor): validate identifier on every collection (1 to 256 URL-safe ch | `blocked` | &mdash; |
| 1 | `MT-ANDROID-LAB` | M7: Android emulator acceptance for the pinned uploader and follower shapes | `not-started` | &mdash; |
| 1 | `MT-R4-EV-PLAN` | Round 4 (C3): evaluator memory planned from median use and the live set | `not-started` | &mdash; |
| 1 | `MT-R4-LABEL-DICT` | Round 4 (S4a, P1): tenant-leading unique b-tree on storage_labels; intern with p | `not-started` | &mdash; |
| 1 | `MT-R4-LATE-STAMP` | Round 4: NS_CLOCK_LATE_STAMP measured against chunked batches, then deleted or a | `not-started` | &mdash; |
| 1 | `MT-R4-POOL-RETIRE` | Round 4 (C7(1), C7(4)): retire the pool topology end to end, the intakeProfile p | `not-started` | &mdash; |
| 1 | `MT-R4-RETIRED-NAMES` | Round 4 (PR-code): product dead code removed; a smoke check keeps retired names  | `not-started` | &mdash; |
| 1 | `MT-R4-SCAN-COUNTER` | Round 4: count every ruled fallback scan on the multitenant serving path, by rea | `not-started` | &mdash; |
| 1 | `MT-R4-V3-DEFAULT-SORT` | Round 4: v3 search without a sort orders by the collection's date field, both mo | `not-started` | &mdash; |
| 1 | `MT-R4-WAL` | Round 4 (WV): write-ahead-log volume attributed per request and tenant-day; stat | `not-started` | &mdash; |
| 1 | `MTP16B-OPEN` | post-16.0.0 multitenant - open findings of the parity lanes | `not-started` | &mdash; |
| 1 | `PERF-IMAGE-DIGEST-CACHE` | Remote and capacity run bundles reference image exports by digest instead of sav | `not-started` | &mdash; |
| 1 | `T31-REM` | T3.1 remainder - per-tenant signing key replaces the install-wide one | `blocked` | &mdash; |
| 1 | `T33-REM` | T3.3 remainder - the shared enclave, and language/levels per tenant | `blocked` | &mdash; |
| 1 | `T43` | T4.3 - ns-realtime, LISTEN per served tenant | `not-started` | &mdash; |
| 1 | `T44` | T4.4 - ns-evaluator, the per-tenant evaluation loop | `not-started` | &mdash; |
| 1 | `WC-R1-QG` | Refresh the write-contract spec's matrix tables against the dev db3b9e4e pin | `not-started` | &mdash; |
| 1 | `WC-R1-QI` | Retire websocket.js idMatch when the socket update slice moves into the step | `not-started` | &mdash; |
| 1 | `WC-R2-QA` | Release 2: Re-express API v3 writes as filter writes under the step, or keep two | `not-started` | &mdash; |
| 1 | `WC-R2-QB` | Release 2: One timing for removing a stored string-form _id twin on every path | `not-started` | &mdash; |
| 1 | `WC-R2-QC` | Release 2: Separate source labels for API v1 and in-process callers | `not-started` | &mdash; |
| 1 | `WC-R2-QD` | Release 2: One rule for a non-hex _id on in-process create and save | `not-started` | &mdash; |
| 1 | `WC-R2-QE` | Release 2: Answer an identical re-send as unchanged (nothing written, no srvModi | `not-started` | &mdash; |
| 1 | `WC-R2-QF` | Release 2: Move the lower half of write validation into the step, or decide it s | `not-started` | &mdash; |
| 1 | `WC-R2-QH` | Release 2: Decide whether v1 create keeps replace-on-match or follows merge-on-m | `not-started` | &mdash; |
| 2 | `A7A-3` | §7a item 3 - a per-tenant error boundary | `not-started` | `T44` |
| 2 | `A7A-4` | §7a item 4 - a health signal for a silent per-tenant outage | `not-started` | `T44` |
| 2 | `BFQ-66` | BF-66 - the deployment's own tokens fail its own tenant check | `blocked` | `T31-REM` |
| 2 | `ID-UNIQUE-INDEX` | Partial unique index on identifier, retry-as-update on duplicate key, start-up s | `in-progress` | `ID-VALIDATE` |
| 2 | `MT-R4-NODE-REBUILD` | Round 4 (S4b, P3): entries and treatments rebuilt in Node from typed columns, ex | `not-started` | `MT-R4-LABEL-DICT` |
| 3 | `A7A-GATE` | The alarms-on gate itself - nothing here may be marked done by inference | `blocked` | `T44`, `A7A-3`, `A7A-4`, `A7A-7` |
| 3 | `MT-R4-RT-WINDOW` | Round 4 (RT4): realtime builds the browser frame from its own window read, sent  | `not-started` | `MT-R4-NODE-REBUILD` |
| 3 | `MTP16B-01` | post-16.0.0 multitenant PR 1 of 13 - a lost PostgreSQL connection no longer ends | `blocked` | `RT-16-RELEASE` |
| 4 | `MTP16B-02` | post-16.0.0 multitenant PR 2 of 13 - the login check of Loop, LoopCaregiver and  | `blocked` | `MTP16B-01` |
| 5 | `MTP16B-03` | post-16.0.0 multitenant PR 3 of 13 - alarms use a tenant's own HEARTBEAT, LANGUA | `blocked` | `MTP16B-02` |
| 6 | `MTP16B-04` | post-16.0.0 multitenant PR 4 of 13 - built-in roles and what visitors see, as on | `blocked` | `MTP16B-03` |
| 7 | `MTP16B-05` | post-16.0.0 multitenant PR 5 of 13 - API v3 asks for a token, as on a single sit | `blocked` | `MTP16B-04` |
| 8 | `MTP16B-06` | post-16.0.0 multitenant PR 6 of 13 - AndroidAPS 4 remote control reaches both ph | `blocked` | `MTP16B-05` |
| 9 | `MTP16B-07` | post-16.0.0 multitenant PR 7 of 13 - Loop remote commands with each tenant's own | `blocked` | `MTP16B-06`, `BFQ-311` |
| 10 | `MTP16B-08` | post-16.0.0 multitenant PR 8 of 13 - a wrong secret or token slows the next sign | `blocked` | `MTP16B-07` |
| 11 | `MTP16B-09` | post-16.0.0 multitenant PR 9 of 13 - alarms reach phones through Pushover and IF | `blocked` | `MTP16B-08` |
| 12 | `MTP16B-10` | post-16.0.0 multitenant PR 10 of 13 - a followed treatment keeps its carbs, time | `blocked` | `MTP16B-09` |
| 13 | `MTP16B-11` | post-16.0.0 multitenant PR 11 of 13 - going back to the old site carries over wh | `blocked` | `MTP16B-10` |
| 14 | `MTP16B-12` | post-16.0.0 multitenant PR 12 of 13 - connector pool: parallel polls, vendor lim | `blocked` | `MTP16B-11` |
| 15 | `MTP16B-13` | post-16.0.0 multitenant PR 13 of 13 - a followed site's readings come first, and | `blocked` | `MTP16B-12` |

<!-- END GENERATED: road-tenancy -->

## 4. Remedial: fix what ships

The [register](../30-design/remedial/nightscout-backfix-register.md) gives affected
versions and evidence for each defect. Use the [operator exposure table](PROGRAMME-STATUS.md#status-words-merged-is-not-released)
to find the queue items that cover the shipping release.

## 5. Proposals

These are proposals for discussion with other projects and maintainers. None is scheduled in the
queue.

**Cross-project adoption (hub and spoke).** This is a proposal to the controller projects (AAPS,
Loop, Trio) and to Nightscout as the hub. Each phase is useful even if the next never happens:

1. A schema for controller settings documents in the existing v3 `settings` collection.
2. Two one-symbol fixes, one in Nocturne and one in NightscoutKit, that stop dosing records being
   discarded.
3. A catalogue of controller registrations shipped with the hub.
4. A read-only sync contract.
5. Therapy effects, then batched writes, then decomposition.

Nothing in it requires a Loop protocol change. Detail and evidence:
[adoption roadmap](../30-design/nightscout-adoption-roadmap-2026-09-11.md).

**Product direction after the modernization baseline.** This is a discussion between the
maintainers. It proposes these work packages once the modernization branch is accepted:

- bringing the connector's source in-tree;
- extracting the report statistics into a tested module and exposing them through a documented
  API;
- a first Svelte report (Daily Stats), also usable as a standard Web Component;
- PDF export for sharing with a clinician;
- vendor test fixtures shared across projects.

Library and implementation choices are open. Detail:
[modernization review and proposed next steps](../60-research/modernization/nightscout-modernization-next-steps-2026-09-09.md).

**A shared quality kit for the whole stack.** A proposal to every project: vector corpora for device
protocols, simulators, fixture suites and a change canary for vendor clouds, a conformance suite any
server can run, and one record shape for every test run, built in four stages. It also proposes how
requirements that touch several projects are agreed. Detail:
[quality-system proposal](QUALITY-SYSTEM.md), measured by the
[stack census](../60-research/programme/stack-census-2026-09-30.md).

## 6. Review and decisions

The [reviewer guide](REVIEWER-ONBOARDING.md) identifies the evidence a reviewer needs.
[Work waiting on a person](NEEDS-A-HUMAN.md) groups the queue by reviewer and decision owner.

<!-- BEGIN GENERATED: provenance -->

*Generated from `queue/work-queue.yaml` by `tools/queue/emit_views.py`. Manifest `measured_at` **2026-12-18**, against cgm-remote-monitor-official `85ae1bf4d` and this repository at `0e45ffe0`. Every state above is a **claim** about what the gates will say &mdash; `make queue-status` is the measurement.*

<!-- END GENERATED: provenance -->
