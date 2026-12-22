WITH accepted AS (
    SELECT COUNT(*) AS ready_count, MAX(events_rows) AS events_rows
    FROM ctl_energy_batch
    WHERE pt='${prev_pt}' AND status_code='READY'
), raw_keys AS (
    SELECT gateway, event_id, CAST(rev AS BIGINT) AS revision, COUNT(*) AS deliveries
    FROM ods_energy_meter_event_di
    WHERE pt='${prev_pt}'
    GROUP BY gateway, event_id, CAST(rev AS BIGINT)
), inventory AS (
    SELECT 'DELIVERY' AS check_name, COALESCE(SUM(deliveries),0) AS contribution FROM raw_keys
    UNION ALL
    SELECT 'DELIVERY', -events_rows FROM accepted
    UNION ALL
    SELECT 'VERSION', COUNT(*) FROM raw_keys
    UNION ALL
    SELECT 'VERSION', -COUNT(*) FROM dwd_energy_meter_event_version_di WHERE pt='${prev_pt}'
)
SELECT 'INVALID_BASELINE' AS reason
FROM accepted
WHERE ready_count <> 1 OR '${prev_pt}' >= '${bizdate}'
   OR NOT ('${prev_pt}' RLIKE '^[0-9]{8}$')
   OR ('${run_mode}'='backfill' AND (
        '${window_start}' > '${window_end}'
        OR NOT ('${window_start}' RLIKE '^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
        OR NOT ('${window_end}' RLIKE '^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
   ))
UNION ALL
SELECT check_name AS reason
FROM inventory
GROUP BY check_name HAVING SUM(contribution)<>0;
