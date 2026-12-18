#!/usr/bin/env bash
# Break-it control for the oracle: re-mark one stored entry of the last run in one site's database so it
# no longer carries the run marker, expect ORACLE RED, restore it, expect ORACLE GREEN.
#   control.sh <mongo-container> <deploy-dir> <run-dir>
set -uo pipefail
mongo=$1 dir=$2 out=$3
here=$(cd "$(dirname "$0")" && pwd)
runid=$(cat "$out/runid")
db0=$(node -e 'console.log(require(process.argv[1])[0].db)' "$dir/sites.private.json")
m() { docker exec -i "$mongo" mongosh --quiet "$db0" --eval "$1"; }
before=$("$here/oracle.sh" "$mongo" "$dir" "$out" | tail -1); echo "baseline: $before"
echo "altered: $(m "const r = db.entries.findOneAndUpdate({ device: '$runid' }, { \$set: { device: '$runid-tampered' } }); print(r ? r._id : 'none')")"
broken=$("$here/oracle.sh" "$mongo" "$dir" "$out" | tail -1); echo "broken:   $broken"
m "db.entries.updateMany({ device: '$runid-tampered' }, { \$set: { device: '$runid' } }).modifiedCount" >/dev/null
restored=$("$here/oracle.sh" "$mongo" "$dir" "$out" | tail -1); echo "restored: $restored"
case "$before|$broken|$restored" in *GREEN*'|'*RED*'|'*GREEN*) echo "CONTROL PASS"; exit 0;; *) echo "CONTROL FAIL"; exit 1;; esac
