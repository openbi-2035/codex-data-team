# 企业数仓语义层整体建设方案

[设计与变更规范](README.md) · [设备能耗工程](../../semantic/README.md) · [V5.0–V5.2 交付与独立验收](../../warehouse/energy/reports/v5.0-v5.2-delivery-and-acceptance.md)

本方案面向业务负责人、数仓研发、分析人员和 Agent 应用开发人员。以设备能耗 V3.2、V4.0、V4.1 为基础，按业务知识、语义建模、本体建模三层组织业务定义，底层补充物理元数据，上层提供编译、验算和受控访问。还款域用于说明目录的可扩展性，首个有可复算输入的实施域为 energy。

**版本范围**　本地 V5.0–V5.2 已具备资产、编译、验算及 CI 配置。API、MCP、身份隔离和可执行本体动作是后续设计。文中可执行示例与当前项目一致，规划接口单独标明。

| 目标 | 可检查的结果 |
| --- | --- |
| 语义统一 | 业务术语指向确定的指标或维度，歧义返回候选 |
| 版本可控 | 指标、关系、维度、语义模型和编译器可按发布清单追溯 |
| 计算确定 | 相同输入、规则和编译器生成稳定的查询计划 |
| 结果可验算 | 有冻结基线、原始数据独立算法、新旧口径与异常测试 |
| Agent 强制调用 | 业务身份仅持有语义工具访问权，执行器独立认证和授权 |
| 过程可追溯 | 保留业务问题、规范化请求、快照、版本、字段、SQL、批次、结果及审计标识 |

**章节导航**

- [一、现有数仓架构如何演进](#chapter-1)
- [二、语义层的整体分层设计](#chapter-2)
- [三、项目目录如何设计](#chapter-3)
- [四、L0 元数据基础层设计](#chapter-4)
- [五、L1 业务知识层设计](#chapter-5)
- [六、L2 语义建模层设计](#chapter-6)
- [七、如何与现有 V4.0、V4.1 指标管理体系整合](#chapter-7)
- [八、L3 本体建模层设计](#chapter-8)
- [九、语义编译器如何设计](#chapter-9)
- [十、如何选择查询物理表](#chapter-10)
- [十一、Agent 如何实现强制调用语义层](#chapter-11)
- [十二、语义层如何实现多版本管理](#chapter-12)
- [十三、如何实现指标可验算](#chapter-13)
- [十四、Git 与 CI 如何管理语义层](#chapter-14)
- [十五、Codex 智能体团队如何协作](#chapter-15)
- [十六、建议的技术选型](#chapter-16)
- [十七、建设阶段与版本规划](#chapter-17)
- [十八、第一阶段落地内容与验收条件](#chapter-18)

<a id="chapter-1"></a>

## 一、现有数仓架构如何演进

### 1.1 原有工程和职责

| 工程 | 已有能力 | 语义层复用方式 |
| --- | --- | --- |
| V1、V2 | 单事实与多事实建模、历史归属、独立样例 | 作为来源和验算依据 |
| V3.0 | ODS、DIM、DWD、DWS、ADS 模型 | 映射物理对象与实体粒度 |
| V3.1 | MaxCompute DDL、ETL、质量与对账 | 提取字段、加工节点及输入表 |
| V3.2 | DataWorks 调度、增量、补数、恢复 | 绑定快照和批次就绪条件 |
| V4.0 | 指标目录、定义、依赖、血缘 | 解析业务度量和组件 |
| V4.1 | 双版本、服务清单、冻结与绑定 | 选择原版或新版口径 |
| 团队机制 | 分工、交接、独立验收 | 记录审批、缺陷、验证与发布 |

用户提问“2026 年 4 月 1 日各区域的用电量、峰段占比和单位运行小时耗电量是多少”时，系统要确定峰段版本、业务日、输入快照、历史区域、配对口径和权限，并排除重复的汇总行。语义层使这些决策可检查、可复现。

### 1.2 目标架构

```mermaid
flowchart TB
    U[业务人员、BI、Agent、数据应用] --> A[语义 API 与 MCP]
    A --> P[认证、授权、范围与审计]
    P --> C[术语和版本解析]
    C --> Q[粒度与关联规划]
    Q --> S[受控 SQL 编译及执行]
    L3[L3 业务对象] --> C
    L1[L1 术语和规则] --> C
    L2[L2 实体、指标、维度与关系] --> Q
    L0[L0 物理元数据] --> L2
    V[版本清单与基线] --> C
    W[DataWorks 数据生产] --> D[MaxCompute 数仓]
    D --> L0
    S --> D
    S --> R[结果、口径、SQL 与追溯标识]
```

DataWorks 负责生产与调度，MaxCompute 负责存储和计算。语义层选择合规的消费路径。本地开发以 CLI 和 SQLite 对应请求入口与执行环节。

<a id="chapter-2"></a>

## 二、语义层的整体分层设计

| 层次 | 业务问题 | 核心资产 | 交付条件 |
| --- | --- | --- | --- |
| L0 元数据 | 能从哪里取数 | 表、字段、分区、生产节点、血缘 | 字段和粒度可核实 |
| L1 业务知识 | 用户表达是什么意思 | 标准术语、同义词、规则、加工说明 | 概念可定位，歧义可识别 |
| L2 语义建模 | 数据如何关联和计算 | 实体、关系、维度、字典、指标、时间和模型 | 计算约束完整，查询可编译 |
| L3 本体建模 | 哪些对象相互关联，可做什么 | 对象、属性、关系、动作、约束 | 对象身份与动作授权可说明 |
| 服务与执行 | 谁能查什么，结果依据什么 | API、MCP、策略、执行计划、审计 | 身份、版本、数据范围和结果可追溯 |

```mermaid
flowchart BT
    L0[物理资产] --> L1[业务解释]
    L0 --> L2[语义模型]
    L1 --> L2
    L2 --> L3[对象与关系]
    L2 --> S[语义编译与执行]
    L3 --> S
    S --> A[Agent、BI、API]
```

L2 优先落地。事实的最小粒度、历史有效期、关联基数和可加性决定了查询是否正确。L3 引用已确认的 L2 资产，避免重新定义计算规则。

<a id="chapter-3"></a>

## 三、项目目录如何设计

### 3.1 同一仓库内分开维护

| 目录 | 文件负责人和职责 |
| --- | --- |
| [docs/semantic](README.md) | 架构设计、跨域规范和变更原则 |
| [warehouse/energy](../../warehouse/energy/README.md) | 物理模型、SQL、调度、指标定义和服务发布清单 |
| [semantic](../../semantic/README.md) | 语义资产、Schema、编译器、执行适配和基线 |
| [tests/semantic](../../tests/semantic/) | 查询、异常与原始输入复算 |
| [团队任务](../codex-team/tasks/general/meter-energy-v5/task.md) | 版本、角色、证据与验收 |
| [CI 工作流](../../.github/workflows/semantic-ci.yml) | PR 与主分支回归 |

一次业务变更可在同一 PR 内提交上游兼容变更、语义清单、SQL、验算和迁移记录。整个方案可按域拆分，跨域公共资产须先确认键空间、单位、业务日历和历史归属。

### 3.2 目标目录与实际布局

下列目标结构包含后续扩展。资产增加后可按实体或指标分文件。当前能耗域按类型合并 YAML，编译器与 CLI 共用 Python 模块。

```text
semantic/
├── README.md
├── catalog.yaml                         跨域目录，当前通过 catalog 命令展开
├── domains/
│   ├── energy/
│   │   ├── domain.yaml
│   │   ├── l0_metadata/                 数据源、表、列、分区、血缘
│   │   ├── l1_glossary/                 术语、同义词、规则、加工说明
│   │   ├── l2_semantics/
│   │   │   ├── entities/                设备、事件、用电及运行时段
│   │   │   ├── relations/               设备区位、用电与运行
│   │   │   ├── dimensions/              设备、区域、日期、时段
│   │   │   ├── dictionaries/            操作类型、配对状态
│   │   │   ├── metrics/
│   │   │   │   ├── atomic/
│   │   │   │   ├── derived/
│   │   │   │   └── composite/
│   │   │   ├── models/                  区域、设备、时段效率
│   │   │   └── time_semantics/          业务日、峰段、日历
│   │   ├── l3_ontology/                 对象、关系、约束、动作
│   │   ├── bindings/                    SQLite、MaxCompute 绑定
│   │   └── releases/                    清单及依赖锁
│   └── repayment/                       候选域，需独立取证
├── shared/                              公共维度、字典、日历、单位
├── schemas/                             资产和请求 JSON Schema
├── compiler/                            解析、规划、关联图、指标图、方言
├── server/                              规划 OpenAPI、MCP、执行器、审计
├── policies/                            模型、数据范围、限额、脱敏
├── releases/                            跨域发布清单与变更记录
└── validations/
    ├── test_cases/
    ├── baseline_results/
    ├── expected_sql/
    ├── negative_cases/
    └── compatibility/
```

还款域可按同一结构组织客户、银行、产品和账单维度，以及还款状态、分期金额、有效还款和环比。正式建模前分别核实交易粒度、状态、撤销、币种、账期、关联基数和授权，禁止沿用能耗域口径。

<a id="chapter-4"></a>

## 四、L0 元数据基础层设计

### 4.1 来源与证据等级

| 来源 | 提取内容 | 当前方法 |
| --- | --- | --- |
| [DDL](../../warehouse/energy/maxcompute/ddl/) | 表、字段类型、分区 | 解析当前工程建表语句 |
| [ETL](../../warehouse/energy/maxcompute/etl/) | 输入、输出和转换节点 | 识别 INSERT OVERWRITE 及已知 FROM/JOIN 来源 |
| [调度工作流](../../warehouse/energy/maxcompute/scheduling/workflow.json) | 节点、参数、全量与增量路径 | 上游工程依据，实际实例另行采集 |
| [V4 目录](../../warehouse/energy/metrics/catalog.json) | 指标来源、定义及版本依赖 | 读取并校验注册表 |
| [质量规则](../../warehouse/energy/maxcompute/dqc/) | 检查条件、异常处理 | 离线运行时选择对应质量检查 |
| [控制表](../../warehouse/energy/maxcompute/scheduling/control/ddl.sql) | 批次、状态和对账信息 | 查询前核对同一 pt 唯一 READY 批次 |

仓库静态解析、平台元数据采集、实际执行和业务审核分开记录。动态依赖要注明定位方法和证据缺口。静态提取只覆盖本项目 SQL 格式。

### 4.2 物理来源与日期语义

以下是 [L0 目录](../../semantic/domains/energy/l0_metadata/metadata.yaml) 中的实际时段事实示例。

```yaml
dws_energy_device_efficiency_1d:
  columns:
    asset_id: STRING
    slot_utc: STRING
    biz_day: STRING
    zone_code: STRING
    event_cnt: BIGINT
    energy_wh: BIGINT
    peak_energy_wh: BIGINT
    run_seconds: BIGINT
    is_paired: BIGINT
    is_missing: BIGINT
    is_zero: BIGINT
    matched_energy_wh: BIGINT
    pt: STRING
  ddl: ddl/02_serving.sql
  producers:
  - path: etl/08_efficiency.sql
    inputs:
    - dws_energy_device_slot_1d
    - dws_runtime_device_slot_1d
```

| 字段 | 解释 |
| --- | --- |
| pt | 数据快照，八位日期，生产脚本沿用调度参数 `${bizdate}` |
| biz_day | 北京时间的业务统计日期 |
| slot_utc | UTC 刻钟时间，决定事件历史归属 |
| batch_id | 一次生产运行或补数批次 |
| semantic_release | 查询选择的语义口径集合 |

同一个 pt 内可以有多个业务日，任何上下游关联都要按同一快照对齐。新版本还需要通过服务级对账，原批次 READY 只说明上游完成。

<a id="chapter-5"></a>

## 五、L1 业务知识层设计

### 5.1 标准术语和同义词

[术语表](../../semantic/domains/energy/l1_glossary/terms.yaml)将业务表达映射到稳定编码。公式按清单解析，术语条目保留业务含义和别名。

```yaml
energy.energy_wh:
  name: 用电量
  aliases:
  - 耗电量
  - 总用电量
  - 电量
  - 能耗
  definition: 引用所选发布清单对应版本的 formula
energy.peak_energy_wh:
  name: 峰段用电量
  aliases:
  - 峰电量
  - 高峰用电量
  definition: 引用所选发布清单对应版本的 formula
```

### 5.2 歧义处理

| 用户表达 | 解析结果或处理 |
| --- | --- |
| 耗电量、电量、总用电量 | energy.energy_wh |
| 峰电量、高峰用电量 | energy.peak_energy_wh |
| 峰电占比、峰段占比 | energy.peak_share |
| 能耗 | 用电量与单位运行小时耗电量均匹配，列出候选并要求明确 |
| 运行效率 | 未注册时拒绝，补充业务定义后再登记 |
| 设备数 | 当前域指用电设备数。若新增注册设备数，先明确对象与去重范围 |

### 5.3 业务规则

```yaml
event_revision:
  node: 03_versions
  rule: 同一网关与事件编号的同版本内容必须一致，去除重复投递
event_status:
  node: 04_event
  rule: 网关内对事件取最大 revision 后仅保留 U，按 UTC+8 计算业务日，区域区间左闭右开
runtime:
  node: 05_runtime
  rule: 资产、时段、片段去重，时段合计 0 至 900 秒
pairing:
  node: 08_efficiency
  rule: 先聚合至资产刻钟，再以用电侧左关联。正秒配对，缺测与零值独立
peak:
  node: zone_v2
  rule: 按所选指标版本的 window 左闭右开取北京时间整小时。旧版在 04_event 中计算
ratio:
  node: 10_zone_dashboard
  rule: 按目标范围汇总组件后再除，零分母 NULL，六位小数
```

描述性规则用于解释与审核。可执行规则需要有类型明确的算子、字段和执行位置。例如事件版本先按网关与事件编号取最高版本，再保留 U。若先排除 D，会错误恢复已经撤销的事件。上游已执行的规则由血缘和验算确认，查询层按结果粒度复用。

<a id="chapter-6"></a>

## 六、L2 语义建模层设计

### 6.1 实体与事实粒度

```yaml
device:
  table: dim_device_asset_df
  grain:
  - asset_id
history:
  table: dim_device_zone_his
  grain:
  - asset_id
  - start_utc
event:
  table: dwd_energy_meter_event_di
  grain:
  - gateway_id
  - event_id
segment:
  table: dwd_device_runtime_segment_di
  grain:
  - asset_id
  - slot_utc
  - segment_id
energy_slot:
  table: dws_energy_device_slot_1d
  grain:
  - asset_id
  - slot_utc
runtime_slot:
  table: dws_runtime_device_slot_1d
  grain:
  - asset_id
  - slot_utc
efficiency:
  table: dws_energy_device_efficiency_1d
  grain:
  - asset_id
  - slot_utc
```

上述定义中的键都在单个 pt 内成立。区间历史以设备和生效时刻唯一，事件编号在网关内唯一。运行片段细于用电时段，直接关联原始片段会重复计量电量。

### 6.2 关联关系和跨事实约束

```yaml
device_mapping:
  left: event
  right: device
  keys:
  - asset_id
  - pt
  cardinality: many_to_one
  node: 03_versions
  interval: &id001 []
  fanout: reject
  missing: reject
historical_zone:
  left: event
  right: history
  keys:
  - asset_id
  - pt
  cardinality: many_to_one
  node: 04_event
  interval:
  - slot_utc
  - start_utc
  - end_utc
  fanout: reject
  missing: reject
energy_runtime:
  left: energy_slot
  right: runtime_slot
  keys:
  - asset_id
  - slot_utc
  - pt
  cardinality: one_to_optional_one
  node: 08_efficiency
  interval: *id001
  fanout: reject
  missing: preserve_left
```

设备映射在 03 节点通过网关和电表定位 asset_id，查询前使用映射后的标识回查设备唯一性。事件与历史区域的逻辑校验要求如下。

```sql
e.asset_id = z.asset_id
AND e.pt = z.pt
AND e.slot_utc >= z.start_utc
AND e.slot_utc < z.end_utc
```

每条事件恰好匹配一条有效历史记录。用电与运行先各自聚合到资产刻钟，按 asset_id、slot_utc、pt 左关联，右侧零行保留缺测、超过一行拒绝。检查前后行数和度量，禁止未声明的关联和歧义路径。当前查询复用已物化的 DWS，运行时按声明校验基数。

### 6.3 分析维度

```yaml
energy.business_day:
  field: biz_day
  kind: date
  reserved:
  - ALL
energy.device:
  field: asset_id
  kind: code
  reserved: []
energy.zone:
  field: zone_code
  kind: code
  reserved:
  - ALL
energy.time_slot:
  field: slot_utc
  kind: utc
  reserved: []
```

日期按上海时区自然日，时段按 UTC 表达。ALL 是区域服务汇总标识。日区域排除两列 ALL，日全区只保留 zone_code 为 ALL 的业务日行，全期全区只保留双 ALL。自定义日期范围需要重新判断覆盖范围。

### 6.4 字典

```yaml
runtime_status:
  PAIRED: 运行秒数大于零
  MISSING: 无对应运行记录
  ZERO: 运行秒数为零
  RUNTIME_ONLY: 仅有运行片段，见异常明细，排除于用电时段模型
event_operation:
  U: 有效完整后像
  D: 撤销
```

PAIRED、MISSING、ZERO 对应有用电的时段。RUNTIME_ONLY 必须通过异常明细或运行事实获取。查询模型应明确覆盖范围，避免把缺测、真实零值、仅有时长三者混淆。

### 6.5 语义模型和时间

```yaml
energy_zone:
  service: zone
  dimensions:
  - energy.business_day
  - energy.zone
  relations:
  - device_mapping
  - historical_zone
  - energy_runtime
energy_device:
  service: device
  dimensions:
  - energy.business_day
  - energy.device
  relations:
  - device_mapping
  - historical_zone
  - energy_runtime
energy_efficiency:
  service: zone
  dimensions:
  - energy.business_day
  - energy.device
  - energy.zone
  - energy.time_slot
  relations:
  - device_mapping
  - historical_zone
  - energy_runtime
```

区域与设备模型可命中物化表。效率模型提供全部四维和十三项指标，直接使用时段层。峰段属于指标版本，业务时区属于公共域，快照属于请求，三者分别解析。

<a id="chapter-7"></a>

## 七、如何与现有 V4.0、V4.1 指标管理体系整合

### 7.1 定义归属与引用

| 内容 | V4 注册表 | V5 语义层 |
| --- | --- | --- |
| 编码、名称、口径、单位、精度 | 维护 | 引用和一致性检查 |
| 指标版本和依赖 | 固定定义、依赖和版本锁 | 按服务解析、展开组件 |
| 计算规则 | 提供公式、窗口、倍率、可加性 | 绑定可执行算子与物理列 |
| 维度与关联 | 提供来源字段和服务键 | 约束模型、粒度、历史路径 |
| 查询策略 | 定义物化服务与列顺序 | 决定命中、重算或拒绝 |
| 验收与消费 | 服务清单、消费绑定和原有验收 | 语义版本、查询基线、策略校验 |

### 7.2 指标引用机制

[domain.yaml](../../semantic/domains/energy/domain.yaml) 引用 V4 目录。加载器验证 [V4 锁](../../warehouse/energy/metrics/versions.lock.json) 和 [服务清单](../../warehouse/energy/metrics/releases/)。查询用语义版本选区域与设备服务，按指标 ID 精确解析定义。版本不一致、依赖缺失或未登记指标应阻断编译。

```yaml
id: energy
name: 设备能耗
owner: 设施运营负责人
technical_owner: 能耗数仓开发负责人
timezone: Asia/Shanghai
partition: pt
catalog: warehouse/energy/metrics/catalog.json
fact: efficiency
status: OFFLINE
```

### 7.3 原子、派生和复合指标

下列 [绑定](../../semantic/domains/energy/l2_semantics/metrics.yaml) 只维护执行所需算子及字段。原子指标用 sum、count、count_distinct。派生指标可复用已加工的标志位或按 window 过滤。复合指标从两个依赖取得分子与分母。

```yaml
energy.event_cnt:
  op: sum
  field: event_cnt
energy.device_cnt:
  op: count_distinct
  field: asset_id
energy.energy_wh:
  op: sum
  field: energy_wh
energy.peak_energy_wh:
  op: peak
  field: energy_wh
energy.peak_share:
  op: ratio
  field: ''
energy.slot_cnt:
  op: count
  field: asset_id
energy.paired_slot_cnt:
  op: sum
  field: is_paired
energy.missing_slot_cnt:
  op: sum
  field: is_missing
energy.zero_slot_cnt:
  op: sum
  field: is_zero
energy.matched_energy_wh:
  op: sum
  field: matched_energy_wh
energy.run_seconds:
  op: sum
  field: run_seconds
energy.wh_per_hour:
  op: ratio
  field: ''
energy.pair_rate:
  op: ratio
  field: ''
```

峰段窗口读取对应版本的 window，使用 UTC+8 转换事件小时。单位运行小时耗电量从 V4 的有序依赖读取配对电量与配对秒数，按倍率换算，合并组件后计算。

```sql
CASE WHEN SUM(run_seconds) > 0 THEN
  CAST(ROUND(CAST(SUM(matched_energy_wh) AS DECIMAL(30,10))
             * 3600 / SUM(run_seconds), 6) AS DECIMAL(30,6))
END
```

零分母返回 NULL。空集合不创建占位行。原子度量仅对互斥范围求和，任何去重数量都按目标实体集合重新合并。

### 7.4 统一编译产物

```mermaid
flowchart TD
    V[V4 指标与服务清单] --> R[解析绑定]
    E[实体、维度、关系] --> R
    T[术语与规则] --> R
    R --> I[规范化语义模型]
    I --> A[目录与血缘]
    I --> B[SQL 和执行计划]
    I --> C[验算与兼容性测试]
    I -.-> D[Agent 工具与 BI 接口]
```

长期将可执行表达式逐步集中到注册表。语义绑定继续维护允许的维度、来源和执行策略。扩展时检查旧定义与新表达式的等价性。

<a id="chapter-8"></a>

## 八、L3 本体建模层设计

### 8.1 业务对象及身份

| 对象 | 身份或粒度 | 业务说明 |
| --- | --- | --- |
| Device | asset_id | 统一设备 |
| Zone、ZoneAssignment | zone_code，设备与生效时间 | 区域及设备历史归属 |
| Gateway、Meter | gateway_id，网关与电表编号 | 来源命名空间和电表映射 |
| EnergyEvent | 网关与事件编号 | 选版后的有效用电事件 |
| RuntimeSegment | 设备、时段、片段编号 | 运行时长来源 |
| EnergySlot、RuntimeSlot、Efficiency | 设备与刻钟 | 两类聚合事实及配对结果 |
| EnergyIssue | 业务粒度与异常类型 | 异常检查对象，正式对象键待核实 |

### 8.2 对象关系和当前声明

```mermaid
erDiagram
    GATEWAY ||--o{ METER : manages
    METER ||--|| DEVICE : maps_to
    DEVICE ||--o{ ZONE_ASSIGNMENT : assigned
    ZONE ||--o{ ZONE_ASSIGNMENT : contains
    DEVICE ||--o{ ENERGY_EVENT : produces
    DEVICE ||--o{ RUNTIME_SEGMENT : generates
    DEVICE ||--o{ ENERGY_SLOT : has
    ENERGY_SLOT ||--o{ ENERGY_EVENT : aggregates
    ENERGY_SLOT ||--o| RUNTIME_SLOT : matches
    DEVICE ||--o{ ENERGY_ISSUE : has
```

上图是业务概念设计。下方为 [L3 已登记的七个对象](../../semantic/domains/energy/l3_ontology/energy.yaml)，对象属性沿实体引用回到 L0。Gateway、Meter、Zone 和 EnergyIssue 的独立对象化留待后续扩展。

```yaml
objects:
  Device:
    entity: device
    actions:
    - inspect_lineage
    - query_energy
  ZoneAssignment:
    entity: history
    actions:
    - inspect_lineage
    - query_energy
  EnergyEvent:
    entity: event
    actions:
    - inspect_lineage
  RuntimeSegment:
    entity: segment
    actions:
    - inspect_lineage
  EnergySlot:
    entity: energy_slot
    actions:
    - inspect_lineage
    - query_energy
  RuntimeSlot:
    entity: runtime_slot
    actions:
    - inspect_lineage
  Efficiency:
    entity: efficiency
    actions:
    - inspect_lineage
relationships:
  measured_by: device_mapping
  belongs_at_event_time: historical_zone
  paired_with: energy_runtime
constraints:
- 按同一快照解析身份
- 区域按事件时间唯一归属
- 运行时段至多匹配一次
```

例如分析设备迁移前后能耗时，先定位设备身份和迁移时刻，再对两个互斥时间区间查询同口径的用电指标，保留各时段实际归属。

### 8.3 规划动作与权限

| 动作 | 用途 | 授权 |
| --- | --- | --- |
| query_energy、query_zone_energy | 设备和区域查询 | 范围内只读 |
| explain_energy_change | 分析变化 | 限定对象、周期和口径 |
| inspect_runtime_quality | 核查时长缺测 | 异常明细读取 |
| compare_metric_versions、trace_metric_lineage | 对比与追溯 | 元数据读取 |
| request_backfill | 提交补数申请 | 申请人身份 |
| execute_backfill | 执行补数 | 独立审批与执行授权 |

动作登记不授予执行权。优先开放读取、解释和验算，写入及调度继续按环境和任务分别审批。

<a id="chapter-9"></a>

## 九、语义编译器如何设计

### 9.1 编译过程

```mermaid
flowchart TD
    U[自然语言问题] --> A[业务意图与候选项]
    A --> D[结构化 DSL]
    D --> V[Schema 与术语解析]
    V --> R[版本与指标依赖]
    R --> G[维度、粒度、关联及权限]
    G --> P[选择物理来源]
    P --> S[逻辑计划与 SQL 方言]
    S --> X[快照、质量及执行限制]
    X --> O[结果与口径说明]
```

自然语言抽取由后续 Agent 接入实现。本期以结构化 DSL 为输入，服务端身份和执行限额是网关阶段的责任。

### 9.2 Semantic Query DSL

以“新版口径下 2026 年 4 月 1 日各区域用电量、峰段占比与单位运行小时耗电量”为例。[请求文件](../../semantic/validations/query.yaml)可写为以下 JSON。

```json
{
  "dimensions": [
    "energy.zone"
  ],
  "filters": [
    {
      "dimension": "energy.business_day",
      "operator": "eq",
      "value": "2026-04-01"
    }
  ],
  "order_by": [
    {
      "field": "energy.zone",
      "direction": "asc"
    }
  ],
  "limit": 100,
  "domain": "energy",
  "semantic_release": "2.0.0",
  "model": "energy_zone",
  "metrics": [
    "energy.energy_wh",
    "energy.peak_share",
    "energy.wh_per_hour"
  ],
  "snapshot": {
    "pt": "20260402"
  }
}
```

必填域、发布版本、模型、指标及 pt。可选维度、过滤、排序与行数。eq 表示等值，in 表示集合，between 表示包含两端的查询范围。事件历史有效区间和峰段另按左闭右开处理。多个过滤条件取交集。禁止附带物理表名、任意 SQL、JOIN、公式、自报身份及跨域覆盖参数。

### 9.3 计划、SQL 与结果

以下内容取自[编译证据](../codex-team/tasks/general/meter-energy-v5/evidence/plan.json)，计划列出待执行检查。预览不会向 MaxCompute 发起查询。

```json
{
  "semantic_release": "2.0.0",
  "service_release": "zone-2.0.0",
  "strategy": "materialized",
  "source": "ads_energy_zone_dashboard_v2_1d",
  "snapshot": {
    "pt": "20260402"
  },
  "metric_versions": {
    "energy.energy_wh": "1.0.0",
    "energy.peak_share": "2.0.0",
    "energy.wh_per_hour": "1.0.0"
  },
  "dependencies": [
    "energy.energy_wh@1.0.0",
    "energy.matched_energy_wh@1.0.0",
    "energy.paired_slot_cnt@1.0.0",
    "energy.peak_energy_wh@2.0.0",
    "energy.run_seconds@1.0.0",
    "energy.slot_cnt@1.0.0"
  ],
  "checks": [
    "READY",
    "scope",
    "cardinality",
    "service_balance"
  ]
}
```

```sql
SELECT zone_code,
       energy_wh,
       peak_share,
       wh_per_hour
FROM ads_energy_zone_dashboard_v2_1d
WHERE pt = '20260402'
  AND biz_day <> 'ALL'
  AND zone_code <> 'ALL'
  AND biz_day = '2026-04-01'
ORDER BY zone_code ASC
LIMIT 100;
```

本地执行结果包含快照、批次、语义版本、实际服务、字段血缘、行数和结果。完整请求见[查询证据](../codex-team/tasks/general/meter-energy-v5/evidence/query.json)。

```json
{
  "semantic_release": "2.0.0",
  "service_release": "zone-2.0.0",
  "snapshot": {
    "pt": "20260402"
  },
  "batch_id": "energy_02",
  "metric_versions": {
    "energy.energy_wh": "1.0.0",
    "energy.peak_share": "2.0.0",
    "energy.wh_per_hour": "1.0.0"
  },
  "row_count": 2,
  "rows": [
    {
      "zone_code": "North",
      "energy_wh": 300,
      "peak_share": 1,
      "wh_per_hour": 600
    },
    {
      "zone_code": "South",
      "energy_wh": 750,
      "peak_share": 1,
      "wh_per_hour": 1400
    }
  ]
}
```

<a id="chapter-10"></a>

## 十、如何选择查询物理表

### 10.1 查询来源选择

| 需求 | 优先来源 | 决策理由 |
| --- | --- | --- |
| 日区域、日全区、全期全区 | 匹配版本的区域 ADS | 汇总层级与目标一致 |
| 日设备 | 设备 ADS | 六个服务指标及键匹配 |
| 跨日去重、任意范围比率 | DWS 设备刻钟 | 可合并实体集合和原始组件 |
| 峰段或设备时段分析 | DWS 配对时段 | 可按版本窗口重算 |
| 事件明细或撤销追踪 | DWD 有效事件或版本表 | 后续明细模型单独授权 |
| 仅运行时长异常 | 异常 ADS 或运行事实 | 需另行定义查询模型 |

### 10.2 物化命中条件

版本、粒度、窗口、过滤、可加性、快照、权限和质量均需满足。等值固定的键可省略。只按区域汇总多天不能把区域日报中每日比率相加。模型不允许的维度直接拒绝，允许但物化粒度不合适时使用 DWS。

例如 4 月 1 日和 2 日的用电设备数各为 2，全期去重仍为 2。指定日期范围的去重查询可编译为下列逻辑。

```sql
SELECT COUNT(DISTINCT asset_id) AS device_cnt
FROM dws_energy_device_efficiency_1d
WHERE pt='20260402'
  AND biz_day BETWEEN '2026-04-01' AND '2026-04-02'
HAVING COUNT(*) > 0
LIMIT 100;
```

### 10.3 计算算子范围

| 算子或能力 | 应用 | 当前处理 |
| --- | --- | --- |
| sum、count、count_distinct | 电量、刻钟、设备 | 直接编译 |
| 条件求和、条件计数 | 峰段、配对、零秒和缺测 | peak 算子或汇总 DWS 标志 |
| ratio、倍率、安全除法 | 占比、配对率、运行效率 | 展开分子分母，零分母为空，结果六位 |
| 时间窗口 | 峰段 | 按所选版本及上海时区计算 |
| period_compare、cumulative_sum | 同比、环比、累计 | 后续补齐业务日历、缺期和窗口测试 |

<a id="chapter-11"></a>

## 十一、Agent 如何实现强制调用语义层

本节为 V5.3–V5.4 目标。当前 CLI 实现受控 DSL 和离线策略，业务 Agent 的强制访问需要部署层身份与工具隔离。

### 11.1 智能体行为规则

业务查询先解析业务域、消费接口、有效版本和授权范围。只引用已登记指标、维度及关系。未登记时返回缺失定义和登记建议，多口径有歧义时返回候选。执行前检查权限和计划，结果附带版本、快照和查询标识。服务不可用则返回错误。研发、独立验算与排障使用分别授权的通道。

### 11.2 Semantic MCP 接口清单

| 规划工具 | 责任 |
| --- | --- |
| semantic_list_domains | 返回会话可见域 |
| semantic_search_terms | 查找术语与同义词 |
| semantic_search_metrics | 搜索指标 |
| semantic_get_metric | 读取指定版本定义 |
| semantic_list_dimensions | 查找合法分析维度 |
| semantic_get_relations | 展示允许的关联路径 |
| semantic_resolve | 解析业务请求与口径候选 |
| semantic_compile | 生成服务端计划及授权范围内的 SQL 预览 |
| semantic_validate | 校验请求、权限与执行计划 |
| semantic_execute | 按受控计划执行 |
| semantic_explain | 解释公式、窗口与条件 |
| semantic_lineage | 返回血缘关系 |
| semantic_compare_versions | 比较发布版本及口径 |
| semantic_verify | 在允许的环境执行验算 |

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as 业务 Agent
    participant M as Semantic MCP
    participant C as 编译器
    participant G as 权限和执行网关
    participant D as 数仓
    U->>A: 查询各区域峰段占比
    A->>M: 搜索指标和版本
    M-->>A: 候选口径与可用维度
    A->>M: 提交结构化请求
    M->>C: 解析版本并编译
    C-->>M: 受控计划
    M-->>A: 计划标识与口径说明
    A->>M: 申请执行计划
    M->>G: 校验会话、权限、参数、范围和有效期
    G->>D: 只读执行
    D-->>G: 数据
    G-->>M: 脱敏结果和审计记录
    M-->>A: 结果、版本及解释
    A-->>U: 业务回答
```

### 11.3 运行身份与数据访问权限

| 角色 | 语义工具 | 直接访问 | 变更权限 |
| --- | --- | --- | --- |
| 普通业务 Agent | 强制 | 禁止原生 SQL、客户端和直接凭证 | 无 |
| analyst | 使用已授权语义 | 默认无物理访问 | 无 |
| architect | 查询模型与元数据 | 物理读取单独授权 | 无 |
| engineer | 研发与测试 | 限指定 DEV | 按任务授权 |
| quality | 验算与复核 | 独立只读复算 | 无 |
| operations | 检查服务 | 独立运维身份 | 审批后执行 |
| Semantic Executor | 内部调用 | 最小范围只读 | 无调度变更权限 |

业务运行环境仅提供批准的工具，不下发直连凭证，隔离通用 Shell、原生 SQL MCP 和其他直连路径。SQL 预览和执行分开授权。执行器只接收服务端保存的计划标识，绑定身份及原始参数，重新校验策略、版本、有效期、范围、扫描量和行数。返回前施加行列限制、脱敏和审计。当前 query_id 是计划摘要，不能用作身份或授权证明。

<a id="chapter-12"></a>

## 十二、语义层如何实现多版本管理

### 12.1 独立版本对象

| 对象 | 版本依据 |
| --- | --- |
| 术语、实体、关系、维度 | 分别追踪解释、粒度、关联、归属的变化。本期共同固定在 asset_version 和文件锁中 |
| 指标 | 例如 energy.peak_share@2.0.0 |
| 语义模型 | 决定合法的指标和维度组合 |
| 本体 | 业务对象、关系和动作变更 |
| 服务 | 例如 zone-2.0.0，约束物理结果和列序 |
| 语义发布 | 固定业务域、资产集合、服务和编译器 |
| 编译器 | 决定逻辑计划和生成方式 |
| 数据与运行 | Git 提交、pt、输入批次、业务范围和参数分别记录 |

### 12.2 当前发布清单

```yaml
version: 1.0.0
domain: energy
asset_version: 1.0.0
compiler: 1.0.0
zone: zone-1.0.0
device: device-1.0.0
status: OFFLINE
```

```yaml
version: 2.0.0
domain: energy
asset_version: 1.0.0
compiler: 1.0.0
zone: zone-2.0.0
device: device-1.0.0
status: OFFLINE
```

当前两版共享同一套实体和查询编译器，区别在区域服务。冻结文件包括 Schema、策略、查询代码、验算基线和引用的 V4 定义。独立版本对象增加时，先建立新路径和解析规则，再追加发布清单。禁止改写旧定义替代升级。

### 12.3 变更与复现

```mermaid
flowchart TD
    A[变更申请与查重] --> B[识别版本和受影响消费者]
    B --> C[新增定义与候选清单]
    C --> D[编译和独立验算]
    D --> E{兼容与权限通过}
    E -->|否| B
    E -->|是| F[审核与冻结]
    F --> G[分批切换消费者]
    G --> H[观察并保留回退能力]
    H --> I[依赖清零后归档旧版]
```

重放绑定域、语义清单、指标、维度、关系、编译器、物理服务、Git 提交、快照、请求参数和当时策略版本。历史数据重放仍按当前身份重新授权。

<a id="chapter-13"></a>

## 十三、如何实现指标可验算

### 13.1 基线与证据目录

[validations](../../semantic/validations/) 保存业务请求和按服务冻结的 CSV，正向、异常及兼容用例集中在 [tests/semantic](../../tests/semantic/)。查询计划、执行结果与检查日志放在[任务证据目录](../codex-team/tasks/general/meter-energy-v5/evidence/)。扩大业务域后可按 test_cases、baseline_results、expected_sql、negative_cases、compatibility 分目录管理。

### 13.2 新版峰段验算设计

以下为测试契约示例，当前可执行验算由 [verify.py](../../semantic/verify.py) 和冻结 CSV 实现。

```yaml
test_id: energy_peak_share_v2_all
domain: energy
semantic_release: 2.0.0
snapshot:
  pt: '20260402'
query:
  metrics: [energy.energy_wh, energy.peak_energy_wh, energy.peak_share]
  dimensions: []
expected:
  row_count: 1
  values:
    energy.energy_wh: 1850
    energy.peak_energy_wh: 1250
    energy.peak_share: '0.675676'
comparison:
  integer: exact
  decimal: {scale: 6, rounding: HALF_UP}
  null_policy: strict
```

### 13.3 五层验算

| 层次 | 验证内容 |
| --- | --- |
| 定义 | Schema、引用、版本、字段、粒度和依赖 |
| 编译 | 相同输入得到稳定的逻辑计划，服务选择正确 |
| SQL | 方言、投影、聚合、关联、过滤及资源限制 |
| 数据 | 键集合、行数、值、单位、精度、空值、分子分母 |
| 服务 | 旧消费者兼容、权限范围、降级拒绝与回滚 |

### 13.4 两版全期基线

| 指标 | 单位 | 1.0.0 | 2.0.0 |
| --- | --- | --- | --- |
| 有效用电事件数 | 次 | 7 | 7 |
| 用电设备数 | 台 | 2 | 2 |
| 用电量 | Wh | 1850 | 1850 |
| 峰段用电量 | Wh | 950 | 1250 |
| 峰段用电占比 | 比例 | 0.513514 | 0.675676 |
| 用电时段数 | 个 | 7 | 7 |
| 有效配对时段数 | 个 | 4 | 4 |
| 时长缺测时段数 | 个 | 1 | 1 |
| 零运行时段数 | 个 | 2 | 2 |
| 有效配对电量 | Wh | 1250 | 1250 |
| 配对运行时长 | 秒 | 2850 | 2850 |
| 单位运行小时耗电量 | Wh/运行小时 | 1578.947368 | 1578.947368 |
| 时段配对率 | 比例 | 0.571429 | 0.571429 |

验算必须从原始输入或经审核的独立结果建立预期。先比较键集合，避免遗漏整组数据。明确变更范围后，逐项解释变化和不变指标。基线变更必须随变更原因、复算依据及审核记录提交。

### 13.5 反向测试

| 场景 | 预期 |
| --- | --- |
| 未注册指标或未知版本 | 拒绝并指明缺失项 |
| 新旧依赖冲突 | 拒绝混用 |
| 未声明 Join、多路径、粒度不符 | 拒绝编译或要求明确关联 |
| 直接累加设备数、平均已汇总的比率 | 从明细去重或合并组件后重算 |
| 快照未就绪、区域超出授权 | 阻断执行 |
| DSL 注入 SQL、自报身份或超限 | 拒绝输入 |
| 计划篡改、跨用户复用、语义服务不可用 | 网关阶段拒绝执行，不回退到直连工具 |

<a id="chapter-14"></a>

## 十四、Git 与 CI 如何管理语义层

### 14.1 PR 质量检查

```mermaid
flowchart TD
    A[PR 或主分支推送] --> B[安装固定依赖]
    B --> C[PR 检查历史冻结文件]
    C --> D[Schema、引用、关系和字段校验]
    D --> E[双版本编译与基线验算]
    E --> F[异常请求、权限与兼容测试]
    F --> G[数仓、指标和团队回归]
    G --> H{通过}
    H -->|是| I[进入审核]
    H -->|否| J[退回修复]
```

[工作流](../../.github/workflows/semantic-ci.yml) 使用只读仓库权限与合成输入。PR 以目标提交读取 V4 版本锁，目标已包含 V5 时再验证 V5 锁。首次引入审查全部定义。主分支运行当前资产及回归检查。管理员需另行将对应检查设为合并必需项。

### 14.2 统一 CLI

在仓库根目录安装依赖后执行。metadata 生成候选元数据，manifest 输出候选锁。审核差异后再纳入版本控制。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r semantic/requirements.txt
python -B -m semantic.cli validate
python -B -m semantic.cli metadata
python -B -m semantic.cli catalog
python -B -m semantic.cli resolve 峰电量
python -B -m semantic.cli impact --metric energy.peak_energy_wh@2.0.0
python -B -m semantic.cli diff 1.0.0 2.0.0
python -B -m semantic.cli manifest > /tmp/energy-semantic-candidate.json
diff -u semantic/domains/energy/versions.lock.json /tmp/energy-semantic-candidate.json
python -B -m semantic.cli compile --file semantic/validations/query.yaml --engine maxcompute
python -B -m semantic.cli query --file semantic/validations/query.yaml
python -B -m semantic.cli query --release 1.0.0 --model energy_efficiency --metrics 设备数 峰段占比 配对率 --pt 20260402
python -B -m semantic.cli verify --domain energy --release 2.0.0
python -B -m semantic.cli verify
python -B -m unittest discover -s tests/semantic -v
```

### 14.3 合并条件

Schema、基线和原消费者回归都应通过。缺失依赖、循环、未经审核的冻结文件变化、非法关联、未处理的膨胀、非预期数值差异均应为零。拒绝用例必须按预期失败。生成文件与结构化源一致。平台原生编译、实际权限验证及生产发布另有环境要求。

<a id="chapter-15"></a>

## 十五、Codex 智能体团队如何协作

| 角色 | 职责与交付 |
| --- | --- |
| analyst | 维护业务语言、统计口径、歧义、输入与预期样例 |
| architect | 确认实体粒度、维度、关系、复用、版本兼容和本体 |
| engineer | 元数据提取、编译、SQL、工具、自检及后续服务实现 |
| quality | 独立算法复算、版本对账、拒绝测试、缺陷与复验 |
| operations | 运行身份、资源、部署、审计、发布与恢复 |
| 总控 | 任务分工、接口协调、授权核验、版本冻结与验收归档 |

研发角色按任务授权读写工程，业务查询 Agent 只使用允许的语义工具。业务查询身份不能编辑定义、修改基线、直接查询物理表或发布版本。后续可建立独立 semantic_query 运行身份。

```mermaid
flowchart TD
    A[业务申请] --> B[分析师确定口径]
    B --> C[架构师确认模型]
    C --> D[总控固定契约]
    D --> E[开发与自检]
    E --> F[独立验收]
    F -->|计算缺陷| E
    F -->|定义冲突| B
    F -->|通过| G[运维准备与审批]
    G --> H[发布、监控和消费者切换]
```

<a id="chapter-16"></a>

## 十六、建议的技术选型

| 模块 | 本期选择 | 扩展方向 |
| --- | --- | --- |
| 语义定义 | YAML，兼容 V4 JSON | 多域共享目录 |
| 结构校验 | PyYAML、JSON Schema、Python 跨文件检查 | 运行时类型模型 |
| 依赖和编译 | V4 依赖图、结构化算子、受控 SQL 模板 | 更多方言、SQL AST 和复杂关系规划 |
| 数据生产 | 现有 DataWorks 模板与 MaxCompute SQL | 实际 DEV 元数据和编译验证 |
| 本地验算 | SQLite、Decimal、unittest | 对照云端原生精度与性能 |
| 发布和协作 | Git、GitHub Actions、版本锁 | 审批记录和服务端审计库 |
| 意图检索 | 编码、名称及同义词精确解析 | 可增加语义相似度候选召回，仍需注册表确认 |
| 服务接口 | Python CLI | FastAPI、OpenAPI、MCP 及受控执行器 |

初期使用模块化 Python 工程。是否引入独立图库、向量检索或分布式服务，按对象规模、并发和治理要求评估。

<a id="chapter-17"></a>

## 十七、建设阶段与版本规划

| 版本 | 建设主题 | 当前状态 |
| --- | --- | --- |
| V1.0 | 单事实用电分析 | 已完成 |
| V2.0 | 多事实与运行效率 | 已完成 |
| V3.0 | 数仓模型与字段字典 | 已完成 |
| V3.1 | MaxCompute开发 | 已完成离线验收 |
| V3.2 | DataWorks调度集成 | 已完成离线验收 |
| V3.3 | 云端DEV集成 | 待开展 |
| V4.0 | 指标资产管理 | 已完成离线验收 |
| V4.1 | 指标多版本管理 | 已完成离线验收 |
| V4.2 | 指标表达式规范 | 基础算子并入 V5.1 |
| V4.3 | 指标发布治理 | 线上治理与 V5.4 协同 |
| V5.0 | 语义资产基础建设 | 离线验收通过 |
| V5.1 | 语义编译器 | 离线验收通过 |
| V5.2 | 语义验算与持续集成 | 本地验收通过，CI 已配置 |
| V5.3 | Semantic API与MCP | 待开展 |
| V5.4 | Agent强制访问和发布治理 | 待开展 |
| V5.5 | 本体导航与受控动作 | 待开展 |
| V6.0 | 跨域语义管理 | 长期规划 |

V4.2 的基本算子纳入 V5.1。V4.3 与 V5.4 共用消费绑定和发布回退流程。V5.0 先固定本体资产，V5.5 再提供对象导航和动作执行。

<a id="chapter-18"></a>

## 十八、第一阶段落地内容与验收条件

| 阶段 | 首期交付 | 验收条件 |
| --- | --- | --- |
| V5.0 | 通用规范，energy 域 L0–L3，14 份 Schema，2 个发布版本 | 22 张表，7 个实体，3 条关系，4 个维度，13 项指标和 15 份版本定义可追溯 |
| V5.1 | DSL、术语解析、版本与依赖、粒度和关联校验、物化表选择、双 SQL 方言、CLI | 可预览 MaxCompute SQL，可在 SQLite 执行并返回口径、计划、字段来源和批次 |
| V5.2 | 双版验算、时间边界、设备去重、比率、负向用例、版本锁、原始数据复算和 CI | 固定输入无非预期差异，异常按条件拒绝，历史版本受保护，保留独立验收证据 |

```bash
python -B -m semantic.cli query --domain energy --release 2.0.0 \
  --metrics energy.energy_wh energy.peak_share --dimensions energy.zone \
  --biz-day 2026-04-01 --pt 20260402 --engine sqlite
```

业务日 2026-04-01 在第二期快照下应得到 North 300 Wh、South 750 Wh，两区新峰段占比均为 1。详细结果、复验和未执行项见[设备能耗交付与独立验收](../../warehouse/energy/reports/v5.0-v5.2-delivery-and-acceptance.md)。

项目长期按四个部分独立维护。docs 管理通用规范，warehouse 生产物理资产，semantic 管理解释与受控查询，.codex 与 docs/codex-team 管理职责和证据。后续服务建设以这套可验算的查询入口为基础。
