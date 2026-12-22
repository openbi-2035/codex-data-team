# codex-data-team · 从零搭建通用数仓与智能体协作团队

从一张需要交付的报表开始，先约定每行数据的含义和验收样例，再设计事实与维度、开发加工任务、发布指标，最后让智能体按已确认的口径查询。这个仓库提供可复用的设计模板、五个 Codex 专业角色，以及一套能在本地运行的完整数仓案例。

**[从零搭建指南](docs/README.md)** · [数仓架构](docs/architecture/README.md) · [智能体协作](docs/codex-team/README.md) · [语义层](docs/semantic/README.md) · [运行案例](warehouse/energy/README.md)

## 选择起点

| 我想做什么 | 从哪里开始 | 完成后得到什么 |
| --- | --- | --- |
| 第一次接触数仓 | [跟着一张日报完成设计](docs/README.md) | 一份有样例、有预期值的数据契约 |
| 给团队配置 Codex | [角色与调度](docs/codex-team/README.md) | 可以分工、交接、复验的任务流程 |
| 运行现成工程 | [设备能耗案例](warehouse/energy/README.md) | 从合成输入到报表、重跑和版本对账 |
| 让智能体按统一口径取数 | [语义查询快速开始](semantic/README.md) | 带口径版本、SQL、来源和结果的查询计划 |

## 先在本地跑通一条数据链路

需要 Git 和 Python 3.11 或更高版本。已在仓库根目录时，从第三行开始。以下测试只用标准库与 SQLite，数据来自仓库内的合成样例。

```sh
git clone https://github.com/openbi-2035/codex-data-team.git
cd codex-data-team
python3 -B tests/energy/verify.py
python3 -B tools/codex-team/validate_agents.py
```

第一条 Python 命令装载数据、执行适配后的建表和加工 SQL、比较报表与基线。预期看到 `Ran 6 tests` 和 `OK`。第二条列出五个角色及文件访问模式，供核对本地配置。接着可以[执行第一条业务查询](semantic/README.md)或[新建自己的任务](docs/README.md#first-task)。

## 数仓如何从需求走到交付

```mermaid
flowchart LR
    S[业务系统或文件] --> O[ODS 来源记录]
    O --> D[DIM 一致性维度]
    O --> F[DWD 业务事实]
    D --> F
    F --> W[DWS 公共度量]
    W --> A[ADS 消费接口]
    W --> Q[语义层]
    A --> Q
    A --> B[报表与应用]
    Q --> C[受控查询]
```

ODS 保留输入和批次，DIM 记录实体与历史归属，DWD 固定业务事件粒度，DWS 保留可复用的计算组件，ADS 面向消费者交付。语义层按版本和查询粒度选择已有结果或重新聚合。新项目可根据数据量和复用需求选择表、视图或服务。

| 步骤 | 先回答的问题 | 交付与检查 |
| --- | --- | --- |
| 1. 明确需求 | 谁用、何时用、一行代表什么 | [任务卡](docs/codex-team/task-template.md)记录消费者、范围、环境和授权 |
| 2. 约定口径 | 什么算一次，如何去重、跨期和分组 | [数据契约](docs/architecture/contract.md)写明字段、单位、边界及预期值 |
| 3. 设计模型 | 哪些事实能合并，历史属性按何时匹配 | [维度总线矩阵](docs/architecture/modeling.md)标明键、粒度和基数 |
| 4. 接入与加工 | 首批全量怎样切到增量，撤销如何传播 | [集成与对账](docs/architecture/integration.md)验证重放和迟到更正 |
| 5. 发布指标 | 哪些度量可相加，旧报表如何兼容 | [指标版本](docs/architecture/metric-versioning.md)和[语义模型](docs/semantic/README.md)固定依赖 |
| 6. 验收与恢复 | 谁独立复算，异常时如何回退 | [治理](docs/architecture/governance.md)和[恢复](docs/architecture/operations.md)记录差异、可见范围及恢复点 |

## 智能体如何协作

总控维护任务卡、版本和文件分工。**analyst** 给出指标及手算预期，**architect** 确认模型和字段，**engineer** 按契约开发并自检，**quality** 从原始输入独立复算，**operations** 核对依赖、发布和恢复条件。当前[角色配置](.codex/config.toml)允许最多两名专业角色并行，按任务选择参与者。

在 Codex 中打开仓库，可以从下面这项离线练习开始。

```text
请阅读 AGENTS.md 和 docs/README.md，使用仓库内的日达标率合成样例。
请 analyst 复算事件更正前后的分组结果，architect 核对事实粒度和历史区间。
总控汇总两份结论，列出如果只看总达标率会漏掉的错误和验收方法。
本次只读，不修改文件，不连接外部平台。
```

核对[样例答案](warehouse/inspection.md)时，注意总体达标率可以保持不变，分组归属却已经改变。实际研发按[调度规则](docs/codex-team/dispatch-rules.md)交接版本和证据，业务查询的访问权限独立配置。

## 文件放在哪里

| 目录 | 维护内容 |
| --- | --- |
| [docs/](docs/README.md) | 从零搭建指南、数仓设计规范、智能体协作与语义层方案 |
| [warehouse/](warehouse/README.md) | 按业务域组织的模型、指标注册表、物理 SQL、调度与交付报告 |
| [semantic/](semantic/README.md) | 语义资产、版本锁、编译器、CLI 和验算基线 |
| [tests/](tests/) · [tools/](tools/) | 离线测试、调度配置生成、指标和团队校验工具 |
| [AGENTS.md](AGENTS.md) · [.codex/](.codex/) | 协作规则、权限边界和角色配置 |
| [GitHub Actions](.github/workflows/semantic-ci.yml) · [任务索引](docs/codex-team/tasks/README.md) | 持续集成、版本交接与历次验收证据 |

**运行范围**　本地案例能生成 MaxCompute SQL、验证 DataWorks 调度模板并执行 SQLite 查询。接入实际工作空间、发布调度、补数或开通访问前，需另行确认项目、环境和授权。业务 Agent 的 MCP 网关与凭证隔离见[后续建设方案](docs/semantic/overall-design.md#chapter-11)。
