# 设备能耗数仓

[项目首页](../../README.md) · [案例目录](../README.md) · [V3.0 模型与总线矩阵](model.md) · [字段与指标字典](dictionary.md) · [V3.1 MaxCompute 开发说明](maxcompute/README.md) · [任务与验收](../../docs/codex-team/tasks/general/meter-energy-v3/task.md)

设施调度员需要查看每日各区域和全区用电量、峰段占比和单位运行小时耗电。设备可能迁移区域，网关可能重复、补传或撤销记录。运营人员还需要识别时长缺测、零秒和只报时长的设备。V3.0 定义数据契约，V3.1 用 16 张表、12 个转换节点和独立校验查询实现同一契约。

## 按业务问题查找工程

| 工作 | 工程入口 | 验证依据 |
| --- | --- | --- |
| 设计设备、电量和运行时长模型 | [粒度与总线矩阵](model.md) · [字段字典](dictionary.md) | [合成输入](../../docs/codex-team/tasks/general/meter-energy-v2/inputs/) |
| 实现 SQL 与增量调度 | [MaxCompute](maxcompute/README.md) · [DataWorks](maxcompute/scheduling/README.md) | [重跑手册](maxcompute/scheduling/runbook.md) |
| 比较峰段政策 | [指标维护](metrics/README.md) · [定义与血缘](metrics/dictionary.md) | [逐行对账](../../docs/codex-team/tasks/general/meter-energy-v4/evidence/compare.csv) |
| 按业务术语查询 | [语义工程](../../semantic/README.md) · [请求样例](../../semantic/validations/query.yaml) | [验算基线](../../semantic/validations/baseline_results/) |
| 阅读完整案例 | [历版设计与交付报告](reports/README.md) | [最新独立验收](reports/v5.0-v5.2-delivery-and-acceptance.md) |

## 本地复现

从仓库根目录使用 Python 3.11+。按顺序检查 SQL、调度和指标版本。三组测试使用标准库和 SQLite，预期分别为 6、11、11 项通过。

```sh
python3 -B tests/energy/verify.py
python3 -B tests/energy/verify_schedule.py
python3 -B tests/energy/metrics/verify_metrics.py
```

运行 `python3 -B tests/energy/fixture.py` 输出四条样例装载 SQL。运行 `python3 -B tools/energy/schedule.py warehouse/energy/maxcompute/scheduling/profiles/incremental.json --daily` 查看日调度依赖。完整快照使用 `pt='${bizdate}'`。两期有效明细对比后，重算受影响业务日的设备时段。

安装[语义工程依赖](../../semantic/requirements.txt)后，用 `python3 -B -m semantic.cli verify` 对照区域双版本及设备服务。原峰段为北京时间 17:00 到 20:00，新版为 16:00 到 21:00，均左闭右开。全期峰段电量分别为 950 Wh 和 1250 Wh，其余十一项公共指标保持一致。

[数据来源](../../docs/codex-team/tasks/general/meter-energy-v2/inputs/)为 V2 合成 CSV。[参考实现](../../docs/codex-team/tasks/general/meter-energy-v2/src/model.py)采用 v2 区位，旧版 locations.csv 仅用于历史迁移对照。expected.csv 仅在验收时读取，不参与任何计算。原始记录、任务及参考结果沿用原路径。

## 读懂原版日报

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
