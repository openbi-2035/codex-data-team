# codex-data-team · 通用数仓架构与智能体协作

本项目为数仓设计、开发、验收和运维人员提供通用建模规范、数据契约模板、Codex 协作流程和可运行的离线案例。接入新业务域时，先明确消费者需要的结果和每行数据的含义，再确定维度、指标、更新方式与验收条件。

[数仓架构](docs/architecture/README.md) · [数据契约模板](docs/architecture/contract.md) · [参考案例](docs/examples/README.md) · [团队协作](docs/codex-team/README.md) · [任务索引](docs/codex-team/tasks/README.md)

## 快速开始

在仓库根目录使用 Python 3.11 或更高版本运行。示例只依赖标准库和 Python 自带的 SQLite。

```sh
python3 -B tools/codex-team/validate_agents.py
python3 -B tools/codex-team/validate_task.py
python3 -B tools/codex-team/build_task_index.py --check
python3 -B tools/codex-team/test_integration.py
python3 -B tests/energy/verify_schedule.py
```

## 项目结构

```text
codex-data-team/
├── README.md                     项目介绍与运行入口
├── AGENTS.md                     项目规则
├── .codex/                       角色配置与并发设置
├── docs/
│   ├── architecture/             总体架构与数据契约模板
│   ├── modeling/                 业务域与数据建模
│   ├── metrics/                  指标体系
│   ├── integration/              数据集成与对账
│   ├── governance/               数据治理与服务变更
│   ├── operations/               调度、重放与恢复
│   ├── platforms/                物理设计与平台适配
│   ├── examples/                 合成契约与案例导航
│   └── codex-team/               协作流程、任务记录与验收证据
├── warehouse/energy/maxcompute/  设备能耗 DDL、ETL 与对账
├── tests/energy/                 V3 离线 SQL 验证
├── tools/energy/                 DataWorks FlowSpec 模板生成
└── tools/codex-team/             配置校验、任务索引与集成测试
```

## 通用数仓架构

```mermaid
flowchart LR
    S[业务系统、文件、消息或接口] --> I[全量、增量或变更数据捕获]
    I --> O[ODS 贴源层]
    O --> D[DIM 一致性维度层]
    O --> F[DWD 明细层]
    D --> F
    F --> W[DWS 公共汇总层]
    D --> W
    W --> A[ADS 应用层]
    D --> A
    A --> C[报表、数据服务与业务应用]
```

ODS 保存来源记录和接入边界。DWD 按业务过程记录事实，DIM 提供统一标识与历史归属。DWS 保留可复用的度量和计算组件，ADS 按消费粒度输出结果。各层可映射到已有表、视图或服务，是否物化取决于复用需求、刷新时效与重算成本。

| 设计文档 | 主要内容 |
| --- | --- |
| [总体架构](docs/architecture/README.md) | 分层职责、数据流、资产复用、设计验收 |
| [数据契约模板](docs/architecture/contract.md) | 资产归属、字段映射、关联基数、更新规则与版本兼容 |
| [业务域与数据建模](docs/modeling/README.md) | 过程与维度总线矩阵、四类事实模型、历史维度与多对多关系 |
| [指标体系](docs/metrics/README.md) | 原子指标、派生指标、复合指标、可加性与边界样例 |
| [数据集成](docs/integration/README.md) | 快照与增量衔接、变更顺序、删除传播和对账 |
| [数据治理](docs/governance/README.md) | 字段血缘、质量检查、访问控制、生命周期与接口迁移 |
| [调度与恢复](docs/operations/README.md) | 就绪条件、幂等重放、迟到修正、恢复点与恢复时限 |
| [平台适配](docs/platforms/README.md) | 分区、索引、数据分布、流式计算、性能与成本比较 |

## 架构设计与团队协作

架构文档按专题维护通用设计方法。业务域负责人随资产维护正式契约，记录具体字段、口径、环境和服务要求。协作文档维护分工和流程，任务记录引用实际交付路径与版本。

| 专业角色 | 主要职责 | 交付内容 |
| --- | --- | --- |
| analyst | 业务与指标分析 | 统计口径、指标定义、边界样例 |
| architect | 数仓架构设计 | 资产复用决策、模型设计、字段级契约 |
| engineer | 数据开发 | SQL、ETL、运行参数和自检结果 |
| quality | 独立验收 | 被验版本、差异、缺陷与复验结论 |
| operations | 数据运维 | 环境依赖、运行条件、恢复与发布准备 |

总控按[协作与验收方案](docs/codex-team/agent-improvement-plan.md)拆分任务、协调依赖并整合交付。当前配置允许最多两名专业角色同时运行，专业角色不继续委派。

## 参考案例

### 日达标率与历史归属

[合成契约示例](docs/examples/README.md)中，设备在 12:00 从 A 组迁入 B 组。一条达标事件的发生时间由 11:59 更正为 12:00。按左闭右开的有效区间，更正后的事件归入 B 组。

| 设计预期 | A 组达标数 / 检验数 | B 组达标数 / 检验数 | 总体达标率 |
| --- | --- | --- | --- |
| 初始数据 | 1/2 | 9/10 | 10/12，83.33% |
| 时间更正后 | 0/1 | 10/11 | 10/12，83.33% |
| 重放更正批次 | 0/1 | 10/11 | 10/12，83.33% |

总体达标率保持不变。核对分组计数才能发现归属错误。更多复算条件见[建模边界样例](docs/examples/checks.md)。

### 设备能耗数仓

[V3.2 完整交付报告](docs/examples/energy/v3.2-dataworks-scheduling.md) · [V3.2 DataWorks 调度集成](warehouse/energy/maxcompute/scheduling/README.md) · [补数与故障恢复](warehouse/energy/maxcompute/scheduling/runbook.md) · [验收记录](docs/codex-team/tasks/general/meter-energy-v32/acceptance.md)

V3.2 支持手动全量、指定基线增量、范围补数和日调度模板。运行 `python3 -B tools/energy/schedule.py warehouse/energy/maxcompute/scheduling/profiles/incremental.json --daily` 查看日调度依赖与参数。

[V3.0 模型与字典](docs/examples/energy/README.md) · [V3.1 MaxCompute SQL 与 DataWorks 试跑说明](warehouse/energy/maxcompute/README.md)

V3 使用 V2 的四份合成输入，按快照重建 16 张表。运行 `python3 -B tests/energy/verify.py` 可在 SQLite 适配层核对区域日报、设备日报、异常明细、重放和输入质量。

| 案例 | 验证内容 | 入口 |
| --- | --- | --- |
| V1 分区用电日报 | 事件版本、历史区位、跨日更正、幂等和重建 | [完整报告](docs/codex-team/tasks/general/meter-energy-e2e/end-to-end-report.md) · [设计](docs/codex-team/tasks/general/meter-energy-e2e/design.md) |
| V2 多事实表扩展 | 电量与运行时长对齐、比率、模型迁移、百万级局部重算 | [完整报告](docs/codex-team/tasks/general/meter-energy-v2/report.md) · [日报](docs/codex-team/tasks/general/meter-energy-v2/evidence/v2.csv) |

```sh
python3 -B docs/codex-team/tasks/general/meter-energy-e2e/src/verify.py
python3 -B docs/codex-team/tasks/general/meter-energy-v2/src/migrate.py
python3 -B docs/codex-team/tasks/general/meter-energy-v2/src/scale.py --repeats 1
```

最后一条命令在系统临时目录创建百万级 SQLite 数据库，退出后清理。V2 迁移测试需要仓库中的 V1 目录。示例报告保留原始测量值，复跑时优先核对数据摘要与双向差集。

## 使用模板开展新任务

1. 在项目根目录中使用 Codex，先查看[公共规则](AGENTS.md)、[角色注册](.codex/config.toml)和[团队文档](docs/codex-team/README.md)。分析、架构、验收和运维角色只读，开发角色可写工作区。
2. 在 `docs/codex-team/tasks/general/` 下新建独立任务目录，将[任务卡](docs/codex-team/task-template.md)复制为 `task.md`，填写本次数据来源、环境、授权和验收条件。
3. 按[调度规则](docs/codex-team/dispatch-rules.md)选择角色。跨专业或多阶段任务按[状态结构](docs/codex-team/task-state.schema.json)维护 `state.json`，使用[交接模板](docs/codex-team/handoff-template.md)记录证据和版本，完成后归档 `acceptance.md`。
4. 执行 `python3 -B tools/codex-team/build_task_index.py` 更新[通用任务索引](docs/codex-team/tasks/README.md)，再运行快速开始中的检查命令。

模板附带的角色报告和验收记录仅用于示范。新任务独立确定业务定义和权限。共享前请检查输入、日志与导出文件，移除凭证、个人信息、内部地址和未授权数据。

## 版本与验收记录

2026-12-21，`architecture-v1` 完成架构与协作文档拆分。以下结果对应当次交付。

| 验证范围 | 结果 |
| --- | --- |
| 独立静态审查 | 文档职责、入口与日达标率样例复算通过 |
| 配置与任务管理 | 五个专业角色配置、五项任务状态和索引检查通过 |
| 离线回归 | 5 项集成测试全部通过，设备能耗 V1 验证和 V2 迁移程序正常退出 |
| 性能与外部环境 | 当次未重跑百万级性能基准，实际数仓查询、开发环境运行和生产双跑不适用 |

[任务卡](docs/codex-team/tasks/general/warehouse-architecture-v1/task.md) · [任务状态](docs/codex-team/tasks/general/warehouse-architecture-v1/state.json) · [验收记录](docs/codex-team/tasks/general/warehouse-architecture-v1/acceptance.md)
