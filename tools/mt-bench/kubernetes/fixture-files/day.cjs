'use strict';
// The UTC day of a canonical created_at text and 'infinity' for anything else: the JS mirror of the core's SQL function
// devicestatus_day_of (lib/storage/devicestatus-sealing.js). The restore checks every row against the SQL function.
const CANONICAL = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]{1,3})?Z$/;

module.exports = function dayOf (createdAt) {
  if (typeof createdAt !== 'string' || !CANONICAL.test(createdAt)) return 'infinity';
  const ms = Date.parse(createdAt);
  return Number.isNaN(ms) || new Date(ms).toISOString().slice(0, 10) !== createdAt.slice(0, 10) ? 'infinity' : createdAt.slice(0, 10);
};
module.exports.CANONICAL = CANONICAL;
