WITH slots AS (
    SELECT biz_day, zone_code,
           CASE WHEN SUBSTR(slot_utc,12,2) >= '08' AND SUBSTR(slot_utc,12,2) < '13'
                THEN energy_wh ELSE 0 END AS peak_energy_wh
    FROM dws_energy_device_efficiency_1d
    WHERE pt='${bizdate}'
), scoped AS (
    SELECT biz_day, zone_code, peak_energy_wh FROM slots
    UNION ALL
    SELECT biz_day, 'ALL' AS zone_code, peak_energy_wh FROM slots
    UNION ALL
    SELECT 'ALL' AS biz_day, 'ALL' AS zone_code, peak_energy_wh FROM slots
), peaks AS (
    SELECT biz_day, zone_code, SUM(peak_energy_wh) AS peak_energy_wh
    FROM scoped
    GROUP BY biz_day, zone_code
)
INSERT OVERWRITE TABLE ads_energy_zone_dashboard_v2_1d PARTITION (pt='${bizdate}')
SELECT a.biz_day, a.zone_code, a.event_cnt, a.device_cnt, a.energy_wh, p.peak_energy_wh,
       CASE WHEN a.energy_wh > 0 THEN
           CAST(ROUND(CAST(p.peak_energy_wh AS DECIMAL(30,10)) / a.energy_wh, 6) AS DECIMAL(30,6))
       END AS peak_share,
       a.slot_cnt, a.paired_slot_cnt, a.missing_slot_cnt, a.zero_slot_cnt,
       a.matched_energy_wh, a.run_seconds, a.wh_per_hour, a.pair_rate
FROM ads_energy_zone_dashboard_1d a
JOIN peaks p ON a.biz_day=p.biz_day AND a.zone_code=p.zone_code
WHERE a.pt='${bizdate}';
