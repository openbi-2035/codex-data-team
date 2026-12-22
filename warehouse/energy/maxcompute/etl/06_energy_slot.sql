INSERT OVERWRITE TABLE dws_energy_device_slot_1d PARTITION (pt='${bizdate}')
SELECT asset_id, slot_utc, biz_day, zone_code,
       COUNT(*) AS event_cnt, SUM(energy_wh) AS energy_wh,
       SUM(peak_energy_wh) AS peak_energy_wh
FROM dwd_energy_meter_event_di
WHERE pt='${bizdate}'
GROUP BY asset_id, slot_utc, biz_day, zone_code;
