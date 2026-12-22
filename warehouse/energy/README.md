# 设备能耗数仓

[项目首页](../../README.md) · [案例目录](../README.md) · [V3.0 模型与总线矩阵](model.md) · [字段与指标字典](dictionary.md) · [V3.1 MaxCompute 开发说明](maxcompute/README.md) · [任务与验收](../../docs/codex-team/tasks/general/meter-energy-v3/task.md)

设施调度员需要查看每日分区和全区用电量、峰段占比和单位运行小时耗电。设备可能迁移区域，网关可能重复、补传或撤销记录。运营人员还需要识别时长缺测、零秒和只报时长的设备。V3.0 定义数据契约，V3.1 用 16 张表、12 个转换节点和独立校验查询实现同一契约。

## V5.0–V5.2 语义资产、查询编译与持续验算

[整体建设方案](../../docs/semantic/overall-design.md) · [完整交付与独立验收](v5.0-v5.2-delivery-and-acceptance.md) · [语义层与运行命令](../../semantic/README.md) · [查询示例](../../semantic/validations/query.yaml) · [验收记录](../../docs/codex-team/tasks/general/meter-energy-v5/acceptance.md)

两套语义清单复用 V4 指标版本和 V3.2 快照。按查询粒度读取 ADS 或从 DWS 重新计算。可生成 MaxCompute SQL 预览或在合成数据上执行 SQLite 查询。

## V4.0 指标资产与 V4.1 多版本管理

[完整交付报告](v4.0-v4.1-metric-management.md) · [维护与复现](metrics/README.md) · [指标字典与血缘](metrics/dictionary.md) · [双版本验收](../../docs/codex-team/tasks/general/meter-energy-v4/acceptance.md)

13 个指标共 15 份定义。区域日报保留原峰段，新版独立计算北京时间 16:00 至 21:00 的电量与占比。设备日报沿用原清单。

## V3.2 调度与恢复

[节点、FlowSpec 与 DAG](maxcompute/scheduling/README.md) · [补数重跑手册](maxcompute/scheduling/runbook.md) · [离线验收](../../docs/codex-team/tasks/general/meter-energy-v32/acceptance.md)

保留完整输入快照和 `pt='${bizdate}'`。比较两期有效明细，重算受影响日的设备时段，再统一计算全区和全期指标。运行 `python3 -B tests/energy/verify_schedule.py` 验证生成的节点与故障恢复。

运行 `python3 -B tools/energy/schedule.py warehouse/energy/maxcompute/scheduling/profiles/incremental.json --daily` 查看日调度依赖与参数。

## 完整案例文档

| 文档 | 阅读内容 |
| --- | --- |
| [数仓建模与 DataWorks ETL 开发方案](design-and-dataworks.md) | 十四章，涵盖业务需求、字段设计、业务日分区 SQL、调度依赖与增量方案 |
| [交付成果、本地集成测试与独立验收](delivery-and-acceptance.md) | 九章，涵盖 V3.1 快照实现、SQL 文件、三份结果、验收记录与版本状态 |
| [V3.2 DataWorks 调度集成与离线验收](v3.2-dataworks-scheduling.md) | 十章，涵盖节点配置、调度参数、依赖 DAG、增量控制、补数重跑和独立验收 |
| [V4.0 指标资产管理与 V4.1 指标多版本管理](v4.0-v4.1-metric-management.md) | 十章，涵盖指标登记、版本冻结、服务清单、双版本计算、团队审核与验收 |
| [V5.0–V5.2 语义层交付与独立验收](v5.0-v5.2-delivery-and-acceptance.md) | 十二章，涵盖语义资产、查询编译、双版本验算、缺陷复验及 CI |

## 复现

在仓库根目录使用 Python 3.11+ 标准库运行。第一条命令在 SQLite 内存中执行适配后的 SQL，第二条仅向标准输出生成四条样例装载 SQL。

```sh
python3 -B tests/energy/verify.py
python3 -B tests/energy/fixture.py
```

[数据来源](../../docs/codex-team/tasks/general/meter-energy-v2/inputs/)为 V2 合成 CSV。[参考实现](../../docs/codex-team/tasks/general/meter-energy-v2/src/model.py)采用 v2 区位，旧版 locations.csv 仅用于历史迁移对照。expected.csv 仅在验收时读取，不参与任何计算。原始记录、任务及参考结果沿用原路径。

## 日报读法

| 北京日期 | 区域 | 设备数 | 电量 Wh | 峰段 Wh | 正秒时段 / 用电时段 | 配对 Wh | 配对秒 | Wh/运行小时 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 04-01 | North | 2 | 300 | 0 | 1/2 | 100 | 600 | 600 |
| 04-01 | South | 1 | 750 | 750 | 1/2 | 350 | 900 | 1400 |
| 04-01 | ALL | 2 | 1050 | 750 | 2/4 | 450 | 1500 | 1080 |
| 04-02 | North | 1 | 0 | 0 | 0/1 | 0 | 0 | NULL |
| 04-02 | South | 1 | 800 | 200 | 2/2 | 800 | 1350 | 2133.333333 |
| 04-02 | ALL | 2 | 800 | 200 | 2/3 | 800 | 1350 | 2133.333333 |
| ALL | ALL | 2 | 1850 | 950 | 4/7 | 1250 | 2850 | 1578.947368 |

4 月 1 日 A01 从 North 移至 South，分区设备数相加为 3，全区按设备去重为 2。全期 1850 Wh 中只有 1250 Wh 对应正运行秒数，400 Wh 对应零秒、200 Wh 缺测。查看单位运行小时电量时应同时查看配对率。

按日区取数时同时排除两个 ALL，按日全区取 zone_code='ALL' 且 biz_day<>'ALL'，全期取双 ALL。所有读取均使用 `pt='${bizdate}'` 指定同一已验收快照。任意日期范围的设备数和比率从时段层重新计算。

## V1 与 V2 历史版本

| 案例 | 验证内容 | 入口 |
| --- | --- | --- |
| V1 分区用电日报 | 事件版本、历史区位、跨日更正、幂等和重建 | [完整报告](../../docs/codex-team/tasks/general/meter-energy-e2e/end-to-end-report.md) · [设计](../../docs/codex-team/tasks/general/meter-energy-e2e/design.md) |
| V2 多事实表扩展 | 电量与运行时长对齐、比率、模型迁移、百万级局部重算 | [完整报告](../../docs/codex-team/tasks/general/meter-energy-v2/report.md) · [接口](../../docs/codex-team/tasks/general/meter-energy-v2/interface.md) · [日报](../../docs/codex-team/tasks/general/meter-energy-v2/evidence/v2.csv) |

```sh
python3 -B docs/codex-team/tasks/general/meter-energy-e2e/src/verify.py
python3 -B docs/codex-team/tasks/general/meter-energy-v2/src/migrate.py
python3 -B docs/codex-team/tasks/general/meter-energy-v2/src/scale.py --repeats 1
```

最后一条命令在系统临时目录创建百万级 SQLite 数据库，退出后清理。V2 迁移测试需要仓库中的 V1 目录。示例报告保留原始测量值，复跑时优先核对数据摘要与双向差集。
