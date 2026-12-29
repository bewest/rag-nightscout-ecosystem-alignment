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

# Review packet — BFQ-358 (PR #89)

**BF-358 - a copy of a site that reads Glooko gets no data after a restart**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/readings-keep-coming-20261228` |
| base | `nightscout-connect chore/start-0.1.2@3b863af` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-358` is the measurement |
| semver | `patch` |
| register entries | `BF-358` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

nightscout-connect lib/outputs/glooko-checkpoint.js and
lib/sources/nightscout.js, then the pin in cgm-remote-monitor.

## Why that semver

A defect fix; no setting changes.

## What an operator would notice

> A site that copies from a Nightscout site which reads Glooko keeps
> receiving readings after a restart. A copy that has already stopped starts
> again after the update.

## Who should review this, and why

Maintainer.

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The branch is in a local nightscout-connect clone; its own tests check it.
  A gate needs the released package.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in nightscout-connect #89 (e40554fc7), open; its base is the #88
branch. 2026-12-28: built as 0769c669d, c756799c8 and e40554fc7 on the branch
of BF-324 and BF-348; an independent review on real servers found nothing that
holds it. Same release, 0.1.2, and the same pin.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-358` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
