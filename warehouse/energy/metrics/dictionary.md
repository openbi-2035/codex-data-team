# 指标目录与版本血缘

[维护说明](README.md) · [服务清单](releases/) · [消费绑定](consumers.json)

设施运营负责人负责业务定义，能耗数仓开发负责人负责计算实现。有效用电设备时段，按事件时刻归属区域，排除仅有运行记录的时段。时区 Asia/Shanghai。

依赖列按分子、分母顺序展示比率组件。sum 仅限互斥集合，distinct 重新去重，ratio 合并组件后重算。

| 指标版本 | 名称 | 类别 | 单位 | 汇总 | 口径 | 上游版本 |
| --- | --- | --- | --- | --- | --- | --- |
| [energy.device_cnt@1.0.0](definitions/device_cnt/1.0.0.json) | 用电设备数 | 原子 | 台 | distinct | 按目标范围重新去重 asset_id，含零电量 | — |
| [energy.energy_wh@1.0.0](definitions/energy_wh/1.0.0.json) | 用电量 | 原子 | Wh | sum | 有效事件的电量之和 | — |
| [energy.event_cnt@1.0.0](definitions/event_cnt/1.0.0.json) | 有效用电事件数 | 原子 | 次 | sum | 网关内按事件取最高版本，保留 U 后计数 | — |
| [energy.matched_energy_wh@1.0.0](definitions/matched_energy_wh/1.0.0.json) | 有效配对电量 | 派生 | Wh | sum | 仅汇总正运行秒数时段的电量 | energy.energy_wh@1.0.0, energy.paired_slot_cnt@1.0.0 |
| [energy.missing_slot_cnt@1.0.0](definitions/missing_slot_cnt/1.0.0.json) | 时长缺测时段数 | 派生 | 个 | sum | 有用电记录且运行秒数缺测的设备时段数 | energy.slot_cnt@1.0.0 |
| [energy.pair_rate@1.0.0](definitions/pair_rate/1.0.0.json) | 时段配对率 | 复合 | 比例 | ratio | 有效配对时段数 / 用电时段数 | energy.paired_slot_cnt@1.0.0, energy.slot_cnt@1.0.0 |
| [energy.paired_slot_cnt@1.0.0](definitions/paired_slot_cnt/1.0.0.json) | 有效配对时段数 | 派生 | 个 | sum | 有用电记录且运行秒数大于零的设备时段数 | energy.slot_cnt@1.0.0 |
| [energy.peak_energy_wh@1.0.0](definitions/peak_energy_wh/1.0.0.json) | 峰段用电量 | 派生 | Wh | sum | 按北京时间对峰段内时段电量求和 [17:00, 20:00) | energy.energy_wh@1.0.0 |
| [energy.peak_energy_wh@2.0.0](definitions/peak_energy_wh/2.0.0.json) | 峰段用电量 | 派生 | Wh | sum | 按北京时间对峰段内时段电量求和 [16:00, 21:00) | energy.energy_wh@1.0.0 |
| [energy.peak_share@1.0.0](definitions/peak_share/1.0.0.json) | 峰段用电占比 | 复合 | 比例 | ratio | 峰段用电量 / 总用电量 | energy.peak_energy_wh@1.0.0, energy.energy_wh@1.0.0 |
| [energy.peak_share@2.0.0](definitions/peak_share/2.0.0.json) | 峰段用电占比 | 复合 | 比例 | ratio | 峰段用电量 / 总用电量 | energy.peak_energy_wh@2.0.0, energy.energy_wh@1.0.0 |
| [energy.run_seconds@1.0.0](definitions/run_seconds/1.0.0.json) | 配对运行时长 | 派生 | 秒 | sum | 有电量的设备时段合计运行秒数，缺测贡献零 | energy.paired_slot_cnt@1.0.0 |
| [energy.slot_cnt@1.0.0](definitions/slot_cnt/1.0.0.json) | 用电时段数 | 原子 | 个 | sum | 每个资产与刻钟计一次，含零电量 | — |
| [energy.wh_per_hour@1.0.0](definitions/wh_per_hour/1.0.0.json) | 单位运行小时耗电量 | 复合 | Wh/运行小时 | ratio | 有效配对电量 × 3600 / 配对运行秒数 | energy.matched_energy_wh@1.0.0, energy.run_seconds@1.0.0 |
| [energy.zero_slot_cnt@1.0.0](definitions/zero_slot_cnt/1.0.0.json) | 零运行时段数 | 派生 | 个 | sum | 有用电记录且运行秒数等于零的设备时段数 | energy.slot_cnt@1.0.0 |

## 来源与加工

| 版本 | 来源字段 | 相关节点 |
| --- | --- | --- |
| energy.device_cnt@1.0.0 | dwd_energy_meter_event_di.asset_id, dws_energy_device_efficiency_1d.asset_id | 04_event → 06_energy_slot → 08_efficiency |
| energy.energy_wh@1.0.0 | dwd_energy_meter_event_di.energy_wh, dws_energy_device_efficiency_1d.energy_wh | 04_event → 06_energy_slot → 08_efficiency |
| energy.event_cnt@1.0.0 | dwd_energy_meter_event_di.gateway_id, dwd_energy_meter_event_di.event_id, dws_energy_device_efficiency_1d.event_cnt | 04_event → 06_energy_slot → 08_efficiency |
| energy.matched_energy_wh@1.0.0 | dws_energy_device_efficiency_1d.matched_energy_wh | 05_runtime → 07_runtime_slot → 08_efficiency |
| energy.missing_slot_cnt@1.0.0 | dwd_device_runtime_segment_di.run_seconds, dws_energy_device_efficiency_1d.is_missing | 05_runtime → 07_runtime_slot → 08_efficiency |
| energy.pair_rate@1.0.0 | 见上游版本 | 10_zone_dashboard |
| energy.paired_slot_cnt@1.0.0 | dwd_device_runtime_segment_di.run_seconds, dws_energy_device_efficiency_1d.is_paired | 05_runtime → 07_runtime_slot → 08_efficiency |
| energy.peak_energy_wh@1.0.0 | dwd_energy_meter_event_di.peak_energy_wh, dws_energy_device_efficiency_1d.peak_energy_wh | 04_event → 06_energy_slot → 08_efficiency |
| energy.peak_energy_wh@2.0.0 | dws_energy_device_efficiency_1d.slot_utc, dws_energy_device_efficiency_1d.energy_wh | 08_efficiency → zone_v2 |
| energy.peak_share@1.0.0 | 见上游版本 | 10_zone_dashboard |
| energy.peak_share@2.0.0 | 见上游版本 | zone_v2 |
| energy.run_seconds@1.0.0 | dwd_device_runtime_segment_di.run_seconds, dws_energy_device_efficiency_1d.run_seconds | 05_runtime → 07_runtime_slot → 08_efficiency |
| energy.slot_cnt@1.0.0 | dws_energy_device_efficiency_1d.asset_id, dws_energy_device_efficiency_1d.slot_utc | 04_event → 06_energy_slot → 08_efficiency |
| energy.wh_per_hour@1.0.0 | 见上游版本 | 10_zone_dashboard → 11_device_dashboard |
| energy.zero_slot_cnt@1.0.0 | dwd_device_runtime_segment_di.run_seconds, dws_energy_device_efficiency_1d.is_zero | 05_runtime → 07_runtime_slot → 08_efficiency |

## 消费接口

| 消费者 | 清单 | 物理表 | 粒度 |
| --- | --- | --- |
| 经营区域日报 | [zone-1.0.0](releases/zone-1.0.0.json) | ads_energy_zone_dashboard_1d | 日区域、日全区、全期全区 |
| 运营峰段试算 | [zone-2.0.0](releases/zone-2.0.0.json) | ads_energy_zone_dashboard_v2_1d | 日区域、日全区、全期全区 |
| 设备日报 | [device-1.0.0](releases/device-1.0.0.json) | ads_energy_device_dashboard_1d | 日设备 |
