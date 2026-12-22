# 设备能耗数仓建模与 DataWorks ETL 开发方案

[案例首页](README.md) · [交付成果、本地集成测试与独立验收](delivery-and-acceptance.md)

本文记录从 V2 合成案例推导出的完整设计方案，覆盖业务需求、模型、SQL 示例、调度、增量和实施顺序。第八章使用业务日分区 `ds` 演示日增量设计。V3.1 实际工程按完整输入快照 `snap` 重建，日期和时段直接派生。运行现有案例时使用[工程说明](../../../warehouse/energy/maxcompute/README.md)和[实际字段字典](dictionary.md)。

## 一、从业务需求开始设计数仓

### 1.1 业务背景

企业在多个园区部署用电设备，设备通过网关上报电量和运行时长。设施调度员需要通过 BI 看板回答七个问题。

1. 每天各区域的用电量是多少？
2. 每个区域有多少台设备产生用电记录？
3. 高峰时段用电量占比是多少？
4. 每台设备实际运行了多长时间？
5. 每运行一小时消耗多少电量？
6. 设备迁移区域后，历史电量如何归属？
7. 网关补传、更正、删除数据后，如何更新历史报表？

日报以产生有效用电记录的设备时段为统计范围。仅有时长的记录单列，便于排查采集缺口。

### 1.2 业务域划分

| 业务域 | 业务过程 | 核心实体 | 分析内容 |
| --- | --- | --- | --- |
| 设备管理域 | 设备注册、设备映射 | 设备、网关 | 设备身份识别 |
| 设备管理域 | 设备区域变更 | 设备、区域 | 历史区位归属 |
| 能源管理域 | 电量上报 | 用电事件 | 用电量、峰段用电量 |
| 运行管理域 | 运行时长上报 | 运行片段 | 运行时长、运行状态 |
| 能效分析主题 | 电量与运行时长分析 | 设备时段 | 单位运行时间用电量 |

能效分析同时消费能源管理域和运行管理域的数据，复用设备管理域维护的资产身份和历史区位。

### 1.3 维度总线矩阵

● 表示该过程使用相应维度。设备注册与设备日状态为扩展场景，V2 只提供设备映射和实际投递数据。

| 业务过程 | 日期 | 时间段 | 网关 | 设备 | 区域 | 模型类型 |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| 设备注册 | ● | | ● | ● | | 主数据 |
| 设备区域变更 | ● | ● | | ● | ● | 历史维度 |
| 电量上报 | ● | ● | ● | ● | ● | 事务事实 |
| 运行时长上报 | ● | ● | ● | ● | ● | 事务事实 |
| 设备日状态 | ● | | | ● | ● | 周期快照 |
| 区域能耗分析 | ● | | | | ● | 汇总模型 |

运行片段与用电事件分别建立事实表。配对时段的区域按用电事件发生时的历史归属确定。

## 二、DataWorks 数仓整体技术架构

DataWorks 负责数据集成、开发、调度和治理，MaxCompute 承担离线存储与计算。BI 可直接消费应用层，交互查询和服务接口可按负载选择 Hologres。

```mermaid
flowchart TB
    subgraph SRC[业务数据源]
        A1[设备主数据]
        A2[设备区域历史]
        A3[用电事件]
        A4[运行时长]
    end
    subgraph DW[DataWorks]
        B[数据集成]
        C[数据开发]
        D[任务调度]
        E[数据质量]
        F[运维中心]
    end
    subgraph MC[MaxCompute]
        subgraph ODS[ODS 贴源层]
            O1[设备映射原始表]
            O2[区位历史原始表]
            O3[用电事件原始表]
            O4[运行片段原始表]
        end
        subgraph DIM[DIM 维度层]
            M1[统一设备维度]
            M2[设备区位历史维度]
            M3[日期与时段维度]
        end
        subgraph DWD[DWD 明细层]
            W1[用电事件版本明细]
            W2[有效用电事件明细]
            W3[运行片段明细]
        end
        subgraph DWS[DWS 公共汇总层]
            S1[设备15分钟用电汇总]
            S2[设备15分钟运行汇总]
            S3[设备15分钟能效汇总]
            S4[区域每日能效汇总]
        end
        subgraph ADS[ADS 应用层]
            P1[区域能耗日报]
            P2[设备能效分析]
            P3[数据异常监控]
        end
    end
    subgraph APP[数据消费]
        H[Hologres 可选]
        BI[BI 报表]
        API[数据服务]
    end
    SRC --> B --> ODS
    ODS --> DIM
    ODS --> DWD
    DIM --> DWD
    DWD --> DWS
    DIM --> DWS
    DWS --> ADS
    ADS --> H
    H --> BI
    H --> API
    ADS --> BI
    C -.-> MC
    D -.-> MC
    E -.-> MC
    F -.-> MC
```

离线加工可以使用 ODPS SQL 节点周期执行 MaxCompute SQL，并与其他类型节点联合调度。参见[阿里云开发 ODPS SQL 任务](https://help.aliyun.com/zh/dataworks/user-guide/create-an-odps-sql-node/)。

## 三、具体物理数据模型设计

### 3.1 表命名规范

采用 `层级_业务域_业务对象_业务描述_更新方式`。典型表名包括 `ods_energy_meter_event_di`、`dim_device_asset_df`、`dim_device_zone_his`、`dwd_energy_meter_event_di`、`dws_energy_device_slot_1d`、`ads_energy_zone_dashboard_1d`。

| 后缀 | 设计含义 |
| --- | --- |
| di | 日增量 |
| df | 日全量快照 |
| his | 历史有效期记录 |
| 1d | 单日统计窗口 |
| 7d | 近七日统计窗口 |
| 30d | 近三十日统计窗口 |

更新方式、事实粒度和统计窗口分别记录。一张 1d 表可以保留一天内的 15 分钟时段。V3.1 沿用了提案表名，实际更新方式见[物理模型](model.md)。

### 3.2 数仓模型清单

#### ODS 贴源层

| 表名 | 名称 | 数据粒度 | 来源 |
| --- | --- | --- | --- |
| ods_device_asset_df | 设备映射原始表 | 每个网关设备一行 | [assets.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/assets.csv) |
| ods_device_zone_df | 设备区位历史原始表 | 每个设备有效区间一行 | [zones_v2.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/zones_v2.csv) |
| ods_energy_meter_event_di | 用电事件原始表 | 每次事件投递一行 | [events.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/events.csv) |
| ods_device_runtime_di | 运行时长原始表 | 每次运行片段投递一行 | [runtime.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/runtime.csv) |

#### DIM 维度层

| 表名 | 名称 | 逻辑唯一键 | 历史策略 |
| --- | --- | --- | --- |
| dim_device_asset_df | 统一设备维度 | gateway_id, meter_id | 每日全量快照 |
| dim_device_zone_his | 设备区位历史维度 | asset_id, start_time_utc | SCD Type 2 |
| dim_public_date | 公共日期维度 | date_id | 日历维护，候选扩展 |
| dim_public_time_slot | 公共时段维度 | slot_id | 时间段规则，候选扩展 |

#### DWD 明细层

| 表名 | 名称 | 数据粒度 | 逻辑唯一键 |
| --- | --- | --- | --- |
| dwd_energy_meter_event_version_di | 用电事件版本明细 | 一个事件版本 | 网关＋事件＋版本 |
| dwd_energy_meter_event_di | 有效用电事件明细 | 一个有效事件 | 网关＋事件 |
| dwd_device_runtime_segment_di | 运行片段明细 | 一个设备时段片段 | 设备＋时段＋片段 |

#### DWS 公共汇总层

| 表名 | 名称 | 数据粒度 |
| --- | --- | --- |
| dws_energy_device_slot_1d | 设备时段用电汇总 | 日期＋设备＋15 分钟时段 |
| dws_runtime_device_slot_1d | 设备时段运行汇总 | 日期＋设备＋15 分钟时段 |
| dws_energy_device_efficiency_1d | 设备时段能效汇总 | 日期＋设备＋15 分钟时段 |
| dws_energy_zone_1d | 区域每日能耗汇总 | 日期＋区域 |

#### ADS 应用层

| 表名 | 名称 | 消费场景 |
| --- | --- | --- |
| ads_energy_zone_dashboard_1d | 区域能耗日报 | 区域运营看板 |
| ads_energy_device_dashboard_1d | 设备能效日报 | 设备管理看板 |
| ads_energy_quality_1d | 能耗异常日报 | 数据质量监控 |

首轮先打通区域用电日报，再接入运行时长与设备能效。

## 四、具体到字段级的数据建模

### 4.1 ODS 用电事件原始表

[events.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/events.csv) 的部分样本如下，时间均为 UTC。

| batch | gateway | event_id | rev | op | meter | ts_utc | wh |
| ---: | --- | --- | ---: | --- | --- | --- | ---: |
| 1 | G1 | a | 1 | U | M1 | 2026-04-01 08:45 | 100 |
| 1 | G1 | b | 1 | U | M1 | 2026-04-01 09:00 | 300 |
| 1 | G1 | b | 1 | U | M1 | 2026-04-01 09:00 | 300 |
| 2 | G1 | b | 2 | U | M1 | 2026-04-01 09:00 | 350 |
| 2 | G2 | f | 2 | D | M1 | 2026-04-01 11:45 | 50 |

`ods_energy_meter_event_di` 保留每次投递，支持重复投递追溯、多版本更正、删除重放和源端对账。

| 字段 | 设计类型 | 来源 | 说明 |
| --- | --- | --- | --- |
| batch_id | STRING | batch | 数据批次 |
| gateway_id | STRING | gateway | 网关编号 |
| event_id | STRING | event_id | 网关内事件编号 |
| revision | BIGINT | rev | 事件版本 |
| op_type | STRING | op | U 更新，D 删除 |
| meter_id | STRING | meter | 来源设备编号 |
| event_time_utc | STRING | ts_utc | 原始 UTC 时间 |
| energy_wh | BIGINT | wh | 电量 Wh |
| etl_time | DATETIME | ETL 生成 | 入库时间 |
| ds | STRING | ETL 生成 | 入库日期分区 |

etl_time 和 ds 是拟增加的元数据。合成输入仅有批次号，V3.1 的 ODS 使用原始表头和 STRING 类型，类型转换放到明细加工阶段。

### 4.2 DIM 统一设备维度

`dim_device_asset_df` 中两个来源设备都叫 M1，使用网关和设备编号组成来源键。

| gateway_id | meter_id | asset_id |
| --- | --- | --- |
| G1 | M1 | A01 |
| G2 | M1 | A02 |

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| asset_id | STRING | 统一资产编号 |
| gateway_id | STRING | 网关编号 |
| meter_id | STRING | 来源设备编号 |
| etl_time | DATETIME | 入库时间 |
| ds | STRING | 快照日期 |

本案例中 gateway_id + meter_id 与 asset_id 一对一。设备换表、网关迁移或编号复用时，需要为映射增加历史有效期。

### 4.3 DIM 设备区位历史维度

`dim_device_zone_his` 按 SCD Type 2 保存区位。以下为 [zones_v2.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/zones_v2.csv) 中 A01 的两个版本。

| asset_id | zone_code | start_time_utc | end_time_utc |
| --- | --- | --- | --- |
| A01 | North | 2026-04-01 00:00 | 2026-04-01 09:00 |
| A01 | South | 2026-04-01 09:00 | 2026-04-03 00:00 |

```mermaid
flowchart LR
    A["08:45 · 100 Wh"] --> N[North]
    B["09:00 · 350 Wh"] --> S[South]
    C["10:00 · 400 Wh"] --> S
```

历史关联采用左闭右开区间。

```sql
ON  e.asset_id = d.asset_id
AND e.event_time_utc >= d.start_time_utc
AND e.event_time_utc <  d.end_time_utc
```

同一设备的有效期不能重叠，每条有效事件须恰好匹配一个区间。历史更正时根据新旧区间确定受影响的统计日期。

### 4.4 DWD 有效用电事件明细表

`dwd_energy_meter_event_di` 一行代表经过版本处理、删除过滤和身份映射的一个有效用电事件。

| 字段 | 类型 | 来源与加工逻辑 |
| --- | --- | --- |
| gateway_id | STRING | ODS 网关编号 |
| event_id | STRING | ODS 事件编号 |
| revision | BIGINT | 最新版本 |
| asset_id | STRING | 统一设备维度映射 |
| meter_id | STRING | 原始设备编号 |
| zone_code | STRING | 历史区位关联 |
| event_time_utc | DATETIME | UTC 时间标准化 |
| event_time_local | DATETIME | UTC+8 业务时间 |
| slot_time | DATETIME | 15 分钟时段起点 |
| energy_wh | BIGINT | 有效用电量 |
| is_peak | BIGINT | 峰段标记 |
| peak_energy_wh | BIGINT | 峰段用电量 |
| etl_time | DATETIME | ETL 执行时间 |
| ds | STRING | 业务日期 yyyyMMdd |

```text
原始投递 → 同版去重与冲突检查 → 网关内按事件取最高版本 → 排除删除
        → 统一设备身份 → 历史区位关联 → 时间标准化 → 峰段标记 → 有效明细
```

按北京时间 [17:00, 20:00) 计算峰段。事件 G1/b 的选版过程如下。

| 版本 | 电量 Wh | 结果 |
| --- | ---: | --- |
| 1 | 300 | 历史版本 |
| 1 | 300 | 重复投递 |
| 2 | 350 | 当前有效版本 |

有效明细只保留 350 Wh。版本明细保留每个不同版本，便于追溯。

### 4.5 DWD 运行片段明细表

`dwd_device_runtime_segment_di` 使用 [runtime.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/runtime.csv)。以 A01 的 08:45 UTC 时段为例。

| asset_id | slot_time_utc | segment_id | run_seconds |
| --- | --- | --- | ---: |
| A01 | 08:45 | s1 | 300 |
| A01 | 08:45 | s2 | 300 |
| A01 | 08:45 | s2 | 300 |

按设备、时段和片段编号去重后的结果如下。

| asset_id | slot_time_utc | segment_id | run_seconds |
| --- | --- | --- | ---: |
| A01 | 08:45 | s1 | 300 |
| A01 | 08:45 | s2 | 300 |

合计 600 秒。假设不同片段不重叠，15 分钟内的总秒数须满足 `0 <= run_seconds <= 900`。同一片段出现不同秒数时登记冲突并停止受影响范围的加工。

## 五、DWS 公共汇总层如何建模

### 5.1 两张事实表直接关联的问题

A01 在 08:45 有一条 100 Wh 的电量记录和两条各 300 秒的有效运行片段。按设备时段直接关联得到以下结果。

| 设备 | 时间 | 片段 | 电量 Wh | 运行秒数 |
| --- | --- | --- | ---: | ---: |
| A01 | 08:45 | s1 | 100 | 300 |
| A01 | 08:45 | s2 | 100 | 300 |
| 合计 | | | **200** | 600 |

一笔电量被计算两次。仅去除重复片段仍会产生该问题。

### 5.2 统一到设备时段粒度

```mermaid
flowchart TB
    A[DWD 用电事件明细] --> C[按设备与15分钟时段汇总电量]
    B[DWD 运行片段明细] --> D[按设备与15分钟时段汇总秒数]
    C --> E[设备时段用电汇总]
    D --> F[设备时段运行汇总]
    E --> G[按设备与时段左关联]
    F --> G
    G --> H[DWS 设备时段能效汇总]
    H --> I[DWS 区域每日能耗汇总]
    I --> J[ADS 区域能耗日报]
```

`dws_energy_device_efficiency_1d` 以用电时段为主集合，每个时段最多关联一条时长汇总。仅有运行记录的时段单独进入异常分析。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| asset_id | STRING | 统一设备编号 |
| zone_code | STRING | 事件发生时所属区域 |
| slot_time | DATETIME | 时段起点 |
| event_cnt | BIGINT | 有效电量事件数 |
| energy_wh | BIGINT | 时段用电量 |
| peak_energy_wh | BIGINT | 峰段电量 |
| run_seconds | BIGINT | 运行秒数，可为空 |
| is_paired | BIGINT | 匹配正运行时长 |
| is_missing | BIGINT | 缺少运行数据 |
| is_zero | BIGINT | 运行时长为零 |
| matched_energy_wh | BIGINT | 正时长配对电量 |
| ds | STRING | 统计日期 |

## 六、指标体系设计

### 6.1 原子指标

| 指标编码 | 名称 | 计算方式 | 单位 |
| --- | --- | --- | --- |
| energy_wh | 总用电量 | SUM(energy_wh) | Wh |
| peak_energy_wh | 峰段用电量 | SUM(peak_energy_wh) | Wh |
| event_cnt | 用电事件数 | SUM(event_cnt) | 次 |
| device_cnt | 用电设备数 | COUNT(DISTINCT asset_id) | 台 |
| slot_cnt | 用电时段数 | COUNT(*) | 个 |
| paired_slot_cnt | 正时长配对时段数 | SUM(is_paired) | 个 |
| run_seconds | 配对运行时长 | 汇总正运行秒数 | 秒 |
| matched_energy_wh | 配对电量 | SUM(matched_energy_wh) | Wh |

### 6.2 派生和复合指标

| 指标名称 | 计算公式 | 零分母处理 |
| --- | --- | --- |
| 峰段用电占比 | 峰段用电量 ÷ 总用电量 | NULL |
| 运行数据配对率 | 正时长配对时段数 ÷ 用电时段数 | NULL |
| 单位运行小时用电量 | 配对电量 × 3600 ÷ 配对运行秒数 | NULL |
| 运行数据缺失率 | 缺失时段数 ÷ 用电时段数 | NULL |
| 零时长占比 | 零时长时段数 ÷ 用电时段数 | NULL |

DWS 保留分子和分母，在目标统计粒度重新计算比率。V3.1 日报保留缺失与零秒时段计数，可按上表派生后两项。

### 6.3 实际案例结果

[V2 自检](../../codex-team/tasks/general/meter-energy-v2/src/model.py)提供如下验收基准。

| 指标 | 结果 |
| --- | ---: |
| 有效用电时段 | 7 |
| 总用电量 | 1850 Wh |
| 峰段用电量 | 950 Wh |
| 正运行时长时段 | 4 |
| 缺失运行数据时段 | 1 |
| 零运行时长时段 | 2 |
| 配对电量 | 1250 Wh |
| 配对运行时长 | 2850 秒 |

```text
峰段用电占比 = 950 / 1850 = 51.3514%
运行数据配对率 = 4 / 7 = 57.1429%
单位运行小时用电量 = 1250 × 3600 / 2850 = 1578.947368 Wh/运行小时
```

## 七、结合 DataWorks，ETL 开发如何切入

从区域用电日报入手，先完成设备映射、历史归属和电量对账，再扩展运行时长与能效分析。

### 7.1 DataWorks 开发目录规划

```text
设备能耗数仓/
├── 00_公共初始化/
│   ├── init_dim_public_date
│   └── init_dim_public_time_slot
├── 01_ODS_数据接入/
│   ├── sync_ods_device_asset_df
│   ├── sync_ods_device_zone_df
│   ├── sync_ods_energy_meter_event_di
│   └── sync_ods_device_runtime_di
├── 02_DIM_维度加工/
│   ├── dim_device_asset_df
│   └── dim_device_zone_his
├── 03_DWD_明细加工/
│   ├── dwd_energy_meter_event_version_di
│   ├── dwd_energy_meter_event_di
│   └── dwd_device_runtime_segment_di
├── 04_DWS_公共汇总/
│   ├── dws_energy_device_slot_1d
│   ├── dws_runtime_device_slot_1d
│   ├── dws_energy_device_efficiency_1d
│   └── dws_energy_zone_1d
├── 05_ADS_应用加工/
│   ├── ads_energy_zone_dashboard_1d
│   ├── ads_energy_device_dashboard_1d
│   └── ads_energy_quality_1d
├── 06_DQC_数据质量/
│   ├── check_event_version
│   ├── check_device_mapping
│   ├── check_zone_history
│   ├── check_energy_balance
│   └── check_runtime_duration
└── 07_EXPORT_数据服务/
    └── sync_ads_energy_zone_to_hologres
```

目录用于规划节点，公共维度和外部同步按实际需求创建。

### 7.2 DataWorks 节点类型选择

| 工作内容 | 节点或功能 |
| --- | --- |
| 关系数据库同步到 MaxCompute | 数据集成离线同步 |
| 合成 CSV 样例导入 | 测试数据导入或离线同步 |
| 创建 MaxCompute 表 | ODPS SQL |
| DIM 维度加工 | ODPS SQL |
| DWD 明细加工 | ODPS SQL |
| DWS 汇总加工 | ODPS SQL |
| ADS 报表加工 | ODPS SQL |
| 复杂增量控制 | ODPS SQL / PyODPS |
| 数据质量检查 | 数据质量规则或 SQL 校验节点 |
| MaxCompute 到 Hologres | 数据集成离线同步 |
| 运行、补数与异常排查 | 运维中心 |

首版优先用 ODPS SQL 完成核心加工，方便逐层追溯字段与核对结果。

## 八、DataWorks ETL SQL 开发示例

以下五段示例使用设计阶段的 `ds`、`slot_time` 和 `${bizdate}`，假设 DWD 已跨批次选出有效版本，并按业务日期重建相关分区。实际 V3.1 表使用 `snap`、`slot_utc` 和 `biz_day`。两套字段及写入范围不同，运行仓库案例应选用各节链接的快照版 SQL。

### 8.1 DWS 设备时段用电汇总

节点 `dws_energy_device_slot_1d` 依赖 `dwd_energy_meter_event_di`。先校验同设备同时段的区位唯一性。[V3.1 节点 06](../../../warehouse/energy/maxcompute/etl/06_energy_slot.sql)

```sql
INSERT OVERWRITE TABLE dws_energy_device_slot_1d
PARTITION (ds = '${bizdate}')
SELECT
    asset_id,
    zone_code,
    slot_time,
    COUNT(1) AS event_cnt,
    SUM(energy_wh) AS energy_wh,
    SUM(peak_energy_wh) AS peak_energy_wh
FROM dwd_energy_meter_event_di
WHERE ds = '${bizdate}'
GROUP BY asset_id, zone_code, slot_time;
```

### 8.2 DWS 设备时段运行汇总

节点 `dws_runtime_device_slot_1d` 在运行片段去重后合计时长。汇总后校验秒数在 0 至 900 之间。[V3.1 节点 07](../../../warehouse/energy/maxcompute/etl/07_runtime_slot.sql)

```sql
INSERT OVERWRITE TABLE dws_runtime_device_slot_1d
PARTITION (ds = '${bizdate}')
SELECT
    asset_id,
    slot_time,
    SUM(run_seconds) AS run_seconds
FROM dwd_device_runtime_segment_di
WHERE ds = '${bizdate}'
GROUP BY asset_id, slot_time;
```

### 8.3 DWS 设备时段能效汇总

节点 `dws_energy_device_efficiency_1d` 按共同粒度关联两张汇总表，保留缺测时段，区分零时长，并生成分子与分母组件。[V3.1 节点 08](../../../warehouse/energy/maxcompute/etl/08_efficiency.sql)

```sql
INSERT OVERWRITE TABLE dws_energy_device_efficiency_1d
PARTITION (ds = '${bizdate}')
SELECT
    e.asset_id,
    e.zone_code,
    e.slot_time,
    e.event_cnt,
    e.energy_wh,
    e.peak_energy_wh,
    r.run_seconds,
    CASE WHEN r.run_seconds > 0 THEN 1 ELSE 0 END AS is_paired,
    CASE WHEN r.run_seconds IS NULL THEN 1 ELSE 0 END AS is_missing,
    CASE WHEN r.run_seconds = 0 THEN 1 ELSE 0 END AS is_zero,
    CASE WHEN r.run_seconds > 0 THEN e.energy_wh ELSE 0 END AS matched_energy_wh
FROM (
    SELECT asset_id, zone_code, slot_time, event_cnt, energy_wh, peak_energy_wh
    FROM dws_energy_device_slot_1d
    WHERE ds = '${bizdate}'
) e
LEFT JOIN (
    SELECT asset_id, slot_time, run_seconds
    FROM dws_runtime_device_slot_1d
    WHERE ds = '${bizdate}'
) r
ON e.asset_id = r.asset_id AND e.slot_time = r.slot_time;
```

### 8.4 DWS 区域每日汇总

[V3.1 节点 09](../../../warehouse/energy/maxcompute/etl/09_zone.sql) 还覆盖日全区、全期范围。

```sql
INSERT OVERWRITE TABLE dws_energy_zone_1d
PARTITION (ds = '${bizdate}')
SELECT
    zone_code,
    COUNT(DISTINCT asset_id) AS device_cnt,
    SUM(event_cnt) AS event_cnt,
    SUM(energy_wh) AS energy_wh,
    SUM(peak_energy_wh) AS peak_energy_wh,
    COUNT(1) AS slot_cnt,
    SUM(is_paired) AS paired_slot_cnt,
    SUM(is_missing) AS missing_slot_cnt,
    SUM(is_zero) AS zero_slot_cnt,
    SUM(matched_energy_wh) AS matched_energy_wh,
    SUM(CASE WHEN run_seconds > 0 THEN run_seconds ELSE 0 END) AS run_seconds
FROM dws_energy_device_efficiency_1d
WHERE ds = '${bizdate}'
GROUP BY zone_code;
```

2026 年 4 月 1 日 North 有 2 台设备，South 有 1 台，A01 当天发生迁移。按全区设备重新去重后为 2 台。

### 8.5 ADS 区域能耗日报

[V3.1 节点 10](../../../warehouse/energy/maxcompute/etl/10_zone_dashboard.sql) 在每个汇总范围独立计算比率。

```sql
INSERT OVERWRITE TABLE ads_energy_zone_dashboard_1d
PARTITION (ds = '${bizdate}')
SELECT
    zone_code,
    device_cnt,
    event_cnt,
    energy_wh,
    peak_energy_wh,
    CASE WHEN energy_wh > 0
         THEN ROUND(peak_energy_wh * 1.0 / energy_wh, 6)
         ELSE NULL END AS peak_share,
    slot_cnt,
    paired_slot_cnt,
    missing_slot_cnt,
    zero_slot_cnt,
    matched_energy_wh,
    run_seconds,
    CASE WHEN run_seconds > 0
         THEN ROUND(CAST(matched_energy_wh AS DECIMAL(30,6)) * 3600 / run_seconds, 6)
         ELSE NULL END AS wh_per_hour,
    CASE WHEN slot_cnt > 0
         THEN ROUND(paired_slot_cnt * 1.0 / slot_cnt, 6)
         ELSE NULL END AS pair_rate
FROM dws_energy_zone_1d
WHERE ds = '${bizdate}';
```

示例针对分区域日报。全区域和跨日期汇总需要在对应统计粒度独立去重设备、合计分子分母并重算比率。

## 九、DataWorks 调度依赖如何设计

### 9.1 节点 DAG

```mermaid
flowchart TB
    A[同步设备映射] --> E[DIM 统一设备维度]
    B[同步区域历史] --> F[DIM 区位历史维度]
    C[同步用电事件] --> G[DWD 事件版本明细]
    D[同步运行片段] --> I[DWD 运行片段明细]
    E --> G
    E --> F
    E --> H[DWD 有效用电事件]
    F --> H
    G --> H
    E --> I
    H --> J[DWS 时段用电汇总]
    I --> K[DWS 时段运行汇总]
    J --> L[DWS 时段能效汇总]
    K --> L
    L --> M[DWS 区域每日汇总]
    M --> N[ADS 区域能耗日报]
    N --> O{发布前质量检查}
    O -->|通过| P[发布消费结果]
    O -->|失败| Q[阻止发布并记录异常]
    P --> R[BI 或 Hologres]
```

设备映射唯一性、事件版本冲突和历史区间重叠检查应安排在各自下游运行前。查询成功返回异常行时仍须阻断。

### 9.2 调度参数

| 参数 | 示例值 | 说明 |
| --- | --- | --- |
| bizdate | 20260401 | 业务统计日期 |
| load_date | 20260402 | 入库日期 |
| batch_id | 2 | 来源批次 |
| window_start | 20260401 | 重算开始日期 |
| window_end | 20260402 | 重算结束日期 |
| run_mode | incremental | 全量、增量或重放模式 |

在节点调度配置中定义 `bizdate=$bizdate`，SQL 中通过 `WHERE ds = '${bizdate}'` 使用。其他参数由批次管理与重算流程提供。参考[阿里云各类型节点调度参数配置示例](https://help.aliyun.com/zh/dataworks/user-guide/example-for-configuring-scheduling-parameters-for-each-type-of-node)。

## 十、增量 ETL 如何处理历史更正

事件 G1/d 同时发生了时间、电量和统计日期变更。

| 版本 | UTC 时间 | 北京时间 | 用电量 |
| ---| --- | --- | ---: |
| 1 | 04-01 15:45 | 04-01 23:45 | 500 Wh |
| 2 | 04-01 16:00 | 04-02 00:00 | 600 Wh |

只重算 4 月 2 日会在 4 月 1 日留下 500 Wh。需要同时重算 20260401 和 20260402。建议后续局部增量方案维护四张控制表。

| 表名 | 用途 |
| --- | --- |
| ctl_energy_batch | 记录批次、输入范围和处理状态 |
| ctl_energy_event_change | 保存事件变更前后状态 |
| ctl_energy_affected_date | 保存需重算的业务日期 |
| ctl_energy_reconcile | 保存重算前后的对账结果 |

```mermaid
flowchart TB
    A[读取本批增量] --> C[合并版本并确定最新记录]
    B[读取受影响事件的历史最新状态] --> C
    C --> D[比较新旧事件状态]
    D --> E[提取旧日期与新日期]
    E --> F[生成受影响日期集合]
    F --> G[重建 DWD 分区]
    G --> H[重建 DWS 分区]
    H --> I[重建 ADS 分区]
    I --> J[核对明细与汇总]
    J --> K[发布并确认批次]
```

保留删除的最高版本，防止旧记录迟到后重新生效。先以完整合成快照重建，再以同一输入逐项比较局部重算和全量结果。四张控制表属于后续增量设计。

## 十一、DataWorks 数据质量体系

| 编号 | 层次 | 检查规则 | 案例预期 |
| --- | --- | --- | --- |
| DQ001 | ODS | 来源批次完整性 | 与来源清单一致 |
| DQ002 | DIM | 设备映射唯一性 | 重复数为 0 |
| DQ003 | DIM | 历史有效区间重叠 | 重叠数为 0 |
| DQ004 | DWD | 同一事件版本内容冲突 | 冲突数为 0 |
| DQ005 | DWD | 有效事件唯一性 | 重复数为 0 |
| DQ006 | DWD | 设备身份匹配 | 未匹配数为 0 |
| DQ007 | DWD | 历史区位匹配 | 每条事件命中一次 |
| DQ008 | DWS | 时段运行秒数 | 0 至 900 |
| DQ009 | DWS | 关联前后电量 | 差异为 0 |
| DQ010 | DWS | 时段分类完整性 | 配对＋缺失＋零时长＝总时段 |
| DQ011 | ADS | 汇总与明细对账 | 电量差异为 0 |
| DQ012 | ADS | 占比范围 | 0 至 1 或 NULL |
| DQ013 | 全链路 | 相同批次重复执行 | 业务结果一致 |
| DQ014 | 全链路 | 全量与增量比较 | 双向差集为空 |

业务日方案的设备时段唯一性检查如下，预期返回 0 行。

```sql
SELECT asset_id, slot_time, COUNT(1) AS duplicate_cnt
FROM dws_energy_device_efficiency_1d
WHERE ds = '${bizdate}'
GROUP BY asset_id, slot_time
HAVING COUNT(1) > 1
LIMIT 100;
```

缺少运行记录是本案例允许存在的业务状态，需记录覆盖率和异常明细。版本冲突与关联膨胀影响计算正确性，需停止受影响范围的发布。

## 十二、当前项目建议增加的开发目录

下图保留规划阶段的目录划分。已交付文件位置详见[交付清单](delivery-and-acceptance.md)。

```text
codex-data-team/
├── docs/
│   ├── architecture/
│   ├── modeling/
│   ├── metrics/
│   ├── integration/
│   ├── governance/
│   ├── operations/
│   ├── platforms/
│   │   └── dataworks/
│   │       ├── README.md
│   │       ├── development-standard.md
│   │       ├── scheduling-standard.md
│   │       ├── maxcompute-standard.md
│   │       └── deployment-standard.md
│   ├── examples/
│   │   └── energy/
│   │       ├── README.md
│   │       ├── 01-business-requirements.md
│   │       ├── 02-domain-design.md
│   │       ├── 03-bus-matrix.md
│   │       ├── 04-logical-model.md
│   │       ├── 05-physical-model.md
│   │       ├── 06-data-dictionary.md
│   │       ├── 07-metric-dictionary.md
│   │       ├── 08-field-lineage.md
│   │       ├── 09-etl-design.md
│   │       ├── 10-scheduling-dag.md
│   │       ├── 11-data-quality.md
│   │       ├── 12-incremental-design.md
│   │       └── 13-acceptance.md
│   └── codex-team/
├── warehouse/
│   └── energy/
│       └── maxcompute/
│           ├── ddl/
│           │   ├── ods/
│           │   ├── dim/
│           │   ├── dwd/
│           │   ├── dws/
│           │   └── ads/
│           ├── etl/
│           │   ├── dim/
│           │   ├── dwd/
│           │   ├── dws/
│           │   └── ads/
│           ├── dqc/
│           ├── reconciliation/
│           └── scheduling/
├── tests/
│   └── energy/
│       ├── fixtures/
│       ├── expected/
│       └── integration/
└── tools/
    └── codex-team/
```

| 目录 | 职责 |
| --- | --- |
| docs/ | 数仓架构与设计规范 |
| warehouse/ | DDL、ETL、质量检查与调度定义 |
| tests/ | 输入、预期和集成验证 |
| tools/ | 自动化校验和研发辅助工具 |

## 十三、智能体团队如何参与 DataWorks 开发

| 阶段 | 负责角色 | 交付 |
| --- | --- | --- |
| 需求分析 | analyst | 业务需求、指标字典、计算样例 |
| 资产调查 | architect | ODS 来源分析、存量资产复用清单 |
| 维度建模 | architect | 总线矩阵、事实粒度、维度模型 |
| 物理建模 | architect | 字段字典、主键、分区、关联基数 |
| 环境准备 | operations | 工作空间、MaxCompute 项目、资源组和权限 |
| ETL 开发 | engineer | DDL、加工 SQL、依赖、增量逻辑 |
| 开发自检 | engineer | SQL 执行结果、行数、数据对账 |
| 独立验收 | quality | 指标复算、异常输入、重放和回归 |
| 发布准备 | operations | 调度检查、发布清单、恢复方案 |
| 交付管理 | 总控 | 版本、风险、验收、任务归档 |

按[团队调度规则](../../codex-team/dispatch-rules.md)选择参与角色。后续通过 DataWorks MCP 接入实际元数据与依赖时，须先确认工作空间、项目、环境和授权范围。

## 十四、建议的实际实施顺序

| 版本 | 建设目标 | 主要交付 |
| --- | --- | --- |
| V3.0 | 完整数仓建模 | 业务需求、总线矩阵、逻辑模型、物理模型、字段和指标字典 |
| V3.1 | MaxCompute ETL 开发 | 建表 SQL、分层加工 SQL、数据质量 SQL |
| V3.2 | DataWorks 调度集成 | 节点清单、调度参数、依赖 DAG、增量控制 |
| V3.3 | 开发环境验证 | DEV 执行、数据对账、全量增量比较、独立验收 |

优先用 V2 完成 V3.0、V3.1。V2 提供四类来源、两个网关及统一设备映射、历史区位变更、重复投递、事件版本、删除与跨日更正。两张不同粒度的事实表可检验多事实汇总。现有 SQLite 参考实现、可复算指标、预期结果与独立验收记录可作为对照。

完成模型和 SQL 工程后，再接入指定的 DataWorks 环境。实际交付、离线结果和后续范围见[本地集成测试与独立验收](delivery-and-acceptance.md)。
