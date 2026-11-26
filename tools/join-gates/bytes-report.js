'use strict';
// Pure part of the bytes gate: from what was loaded, what the tables answer and the relation sizes,
// build the per-table report (bytes per row, per tenant-day), the device-status hot/sealed split and
// the delta against a named baseline report. Bytes are a signal: nothing here compares a size with a
// budget. Only a measurement error fails: a count that differs from what was loaded, or a table that
// is missing.
const COLLECTIONS = ['entries', 'treatments', 'devicestatus', 'profile'];
const r1 = x => +x.toFixed(1);

// relations: { rel: { heap, toast, indexes } } of one namespace.
function sizes (relations) {
  const sum = (pick) => Object.entries(relations).filter(([rel]) => pick(rel)).reduce((a, [, v]) => ({
    heap: a.heap + v.heap, toast: a.toast + v.toast, indexes: a.indexes + v.indexes }), { heap: 0, toast: 0, indexes: 0 });
  return sum;
}
const total = s => s.heap + s.toast + s.indexes;

// input: { loaded: {coll: n}, tenantDays: {coll: n|null}, byNs: {coll: {relations}},
//          counts: {coll: n | null | {hot: n|null, sealed: n|null}} }
// A device-status count is {hot, sealed}: sealed is null when the candidate has no devicestatus_days table.
function summarize ({ loaded, tenantDays, byNs, counts }) {
  const tables = {}, failures = [];
  for (const coll of COLLECTIONS) {
    const relations = (byNs[coll] && byNs[coll].relations) || {};
    const all = sizes(relations)(() => true);
    const rows = loaded[coll], td = tenantDays[coll] || null;
    const c = counts[coll];
    let split = null, measured;
    if (coll === 'devicestatus') {
      const hot = c ? c.hot : null, sealed = c ? (c.sealed === undefined ? null : c.sealed) : null;
      if (hot === null || hot === undefined) { failures.push('MISSING_TABLE devicestatus_rows'); measured = null; } else measured = hot + (sealed || 0);
      const hotS = sizes(relations)(rel => /^devicestatus(_rows|$)/.test(rel)), sealedS = sizes(relations)(rel => rel === 'devicestatus_days');
      split = {
        hot: { rows: hot, bytes: total(hotS), bytesPerRow: hot ? r1(total(hotS) / hot) : null, heapBytes: hotS.heap, indexBytes: hotS.indexes },
        sealed: { table: sealed !== null, docs: sealed, bytes: total(sealedS), bytesPerDoc: sealed ? r1(total(sealedS) / sealed) : null,
          heapBytes: sealedS.heap, toastBytes: sealedS.toast, indexBytes: sealedS.indexes },
        combinedBytesPerDoc: measured ? r1(total(all) / measured) : null };
    } else {
      if (c === null || c === undefined) failures.push('MISSING_TABLE ' + coll); measured = c === undefined ? null : c;
    }
    if (measured !== null && measured !== rows) failures.push('COUNT_MISMATCH ' + coll + ' loaded ' + rows + ' table ' + measured);
    tables[coll] = { rows, tenantDays: td, heapBytes: all.heap, toastBytes: all.toast, indexBytes: all.indexes, totalBytes: total(all),
      bytesPerRow: r1(total(all) / rows), heapPerRow: r1(all.heap / rows), toastPerRow: r1(all.toast / rows), indexPerRow: r1(all.indexes / rows),
      mbPerTenantDay: td ? +(total(all) / td / 1e6).toFixed(4) : null, ...(split ? { split } : {}), relations };
  }
  return { tables, failures };
}

// baseline: a report written by this gate (or its earlier form) at the named commit.
function delta (tables, baseline, commit, file) {
  const out = { commit, file, tables: {} };
  for (const coll of COLLECTIONS) {
    const b = baseline && baseline.tables && baseline.tables[coll], t = tables[coll];
    if (!b) { out.tables[coll] = null; continue; }
    const d = (now, was) => (typeof now === 'number' && typeof was === 'number') ? { was, now, delta: r1(now - was) } : null;
    out.tables[coll] = { bytesPerRow: d(t.bytesPerRow, b.bytesPerRow), indexPerRow: d(t.indexPerRow, b.indexPerRow),
      mbPerTenantDay: (typeof t.mbPerTenantDay === 'number' && typeof b.mbPerTenantDay === 'number')
        ? { was: b.mbPerTenantDay, now: t.mbPerTenantDay, delta: +(t.mbPerTenantDay - b.mbPerTenantDay).toFixed(4) } : null };
  }
  return out;
}

module.exports = { summarize, delta, COLLECTIONS };
