# V3.1 · DataWorks 与 MaxCompute 开发说明

[模型与键](../../../docs/examples/energy/model.md) · [字典](../../../docs/examples/energy/dictionary.md) · [本地测试](../../../tests/energy/verify.py)

本目录提供 ODPS SQL 节点源文件。以完整合成快照重建一次两日结果，便于对照增量实现。未绑定任何工作空间。仅在明确授权的隔离开发项目内试跑，检查同名表结构与分区，已有表的结构差异不会由 IF NOT EXISTS 修复。

后续版本见 [V3.2 调度集成](scheduling/README.md) 与 [补数重跑](scheduling/runbook.md)。以下步骤用于独立复现 V3.1 全量基线。

## 试跑顺序

1. 在 DataWorks 选择已关联目标 MaxCompute 开发项目的 ODPS SQL 节点，核实计算资源、读写权限、类型版本与 DECIMAL 2.0 支持。按顺序建表 [01](ddl/01_source.sql)、[02](ddl/02_serving.sql)。多条 DDL 可逐条执行。核对列顺序，静态分区列不出现在数据投影中。
2. 在仓库根目录运行 `python3 -B tests/energy/fixture.py`。将标准输出的四条样例 INSERT 分别作为装载语句，保留重复投递。全部节点配置 `bizdate=$bizdate`，SQL 使用 `pt='${bizdate}'`。手动试跑可指定 `20260402`（yyyyMMdd）。分区值标识快照日期，分区内的 `biz_day` 可覆盖多个业务日。重跑将覆盖此分区。装载输入由同一版本清单提供，禁止混用历史快照。
3. 对 [00_snapshot](dqc/00_snapshot.sql) 另配置 assets_rows=2、zones_v2_rows=3、events_rows=13、runtime_rows=10。行数取自独立来源清单。缺批、文件缺失或冲突先停止。同样的行数仍需核对来源版本。
4. 按下表执行，每个 [ETL](etl/) 文件对应一个 ODPS SQL 节点。[DQC](dqc/) 文件为异常查询，**查询报错或返回任意行均停止后续加工**。在开发阶段逐项查看结果，调度接入时需配置阻断规则，仅配置 SQL 节点成功依赖无法拦截非空结果。
5. 全部核对通过后，消费者固定同一验收快照。保留上一可用分区。失败时维持旧快照可见，修复输入后从装载重建新分区。单个 INSERT 只覆盖本表分区，多表间需要独立控制可见版本。不要并发覆盖同一快照。

| 顺序 | 检查与加工 | 验收要求 |
| --- | --- | --- |
| 00–02 | 00 核对行数，01 检查后加工映射，02 检查后加工历史 | UTC 格式、日历、时段、映射、区间、保留值合法 |
| 03–05 | 每个同号 DQC 先于 ETL | 事件同版无冲突、有效记录匹配唯一区位、片段去重后不超过 900 秒 |
| 06–08 | 06 与 07 可并行，08 先检查两侧粒度再关联 | 同一资产时段不重复，运行秒数合法 |
| 09–12 | 09 后运行 10，11 依赖 08，12 依赖 06、07、08 | 日区、日全区、全期、设备日与异常明细 |
| 13–14 | [指标检查](dqc/13_dashboard.sql)、[明细对账](reconciliation/14_balance.sql) | 汇总键、时段分类、比率边界、逐日逐区事件数及电量差异均无异常 |
| 15 | [兼容导出](reconciliation/15_v2_export.sql) | 按 day、zone 对照 [V2 预期](../../../docs/codex-team/tasks/general/meter-energy-v2/inputs/expected.csv)，7 行 15 列，含空值。该查询返回业务行 |

## 验证边界

本地执行原查询的投影、筛选、去重、窗口、关联和聚合。测试将 MaxCompute 分区改为 SQLite 普通列和限定快照的覆盖写入，STRING 改为 TEXT，DECIMAL 改为 REAL，适配正则及日期函数。SQLite 事务仅用于本地测试。云端还需核对 SQL 编译、函数及保留字、时区、十进制舍入、分区覆盖、资源开销和实际阻断行为。未开通周期调度、生产发布或外部同步。

参考阿里云官方文档中的 [ODPS SQL 节点](https://help.aliyun.com/zh/dataworks/user-guide/create-an-odps-sql-node/)、[参数配置](https://help.aliyun.com/zh/dataworks/user-guide/example-for-configuring-scheduling-parameters-for-each-type-of-node)、[静态分区覆盖](https://help.aliyun.com/zh/maxcompute/insert-into-or-overwrite)、[CTE](https://help.aliyun.com/zh/maxcompute/common-table-expressions) 和 [DECIMAL 类型](https://help.aliyun.com/zh/maxcompute/user-guide/decimal-data-type)。
