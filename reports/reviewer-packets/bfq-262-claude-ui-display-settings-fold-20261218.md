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

# Review packet — BFQ-262

**BF-262 - the multitenant page server renders each tenant's pages with that
tenant's display settings, as a single site does**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `claude/ui-display-settings-fold-20261218` |
| base | `claude/stock-serving-pr-mt-fold-20261218@7b080310d` |
| claimed state | `ready-to-push` — a claim; `make queue-status ID=BFQ-262` is the measurement |
| semver | `patch` |
| register entries | `BF-262` |

## What this changes

lib/server/serve/ui.js render settings and ui-registry.js config parsing (the
deployment `theme` field); the ui role's tests; the deploy binding's
UI_PUBLIC_CONFIG rendering drops `theme`.

## Why that semver

Multitenant-only role, not released; restores single-site behaviour.

## What an operator would notice

> A multitenant tenant's pages open with the tenant's own theme, colour
> palette and reading style from the first paint, including the Classic
> (2014) page's layout, as on a single site. The ui config loses its `theme`
> field.

## Who should review this, and why

maintainer

## What was measured

**`tools/queue/gates/bfq262-serve-ui.sh 5a57584e4`** &nbsp;·&nbsp; kind: `unit`

`npx mocha tests/serve-ui.test.js -g "BF-262"` on a git archive of the fix
commit, own npm ci, dead Mongo port: the four BF-262 tests (THEME
immersive/reserved/2014 and PALETTE high-contrast render as a single site
does, settings read afresh per page, 503 when unreadable, retired `theme`
refused) pass

**`git -C externals/cgm-remote-monitor-official cat-file -e 5a57584e4:migrations/postgres/0009_ui_display_setting`** &nbsp;·&nbsp; kind: `static`

the fix commit carries the forward migration 0009 (red on the folded base
7b080310d, which has no 0009)

## What these gates do NOT prove

*No `no-gate:` markers on this item — every declared property has a runnable measurement. That is rare in this manifest and worth confirming rather than assuming.*

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-17: filed from lane STOCK-SERVING-CORE's reading (ui moved into core
at f68a48aff); reproduced at the template level. Open question for the fix
lane: where the ui reads a tenant's THEME, PALETTE and READINGS (the api's
status settings path or the tenant settings store), without giving the ui more
database access than it has. 2026-12-17: maintainer asked for the fix now;
lane UI-DISPLAY-SETTINGS dispatched (local brief BRIEF-UI-DISPLAY-
SETTINGS-20261218.md); the prepaid shake-out folds it in if complete before
its build. 2026-12-17: fixed on claude/ui-display-settings-20261218 296c71218
(local HANDOFF-UI-DISPLAY-SETTINGS-20261218.md). Migration 0009 (two column
grants to nightscout_ui) is the forward-only migration C3(7) requires for a
measured correctness defect after the freeze. Remaining: merge into the stack
and the prepaid shake-out. 2026-12-18: the unpushed stack was folded so
version 1 of the ui config never enters core (local HANDOFF-
UI-V1-FOLD-20261218.md): BF-262 is now 5a57584e4 on claude/ui-display-
settings-fold-20261218, on the folded merge 7b080310d; 296c71218 and the
retire branch d1de2c2ce are superseded, not to be pushed. 2026-12-18
(maintainer ruling B3): the instrument is now a runnable gate,
tools/queue/gates/bfq262-serve-ui.sh; control = the fix's test file on base
code 7b080310d (4 failing); the existence check is kept as the second gate.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-262` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
