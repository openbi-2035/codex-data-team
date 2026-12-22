# 通用数仓任务记录

[通用任务卡](../task-template.md) · [状态结构](../task-state.schema.json) · [结构化索引](task-index.json)

每项任务在 `general/<task-id>/` 独立维护。索引仅收录该范围内的任务卡。按任务 ID 读取当前阶段、交付和证据。目录由工具生成。

<!-- task-index:start -->

| 任务与入口 | 状态 | 当前阶段 | 阻塞项 | 下一步 |
| --- | --- | --- | --- | --- |
| [example-layout](general/example-layout/task.md) | completed | 案例目录与项目入口已分离 |  | 新增案例时更新案例目录 |
| [meter-energy-e2e](general/meter-energy-e2e/task.md) | completed | 本地独立验收通过 |  | 口径或实现变化后复验 |
| [meter-energy-v2](general/meter-energy-v2/task.md) | completed | 离线独立验收通过 |  | 变更契约或实现后复验 |
| [meter-energy-v3](general/meter-energy-v3/task.md) | completed | V3.0 建模与 V3.1 离线验收完成 |  | 后续按授权开展调度集成和云端 DEV 验证 |
| [meter-energy-v32](general/meter-energy-v32/task.md) | completed | V3.2 调度集成离线验收通过 |  | V3.3 按授权核实 DEV 绑定及实际工作流行为 |
| [meter-energy-v4](general/meter-energy-v4/task.md) | completed | 指标资产及双版本离线验收通过 |  | 实际环境接入时验证双版本计算与消费切换 |
| [meter-energy-v5](general/meter-energy-v5/task.md) | completed | 语义资产、编译与离线验算通过 |  | 托管 CI 与目标环境验证按授权开展 |
| [project-onboarding](general/project-onboarding/task.md) | completed | 首页、搭建指南、目录迁移与本地回归完成 |  | 按变更同步专题与案例入口 |
| [warehouse-agent-rules](general/warehouse-agent-rules/task.md) | completed | 规则验收完成 |  | 角色变更时重跑配置校验 |
| [warehouse-architecture-v1](general/warehouse-architecture-v1/task.md) | completed | 文档独立复核与离线回归通过 |  | 设计或入口变更后复验相关范围 |
| [warehouse-records-v1](general/warehouse-records-v1/task.md) | completed | 本地自检完成 |  | 按新任务独立登记 |

<!-- task-index:end -->
