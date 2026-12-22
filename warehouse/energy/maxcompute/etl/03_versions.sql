INSERT OVERWRITE TABLE dwd_energy_meter_event_version_di PARTITION (snap='${snap}')
SELECT DISTINCT e.gateway, e.event_id, CAST(e.rev AS BIGINT), e.op, a.asset_id,
       e.ts_utc, CAST(e.wh AS BIGINT)
FROM ods_energy_meter_event_di e
JOIN dim_device_asset_df a
  ON e.gateway = a.gateway_id AND e.meter = a.meter_id
WHERE e.snap = '${snap}' AND a.snap = '${snap}';
