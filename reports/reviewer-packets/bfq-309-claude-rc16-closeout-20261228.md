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

# Review packet — BFQ-309 (PR #9044)

**BF-309 - an update that sends null for a number field leaves the old number**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-closeout-20261228` |
| base | `official/dev@31137ec29` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-309` is the measurement |
| semver | `patch` |
| register entries | `BF-309` |

## What this changes

lib/server/clinical-fields.js, for API v3 PATCH and the socket's dbUpdate.

## Why that semver

Restores what 15.0.9 does.

## What an operator would notice

> Clearing a number in an app clears it on Nightscout too.

## Who should review this, and why

Maintainer.

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q 'An update removes a field sent as null' claude/rc16-clos`** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: filed
from the AndroidAPS review. Deferred to after 16.0.0 by the maintainer the
same day. Named in the 16.0.0 release notes. A branch stacked on the small
fixes branch is being prepared. 2026-12-27, later: built as 7bd96ee05 on
claude/post16-null-clears-number-20261227; not pushed. Full suite on that
commit: 9981 passing, 1138 pending, 0 failing (MongoDB 8.0.34). 2026-12-28:
ruled into 16.0.0 by the maintainer and merged into the closeout branch; not
pushed.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-309` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
