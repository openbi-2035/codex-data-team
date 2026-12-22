INSERT OVERWRITE TABLE ads_energy_zone_dashboard_1d PARTITION (pt='${bizdate}')
SELECT biz_day, zone_code, event_cnt, device_cnt, energy_wh, peak_energy_wh,
       CASE WHEN energy_wh > 0 THEN
           CAST(ROUND(CAST(peak_energy_wh AS DECIMAL(30,10)) / energy_wh, 6) AS DECIMAL(30,6))
       END AS peak_share,
       slot_cnt, paired_slot_cnt, missing_slot_cnt, zero_slot_cnt, matched_energy_wh, run_seconds,
       CASE WHEN run_seconds > 0 THEN
           CAST(ROUND(CAST(matched_energy_wh AS DECIMAL(30,10)) * 3600 / run_seconds, 6) AS DECIMAL(30,6))
       END AS wh_per_hour,
       CASE WHEN slot_cnt > 0 THEN
           CAST(ROUND(CAST(paired_slot_cnt AS DECIMAL(30,10)) / slot_cnt, 6) AS DECIMAL(30,6))
       END AS pair_rate
FROM dws_energy_zone_1d
WHERE pt='${bizdate}';
