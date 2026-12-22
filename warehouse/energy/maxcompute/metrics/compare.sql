WITH scoped AS (
    SELECT biz_day, zone_code, asset_id, slot_utc, event_cnt, energy_wh, run_seconds
    FROM dws_energy_device_efficiency_1d WHERE pt='${bizdate}'
    UNION ALL
    SELECT biz_day, 'ALL' AS zone_code, asset_id, slot_utc, event_cnt, energy_wh, run_seconds
    FROM dws_energy_device_efficiency_1d WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'ALL' AS biz_day, 'ALL' AS zone_code, asset_id, slot_utc, event_cnt, energy_wh, run_seconds
    FROM dws_energy_device_efficiency_1d WHERE pt='${bizdate}'
), totals AS (
    SELECT biz_day, zone_code, SUM(event_cnt) AS event_cnt, COUNT(DISTINCT asset_id) AS device_cnt,
           SUM(energy_wh) AS energy_wh,
           SUM(CASE WHEN SUBSTR(slot_utc,12,2) BETWEEN '09' AND '11' THEN energy_wh ELSE 0 END) AS old_peak,
           SUM(CASE WHEN SUBSTR(slot_utc,12,2) IN ('08','12') THEN energy_wh ELSE 0 END) AS extra_peak,
           COUNT(*) AS slot_cnt,
           SUM(CASE WHEN run_seconds > 0 THEN 1 ELSE 0 END) AS paired_slot_cnt,
           SUM(CASE WHEN run_seconds IS NULL THEN 1 ELSE 0 END) AS missing_slot_cnt,
           SUM(CASE WHEN run_seconds = 0 THEN 1 ELSE 0 END) AS zero_slot_cnt,
           SUM(CASE WHEN run_seconds > 0 THEN energy_wh ELSE 0 END) AS matched_energy_wh,
           SUM(COALESCE(run_seconds,0)) AS run_seconds
    FROM scoped
    GROUP BY biz_day, zone_code
), versions AS (
    SELECT 1 AS service_version, biz_day, zone_code, event_cnt, device_cnt, energy_wh,
           old_peak AS peak_energy_wh, slot_cnt, paired_slot_cnt, missing_slot_cnt,
           zero_slot_cnt, matched_energy_wh, run_seconds
    FROM totals
    UNION ALL
    SELECT 2 AS service_version, biz_day, zone_code, event_cnt, device_cnt, energy_wh,
           old_peak + extra_peak AS peak_energy_wh, slot_cnt, paired_slot_cnt, missing_slot_cnt,
           zero_slot_cnt, matched_energy_wh, run_seconds
    FROM totals
), compared AS (
    SELECT 1 AS is_expected, service_version, biz_day, zone_code, event_cnt, device_cnt, energy_wh,
           peak_energy_wh,
           CASE WHEN energy_wh > 0 THEN
               CAST(ROUND(CAST(peak_energy_wh AS DECIMAL(30,10)) / energy_wh, 6) AS DECIMAL(30,6))
           END AS peak_share,
           slot_cnt, paired_slot_cnt, missing_slot_cnt, zero_slot_cnt, matched_energy_wh, run_seconds,
           CASE WHEN run_seconds > 0 THEN
               CAST(ROUND(CAST(matched_energy_wh AS DECIMAL(30,10)) * 3600 / run_seconds, 6) AS DECIMAL(30,6))
           END AS wh_per_hour,
           CAST(ROUND(CAST(paired_slot_cnt AS DECIMAL(30,10)) / slot_cnt, 6) AS DECIMAL(30,6)) AS pair_rate
    FROM versions
    UNION ALL
    SELECT 0 AS is_expected, 1 AS service_version, biz_day, zone_code, event_cnt, device_cnt,
           energy_wh, peak_energy_wh, peak_share, slot_cnt, paired_slot_cnt, missing_slot_cnt,
           zero_slot_cnt, matched_energy_wh, run_seconds, wh_per_hour, pair_rate
    FROM ads_energy_zone_dashboard_1d WHERE pt='${bizdate}'
    UNION ALL
    SELECT 0 AS is_expected, 2 AS service_version, biz_day, zone_code, event_cnt, device_cnt,
           energy_wh, peak_energy_wh, peak_share, slot_cnt, paired_slot_cnt, missing_slot_cnt,
           zero_slot_cnt, matched_energy_wh, run_seconds, wh_per_hour, pair_rate
    FROM ads_energy_zone_dashboard_v2_1d WHERE pt='${bizdate}'
)
SELECT service_version, biz_day, zone_code, SUM(is_expected) AS expected_rows,
       COUNT(*) - SUM(is_expected) AS actual_rows, event_cnt, device_cnt, energy_wh, peak_energy_wh,
       peak_share, slot_cnt, paired_slot_cnt, missing_slot_cnt, zero_slot_cnt, matched_energy_wh,
       run_seconds, wh_per_hour, pair_rate
FROM compared
GROUP BY service_version, biz_day, zone_code, event_cnt, device_cnt, energy_wh, peak_energy_wh,
         peak_share, slot_cnt, paired_slot_cnt, missing_slot_cnt, zero_slot_cnt, matched_energy_wh,
         run_seconds, wh_per_hour, pair_rate
HAVING COUNT(*) <> 2 OR SUM(is_expected) <> 1;
