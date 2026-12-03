#!/bin/sh
# Runs in the fixture image (tool image + /fixture) on the PostgreSQL node: commission the empty database the way the
# deploy bootstrap and provisioning leave it (commission-local.cjs), then restore the fixture files (restore.cjs), as
# fixture-files/restore-local.sh does on a workstation. Outputs under /work/pgscale/restore on the PostgreSQL volume.
set -eu
OUT=/work/pgscale/restore
mkdir -p "$OUT"; chmod 700 "$OUT"
cp /run/pg/password "$OUT/postgres-password"
PW=$(cat "$OUT/postgres-password")
TENANTS=$(node -e 'console.log(require("/fixture/MANIFEST.json").key.tenants)')
start=$(date +%s)
node /opt/fixture/commission-local.cjs "postgres://postgres:$PW@pg:5432/nightscout_compose_test" "$TENANTS" nsdemo_storagekeys "$OUT" > "$OUT/commission.json"
echo "commission seconds $(( $(date +%s) - start ))" | tee "$OUT/commission-seconds.txt"
node -e '
const m = require("/fixture/MANIFEST.json"), r = require(process.argv[1] + "/roster.json");
const req = { namespace: "local", runId: "local", prefix: m.key.layout.prefix, roster: r.map(t => t.id), spec: m.key.generator,
  source: m.source, consumer: "evaluator-compose-demo-completed", storageKeysNamespace: m.key.layout.storageKeysNamespace,
  uuidHandling: m.key.uuidHandling, streams: Number(process.argv[2]) };
require("fs").writeFileSync(process.argv[1] + "/request.json", JSON.stringify(req));' "$OUT" "${STREAMS:-4}"
start=$(date +%s)
FIXTURE_PG_HOST=pg FIXTURE_ADMIN_PASSWORD_FILE="$OUT/postgres-password" FIXTURE_SERVING_URL_FILE="$OUT/ns_api_pg" FIXTURE_REQUEST="$OUT/request.json" \
  node /opt/fixture/restore.cjs > "$OUT/receipt.json" 2> "$OUT/restore.err" || { tail -c 4000 "$OUT/restore.err"; exit 1; }
echo "restore wall seconds $(( $(date +%s) - start ))" | tee "$OUT/restore-seconds.txt"
tail -c 1500 "$OUT/receipt.json"
echo RESTORE_DONE
