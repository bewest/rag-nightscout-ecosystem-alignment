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

# Review packet — MT-R4-PAID-3K-APPROVAL

**Round 4 to track 2: approve the shape of the paid 3k readiness run (venue,
budget ceiling, stop point)**

| | |
|---|---|
| repository | `rag-nightscout-ecosystem-alignment` |
| branch | `` |
| base | `main@05bf0c3480` |
| claimed state | `needs-decision` — a claim; `make queue-status ID=MT-R4-PAID-3K-APPROVAL` is the measurement |
| semver | `n/a` |

## What this changes

No code. A spending approval for paid dedicated nodes; K4 fills in the figures
from the round-4 freeze.

## Why that semver

unreleased multitenant preview

## Who should review this, and why

maintainer

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- A decision, not a property. K4 proposes the plan (C5(4)): paid dedicated
  nodes for the 3k readiness case (deep slice, followers, rolling restart,
  the C5(1) gates, two runs from fresh restores) with time, budget, ceiling
  and stop point. Nothing is spent before approval.

## Evidence

- [`docs/30-design/tenancy/contracts.md`](../../docs/30-design/tenancy/contracts.md)
- [`docs/30-design/tenancy/execution-log.md`](../../docs/30-design/tenancy/execution-log.md)

## Notes carried on the item

Gate into track 2: migration (lane M) and day-2 operations start once good 3k
runs are observed (performance-track-first; round4-storage-before-track2).
Raised before the round-4 freeze so K4's proposal goes straight to a run.
Agreeing the shape now (venue, ceiling, stop point) is the decision; K4's
figures fill it. Local inputs: PLAN-K-paid-3k-20261129.md (withdrawn, K4 input
only), BRIEF-H4K4-round4-fixture-campaign-20261129.md.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=MT-R4-PAID-3K-APPROVAL` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-09-27, against cgm-remote-monitor-official `7000eb18`.*
