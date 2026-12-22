SELECT 'TARGET_ALREADY_READY' AS reason
FROM ctl_energy_batch WHERE pt='${bizdate}'
UNION ALL
SELECT 'INVALID_MANIFEST' AS reason
FROM (
    SELECT COUNT(*) AS rows_seen,
           SUM(CASE WHEN batch_id RLIKE '^[A-Za-z0-9_-]+$' AND assets_rows>0 AND zones_v2_rows>0
                     AND events_rows>=0 AND runtime_rows>=0 THEN 1 ELSE 0 END) AS valid_rows
    FROM ctl_energy_input WHERE pt='${bizdate}'
) m
WHERE rows_seen<>1 OR valid_rows<>1 OR '${run_mode}'<>'incremental';
