INSERT OVERWRITE TABLE dwd_energy_meter_event_di PARTITION (pt='${bizdate}')
SELECT e.gateway_id, e.event_id, e.revision, e.asset_id, z.zone_code, e.slot_utc,
       CASE WHEN SUBSTR(e.slot_utc,12,2) >= '16'
            THEN TO_CHAR(DATEADD(TO_DATE(SUBSTR(e.slot_utc,1,10),'yyyy-mm-dd'),1,'dd'),'yyyy-mm-dd')
            ELSE SUBSTR(e.slot_utc,1,10) END AS biz_day,
       e.energy_wh,
       CASE WHEN SUBSTR(e.slot_utc,12,2) BETWEEN '09' AND '11'
            THEN e.energy_wh ELSE 0 END AS peak_energy_wh
FROM (
    SELECT gateway_id, event_id, revision, asset_id, op_type, slot_utc, energy_wh,
           ROW_NUMBER() OVER (PARTITION BY gateway_id, event_id ORDER BY revision DESC) AS rn
    FROM dwd_energy_meter_event_version_di
    WHERE pt = '${bizdate}'
) e
JOIN dim_device_zone_his z ON e.asset_id = z.asset_id
WHERE z.pt = '${bizdate}' AND e.rn = 1 AND e.op_type = 'U'
  AND e.slot_utc >= z.start_utc AND e.slot_utc < z.end_utc;
