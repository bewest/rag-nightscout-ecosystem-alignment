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

# Review packet — BFQ-265 (PR #9044)

**BF-265 - the treatments partial-refusal warning names WRITE_VALIDATION for a
clinical-field refusal**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-small-fixes-20261227` |
| base | `official/dev@8921ebaa2` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-265` is the measurement |
| semver | `patch` |
| register entries | `BF-265` |

## What this changes

lib/api/treatments/index.js validationWarning exclusion list (one rule name)
plus one test.

## Why that semver

Message text on an existing 200/400 reply; no status or body shape change.

## What an operator would notice

> A refused treatment in a batch is reported with a warning that no longer
> points at a setting that is already off.

## Who should review this, and why

maintainer

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q "r.rule === 'clinical-field'" claude/rc16-small-fixes-202`** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: built as
fbe6ff3a4 on claude/rc16-small-fixes-20261227, not pushed. That branch at
bcf9e5f13 joined with the dependency, Loop and CI image branches: full suite
10037 passing, 1138 pending, 0 failing (MongoDB 8.0.34). 2026-12-18: filed
from the RC 16.0.0 single-site review, reproduced. Not in any release; 15.0.9
is not affected. Nothing fixed, nothing pushed.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-265` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
