# V5.0–V5.2 离线验收

2026-12-22，契约 6，energy-v5.2。来源为 0262753 的合成数据与物理工程。总控复现方法见[使用文档](../../../../../semantic/README.md)。

| 范围 | 方法与结果 |
| --- | --- |
| 资产 | 22 表、13 个指标、15 份 V4 指标定义、2 套语义清单。Schema、引用及冻结验证见[检查日志](evidence/checks.txt) |
| 编译 | [工程师自检](roles/engineer.md)、[MaxCompute 预览](evidence/plan.json)、[本地查询](evidence/query.json)。北区 300 Wh、南区 750 Wh，新版峰段占比均为 1 |
| 基线 | [验算结果](evidence/verify.json)，每版区域 7 行和设备 4 行分别校验物化及重算。原始 CSV 复算另覆盖两快照共 52 行 × 13 项，见[测试](../../../../../tests/semantic/test_reference.py) |
| 独立复验 | [quality 报告](roles/quality.md)，V52-Q01 已关闭，16 项语义测试通过 |
| 外部环境 | 未执行托管 GitHub Actions、平台原生编译、DEV 查询、线上双跑与权限变更 |

本地仅处理合成数据。V5.2 校验业务查询入口，强制隔离外部访问通道属于后续服务建设。
