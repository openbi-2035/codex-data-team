INSERT OVERWRITE TABLE ctl_energy_batch PARTITION (pt='${bizdate}')
SELECT '${batch_id}', '${run_mode}', '${prev_pt}', '${window_start}', '${window_end}',
       CAST(${assets_rows} AS BIGINT), CAST(${zones_v2_rows} AS BIGINT),
       CAST(${events_rows} AS BIGINT), CAST(${runtime_rows} AS BIGINT), 'READY';
