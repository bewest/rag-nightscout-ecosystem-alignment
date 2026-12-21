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

### Maintainer &mdash; 13 items

| id | claimed state | what it is | PR |
|---|---|---|---|
| `BFQ-275` | `in-flight-upstream` | BF-275 - xDrip+ treatments with non-Latin digit times are refused | #9017 |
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

### SAFETY reviewer &mdash; 1 item

| id | claimed state | what it is | PR |
|---|---|---|---|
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
| **#9017** | `BFQ-275` | `codex/bf275-v1-timestamp-digits` | BF-275 - xDrip+ treatments with non-Latin digit times are re | Maintainer |

<!-- END GENERATED: open-prs -->

## Release and multitenant decisions

For the 16.0.0 release, use the [16.0.0 decisions](../../releases/cgm-remote-monitor-16.0.0/decisions.md)
and [testing notes](../../releases/cgm-remote-monitor-16.0.0/testing-notes.md). Record live
alarm delivery, real-rig/cohort and rollback observations against the exact candidate;
`official/dev` is `87a0c701f` (2026-12-18), not frozen, and the records say which commit is
measured.
The maintainer coordinates private pre-tag work and staging.

The multitenant series (#8989, #8991, #8992, #8993, #8994) merged to `dev` on 2026-12-18 (`8921ebaa2`, not released). Maintainer actions now:

1. Merge #9017 and the beta docs branch, freeze, then run path-to-tag items 1, 2, 4 and 5 once on the frozen tree ([path to the tag](../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md#maintainer-actions-after-the-series-merge-2026-12-18)).
2. Update the private release plan §3 and §4 (they still place PR-D and multitenant later).
3. Close #8898 (the pile) with links to the five PRs and the equivalence record ([C7(12)](../30-design/tenancy/contracts.md#c7-round-process)); a draft comment is in the local handoffs.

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
