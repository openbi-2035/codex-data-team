WITH changes AS (
    SELECT biz_day, zone_code, 1 AS delta_events, energy_wh AS delta_wh, peak_energy_wh AS delta_peak
    FROM dwd_energy_meter_event_di WHERE pt='${bizdate}'
    UNION ALL
    SELECT biz_day, zone_code, -event_cnt, -energy_wh, -peak_energy_wh
    FROM ads_energy_zone_dashboard_1d WHERE pt='${bizdate}' AND zone_code <> 'ALL'
)
INSERT OVERWRITE TABLE ctl_energy_reconcile PARTITION (pt='${bizdate}')
SELECT biz_day, zone_code, SUM(delta_events), SUM(delta_wh), SUM(delta_peak)
FROM changes GROUP BY biz_day, zone_code;
