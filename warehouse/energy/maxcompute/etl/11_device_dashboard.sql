WITH daily AS (
    SELECT biz_day, asset_id, SUM(energy_wh) AS energy_wh, COUNT(*) AS slot_cnt,
           SUM(is_paired) AS paired_slot_cnt, SUM(matched_energy_wh) AS matched_energy_wh,
           SUM(COALESCE(run_seconds, 0)) AS run_seconds
    FROM dws_energy_device_efficiency_1d
    WHERE pt='${bizdate}'
    GROUP BY biz_day, asset_id
)
INSERT OVERWRITE TABLE ads_energy_device_dashboard_1d PARTITION (pt='${bizdate}')
SELECT biz_day, asset_id, energy_wh, slot_cnt, paired_slot_cnt, matched_energy_wh, run_seconds,
       CASE WHEN run_seconds > 0 THEN
           CAST(ROUND(CAST(matched_energy_wh AS DECIMAL(30,10)) * 3600 / run_seconds, 6) AS DECIMAL(30,6))
       END AS wh_per_hour
FROM daily;
