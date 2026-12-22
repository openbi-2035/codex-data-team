# 设备能耗设计与交付报告

[案例运行入口](../README.md) · [模型](../model.md) · [字段字典](../dictionary.md) · [语义工程](../../../semantic/README.md)

按业务问题选择报告。文内目录树、状态和测试数量记录对应阶段，当前路径以本页和案例运行入口为准。

| 想了解的问题 | 完整文档 | 对照材料 |
| --- | --- | --- |
| 如何从需求确定事实、维度、键和 ETL | [V3 建模与 DataWorks 设计，十四章](design-and-dataworks.md) | [模型与总线矩阵](../model.md) |
| 如何核对 SQL、报表和异常结果 | [V3.1 交付与验收，九章](delivery-and-acceptance.md) | [验收记录](../../../docs/codex-team/tasks/general/meter-energy-v3/acceptance.md) |
| 如何编排节点、处理迟到和补数 | [V3.2 调度与验收，十章](v3.2-dataworks-scheduling.md) | [恢复手册](../maxcompute/scheduling/runbook.md) |
| 如何让同一指标的两个版本同时服务 | [V4.0–V4.1 指标管理，十章](v4.0-v4.1-metric-management.md) | [指标与依赖](../metrics/dictionary.md) |
| 如何选择查询路径并独立复算 | [V5.0–V5.2 交付与独立验收，十二章](v5.0-v5.2-delivery-and-acceptance.md) | [整体建设方案](../../../docs/semantic/overall-design.md) |

基础案例的 [V1 事件处理](../../../docs/codex-team/tasks/general/meter-energy-e2e/end-to-end-report.md) 与 [V2 多事实扩展](../../../docs/codex-team/tasks/general/meter-energy-v2/report.md) 保留在各自任务中。V3 设计稿的业务日分区是方案示例，实际 V3.1 及后续工程使用 pt 快照与 biz_day 业务日。V5 报告按交付时点记录本地验收，后续主分支首次 [Semantic CI 运行](https://github.com/openbi-2035/codex-data-team/actions/runs/51050915017) 已通过。
