# 独立验收与复验

quality（review32），2026-12-22 14:38–14:40 UTC+8，契约 4，energy-v3.2。总控记录，只读复核。原始输入见 [V2 事件](../../meter-energy-v2/inputs/events.csv)。

## V32-Q01 已关闭

清空前序版本表或移除删除版本，再移除新输入中的删除投递，原检查允许 G2/f 恢复，错误写入 1900 Wh 和 READY。责任人为总控。修订 [基线检查](../../../../../../warehouse/energy/maxcompute/scheduling/control/previous.sql) 与 [版本核对](../../../../../../warehouse/energy/maxcompute/scheduling/control/versions.sql)，新增损坏基线回归。按两种原始情形独立复验，均在 energy_v32_backfill_baseline 阻断，无 20260403 READY。

## 结论

独立复算初批总电量和峰段 1550/750 Wh，两批为 1850/950 Wh。3 OLD 和 3 NEW，全期正秒配对 4/7，1250 Wh 和 2850 秒，1578.947368 Wh/运行小时。检查四种工作流，全量 25 节点，其余各 30，日模式日期为系统变量，行数来自输入清单。调度 11 项、V3.1 原回归 6 项均通过。离线验收通过，无剩余阻塞。云端导入、参数替换、实际跨周期实例、MaxCompute 编译和生产双跑未执行。
