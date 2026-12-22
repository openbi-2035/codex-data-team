INSERT OVERWRITE TABLE dws_energy_device_efficiency_1d PARTITION (pt='${bizdate}')
SELECT e.asset_id, e.slot_utc, e.biz_day, e.zone_code,
       e.event_cnt, e.energy_wh, e.peak_energy_wh, r.run_seconds,
       CASE WHEN r.run_seconds > 0 THEN 1 ELSE 0 END AS is_paired,
       CASE WHEN r.run_seconds IS NULL THEN 1 ELSE 0 END AS is_missing,
       CASE WHEN r.run_seconds = 0 THEN 1 ELSE 0 END AS is_zero,
       CASE WHEN r.run_seconds > 0 THEN e.energy_wh ELSE 0 END AS matched_energy_wh
FROM dws_energy_device_slot_1d e
LEFT JOIN dws_runtime_device_slot_1d r
  ON e.asset_id=r.asset_id AND e.slot_utc=r.slot_utc AND r.pt='${bizdate}'
WHERE e.pt='${bizdate}';
