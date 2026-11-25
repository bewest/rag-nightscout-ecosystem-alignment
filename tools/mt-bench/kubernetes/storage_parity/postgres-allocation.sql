-- Run in the disposable application database after matching quiescence/checkpoint.
-- Each physical fork is counted once. Views and partitioned metadata own no files.
WITH relations AS (
  SELECT c.oid, c.relname, c.relkind, c.relpersistence, n.nspname,
         COALESCE(toast_owner.oid, indexed.oid, c.oid) AS owner_oid,
         COALESCE(toast_owner.relname, indexed.relname, c.relname) AS owner_name,
         COALESCE(tn.nspname, ixn.nspname, n.nspname) AS owner_schema,
         CASE
           WHEN toast_owner.oid IS NOT NULL AND c.relkind = 'i' THEN 'toast-index'
           WHEN toast_owner.oid IS NOT NULL THEN 'toast'
           WHEN c.relkind = 'i' THEN 'index'
           WHEN c.relkind = 'S' THEN 'sequence'
           ELSE 'data'
         END AS component,
         CASE WHEN c.relkind = 'i' THEN pg_get_indexdef(c.oid) END AS index_definition,
         pg_relation_filepath(c.oid) AS path
  FROM pg_class AS c
  JOIN pg_namespace AS n ON n.oid = c.relnamespace
  LEFT JOIN pg_index AS i ON i.indexrelid = c.oid
  LEFT JOIN pg_class AS indexed ON indexed.oid = i.indrelid
  LEFT JOIN pg_namespace AS ixn ON ixn.oid = indexed.relnamespace
  LEFT JOIN pg_class AS toast_owner ON toast_owner.reltoastrelid = COALESCE(indexed.oid, c.oid)
  LEFT JOIN pg_namespace AS tn ON tn.oid = toast_owner.relnamespace
  WHERE c.relkind IN ('r', 'm', 'S', 't', 'i') AND c.relpersistence <> 't'
    AND NOT c.relisshared
), sized AS (
  SELECT *, pg_relation_size(oid, 'main') AS main_bytes,
         pg_relation_size(oid, 'fsm') AS fsm_bytes,
         pg_relation_size(oid, 'vm') AS vm_bytes,
         pg_relation_size(oid, 'init') AS init_bytes
  FROM relations
), totals AS (
  SELECT *, main_bytes + fsm_bytes + vm_bytes + init_bytes AS bytes FROM sized
), owner_totals AS (
  SELECT owner_oid, owner_schema, owner_name, sum(bytes) AS inventoried,
         pg_total_relation_size(owner_oid) AS measured
  FROM totals GROUP BY owner_oid, owner_schema, owner_name
), discrepancies AS (
  SELECT owner_schema, owner_name, inventoried, measured
  FROM owner_totals WHERE inventoried <> measured
), database_size AS MATERIALIZED (
  SELECT pg_database_size(current_database()) AS bytes
)
SELECT jsonb_build_object(
  'engine', 'postgres',
  'serverVersion', current_setting('server_version'),
  'blocks', current_setting('block_size')::integer,
  'relations', (SELECT jsonb_agg(to_jsonb(r) ORDER BY owner_schema, owner_name, component, relname) FROM totals AS r),
  'relationBytes', (SELECT sum(bytes) FROM totals),
  'databaseBytes', (SELECT bytes FROM database_size),
  'unattributedDatabaseBytes', (SELECT bytes FROM database_size) - (SELECT sum(bytes) FROM totals),
  'ownerReconciliationDiffs', (SELECT COALESCE(jsonb_agg(to_jsonb(d)), '[]') FROM discrepancies AS d),
  'walDirectoryBytes', (SELECT COALESCE(sum(size), 0) FROM pg_ls_waldir()),
  'walEndLsn', pg_current_wal_lsn(),
  'temporaryFilesWrittenBytes', (SELECT temp_bytes FROM pg_stat_database WHERE datname = current_database())
);
