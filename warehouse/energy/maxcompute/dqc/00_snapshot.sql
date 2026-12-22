WITH observed AS (
    SELECT 'assets' AS source_name, COUNT(*) AS row_cnt, ${assets_rows} AS expected_cnt
    FROM ods_device_asset_df WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'zones_v2', COUNT(*), ${zones_v2_rows}
    FROM ods_device_zone_df WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'events', COUNT(*), ${events_rows}
    FROM ods_energy_meter_event_di WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'runtime', COUNT(*), ${runtime_rows}
    FROM ods_device_runtime_di WHERE pt='${bizdate}'
)
SELECT source_name, row_cnt, expected_cnt
FROM observed
WHERE row_cnt <> expected_cnt OR expected_cnt < 0;
