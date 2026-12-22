# Codex 数据团队

[项目入口](../../README.md) · [项目规则](../../AGENTS.md)

数仓设计见[架构入口](../architecture/README.md)。本目录维护协作流程、工具说明和历次任务证据。

## 第一次协作

先按[从零搭建指南](../README.md)完成一张任务卡。总控按依赖安排工作，最多两名专业角色同时参与。简单任务可由总控直接处理。

```mermaid
flowchart LR
    T[总控登记任务] --> A[analyst 复算样例]
    T --> B[architect 核对字段与粒度]
    A --> C[总控确认契约]
    B --> C
    C --> D[engineer 开发和自检]
    D --> Q[quality 独立复算]
    Q -->|发现差异| C
    Q -->|通过| O[operations 核对运行和恢复]
    O --> H[总控归档验收证据]
```

需要查阅真实交接时，可从 [V5 任务卡](tasks/general/meter-energy-v5/task.md)依次进入[开发自检](tasks/general/meter-energy-v5/roles/engineer.md)、[独立复验](tasks/general/meter-energy-v5/roles/quality.md)和[最终验收](tasks/general/meter-energy-v5/acceptance.md)。

## 工作文档

| 文档 | 用途 |
| --- | --- |
| [团队规划](2026-10-19-team-plan.md) | 当前角色、配置、协作流程与交付标准 |
| [智能体协作与验收方案](agent-improvement-plan.md) | 审查分工、任务状态、角色交接与验收 |
| [调度规则](dispatch-rules.md) · [交接模板](handoff-template.md) | 角色选择、依赖与验收范围 |
| [状态结构](task-state.schema.json) · [验证入口](evaluation/README.md) | 任务恢复、合成案例和回归 |
| [任务卡模板](task-template.md) | 明确目标、业务域、范围、负责人和验收条件 |
| [任务记录](tasks/README.md) | 通用数仓任务、状态和交付记录 |

指标变更按[指标变更审核与交接](metric-review.md)执行，保留原服务、版本对账和消费迁移记录。

## 五个专业角色

角色注册与并发参数见 [.codex/config.toml](../../.codex/config.toml)，角色指令见各配置文件。当前配置允许最多两个专业角色同时运行，角色不继续委派。

| 角色 | 配置 | 配置的文件访问模式 | 职责 |
| --- | --- | --- | --- |
| analyst | [analyst.toml](../../.codex/agents/analyst.toml) | read-only | 业务过程、指标口径与边界样例 |
| architect | [architect.toml](../../.codex/agents/architect.toml) | read-only | 资产复用、模型契约与字段证据 |
| engineer | [engineer.toml](../../.codex/agents/engineer.toml) | workspace-write | 按任务分配路径实现并自检 |
| quality | [quality.toml](../../.codex/agents/quality.toml) | read-only | 独立审查需求、实现与验证证据 |
| operations | [operations.toml](../../.codex/agents/operations.toml) | read-only | 环境、依赖与运行交接准备 |

配置只说明角色指令和文件访问模式，不代表角色已运行、连接可用或拥有外部系统权限。任务范围和操作授权遵循 AGENTS.md 与任务卡。

## 本地操作

在仓库根目录使用 Python 3.11+。新建通用任务使用 `docs/codex-team/tasks/general/<task-id>/task.md`。创建 L2、L3 任务时按[任务卡](task-template.md)和[状态结构](task-state.schema.json)填写，结构示例见[协作方案](agent-improvement-plan.md)第 5 节。角色报告路径相对任务目录填写，未参与角色可省略。角色可用 depends_on 列出前置角色，按角色整体完成后才可进入的依赖填写。quality 完成交付时在顶层填写 artifact_version 和 reviewed_version，二者需对应同一交付版本。完成的 L2、L3 任务需附 acceptance.md。

```sh
python3 -B tools/codex-team/validate_agents.py
python3 -B tools/codex-team/validate_task.py
python3 -B tools/codex-team/build_task_index.py
python3 -B tools/codex-team/build_task_index.py --check
python3 -B tools/codex-team/test_integration.py
```

索引生成只更新 tasks/README.md 标记区与 task-index.json，检查模式只读。恢复指定任务使用 `validate_task.py --resume 任务ID`。状态校验按当前 Schema 所用字段、必填项、类型和枚举检查，并核对交付、阻塞与完成状态。索引、校验和恢复仅扫描 tasks/general 下带 task.md 的任务目录。可选的 `validate_agents.py --runtime` 通过本机 Codex app-server 读取生效配置，输出限于角色和并发参数。
