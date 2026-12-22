# 设备能耗 V5.0–V5.2

2026-12-22，L3，契约 6，交付 energy-v5.2。按用户要求基于 0262753 的 [V4.1](../../../../../warehouse/energy/metrics/README.md) 指标清单、DDL、两套 SQL 和 V2 合成输入，仅在当前仓库构建语义资产、查询编译、离线验算与 CI。面向研发、分析及后续语义服务。无云端连接、发布、真实数据或权限变更。

总控维护资产、Schema、校验、CLI、SQLite、测试与工作流。engineer 维护编译器，quality 整合后独立验收。沿用 pt 快照、北京时间、资产刻钟、历史区域、去重和版本冻结约束。核对两套区域服务、设备服务、时段重算及非法请求拒绝；平台实测与强制访问网关另行建设。

## 交接记录

总控 15:49 登记并分派编译器，15:51 收到 [engineer 自检](roles/engineer.md)，整合 [资产和工具](../../../../../semantic/README.md)、[回归](../../../../../tests/semantic/) 及 [CI](../../../../../.github/workflows/semantic-ci.yml)。15:55 转只读独立验收，首次因配额中断。19:37 复核工作区、恢复原范围。19:38 处理 V52-Q01，19:40 完成 [quality 最终复验](roles/quality.md)。交付范围与 [验收记录](acceptance.md) 对应，线上接入另需目标环境和授权。

## 文档归档

按用户后续要求，整理[完整建设方案](../../../../../docs/semantic/overall-design.md)与[交付及独立验收报告](../../../../../warehouse/energy/reports/v5.0-v5.2-delivery-and-acceptance.md)。原角色报告、测试日志和数据证据保留原文，规划接口与本次验收范围分列。
