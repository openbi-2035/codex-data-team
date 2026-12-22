# 数仓参考案例

[项目首页](../README.md) · [通用架构](../docs/architecture/README.md) · [数据契约模板](../docs/architecture/contract.md)

| 案例 | 适用场景 | 入口 |
| --- | --- | --- |
| 设备能耗 | 从合成数据复现历史归属、多事实聚合、快照增量与补数 | [版本与运行命令](energy/README.md) · [语义查询](../semantic/README.md) · [指标版本](energy/metrics/README.md) · [模型](energy/model.md) · [MaxCompute](energy/maxcompute/README.md) · [DataWorks](energy/maxcompute/scheduling/README.md) |
| 日达标率 | 对照字段契约，复算事件时间更正前后的分组指标 | [契约与预期结果](inspection.md) |
| 建模边界 | 检查去重、可加性、历史关联和删除重放 | [输入与预期](checks.md) |

案例按业务域维护。设备能耗的设计文档与交付报告位于 `energy/`，平台实现位于 `energy/maxcompute/`。原始输入与验收证据按版本保留在[任务目录](../docs/codex-team/tasks/README.md)。
