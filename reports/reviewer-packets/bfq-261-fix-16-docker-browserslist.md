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

# Review packet — BFQ-261 (PR #9008)

**BF-261 - the Docker image's browser bundle is built for the supported-browser
list**

| | |
|---|---|
| repository | `cgm-remote-monitor` |
| branch | `fix/16-docker-browserslist` |
| base | `official/dev@85ae1bf4d` |
| claimed state | `in-flight-upstream` — a claim; `make queue-status ID=BFQ-261` is the measurement |
| semver | `patch` |
| register entries | `BF-261` |
| operator exposure | **reaches an operator on today's release** |

## What this changes

Dockerfile builder COPY and .dockerignore only (commit 507f513fa). Changes the
compiled browser bundles in the Docker image; installs that build outside
Docker already use the list.

## Why that semver

Packaging fix; the image now matches the supported-browser list the repository
already declares.

## What an operator would notice

> Sites run from the Docker image serve browser code that older supported
> iPhones and iPads can run again (read-derived; no device run). Bundles
> grow by about 6% (bundle.app.js 1,025,470 to 1,086,755 B on dev). No
> setting changes.

## Who should review this, and why

maintainer, plus someone who can open a site on an older iPhone or iPad

## What was measured

**`git -C externals/cgm-remote-monitor-official show 507f513fa:Dockerfile | grep -q 'COPY .*\.browserslistrc' && `** &nbsp;·&nbsp; kind: `static`

the fix commit copies .browserslistrc into the builder and does not ignore it
(red on official/dev 85ae1bf4d, which ignores it and never copies it)

## What these gates do NOT prove

*Each of these is the author recording, at the time, a property they could not measure. This is the reviewer's worklist.*

- The instrument is a parse-level check of every bundle in the built image
  (acorn, lowest ECMAScript version that parses): dev 85ae1bf4d app/clock
  ES2022, admin/profile/reports ES2020; with the fix all ES2015. Lab outputs
  stay outside Git.

## Evidence

- [`docs/30-design/remedial/nightscout-backfix-register.md`](../../docs/30-design/remedial/nightscout-backfix-register.md)

## Notes carried on the item

2026-12-17: filed and fixed on a local branch; not pushed. Reproduced on the
published 15.0.9 image (rebuild is byte-identical; bundle.app.js needs
ES2020). Ships as its own small PR to dev so 16.0.0 carries it; the
multitenant stack inherits it through dev (its stock image drops the
.dockerignore line already but still lacks the COPY; lane STOCK-SERVING-CORE
adds it). 2026-12-18: pushed by the maintainer; PR #9008 opened against dev.

---

## Before you approve

- [ ] Re-read **what these gates do NOT prove**. A gate can pass for the wrong reason; two in this project did, and both were green.
- [ ] If the diff changes what an existing test expects, confirm the reason is stated **in the diff**, where a reviewer sees it.
- [ ] `make queue-status ID=BFQ-261` — do the gates still agree with the claimed state?
- [ ] **Do not merge, push or tag.** Publication is a separate, deliberate human act; pushing `dev` or `master` builds and publishes a Docker image.

*Generated from `queue/work-queue.yaml`, `measured_at` 2026-12-18, against cgm-remote-monitor-official `85ae1bf4d`.*
