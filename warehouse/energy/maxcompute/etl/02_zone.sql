INSERT OVERWRITE TABLE dim_device_zone_his PARTITION (snap='${snap}')
SELECT asset, start_utc, end_utc, `zone`
FROM ods_device_zone_df
WHERE snap = '${snap}';
