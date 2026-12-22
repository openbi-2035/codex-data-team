INSERT OVERWRITE TABLE dwd_device_runtime_segment_di PARTITION (pt='${bizdate}')
SELECT DISTINCT a.asset_id, r.ts_utc, r.`segment`,
       CASE WHEN SUBSTR(r.ts_utc,12,2) >= '16'
            THEN TO_CHAR(DATEADD(TO_DATE(SUBSTR(r.ts_utc,1,10),'yyyy-mm-dd'),1,'dd'),'yyyy-mm-dd')
            ELSE SUBSTR(r.ts_utc,1,10) END AS biz_day,
       CAST(r.`seconds` AS BIGINT) AS run_seconds
FROM ods_device_runtime_di r
JOIN dim_device_asset_df a
  ON r.gateway = a.gateway_id AND r.meter = a.meter_id
WHERE r.pt = '${bizdate}' AND a.pt = '${bizdate}';
