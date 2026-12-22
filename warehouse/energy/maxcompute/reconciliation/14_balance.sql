WITH changes AS (
    SELECT biz_day, zone_code, energy_wh AS delta_wh, peak_energy_wh AS delta_peak, 1 AS delta_events
    FROM dwd_energy_meter_event_di WHERE pt='${bizdate}'
    UNION ALL
    SELECT biz_day, zone_code, -energy_wh AS delta_wh, -peak_energy_wh AS delta_peak, -event_cnt AS delta_events
    FROM ads_energy_zone_dashboard_1d WHERE pt='${bizdate}' AND zone_code <> 'ALL'
)
SELECT biz_day, zone_code, SUM(delta_wh) AS wh_diff,
       SUM(delta_peak) AS peak_diff, SUM(delta_events) AS event_diff
FROM changes
GROUP BY biz_day, zone_code
HAVING SUM(delta_wh) <> 0 OR SUM(delta_peak) <> 0 OR SUM(delta_events) <> 0;
