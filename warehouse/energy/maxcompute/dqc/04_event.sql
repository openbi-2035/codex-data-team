WITH latest AS (
    SELECT gateway_id, event_id, asset_id, slot_utc, op_type,
           ROW_NUMBER() OVER (PARTITION BY gateway_id, event_id ORDER BY revision DESC) AS rn
    FROM dwd_energy_meter_event_version_di WHERE pt = '${bizdate}'
)
SELECT 'ZONE_MATCH' AS issue, e.event_id AS bad_key
FROM latest e
LEFT JOIN (
    SELECT asset_id, start_utc, end_utc FROM dim_device_zone_his WHERE pt = '${bizdate}'
) z ON e.asset_id = z.asset_id
WHERE e.rn = 1 AND e.op_type = 'U'
GROUP BY e.gateway_id, e.event_id
HAVING SUM(CASE WHEN e.slot_utc >= z.start_utc AND e.slot_utc < z.end_utc THEN 1 ELSE 0 END) <> 1;
