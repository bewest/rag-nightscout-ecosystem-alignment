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

# Review packet — BFQ-299 (PR #9032)

**BF-299 - an active glucose alarm ends as if glucose had recovered when the
readings stop**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `fix/hold-alarm-without-readings` |
| base | `official/dev@813db2c64` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-299` is the measurement |
| semver | `patch` |
| register entries | `BF-299` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

lib/notifications.js process and processGroup, the step every alarm passes
through; the hold applies to the default (glucose) group only.

## Why that semver

Changes when an existing alarm ends; no setting changes.

## What an operator would notice

> A glucose alarm stays on when readings stop, until a new reading, a snooze
> or a logged treatment. Until the fix is released, a quiet Nightscout page
> is not proof that glucose has recovered.

## Who should review this, and why

SAFETY. Maintainer, plus one reviewer who is not the author.

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The fix is on a contributor's fork and carries its own tests, which fail
  on 813db2c64 and pass with the fix. No alignment runner covers a fork
  branch; when it merges, gate on official/dev ancestry of the merge.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)
- [`releases/cgm-remote-monitor-16.0.0/path-to-tag.md`](../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md)

## Notes carried on the item

2026-12-25: filed from #9032 (head 9df46a44a), reproduced at module level on
813db2c64 and v15.0.9. Review points are in path-to-tag (review of #9032).
Same merge checks as BFQ-298. Admission to the 16.0.0 freeze is the
maintainer's call; decide before RT-16-LIVE-ALARMS runs.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-299` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
