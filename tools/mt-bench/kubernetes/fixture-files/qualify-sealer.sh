#!/usr/bin/env bash
# Sealer qualification (C5(5), clarified 2026-11-30): restore one small fixture twice at the same anchor with one stream,
# once with the product's seal job (FIXTURE_SEAL=product: its seal seconds are C5(4)'s signal) and once staged (the
# capacity default), then compare every relation and sequence of the device-status and storage-key namespaces. The receipt
# is keyed by the sealer identity: sealer code, catalogue, encoder, Node version, restore script. Run once per identity.
# usage: qualify-sealer.sh <tool image> <fixture dir> <out dir (new)>
# env: FIXTURE_CONTAINER_NAME (prefix, default sealer-<pid>); FIXTURE_PG_IMAGE as restore-local.sh. Exit 1 when the two differ.
set -euo pipefail
tool=$1; fixture=$(realpath "$2"); out=$(realpath -m "$3"); here=$(cd "$(dirname "$0")" && pwd)
test ! -e "$out"; mkdir -p "$out"
prefix=${FIXTURE_CONTAINER_NAME:-sealer-$$}
anchor=$(( $(date +%s) / 300 * 300000 ))
# Server stamps move above every commissioned clock; one floor above both runs' clocks makes them equal.
floor=$(( ($(date +%s) + 7200) * 1000 ))
cleanup() {
  for mode in product staged; do
    name=$prefix-$mode
    data=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Source}}{{end}}{{end}}' "$name" 2>/dev/null || true)
    docker rm -f "$name" >/dev/null 2>&1 || true; docker network rm "$name" >/dev/null 2>&1 || true
    if [ -n "$data" ]; then
      docker run --rm -v "$data:/d" --entrypoint sh "${FIXTURE_PG_IMAGE:-postgres:16.15}" -c 'rm -rf /d/*' >/dev/null 2>&1 || true; rmdir "$data" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT
FIXTURE_KEEP=1 FIXTURE_ANCHOR=$anchor FIXTURE_SRV_FLOOR=$floor FIXTURE_CONTAINER_NAME=$prefix-product FIXTURE_DOCKER_ARGS="-e FIXTURE_SEAL=product" \
  "$here/restore-local.sh" "$tool" "$fixture" "$out/product" 1 > "$out/product.log"
FIXTURE_KEEP=1 FIXTURE_ANCHOR=$anchor FIXTURE_SRV_FLOOR=$floor FIXTURE_CONTAINER_NAME=$prefix-staged \
  "$here/restore-local.sh" "$tool" "$fixture" "$out/staged" 1 > "$out/staged.log"
# Each table as a row count and a digest of its sorted row digests (a set), over every column but wall-clock timestamps
# (schema_migrations.applied_at); each sequence's state.
cat > "$out/relations.sql" <<'SQL'
WITH ns AS (SELECT DISTINCT c.relnamespace AS oid FROM pg_class c WHERE c.relname IN ('devicestatus_days', 'storage_tenant_keys')),
cols AS (SELECT a.attrelid, string_agg(quote_ident(a.attname), ',' ORDER BY a.attnum) AS list FROM pg_attribute a
  WHERE a.attnum > 0 AND NOT a.attisdropped AND a.atttypid NOT IN ('timestamptz'::regtype, 'timestamp'::regtype) GROUP BY a.attrelid)
SELECT format('SELECT %L, count(*), md5(coalesce(string_agg(md5(t::text), '''' ORDER BY md5(t::text)), '''')) FROM (SELECT %s FROM %s) t',
    c.oid::regclass::text, cols.list, c.oid::regclass)
  FROM pg_class c JOIN ns ON ns.oid = c.relnamespace JOIN cols ON cols.attrelid = c.oid WHERE c.relkind = 'r' ORDER BY c.oid::regclass::text \gexec
WITH ns AS (SELECT DISTINCT c.relnamespace AS oid FROM pg_class c WHERE c.relname IN ('devicestatus_days', 'storage_tenant_keys'))
SELECT format('SELECT %L, last_value, is_called FROM %s', c.oid::regclass::text, c.oid::regclass)
  FROM pg_class c JOIN ns ON ns.oid = c.relnamespace WHERE c.relkind = 'S' ORDER BY c.oid::regclass::text \gexec
SQL
for mode in product staged; do
  docker exec -i "$prefix-$mode" psql -X -v ON_ERROR_STOP=1 -U postgres -d nightscout_compose_test -At -F ' ' < "$out/relations.sql" > "$out/$mode.relations"
done
identity=$(docker run --rm --entrypoint sh "$tool" -c 'cd /opt/app && sha256sum lib/storage/devicestatus-days.js lib/storage/devicestatus-sealing.js \
  lib/storage/catalogue-encoder.js scripts/seal-devicestatus.js && cd /opt/fixture && sha256sum restore.cjs common.cjs day.cjs shift.cjs && node --version')
status=EQUIVALENT; diff "$out/product.relations" "$out/staged.relations" > "$out/relations.diff" || status=DIFFERENT
jq -cS -n --arg lines "$identity" --slurpfile p "$out/product/receipt.json" --slurpfile m "$fixture/MANIFEST.json" '
  ($lines | split("\n") | map(select(. != ""))) as $l
  | {sealer: ($l[:-1] | map(split("  ") | {(.[1]): .[0]}) | add), catalogue: $p[0].catalogue, encoder: $m[0].key.encoder, node: $l[-1]}' > "$out/identity.json"
seconds() { grep -o '[0-9.]*$' "$1"; }
jq -n --arg status "$status" --slurpfile id "$out/identity.json" --arg key "$(sha256sum < "$out/identity.json" | cut -d' ' -f1)" \
  --argjson anchor "$anchor" --slurpfile p "$out/product/receipt.json" --slurpfile s "$out/staged/receipt.json" \
  --slurpfile m "$fixture/MANIFEST.json" --argjson pw "$(seconds "$out/product/restore-seconds.txt")" \
  --argjson sw "$(seconds "$out/staged/restore-seconds.txt")" --rawfile rel "$out/staged.relations" --rawfile diff "$out/relations.diff" '
  def run($r; $wall): {sealSeconds: $r.timings.sealSeconds, restoreWallSeconds: $wall, loadSeconds: $r.loadSeconds, seal: $r.collections.devicestatus.seal};
  {version: 1, status: $status, identitySha256: $key, identity: $id[0], anchorUnixMs: $anchor, postgres: $p[0].postgres,
   fixture: {keySha256: $m[0].keySha256, manifestSha256: $p[0].fixture.manifestSha256, tenants: $m[0].key.tenants,
     deviceStatus: $m[0].documents.devicestatus},
   product: run($p[0]; $pw), staged: run($s[0]; $sw),
   relations: ($rel | split("\n") | map(select(. != "")) | length), differing: ($diff | split("\n") | map(select(test("^[<>]"))))}' > "$out/receipt.json"
cat "$out/receipt.json"
[ "$status" = EQUIVALENT ]
