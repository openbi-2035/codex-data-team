# 设备分区用电日报

设施调度员需要核对设备迁移前后的用电归属、迟到修订及峰段占比。本例使用本目录独立合成的两批间隔读数和区位历史，在内存 SQLite 中运行。固定时区为 UTC+8，单位 Wh。具体业务口径见[任务卡](task.md)，调用方式见[接口](interface.md)。

[设备分区用电量分析与五个 Agent 端到端协作验证（十章完整版）](end-to-end-report.md)

[设备能耗数仓设计与验证报告](design.md) · [最终分区日报](evidence/daily.csv)

## 本地复现

在本目录执行下列命令。使用 Python 3.11 以上标准库，无需安装其他包。两次运行各自新建内存数据库，标准输出为 JSON。

```sh
python3 -B src/pipeline.py
python3 -B src/verify.py
```

第一条执行[开发实现](src/pipeline.py)。第二条执行[独立对照脚本](src/verify.py)，从原始 CSV 推导结果并比对[冻结预期](evidence/baseline.csv)，再校验乱序、回滚和重建。异常输入仅在内存生成。失败时查看首个断言或异常，核实输入与实现版本后从头重放。

## 交付

[验收结果](acceptance.md) · [分区日报](evidence/daily.csv) · [指标差异与修正](issues.md) · [角色记录](roles/) · [执行证据](evidence/)
