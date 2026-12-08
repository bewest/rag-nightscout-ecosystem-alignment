  -- The one schema: entries and treatments are lean rows whose device and enteredBy are per-tenant label keys; device
  -- status rows hold the document. The key is the document's own time (entries date, device status created_at,
  -- treatments created_at as ms), the stamp its srvModified.
  SELECT k.tenant_id, 'entries' AS domain, l.value AS marker, (e.date::numeric)::text AS key, to_jsonb(e.srv_modified) AS stamp
    FROM nightscout.entries_rows e JOIN nightscout.storage_tenant_keys k ON k.tenant_key = e.tenant
    JOIN nightscout.storage_labels l ON l.label_key = e.device AND l.tenant_id = k.tenant_id AND l.kind = 'device'
   WHERE l.value IN ('@run@', '@run@-probe')
  UNION ALL
  SELECT k.tenant_id, 'devicestatus', e.device, e.created_at, to_jsonb(e."srvModified")
    FROM nightscout.devicestatus_rows e JOIN nightscout.storage_tenant_keys k ON k.tenant_key = e.tenant
   WHERE e.device = '@run@'
  UNION ALL
  SELECT k.tenant_id, 'treatments', l.value, e.created_ms::text, to_jsonb(e.srv_modified)
    FROM nightscout.treatments_rows e JOIN nightscout.storage_tenant_keys k ON k.tenant_key = e.tenant
    JOIN nightscout.storage_labels l ON l.label_key = e.entered_by AND l.tenant_id = k.tenant_id AND l.kind = 'enteredBy'
   WHERE l.value = '@run@'
