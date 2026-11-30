#!/usr/bin/env bash
# Build one fixture directory offline with its own scratch PostgreSQL 16 container (removed at the end).
# usage: build-local.sh <tool image> <out dir (new)> <tenants> <shards> <spec.json> <source.json>
# env: FIXTURE_PG_IMAGE (default postgres:16.15), FIXTURE_STORAGE_KEYS (default nsdemo_storagekeys; empty = document layout),
#      FIXTURE_SETS (JSON of tenant sets as ordinal ranges, checked by the builder; default none),
#      FIXTURE_DOCKER_ARGS (extra `docker run` arguments for the builder, e.g. a bind mount for a control),
#      FIXTURE_SCRATCH (data directory parent, default the out dir's parent), FIXTURE_ZSTD_LEVEL (default 3),
#      FIXTURE_SEED_ROLES (JSON list of generator roles that carry documents, e.g. '["deep"]' for the deep-slice rehearsal),
#      FIXTURE_CATALOGUE (JSON {kind: ledger digest} the build must find, e.g. a freeze notice's or a receipt's `catalogue`),
#      FIXTURE_CONTAINER_NAME (the scratch container and network name, default fixture-build-<pid>),
#      FIXTURE_IMAGE (a registry tag; when set, the fixture image is built from the directory and pushed, and the
#      case's builder receipt is written by receipt.py as <out dir>.receipt.json)
set -euo pipefail
tool=$1; out=$(realpath -m "$2"); tenants=$3; shards=$4; spec=$(realpath "$5"); source=$(realpath "$6")
test ! -e "$out"
scratch=${FIXTURE_SCRATCH:-$(dirname "$out")}
name=${FIXTURE_CONTAINER_NAME:-fixture-build-$$}; net=$name; pw=$(head -c16 /dev/urandom | od -An -tx1 | tr -d ' \n')
data=$(mktemp -d "$scratch/.pgdata-XXXX")
cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; docker network rm "$net" >/dev/null 2>&1 || true
  docker run --rm -v "$data:/d" --entrypoint sh "${FIXTURE_PG_IMAGE:-postgres:16.15}" -c 'rm -rf /d/*' >/dev/null 2>&1 || true; rmdir "$data" 2>/dev/null || true; }
trap cleanup EXIT
docker network create "$net" >/dev/null
docker run -d --name "$name" --network "$net" -v "$data:/var/lib/postgresql/data" --shm-size=1g -e POSTGRES_PASSWORD="$pw" \
  -e POSTGRES_DB=nightscout_compose_test -e POSTGRES_INITDB_ARGS=--data-checksums "${FIXTURE_PG_IMAGE:-postgres:16.15}" \
  -c fsync=off -c synchronous_commit=off -c full_page_writes=off -c wal_level=minimal -c max_wal_senders=0 \
  -c max_connections=$((shards + 20)) -c shared_buffers=1GB >/dev/null
for i in $(seq 90); do docker exec "$name" pg_isready -U postgres -d nightscout_compose_test >/dev/null 2>&1 && break; sleep 1; done
sleep 2; docker exec "$name" pg_isready -U postgres -d nightscout_compose_test >/dev/null
mkdir -p "$(dirname "$out")"
req=$(mktemp); trap 'rm -f "$req"; cleanup' EXIT
jq -n --arg pg "postgres://postgres:$pw@$name:5432/nightscout_compose_test" --arg out "/out/$(basename "$out")" --slurpfile spec "$spec" \
  --slurpfile source "$source" --argjson n "$tenants" --argjson k "$shards" --arg keys "${FIXTURE_STORAGE_KEYS-nsdemo_storagekeys}" \
  --argjson level "${FIXTURE_ZSTD_LEVEL:-3}" --argjson sets "${FIXTURE_SETS:-null}" --argjson roles "${FIXTURE_SEED_ROLES:-null}" --argjson catalogue "${FIXTURE_CATALOGUE:-null}" \
  '{pgUrl:$pg, out:$out, spec:$spec[0], tenants:$n, shards:$k, storageKeysNamespace:(if $keys=="" then null else $keys end),
    source:$source[0], level:$level} + (if $sets then {sets:$sets} else {} end) + (if $roles then {seedRoles:$roles} else {} end)
    + (if $catalogue then {catalogue:$catalogue} else {} end)' > "$req"
chmod 644 "$req"
parent=$(dirname "$out"); base=$(basename "$out")
docker run --rm ${FIXTURE_DOCKER_ARGS:-} --network "$net" --user "$(id -u):$(id -g)" -v "$parent:/out" -v "$req:/run/request.json:ro" \
  --entrypoint sh "$tool" -c "cd /opt/fixture && node build.cjs /run/request.json" \
  2> >(tee "$parent/$base.build.err" >&2) | tee "$parent/$base.build.json" &
wait $!
if [ -n "${FIXTURE_IMAGE:-}" ]; then
  here=$(cd "$(dirname "$0")" && pwd)
  docker build -q --build-arg TOOL_IMAGE="$tool" -f "$here/Dockerfile.fixture" -t "$FIXTURE_IMAGE" "$out" >/dev/null
  docker push -q "$FIXTURE_IMAGE" >/dev/null
  ref=$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$FIXTURE_IMAGE" | grep -m1 "^${FIXTURE_IMAGE%:*}@sha256:")
  python3 -I "$here/receipt.py" "$out" --image "$ref" --tool "$tool" --out "$parent/$base.receipt.json"
fi
