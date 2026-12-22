INSERT OVERWRITE TABLE dws_runtime_device_slot_1d PARTITION (pt='${bizdate}')
SELECT asset_id, slot_utc, biz_day, SUM(run_seconds) AS run_seconds
FROM dwd_device_runtime_segment_di
WHERE pt='${bizdate}'
GROUP BY asset_id, slot_utc, biz_day;
