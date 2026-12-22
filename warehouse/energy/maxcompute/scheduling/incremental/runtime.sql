WITH affected AS (
    SELECT biz_day FROM ctl_energy_affected_date WHERE pt = '${bizdate}'
)
INSERT OVERWRITE TABLE dws_runtime_device_slot_1d PARTITION (pt='${bizdate}')
SELECT r.asset_id, r.slot_utc, r.biz_day, SUM(r.run_seconds) AS run_seconds
FROM dwd_device_runtime_segment_di r
JOIN affected a ON r.biz_day = a.biz_day
WHERE r.pt = '${bizdate}'
GROUP BY r.asset_id, r.slot_utc, r.biz_day
UNION ALL
SELECT p.asset_id, p.slot_utc, p.biz_day, p.run_seconds
FROM dws_runtime_device_slot_1d p
LEFT JOIN affected a ON p.biz_day = a.biz_day
WHERE p.pt = '${prev_pt}' AND a.biz_day IS NULL;
