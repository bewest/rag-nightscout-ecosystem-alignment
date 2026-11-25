SELECT tenant_id, 'entries' AS domain, doc->>'device' AS marker, doc->>'date' AS key, doc->'srvModified' AS stamp
    FROM "@entries@".entries WHERE doc->>'device' IN ('@run@', '@run@-probe')
  UNION ALL
  SELECT tenant_id, 'devicestatus', doc->>'device', doc->>'created_at', doc->'srvModified'
    FROM "@devicestatus@".devicestatus WHERE doc->>'device' = '@run@'
  UNION ALL
  SELECT tenant_id, 'treatments', doc->>'enteredBy', doc->>'date', doc->'srvModified'
    FROM "@treatments@".treatments WHERE doc->>'enteredBy' = '@run@'
