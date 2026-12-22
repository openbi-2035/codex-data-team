INSERT OVERWRITE TABLE dim_device_asset_df PARTITION (snap='${snap}')
SELECT gateway, meter, asset
FROM ods_device_asset_df
WHERE snap = '${snap}';
