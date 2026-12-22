# V4.0 与 V4.1 验收记录

2026-12-22，契约 5，energy-v4.1。验收对象见[任务卡](task.md)。工程师与总控自检、独立验收分开记录。

| 范围 | 方法与证据 | 结果 |
| --- | --- | --- |
| 资产登记 | [目录](../../../../../warehouse/energy/metrics/dictionary.md)、[清单差异](evidence/diff.json)、[影响分析](evidence/impact.json) | 13 项、15 个版本、3 份清单及绑定，区域清单仅两项变化 |
| SQL 开发 | [工程师报告](roles/engineer.md) | 新表覆盖、原服务兼容和异常注入通过 |
| 总控集成 | [逐项日志](evidence/tests.txt)、[两快照对账](evidence/compare.csv) | 首批 6 个键、增量后 7 个键。新增峰段覆盖 300 Wh，日区、日全区、全期各有一行变化，其他 11 项差异均为 0 |
| 独立复算 | [quality 报告](roles/quality.md) | 原始合成输入与两版最终快照符合预期。V41-Q01 修复并复验通过 |
| 平台 | MaxCompute 原生编译、DEV、线上双跑、实际 BI 切换 | 未执行 |

本地使用 SQLite 适配分区覆盖与日期函数，DECIMAL 转 REAL。验收覆盖合成样例、峰段边界、空值、回退与重跑。大数精度、真实批次成本和平台调度留待环境验证。
