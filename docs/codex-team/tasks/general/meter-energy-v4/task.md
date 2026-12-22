# 设备能耗 V4.0 与 V4.1

2026-12-22，L3，契约 5，交付 energy-v4.1。按用户要求仅在仓库开发，使用 8ce692b 的 [V3.2 工程](../../../../../warehouse/energy/maxcompute/scheduling/README.md)、[字典](../../../../../warehouse/energy/dictionary.md)和 [V2 合成输入](../meter-energy-v2/inputs/)。面向指标维护人员、区域与设备日报消费者。未接入云端，无生产发布或补数。

总控核对原 SQL、表结构和全部样例，维护登记、工具、集成测试、文档及任务。engineer 独立维护新服务 SQL，quality 在整合后只读验收。复用 pt 快照内按历史区域归属的设备时段，沿用 UTC+8、Wh、零分母 NULL、六位小数和去重口径。登记十三项定义，按用户采纳的示例同时验证 [17,20) 和 [16,21) 两套峰段及占比，使用原服务与独立新表。验收要求版本及依赖锁定、字典可再生、七行全字段对账、旧消费者兼容、重放与回退。

## 交接

总控于 15:13 明确契约并分派 SQL，15:16 收到 [engineer 自检](roles/engineer.md)，15:17 完成首次整合后分派 quality。15:18 首验发现 V41-Q01，同表异口径清单未拒绝，退回总控修复。15:19 增加物理表与清单组合校验和冲突用例，提交独立复验。

15:19 quality [复验](roles/quality.md)关闭 V41-Q01。总控维护 [十章交付报告](../../../../../warehouse/energy/reports/v4.0-v4.1-metric-management.md)、[指标工程](../../../../../warehouse/energy/metrics/README.md)、[工具](../../../../../tools/metrics/registry.py)、[集成验证](../../../../../tests/energy/metrics/verify_metrics.py)和[验收记录](acceptance.md)。新 SQL 接在原 READY 之后，消费确认需单独检查新版对账。后续实际发布须明确目标环境与权限。
