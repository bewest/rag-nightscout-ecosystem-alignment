#!/usr/bin/env bash
# Freeze isolated full suite (C7(4)), run once per frozen candidate: every test file outside the browser and measurement
# tiers in its own isolated databases, FREEZE_JOBS (default 6) at a time, against this script's own PostgreSQL 16 and
# MongoDB 8 containers (removed at the end). MongoDB runs as S4a recreated it, with a raised nofile limit, and with its
# data on tmpfs as round 3's candidate 2 did: the earlier crashes under parallel load were "Too many open files". A red
# file not named in the known-reds list re-runs alone at --jobs 1, which separates interference from a regression.
# Wall time is a signal only when no capacity measurement shares the host.
# usage: freeze-suite.sh <core worktree> <expected head sha> <deploy binding dir> <out dir (new)> [known-reds.txt]
# env: FREEZE_JOBS (6), FREEZE_PREFIX (container names, default freeze-<pid>), FREEZE_PG_PORT (55591), FREEZE_MONGO_PORT
#      (55592), FREEZE_PG_IMAGE (postgres:16.15), FREEZE_MONGO_IMAGE (mongo:8.0.34), OREF0_ROOT (externals/oref0).
set -eu
core=$(realpath "$1"); head=$2; binding=$(realpath "$3"); out=$(realpath -m "$4"); known=${5:+$(realpath "$5")}
jobs=${FREEZE_JOBS:-6}; prefix=${FREEZE_PREFIX:-freeze-$$}; pgport=${FREEZE_PG_PORT:-55591}; mongoport=${FREEZE_MONGO_PORT:-55592}
test ! -e "$out"; mkdir -p "$out"
cd "$core"
test "$(git rev-parse HEAD)" = "$head"
test -z "$(git status --porcelain)"
pw=$(head -c16 /dev/urandom | od -An -tx1 | tr -d ' \n')
cleanup() { docker rm -f "$prefix-pg" "$prefix-mongo" >/dev/null 2>&1 || true; }
trap cleanup EXIT
docker run -d --name "$prefix-pg" -p "127.0.0.1:$pgport:5432" -e POSTGRES_PASSWORD="$pw" -e POSTGRES_DB=freeze_test \
  --tmpfs /var/lib/postgresql/data:rw,size=8g "${FREEZE_PG_IMAGE:-postgres:16.15}" >/dev/null
docker run -d --name "$prefix-mongo" -p "127.0.0.1:$mongoport:27017" --ulimit nofile=1048576:1048576 \
  --tmpfs /data/db:rw,size=8g "${FREEZE_MONGO_IMAGE:-mongo:8.0.34}" >/dev/null
for i in $(seq 60); do docker exec "$prefix-pg" pg_isready -U postgres -d freeze_test >/dev/null 2>&1 &&
  docker exec "$prefix-mongo" mongosh --quiet --eval 'db.runCommand({ping:1}).ok' >/dev/null 2>&1 && break; sleep 1; done
sleep 2; docker exec "$prefix-pg" pg_isready -U postgres -d freeze_test >/dev/null
docker exec "$prefix-mongo" mongosh --quiet --eval 'db.version()' > "$out/mongo-version.txt"
export NS_TEST_POSTGRES_ADMIN_URI=postgres://postgres:$pw@127.0.0.1:$pgport/freeze_test NS_TEST_POSTGRES_URI=postgres://postgres:$pw@127.0.0.1:$pgport/freeze_test
export NS_TEST_MONGO_ADMIN_URI=mongodb://127.0.0.1:$mongoport/freeze_test CUSTOMCONNSTR_mongo=mongodb://127.0.0.1:$mongoport/freeze_test
export NS_TENANT_RECOMMISSION_SOURCE_COMMIT=$head NS_DEPLOY_BINDING=$binding
export OREF0_ROOT=${OREF0_ROOT:-/home/bewest/src/rag-nightscout-ecosystem-alignment/externals/oref0}
export TZ=UTC NODE_ENV=test TEST_ENV_FILE=/dev/null
unset MONGO_CONNECTION STORAGE_URI MONGO MONGOLAB_URI
flags=$(node -e "const rows=require('./scripts/test-multitenant').INVENTORY; console.log(Object.entries(Object.assign({},...rows.map(r=>r.flags))).map(([k,v])=>k+'='+v).join(' '))")
export $flags
echo "$flags" > "$out/flags.txt"
# The PostgreSQL-global file runs alone, first.
solo=tests/tenant-rest-treatments.integration.test.js
mapfile -t corpus < <(node -e "const t=require('./scripts/test-tiers'),skip=new Set(Object.values(t.MAP.tiers).flatMap(x=>[...(x.first||[]),...(x.last||[])])); for(const f of t.listTestFiles()) if(!['browser','measurement'].includes(t.tierOf(f)) && f!==process.argv[1] && !skip.has(f)) console.log(f)" "$solo")
test "${#corpus[@]}" -gt 800
printf '%s\n' "${corpus[@]}" > "$out/corpus.txt"
start=$(date +%s)
set +e
solo_rc=0
if [ -e "$solo" ]; then node scripts/test-tiers.js isolated integration --summary "$out/pg-global.json" --jobs 1 "$solo" > "$out/pg-global.log" 2>&1; solo_rc=$?; fi
node scripts/test-tiers.js isolated unit,dom,dependency,core,harness,integration,stress --summary "$out/broad.json" --jobs "$jobs" "${corpus[@]}" > "$out/broad.log" 2>&1
broad_rc=$?
wall=$(( $(date +%s) - start ))
# Red files not in the known list, each re-run alone.
mapfile -t reds < <(node -e "const s=require(process.argv[1]),k=new Set(process.argv[2]?require('fs').readFileSync(process.argv[2],'utf8').split('\n').filter(Boolean):[]);
  for(const f of s.files) if(f.status!=='pass'&&!k.has(f.file)) console.log(f.file)" "$out/broad.json" "${known:-}")
mkdir -p "$out/alone"; still=0
for file in "${reds[@]}"; do
  name=$(basename "$file" .js)
  node scripts/test-tiers.js isolated unit,dom,dependency,core,harness,integration,stress --summary "$out/alone/$name.json" --jobs 1 "$file" > "$out/alone/$name.log" 2>&1 \
    && echo "interference $file" || echo "red-alone $file"
done | tee "$out/alone.txt"
grep -q '^red-alone' "$out/alone.txt" && still=1
printf 'jobs=%s pg-global=%s broad=%s new-reds=%s red-alone=%s wall=%ss\n' "$jobs" "$solo_rc" "$broad_rc" "${#reds[@]}" \
  "$(grep -c '^red-alone' "$out/alone.txt")" "$wall" | tee "$out/run.log"
exit "$((solo_rc || still))"
