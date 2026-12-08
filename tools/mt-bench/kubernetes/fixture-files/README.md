# Capacity fixture files

Decision [fixture-files-per-catalogue](../../../../docs/30-design/tenancy/multitenancy-decisions.md#fixture-files-per-catalogue):
a capacity fixture is built once per catalogue as checksummed, compressed CSV files and each campaign restores it with
plain PostgreSQL `COPY`. The generator, the write-step normalization and the core's lean packer run in the offline
build only.

## Build (offline)

`build-local.sh` starts its own scratch PostgreSQL 16 container, installs the one schema (`nightscout`, one ledger,
`lib/migrations/postgres.js up`, no login roles) and runs `build.cjs` in the tool image. There is no namespace or
catalogue selection: the schema is the application image's `migrations/postgres/`. A fixture built before the one schema
carries a different layout key and is refused (`FIXTURE_FILES_LAYOUT_KEY`); rebuild it.

```bash
docker build --build-arg APP_IMAGE="$APP_IMAGE" -f tools/mt-bench/kubernetes/fixture-files/Dockerfile -t "$TOOL" .
tools/mt-bench/kubernetes/fixture-files/build-local.sh "$TOOL" "$OUT/fixture" "$TENANTS" "$SHARDS" spec.json source.json
```

`spec.json` is the campaign's `synthetic-history-looping-2d-v2` spec with a build `anchorUnixMs` on the 5-minute grid;
`source.json` names the `core`, `deploy` and `harness` commits. `SHARDS` worker processes each generate every domain
for the tenants `shard, shard+SHARDS, ...` and write one `<domain>.<shard>.csv.zst` per domain in the target heap's
column order. `storage_tenant_keys.csv.zst` and `storage_labels.csv.zst` carry the integer tenant keys and label keys.

`MANIFEST.json` holds the key (generator spec without its anchor, tenant count, layout and heap columns, the
`schema_migrations` ledger digest, UUID handling), the build anchor, row counts, every file's
columns and SHA-256, and per tenant its UUID, host, `tenant_key`, role, controller kind, last server stamp and per
domain count, first and last clinical time and content digest. `SHA256SUMS` covers every file and the manifest.

The build refuses an in-window number under a key the restore does not move (`FIXTURE_FILES_UNMOVED_TIME_FIELD`).

The selected catalogue is the build's only schema input: heap columns and row encoding come from the application
image's encoder, and the key records the ledger's `schema_migrations` digest as a fact.

## Shapes (one description for a test fixture and a capacity fixture)

`spec.json` is written by hand today; a shape writes it. A shape is groups of sites (controller kind, count or share, depth
with `0d` for an empty site, `gaps`, `lastReading`, `gapDomains`, `profile`), with times relative to the load. The format and
its rules are the docstring of [`m7-joined/shape.py`](../../m7-joined/shape.py); the presets `fixture20`, `fixture200` and
`fixture3k` (today's specs, roster sizes and tenant sets) are data in `m7-joined/shapes/`.

```bash
python3 tools/mt-bench/m7-joined/shape.py fixture20 --anchor "$ANCHOR" > shape.json   # {spec, tenants, sets}
jq .spec shape.json > spec.json; export FIXTURE_SETS="$(jq -c .sets shape.json)"
tools/mt-bench/kubernetes/fixture-files/build-local.sh "$TOOL" "$OUT/fixture" "$(jq .tenants shape.json)" "$SHARDS" spec.json source.json
```

The builder, the column mapping and the restore are unchanged: only the spec is produced differently, and a preset's spec is
the retained one, key for key.

## Any candidate restores any fixture (forward fixtures, 2026-12-05)

Nothing compares the fixture's catalogue with the candidate's: not the case render, not the restore. The candidate's
bootstrap migrates the database before the restore runs; the files then load at their own columns (each `COPY` names
them), so a column added by a later migration takes its default, and a schema the files do not fit fails the `COPY`,
loudly. The restore receipt and the K receipt record the fixture's catalogue and the database's, as facts.

The restore code must be the candidate's: a fixture image carries the tool image it was built with, so to run an older
fixture against a newer candidate, put its directory on the candidate's tool image (no regeneration):

```bash
docker build --build-arg TOOL_IMAGE="$CANDIDATE_TOOL" -f tools/mt-bench/kubernetes/fixture-files/Dockerfile.fixture -t "$FIXTURE" "$OLD_FIXTURE_DIR"
```

A migration that rewrites existing rows, rather than adding schema, needs a fixture rebuild: the files are copied after
the bootstrap, so its rewrite never sees them.

## Deep slice (C5(5))

The round-4 fixture carries a deep slice of 100 tenants at 365 days inside the 3k roster: the spec's
`deepHistoryTenants: 100`, `deepHistoryDays: 365` and `deepTemplateClone: 1`. With `deepTemplateClone` each deep
tenant carries the documents of its controller kind's template tenant (the lowest deep ordinal of that kind;
`looping_history_v2.templates`), so the generator builds three tenant-years instead of 100. Every clone still goes
through the write step and the encoder under its own tenant and key (its own labels, `_id`s, unique-key check), and the
restore seals its device status (see Restore). `FIXTURE_SEED_ROLES='["deep"]'` builds the deep slice alone
(every other tenant empty and unseeded), the rehearsal of the slice's cost; the key records `seedRoles`, so it is never
the campaign's fixture.

## Tenant identity

The primer commissions the synthetic roster by index (deploy `bindings/compose/multitenant/demo-tenants.js`), not by
seed, and the generator's ordinal is the tenant's position in host order. The build computes the same roster from the
application image and assigns `tenant_key` 1..N in that order. The restore requires the commissioned active roster to
equal the manifest's and copies the key and label tables as they are. No row is mapped at restore.

## Time

History ends at the build anchor. The restore moves it to the current 5-minute grid point (`shiftMs`, a whole number
of 5-minute cycles) with `shift.cjs` between `zstd -dc` and `psql \copy`: every canonical ISO-8601 UTC text inside the
build window (any key), the numeric `date` and `mills` keys inside the window, and the lean `date` and `created_ms`
columns. Server stamps (`srvCreated`, `srvModified`, `srv_created`, `srv_modified`) move by
`srvShiftMs = max(shiftMs, max commissioned clock - build anchor)`, so they stay above every tenant's provisioning
clock. Device status files hold every document hot: `day` is recomputed from the moved `created_at`, and the restore
seals the days before the product's hot horizon (below).

## Restore

`restore.cjs` (the tool and fixture images' entrypoint) verifies `sha256sum -c SHA256SUMS`, checks the key's generator spec,
roster and layout against the request, drops secondary indexes, copies the key and label tables and then
`streams` domain files at a time, rebuilds indexes, checks the device-status day against the core's SQL function,
checks per-tenant indexed counts and first and last times (moved), advances tenant clocks and evaluator pending
marks and runs the serving-role isolation witness. Its last stdout line is the `LOADED` receipt,
with `fixture.{keySha256, manifestSha256, catalogue, encoder, buildAnchorUnixMs, shiftMs, srvShiftMs}` (the fixture's) and
`catalogue` (the database's).

In Kubernetes the files travel as an image: `Dockerfile.fixture` adds one built directory at `/fixture` to the tool
image. The registry is already the path every node pulls from on kind (`kind load`), prepaid and paid, the digest pins
the content, and no volume or object-store credential is needed.

```bash
docker build --build-arg TOOL_IMAGE="$TOOL" -f tools/mt-bench/kubernetes/fixture-files/Dockerfile.fixture -t "$FIXTURE" "$OUT/fixture"
python3 -B tools/mt-bench/kubernetes/fixture-files/run.py --context "$CONTEXT" --inventory "$INVENTORY" \
  --roster "$PRIVATE_ROSTER" --source "$SOURCE" --spec "$HISTORY_SPEC" --image "$FIXTURE_DIGEST" \
  --consumer "$COMPLETED_CONSUMER" --streams 4 --load-timeout "$SECONDS" --load-only --output "$EVIDENCE/receipt.json"
```

### Device-status seal (C5(5), clarified 2026-11-30)

The history moves at restore, so sealed bodies cannot be built ahead; they are made at restore by the product's own
`encode()` (core `lib/storage/devicestatus-days.js`). By default (staged) each device-status file is copied into an
unlogged staging table whose `resend_order` comes from the heap's own sequence in file order. Rows on or after the
product's horizon (`HOT_MS` before now) go to the heap; every earlier tenant-day is read back as PostgreSQL's `doc::text`
in tenant and day order, its day checked against `created_at` (`day.cjs`), encoded, and copied into `devicestatus_days` with every product column, `devices` included (`sealed-row.test.cjs`).
The order comes from a narrow `(tenant, day)` index on each staging table, built before the read, so the whole rows are
never sorted (at 3k those sorts spilled 56.9 GB of temp files). Then the seal-lock rows the job would leave are written and the staging schema dropped. No hot row is written and deleted, so
no `VACUUM` is owed, and the heap's index rebuild and day check cover the hot rows only. The witness adds the sealed
members per tenant; the census still requires hot + sealed = the manifest's count. `FIXTURE_SEAL=product` loads every row
hot and runs the product's seal job instead.

**Sealer qualification**, once per sealer identity (core `devicestatus-days.js`, `devicestatus-sealing.js`,
`catalogue-encoder.js`, `scripts/seal-devicestatus.js`; the catalogue ledgers; the encoder version; Node; this restore's
`restore.cjs`, `common.cjs`, `day.cjs`, `shift.cjs`):

```bash
tools/mt-bench/kubernetes/fixture-files/qualify-sealer.sh "$TOOL" "$SMALL_FIXTURE" "$OUT/qualification"
```

It restores the fixture twice at one anchor and one server-stamp floor (`FIXTURE_SRV_FLOOR`, the request's
`srvStampFloorUnixMs`: server stamps otherwise follow each run's commissioning clock) with one stream (so
`resend_order` is deterministic), product then staged,
compares every table (row count and a digest of its sorted row digests) and sequence of the device-status and storage-key
namespaces, and writes `receipt.json`: `status` `EQUIVALENT` or `DIFFERENT` (exit 1, with the differing lines),
`identitySha256`, the identity, and both runs' seal and restore seconds. The product seal seconds are C5(4)'s seal-time
signal. A run that straddles the horizon's UTC day can differ; run it again.

The paid controller's load-only stage (`fresh_copy.py`, `freshCopy.image`) runs this Job; the case file's
`pins.builder.receipt` names the fixture image. `receipt.py` writes that receipt from the built directory and the pushed
image (checksums, manifest, image id, the image's own manifest digest); `build-local.sh` runs it, with the image build
and push, when `FIXTURE_IMAGE` names a tag:

```bash
python3 -I tools/mt-bench/kubernetes/fixture-files/receipt.py "$OUT/fixture" --image "$FIXTURE_DIGEST" --tool "$TOOL" \
  --out "$OUT/fixture.receipt.json"
```

The receipt carries the key's generator spec; a case whose history differs is refused at render
(`CASE_FIXTURE_HISTORY_SPEC`) rather than by the restore. `restore-local.sh` restores into a locally commissioned PostgreSQL 16
container (`commission-local.cjs`) for timing only.

The paid launcher requires no local restore before spend: the case's render checks the builder receipt against the case
(history spec, tenants, layout) and the restore refuses the same mismatches again.

## Parity

Not yet ported to the one schema (the old per-domain document views no longer exist for entries and treatments, whose rows are
lean): `compare.py` and `shift_compare.py` still read `nsdemo_*` views and refuse to run against it.

`compare.py` compares a restored namespace with the authenticated v1 API reference at the build anchor (restore with
`--anchor`, kind only); its device-status input is the hot view. `shift_compare.py` compares a moved restore with a
reference leaf by leaf, including sealed device-status days, without the restore's field list: each paired leaf must be
equal or a time moved by exactly `shiftMs`, and the only in-window values allowed to stay are `pumpId`.

Tests: `node --test shift.test.cjs`; `node --test sealed-row.test.cjs` (in the tool image); `test_fixture_files_run.py`, `test_fixture_files_shards.py`, `test_fresh_copy.py`.
