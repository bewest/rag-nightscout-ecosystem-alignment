# Fresh capacity fixture Job

Run this after the existing Kubernetes provisioner and synthetic tenant primer. The Job
uses the rendered PostgreSQL Service and streams `looping_history_v2` directly into
`COPY FROM STDIN`. It uses the disposable database's PostgreSQL administrator Secret.
The Job receives a synthetic tenant roster in host order. The controller strips DATA
tokens before rendering the ConfigMap. The Job's NetworkPolicy admits its Pods to PostgreSQL on port 5432. The Job has a fixed deadline and no Kubernetes API credentials.

The selected application image supplies the deploy catalogue, v1 entries and treatments
preparation, identity codec and durable evaluator mark. The loader compares its migration
ledgers with the target before writing. It copies into the selected JSONB restore shape,
including the device-status heap when the catalogue selects the sealed view. An unsupported
physical layout refuses before COPY. A future layout that changes tenant keys, identities or
document representation needs its corresponding restore adapter.

The load requires empty clinical tables and exclusive fixture custody. Hold all client writes
until the verified receipt. For each collection, `--streams` (default 1) assigns disjoint
tenant ordinals to independent generator and COPY transactions. Each generator receives the same
full roster size, seed and clinical anchor. Unique indexes stay online. The Job rebuilds secondary
indexes, restores the insertion triggers where selected and checks every tenant's readback.
It advances the tenant write-clock floors and evaluator pending marks in a final transaction.
A failed build can leave rows or schema changes in the disposable database. Retire the namespace
and use a newly commissioned one for a retry.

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
  --catchup-timeout "$CATCHUP_SECONDS" --output "$EVIDENCE/bulk-fixture.json"
```

Fit the Job's resource requests and deadlines inside the run's existing grant. Choose the load
and catch-up deadlines for the measured worker size. The Job enforces the load deadline and
the controller enforces the catch-up deadline, including the 30-second confirmation window.
`--evidence-key`
publishes the receipt through the existing private campaign evidence store. The receipt records
the source, catalogue, generator and seed, PostgreSQL checksum state, indexed counts and
clinical time bounds, deep tenants, per-stream counts and COPY and index timings, the serving-role witness and
evaluator catch-up. A fixture is `VERIFIED` only when the durable gate sees each seeded tenant's
fixture clock floor completed and the full active roster caught up for the confirmation window.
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
