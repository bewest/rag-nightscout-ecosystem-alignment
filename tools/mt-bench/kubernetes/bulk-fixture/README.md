# Fresh capacity fixture Job

Run this after the existing Kubernetes provisioner and synthetic tenant primer. The Job
uses the rendered PostgreSQL Service and streams `looping_history_v2` directly into
`COPY FROM STDIN`. It uses the disposable database's PostgreSQL administrator Secret.
The Job receives a synthetic tenant roster in host order. The controller strips DATA
tokens before rendering the ConfigMap. The Job's NetworkPolicy admits its Pods to PostgreSQL on port 5432. The Job has a fixed deadline and no Kubernetes API credentials.

The selected application image supplies the deploy catalogue, v1 entries and treatments
preparation, identity codec and durable evaluator mark. The loader compares its migration
ledgers with the target before writing. It copies into the selected JSONB restore shape,
including the device-status heap when the catalogue selects the sealed view. The lean binding
selects typed entries and treatments through `storageKeysNamespace`. An unsupported physical
layout refuses before COPY.

The load requires empty clinical tables and exclusive fixture custody. Hold all client writes
until the verified receipt. For each collection, `--streams` (default 1) assigns disjoint
tenant ordinals to independent generator and COPY transactions. Each generator receives the same
full roster size, seed and clinical anchor. Unique indexes stay online. The Job rebuilds secondary
indexes, restores the insertion triggers where selected and checks every tenant's readback.
It advances the tenant write-clock floors and evaluator pending marks in a final transaction.
A failed build can leave rows or schema changes in the disposable database. Retire the namespace
and use a newly commissioned one for a retry.

For a fresh lean fixture, render the disposable PostgreSQL binding with
`postgresSettings: {wal_level: "minimal", max_wal_senders: "0"}` and use one stream.
The Job reconciles every tenant key and uses the application's lean codec to intern
tenant-scoped labels. It truncates each proven-empty heap in the transaction that uses
`COPY FREEZE`. The receipt records the storage-key namespace, WAL level and COPY mode.

## Run

Build the image from the alignment root using the selected application manifest.

```bash
docker build --build-arg APP_IMAGE="$APP_IMAGE" \
  -f tools/mt-bench/kubernetes/bulk-fixture/Dockerfile -t "$BUILDER_TAG" .
```

Use the immutable builder digest on cluster workers. A dedicated kind context accepts
a `kind.local/` tag loaded with `kind load docker-image`.

Supply the deploy binding's rendered `inventory` object and the synthetic primer's projected
DATA roster. The source document has `core`, `deploy` and `harness` Git commit fields. Obtain the
history spec from the existing generator and omit `anchorUnixMs` for a campaign. The Job chooses
the current five-minute grid at startup. Kind parity uses one recent anchor shared with the API
reference. If the selected run disables v1 UUID handling, pass `--no-uuid-handling`.

```bash
python3 -B tools/mt-bench/kubernetes/bulk-fixture/run.py \
  --context "$CONTEXT" --inventory "$INVENTORY" --roster "$PRIVATE_ROSTER" \
  --source "$SOURCE" --spec "$HISTORY_SPEC" --image "$BUILDER_IMAGE" \
  --consumer "$COMPLETED_CONSUMER" --streams "$COPY_STREAMS" --load-timeout "$BUILD_SECONDS" \
  --output "$EVIDENCE/bulk-fixture.json"
```

Fit the Job's resource requests and load deadline inside the run's existing grant. The capacity
command succeeds at `LOADED` and records the Job, builder Pod, PostgreSQL Pod and namespace
identities, the observed image, source, catalogue, seed, checksum state, indexed counts and
clinical time bounds, COPY and index timings, and the serving-role witness.
`--evidence-key` publishes this receipt through the private campaign evidence store.
Run evaluator catch-up before timed traffic. To also wait in this command, pass
`--catchup-timeout "$CATCHUP_SECONDS"`. The resulting `VERIFIED` receipt requires each seeded
tenant's fixture clock floor and a caught-up active roster for the 30-second confirmation window.
The Job checks actual PostgreSQL page checksums and the controller checks that the existing
capacity StatefulSet configured them at initdb.

The kind parity comparator reads two commissioned namespaces. It compares all clinical
document fields, including client-supplied identifiers, at corresponding roster positions.
It checks the ObjectId form and valid server-clock stamps separately because the API and
the fixture generate their own storage IDs and write timestamps. Use `--copy-reference`
to include deterministic storage IDs when comparing two COPY fixtures. `--control` removes one SGV
value in the readback projection and should fail the entries comparison.

```bash
python3 -B tools/mt-bench/kubernetes/bulk-fixture/compare.py \
  --context "$KIND_CONTEXT" --reference "$API_NAMESPACE" --bulk "$COPY_NAMESPACE" \
  --reference-roster "$API_ROSTER" --bulk-roster "$COPY_ROSTER" \
  --output "$EVIDENCE/api-parity.json"
```

The existing [archive and import flow](../README.md) remains available for an eligible matching
candidate. The previous [Compose history loader](../../m7-joined/history-loader.cjs) is parked
for this path. A verified 10k build within the paid trial budget is the adoption gate for this path.

## Sealed device status (join core, J4)

`devicestatus_rows` is partitioned on a non-null `day`. `devicestatus.cjs` supplies `day` in the COPY (the UTC day of the
canonical `created_at`, `infinity` otherwise), creates the daily partitions first with the core's `ensurePartitions`,
checks every row's day against the core SQL function `devicestatus_day_of`, loads without `COPY FREEZE` (refused on a
partitioned table; the minimal-WAL skip still applies because the partitions are truncated in the load transaction), and
runs the core's `sealAll` after the load, then checks hot plus sealed rows equal the rows loaded. Offline test:
`devicestatus-offline.sh <join core commit>` (own PostgreSQL 16.15 container). Not run end to end: the full `load.cjs`
needs the bootstrapped cluster.
