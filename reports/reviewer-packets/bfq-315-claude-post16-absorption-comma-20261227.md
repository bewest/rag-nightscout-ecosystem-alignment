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

# Review packet — BFQ-315 (PR #9044)

**BF-315 - a decimal comma in the profile editor's carbs absorption rate stores
ten times the rate**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/post16-absorption-comma-20261227` |
| base | `official/dev@31137ec29` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-315` is the measurement |
| semver | `patch` |
| register entries | `BF-315` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

lib/profile/profileeditor.js and views/profileindex.html, one field.

## Why that semver

Corrects a field that is also wrong in 15.0.9.

## What an operator would notice

> The carbs absorption rate in the profile editor accepts a decimal comma,
> and names text it cannot read.

## Who should review this, and why

SAFETY (dosing settings). Maintainer, plus one reviewer who is not the author.

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q "rate may be empty" claude/post16-absorption-comma-202612`** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: built as
b2d9861b4 on the small fixes branch 77cda63eb, which it needs. Approved to
hold until the tag; recommended for 16.0.0 with BF-308, not ruled. Joined in
scratch with the four 16.0.0 branches (small fixes, dependencies, Loop single
send, CI mirror), the BF-309 branch and the other three held branches: full
suite in five parts 10027 passing, 1138 pending, 0 failing (Node 22.24.0,
MongoDB 8.0.34); careportal, reports and profile browser tests 114 passing in
each of Chromium, Firefox and WebKit. Not pushed; held until the tag.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-315` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
