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

# Review packet — BFQ-312 (PR #9044)

**BF-312 - the reply to a Loop remote command says when it may still have
arrived**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/loop-single-send-20261227` |
| base | `official/dev@31137ec29` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-312` is the measurement |
| semver | `patch` |
| register entries | `BF-312` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

One commit; lib/server/loop.js and lib/api2/loop-notification-errors.js, for
Loop remote commands.

## Why that semver

Corrects a reply that is also in 15.0.9.

## What an operator would notice

> When it is not known whether a command arrived, the reply says so and asks
> the caregiver to check Loop first.

## Who should review this, and why

SAFETY (remote dosing). Maintainer, plus one reviewer who is not the author,
and a live check on a phone.

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q "not known whether" claude/loop-single-send-20261227 -- l`** &nbsp;·&nbsp; kind: `static`

the branch has the reply for a command whose arrival is not known. A presence
check only; the behaviour is tested by tests/loop-single-send.test.js on the
branch.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- Live send, cancel and lost-connection checks on a phone (path-to-tag item
  6) need a person and a device.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: filed
from the Loop single-send lane. Full suite on 9e0cbd9c7: 9985 passing, 1138
pending, 0 failing (MongoDB 8.0.34); 19 of its 22 new tests fail on 31137ec29.
Also in 15.0.9. Same commit as BFQ-311. Not pushed.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-312` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
