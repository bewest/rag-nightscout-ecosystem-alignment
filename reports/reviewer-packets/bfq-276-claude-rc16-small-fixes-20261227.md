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

# Review packet — BFQ-276 (PR #9044)

**BF-276 - DiaBLE entries at a .9995 s fraction are refused**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-small-fixes-20261227` |
| base | `official/dev@8921ebaa2` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-276` is the measurement |
| semver | `patch` |
| register entries | `BF-276` |

## What this changes

lib/server/clinical-fields.js date/dateString agreement check.

## Why that semver

Widens one comparison at the boundary; nothing accepted today changes.

## What an operator would notice

> An occasional DiaBLE glucose reading is stored instead of refused.

## Who should review this, and why

maintainer

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q "must not differ by more than one second" claude/rc16-sma`** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md`](../../releases/cgm-remote-monitor-16.0.0/client-impact-8921ebaa2.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: built as
24b0a12a1 on claude/rc16-small-fixes-20261227, not pushed. That branch at
bcf9e5f13 joined with the dependency, Loop and CI image branches: full suite
10037 passing, 1138 pending, 0 failing (MongoDB 8.0.34). 2026-12-18: filed
from the RC 16.0.0 client cross-reference. Not in any release; 15.0.9 is not
affected. Nothing fixed, nothing pushed.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-276` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
