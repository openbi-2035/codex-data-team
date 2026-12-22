INSERT OVERWRITE TABLE ctl_energy_event_change PARTITION (pt='${bizdate}')
SELECT 'ENERGY' AS fact_type,
       CASE WHEN MIN(pt) = '${prev_pt}' THEN 'OLD' ELSE 'NEW' END AS change_side,
       gateway_id, event_id, revision, asset_id, slot_utc, CAST(NULL AS STRING) AS segment_id,
       biz_day, zone_code, energy_wh, peak_energy_wh, CAST(NULL AS BIGINT) AS run_seconds
FROM dwd_energy_meter_event_di
WHERE pt IN ('${prev_pt}', '${bizdate}')
GROUP BY gateway_id, event_id, revision, asset_id, slot_utc, biz_day, zone_code, energy_wh, peak_energy_wh
HAVING MIN(pt) = MAX(pt)
UNION ALL
SELECT 'RUNTIME' AS fact_type,
       CASE WHEN MIN(pt) = '${prev_pt}' THEN 'OLD' ELSE 'NEW' END AS change_side,
       CAST(NULL AS STRING) AS gateway_id, CAST(NULL AS STRING) AS event_id,
       CAST(NULL AS BIGINT) AS revision, asset_id, slot_utc, segment_id, biz_day,
       CAST(NULL AS STRING) AS zone_code, CAST(NULL AS BIGINT) AS energy_wh,
       CAST(NULL AS BIGINT) AS peak_energy_wh, run_seconds
FROM dwd_device_runtime_segment_di
WHERE pt IN ('${prev_pt}', '${bizdate}')
GROUP BY asset_id, slot_utc, segment_id, biz_day, run_seconds
HAVING MIN(pt) = MAX(pt);
