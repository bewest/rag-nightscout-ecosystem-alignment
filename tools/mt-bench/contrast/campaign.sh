#!/usr/bin/env bash
# The published contrast campaign, mirroring ../compose-baseline/campaign.sh: per site count, deploy,
# real cadence (300 s) and 10x (120 s), the oracle control at N=10, teardown. Then (LADDER) an idle-only
# ceiling ladder. Every deploy is guarded: it is skipped when the predicted RAM in use would pass
# RAM_LIMIT_PCT (default 80) of MemTotal, at PER_SITE_MIB (default 130) per site.
#   campaign.sh [N ...]            LADDER="300 400" campaign.sh ...
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
counts=${*:-1 10 50 100 200}
guard() {
  local n=$1 total avail predicted limit
  total=$(awk '/MemTotal/{print $2}' /proc/meminfo); avail=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
  predicted=$(( total - avail + n * ${PER_SITE_MIB:-130} * 1024 )); limit=$(( total * ${RAM_LIMIT_PCT:-80} / 100 ))
  echo "guard N=$n: in use $(( (total - avail) / 1048576 )) GiB, predicted $(( predicted / 1048576 )) GiB, limit $(( limit / 1048576 )) GiB"
  [ "$predicted" -lt "$limit" ]
}
for n in $counts; do
  guard "$n" || { echo "STOP N=$n: predicted RAM over the limit"; break; }
  echo "== N=$n deploy $(date -u +%T) load $(cut -d' ' -f1 /proc/loadavg)"
  "$here/contrast.sh" deploy "$n" > "$NS_CON_WORK/deploy-n$n.log" 2>&1 || { echo "deploy N=$n failed"; tail -5 "$NS_CON_WORK/deploy-n$n.log"; "$here/contrast.sh" teardown "$n" >/dev/null 2>&1; continue; }
  BENCH_ACCEL=1 BENCH_DURATION=300 PROBE_INTERVAL_MS=5000 "$here/contrast.sh" run "$n" real > "$NS_CON_WORK/run-n$n-real.log" 2>&1; tail -1 "$NS_CON_WORK/run-n$n-real.log"
  BENCH_ACCEL=10 BENCH_DURATION=120 PROBE_INTERVAL_MS=5000 "$here/contrast.sh" run "$n" x10 > "$NS_CON_WORK/run-n$n-x10.log" 2>&1; tail -1 "$NS_CON_WORK/run-n$n-x10.log"
  IDLE_SECONDS=120 "$here/contrast.sh" idle "$n" idle > "$NS_CON_WORK/idle-n$n.log" 2>&1; tail -1 "$NS_CON_WORK/idle-n$n.log" | cut -c1-300
  if [ "$n" = 10 ]; then "$here/contrast.sh" control "$n" > "$NS_CON_WORK/control-n$n.log" 2>&1; tail -1 "$NS_CON_WORK/control-n$n.log"
    "$here/contrast.sh" markers "$n" > "$NS_CON_WORK/markers-n$n.log" 2>&1; tail -1 "$NS_CON_WORK/markers-n$n.log"; fi
  "$here/contrast.sh" teardown "$n" > /dev/null 2>&1
  echo "== N=$n done $(date -u +%T)"
done
for n in ${LADDER:-}; do
  guard "$n" || { echo "STOP ladder N=$n: predicted RAM over the limit"; break; }
  echo "== ladder N=$n deploy $(date -u +%T) load $(cut -d' ' -f1 /proc/loadavg)"
  "$here/contrast.sh" deploy "$n" > "$NS_CON_WORK/deploy-n$n.log" 2>&1 || { echo "deploy N=$n failed"; tail -5 "$NS_CON_WORK/deploy-n$n.log"; "$here/contrast.sh" teardown "$n" >/dev/null 2>&1; break; }
  IDLE_SECONDS=120 "$here/contrast.sh" idle "$n" idle > "$NS_CON_WORK/idle-n$n.log" 2>&1; tail -1 "$NS_CON_WORK/idle-n$n.log" | cut -c1-300
  echo "mem after idle: $(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo) GiB available"
  "$here/contrast.sh" teardown "$n" > /dev/null 2>&1
  echo "== ladder N=$n done $(date -u +%T)"
done
