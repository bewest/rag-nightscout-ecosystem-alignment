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

# Review packet — BFQ-304 (PR #9044)

**BF-304 - a refused live-connection update answers with a list AndroidAPS 3.4
cannot read**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-small-fixes-20261227` |
| base | `official/dev@31137ec29` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-304` is the measurement |
| semver | `patch` |
| register entries | `BF-304` |

## What this changes

The refusal replies in lib/server/socket-write-handlers.js, and any page code
that reads them.

## Why that semver

Corrects behaviour that is only on dev.

## What an operator would notice

> AndroidAPS 3.4 keeps running when Nightscout refuses one of its updates.

## Who should review this, and why

SAFETY (a phone app that can stop). Maintainer, plus one reviewer who is not
the author.

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q "function refusedReply" claude/rc16-small-fixes-20261227 `** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: built as
09b92b161 on claude/rc16-small-fixes-20261227, not pushed. That branch at
bcf9e5f13 joined with the dependency, Loop and CI image branches: full suite
10037 passing, 1138 pending, 0 failing (MongoDB 8.0.34). 2026-12-26: filed
from the consumer review. Recommended before the 16.0.0 tag; the maintainer
has not ruled.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-304` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
