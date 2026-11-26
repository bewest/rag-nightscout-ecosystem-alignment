'use strict';
// Device status in the sealed layout (decision devicestatus-tenant-day-seal): `devicestatus_rows` is partitioned by a
// non-null `day`, so the bulk COPY supplies it, then the core's own seal job runs after the load so the fixture holds
// what the product writes (hot recent days, one sealed row per older tenant-day).
const APP = process.env.BULK_FIXTURE_APP_ROOT || '/opt/app';
const CANONICAL = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]{1,3})?Z$/;
const quote = value => '"' + value.replaceAll('"', '""') + '"';

// The UTC day of a canonical created_at text and 'infinity' for anything else: the JS mirror of the core's SQL
// function devicestatus_day_of (lib/storage/devicestatus-sealing.js). The load checks every row against the SQL
// function itself (verifyDays), so a divergence stops the build.
function dayOf (createdAt) {
  if (typeof createdAt !== 'string' || !CANONICAL.test(createdAt)) return 'infinity';
  const ms = Date.parse(createdAt);
  return Number.isNaN(ms) || new Date(ms).toISOString().slice(0, 10) !== createdAt.slice(0, 10) ? 'infinity' : createdAt.slice(0, 10);
}

async function verifyDays (db, namespace, heap) {
  const { rows: [row] } = await db.query(`SELECT count(*)::int AS n FROM ${heap}
    WHERE day IS DISTINCT FROM ${quote(namespace)}.devicestatus_day_of(doc->'created_at')`);
  return row.n;
}

// Partitions for the hot window and a few days ahead, made before the COPY so the rows land in them.
async function ensurePartitions (owner, namespace) {
  return require(APP + '/scripts/seal-devicestatus').ensurePartitions(owner, { namespace });
}

// The core's seal job, as the product runs it: sealed tenant-days for every day before the hot horizon.
async function seal ({ ownerConnectionString, connectionString, namespace }) {
  return require(APP + '/scripts/seal-devicestatus').sealAll({ ownerConnectionString, connectionString, namespace });
}

// Every loaded document is readable exactly once, hot or sealed.
async function census (db, namespace, heap) {
  const hot = (await db.query(`SELECT count(*)::int AS n FROM ${heap}`)).rows[0].n;
  const sealed = (await db.query(`SELECT COALESCE(sum(count),0)::int AS n, count(*)::int AS tenantDays FROM ${quote(namespace)}.devicestatus_days`)).rows[0];
  return { hot, sealedDocuments: sealed.n, sealedTenantDays: sealed.tenantdays };
}

module.exports = { dayOf, verifyDays, ensurePartitions, seal, census, CANONICAL };
