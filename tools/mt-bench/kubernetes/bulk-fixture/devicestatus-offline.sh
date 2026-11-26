#!/usr/bin/env bash
# Offline test of the builder's sealed device-status path and lean COPY columns against a join core's catalogues.
# usage: devicestatus-offline.sh <join core commit>   (own PostgreSQL 16.15 tmpfs container on a free port; removed at the end)
# env: CRM_NODE_MODULES (see tools/join-gates/prepare-tree.sh), JG_WORK (scratch, default /tmp)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../.." && pwd)
work=${JG_WORK:-$(mktemp -d)}
tree=$work/tree-${1:0:9}
sha=$("$repo/tools/join-gates/prepare-tree.sh" "$1" "$tree" | tail -1)
deps=$work/deps; mkdir -p "$deps"; cp "$here"/package*.json "$deps/"; (cd "$deps" && npm ci --ignore-scripts --no-audit --no-fund >/dev/null 2>&1)
name=bf-ds-pg-$$; pw=$(head -c12 /dev/urandom | od -An -tx1 | tr -d ' \n')
docker run -d --rm --name "$name" --tmpfs /var/lib/postgresql/data:size=2g --shm-size=256m -e POSTGRES_PASSWORD="$pw" -p 127.0.0.1::5432 \
  postgres:16.15 -c fsync=off -c wal_level=minimal -c max_wal_senders=0 >/dev/null
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
port=$(docker port "$name" 5432/tcp | head -1 | sed 's/.*://')
for i in $(seq 60); do docker exec "$name" pg_isready -U postgres >/dev/null 2>&1 && break; sleep 1; done
echo "core ${sha:0:9} postgres $(docker exec "$name" psql -U postgres -Atc 'show server_version')"
BULK_FIXTURE_APP_ROOT=$tree BULK_FIXTURE_PG_URI="postgres://postgres:$pw@127.0.0.1:$port/postgres" NODE_PATH=$deps/node_modules \
  node --test "$here/devicestatus.test.cjs"
