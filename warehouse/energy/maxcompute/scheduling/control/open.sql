SELECT 'TARGET_ALREADY_READY' AS reason
FROM ctl_energy_batch
WHERE pt='${bizdate}'
UNION ALL
SELECT 'INVALID_INPUT' AS reason
FROM (SELECT '${bizdate}' AS target_pt) p
WHERE NOT (target_pt RLIKE '^[0-9]{8}$')
   OR NOT ('${batch_id}' RLIKE '^[A-Za-z0-9_-]+$')
   OR '${run_mode}' <> '__MODE__'
   OR ${assets_rows} <= 0 OR ${zones_v2_rows} <= 0 OR ${events_rows} < 0 OR ${runtime_rows} < 0;
