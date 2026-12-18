#!/usr/bin/env bash
# Independent stored-count oracle: counts this run's documents per site and collection directly in
# each site's MongoDB database (mongosh inside the mongod container: no API, no application code),
# then compares with what the clients were told was accepted (the baseline's compare.js).
#   oracle.sh <mongo-container> <deploy-dir> <run-dir>
set -euo pipefail
mongo=$1 dir=$2 out=$3
here=$(cd "$(dirname "$0")" && pwd)
runid=$(cat "$out/runid")
sites=$(node -e 'console.log(JSON.stringify(require(process.argv[1]).map(({id,db})=>({id,db}))))' "$dir/sites.private.json")
docker exec -i "$mongo" mongosh --quiet --eval "
const sites = $sites, runid = '$runid'; const out = [];
for (const s of sites) { const d = db.getSiblingDB(s.db);
  const e = d.entries.countDocuments({ device: runid }), ds = d.devicestatus.countDocuments({ device: runid }),
        t = d.treatments.countDocuments({ enteredBy: runid }), p = d.entries.countDocuments({ device: runid + '-probe' });
  if (e) out.push([s.id, 'entries', e].join('\t')); if (ds) out.push([s.id, 'devicestatus', ds].join('\t'));
  if (t) out.push([s.id, 'treatments', t].join('\t')); if (p) out.push([s.id, 'probe', p].join('\t')); }
print(out.join('\n'));" > "$out/oracle-stored.tsv"
node "$here/../../compose-baseline/oracle/compare.js" "$out"
