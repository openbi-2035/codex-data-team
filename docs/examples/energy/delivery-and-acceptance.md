# 设备能耗数仓 V3.0 与 V3.1 交付成果、本地集成测试与独立验收

[案例首页](README.md) · [十四章建模与开发方案](design-and-dataworks.md) · [任务卡](../../codex-team/tasks/general/meter-energy-v3/task.md) · [状态文件](../../codex-team/tasks/general/meter-energy-v3/state.json)

2026-12-22，契约 3，交付版本 `energy-v3.1`。V3.0 完成建模，V3.1 完成 MaxCompute SQL 工程和离线验收。以下数据来自 V2 合成输入及 SQLite 适配执行结果，云端验证范围见第九章。

## 一、交付成果

| 交付内容 | 数量 | 状态 |
| --- | ---: | --- |
| 数仓物理表 | 16 张 | 已编写 DDL，在本地适配环境建表 |
| MaxCompute 建表 SQL 文件 | 2 个 | 已完成 |
| ETL 加工节点 | 12 个 | 已完成 SQL |
| 数据质量检查 SQL | 8 个 | 已完成 |
| 数据对账与兼容导出 SQL | 2 个 | 已完成 |
| 样例装载生成与测试程序 | 2 个 | 已完成 |
| 实际样例输出 | 3 份 | 已生成 |
| 独立质量验收 | 1 次 | 离线范围通过 |

### 核心文档入口

| 文档 | 内容 |
| --- | --- |
| [项目 README](../../../README.md) | 项目介绍与运行入口 |
| [设备能耗数仓 V3](README.md) | 业务需求、运行方式、预期结果 |
| [V3.0 逻辑与物理模型](model.md) | 业务域、总线矩阵、模型粒度、关联关系 |
| [字段血缘与指标字典](dictionary.md) | 来源字段、目标字段、转换逻辑、指标公式 |
| [V3.1 DataWorks 与 MaxCompute 开发说明](../../../warehouse/energy/maxcompute/README.md) | 节点开发、参数、执行顺序、质量检查 |
| [验收报告](../../codex-team/tasks/general/meter-energy-v3/acceptance.md) | 自检、独立验收与回归结果 |

## 二、当前项目目录结构

```text
codex-data-team/
├── README.md
├── docs/
│   ├── architecture/
│   ├── modeling/
│   ├── metrics/
│   ├── integration/
│   ├── governance/
│   ├── operations/
│   ├── platforms/
│   ├── examples/
│   │   └── energy/
│   │       ├── README.md
│   │       ├── model.md
│   │       ├── dictionary.md
│   │       ├── design-and-dataworks.md
│   │       └── delivery-and-acceptance.md
│   └── codex-team/
│       └── tasks/general/
│           ├── meter-energy-e2e/
│           ├── meter-energy-v2/
│           └── meter-energy-v3/
│               ├── task.md
│               ├── state.json
│               ├── acceptance.md
│               ├── roles/
│               └── evidence/
├── warehouse/
│   └── energy/
│       └── maxcompute/
│           ├── README.md
│           ├── ddl/
│           ├── etl/
│           ├── dqc/
│           └── reconciliation/
├── tests/
│   └── energy/
│       ├── fixture.py
│       └── verify.py
└── tools/
    └── codex-team/
```

设计文档、SQL 工程、测试程序和协作记录分别维护。V1、V2 的输入、代码和验收证据保留在原任务目录。

## 三、V3.0 数仓建模成果

### 3.1 实际模型架构

```mermaid
flowchart TB
    subgraph SRC[V2 合成数据源]
        A[assets.csv]
        B[zones_v2.csv]
        C[events.csv]
        D[runtime.csv]
    end
    subgraph ODS[ODS 贴源层 · 4 张表]
        O1[设备映射原始表]
        O2[设备区位历史原始表]
        O3[电量事件原始表]
        O4[运行片段原始表]
    end
    subgraph DIM[DIM 维度层 · 2 张表]
        M1[统一设备维度]
        M2[设备历史区位维度]
    end
    subgraph DWD[DWD 明细层 · 3 张表]
        W1[事件版本明细]
        W2[有效用电事件明细]
        W3[运行片段明细]
    end
    subgraph DWS[DWS 公共汇总层 · 4 张表]
        S1[设备时段用电汇总]
        S2[设备时段运行汇总]
        S3[设备时段能效汇总]
        S4[区域每日能耗汇总]
    end
    subgraph ADS[ADS 应用层 · 3 张表]
        P1[区域能耗日报]
        P2[设备能效日报]
        P3[数据异常明细]
    end
    A --> O1 --> M1
    B --> O2 --> M2
    C --> O3 --> W1
    D --> O4 --> W3
    M1 --> W1
    M1 --> W3
    W1 --> W2
    M2 --> W2
    W2 --> S1
    W3 --> S2
    S1 --> S3
    S2 --> S3
    S3 --> S4
    S4 --> P1
    S3 --> P2
    S3 --> P3
    S2 --> P3
    S1 --> P3
```

### 3.2 完整物理表清单

以下行数取自本地适配执行，逻辑键均限定在同一个 pt 分区。

| 表 | 一行含义与唯一条件 | V2 输入下的实测行数 |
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

### 3.3 本次落实的建模规则

- 网关和设备编号共同映射资产，分别识别 G1/M1 和 G2/M1。历史区位采用 SCD Type 2，按事件时点匹配左闭右开区间。
- 同版相同内容去重，同版冲突阻断。保留历史事件版本，按网关和事件号选择最高版本后排除删除。
- 统一使用 UTC+8 业务日期，直接从事件时间派生日期和 15 分钟时段，省去单独的公共日期、时段物理表。
- 两张事实表先分别聚合至设备时段，再左关联。运行时长缺失、零秒和正秒分别标识，只有时长的记录单独列出。
- 跨区域设备数在目标范围重新去重，比率保留分子分母并重算。完整快照重建处理跨日更正和重复执行。

## 四、V3.1 MaxCompute ETL 开发成果

### 4.1 建表 DDL

| 文件 | 建表范围 |
| --- | --- |
| [01_source.sql](../../../warehouse/energy/maxcompute/ddl/01_source.sql) | ODS / DIM / DWD，共 9 张表 |
| [02_serving.sql](../../../warehouse/energy/maxcompute/ddl/02_serving.sql) | DWS / ADS，共 7 张表 |

### 4.2 ETL 加工节点

每个 SQL 文件对应一个拟在 DataWorks 中创建的 ODPS SQL 节点。

| SQL 文件 | 加工内容 |
| --- | --- |
| [01_asset.sql](../../../warehouse/energy/maxcompute/etl/01_asset.sql) | 统一设备身份 |
| [02_zone.sql](../../../warehouse/energy/maxcompute/etl/02_zone.sql) | 设备历史区位 |
| [03_versions.sql](../../../warehouse/energy/maxcompute/etl/03_versions.sql) | 事件版本去重 |
| [04_event.sql](../../../warehouse/energy/maxcompute/etl/04_event.sql) | 最新事件与删除处理及历史关联和峰段计算 |
| [05_runtime.sql](../../../warehouse/energy/maxcompute/etl/05_runtime.sql) | 运行片段去重 |
| [06_energy_slot.sql](../../../warehouse/energy/maxcompute/etl/06_energy_slot.sql) | 设备时段电量汇总 |
| [07_runtime_slot.sql](../../../warehouse/energy/maxcompute/etl/07_runtime_slot.sql) | 设备时段运行汇总 |
| [08_efficiency.sql](../../../warehouse/energy/maxcompute/etl/08_efficiency.sql) | 电量与运行时长对齐 |
| [09_zone.sql](../../../warehouse/energy/maxcompute/etl/09_zone.sql) | 日区域与日全区及全期汇总 |
| [10_zone_dashboard.sql](../../../warehouse/energy/maxcompute/etl/10_zone_dashboard.sql) | 区域能耗日报 |
| [11_device_dashboard.sql](../../../warehouse/energy/maxcompute/etl/11_device_dashboard.sql) | 设备能效日报 |
| [12_quality.sql](../../../warehouse/energy/maxcompute/etl/12_quality.sql) | 运行数据异常明细 |

### 4.3 实际开发的 SQL 示例

[08_efficiency.sql](../../../warehouse/energy/maxcompute/etl/08_efficiency.sql) 先由两个上游节点将电量和时长分别汇总至设备时段，再按相同资产、时段和输入快照进行关联。

```sql
INSERT OVERWRITE TABLE dws_energy_device_efficiency_1d PARTITION (pt='${bizdate}')
SELECT e.asset_id, e.slot_utc, e.biz_day, e.zone_code,
       e.event_cnt, e.energy_wh, e.peak_energy_wh, r.run_seconds,
       CASE WHEN r.run_seconds > 0 THEN 1 ELSE 0 END AS is_paired,
       CASE WHEN r.run_seconds IS NULL THEN 1 ELSE 0 END AS is_missing,
       CASE WHEN r.run_seconds = 0 THEN 1 ELSE 0 END AS is_zero,
       CASE WHEN r.run_seconds > 0 THEN e.energy_wh ELSE 0 END AS matched_energy_wh
FROM dws_energy_device_slot_1d e
LEFT JOIN dws_runtime_device_slot_1d r
  ON e.asset_id=r.asset_id AND e.slot_utc=r.slot_utc AND r.pt='${bizdate}'
WHERE e.pt='${bizdate}';
```

运行时长为空时保留电量行，标记 is_missing。零秒行标记 is_zero，只有正秒时段的电量进入 matched_energy_wh。

## 五、数据质量与对账体系

| SQL 文件 | 检查或输出内容 |
| --- | --- |
| [00_snapshot.sql](../../../warehouse/energy/maxcompute/dqc/00_snapshot.sql) | 来源快照完整性 |
| [01_source.sql](../../../warehouse/energy/maxcompute/dqc/01_source.sql) | 时间格式与日期合法性及设备映射唯一性 |
| [02_zone.sql](../../../warehouse/energy/maxcompute/dqc/02_zone.sql) | 历史有效期及区间重叠 |
| [03_versions.sql](../../../warehouse/energy/maxcompute/dqc/03_versions.sql) | 事件版本与操作类型及同版冲突 |
| [04_event.sql](../../../warehouse/energy/maxcompute/dqc/04_event.sql) | 有效事件历史区位匹配 |
| [05_runtime.sql](../../../warehouse/energy/maxcompute/dqc/05_runtime.sql) | 片段冲突与运行时长越界 |
| [08_slot.sql](../../../warehouse/energy/maxcompute/dqc/08_slot.sql) | 设备时段粒度唯一性 |
| [13_dashboard.sql](../../../warehouse/energy/maxcompute/dqc/13_dashboard.sql) | 汇总指标及分类完整性与比率范围 |
| [14_balance.sql](../../../warehouse/energy/maxcompute/reconciliation/14_balance.sql) | DWD 与 ADS 逐日逐区对账 |
| [15_v2_export.sql](../../../warehouse/energy/maxcompute/reconciliation/15_v2_export.sql) | V2 消费接口兼容导出 |

本地验证遇到异常行时停止后续加工。DataWorks 调度接入时须设置阻断条件，查询返回异常行也应停下游。15_v2_export 用于提取正常结果，按字段和值比较。

## 六、实际运行结果

输入来自 [V2 四份合成数据](../../codex-team/tasks/general/meter-energy-v2/inputs/)。下列三张表摘自归档 CSV，空字段显示为 NULL。区域表将配对率同时展示为小数及百分比。

### 6.1 区域能耗日报

[实际输出 zone.csv](../../codex-team/tasks/general/meter-energy-v3/evidence/zone.csv) · [V2 预期 expected.csv](../../codex-team/tasks/general/meter-energy-v2/inputs/expected.csv)

| 日期 | 区域 | 设备数 | 电量（Wh） | 峰段电量（Wh） | 配对率 | Wh/运行小时 |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-04-01 | ALL | 2 | 1050 | 750 | 0.5（50.00%） | 1080 |
| 2026-04-01 | North | 2 | 300 | 0 | 0.5（50.00%） | 600 |
| 2026-04-01 | South | 1 | 750 | 750 | 0.5（50.00%） | 1400 |
| 2026-04-02 | ALL | 2 | 800 | 200 | 0.666667（66.67%） | 2133.333333 |
| 2026-04-02 | North | 1 | 0 | 0 | 0（0.00%） | NULL |
| 2026-04-02 | South | 1 | 800 | 200 | 1（100.00%） | 2133.333333 |
| ALL | ALL | 2 | 1850 | 950 | 0.571429（57.14%） | 1578.947368 |

日区、日全区、全期共 7 行，15 列的表头和全部 105 个字段值与 V2 一致。全期峰段电量为 950 Wh，占比 0.513514。4 个正秒时段贡献 1250 Wh 和 2850 秒，单位运行小时用电量为 1250 × 3600 ÷ 2850 = 1578.947368 Wh/运行小时。

### 6.2 设备能效日报

[实际输出 device.csv](../../codex-team/tasks/general/meter-energy-v3/evidence/device.csv)

| 日期 | 设备 | 电量（Wh） | 时段数 | 配对时段 | 配对电量（Wh） | 运行秒数 | Wh/运行小时 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-04-01 | A01 | 850 | 3 | 2 | 450 | 1500 | 1080 |
| 2026-04-01 | A02 | 200 | 1 | 0 | 0 | 0 | NULL |
| 2026-04-02 | A01 | 800 | 2 | 2 | 800 | 1350 | 2133.333333 |
| 2026-04-02 | A02 | 0 | 1 | 0 | 0 | 0 | NULL |

设备跨区时按日和资产合并。4 月 1 日 A01 的电量为 850 Wh，A02 的 200 Wh 未匹配运行记录。

### 6.3 数据异常明细

[实际输出 quality.csv](../../codex-team/tasks/general/meter-energy-v3/evidence/quality.csv)

| 日期 | 设备 | 时段（UTC） | 异常类型 | 电量（Wh） | 运行秒数 |
| --- | --- | --- | --- | --- | --- |
| 2026-04-01 | A01 | 2026-04-01T10:00:00Z | ZERO | 400 | 0 |
| 2026-04-01 | A02 | 2026-04-01T12:00:00Z | MISSING | 200 | NULL |
| 2026-04-02 | A02 | 2026-04-01T16:00:00Z | ZERO | 0 | 0 |
| 2026-04-02 | A02 | 2026-04-02T09:00:00Z | RUNTIME_ONLY | NULL | 180 |

MISSING 表示运行数据缺失，ZERO 表示零运行时长，RUNTIME_ONLY 表示仅有运行记录。业务日期按北京时间计算，时段列保留原始 UTC 时间。400 Wh 对应零秒，200 Wh 缺测，另有 180 秒只有运行记录。

## 七、自动化测试与独立验收

### 7.1 本次测试结果

| 检查项目 | 结果 |
| --- | --- |
| 16 张物理表结构与样例行数 | 通过 |
| V2 与 V3 接口兼容性 | 通过，7 行 15 列一致 |
| 相同快照重复执行 | 通过，两轮 16 张表一致 |
| 不同快照数据隔离 | 通过 |
| 跨日期事件更正 | 通过，600 Wh 归入 4 月 2 日 |
| 删除后旧版本重新到达 | 通过，删除事件未恢复 |
| 同一时段多个用电事件 | 通过，8 个事件对应 7 个时段 |
| 10 类异常输入 | 通过，均触发预期检查 |
| 来源批次缺失 | 通过，行数不符时停止 |
| 人为制造汇总差异并检测 | 通过，识别两条日区差异 |
| 全部事件删除后清空历史结果 | 通过，独立检查保留 7 条仅运行记录 |
| V3 自动化测试 | 6/6 通过 |
| 原有项目集成测试 | 5/5 通过 |
| Markdown 本地引用检查 | V3.1 原交付时检查 350 处，通过 |
| 独立质量验收 | 离线范围通过 |

10 类异常包括来源映射重复、资产重复、区位重叠、历史缺口、非法日期、未知设备、事件同版冲突、负秒数、片段冲突、时段总秒数越界。V3-T01 已关闭。区位缺口用例移除 South 后应剩两行，修正清单后验证了历史匹配检查，另用缺批场景验证行数检查。

开发工程师完成上游自检，总控整合下游和测试，独立验收工程师重新计算 V2 结果并复核 V3。

- [开发工程师交接记录](../../codex-team/tasks/general/meter-energy-v3/roles/engineer.md)
- [独立验收记录](../../codex-team/tasks/general/meter-energy-v3/roles/quality.md)
- [完整验收报告](../../codex-team/tasks/general/meter-energy-v3/acceptance.md)

### 7.2 本地复现命令

在仓库根目录运行 Python 3.11 或更高版本，使用标准库和 SQLite。

```sh
python3 -B tests/energy/verify.py
```

[验证程序](../../../tests/energy/verify.py)读取原工程 SQL，适配分区覆盖、正则及日期函数，用 TEXT 和 REAL 分别承接 STRING 和 DECIMAL。用以下命令生成四张 ODS 表的样例装载 SQL。

```sh
python3 -B tests/energy/fixture.py
```

[装载生成程序](../../../tests/energy/fixture.py)将 SQL 输出到标准输出。可另行执行原有仓库回归。

```sh
python3 -B tools/codex-team/test_integration.py
```

## 八、后续接入 DataWorks 的方式

| 参数 | 示例值 | 用途 |
| --- | --- | --- |
| bizdate | 20260402 | 快照分区 pt 的取值（yyyyMMdd） |
| assets_rows | 2 | 设备映射预期行数 |
| zones_v2_rows | 3 | 历史区位预期行数 |
| events_rows | 13 | 电量事件预期行数 |
| runtime_rows | 10 | 运行片段预期行数 |

V2 输入缺少实际入库日期和连续位点。V3.1 以 pt 静态分区保存同一版本两批输入及其结果。新快照重建时从全量输入选择最新事件，避免跨日更正遗漏旧分区。全量结果可供后续增量实现对照。

1. 在授权的隔离开发项目核对同名表、类型版本、DECIMAL 2.0 支持和资源，依次执行两份 DDL。
2. 用样例生成程序生成四条装载语句，所有节点配置 `bizdate=$bizdate`，按 `pt='${bizdate}'` 读写同一快照。00_snapshot 另设置四个来源行数，先核对清单与来源版本。
3. 按编号运行节点，同号 DQC 先于 ETL。06 和 07 完成后再运行 08。09 后加工 10，11 依赖 08，12 依赖 06、07、08。
4. 运行 13、14 检查结果，再通过 15 导出进行逐字段核对。仅向消费者提供已验收的完整快照。避免并发覆盖同一分区，保留上一个可用快照以便恢复。

详细步骤见 [DataWorks 开发说明](../../../warehouse/energy/maxcompute/README.md)。平台语法参考阿里云官方的 [ODPS SQL 节点开发](https://help.aliyun.com/zh/dataworks/user-guide/create-an-odps-sql-node/)、[调度参数配置](https://help.aliyun.com/zh/dataworks/user-guide/example-for-configuring-scheduling-parameters-for-each-type-of-node)和 [MaxCompute 静态分区覆盖](https://help.aliyun.com/zh/maxcompute/insert-into-or-overwrite)。

## 九、当前版本状态

下表保留 V3.1 交付时的状态，后续进度见 [V3.2 调度集成](../../../warehouse/energy/maxcompute/scheduling/README.md)。

| 版本 | 建设内容 | 状态 |
| --- | --- | --- |
| V1 | 单事实表、历史维度、事件更正 | 已完成 |
| V2 | 多事实表、复杂指标、模型迁移与增量验证 | 已完成 |
| V3.0 | 数仓建模、物理模型、字段血缘、指标字典 | 已完成 |
| V3.1 | MaxCompute DDL、ETL、DQC、离线回归 | 已完成 |
| V3.2 | DataWorks 节点配置、调度依赖、增量控制 | 待实施 |
| V3.3 | MaxCompute DEV 实际运行与验收 | 待实施 |

交付版本为 `energy-v3.1`，任务状态为 `completed`。已完成仓库内设计、代码与本地验证。MaxCompute 云端编译、DECIMAL 精度、分区覆盖及 DataWorks 调度运行待实际开发环境验证。交付期间未连接外部数仓、创建线上节点或执行生产操作，交付时文件尚未提交 Git。
