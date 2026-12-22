SELECT asset_id, slot_utc, 'energy_duplicate' AS issue_code
FROM dws_energy_device_slot_1d
WHERE pt='${bizdate}'
GROUP BY asset_id, slot_utc
HAVING COUNT(*) > 1
UNION ALL
SELECT asset_id, slot_utc, 'runtime_invalid' AS issue_code
FROM dws_runtime_device_slot_1d
WHERE pt='${bizdate}'
GROUP BY asset_id, slot_utc
HAVING COUNT(*) > 1 OR MIN(run_seconds) < 0 OR MAX(run_seconds) > 900;
