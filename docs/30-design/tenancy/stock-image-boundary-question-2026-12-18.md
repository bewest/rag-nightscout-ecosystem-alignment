# Decision question: what the stock image must run before the multitenant merge (2026-12-18)

*Contributor-facing. Status: **decided 2026-12-17 (maintainer): option A.** Lanes STOCK-SERVING-CORE, STOCK-SERVING-DEPLOY and STOCK-SERVING-SHAKEOUT carried it out (local briefs under `artifacts/handoffs/`); the core part merged with #8994 (`official/dev` `8921ebaa2`, 2026-12-18). One topic: the boundary between core
(cgm-remote-monitor, its stock image) and nightscout-deploy for multitenant serving processes.*

## Question

Should the stock image built from core's `Dockerfile` run every multitenant **serving** process, with
nightscout-deploy supplying only configuration, provisioning and lab tooling? If so, which processes move into
core before #8994 merges?

## Mechanism (read-derived; lane STOCK-IMAGE-ROLES is reproducing it)

Every kind, prepaid and paid run so far used the deploy overlay image
(nightscout-deploy `bindings/compose/multitenant/Dockerfile`), never the stock image. The missing
`migrations/` in the stock image (`claude/stock-image-migrations-20261218` @ `000ff674e`; merged, an ancestor of `official/dev` `8921ebaa2`)
went unseen for that reason.

| process | where it lives | used by the binding | in core? |
|---|---|---|---|
| api, realtime, evaluator, tenant-admin, admin, vcpool | core `lib/cli/commands/multitenant.js` (`nightscout multitenant <role>`) | `node deploy/multitenant/entrypoint.js <role>`, an 8-line wrapper over the same command (`bindings/kubernetes/lib/ns/nightscout.libsonnet:283`) | yes |
| browser pages per tenant host (`/`, `/food`, `/profile`, `/report`, service worker, bundle, static, translations) | deploy `bindings/compose/multitenant/ui.js` (166 lines; reads only core's `views/`, `static/`, `translations/`, bundle) | `nightscout.libsonnet:696`; nginx `location /` → `ui` (`nginx.conf:66-81`) | **no** |
| socket router: tenant's socket to its realtime slice, including during a restart (C5(6)) | deploy `socket-edge.js` (191 lines; the ownership function is core's `lib/pool-membership/slice` and `lib/realtime-placement`) | `components.libsonnet:229` | **no** |
| history loader for the legacy move | deploy `load-as-migration.js` (32 lines; resolves the migration login, runs core's `nightscout load` in process) | admin's `NS_MIGRATION_LOADER` (`nightscout.libsonnet:649`); core refuses load/repair when unset (`lib/server/serve/deployment-settings.js:30,245`) | **no default** |
| provisioning: Vault init, PostgreSQL logins and grants, `migrate up` | deploy `bootstrap.js` | `nightscout.libsonnet:854` | operator tooling |
| lab primer, connector entry, env-file loader, nginx config, image provenance file | deploy `prime.js`, `connector-entry.js`, `load-env.js`/`service-environment.js`, `nginx.conf`, `.image-source.json` | jobs and wrappers | operator or lab tooling |

## Measured (lane STOCK-IMAGE-ROLES, 2026-12-17)

**Reproduced** on the stock image at `000ff674e` against PostgreSQL 16 and a dev-mode Vault (local handoff
`HANDOFF-STOCK-IMAGE-ROLES-20261218.md`, evidence `artifacts/stock-image-roles-20261218/`):

- **All eight processes start and answer one tenant request each.** That is the six core roles plus the deploy `ui.js` and `socket-edge.js` mounted read-only.
  - ui serves `/` and the real bundle from the stock image.
  - socket-edge routes a polling handshake to realtime.
  - Not run: WebSocket upgrade, dynamic placement, and evaluator or realtime fan-out driven by CGM data.
- **No role opens a file that only the overlay image has** (traced with strace). Each refusal seen was configuration, not image content.
- **A tenant was provisioned without the deploy bootstrap,** through the admin role.
- **Two more gaps:**
  - `scripts/seal-devicestatus.js` is not in the stock image, but both bindings run it by path (the partition and seal job).
  - The stock builder ignores `.browserslistrc` (core `.dockerignore` excludes it). The stock browser bundle therefore differs from the overlay's: `bundle.app.js` is 1,069,086 B against 1,132,420 B. This affects single-site images as well. Which browsers it affects is not measured.

  Both are added to lane STOCK-SERVING-CORE.

## Options

- **A (recommended; decided): serving in core, tooling in deploy.** Add `ui` and `socket-edge` as core roles
  (`nightscout multitenant ui|socket-edge`), and give `NS_MIGRATION_LOADER` an in-process default that runs
  `nightscout load` as the migration login. The deploy binding runs the stock image for every serving container;
  its own code becomes a tooling image built `FROM` the stock image (bootstrap, primer, connector entry), plus
  configuration and the nginx edge.
- **B: keep the split, publish two images.** The stock image runs the six core roles; nightscout-deploy publishes a
  multitenant image `FROM` the stock image adding the page server, socket router and loader.
- **C: status quo.** The overlay image built from a core checkout remains the only multitenant image.

## Trade-off

- A: about 390 lines of product code move into core with their tests, before or with the multitenant PR. The
  image people install is the image qualified, and a packaging gap fails the core CI smoke instead of a deploy run.
  The deploy repo shrinks to configuration and tooling.
- B: no core change now. Two images to version and qualify; the page server, which only renders core's own
  assets, ships outside core's review and release.
- C: no change. Each core release needs a deploy-built image before a multitenant operator can run it, and the
  stock image's multitenant gaps stay invisible to core CI.

## What operators notice

- A: one image; the deploy repo is needed for provisioning, not for serving. A single-site operator sees nothing
  new (`nightscout single` is unchanged).
- B and C: a multitenant operator must build or pull a deploy image; the stock image alone serves no browser pages
  to multitenant hosts.

**Single- versus multitenant:** single-site serving is unaffected by every option. **Measured versus read:** the
table is read-derived; the migrations gap is reproduced (`HANDOFF-STOCK-IMAGE-MIGRATIONS-20261218.md`, local).
Lane STOCK-IMAGE-ROLES (local brief `BRIEF-STOCK-IMAGE-ROLES-20261218.md`) reproduces which roles start and
serve from the stock image and which overlay-only files they open.

## Verification plan (maintainer, 2026-12-17)

- Kind C5(1) on `r6-candidate-kind-20` with the stock-image pair (lane STOCK-SERVING-DEPLOY).
- Prepaid shake-out at 200 tenants: the `r6-shakeout-200-prepaid` shape with only the pins changed. The question is
  packaging and the deploy binding, not capacity.
- **Paid 3k confirm approved: ceiling $15, stop and report at $12.** Case `requal-cut-c-20261209` with only the
  stock-image pins changed. It launches after the prepaid pass and after the REQUAL-SERIES phase C run retires. Its
  latency and storage are reported beside the 2026-12-14 confirm.
- Correction to the measured note above: core's `.dockerignore` does not exclude `.browserslistrc`. The Dockerfile
  builder never copies it, and `official/dev`'s Dockerfile has the same omission (read-derived).

## Where the work lands (2026-12-18)

- **In the multitenant PR (#8994)**, as its last commits, following the C7(12) cut method (one MT PR): the core roles
  `ui` and `socket-edge`, the loader default, the seal script and `migrations/` in the image, the stock-image CI
  smoke, and BF-262 with migration 0009. The folded head `5a57584e4` fast-forwards from both PR-MT's pushed head
  `b49c5261b` and MOVE-FIX-D's `5e4019ebf`.
- **Before the stack, its own PR to `dev`:** BF-261 (`fix/16-docker-browserslist` `507f513fa`). It is a single-site
  defect live on 15.0.9. The stack carries the same Dockerfile line, so its later merge of `dev` is a no-op there.
- **In nightscout-deploy, not core:** the binding change to the stock image and core's commands, the tooling image,
  and the removal of `theme` and the moved files.
