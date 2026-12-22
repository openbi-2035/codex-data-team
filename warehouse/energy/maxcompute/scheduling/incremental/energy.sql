WITH affected AS (
    SELECT biz_day FROM ctl_energy_affected_date WHERE pt = '${bizdate}'
)
INSERT OVERWRITE TABLE dws_energy_device_slot_1d PARTITION (pt='${bizdate}')
SELECT e.asset_id, e.slot_utc, e.biz_day, e.zone_code, COUNT(*) AS event_cnt,
       SUM(e.energy_wh) AS energy_wh, SUM(e.peak_energy_wh) AS peak_energy_wh
FROM dwd_energy_meter_event_di e
JOIN affected a ON e.biz_day = a.biz_day
WHERE e.pt = '${bizdate}'
GROUP BY e.asset_id, e.slot_utc, e.biz_day, e.zone_code
UNION ALL
SELECT p.asset_id, p.slot_utc, p.biz_day, p.zone_code, p.event_cnt, p.energy_wh, p.peak_energy_wh
FROM dws_energy_device_slot_1d p
LEFT JOIN affected a ON p.biz_day = a.biz_day
WHERE p.pt = '${prev_pt}' AND a.biz_day IS NULL;
