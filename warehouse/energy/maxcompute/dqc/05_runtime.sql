WITH raw_segments AS (
    SELECT gateway, meter, ts_utc, `segment` AS segment_id, `seconds` AS duration_text
    FROM ods_device_runtime_di WHERE pt = '${bizdate}'
),
fragments AS (
    SELECT DISTINCT gateway, meter, ts_utc, segment_id, CAST(duration_text AS BIGINT) AS run_seconds
    FROM raw_segments
)
SELECT 'INVALID_SEGMENT' AS issue, r.segment_id AS bad_key
FROM raw_segments r
LEFT JOIN (SELECT gateway_id, meter_id FROM dim_device_asset_df WHERE pt = '${bizdate}') a
  ON r.gateway = a.gateway_id AND r.meter = a.meter_id
WHERE a.gateway_id IS NULL OR COALESCE(TRIM(r.segment_id),'') = ''
   OR NOT (COALESCE(r.duration_text,'') RLIKE '^[0-9]+$')
   OR COALESCE(CAST(r.duration_text AS BIGINT),-1) NOT BETWEEN 0 AND 900
UNION ALL
SELECT 'SEGMENT_CONFLICT', segment_id
FROM fragments
GROUP BY gateway, meter, ts_utc, segment_id HAVING COUNT(1) > 1
UNION ALL
SELECT 'DURATION_OVERFLOW', ts_utc
FROM fragments
GROUP BY gateway, meter, ts_utc HAVING SUM(run_seconds) > 900;
