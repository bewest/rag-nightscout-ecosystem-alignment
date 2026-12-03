#!/bin/sh
# pgcpu.sh <out file> [seconds]: inside the PostgreSQL container, every N s (default 5) one line: epoch ms, the
# container's cgroup v2 CPU usage (usec), host /proc/stat totals (busy and all jiffies), memory.current and the data
# directory's size is not read (cheap only). Runs beside postgres (lab wrapper); stops with the container.
out=$1; every=${2:-5}
while :; do
  now=$(date +%s%3N)
  cg=$(awk '/^usage_usec/ {print $2}' /sys/fs/cgroup/cpu.stat 2>/dev/null)
  mem=$(cat /sys/fs/cgroup/memory.current 2>/dev/null)
  set -- $(head -1 /proc/stat)
  idle=$(( $5 + $6 )); total=$(( $2 + $3 + $4 + $5 + $6 + $7 + $8 + $9 ))
  printf '{"at":%s,"cgroupUsageUs":%s,"hostIdle":%s,"hostTotal":%s,"memoryBytes":%s}\n' "$now" "${cg:-null}" "$idle" "$total" "${mem:-null}" >> "$out"
  sleep "$every"
done
