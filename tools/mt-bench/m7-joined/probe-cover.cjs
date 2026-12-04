'use strict';
// Probe tenants cover every realtime slice by construction (C5(1) scores the delivered stage per slice and reads a
// slice with no probe mark as UNMEASURED, kubernetes/probe_latency.py; maintainer 2026-12-04). Derived from the roster,
// its planned viewers and the harness's viewer-owners.json (K and each tenant's owner): there is no fixed count.
//   probeTenants unset: the whole roster, as before.
//   probeTenants n:     one followed tenant per slice (the first in roster order), then the first other followed tenants
//                       up to n; the rotation is max(n, slices).
// Refuses (M7_PROBE_SLICE_UNCOVERED:<slices>) only when a slice owns no followed served tenant: no probe mark there
// could reach a follower socket, so that slice could only score UNMEASURED.
function select({ tenants, viewers, owners, probeTenants }) {
  const followed = tenants.map((_, i) => i).filter(i => viewers[i] > 0);
  const first = new Map();
  for (const i of followed) {
    const owner = owners.byTenant[tenants[i].id];
    if (!Number.isInteger(owner) || owner < 0 || owner >= owners.members) throw Error('M7_VIEWER_OWNER_BINDING');
    if (!first.has(owner)) first.set(owner, i);
  }
  const missing = Array.from({ length: owners.members }, (_, o) => o).filter(o => !first.has(o));
  if (missing.length) throw Error('M7_PROBE_SLICE_UNCOVERED:' + missing.join(','));
  if (probeTenants === undefined || probeTenants === null) return tenants.map((_, i) => i);
  const n = Number(probeTenants);
  if (!(Number.isSafeInteger(n) && n >= 1)) throw Error('M7_PROBE_TENANTS');
  const cover = new Set(first.values());
  const rest = followed.filter(i => !cover.has(i)).slice(0, Math.max(0, n - cover.size));
  return [...cover, ...rest].sort((a, b) => a - b);
}

module.exports = { select };
