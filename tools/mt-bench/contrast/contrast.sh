#!/usr/bin/env bash
# MT-BENCH-CONTRAST harness: N single-site Nightscout processes (`nightscout single`), one MongoDB
# database per site in one dedicated mongod container, one nginx routing each site's Host to its
# process. The same k6 workload and socket probe as MT-BENCH-BASELINE (../compose-baseline).
#
#   contrast.sh deploy   <N>          mongod + nginx containers, N site processes, provision, marker check
#   contrast.sh run      <N> [label]  host label, samplers, idle window, k6 + probe, restart, oracle, disk
#   contrast.sh control  <N>          oracle break-it control on the last run
#   contrast.sh markers  <N>          per-site marker check and its break-it control
#   contrast.sh restart  <N> [count]  SIGTERM + respawn the first <count> sites (the probe's socket sites)
#   contrast.sh teardown <N>          stop the processes, remove the ns-con-*-n<N> containers and state
#
# Environment (README.md): NS_CON_CORE (core checkout, own npm ci), NS_CON_WORK (private work dir),
# BENCH_DURATION, BENCH_ACCEL, BENCH_HOT_FACTOR, SOCKETS_HOT, SOCKETS_COLD, PROBE_INTERVAL_MS as in the
# baseline. NS_CON_MONGO_IMAGE (default mongo:7.0), NS_CON_MONGO_CACHE_GB (default 1).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
base_h="$here/../compose-baseline"
: "${NS_CON_CORE:?core checkout}" "${NS_CON_WORK:?private work dir}"
K6_IMAGE=${K6_IMAGE:-grafana/k6:1.3.0}
NGINX_IMAGE=${NGINX_IMAGE:-nginx@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10}
MONGO_IMAGE=${NS_CON_MONGO_IMAGE:-mongo:7.0}
MONGO_CACHE_GB=${NS_CON_MONGO_CACHE_GB:-1}
BENCH_DURATION=${BENCH_DURATION:-120}
BENCH_ACCEL=${BENCH_ACCEL:-60}
BENCH_HOT_FACTOR=${BENCH_HOT_FACTOR:-10}
SITE_PORT_BASE=${NS_CON_SITE_PORT_BASE:-21000}

cmd=${1:?command}; N=${2:?site count}
port=$((18600 + N)); mport=$((27300 + N % 100))
dir="$NS_CON_WORK/n$N"
mongo="ns-con-mongo-n$N"; nginx="ns-con-nginx-n$N"
mongosh_() { docker exec -i "$mongo" mongosh --quiet "$@"; }
# MongoDB server-side operation time (cumulative microseconds per op class) and op counts, for DB-ms.
# `top` per-namespace time (µs) summed over the site databases is the DB-ms instrument; opLatencies
# commands are left out (they include long-poll `hello` waits), reads + writes are kept as a cross-check.
dbops() { mongosh_ --eval 'const s=db.serverStatus(), top=db.adminCommand({top:1}).totals; let us=0, n=0;
  for (const [ns,v] of Object.entries(top)) if (ns.startsWith("ns_con_site_")) { us+=Number(v.total.time); n+=Number(v.total.count); }
  const L=k=>({us:Number(s.opLatencies[k].latency),ops:Number(s.opLatencies[k].ops)});
  print(JSON.stringify({t:Date.now()/1000,topUs:us,topOps:n,reads:L("reads"),writes:L("writes"),connections:s.connections.current}))' > "$1"; }

host_label() {
  local out=$1
  {
    echo "date_utc=$(date -u +%FT%TZ)"
    echo "cpu=$(lscpu | sed -n 's/^Model name:[[:space:]]*//p')"
    echo "cores=$(nproc)"
    echo "mem_total_kb=$(awk '/MemTotal/{print $2}' /proc/meminfo)"
    echo "mem_available_kb=$(awk '/MemAvailable/{print $2}' /proc/meminfo)"
    echo "disk=$(df -h /var/lib/docker 2>/dev/null | awk 'NR==2{print $1" size="$2" avail="$4" use="$5}')"
    echo "docker=$(docker version --format '{{.Server.Version}}')"
    echo "kernel=$(uname -r)"
    echo "node=$(node --version)"
    echo "loadavg=$(cut -d' ' -f1-3 /proc/loadavg)"
    echo "containers_running=$(docker ps -q | wc -l)"
    echo "containers_other=$(docker ps --format '{{.Names}}' | grep -vc "^ns-con-.*-n$N\$" || true)"
  } > "$out"
}

# One site process: environment from its private env file, detached, PID recorded.
start_site() {
  local i=$1
  ( set -a; . "$dir/sites/$i.env"; set +a; cd "$NS_CON_CORE"; exec setsid node bin/nightscout.js single ) \
    >> "$dir/logs/$i.log" 2>&1 < /dev/null &
  echo $! > "$dir/pids/$i"
}
stop_sites() { # SIGTERM, wait for exit (the server's own 10 s bound), then SIGKILL stragglers
  local p; local pids=()
  for i in "$@"; do p=$(cat "$dir/pids/$i" 2>/dev/null || true); [ -n "$p" ] && kill -0 "$p" 2>/dev/null && { kill -TERM "$p"; pids+=("$p"); }; done
  for _ in $(seq 1 150); do local alive=0; for p in "${pids[@]}"; do kill -0 "$p" 2>/dev/null && alive=1; done; [ $alive = 0 ] && return 0; sleep 0.1; done
  for p in "${pids[@]}"; do kill -KILL "$p" 2>/dev/null || true; done
}

case "$cmd" in
  deploy)
    [ -e "$dir" ] && { echo "exists: $dir (teardown first)" >&2; exit 1; }
    mkdir -p "$dir"/{sites,logs,pids}; chmod 700 "$dir" "$dir/sites"
    host_label "$dir/host-deploy.txt"
    t0=$(date +%s.%N)
    docker run -d --name "$mongo" -p "127.0.0.1:$mport:27017" "$MONGO_IMAGE" --wiredTigerCacheSizeGB "$MONGO_CACHE_GB" >/dev/null
    for _ in $(seq 1 120); do mongosh_ --eval 'db.adminCommand({ping:1}).ok' 2>/dev/null | grep -q 1 && break; sleep 0.5; done
    mongosh_ --eval 'db.version()' > "$dir/mongo-version.txt"
    t1=$(date +%s.%N)
    # Site plan (private: holds API_SECRETs): id, host, port, database, marker.
    node "$here/plan.js" "$N" "$SITE_PORT_BASE" "$mport" "$dir"
    t2=$(date +%s.%N)
    for i in $(seq 0 $((N - 1))); do start_site "$i"; done
    node "$here/ready.js" "$dir" > "$dir/ready.json"
    t3=$(date +%s.%N)
    node "$here/provision.js" "$dir" > "$dir/provision.json"
    t4=$(date +%s.%N)
    node "$here/nginx-conf.js" "$dir" "$port" > "$dir/nginx.conf"
    docker run -d --name "$nginx" --network host -v "$dir/nginx.conf:/etc/nginx/nginx.conf:ro" "$NGINX_IMAGE" >/dev/null
    for _ in $(seq 1 100); do curl -s -o /dev/null "http://127.0.0.1:$port/" && break; sleep 0.2; done
    t5=$(date +%s.%N)
    mongosh_ --eval "$(node "$here/oracle/disk-js.js" "$dir" none)" > "$dir/disk-empty.txt"
    printf '{"sites":%s,"port":%s,"mongoSeconds":%.1f,"startSeconds":%.1f,"provisionSeconds":%.1f,"nginxSeconds":%.1f,"ready":%s,"provision":%s}\n' \
      "$N" "$port" "$(echo "$t1 - $t0" | bc)" "$(echo "$t3 - $t2" | bc)" "$(echo "$t4 - $t3" | bc)" "$(echo "$t5 - $t4" | bc)" \
      "$(cat "$dir/ready.json")" "$(cat "$dir/provision.json")" > "$dir/deploy.json"
    node "$here/markers.js" "$dir" "http://127.0.0.1:$port" > "$dir/markers.txt" || { cat "$dir/markers.txt"; exit 1; }
    tail -1 "$dir/markers.txt"
    cat "$dir/deploy.json" | head -c 400; echo
    ;;
  restart)
    count=${3:-$N}
    ids=$(seq 0 $((count - 1)))
    # shellcheck disable=SC2086
    stop_sites $ids
    for i in $ids; do start_site "$i"; done
    ;;
  run)
    label=${3:-run}
    out="$dir/$label"; mkdir -p "$out"
    base="http://127.0.0.1:$port"
    host_label "$out/host-before.txt"
    node -e 'const s=require(process.argv[1]);require("fs").writeFileSync(process.argv[2],JSON.stringify(s.map(({id,host,token})=>({id,host,token}))),{mode:0o600})' \
      "$dir/sites.private.json" "$out/tenants.private.json"
    runid="bench-$(date +%s)"; echo "$runid" > "$out/runid"
    hot=${SOCKETS_HOT:-20}; cold=${SOCKETS_COLD:-40}
    printf '{"duration":%s,"accel":%s,"hotFactor":%s,"k6Image":"%s","socketsHot":%s,"socketsCold":%s,"probeIntervalMs":%s,"baseUrl":"%s"}\n' \
      "$BENCH_DURATION" "$BENCH_ACCEL" "$BENCH_HOT_FACTOR" "$K6_IMAGE" "$hot" "$cold" "${PROBE_INTERVAL_MS:-2000}" "$base" > "$out/bench.json"
    echo "mongo $(docker inspect --format '{{.Image}}' "$mongo")" > "$out/image-ids.txt"
    echo "nginx $(docker inspect --format '{{.Image}}' "$nginx")" >> "$out/image-ids.txt"
    echo "core $(git -C "$NS_CON_CORE" rev-parse HEAD)" >> "$out/image-ids.txt"
    mongosh_ --eval "$(node "$here/oracle/disk-js.js" "$dir" "$runid")" > "$out/disk-before.txt"
    node "$here/probes/sample.js" "$dir" "$out" "$mongo" "$nginx" &
    sampler=$!
    trap 'kill $sampler 2>/dev/null || true' EXIT
    dbops "$out/dbops-0.json"
    echo "idle_start=$(date +%s.%N)" > "$out/phases.txt"; sleep 30; echo "idle_end=$(date +%s.%N)" >> "$out/phases.txt"
    dbops "$out/dbops-1.json"
    # The probe restarts every site that holds probe sockets (hot + cold), as the baseline restarts realtime.
    sock_sites=$(( N - 1 < cold ? N : cold + 1 ))
    RESTART_CMD="'$here/contrast.sh' restart $N $sock_sites >> '$out/restart.log' 2>&1" \
      NODE_PATH="$NS_CON_CORE/node_modules" node "$base_h/probes/fanout.js" --base "$base" --tenants "$out/tenants.private.json" --runid "$runid" \
      --duration "$BENCH_DURATION" --out "$out/fanout.json" > "$out/fanout.log" 2>&1 &
    probe=$!
    echo "load_start=$(date +%s.%N)" >> "$out/phases.txt"
    docker run --rm --network host -u "$(id -u):$(id -g)" -v "$base_h/k6:/scripts:ro" -v "$out:/out" \
      -e BASE_URL="$base" -e TENANTS_FILE=/out/tenants.private.json -e RUN_ID="$runid" -e RUN_START="$(( $(date +%s) * 1000 - 86400000 ))" \
      -e DURATION="$BENCH_DURATION" -e ACCEL="$BENCH_ACCEL" -e HOT_FACTOR="$BENCH_HOT_FACTOR" \
      "$K6_IMAGE" run --quiet --summary-export /out/k6-summary.json /scripts/workload.js > "$out/k6.log" 2>&1 || echo "k6 exit $?" >> "$out/k6.log"
    echo "load_end=$(date +%s.%N)" >> "$out/phases.txt"
    dbops "$out/dbops-2.json"
    wait $probe || echo "probe exit $?" >> "$out/fanout.log"
    echo "reconnect_end=$(date +%s.%N)" >> "$out/phases.txt"
    kill $sampler 2>/dev/null || true; wait $sampler 2>/dev/null || true; trap - EXIT
    "$here/oracle/oracle.sh" "$mongo" "$dir" "$out" > "$out/oracle.txt" || true
    mongosh_ --eval 'db.adminCommand({fsync:1}).ok' >/dev/null
    mongosh_ --eval "$(node "$here/oracle/disk-js.js" "$dir" "$runid")" > "$out/disk.txt" || true
    host_label "$out/host-after.txt"
    rm -f "$out/tenants.private.json"
    node "$here/summarize.js" "$out" "$N" > "$out/summary.json"
    cat "$out/oracle.txt" | tail -1
    ;;
  idle)
    # Idle-only window for the ceiling ladder: no clients, samplers and DB op time for IDLE_SECONDS.
    label=${3:-idle}; out="$dir/$label"; mkdir -p "$out"
    host_label "$out/host-before.txt"
    node "$here/probes/sample.js" "$dir" "$out" "$mongo" "$nginx" &
    sampler=$!; trap 'kill $sampler 2>/dev/null || true' EXIT
    sleep 4; dbops "$out/dbops-0.json"
    echo "idle_start=$(date +%s.%N)" > "$out/phases.txt"; sleep "${IDLE_SECONDS:-60}"; echo "idle_end=$(date +%s.%N)" >> "$out/phases.txt"
    dbops "$out/dbops-1.json"
    kill $sampler 2>/dev/null || true; wait $sampler 2>/dev/null || true; trap - EXIT
    host_label "$out/host-after.txt"
    node "$here/summarize.js" "$out" "$N" > "$out/summary.json"
    node -e 'const s=require(process.argv[1]);console.log(JSON.stringify({n:s.tenants,idle:s.processes.idle,mongo:s.cpuRss.mongo?.idle,db:s.db,marginal:s.marginal}))' "$out/summary.json"
    ;;
  control)
    out=$(dirname "$(ls -t "$dir"/*/runid | head -1)")
    "$here/oracle/control.sh" "$mongo" "$dir" "$out"
    ;;
  markers)
    node "$here/markers.js" "$dir" "http://127.0.0.1:$port" | tail -1
    echo "break-it: expectations rotated by one site"
    if MARKERS_ROTATE=1 node "$here/markers.js" "$dir" "http://127.0.0.1:$port" | tail -1; then echo "MARKER CONTROL FAIL (rotated expectations passed)"; exit 1; else echo "MARKER CONTROL PASS"; fi
    ;;
  teardown)
    if [ -d "$dir/pids" ]; then
      # shellcheck disable=SC2046
      stop_sites $(ls "$dir/pids")
    fi
    docker rm -f -v "$nginx" "$mongo" >/dev/null 2>&1 || true
    rm -rf "$dir/sites" "$dir/sites.private.json"
    ;;
  *) echo "unknown command $cmd" >&2; exit 64 ;;
esac
