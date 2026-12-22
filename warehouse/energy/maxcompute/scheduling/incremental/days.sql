WITH candidate_days AS (
    SELECT biz_day
    FROM ctl_energy_event_change
    WHERE pt = '${bizdate}'
    UNION ALL
    SELECT biz_day
    FROM dwd_energy_meter_event_di
    WHERE pt IN ('${prev_pt}', '${bizdate}')
      AND '${run_mode}' = 'backfill'
      AND biz_day BETWEEN '${window_start}' AND '${window_end}'
    UNION ALL
    SELECT biz_day
    FROM dwd_device_runtime_segment_di
    WHERE pt IN ('${prev_pt}', '${bizdate}')
      AND '${run_mode}' = 'backfill'
      AND biz_day BETWEEN '${window_start}' AND '${window_end}'
)
INSERT OVERWRITE TABLE ctl_energy_affected_date PARTITION (pt='${bizdate}')
SELECT DISTINCT biz_day FROM candidate_days;
