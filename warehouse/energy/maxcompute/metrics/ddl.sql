CREATE TABLE IF NOT EXISTS ads_energy_zone_dashboard_v2_1d (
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
) PARTITIONED BY (pt STRING);
