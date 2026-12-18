#!/usr/bin/env bash
# api replicas bench (2026-11-12, MT-API-FIXED-ROSTER / MT-ENDPOINT-TRANSPORT): the one-host
# multitenant Compose reference (nightscout-deploy d1c7aca overlaid on core) with R equal api
# replicas behind one service address. Synthetic data only. Modelled on ../capacity/cap.sh.
#
#   replicas.sh deploy    <label> <N> <R>             prepare + bootstrap + replicate + start every role
#   replicas.sh replicate <label> <N> <R> [flags]     re-derive the replica files (replicate.js flags), recreate callers
#   replicas.sh spread    <label> <N> <K>             K sockets + K token exchanges; per-replica request counts
#   replicas.sh load      <label> <N> <s> <C> <ACCEL> authorize driver (concurrency C) + k6 HTTP (cadence x ACCEL)
#   replicas.sh drive     <label> <N> <s> <C> [target] authorize driver only (output on stdout)
#   replicas.sh restore   <label> <N>                 export tenant A, then restore it through the roster
#   replicas.sh teardown  <label> <N>
#
# Environment: RP_CORE (core tree at the commit under test with deploy/multitenant = the deploy
# commit's bindings/compose/multitenant), RP_DEPLOY + RP_DEPLOY_COMMIT, RP_WORK (private run
# directory outside any checkout), RP_IMAGE (labelled with both revisions), RP_NODE_PATH (core
# node_modules for socket.io-client), RP_PG_MAX_CONNECTIONS (default 300).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); cap="$here/../capacity"
: "${RP_CORE:?}" "${RP_DEPLOY:?}" "${RP_DEPLOY_COMMIT:?}" "${RP_WORK:?}" "${RP_IMAGE:?}"
K6_IMAGE=${K6_IMAGE:-grafana/k6:1.3.0}
cmd=$1 label=$2 N=$3; shift 3
mt="$RP_CORE/deploy/multitenant"
project="nsrep-$label-n$N"; dir="$RP_WORK/$label-n$N"
port=$(( 31000 + (N % 10000) + ( $(printf '%s' "$label" | cksum | cut -d' ' -f1) % 50 ) * 10 ))
[ -f "$dir/port" ] && port=$(cat "$dir/port")
files=(-f "$mt/compose.yaml" -f "$here/compose.bench.yaml")
[ -f "$dir/gen/compose.replicas.yaml" ] && files+=(-f "$dir/gen/compose.replicas.yaml")
compose() { docker compose -p "$project" --env-file "$dir/env" "${files[@]}" "$@"; }
psql_super() { compose exec -T postgres psql -X -q -At -F $'\t' -v ON_ERROR_STOP=1 -U postgres -d postgres "$@"; }
replicas() { node -e 'const r=require(process.argv[1]).replicas;console.log(r.join(" "))' "$dir/gen/replicate.json"; }
host_label() {
  { echo "date_utc=$(date -u +%FT%TZ)"; echo "loadavg=$(cut -d' ' -f1-3 /proc/loadavg)"; echo "cores=$(nproc)"
    echo "mem_available_kb=$(awk '/MemAvailable/{print $2}' /proc/meminfo)"
    echo "containers_other=$(docker ps --format '{{.Names}}' | grep -vc "^$project-" || true)"; } > "$1"
}
diag_mark() { date +%s%3N > "$1"; }
diag_window() { # $1 start-ms file, $2 end-ms file, $3 out json
  for s in $(replicas); do compose logs --no-color "$s" 2>/dev/null | grep -o 'DIAGREP .*' | cut -c9- | sed "s/^/$s\t/"; done > "$3.raw"
  node "$here/diag-window.js" "$3.raw" "$(cat "$1")" "$(cat "$2")" > "$3"
}
pg_window() { # $1 out prefix
  psql_super -c "SELECT r.rolname, sum(s.calls), round(sum(s.total_exec_time)::numeric,1) FROM pg_stat_statements s JOIN pg_roles r ON r.oid=s.userid WHERE r.rolname LIKE 'nsdemo%' GROUP BY 1 ORDER BY 3 DESC" > "$1-pg-by-role.tsv"
  psql_super -c "SELECT usename, state, count(*) FROM pg_stat_activity WHERE datname='nightscout_compose_test' GROUP BY 1,2 ORDER BY 1,2" > "$1-pg-conns.tsv"
}
cpu_window() { # $1 out json: cgroup CPU microseconds per role container (call before and after)
  local first=1; printf '{"at":%s' "$(date +%s%3N)"
  for svc in $(replicas) realtime evaluator tenant-admin postgres nginx; do
    local id; id=$(compose ps -q "$svc" 2>/dev/null || true); [ -n "$id" ] || continue
    printf ',"%s":%s' "$svc" "$(docker exec "$id" cat /sys/fs/cgroup/cpu.stat 2>/dev/null | awk '/^usage_usec/{print $2}')"
  done; echo '}'
}

case "$cmd" in
  deploy)
    R=$1
    [ -e "$dir" ] && { echo "exists: $dir" >&2; exit 1; }
    mkdir -p "$dir"; chmod 700 "$dir"; echo "$port" > "$dir/port"
    [ -e "$mt/.env" ] && { echo "$mt/.env exists" >&2; exit 1; }
    host_label "$dir/host-deploy.txt"
    node "$cap/prepare-overlay.js" "$RP_CORE" "$RP_DEPLOY" "$RP_DEPLOY_COMMIT" --state "$dir/state" --port "$port" > "$dir/prepare.txt"
    mv "$mt/.env" "$dir/env"
    printf 'NS_DEMO_IMAGE=%s\nNS_DEMO_TENANTS=%s\nNS_BOOTSTRAP_CONFIG_MAX_BYTES=4194304\nNS_DEMO_SOCKETS_PER_TENANT=4\nRP_PG_MAX_CONNECTIONS=%s\n' \
      "$RP_IMAGE" "$N" "${RP_PG_MAX_CONNECTIONS:-300}" >> "$dir/env"
    rev=$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$RP_IMAGE")
    [ "$rev" = "$(git -C "$RP_CORE" rev-parse HEAD)" ] || { echo "image revision $rev is not core HEAD" >&2; exit 1; }
    drev=$(docker image inspect --format '{{index .Config.Labels "org.nightscout.deploy.revision"}}' "$RP_IMAGE")
    [ "$drev" = "$RP_DEPLOY_COMMIT" ] || { echo "image deploy revision $drev is not RP_DEPLOY_COMMIT" >&2; exit 1; }
    compose up -d --wait postgres vault >/dev/null 2>&1
    psql_super -c 'CREATE EXTENSION IF NOT EXISTS pg_stat_statements' >/dev/null
    compose --profile ops run --rm bootstrap > "$dir/bootstrap.log" 2>&1 || { echo "bootstrap failed" >&2; tail -3 "$dir/bootstrap.log" >&2; exit 1; }
    node -e 'const t=require(process.argv[1]).tenants.map(({id,host,dataToken})=>({id,host,token:dataToken}));require("fs").writeFileSync(process.argv[2],JSON.stringify(t),{mode:0o600});' \
      "$dir/state/ops/tenants.json" "$dir/tenants.private.json"
    node "$here/replicate.js" "$dir/state" "$R" "$mt" "$dir/gen" > "$dir/gen.json" 2>&1 || { cat "$dir/gen.json" >&2; exit 1; }
    cp "$dir/gen.json" "$dir/gen/replicate.json"
    files+=(-f "$dir/gen/compose.replicas.yaml")
    t0=$(date +%s.%N)
    compose up -d --wait $(replicas) > "$dir/up-api.log" 2>&1 || { echo "api replicas failed" >&2; tail -5 "$dir/up-api.log" >&2; exit 1; }
    t1=$(date +%s.%N)
    compose up -d --wait realtime evaluator tenant-admin ui nginx > "$dir/up-rest.log" 2>&1 || { echo "roles failed" >&2; tail -5 "$dir/up-rest.log" >&2; exit 1; }
    t2=$(date +%s.%N)
    printf '{"tenants":%s,"replicas":%s,"port":%s,"image":"%s","apiUpS":%.1f,"restUpS":%.1f}\n' "$N" "$R" "$port" "$RP_IMAGE" "$(echo "$t1 - $t0" | bc)" "$(echo "$t2 - $t1" | bc)" | tee "$dir/deploy.json"
    ;;
  replicate)
    R=$1; shift
    node "$here/replicate.js" "$dir/state" "$R" "$mt" "$dir/gen" "$@" | tee "$dir/gen/replicate.json"
    compose up -d --wait --force-recreate realtime evaluator tenant-admin nginx >/dev/null 2>&1 || { echo "recreate failed" >&2; exit 1; }
    ;;
  spread)
    K=$1; out="$dir/spread-$(date +%s)"; mkdir -p "$out"; cp "$dir/gen/replicate.json" "$out/"
    diag_mark "$out/t0"; sleep 2.5
    NODE_PATH="${RP_NODE_PATH:?}" node "$here/sockets.js" --base "http://127.0.0.1:$port" --tenants "$dir/tenants.private.json" --count "$K" | tee "$out/sockets.json"
    sleep 2.5; diag_mark "$out/t1"; diag_window "$out/t0" "$out/t1" "$out/replicas.json"; cat "$out/replicas.json"
    echo "$out"
    ;;
  drive)
    secs=$1 C=$2 target=${3:-http://api-internal:7001}
    compose --profile ops run --rm --no-deps -T -v "$here:/opt/bench:ro" demo node /opt/bench/drive.js --target "$target" --concurrency "$C" --seconds "$secs"
    ;;
  load)
    secs=$1 C=$2 ACCEL=$3; R=$(replicas | wc -w); out="$dir/load-r$R-c$C-a$ACCEL-$(date +%s)"; mkdir -p "$out"; cp "$dir/gen/replicate.json" "$out/"
    host_label "$out/host-before.txt"; psql_super -c 'SELECT pg_stat_statements_reset()' >/dev/null
    "$here/../compose-baseline/probes/sample.sh" "$project" "$dir/env" "$mt/compose.yaml" "$here/compose.bench.yaml" "$out" & sampler=$!
    cpu_window > "$out/cpu-before.json"; diag_mark "$out/t0"
    runid="rep-$label-n$N-$(date +%s)"
    if [ "$ACCEL" != 0 ]; then
      docker run --rm --name "$project-k6" --network host -u "$(id -u):$(id -g)" -v "$cap/k6:/scripts:ro" -v "$out:/out" -v "$dir/tenants.private.json:/tenants.private.json:ro" \
        -e BASE_URL="http://127.0.0.1:$port" -e TENANTS_FILE=/tenants.private.json -e RUN_ID="$runid" -e RUN_START="$(( $(date +%s) * 1000 - 86400000 ))" \
        -e DURATION="$secs" -e ACCEL="$ACCEL" -e HOT_FACTOR=1 \
        "$K6_IMAGE" run --quiet --summary-export /out/k6-summary.json /scripts/workload.js > "$out/k6.log" 2>&1 & k6=$!
    fi
    if [ "$C" != 0 ]; then compose --profile ops run --rm --no-deps -T -v "$here:/opt/bench:ro" demo node /opt/bench/drive.js --concurrency "$C" --seconds "$secs" > "$out/drive.json" 2> "$out/drive.err"
    else sleep "$secs"; fi
    [ -n "${k6:-}" ] && wait "$k6" || true
    diag_mark "$out/t1"; cpu_window > "$out/cpu-after.json"; pg_window "$out/load"; kill "$sampler" 2>/dev/null || true
    host_label "$out/host-after.txt"; diag_window "$out/t0" "$out/t1" "$out/replicas.json"
    cat "$out/drive.json" 2>/dev/null; cat "$out/replicas.json"; echo "$out"
    ;;
  restore)
    out="$dir/restore-$(date +%s)"; mkdir -p "$out"; cp "$dir/gen/replicate.json" "$out/"
    A=$(node -p 'require(process.argv[1]).tenants[0].id' "$dir/state/ops/tenants.json")
    ops() { compose --profile ops run --rm --no-deps -T demo node -r ./deploy/multitenant/load-env.js deploy/multitenant/restore.js "$@"; }
    ops export --tenant "$A" --directory /run/ns-artifacts > "$out/export.json" 2> "$out/export.err" || true
    digest=$(node -p 'try{require(process.argv[1]).digest||""}catch{""}' "$out/export.json")
    [ -n "$digest" ] && { ops restore --tenant "$A" --directory /run/ns-artifacts --digest "$digest" > "$out/restore.json" 2> "$out/restore.err" || true; }
    cat "$out/export.json" "$out/export.err" "$out/restore.json" "$out/restore.err" 2>/dev/null; echo "$out"
    ;;
  status)
    # Each replica's own public listener, for tenants A and B (direct, not through the edge).
    node -e 'const t=require(process.argv[1]).slice(0,2);for(const x of t)console.log(x.host+" "+x.token)' "$dir/tenants.private.json" | while read -r h tok; do
      for s in $(replicas); do compose exec -T "$s" node /opt/bench/status.js "$h" "$tok" </dev/null; done; done
    ;;
  hold)
    # Restore A through the roster and hold inside it (A suspended, committed, not reactivated): every
    # replica must refuse A and serve B; after release every replica serves A again.
    out="$dir/hold-$(date +%s)"; mkdir -p "$out"; cp "$dir/gen/replicate.json" "$out/"
    A=$(node -p 'require(process.argv[1])[0].id' "$dir/tenants.private.json")
    rm -f "$dir/state/artifacts/held" "$dir/state/artifacts/release"
    "$0" status "$label" "$N" > "$out/before.jsonl"
    compose --profile ops run --rm --no-deps -T -v "$here:/opt/bench:ro" demo node -r ./deploy/multitenant/load-env.js /opt/bench/hold-restore.js "$A" > "$out/restore.json" 2>&1 & rp=$!
    for i in $(seq 1 600); do [ -f "$dir/state/artifacts/held" ] && break; kill -0 $rp 2>/dev/null || break; sleep 0.5; done
    if [ -f "$dir/state/artifacts/held" ]; then "$0" status "$label" "$N" > "$out/held.jsonl"; else echo '{"held":false}' > "$out/held.jsonl"; fi
    touch "$dir/state/artifacts/release"; wait $rp || true
    "$0" status "$label" "$N" > "$out/after.jsonl"
    for f in before held after; do echo "== $f"; cat "$out/$f.jsonl"; done; cat "$out/restore.json"; echo "$out"
    ;;
  teardown)
    [ -f "$dir/env" ] && compose --profile ops down -v --remove-orphans >/dev/null 2>&1
    rm -rf "$dir/state" "$dir/tenants.private.json"; echo "torn down $project (raw output kept in $dir)"
    ;;
  *) echo "unknown command $cmd" >&2; exit 64 ;;
esac
