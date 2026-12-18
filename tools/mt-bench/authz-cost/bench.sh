#!/usr/bin/env bash
# api authorization-cost bench (MT-AUTHZ-COST, 2026-11-12). One-host Compose reference with only
# postgres, vault, the bootstrap and the api role running: nothing else calls the api, so every
# authorize and every statement in a window comes from the driver. Synthetic tenants only.
#
#   bench.sh up       <label> <N>              prepare + bootstrap + api (instrumented); waits for the warm to drain
#   bench.sh run      <label> <N> <windows> [profile 0|1] [extra driver args]   driver windows (see driver.cjs)
#   bench.sh restart  <label> <N>              recreate the api container (picks up a changed BENCH_LIB mount)
#   bench.sh down     <label> <N>              down -v, remove private state (results kept)
#
# Environment:
#   BENCH_CORE        overlay tree (core HEAD + nightscout-deploy bindings/compose/multitenant, marker .overlay.json)
#   BENCH_DEPLOY_COMMIT  deploy commit in the marker
#   BENCH_WORK        private run directory (mode 700) outside any checkout
#   BENCH_IMAGE       image built from the overlay (labels checked against core HEAD and the deploy commit)
#   BENCH_LIB         optional: a core lib/ directory mounted read-only over the image's /opt/app/lib in the
#                     api and driver containers (per-step re-measurement without a rebuild; labelled in results)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
: "${BENCH_CORE:?}" "${BENCH_DEPLOY_COMMIT:?}" "${BENCH_WORK:?}" "${BENCH_IMAGE:?}"
cmd=$1 label=$2 N=$3; shift 3
mt="$BENCH_CORE/deploy/multitenant"
project="nsauthz-$label-n$N"; dir="$BENCH_WORK/$label-n$N"
port=$(( 31000 + (N % 10000) ))
extra="$dir/compose.bench.yaml"
compose() { docker compose -p "$project" --env-file "$dir/env" -f "$mt/compose.yaml" -f "$extra" "$@"; }
psql_super() { compose exec -T postgres psql -X -q -At -F $'\t' -v ON_ERROR_STOP=1 -U postgres -d postgres "$@"; }

write_extra() {
  local libmount=""
  [ -n "${BENCH_LIB:-}" ] && libmount="      - ${BENCH_LIB}:/opt/app/lib:ro"
  cat > "$extra" <<EOF
services:
  postgres:
    command: [postgres, -c, shared_preload_libraries=pg_stat_statements, -c, pg_stat_statements.track=top]
  api:
    environment:
      NODE_OPTIONS: --require /bench/instrument.cjs
      BENCH_OUT: /bench-out
    volumes:
      - $here:/bench:ro
      - $dir/out:/bench-out
$libmount
EOF
}

case "$cmd" in
  up)
    [ -e "$dir" ] && { echo "exists: $dir" >&2; exit 1; }
    mkdir -p "$dir/out"; chmod 700 "$dir"
    [ -e "$mt/.env" ] && { echo "$mt/.env exists" >&2; exit 1; }
    [ "$(node -p 'require(process.argv[1]).deployCommit' "$mt/.overlay.json")" = "$BENCH_DEPLOY_COMMIT" ] || { echo "overlay marker is not BENCH_DEPLOY_COMMIT" >&2; exit 1; }
    (cd "$mt" && node prepare.js --state "$dir/state" --port "$port") > "$dir/prepare.txt"
    mv "$mt/.env" "$dir/env"
    printf 'NS_DEMO_IMAGE=%s\nNS_DEMO_TENANTS=%s\nNS_BOOTSTRAP_CONFIG_MAX_BYTES=4194304\nNS_DEMO_SOCKETS_PER_TENANT=4\n' "$BENCH_IMAGE" "$N" >> "$dir/env"
    rev=$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$BENCH_IMAGE")
    [ "$rev" = "$(git -C "$BENCH_CORE" rev-parse HEAD)" ] || { echo "image revision $rev does not match core HEAD" >&2; exit 1; }
    drev=$(docker image inspect --format '{{index .Config.Labels "org.nightscout.deploy.revision"}}' "$BENCH_IMAGE")
    [ "$drev" = "$BENCH_DEPLOY_COMMIT" ] || { echo "image deploy revision $drev does not match" >&2; exit 1; }
    echo "source $rev deploy $drev lib ${BENCH_LIB:-image}" | tee "$dir/source.txt"
    write_extra
    compose up -d --wait postgres vault >/dev/null 2>&1
    psql_super -c 'CREATE EXTENSION IF NOT EXISTS pg_stat_statements' >/dev/null
    t0=$(date +%s)
    compose --profile ops run --rm bootstrap > "$dir/bootstrap.log" 2>&1 || { echo "bootstrap failed" >&2; tail -3 "$dir/bootstrap.log" >&2; exit 1; }
    echo "bootstrap $(( $(date +%s) - t0 )) s"
    node -e 'const t=require(process.argv[1]).tenants.map(({id,host,dataToken})=>({id,host,token:dataToken}));require("fs").writeFileSync(process.argv[2],JSON.stringify(t),{mode:0o600});' \
      "$dir/state/ops/tenants.json" "$dir/tenants.private.json"
    compose up -d --no-deps api
    for i in $(seq 1 900); do
      compose logs --no-color api 2>/dev/null | grep -q 'Tenant warm drained' && break; sleep 1; done
    compose logs --no-color api 2>/dev/null | grep -E 'Listening|Tenant warm drained' | tail -2
    ;;
  restart)
    write_extra
    compose up -d --no-deps --force-recreate api
    for i in $(seq 1 900); do
      compose logs --no-color api 2>/dev/null | grep -q 'Tenant warm drained' && break; sleep 1; done
    compose logs --no-color api 2>/dev/null | grep -E 'Tenant warm drained' | tail -1
    ;;
  run)
    windows=$1; profile=${2:-0}; shift 2 || shift $#
    net="${project}_backend"
    libmount=(); [ -n "${BENCH_LIB:-}" ] && libmount=(-v "$BENCH_LIB:/opt/app/lib:ro")
    stamp=$(date -u +%Y%m%dT%H%M%SZ)
    echo "$stamp load=$(cut -d' ' -f1-3 /proc/loadavg) containers=$(docker ps -q | wc -l)" >> "$dir/host.txt"
    docker run --rm --name "$project-driver" --network "$net" -u "$(id -u):$(id -g)" --read-only --tmpfs /tmp \
      -v "$here:/bench:ro" -v "$dir/state/ipc:/run/ns-ipc" -v "$dir/tenants.private.json:/tenants.private.json:ro" \
      -v "$dir:/work" -v "$dir/out:/out" "${libmount[@]}" -w /opt/app "$BENCH_IMAGE" \
      node /bench/driver.cjs --windows "$windows" --profile "$profile" --label "$label-$stamp" --out "/out/$stamp.json" "$@"
    echo "result $dir/out/$stamp.json"
    ;;
  down)
    [ -f "$dir/env" ] && compose --profile ops down -v --remove-orphans >/dev/null 2>&1 || true
    rm -rf "$dir/state" "$dir/tenants.private.json" "$dir/jwts.private.json" "$dir/env"
    ;;
  *) echo "unknown $cmd" >&2; exit 64 ;;
esac
