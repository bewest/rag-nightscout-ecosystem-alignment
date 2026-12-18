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

# Review packet — BFQ-275 (PR #9017)

**BF-275 - xDrip+ treatments with non-Latin digit times are refused**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `codex/bf275-v1-timestamp-digits` |
| base | `official/dev@8921ebaa2` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-275` is the measurement |
| semver | `patch` |
| register entries | `BF-275` |

## What this changes

API v1 treatment and activity created_at digit normalisation, with a
deployment-wide opt-out.

## Why that semver

Accepts a time form that is now refused; nothing accepted today changes.

## What an operator would notice

> xDrip+ treatments from phones in some languages are stored instead of
> refused.

## Who should review this, and why

maintainer

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The product branch carries private MongoDB HTTP tests for treatment PUT
  and activity POST. The alignment queue has no runner for this product
  branch; CI runs them on #9017.

## Evidence

- [`releases/cgm-remote-monitor-16.0.0/contents.md`](../../releases/cgm-remote-monitor-16.0.0/contents.md)

## Notes carried on the item

2026-12-18: reproduced on Android API 33 and against the RC baseline;
independent HTTP and storage replay passed on the branch, now open as #9017.
See the release testing record for full-suite and PR-check results.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-275` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
