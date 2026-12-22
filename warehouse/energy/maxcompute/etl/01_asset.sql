INSERT OVERWRITE TABLE dim_device_asset_df PARTITION (pt='${bizdate}')
SELECT gateway, meter, asset
FROM ods_device_asset_df
WHERE pt = '${bizdate}';
