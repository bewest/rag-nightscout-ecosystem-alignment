'use strict';
// Run in the ops (demo) container with load-env: export tenant A, then restore it through the roster
// with the deploy tree's own restore driver, holding inside the restore (A suspended, data committed,
// not yet reactivated) until /run/ns-artifacts/release exists. Writes /run/ns-artifacts/held when held.
//   node -r ./deploy/multitenant/load-env.js /opt/bench/hold-restore.js <tenant>
const fs = require('node:fs');
const r = require('/opt/app/deploy/multitenant/restore.js');
const artifacts = require('/opt/app/lib/tenant-lifecycle/filesystem-artifact');
const [tenant] = process.argv.slice(2);
const dir = '/run/ns-artifacts', held = dir + '/held', release = dir + '/release';
(async () => {
  for (const f of [held, release]) try { fs.unlinkSync(f); } catch {}
  const config = r.loadConfig();
  const artifact = await r.capture(config, tenant);
  await artifacts.saveTenantArtifact(artifact, { directory: dir });
  const loaded = await artifacts.loadTenantArtifact({ directory: dir, digest: artifact.digest });
  const t0 = Date.now();
  const result = await r.restore(config, loaded, process.env, { onCommitted: async () => {
    fs.writeFileSync(held, String(Date.now()));
    while (!fs.existsSync(release)) await new Promise(resolve => setTimeout(resolve, 200));
  } });
  console.log(JSON.stringify({ operation: 'restore', tenant, digest: artifact.digest, state: result.state, ms: Date.now() - t0 }));
})().catch(error => { console.log(JSON.stringify({ error: error.code || 'FAILED', message: String(error.message).slice(0, 200) })); process.exitCode = 1; });
