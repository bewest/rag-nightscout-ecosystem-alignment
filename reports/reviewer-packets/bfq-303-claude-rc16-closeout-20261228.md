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

# Review packet — BFQ-303 (PR #9037)

**BF-303, BF-308 - a decimal comma is misread: dose fields (7,5 becomes 75) and
the profile editor (0,85 becomes 0)**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-closeout-20261228` |
| base | `official/dev@31137ec29` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-303` is the measurement |
| semver | `patch` |
| register entries | `BF-303`, `BF-308`, `BF-353`, `BF-366` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

views/index.html dose fields, lib/client/careportal.js,
lib/client/boluscalc.js and a small parser.

## Why that semver

Reads input that was misread; no setting changes.

## What an operator would notice

> A dose typed with a decimal comma, such as 7,5, is read as 7.5. Until the
> fix is released, type a decimal point and check the amount in the
> confirmation before you save.

## Who should review this, and why

SAFETY (dosing). Maintainer, plus one reviewer who is not the author.

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The fix is on a contributor's fork and carries its own browser tests. No
  alignment runner covers a fork branch; when it merges, gate on
  official/dev ancestry of the merge.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)
- [`releases/cgm-remote-monitor-16.0.0/path-to-tag.md`](../../releases/cgm-remote-monitor-16.0.0/path-to-tag.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. BF-353 completed in
65b75a6c5; BF-366 fixed in 54db3a821; CI passed 2026-12-31. 2026-12-26, later:
#9037 merged onto 31137ec29 passes its browser tests on three engines but
fails the page size test (429,873 bytes against 429,700), so it needs dev
merged in and the limit moved. It does not cover the profile editor (BF-308),
which has no fix yet. 2026-12-26: filed from issue #9033 and #9037 (head
0bc7c5aec). Merges cleanly on dev 31137ec29, alone and after #9031, #9032 and
#9036 (git merge-tree). Admission to the 16.0.0 freeze is the maintainer's
call.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-303` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
