WITH instants AS (
    SELECT start_utc AS ts_utc, 0 AS is_slot FROM ods_device_zone_df WHERE pt = '${bizdate}'
    UNION ALL
    SELECT end_utc, 0 FROM ods_device_zone_df WHERE pt = '${bizdate}'
    UNION ALL
    SELECT ts_utc, 1 FROM ods_energy_meter_event_di WHERE pt = '${bizdate}'
    UNION ALL
    SELECT ts_utc, 1 FROM ods_device_runtime_di WHERE pt = '${bizdate}'
)
SELECT 'INVALID_UTC' AS issue, ts_utc AS bad_key
FROM instants
WHERE ts_utc IS NULL OR LENGTH(ts_utc) <> 20
   OR NOT (ts_utc RLIKE '^[0-9]{4}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z$')
   OR SUBSTR(ts_utc,1,4) = '0000'
   OR (SUBSTR(ts_utc,6,2) IN ('04','06','09','11') AND SUBSTR(ts_utc,9,2) = '31')
   OR (SUBSTR(ts_utc,6,2) = '02' AND (
       SUBSTR(ts_utc,9,2) > '29' OR
       (SUBSTR(ts_utc,9,2) = '29' AND (
          CAST(SUBSTR(ts_utc,1,4) AS BIGINT) % 4 <> 0
          OR (CAST(SUBSTR(ts_utc,1,4) AS BIGINT) % 100 = 0
              AND CAST(SUBSTR(ts_utc,1,4) AS BIGINT) % 400 <> 0)
       ))
   ))
   OR (is_slot = 1 AND SUBSTR(ts_utc,15,5) NOT IN ('00:00','15:00','30:00','45:00'))
UNION ALL
SELECT 'INVALID_ASSET', asset
FROM ods_device_asset_df
WHERE pt = '${bizdate}'
  AND (COALESCE(TRIM(gateway),'') = '' OR COALESCE(TRIM(meter),'') = '' OR COALESCE(TRIM(asset),'') = '')
UNION ALL
SELECT 'DUPLICATE_SOURCE', gateway
FROM ods_device_asset_df WHERE pt = '${bizdate}'
GROUP BY gateway, meter HAVING COUNT(1) > 1
UNION ALL
SELECT 'DUPLICATE_ASSET', asset
FROM ods_device_asset_df WHERE pt = '${bizdate}'
GROUP BY asset HAVING COUNT(1) > 1;
