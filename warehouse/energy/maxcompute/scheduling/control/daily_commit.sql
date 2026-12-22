INSERT OVERWRITE TABLE ctl_energy_batch PARTITION (pt='${bizdate}')
SELECT batch_id, '${run_mode}', '${prev_pt}', '${window_start}', '${window_end}',
       assets_rows, zones_v2_rows, events_rows, runtime_rows, 'READY'
FROM ctl_energy_input WHERE pt='${bizdate}';
