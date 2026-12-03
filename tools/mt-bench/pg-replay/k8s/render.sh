#!/usr/bin/env bash
# render.sh <out dir> <pg image> <fixture image> <tools image>: resolved manifests for the run directory.
#   pg-restore.yaml  restore settings (wal_level minimal; 16 GB shared buffers; maintenance_work_mem 2GB; max_wal_size 32GB)
#   pg-run.yaml      run settings (10k tier, shared_buffers 16GB, effective_cache_size 48GB, track_io_timing on,
#                    pg_stat_statements, max_connections 1200, wal_level replica)
#   restore-job.yaml, driver.yaml
set -euo pipefail
out=$1; pgimg=$2; fix=$3; tools=$4
here=$(cd "$(dirname "$0")" && pwd)
for v in "$pgimg" "$fix" "$tools"; do [[ "$v" == *@sha256:* ]] || { echo "image by digest required: $v" >&2; exit 64; }; done
common='-c max_connections=1200 -c reserved_connections=40 -c shared_buffers=16GB -c effective_cache_size=48GB -c work_mem=16MB -c maintenance_work_mem=2GB -c autovacuum_work_mem=1GB -c autovacuum_vacuum_cost_limit=2000 -c max_wal_size=32GB -c min_wal_size=4GB -c checkpoint_timeout=30min -c checkpoint_completion_target=0.9 -c wal_buffers=64MB -c wal_compression=lz4 -c random_page_cost=1.1 -c effective_io_concurrency=200 -c bgwriter_lru_maxpages=1000 -c client_connection_check_interval=250ms -c shared_preload_libraries=pg_stat_statements -c pg_stat_statements.max=10000 -c track_io_timing=on'
restore="$common -c wal_level=minimal -c max_wal_senders=0"
run="$common"
mkdir -p "$out"
sed -e "s|@PG_IMAGE@|$pgimg|" -e "s|@SETTINGS@|$restore|" -e "s|@PHASE@|restore|" "$here/pg.yaml.in" > "$out/pg-restore.yaml"
sed -e "s|@PG_IMAGE@|$pgimg|" -e "s|@SETTINGS@|$run|" -e "s|@PHASE@|run|" "$here/pg.yaml.in" > "$out/pg-run.yaml"
sed -e "s|@FIXTURE_IMAGE@|$fix|" "$here/restore-job.yaml.in" > "$out/restore-job.yaml"
sed -e "s|@TOOLS_IMAGE@|$tools|" "$here/driver.yaml.in" > "$out/driver.yaml"
echo "$out"
