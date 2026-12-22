INSERT OVERWRITE TABLE dws_runtime_device_slot_1d PARTITION (snap='${snap}')
SELECT asset_id, slot_utc, biz_day, SUM(run_seconds) AS run_seconds
FROM dwd_device_runtime_segment_di
WHERE snap='${snap}'
GROUP BY asset_id, slot_utc, biz_day;
