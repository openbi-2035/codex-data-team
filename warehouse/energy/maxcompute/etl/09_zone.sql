WITH scoped AS (
    SELECT biz_day, zone_code, asset_id, event_cnt, energy_wh, peak_energy_wh,
           is_paired, is_missing, is_zero, matched_energy_wh, run_seconds
    FROM dws_energy_device_efficiency_1d WHERE pt='${bizdate}'
    UNION ALL
    SELECT biz_day, 'ALL' AS zone_code, asset_id, event_cnt, energy_wh, peak_energy_wh,
           is_paired, is_missing, is_zero, matched_energy_wh, run_seconds
    FROM dws_energy_device_efficiency_1d WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'ALL' AS biz_day, 'ALL' AS zone_code, asset_id, event_cnt, energy_wh, peak_energy_wh,
           is_paired, is_missing, is_zero, matched_energy_wh, run_seconds
    FROM dws_energy_device_efficiency_1d WHERE pt='${bizdate}'
)
INSERT OVERWRITE TABLE dws_energy_zone_1d PARTITION (pt='${bizdate}')
SELECT biz_day, zone_code, SUM(event_cnt) AS event_cnt,
       COUNT(DISTINCT asset_id) AS device_cnt,
       SUM(energy_wh) AS energy_wh, SUM(peak_energy_wh) AS peak_energy_wh,
       COUNT(*) AS slot_cnt, SUM(is_paired) AS paired_slot_cnt,
       SUM(is_missing) AS missing_slot_cnt, SUM(is_zero) AS zero_slot_cnt,
       SUM(matched_energy_wh) AS matched_energy_wh,
       SUM(COALESCE(run_seconds, 0)) AS run_seconds
FROM scoped
GROUP BY biz_day, zone_code;
