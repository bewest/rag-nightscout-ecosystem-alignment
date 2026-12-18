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

### Maintainer &mdash; 11 items

| id | claimed state | what it is | PR |
|---|---|---|---|
| `BFQ-261` | `in-flight-upstream` | BF-261 - the Docker image's browser bundle is built for the supported-browser li | #9008 |
| `LOOP-UPSTREAM-CARB-EDIT` | `in-flight-upstream` | Loop 3.14.9 drops a carb edit when the record's _id is no longer in its 24 h cac | &mdash; |
| `ADV-CONFIG` | `needs-decision` | The readable-by-world warning, the careportal role, and the two settings behind  | #8746 |
| `ADV-XSS-META` | `needs-decision` | GHSA-5mrq + GHSA-mjp4 - both closed in 15.0.8; metadata is wrong (BF-73, BF-74) | &mdash; |
| `BFQ-95` | `needs-decision` | BF-95 - an uploader clock running ahead delays the stale-data alarm | &mdash; |
| `BFQ-ENV` | `needs-decision` | BF-48, BF-49, BF-50, BF-51 - four ways the configuration surface lies | #8849 |
| `DEPENDABOT-CONFIG` | `needs-decision` | Dependabot runs with no configuration: security PRs target master, and alerts co | &mdash; |
| `MOD-UNITS-CANONICAL` | `needs-decision` | Canonical units at write: spelling only (N1) or mg/dL plus the original (N2), an | &mdash; |
| `MOD-WRITE-VALIDATION-READ` | `needs-decision` | Flag stored records that break a write-validation rule on API v3 reads (read-sid | &mdash; |
| `BFQ-262` | `ready-to-push` | BF-262 - the multitenant page server renders each tenant's pages with that tenan | &mdash; |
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
| **#9008** | `BFQ-261` | `fix/16-docker-browserslist` | BF-261 - the Docker image's browser bundle is built for the  | Maintainer |

<!-- END GENERATED: open-prs -->

## Release and multitenant decisions

For the closing single-tenant release, use the [16.0.0 decisions](../../releases/cgm-remote-monitor-16.0.0/decisions.md)
and [testing notes](../../releases/cgm-remote-monitor-16.0.0/testing-notes.md). Record live
alarm delivery, real-rig/cohort and rollback observations against the exact candidate;
`official/dev` has moved past the named candidate `7c1ba8c08`, and the records say which commit is
measured.
The maintainer coordinates private pre-tag work and staging.

For the multitenant series (#8995), check the measured head and remaining evidence in the
[execution log](../30-design/tenancy/execution-log.md) before requesting review
or proposing publication. Adopted choices are indexed in the
[decisions in force](../30-design/tenancy/decisions-in-force.md).

## Checking this page against the gates

```bash
make queue-status STATE=ready-to-push
make views-check
```

<!-- BEGIN GENERATED: provenance -->

*Generated from `queue/work-queue.yaml` by `tools/queue/emit_views.py`. Manifest `measured_at` **2026-12-18**, against cgm-remote-monitor-official `85ae1bf4d` and this repository at `0e45ffe0`. Every state above is a **claim** about what the gates will say &mdash; `make queue-status` is the measurement.*

<!-- END GENERATED: provenance -->
