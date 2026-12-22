# meter-energy-v3 · 设备能耗建模与离线开发

2026-12-22，L3，契约 3，交付 energy-v3.1。按用户要求在本仓库复用[合成输入](../meter-energy-v2/inputs/)及[参考模型](../meter-energy-v2/src/model.py)，为设施调度员提供区域、全区与设备能效结果。V3.0 定义模型，V3.1 编写 MaxCompute SQL、质量检查和本地回归。仅本地文件与公开语法资料，无云项目、连接、发布或调度变更。V3.2 调度部署和 V3.3 实际 DEV 试跑另行开展。

以 V2 两批 UTC 数据为准。统一资产键，事件按网关及事件号取最高版本再排删除，运行片段去重，两侧按设备与时段汇总，UTC+8 日区汇总及全期从时段重算。验收比较 expected.csv 全部 7 行 15 列，检查重放、跨日、异常与版本兼容。总控维护设计、下游、测试、索引和交接，engineer 负责上游 SQL，quality 独立只读验收。

## 交付与验收

[模型与字段契约](../../../../examples/energy/README.md) · [MaxCompute 工程](../../../../../warehouse/energy/maxcompute/README.md) · [回归入口](../../../../../tests/energy/verify.py) · [验收结论](acceptance.md)

2026-12-22 10:25–10:33 UTC+8。总控按源文件核实字段与粒度，工程师交付上游后，总控合并下游、快照完整性、对账与样例。10:32 交 quality 独立复核。采用 snap 全量覆盖，时段与日期按需派生。输入变更时需同步复核边界和预期，不能把本地适配测试作为 MaxCompute 实测。
