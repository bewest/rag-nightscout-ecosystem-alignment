<!--
  ============================================================================
  GENERATED FILE - MUST NOT BE HAND-EDITED.

  Source of truth:  queue/work-queue.yaml
  Generator:        tools/queue/emit_packets.py   (make packets)
  Staleness check:  python3 tools/queue/emit_packets.py --check

  Review NOTES belong on the pull request, not here. This file is a projection
  of the manifest; anything written into it is destroyed by the next run.
  ============================================================================
-->

# Reviewer packets

One bounded packet per item whose next move is a human review or decision.
Each says what changed, what was measured, and - the section worth opening
first - what the measurement does not cover. Start at
docs/00-overview/REVIEWER-ONBOARDING.md if this is your first time in this
repository.

| packet | PR | claimed state | what it is |
|---|---|---|---|
| [`ADV-CONFIG`](adv-config.md) | #8746 | `needs-decision` | The readable-by-world warning, the careportal role, and the two settings behind both (BF-77, BF-78, BF-81) |
| [`BFQ-ENV`](bfq-env-bf-16-0-0-boot-resilience.md) | #8849 | `needs-decision` | BF-48, BF-49, BF-50, BF-51 - four ways the configuration surface lies |
| [`BFQ-324`](bfq-324-claude-readings-keep-coming-20261228.md) | #89 | `in-flight-upstream` | BF-324 - a followed site gets no readings while the source fails to answer for anything else |
| [`BFQ-348`](bfq-348-claude-readings-keep-coming-20261228.md) | #89 | `in-flight-upstream` | BF-348 - a Dexcom session that ends early stops the readings for up to a day |
| [`BFQ-358`](bfq-358-claude-readings-keep-coming-20261228.md) | #89 | `in-flight-upstream` | BF-358 - a copy of a site that reads Glooko gets no data after a restart |
| [`BFQ-298`](bfq-298-fix-low-alarm-at-39.md) | #9031 | `in-flight-upstream` | BF-298 - a reading of 39, shown as LOW, raises no low alarm and ends an active one |
| [`BFQ-299`](bfq-299-fix-hold-alarm-without-readings.md) | #9032 | `in-flight-upstream` | BF-299 - an active glucose alarm ends as if glucose had recovered when the readings stop |
| [`BFQ-303`](bfq-303-claude-rc16-closeout-20261228.md) | #9037 | `in-flight-upstream` | BF-303, BF-308 - a decimal comma is misread: dose fields (7,5 becomes 75) and the profile editor (0,85 becomes 0) |
| [`BFQ-265`](bfq-265-claude-rc16-small-fixes-20261227.md) | #9044 | `in-flight-upstream` | BF-265 - the treatments partial-refusal warning names WRITE_VALIDATION for a clinical-field refusal |
| [`BFQ-266`](bfq-266-claude-rc16-small-fixes-20261227.md) | #9044 | `in-flight-upstream` | BF-266 - OIDC_FALLBACK_ROLES accepts admin-level roles with no refusal or warning |
| [`BFQ-276`](bfq-276-claude-rc16-small-fixes-20261227.md) | #9044 | `in-flight-upstream` | BF-276 - DiaBLE entries at a .9995 s fraction are refused |
| [`BFQ-304`](bfq-304-claude-rc16-small-fixes-20261227.md) | #9044 | `in-flight-upstream` | BF-304 - a refused live-connection update answers with a list AndroidAPS 3.4 cannot read |
| [`BFQ-306`](bfq-306-claude-rc16-small-fixes-20261227.md) | #9044 | `in-flight-upstream` | BF-306, BF-307 - a mistyped write setting is not named in the log; a tool the log names is missing from the image |
| [`BFQ-309`](bfq-309-claude-rc16-closeout-20261228.md) | #9044 | `in-flight-upstream` | BF-309 - an update that sends null for a number field leaves the old number |
| [`BFQ-311`](bfq-311-claude-loop-single-send-20261227.md) | #9044 | `in-flight-upstream` | BF-311 - a Loop remote command is sent to the phone once |
| [`BFQ-312`](bfq-312-claude-loop-single-send-20261227.md) | #9044 | `in-flight-upstream` | BF-312 - the reply to a Loop remote command says when it may still have arrived |
| [`BFQ-314`](bfq-314-claude-rc16-small-fixes-20261227.md) | #9044 | `in-flight-upstream` | BF-314 - an alarm threshold that cannot be right turns alarms off without telling the operator |
| [`BFQ-315`](bfq-315-claude-post16-absorption-comma-20261227.md) | #9044 | `in-flight-upstream` | BF-315 - a decimal comma in the profile editor's carbs absorption rate stores ten times the rate |
| [`BFQ-318`](bfq-318-claude-rc16-small-fixes-20261227.md) | #9044 | `in-flight-upstream` | BF-318 - in four languages the question before deleting old treatments names another collection |
| [`BFQ-319`](bfq-319-claude-rc16-closeout-20261228.md) | #9044 | `in-flight-upstream` | BF-319 - a slow Pushover answer makes an acknowledgement on the phone not snooze the site |
| [`BFQ-320`](bfq-320-claude-rc16-closeout-20261228.md) | #9044 | `in-flight-upstream` | BF-320 - a Compose database that began on MongoDB 4.4 does not start on the 16.0.0 Compose default |
| [`BFQ-321`](bfq-321-claude-rc16-closeout-20261228.md) | #9044 | `in-flight-upstream` | BF-321 - the page skips a reading of 39 when it places a treatment or grades an announcement |
| [`ADV-XSS-META`](adv-xss-meta.md) | &mdash; | `needs-decision` | GHSA-5mrq + GHSA-mjp4 - both closed in 15.0.8; metadata is wrong (BF-73, BF-74) |
| [`BFQ-264`](bfq-264.md) | &mdash; | `needs-decision` | BF-264 - records 15.0.9 accepted are refused by 16.0.0: decide the migration path for copying data from an older site |
| [`BFQ-268`](bfq-268.md) | &mdash; | `needs-decision` | BF-268 - the multitenant admin plane has no credential and no Host check |
| [`BFQ-269`](bfq-269.md) | &mdash; | `needs-decision` | BF-269 - the multitenant internal listener is unauthenticated in HTTP mode and the settings reference steers operators to it |
| [`BFQ-95`](bfq-95.md) | &mdash; | `needs-decision` | BF-95 - an uploader clock running ahead delays the stale-data alarm |
| [`DEPENDABOT-CONFIG`](dependabot-config.md) | &mdash; | `needs-decision` | Dependabot runs with no configuration: security PRs target master, and alerts count fixes that are on dev |
| [`LOOP-UPSTREAM-CARB-EDIT`](loop-upstream-carb-edit.md) | &mdash; | `in-flight-upstream` | Loop 3.14.9 drops a carb edit when the record's _id is no longer in its 24 h cache (raised with the Loop maintainers) |
| [`MOD-UNITS-CANONICAL`](mod-units-canonical.md) | &mdash; | `needs-decision` | Canonical units at write: spelling only (N1) or mg/dL plus the original (N2), and the conversion constant |
| [`MOD-WRITE-VALIDATION-READ`](mod-write-validation-read.md) | &mdash; | `needs-decision` | Flag stored records that break a write-validation rule on API v3 reads (read-side flag, R1/R2) |
| [`WS-LAB`](ws-lab-main.md) | &mdash; | `ready-to-push` | tools/lab/proxy-trust - socket.io (WebSocket) cells on the AR chain (W0-W3) |

*Generated by `tools/queue/emit_packets.py` (`make packets`) from `queue/work-queue.yaml`, `measured_at` 2026-12-18.*
