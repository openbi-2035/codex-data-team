WITH observed AS (
    SELECT 'assets' AS source_name, COUNT(*) AS row_cnt FROM ods_device_asset_df WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'zones_v2', COUNT(*) FROM ods_device_zone_df WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'events', COUNT(*) FROM ods_energy_meter_event_di WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'runtime', COUNT(*) FROM ods_device_runtime_di WHERE pt='${bizdate}'
), manifest AS (
    SELECT 'assets' AS source_name, assets_rows AS expected_cnt FROM ctl_energy_input WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'zones_v2', zones_v2_rows FROM ctl_energy_input WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'events', events_rows FROM ctl_energy_input WHERE pt='${bizdate}'
    UNION ALL
    SELECT 'runtime', runtime_rows FROM ctl_energy_input WHERE pt='${bizdate}'
)
SELECT o.source_name, o.row_cnt, m.expected_cnt
FROM observed o LEFT JOIN manifest m ON o.source_name=m.source_name
WHERE m.expected_cnt IS NULL OR m.expected_cnt<>o.row_cnt;
