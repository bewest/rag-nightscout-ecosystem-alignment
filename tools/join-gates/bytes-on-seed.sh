#!/usr/bin/env bash
# Gate 2. usage: bytes-on-seed.sh <candidate core commit> [--baseline <commit>] [--control extra-index|drop-row] [--out FILE]
# Bytes are a signal: no budgets. --baseline names the commit whose report (bytes-<sha9>.json in the work dir, or BASELINE_REPORT) the delta is taken against.
# Exit 1 only on a measurement error (count mismatch, missing table).
# Bytes per tenant-day and per row, by table, on the storage-volume brief section 3 seed
# (SEED, default lean-layout-bytes-20261125/seed/s14d), in an own PostgreSQL 16.15 tmpfs container.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cand=$1; shift
out=; control=; baseline=
while [ $# -gt 0 ]; do case $1 in --out) out=$2; shift 2;; --control) control=$2; shift 2;; --baseline) baseline=$2; shift 2;; *) echo "unknown $1" >&2; exit 2;; esac; done
work=${JG_WORK:-/mnt/data/nightscout-workspace/artifacts/join-gates-20261126}
SEED=${SEED:-/mnt/data/nightscout-workspace/artifacts/lean-layout-bytes-20261125/seed/s14d}
csha=$("$here/prepare-tree.sh" "$cand" "$work/trees/cand-${cand:0:9}" | tail -1)
bargs=()
if [ -n "$baseline" ]; then
  bsha=$(git --git-dir="${CRM_GIT:-/home/bewest/src/rag-nightscout-ecosystem-alignment/externals/cgm-remote-monitor-official/.git}" rev-parse --verify "$baseline^{commit}")
  bfile=${BASELINE_REPORT:-$work/bytes-${bsha:0:9}.json}
  [ -f "$bfile" ] || { echo "no baseline report $bfile; run this gate on $baseline first" >&2; exit 2; }
  bargs=(--baseline-commit "$bsha" --baseline-report "$bfile")
fi
out=${out:-$work/bytes-${csha:0:9}${control:+-control-$control}.json}
name=jg-bytes-pg-$$; pw=$(head -c12 /dev/urandom | od -An -tx1 | tr -d ' \n')
docker run -d --rm --name "$name" --tmpfs /var/lib/postgresql/data:size=8g --shm-size=512m -e POSTGRES_PASSWORD="$pw" -p 127.0.0.1::5432 \
  postgres:16.15 -c fsync=off -c synchronous_commit=off -c full_page_writes=off >/dev/null
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
port=$(docker port "$name" 5432/tcp | head -1 | sed 's/.*://')
for i in $(seq 60); do docker exec "$name" pg_isready -U postgres >/dev/null 2>&1 && break; sleep 1; done
echo "candidate $csha postgres $(docker exec "$name" psql -U postgres -Atc 'show server_version') seed $SEED"
NODE_OPTIONS=--max-old-space-size=6000 node "$here/bytes-on-seed.js" --tree "$work/trees/cand-${cand:0:9}" \
  --pg "postgres://postgres:$pw@127.0.0.1:$port/postgres" --seed "$SEED" --out "$out" ${control:+--control $control} "${bargs[@]}"
echo "report $out"
