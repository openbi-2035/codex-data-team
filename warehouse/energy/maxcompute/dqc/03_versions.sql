WITH raw_events AS (
    SELECT `batch` AS batch_id, gateway, meter, event_id, op, ts_utc, rev, wh
    FROM ods_energy_meter_event_di WHERE pt = '${bizdate}'
)
SELECT 'INVALID_EVENT' AS issue, e.event_id AS bad_key
FROM raw_events e
LEFT JOIN (SELECT gateway_id, meter_id FROM dim_device_asset_df WHERE pt = '${bizdate}') a
  ON e.gateway = a.gateway_id AND e.meter = a.meter_id
WHERE a.gateway_id IS NULL OR COALESCE(TRIM(e.event_id),'') = ''
   OR COALESCE(e.batch_id,'') NOT IN ('1','2') OR COALESCE(e.op,'') NOT IN ('U','D')
   OR NOT (COALESCE(e.rev,'') RLIKE '^[0-9]+$') OR NOT (COALESCE(e.wh,'') RLIKE '^[0-9]+$')
   OR COALESCE(CAST(e.rev AS BIGINT),0) < 1 OR COALESCE(CAST(e.wh AS BIGINT),-1) < 0
   OR LENGTH(e.rev) > 19 OR (LENGTH(e.rev) = 19 AND e.rev > '9223372036854775807')
   OR LENGTH(e.wh) > 19 OR (LENGTH(e.wh) = 19 AND e.wh > '9223372036854775807')
UNION ALL
SELECT 'VERSION_CONFLICT', event_id
FROM (
    SELECT DISTINCT gateway, event_id, CAST(rev AS BIGINT) AS revision, op, meter, ts_utc, CAST(wh AS BIGINT) AS energy_wh
    FROM raw_events
) payloads
GROUP BY gateway, event_id, revision HAVING COUNT(1) > 1;
