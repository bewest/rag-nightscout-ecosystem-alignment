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

# Review packet — BFQ-324 (PR #89)

**BF-324 - a followed site gets no readings while the source fails to answer for
anything else**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/readings-keep-coming-20261228` |
| base | `nightscout-connect chore/start-0.1.2@3b863af` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-324` is the measurement |
| semver | `patch` |
| register entries | `BF-324` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

nightscout-connect lib/sources/nightscout.js, then the pin in cgm-remote-
monitor.

## Why that semver

A defect fix; no setting changes.

## What an operator would notice

> A site that copies from another Nightscout site keeps receiving glucose
> readings when the other site cannot answer for treatments, device status
> or profiles.

## Who should review this, and why

Maintainer.

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The branch is in a local nightscout-connect clone; its own tests check it
  (386 passing on Node 22 and 24). A gate needs the released package.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in nightscout-connect #89 (e40554fc7), open; its base is the #88
branch. 2026-12-28: filed from lane mt-follow-finish, single-site measurement
on both versions. Needs a nightscout-connect release. Recovery times and two
proposed forms of the fix are in the register; neither is built. Whether it
joins 16.0.0 or 16.0.x is not ruled. 2026-12-28: built as 17bd3aa13, not
pushed; two independent reviews, nothing holds it. After nightscout-connect
#88: pull request, release 0.1.2, then the pin in cgm-remote-monitor.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-324` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
