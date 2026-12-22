CREATE TABLE IF NOT EXISTS ods_device_asset_df (
    gateway STRING,
    meter STRING,
    asset STRING
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS ods_device_zone_df (
    asset STRING,
    start_utc STRING,
    end_utc STRING,
    `zone` STRING
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS ods_energy_meter_event_di (
    `batch` STRING,
    gateway STRING,
    event_id STRING,
    rev STRING,
    op STRING,
    meter STRING,
    ts_utc STRING,
    wh STRING
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS ods_device_runtime_di (
    gateway STRING,
    meter STRING,
    ts_utc STRING,
    `segment` STRING,
    `seconds` STRING
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dim_device_asset_df (
    gateway_id STRING,
    meter_id STRING,
    asset_id STRING
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dim_device_zone_his (
    asset_id STRING,
    start_utc STRING,
    end_utc STRING,
    zone_code STRING
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dwd_energy_meter_event_version_di (
    gateway_id STRING,
    event_id STRING,
    revision BIGINT,
    op_type STRING,
    asset_id STRING,
    slot_utc STRING,
    energy_wh BIGINT
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dwd_energy_meter_event_di (
    gateway_id STRING,
    event_id STRING,
    revision BIGINT,
    asset_id STRING,
    zone_code STRING,
    slot_utc STRING,
    biz_day STRING,
    energy_wh BIGINT,
    peak_energy_wh BIGINT
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dwd_device_runtime_segment_di (
    asset_id STRING,
    slot_utc STRING,
    segment_id STRING,
    biz_day STRING,
    run_seconds BIGINT
) PARTITIONED BY (snap STRING);
