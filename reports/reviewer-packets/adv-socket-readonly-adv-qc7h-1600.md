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

# Review packet — ADV-SOCKET-READONLY

**adv/qc7h-1600 - socket update, unset and remove honour the read-only flag
(BF-250, GHSA-qc7h)**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `adv/qc7h-1600` |
| base | `official/dev@79144cbd0` |
| claimed state | `ready-to-push` — a claim; `make queue-status ID=ADV-SOCKET-READONLY` is the measurement |
| semver | `patch` |
| register entries | `BF-250` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

1 commit e98f31c35 on official/dev 79144cbd0, 11 files, +408/-16:
lib/server/record-read-only.js (new, one predicate), lib/storage/write-
intent.js (readOnly refuse rule before ID-Q3's deleted check),
lib/server/websocket.js (three handlers answer the refusal slot), API v3
update/delete call the shared predicate (no behaviour change), tests. 1768
passing / 0 failing across the socket, API v3 and write-step suites (81 files,
MongoDB 8.0.34); prcheck OK.

## Why that semver

A socket write to a locked record is refused instead of applied; no setting,
field or route is added.

## What an operator would notice

> Records that an app has locked against changes could still be changed or
> removed through the live connection by someone with write access. After
> this fix the live connection refuses those changes, as the REST API
> already does. Nothing changes for records that are not locked.

## Who should review this, and why

maintainer, plus one reviewer who has not merged their own work here

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The instrument is the branch's tests/websocket.read-only.test.js (red
  control: 7 passing / 9 failing with the guards removed, 16 passing
  restored). A static gate reading the branch head adds nothing until the
  branch reaches official/dev; then a gate reads official/dev for the
  readOnly refuse rule.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

Candidate 2026-12-05: cand/adv-1600 8c3bf91ba (official/dev 79144cbd0 + the
five ADV branches, no conflicts), full npm test 6396 passing / 3 pending / 0
failing on MongoDB 8.0.34, Node 22.23.4; the two new socket test files
together 22 passing. Brief: /mnt/data/nightscout-
workspace/artifacts/handoffs/BRIEF-ADV-1600-20261205.md (local). Disclosure:
live on 15.0.9, so mechanism only in this repository until a release with the
fix ships and the advisory is published.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=ADV-SOCKET-READONLY` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-09-27, against cgm-remote-monitor-official `7000eb18`.*
