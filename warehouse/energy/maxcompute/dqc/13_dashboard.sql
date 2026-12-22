SELECT biz_day, zone_code, 'invalid_metrics' AS issue_code
FROM ads_energy_zone_dashboard_1d
WHERE pt='${bizdate}' AND (
    slot_cnt <> paired_slot_cnt + missing_slot_cnt + zero_slot_cnt
    OR device_cnt > slot_cnt OR slot_cnt > event_cnt
    OR peak_energy_wh > energy_wh OR matched_energy_wh > energy_wh
    OR pair_rate IS NULL OR pair_rate NOT BETWEEN 0 AND 1
    OR peak_share NOT BETWEEN 0 AND 1
    OR (energy_wh = 0 AND peak_share IS NOT NULL)
    OR (energy_wh > 0 AND peak_share IS NULL)
    OR (run_seconds = 0 AND wh_per_hour IS NOT NULL)
    OR (run_seconds > 0 AND wh_per_hour IS NULL)
)
UNION ALL
SELECT biz_day, zone_code, 'duplicate_scope' AS issue_code
FROM ads_energy_zone_dashboard_1d
WHERE pt='${bizdate}'
GROUP BY biz_day, zone_code
HAVING COUNT(*) > 1;
