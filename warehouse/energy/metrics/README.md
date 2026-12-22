# 设备能耗指标管理 V4.0 与 V4.1

[能耗首页](../README.md) · [完整交付报告](../reports/v4.0-v4.1-metric-management.md) · [生成字典](dictionary.md) · [机器可读目录](catalog.json) · [版本规范](../../../docs/architecture/metric-versioning.md) · [团队审核](../../../docs/codex-team/metric-review.md) · [验收记录](../../../docs/codex-team/tasks/general/meter-energy-v4/acceptance.md)

V4.0 登记 13 个指标，含 4 个原子、6 个派生和 3 个复合指标。V4.1 只为峰段用电量及峰段占比新增版本，共 15 份定义。两套窗口均对同一批历史样例生效，便于比较；未指定线上切换日期。全部清单标记 OFFLINE，责任人采用案例角色。

## 如何查一个指标

以峰段占比为例。[定义 2.0.0](definitions/peak_share/2.0.0.json) 固定分子为 [新版峰段电量](definitions/peak_energy_wh/2.0.0.json)，分母继续使用 [原版总电量](definitions/energy_wh/1.0.0.json)。聚合后才相除，零分母为 NULL。用 [公共契约](contract.json) 定位粒度和服务键，用 [源字段字典](../dictionary.md) 追溯 ODS 到时段层，最后根据 [绑定](consumers.json) 查找输出表。

| 消费者 | 清单 | 北京峰段 | 物理接口 |
| --- | --- | --- | --- |
| 经营区域日报 | [zone-1.0.0](releases/zone-1.0.0.json) | [17:00,20:00) | ads_energy_zone_dashboard_1d |
| 运营峰段试算 | [zone-2.0.0](releases/zone-2.0.0.json) | [16:00,21:00) | ads_energy_zone_dashboard_v2_1d |
| 设备日报 | [device-1.0.0](releases/device-1.0.0.json) | 未输出峰段 | ads_energy_device_dashboard_1d |

每个区域接口包含 13 个指标，设备接口包含 6 个。区域按日区域、日全区和全期全区分别聚合，跨层级禁止累加。新表列序与原表相同，区域键为 biz_day、zone_code，设备键为 biz_day、asset_id，均在单个 pt 内唯一。指标字段沿用编码后缀。

## 本地复现

在仓库根目录使用 Python 3.11+ 标准库。第一条检查冻结记录和生成结果，第二条比较清单，第三条查询下游业务影响，最后一条运行 SQLite 集成测试。

```sh
python3 -B tools/metrics/registry.py
python3 -B tools/metrics/registry.py --compare zone-1.0.0 zone-2.0.0
python3 -B tools/metrics/registry.py --impact energy.peak_energy_wh@2.0.0
python3 -B tests/energy/metrics/verify_metrics.py
```

[工具](../../../tools/metrics/registry.py) 默认读取本目录，支持用 --base 指定同布局目录。新增版本在 definitions/指标编码/ 下按版本新增 JSON，更新 releases 中的新清单并按输出列排列 metrics。补齐上游版本和 SQL 后执行 `python3 -B tools/metrics/registry.py --freeze`，追加 [版本锁](versions.lock.json) 并重新生成目录与字典。单独修改消费者后用 --build 更新生成文件。审核时用 --baseline 比较目标分支的锁。发布清单、公共契约及其引用的定义按文件字节冻结；消费绑定可以单独回退。节点及 DDL 校验按本项目文件格式执行，计算公式由 SQL 实现，修改定义时同步验证 SQL。

## 计算和恢复

1. 先完成 V3.2 的 [快照流程](../maxcompute/scheduling/README.md)，检查同一 pt 的 ctl_energy_batch 唯一且为 READY。pt 使用 `${bizdate}`，biz_day 为北京时间业务日。样例以 20260401 首批全量和 20260402 第二批增量运行。
2. 独立初始化 [新版表](../maxcompute/metrics/ddl.sql)，在原服务成功后按同一参数执行 [新版计算](../maxcompute/metrics/zone_v2.sql)。新表读取原 ADS 的 11 项公共指标和 08 设备时段的电量与时间，独立重算两项峰段指标。V3.2 的 06、07 增量时段已合并未变更日期。新规则每次扫描当前完整快照，按 pt 覆盖新表，避免源数据无变化时漏算历史。原 ADS 仍是物理依赖。
3. 运行 [对账查询](../maxcompute/metrics/compare.sql)，从同一时段层独立复算两个版本，异常结果须为零行。检查上游就绪和预期行数，防止输入与输出同时缺失。查询返回异常行时由调用方阻断新版消费。原 READY 只表示上游成功。仓库提供独立 SQL 和本地串联验证，未改变 V3.2 周期 DAG。
4. 试算只改消费者清单引用，不覆盖旧表。对账异常时保留旧绑定，修复后以相同快照重建新版。已切换消费者可将 release 恢复到 zone-1.0.0，重新生成和验证目录后核对原表。若上游已验收快照需纠正，遵循 [补数手册](../maxcompute/scheduling/runbook.md) 生成新快照并重算两版。只读绑定文件的本地切换不涉及实际 BI 配置。

全期 1850 Wh 中，新增两个有效时段分别为 4 月 1 日 16:45 的 100 Wh 和 20:00 的 200 Wh。峰段电量从 950 增至 1250 Wh，占比从 0.513514 增至 0.675676。受影响的三行是当天 North、当天 ALL 和全期 ALL。全期配对电量也为 1250 Wh，两个指标的筛选条件独立。
