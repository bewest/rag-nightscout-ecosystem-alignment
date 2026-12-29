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

# Review packet — BFQ-319 (PR #9044)

**BF-319 - a slow Pushover answer makes an acknowledgement on the phone not
snooze the site**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-closeout-20261228` |
| base | `official/dev@31137ec29` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-319` is the measurement |
| semver | `patch` |
| register entries | `BF-319` |

## What this changes

lib/server/pushover-client.js, the request time limit.

## Why that semver

A defect fix; no setting changes.

## What an operator would notice

> Acknowledging a Pushover alarm snoozes the site also when Pushover answers
> slowly, as in 15.0.9.

## Who should review this, and why

Maintainer.

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q 'REQUEST_TIMEOUT_MS = 30000' claude/rc16-closeout-2026122`** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: filed
from the multitenant push review; compared with 15.0.9 at module level, new
since 15.0.9. Recommended for 16.0.0 as a one-number change, not ruled.
2026-12-28: built on claude/rc16-closeout-20261228, not pushed, at the request
of the maintainer for one closeout pull request.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-319` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
