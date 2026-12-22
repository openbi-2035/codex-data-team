# V3.2 初始化、补数与重跑

[配置和参数](README.md) · [V3.1 接口](../README.md) · [离线测试](../../../../tests/energy/verify_schedule.py)

## 开发环境准备

1. 核对目标工作空间、项目、数据源、资源组、负责人、可写分区、时区和授权。核对五张控制表及 V3.1 的 16 张表。先检查目标 pt 没有 READY，保证上游和后续任务使用同一批输入，已验收分区包括源表均冻结。
2. 用 `python3 -B tests/energy/fixture.py --first-batch` 生成首批四表装载 SQL。运行时指定 bizdate=20260401，电量只用首批 8 条，运行时长仍用全部 10 条。手动 full 生成首个 READY。首批预期合计 1550 Wh。
3. 使用 `python3 -B tests/energy/fixture.py` 生成两批共 13 条电量的完整快照，指定 bizdate=20260402。用手动 incremental 或日工作流二选一。日工作流需由上游在四张表就绪后提供独立清单。以下是当期样例，列顺序与 control/ddl.sql 一致。

```sql
INSERT OVERWRITE TABLE ctl_energy_input PARTITION (pt='${bizdate}')
SELECT 'energy_02', 2, 3, 13, 10;
```

4. 启用周期前核对上一周期 ready 实例。首个周期如无前序调度实例，先在隔离 DEV 验证平台的首周期依赖处理，必要时首轮只去掉跨周期调度边，保留 baseline 的数据检查，完成后恢复跨周期依赖。手动成功记录与周期调度实例分别核对。
5. 用 [15_v2_export.sql](../reconciliation/15_v2_export.sql) 对照 [V2 预期](../../../../docs/codex-team/tasks/general/meter-energy-v2/inputs/expected.csv)。全期 1850 Wh，峰段 950 Wh，正秒时段 4/7。检查 READY、三个 ADS 输出、四行异常、每个日区差异为零。消费者先读取指定 pt 的唯一 READY，再固定该 pt 读取三份结果。

## 补数

案例参数文件为 [backfill.json](profiles/backfill.json)。用未使用的 20260403 作目标分区，仍装载两批完整输入。基线 20260402 已验收。窗口为 2026-04-02 至 2026-04-02。即使无变化也强制重算 4 月 2 日，4 月 1 日从前序复制。

- 以 20260401 为基线补两批结果时，G1/d 从 4 月 1 日的 500 Wh 改为 4 月 2 日的 600 Wh。只补 4 月 2 日会被 window_check 拦截。查询下面的变更范围后，将窗口扩大到两日，按完整流程重跑。
- 同一批次中其他时段、历史区位或片段也有变化时，窗口覆盖所有 OLD、NEW 日期。没有事实的日期不产生占位结果。新增迟到记录时用新快照和对应清单，按旧业务日补数。
- 需要恢复多个快照时按 pt 升序逐批运行，每次确认前序已验收，先在隔离目标重建。修正历史分区不会自动更新后续快照。若只需最新修正视图，直接以最近可信基线和最新完整输入生成新 pt。输入不足、漏掉旧版本或找不到可信基线时停止增量，补齐可信输入后从 full 开始。

```sql
SELECT fact_type, change_side, biz_day, COUNT(*) AS changed_rows
FROM ctl_energy_event_change
WHERE pt='${bizdate}'
GROUP BY fact_type, change_side, biz_day;

SELECT biz_day, zone_code, event_diff, wh_diff, peak_diff
FROM ctl_energy_reconcile
WHERE pt='${bizdate}';

SELECT batch_id, run_mode, prev_pt, window_start, window_end, status_code
FROM ctl_energy_batch
WHERE pt='${bizdate}';
```

## 失败与恢复

| 现场 | 处置 | 复核 |
| --- | --- | --- |
| 清单缺失或条数不符 | 停在入口，核实四个上游输出、批次和原始清单，按授权补齐 | 不用目标表实测条数覆盖预期 |
| 同版冲突、历史漏联或片段越界 | 运行原始异常查询，按来源键核实版本和归属，修复后重新装载 | 保留原输入和异常证据 |
| 计算中断，尚无 READY | 停止同 pt 并发实例。确认输入、代码、参数和基线冻结，从 open_batch 重跑整条链路 | 未完成的中间表可存在，消费者保持上一版 |
| 运行超时或最后一步返回不明 | 先查 ctl_energy_batch 和平台实例，核对批次、模式、窗口、分区及差异 | READY 且一致时复用结果。已验收目标从入口重复执行会被拒绝 |
| 已验收后发现错误 | 停止受影响下游，按授权将消费者切回上一可信 pt，核对导出，另建新 pt 重算 | 验证三张 ADS 与回退版本，不覆盖旧 READY |

READY 是完成标志。静态分区覆盖没有跨表事务，入口检查也没有排他锁。运行方需在上游装载前按目标 pt 串行互斥，禁止跳过入口单独覆盖已验收节点。失败后保留实例 ID、输入清单、代码版本、异常节点、受影响日期和复核结果。生产补数、回退和重跑均需另行明确对象与授权。

V3.3 在隔离 DEV 逐项核实 FlowSpec 与工作流版本、外部依赖真实输出名、参数解析、分区裁剪、同表不同分区读写、日期与精度、FAILIF 报错和下游阻断、失败恢复、跨周期首日与补数实例。记录运行时间、扫描量与恢复耗时后再确定生产时效和资源配置。
