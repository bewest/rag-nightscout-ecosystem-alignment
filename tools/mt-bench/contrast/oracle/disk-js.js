'use strict';
// Prints a mongosh script reporting, per site database: dbStats, the three written collections'
// stats, and (with a run id) the run's rows and their BSON bytes.  node disk-js.js <dir> <runid|none>
const fs = require('node:fs'), path = require('node:path');
const [dir, runid] = process.argv.slice(2);
const sites = JSON.parse(fs.readFileSync(path.join(dir, 'sites.private.json'), 'utf8')).map(({ i, db }) => ({ i, db }));
process.stdout.write(`
const sites = ${JSON.stringify(sites)}, runid = ${JSON.stringify(runid)};
const out = [];
const run = { entries: [0, 0], devicestatus: [0, 0], treatments: [0, 0] };
for (const s of sites) {
  const d = db.getSiblingDB(s.db), st = d.stats();
  out.push(['db_bytes', s.i, st.dataSize, st.storageSize, st.indexSize, st.collections].join('\\t'));
  for (const c of ['entries', 'devicestatus', 'treatments']) {
    const cs = d.runCommand({ collStats: c });
    out.push(['coll', s.i, c, cs.count || 0, cs.size || 0, cs.storageSize || 0, cs.totalIndexSize || 0].join('\\t'));
    if (runid !== 'none') {
      const field = c === 'treatments' ? 'enteredBy' : 'device';
      const agg = d.getCollection(c).aggregate([{ $match: { [field]: { $in: [runid, runid + '-probe'] } } }, { $group: { _id: null, n: { $sum: 1 }, b: { $sum: { $bsonSize: '$$ROOT' } } } }]).toArray()[0];
      if (agg) { run[c][0] += agg.n; run[c][1] += agg.b; }
    }
  }
}
if (runid !== 'none') for (const [c, [n, b]] of Object.entries(run)) out.push(['run_rows', c, n, b].join('\\t'));
print(out.join('\\n'));
`);
