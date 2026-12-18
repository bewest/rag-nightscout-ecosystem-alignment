# Decision question: what the stock image must run before the multitenant merge (2026-12-18)

*Contributor-facing. Status: **decided 2026-12-17 (maintainer): option A.** Lanes STOCK-SERVING-CORE, STOCK-SERVING-DEPLOY and STOCK-SERVING-SHAKEOUT carry it out (local briefs under `artifacts/handoffs/`). One topic: the boundary between core
(cgm-remote-monitor, its stock image) and nightscout-deploy for multitenant serving processes.*

## Question

Should the stock image built from core's `Dockerfile` run every multitenant **serving** process, with
nightscout-deploy supplying only configuration, provisioning and lab tooling? If so, which processes move into
core before #8994 merges?

## Mechanism (read-derived; lane STOCK-IMAGE-ROLES is reproducing it)

Every kind, prepaid and paid run so far used the deploy overlay image
(nightscout-deploy `bindings/compose/multitenant/Dockerfile`), never the stock image. The missing
`migrations/` in the stock image (fixed on `claude/stock-image-migrations-20261218` @ `000ff674e`, not pushed)
went unseen for that reason.

| process | where it lives | used by the binding | in core? |
|---|---|---|---|
| api, realtime, evaluator, tenant-admin, admin, vcpool | core `lib/cli/commands/multitenant.js` (`nightscout multitenant <role>`) | `node deploy/multitenant/entrypoint.js <role>`, an 8-line wrapper over the same command (`bindings/kubernetes/lib/ns/nightscout.libsonnet:283`) | yes |
| browser pages per tenant host (`/`, `/food`, `/profile`, `/report`, service worker, bundle, static, translations) | deploy `bindings/compose/multitenant/ui.js` (166 lines; reads only core's `views/`, `static/`, `translations/`, bundle) | `nightscout.libsonnet:696`; nginx `location /` → `ui` (`nginx.conf:66-81`) | **no** |
| socket router: tenant's socket to its realtime slice, including during a restart (C5(6)) | deploy `socket-edge.js` (191 lines; the ownership function is core's `lib/pool-membership/slice` and `lib/realtime-placement`) | `components.libsonnet:229` | **no** |
| history loader for the legacy move | deploy `load-as-migration.js` (32 lines; resolves the migration login, runs core's `nightscout load` in process) | admin's `NS_MIGRATION_LOADER` (`nightscout.libsonnet:649`); core refuses load/repair when unset (`lib/server/serve/deployment-settings.js:30,245`) | **no default** |
| provisioning: Vault init, PostgreSQL logins and grants, `migrate up` | deploy `bootstrap.js` | `nightscout.libsonnet:854` | operator tooling |
| lab primer, connector entry, env-file loader, nginx config, image provenance file | deploy `prime.js`, `connector-entry.js`, `load-env.js`/`service-environment.js`, `nginx.conf`, `.image-source.json` | jobs and wrappers | operator or lab tooling |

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
