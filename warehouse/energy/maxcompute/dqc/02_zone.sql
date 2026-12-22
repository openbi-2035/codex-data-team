WITH history_rows AS (
    SELECT asset, start_utc, end_utc, `zone` AS zone_code,
           LAG(end_utc,1) OVER (PARTITION BY asset ORDER BY start_utc, end_utc, `zone`) AS previous_end
    FROM ods_device_zone_df WHERE pt = '${bizdate}'
)
SELECT 'INVALID_ZONE_HISTORY' AS issue, h.asset AS bad_key
FROM history_rows h
LEFT JOIN (SELECT asset_id FROM dim_device_asset_df WHERE pt = '${bizdate}') a
  ON h.asset = a.asset_id
WHERE a.asset_id IS NULL OR h.start_utc >= h.end_utc OR h.previous_end > h.start_utc
   OR COALESCE(TRIM(h.zone_code),'') IN ('','ALL');
