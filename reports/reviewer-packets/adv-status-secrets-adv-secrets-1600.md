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

# Review packet — ADV-STATUS-SECRETS

**adv/secrets-1600 - websocket status filters settings as REST does (BF-251,
GHSA-9f89, GHSA-2cmq)**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `adv/secrets-1600` |
| base | `official/dev@79144cbd0` |
| claimed state | `ready-to-push` — a claim; `make queue-status ID=ADV-STATUS-SECRETS` is the measurement |
| semver | `patch` |
| register entries | `BF-251` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

1 commit 6ce8f3248, 4 files, +138/-5: lib/server/client-settings.js (new),
lib/server/websocket.js, lib/api/status.js, one test file. REST output
unchanged.

## Why that semver

The socket status stops carrying keys the REST status already withholds; no
setting or route changes.

## What an operator would notice

> Some private settings, such as the key Loop uses to send push
> notifications, could be read by anyone viewing the site's live connection,
> even though the site's status page already hid them. After this fix the
> live connection hides them too. If you use Loop push notifications, your
> setup does not change.

## Who should review this, and why

maintainer, plus one reviewer who has not merged their own work here

## What was measured

**Nothing runnable.** Every gate on this item is an explicit `no-gate:` marker. Read the next section as the whole evidence picture, not as a caveat on it.

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The instrument is tests/websocket.status-secrets.test.js on the branch
  (0/2 with a pass-through helper, 2/2 restored). A gate reading
  official/dev is added when the branch merges.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

Candidate 2026-12-05: cand/adv-1600 8c3bf91ba (official/dev 79144cbd0 + the
five ADV branches, no conflicts), full npm test 6396 passing / 3 pending / 0
failing on MongoDB 8.0.34, Node 22.23.4; the two new socket test files
together 22 passing. Brief and lane record: /mnt/data/nightscout-
workspace/artifacts/handoffs/BRIEF-ADV-1600-20261205.md and HANDOFF-
ADV-1600-20261205.md (local). The advisory has no private fork yet; the
maintainer creates one before pushing. Mechanism only until a release with the
fix ships and the advisory is published.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=ADV-STATUS-SECRETS` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-09-27, against cgm-remote-monitor-official `7000eb18`.*
