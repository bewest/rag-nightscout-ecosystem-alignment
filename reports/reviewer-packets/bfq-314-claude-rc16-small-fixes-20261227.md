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

# Review packet — BFQ-314 (PR #9044)

**BF-314 - an alarm threshold that cannot be right turns alarms off without
telling the operator**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-small-fixes-20261227` |
| base | `official/dev@31137ec29` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-314` is the measurement |
| semver | `patch` |
| register entries | `BF-314` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

lib/settings.js, for BG_HIGH, BG_TARGET_TOP, BG_TARGET_BOTTOM and BG_LOW.

## Why that semver

Corrects behaviour that is also in 15.0.9.

## What an operator would notice

> Nightscout tells the operator when an alarm threshold cannot be right, and
> the alarm keeps working at the default threshold.

## Who should review this, and why

SAFETY (alarms). Maintainer, plus one reviewer who is not the author.

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q "Check your glucose alarm thresholds" claude/rc16-small-f`** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: built as
bcf9e5f13 on claude/rc16-small-fixes-20261227, not pushed. That branch at
bcf9e5f13 joined with the dependency, Loop and CI image branches: full suite
10037 passing, 1138 pending, 0 failing (MongoDB 8.0.34). 2026-12-27: filed
from the multitenant heartbeat lane; the low side and 15.0.9 measured when
filing. Not proposed for 16.0.0. Falling back to the default is a proposal,
not ruled. Related: BF-67, BF-86. 2026-12-27, later: widened to numbers out of
range, measured on 15.0.9 and 31137ec29 with the same result. A check for "not
a number" alone would miss a mmol/L value on a mg/dL site. The maintainer has
been asked whether 16.0.0 should show a notice without changing alarms.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-314` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
