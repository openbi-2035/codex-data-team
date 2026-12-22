INSERT OVERWRITE TABLE ads_energy_quality_1d PARTITION (pt='${bizdate}')
SELECT biz_day, asset_id, slot_utc,
       CASE WHEN is_missing=1 THEN 'MISSING' ELSE 'ZERO' END AS issue_code,
       energy_wh, run_seconds
FROM dws_energy_device_efficiency_1d
WHERE pt='${bizdate}' AND is_paired=0
UNION ALL
SELECT r.biz_day, r.asset_id, r.slot_utc, 'RUNTIME_ONLY' AS issue_code,
       CAST(NULL AS BIGINT) AS energy_wh, r.run_seconds
FROM dws_runtime_device_slot_1d r
LEFT JOIN dws_energy_device_slot_1d e
  ON r.asset_id=e.asset_id AND r.slot_utc=e.slot_utc AND e.pt='${bizdate}'
WHERE r.pt='${bizdate}' AND e.asset_id IS NULL;
