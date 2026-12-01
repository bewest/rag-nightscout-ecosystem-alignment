#!/usr/bin/env bash
# Local timing: restore one fixture directory into a fresh, locally commissioned PostgreSQL 16 container (removed at the end).
# usage: restore-local.sh <tool image> <fixture dir> <out dir (new)> <streams> [spec.json]
# env: FIXTURE_DOCKER_ARGS (extra docker run arguments), FIXTURE_PG_IMAGE (default postgres:16.15), FIXTURE_STORAGE_KEYS (default nsdemo_storagekeys), FIXTURE_ANCHOR (target anchor ms), FIXTURE_SRV_FLOOR (server-stamp floor ms),
#      FIXTURE_KEEP=1 keeps the database container (named in out/container) for inspection.
#      FIXTURE_CONTAINER_NAME names the container and network (default fixture-restore-<pid>).
set -euo pipefail
tool=$1; fixture=$(realpath "$2"); out=$(realpath -m "$3"); streams=$4
test ! -e "$out"; mkdir -p "$out"; chmod 700 "$out"
# The paid launcher's restore proof (paid-launcher/qualify-proof.py) binds this tool to the builder receipt's toolImage.
printf '%s\n' "$tool" > "$out/tool-image"
name=${FIXTURE_CONTAINER_NAME:-fixture-restore-$$}; net=$name; pw=$(head -c16 /dev/urandom | od -An -tx1 | tr -d ' \n')
data=$(mktemp -d "$(dirname "$out")/.pgdata-XXXX")
cleanup() { if [[ ${FIXTURE_KEEP:-} == 1 ]]; then echo "$name" > "$out/container"; return; fi
  docker rm -f "$name" >/dev/null 2>&1 || true; docker network rm "$net" >/dev/null 2>&1 || true
  docker run --rm -v "$data:/d" --entrypoint sh "${FIXTURE_PG_IMAGE:-postgres:16.15}" -c 'rm -rf /d/*' >/dev/null 2>&1 || true; rmdir "$data" 2>/dev/null || true; }
trap cleanup EXIT
docker network create "$net" >/dev/null
docker run -d --name "$name" --network "$net" -v "$data:/var/lib/postgresql/data" --shm-size=1g -e POSTGRES_PASSWORD="$pw" \
  -e POSTGRES_DB=nightscout_compose_test -e POSTGRES_INITDB_ARGS=--data-checksums "${FIXTURE_PG_IMAGE:-postgres:16.15}" \
  -c wal_level=minimal -c max_wal_senders=0 -c max_connections=100 -c shared_buffers=2GB -c maintenance_work_mem=512MB -c max_wal_size=8GB >/dev/null
for i in $(seq 90); do docker exec "$name" pg_isready -U postgres -d nightscout_compose_test >/dev/null 2>&1 && break; sleep 1; done
sleep 2; docker exec "$name" pg_isready -U postgres -d nightscout_compose_test >/dev/null
printf '%s' "$pw" > "$out/postgres-password"
run() { docker run --rm ${FIXTURE_DOCKER_ARGS:-} --network "$net" --user "$(id -u):$(id -g)" -v "$out:/run/out" -v "$fixture:/fixture:ro" -e FIXTURE_PG_HOST="$name" \
  -e FIXTURE_ADMIN_PASSWORD_FILE=/run/out/postgres-password -e FIXTURE_SERVING_URL_FILE=/run/out/ns_api_pg -e FIXTURE_REQUEST=/run/out/request.json \
  --entrypoint node "$tool" "$@"; }
tenants=$(jq '.key.tenants' "$fixture/MANIFEST.json")
start=$(date +%s.%N)
run /opt/fixture/commission-local.cjs "postgres://postgres:$pw@$name:5432/nightscout_compose_test" "$tenants" "${FIXTURE_STORAGE_KEYS-nsdemo_storagekeys}" /run/out > "$out/commission.json"
echo "commission seconds $(echo "$(date +%s.%N) - $start" | bc)" | tee "$out/commission-seconds.txt"
jq -n --slurpfile m "$fixture/MANIFEST.json" --slurpfile r "$out/roster.json" --argjson streams "$streams" --arg anchor "${FIXTURE_ANCHOR:-}" --arg floor "${FIXTURE_SRV_FLOOR:-}" '
  {namespace:"local", runId:"local", prefix:$m[0].key.layout.prefix, roster:[$r[0][].id], spec:$m[0].key.generator,
   source:$m[0].source, consumer:"evaluator-compose-demo-completed", storageKeysNamespace:$m[0].key.layout.storageKeysNamespace,
   uuidHandling:$m[0].key.uuidHandling, streams:$streams} + (if $anchor=="" then {} else {anchorUnixMs:($anchor|tonumber)} end)
   + (if $floor=="" then {} else {srvStampFloorUnixMs:($floor|tonumber)} end)' > "$out/request.json"
start=$(date +%s.%N)
run /opt/fixture/restore.cjs > "$out/receipt.json" 2> "$out/restore.err" || { cat "$out/restore.err"; exit 1; }
echo "restore wall seconds $(echo "$(date +%s.%N) - $start" | bc)" | tee "$out/restore-seconds.txt"
docker exec "$name" psql -U postgres -d nightscout_compose_test -Atc "select pg_database_size(current_database())" > "$out/database-bytes.txt"
tail -c 2000 "$out/receipt.json"
