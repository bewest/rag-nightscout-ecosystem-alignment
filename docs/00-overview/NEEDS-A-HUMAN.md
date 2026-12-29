# Work waiting on a person

*Contributor and maintainer guide, updated 2026-12-18. The tables route work
according to the [queue](../../queue/README.md). Verify the named upstream PR,
source head and gates before acting.*

## Grouped by who it waits for

| Claimed state | What the reviewer checks |
|---|---|
| `ready-to-push` | Check the branch and gates, then decide whether to publish. |
| `needs-decision` | Read the alternatives and their operator effects. |
| `in-flight-upstream` | Check the upstream disposition and any remaining part of the item. |
| `unsettled` | Establish whether the observed behaviour is a defect. |

<!-- BEGIN GENERATED: needs-a-human -->

### Maintainer &mdash; 24 items

| id | claimed state | what it is | PR |
|---|---|---|---|
| `BFQ-265` | `in-flight-upstream` | BF-265 - the treatments partial-refusal warning names WRITE_VALIDATION for a cli | #9044 |
| `BFQ-266` | `in-flight-upstream` | BF-266 - OIDC_FALLBACK_ROLES accepts admin-level roles with no refusal or warnin | #9044 |
| `BFQ-276` | `in-flight-upstream` | BF-276 - DiaBLE entries at a .9995 s fraction are refused | #9044 |
| `BFQ-306` | `in-flight-upstream` | BF-306, BF-307 - a mistyped write setting is not named in the log; a tool the lo | #9044 |
| `BFQ-309` | `in-flight-upstream` | BF-309 - an update that sends null for a number field leaves the old number | #9044 |
| `BFQ-318` | `in-flight-upstream` | BF-318 - in four languages the question before deleting old treatments names ano | #9044 |
| `BFQ-319` | `in-flight-upstream` | BF-319 - a slow Pushover answer makes an acknowledgement on the phone not snooze | #9044 |
| `BFQ-320` | `in-flight-upstream` | BF-320 - a Compose database that began on MongoDB 4.4 does not start on the 16.0 | #9044 |
| `BFQ-321` | `in-flight-upstream` | BF-321 - the page skips a reading of 39 when it places a treatment or grades an  | #9044 |
| `BFQ-324` | `in-flight-upstream` | BF-324 - a followed site gets no readings while the source fails to answer for a | #89 |
| `BFQ-348` | `in-flight-upstream` | BF-348 - a Dexcom session that ends early stops the readings for up to a day | #89 |
| `BFQ-358` | `in-flight-upstream` | BF-358 - a copy of a site that reads Glooko gets no data after a restart | #89 |
| `LOOP-UPSTREAM-CARB-EDIT` | `in-flight-upstream` | Loop 3.14.9 drops a carb edit when the record's _id is no longer in its 24 h cac | &mdash; |
| `ADV-CONFIG` | `needs-decision` | The readable-by-world warning, the careportal role, and the two settings behind  | #8746 |
| `ADV-XSS-META` | `needs-decision` | GHSA-5mrq + GHSA-mjp4 - both closed in 15.0.8; metadata is wrong (BF-73, BF-74) | &mdash; |
| `BFQ-264` | `needs-decision` | BF-264 - records 15.0.9 accepted are refused by 16.0.0: decide the migration pat | &mdash; |
| `BFQ-268` | `needs-decision` | BF-268 - the multitenant admin plane has no credential and no Host check | &mdash; |
| `BFQ-269` | `needs-decision` | BF-269 - the multitenant internal listener is unauthenticated in HTTP mode and t | &mdash; |
| `BFQ-95` | `needs-decision` | BF-95 - an uploader clock running ahead delays the stale-data alarm | &mdash; |
| `BFQ-ENV` | `needs-decision` | BF-48, BF-49, BF-50, BF-51 - four ways the configuration surface lies | #8849 |
| `DEPENDABOT-CONFIG` | `needs-decision` | Dependabot runs with no configuration: security PRs target master, and alerts co | &mdash; |
| `MOD-UNITS-CANONICAL` | `needs-decision` | Canonical units at write: spelling only (N1) or mg/dL plus the original (N2), an | &mdash; |
| `MOD-WRITE-VALIDATION-READ` | `needs-decision` | Flag stored records that break a write-validation rule on API v3 reads (read-sid | &mdash; |
| `WS-LAB` | `ready-to-push` | tools/lab/proxy-trust - socket.io (WebSocket) cells on the AR chain (W0-W3) | &mdash; |

### SAFETY reviewer &mdash; 9 items

| id | claimed state | what it is | PR |
|---|---|---|---|
| `BFQ-298` | `in-flight-upstream` | BF-298 - a reading of 39, shown as LOW, raises no low alarm and ends an active o | #9031, #9044 |
| `BFQ-299` | `in-flight-upstream` | BF-299 - an active glucose alarm ends as if glucose had recovered when the readi | #9032 |
| `BFQ-303` | `in-flight-upstream` | BF-303, BF-308 - a decimal comma is misread: dose fields (7,5 becomes 75) and th | #9037, #9044 |
| `BFQ-304` | `in-flight-upstream` | BF-304 - a refused live-connection update answers with a list AndroidAPS 3.4 can | #9044 |
| `BFQ-311` | `in-flight-upstream` | BF-311 - a Loop remote command is sent to the phone once | #9044 |
| `BFQ-312` | `in-flight-upstream` | BF-312 - the reply to a Loop remote command says when it may still have arrived | #9044 |
| `BFQ-314` | `in-flight-upstream` | BF-314 - an alarm threshold that cannot be right turns alarms off without tellin | #9044 |
| `BFQ-315` | `in-flight-upstream` | BF-315 - a decimal comma in the profile editor's carbs absorption rate stores te | #9044 |
| `A7A-7` | `unsettled` | §7a item 7 - the clock question | &mdash; |

<!-- END GENERATED: needs-a-human -->

<a id="the-open-pull-requests"></a>

## Pull requests referenced by the queue

A PR here is the reference recorded on an item awaiting upstream action. A
partial fix can merge while the item remains open. Use the
[reviewer packets](../../reports/reviewer-packets/README.md) for each item's scope.

<!-- BEGIN GENERATED: open-prs -->

| PR | id | branch | what it fixes | who should review |
|---|---|---|---|---|
| **#89** | `BFQ-324` | `claude/readings-keep-coming-20261228` | BF-324 - a followed site gets no readings while the source f | Maintainer |
| **#89** | `BFQ-348` | `claude/readings-keep-coming-20261228` | BF-348 - a Dexcom session that ends early stops the readings | Maintainer |
| **#89** | `BFQ-358` | `claude/readings-keep-coming-20261228` | BF-358 - a copy of a site that reads Glooko gets no data aft | Maintainer |
| **#9031** | `BFQ-298` | `fix/low-alarm-at-39` | BF-298 - a reading of 39, shown as LOW, raises no low alarm  | SAFETY reviewer |
| **#9032** | `BFQ-299` | `fix/hold-alarm-without-readings` | BF-299 - an active glucose alarm ends as if glucose had reco | SAFETY reviewer |
| **#9037** | `BFQ-303` | `claude/rc16-closeout-20261228` | BF-303, BF-308 - a decimal comma is misread: dose fields (7, | SAFETY reviewer |
| **#9044** | `BFQ-265` | `claude/rc16-small-fixes-20261227` | BF-265 - the treatments partial-refusal warning names WRITE_ | Maintainer |
| **#9044** | `BFQ-266` | `claude/rc16-small-fixes-20261227` | BF-266 - OIDC_FALLBACK_ROLES accepts admin-level roles with  | Maintainer |
| **#9044** | `BFQ-276` | `claude/rc16-small-fixes-20261227` | BF-276 - DiaBLE entries at a .9995 s fraction are refused | Maintainer |
| **#9044** | `BFQ-304` | `claude/rc16-small-fixes-20261227` | BF-304 - a refused live-connection update answers with a lis | SAFETY reviewer |
| **#9044** | `BFQ-306` | `claude/rc16-small-fixes-20261227` | BF-306, BF-307 - a mistyped write setting is not named in th | Maintainer |
| **#9044** | `BFQ-309` | `claude/rc16-closeout-20261228` | BF-309 - an update that sends null for a number field leaves | Maintainer |
| **#9044** | `BFQ-311` | `claude/loop-single-send-20261227` | BF-311 - a Loop remote command is sent to the phone once | SAFETY reviewer |
| **#9044** | `BFQ-312` | `claude/loop-single-send-20261227` | BF-312 - the reply to a Loop remote command says when it may | SAFETY reviewer |
| **#9044** | `BFQ-314` | `claude/rc16-small-fixes-20261227` | BF-314 - an alarm threshold that cannot be right turns alarm | SAFETY reviewer |
| **#9044** | `BFQ-315` | `claude/post16-absorption-comma-20261227` | BF-315 - a decimal comma in the profile editor's carbs absor | SAFETY reviewer |
| **#9044** | `BFQ-318` | `claude/rc16-small-fixes-20261227` | BF-318 - in four languages the question before deleting old  | Maintainer |
| **#9044** | `BFQ-319` | `claude/rc16-closeout-20261228` | BF-319 - a slow Pushover answer makes an acknowledgement on  | Maintainer |
| **#9044** | `BFQ-320` | `claude/rc16-closeout-20261228` | BF-320 - a Compose database that began on MongoDB 4.4 does n | Maintainer |
| **#9044** | `BFQ-321` | `claude/rc16-closeout-20261228` | BF-321 - the page skips a reading of 39 when it places a tre | Maintainer |

<!-- END GENERATED: open-prs -->

## Release and multitenant decisions

For the 16.0.0 release, use the [16.0.0 decisions](../../releases/cgm-remote-monitor-16.0.0/decisions.md)
and [testing notes](../../releases/cgm-remote-monitor-16.0.0/testing-notes.md). Record live
alarm delivery, real-rig/cohort and rollback observations against the exact candidate;
`official/dev` is `813db2c64` (2026-12-21), not frozen, and the records say which commit is
measured.
The maintainer coordinates private pre-tag work and staging.

The multitenant series (#8989, #8991, #8992, #8993, #8994) merged to `dev` on 2026-12-18 (`8921ebaa2`, not released); #9017, the beta docs (#9019), #9025 and #9026 followed, and #8898 is closed. #8824 is approved and waits on its checks. Maintainer actions now ([path to the tag](../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md#maintainer-actions-2026-12-21)):

1. Freeze: name the commit to tag, then run path-to-tag items 1 and 4 on it, and the extended CI (item 2) if it is not `31b41e897`, where it passed.
2. Item 5: the empty install and the Compose 5.0 to 6.0 step, with a signed-in browser across the image swap (#9026's session key).
3. Update the private release plan §3 and §4 (they still place PR-D and multitenant later).

Multitenant design questions left after the merge, one topic each (full questions in the
[decisions in force](../30-design/tenancy/decisions-in-force.md#open-design-questions-2026-12-18)):

- **Q-DI-1:** should a single site's API v3 search with no sort order by date first, as multitenant does? ([question](../30-design/tenancy/decisions-in-force.md#q-single-site-v3-default-order))
- **Q-DI-2:** ratify the legacy-move route contract (roadmap §4.5), or keep it proposed? ([question](../30-design/tenancy/decisions-in-force.md#q-legacy-route-contract))
- **Q-DI-3:** for a 24 h C5(1) verdict on the merged tree, rerun the paid soak (about $52–55) or carry the limit for beta? ([question](../30-design/tenancy/decisions-in-force.md#q-soak-verdict))

For the series' measurements, see the
[16.0.0 colophon](../../releases/cgm-remote-monitor-16.0.0/colophon.md). Adopted choices are indexed in the
[decisions in force](../30-design/tenancy/decisions-in-force.md).

## Checking this page against the gates

```bash
make queue-status STATE=ready-to-push
make views-check
```

<!-- BEGIN GENERATED: provenance -->

*Generated from `queue/work-queue.yaml` by `tools/queue/emit_views.py`. Manifest `measured_at` **2026-12-18**, against cgm-remote-monitor-official `85ae1bf4d` and this repository at `0e45ffe0`. Every state above is a **claim** about what the gates will say &mdash; `make queue-status` is the measurement.*

<!-- END GENERATED: provenance -->
