SELECT old.gateway_id, old.event_id, old.revision
FROM dwd_energy_meter_event_version_di old
LEFT JOIN dwd_energy_meter_event_version_di cur
  ON cur.gateway_id=old.gateway_id AND cur.event_id=old.event_id
 AND cur.revision=old.revision AND cur.pt='${bizdate}'
WHERE old.pt='${prev_pt}' AND (
    cur.revision IS NULL OR cur.op_type<>old.op_type
    OR cur.slot_utc<>old.slot_utc OR cur.energy_wh<>old.energy_wh
    OR cur.asset_id<>old.asset_id
)
UNION ALL
SELECT prior_raw.gateway, prior_raw.event_id, CAST(prior_raw.rev AS BIGINT) AS revision
FROM ods_energy_meter_event_di prior_raw
LEFT JOIN ods_energy_meter_event_di current_raw
  ON prior_raw.gateway=current_raw.gateway AND prior_raw.event_id=current_raw.event_id
 AND CAST(prior_raw.rev AS BIGINT)=CAST(current_raw.rev AS BIGINT)
 AND prior_raw.meter=current_raw.meter AND prior_raw.op=current_raw.op
 AND prior_raw.ts_utc=current_raw.ts_utc
 AND CAST(prior_raw.wh AS BIGINT)=CAST(current_raw.wh AS BIGINT)
 AND current_raw.pt='${bizdate}'
WHERE prior_raw.pt='${prev_pt}' AND current_raw.event_id IS NULL;
