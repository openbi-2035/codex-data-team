SELECT biz_day AS `day`, zone_code AS `zone`, event_cnt AS events, device_cnt AS meters,
       energy_wh AS wh, peak_energy_wh AS peak_wh, peak_share, slot_cnt AS slots,
       paired_slot_cnt AS paired, missing_slot_cnt AS missing, zero_slot_cnt AS `zero`,
       matched_energy_wh AS matched_wh, run_seconds, wh_per_hour, pair_rate
FROM ads_energy_zone_dashboard_1d
WHERE pt='${bizdate}';
