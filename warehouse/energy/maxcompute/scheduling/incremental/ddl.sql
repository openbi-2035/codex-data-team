CREATE TABLE IF NOT EXISTS ctl_energy_event_change (
    fact_type STRING,
    change_side STRING,
    gateway_id STRING,
    event_id STRING,
    revision BIGINT,
    asset_id STRING,
    slot_utc STRING,
    segment_id STRING,
    biz_day STRING,
    zone_code STRING,
    energy_wh BIGINT,
    peak_energy_wh BIGINT,
    run_seconds BIGINT
) PARTITIONED BY (pt STRING);

CREATE TABLE IF NOT EXISTS ctl_energy_affected_date (
    biz_day STRING
) PARTITIONED BY (pt STRING);
