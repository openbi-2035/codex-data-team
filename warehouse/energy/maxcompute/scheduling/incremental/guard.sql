SELECT DISTINCT biz_day AS uncovered_day
FROM ctl_energy_event_change
WHERE pt = '${bizdate}'
  AND '${run_mode}' = 'backfill'
  AND biz_day NOT BETWEEN '${window_start}' AND '${window_end}';
