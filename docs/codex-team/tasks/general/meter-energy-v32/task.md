# meter-energy-v32 · DataWorks 调度集成

2026-12-22，L3，契约 4，交付 energy-v3.2。用户要求在本仓库落地节点、参数、依赖 DAG、增量控制及补数重跑。仅离线使用 V3.1 工程、[V2 合成输入](../meter-energy-v2/inputs/)与官方公开文档，无云端访问、发布或实际补数。面向开发、运维和设施调度员。总控负责配置、编译、测试、文档与任务状态，engineer 负责增量 SQL，quality 完成独立验收。

按 V3.1 统一设备、事件最高版本、运行片段去重、UTC+8 和历史归属契约执行。pt 使用调度参数 bizdate。上游仍提供完整快照，比较两版有效明细，重算变更前后业务日的时段并复用其余日期。范围补数必须覆盖全部变化。校验 DAG、异常阻断、失败恢复、重放、快照隔离和全量一致性。实际 DataWorks 环境与 MaxCompute 编译留待 V3.3。

## 交付

[配置与 DAG](../../../../../warehouse/energy/maxcompute/scheduling/README.md) · [运行手册](../../../../../warehouse/energy/maxcompute/scheduling/runbook.md) · [编译器](../../../../../tools/energy/schedule.py) · [回归](../../../../../tests/energy/verify_schedule.py) · [验收](acceptance.md)

总控 14:29 读取上游契约并分派增量实现，14:30 收到[工程师报告](roles/engineer.md)，整合 SQL 与配置，14:38 交独立复核。来源为本仓库 d37e0c4 中 V3.1 模型和合成输入，2026-12-22 按表结构、SQL 和全量对照核实。外部资料仅查阅官方语法及规范，来源见配置说明。部署需补齐绑定并验证实例行为。
