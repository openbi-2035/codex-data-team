WITH totals AS (
    SELECT asset_id, slot_utc, biz_day, zone_code, 'ENERGY' AS kind, 1 AS delta_cnt,
           energy_wh AS delta_value, peak_energy_wh AS delta_peak, 1 AS source_side
    FROM dwd_energy_meter_event_di WHERE pt='${bizdate}'
    UNION ALL
    SELECT asset_id, slot_utc, biz_day, zone_code, 'ENERGY', -event_cnt, -energy_wh, -peak_energy_wh, 0
    FROM dws_energy_device_slot_1d WHERE pt='${bizdate}'
    UNION ALL
    SELECT asset_id, slot_utc, biz_day, 'ALL', 'RUNTIME', 0, run_seconds, 0, 1
    FROM dwd_device_runtime_segment_di WHERE pt='${bizdate}'
    UNION ALL
    SELECT asset_id, slot_utc, biz_day, 'ALL', 'RUNTIME', 0, -run_seconds, 0, 0
    FROM dws_runtime_device_slot_1d WHERE pt='${bizdate}'
)
SELECT asset_id, slot_utc, kind
FROM totals
GROUP BY asset_id, slot_utc, biz_day, zone_code, kind
HAVING SUM(delta_cnt) <> 0 OR SUM(delta_value) <> 0 OR SUM(delta_peak) <> 0
    OR MIN(source_side) = MAX(source_side);
