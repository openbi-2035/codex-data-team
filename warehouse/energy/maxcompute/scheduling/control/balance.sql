SELECT biz_day, zone_code
FROM ctl_energy_reconcile
WHERE pt='${bizdate}' AND (event_diff<>0 OR wh_diff<>0 OR peak_diff<>0);
