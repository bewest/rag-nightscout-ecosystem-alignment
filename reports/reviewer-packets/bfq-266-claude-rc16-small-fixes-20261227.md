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

# Review packet — BFQ-266 (PR #9044)

**BF-266 - OIDC_FALLBACK_ROLES accepts admin-level roles with no refusal or
warning**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/rc16-small-fixes-20261227` |
| base | `official/dev@8921ebaa2` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-266` is the measurement |
| semver | `patch` |
| register entries | `BF-266` |

## What this changes

lib/human-session identity-list, provision and mongo fallback path; single
sites that enable OIDC only. Release notes carry the warning meanwhile.

## Why that semver

Start-time refusal or warning on an optional setting that ships for the first
time in 16.0.0.

## What an operator would notice

> A site that enables sign-in through an identity provider and sets a
> fallback role gives that role to anyone who can sign in at the provider;
> use a read-only role there.

## Who should review this, and why

maintainer

## What was measured

**`git -C externals/cgm-remote-monitor-official grep -q "readsOnly" claude/rc16-small-fixes-20261227 -- lib/human`** &nbsp;·&nbsp; kind: `static`

The fix is on the branch. A presence check only; the branch's own tests check
the behaviour.

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-29: in #9044 (closeout branch, 9c5dc2630), open. 2026-12-27: built as
066f9a427 on claude/rc16-small-fixes-20261227, not pushed. That branch at
bcf9e5f13 joined with the dependency, Loop and CI image branches: full suite
10037 passing, 1138 pending, 0 failing (MongoDB 8.0.34). 2026-12-18: filed
from the RC 16.0.0 security review (handoff REVIEW-RC16-SECURITY-20261218,
local), reproduced. Not in any release; 15.0.9 is not affected. Nothing fixed,
nothing pushed.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-266` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
