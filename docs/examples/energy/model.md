# V3.0 逻辑与物理模型

[案例入口](README.md) · [字段血缘](dictionary.md) · [上游 DDL](../../../warehouse/energy/maxcompute/ddl/01_source.sql) · [汇总与应用 DDL](../../../warehouse/energy/maxcompute/ddl/02_serving.sql)

## 业务过程与维度总线矩阵

| 域与过程 | 事实或维度 | 设备角色 | 时间角色 | 区域角色 | 消费者 |
| --- | --- | --- | --- | --- | --- |
| 设备管理 · 身份映射 | 主数据快照 | 网关与表号映射资产 | 本次输入快照内固定 | 无 | 两条事实链路 |
| 设备管理 · 区位变更 | SCD 2 | 统一资产 | UTC 生效区间 | 历史所属区 | 用电事件 |
| 能源 · 电量投递 | 事务事实及修订记录 | 上报设备 | 事件时段起点 | 当时归属 | 能源分析 |
| 运行 · 片段投递 | 事务事实 | 运行设备 | 时段起点与片段 | 通过配对电量取区位 | 能效分析、异常核对 |
| 能效分析 · 日报 | 汇总 | 去重设备 | 北京业务日 | 日区、日全区及全期 | 设施调度员 |

每 15 分钟只使用固定 UTC+8 和峰段规则。日期与时段在明细层派生，不单独物化日历和时段表。没有设备注册事件、在册日状态或未上报设备清单，设备数仅统计产生有效用电事件的资产。引入换表或网关复用后须为身份映射增加历史有效期。

## 加工依赖

```mermaid
flowchart TB
    A[assets] --> B[01 设备映射]
    Z[zones_v2] --> C[02 区位历史]
    B --> C
    E[events] --> D[03 事件版本]
    B --> D
    D --> F[04 有效事件]
    C --> F
    B --> G[05 运行片段]
    R[runtime] --> G
    F --> H[06 时段电量]
    G --> I[07 时段秒数]
    H --> J[08 时段能效]
    I --> J
    J --> K[09 三种汇总范围]
    K --> L[10 区域日报]
    J --> M[11 设备日报]
    J --> N[12 异常明细]
    I --> N
    H --> N
```

## 表粒度和键

所有表按 `pt='${bizdate}'` 静态分区，下表的键限定在单一快照内。逻辑键由检查和加工维护。ODS 保留每次投递，重复行合法。源表列的原顺序见[字典](dictionary.md)。

| 表 | 一行含义与唯一条件 | V2 行数 |
| --- | --- | ---: |
| ods_device_asset_df | 一条来源设备映射 | 2 |
| ods_device_zone_df | 一条来源区位区间 | 3 |
| ods_energy_meter_event_di | 一次事件投递，含更新与删除 | 13 |
| ods_device_runtime_di | 一次片段投递 | 10 |
| dim_device_asset_df | gateway_id + meter_id 唯一，asset_id 也唯一 | 2 |
| dim_device_zone_his | asset_id + start_utc，区间互斥 | 3 |
| dwd_energy_meter_event_version_di | gateway_id + event_id + revision，保留删除 | 11 |
| dwd_energy_meter_event_di | gateway_id + event_id，最高版本为 U | 7 |
| dwd_device_runtime_segment_di | asset_id + slot_utc + segment_id | 9 |
| dws_energy_device_slot_1d | asset_id + slot_utc，唯一历史区位 | 7 |
| dws_runtime_device_slot_1d | asset_id + slot_utc，去重片段秒数之和 | 7 |
| dws_energy_device_efficiency_1d | asset_id + slot_utc，以用电时段为主 | 7 |
| dws_energy_zone_1d | biz_day + zone_code，含 ALL 范围 | 7 |
| ads_energy_zone_dashboard_1d | biz_day + zone_code，与上表同粒度 | 7 |
| ads_energy_device_dashboard_1d | biz_day + asset_id，跨区合并 | 4 |
| ads_energy_quality_1d | asset_id + slot_utc，一种互斥异常 | 4 |

## 关联与变更

1. G1/M1 和 G2/M1 分别映射 A01、A02。两条链路都要求来源键恰好映射一个统一资产。G1/a 与 G2/a 属于两个事件。
2. 同网关事件号下，同版相同内容去重。同版载荷冲突阻断。完整后像按整数 revision 递减取首行，随后处理删除。G2/f 的版本 2 为删除，重放版本 1 不会恢复该事件。
3. 按资产和 start_utc ≤ slot_utc < end_utc 关联历史，恰好命中一次。A01 在 2026-04-01 09:00Z 归 South，G1/b 最新版 350 Wh 随之归入 South。
4. 片段无具体起止偏移，契约假定不同片段不重叠。A01 在 08:45Z 的 s2 重复投递，去重后 300+300=600 秒。若直接把 100 Wh 与两个片段关联，电量会放大为 200 Wh。两侧先按资产时段聚合，之后为 1 对 0 或 1。
5. G1/d 从 04-01 15:45Z 的 500 Wh 改为 16:00Z 的 600 Wh，北京日期从 04-01 转至 04-02。重建整个输入快照，同时消除旧日贡献、写入新日结果。后续若改为局部增量，应取变更前后日期和区位并集，并更新日全区与全期结果。

本版以完整输入重建为基准，沿用提案中的 di、df 和 1d 表名，di 表示来源包含变更明细，1d 表示业务日分析，所有实际写入都覆盖指定 pt。源文件没有可靠的入库日期或连续位点，batch 只标明两批先后。不得只传批次 2 或按业务日提前过滤版本表。
