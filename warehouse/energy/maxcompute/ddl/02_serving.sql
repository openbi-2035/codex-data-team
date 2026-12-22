CREATE TABLE IF NOT EXISTS dws_energy_device_slot_1d (
    asset_id STRING,
    slot_utc STRING,
    biz_day STRING,
    zone_code STRING,
    event_cnt BIGINT,
    energy_wh BIGINT,
    peak_energy_wh BIGINT
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dws_runtime_device_slot_1d (
    asset_id STRING,
    slot_utc STRING,
    biz_day STRING,
    run_seconds BIGINT
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dws_energy_device_efficiency_1d (
    asset_id STRING,
    slot_utc STRING,
    biz_day STRING,
    zone_code STRING,
    event_cnt BIGINT,
    energy_wh BIGINT,
    peak_energy_wh BIGINT,
    run_seconds BIGINT,
    is_paired BIGINT,
    is_missing BIGINT,
    is_zero BIGINT,
    matched_energy_wh BIGINT
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS dws_energy_zone_1d (
    biz_day STRING,
    zone_code STRING,
    event_cnt BIGINT,
    device_cnt BIGINT,
    energy_wh BIGINT,
    peak_energy_wh BIGINT,
    slot_cnt BIGINT,
    paired_slot_cnt BIGINT,
    missing_slot_cnt BIGINT,
    zero_slot_cnt BIGINT,
    matched_energy_wh BIGINT,
    run_seconds BIGINT
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS ads_energy_zone_dashboard_1d (
    biz_day STRING,
    zone_code STRING,
    event_cnt BIGINT,
    device_cnt BIGINT,
    energy_wh BIGINT,
    peak_energy_wh BIGINT,
    peak_share DECIMAL(30,6),
    slot_cnt BIGINT,
    paired_slot_cnt BIGINT,
    missing_slot_cnt BIGINT,
    zero_slot_cnt BIGINT,
    matched_energy_wh BIGINT,
    run_seconds BIGINT,
    wh_per_hour DECIMAL(30,6),
    pair_rate DECIMAL(30,6)
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS ads_energy_device_dashboard_1d (
    biz_day STRING,
    asset_id STRING,
    energy_wh BIGINT,
    slot_cnt BIGINT,
    paired_slot_cnt BIGINT,
    matched_energy_wh BIGINT,
    run_seconds BIGINT,
    wh_per_hour DECIMAL(30,6)
) PARTITIONED BY (snap STRING);

CREATE TABLE IF NOT EXISTS ads_energy_quality_1d (
    biz_day STRING,
    asset_id STRING,
    slot_utc STRING,
    issue_code STRING,
    energy_wh BIGINT,
    run_seconds BIGINT
) PARTITIONED BY (snap STRING);
