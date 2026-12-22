CREATE TABLE IF NOT EXISTS ctl_energy_reconcile (
    biz_day STRING,
    zone_code STRING,
    event_diff BIGINT,
    wh_diff BIGINT,
    peak_diff BIGINT
) PARTITIONED BY (pt STRING);

CREATE TABLE IF NOT EXISTS ctl_energy_batch (
    batch_id STRING,
    run_mode STRING,
    prev_pt STRING,
    window_start STRING,
    window_end STRING,
    assets_rows BIGINT,
    zones_v2_rows BIGINT,
    events_rows BIGINT,
    runtime_rows BIGINT,
    status_code STRING
) PARTITIONED BY (pt STRING);

CREATE TABLE IF NOT EXISTS ctl_energy_input (
    batch_id STRING,
    assets_rows BIGINT,
    zones_v2_rows BIGINT,
    events_rows BIGINT,
    runtime_rows BIGINT
) PARTITIONED BY (pt STRING);
