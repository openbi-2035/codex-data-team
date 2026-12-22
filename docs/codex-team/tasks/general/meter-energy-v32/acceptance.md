# energy-v3.2 调度集成验收

2026-12-22，契约 4，交付与被验版本 energy-v3.2。[任务卡](task.md) · [增量开发](roles/engineer.md) · [独立验收及缺陷复验](roles/quality.md)

## 总控自检

| 检查 | 方法及结果 | 状态 |
| --- | --- | --- |
| 节点配置 | 按[说明](../../../../../warehouse/energy/maxcompute/scheduling/README.md)在临时目录生成四套 FlowSpec，检查内嵌 SQL 与拆分文件一致。全量 25 节点含 11 项阻断检查，日增量、手动增量、补数各 30 节点含 14 项阻断检查 | 通过 |
| 依赖 | [日调度编译清单](evidence/daily.txt)列出同周期依赖和引用参数。日调度另有五个外部输入和一条跨周期依赖。验证环路、参数错误和非法日期会被拒绝 | 通过 |
| 增量控制 | [变化行](evidence/event_change.csv)与[日期集合](evidence/affected_date.csv)显示首批到两批影响两日，第三批无变更时强制补 04-02 一日 | 通过 |
| 数据结果 | [三批就绪记录](evidence/batch.csv)和[逐日区差异](evidence/reconcile.csv)来自 SQLite 本地适配。11 行对账的事件数、电量、峰段差异均为零，日增量与补数的 4 张 DWS、3 张 ADS 逐行对照 V3.1 全量一致 | 通过 |
| 失败恢复 | [调度测试](../../../../../tests/energy/verify_schedule.py)覆盖提交前中断、重新覆盖未完成分区、已验收拒绝重写、丢失删除记录、基线损坏、时长及区位修正、全删和无变化。11 项通过 | 通过 |
| 仓库回归 | V3.1 原有 6 项、团队集成 5 项，配置、任务状态、索引与本地引用检查 | 通过 |
| 实际环境 | DataWorks 工作流导入、调度实例、MaxCompute 编译与运行、实际失败恢复和资源性能 | 未执行 |
| 生产切换 | 无生产变更 | 不适用 |

本地测试从编译的 FlowSpec 解析同周期关系，代入固定合成日期，使用 SQLite 适配函数执行门禁与写入。跨周期引用做静态检查，前序 READY 用实际控制表检验。V32-Q01 修复后独立复验通过。V3.3 的实际环境验证范围见[运行手册](../../../../../warehouse/energy/maxcompute/scheduling/runbook.md)。
