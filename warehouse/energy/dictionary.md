# V3.0 字段血缘与指标字典

[模型](model.md) · [转换 SQL](maxcompute/etl/) · [V2 验收结果](../../docs/codex-team/tasks/general/meter-energy-v2/inputs/expected.csv)

V3 字段映射保留作基线。新增指标版本、服务绑定与依赖统一维护在 [V4 结构化目录](metrics/README.md)，查阅 [生成字典](metrics/dictionary.md)。

## 来源与明细

2026-12-22 根据 V2 四个 CSV 表头、全量合成行及 src/model.py 核对。ODS 业务列按以下顺序原样落为 STRING，均必填。`pt` 为所有表共有的 STRING 分区，取调度参数 `${bizdate}`（yyyyMMdd），贯穿整次运行。下游标识、时刻、日期及枚举均为 STRING，整数为 BIGINT。字段的物理排列以 [DDL](maxcompute/ddl/) 为准。

| 文件及 ODS 列 | 节点 | 目标字段与转换 |
| --- | --- | --- |
| assets · gateway, meter, asset | 01 | gateway_id, meter_id, asset_id，保留原编码，校验双向唯一 |
| zones_v2 · asset, start_utc, end_utc, zone | 02 | asset_id, start_utc, end_utc, zone_code。起止必填，ALL 保留给汇总 |
| events · batch, gateway, event_id, rev, op, meter, ts_utc, wh | 03 | batch 仅供追溯，允许 1、2。gateway→gateway_id，event_id 保留，rev→revision 正整数，op→op_type 取 U/D。gateway 与 meter 查 01 得 asset_id，ts_utc→slot_utc，wh→energy_wh 非负整数 Wh |
| 03 最高版本与 02 历史区间 | 04 | 保留 gateway_id、event_id、revision、asset_id、slot_utc、energy_wh。过滤 D，取 zone_code，派生 biz_day、peak_energy_wh |
| runtime · gateway, meter, ts_utc, segment, seconds | 05 | 按 01 映射 asset_id，ts_utc→slot_utc，segment→segment_id，seconds→run_seconds 非负整数秒，派生 biz_day |

UTC 原串固定为 YYYY-MM-DDTHH:mm:ssZ，事件与运行时段仅允许整刻钟。按 UTC 小时 16 至 23 日期加一天，得到 UTC+8 的 biz_day（YYYY-MM-DD）。UTC 09:00 至 12:00 左闭右开为本地 17:00 至 20:00 峰段。日期转换不依赖原始时间串的隐式时区。适用范围为案例两日、完整后像、整数源值最多 19 位且在 BIGINT 范围内，汇总与比率须落在目标类型范围内。

## 时段层与异常

- 06 以 04 的资产、时段、日期和区域分组。event_cnt 统计事件行数，energy_wh 与 peak_energy_wh 分别合计全部和峰段电量。
- 07 按资产、时段和日期合计 05 的 run_seconds。08 保留 06 全部字段，按资产和时段左关联 07，添加下列字段。只有缺测允许时长为空。
- 12 保留 biz_day、asset_id、slot_utc、issue_code、energy_wh 和 run_seconds。仅有运行时长的记录通过反向漏联检查找出，电量为 NULL。三类异常用于运营核查。

| 时段条件 | is_paired | is_missing | is_zero | matched_energy_wh | issue_code |
| --- | ---: | ---: | ---: | --- | --- |
| 有电量，秒数大于 0 | 1 | 0 | 0 | 该时段电量 | 无异常行 |
| 有电量，秒数为 NULL | 0 | 1 | 0 | 0 | MISSING |
| 有电量，秒数为 0 | 0 | 0 | 1 | 0 | ZERO |
| 只有时长 | 不进入 08 | 不进入 08 | 不进入 08 | 不进入 08 | RUNTIME_ONLY |

## 服务字段与可加性

09 从 08 按日区域、日全区、全期分别聚合，10 透传计数与度量并增加比率。15 按下表顺序映射回 V2 列名。11 从 08 按 biz_day、asset_id 重新分组，输出 energy_wh、slot_cnt、paired_slot_cnt、matched_energy_wh、run_seconds、wh_per_hour，计算与下表相同。

| V2 列 | V3 列 | 计算与单位 |
| --- | --- | --- |
| day | biz_day | 北京日期或 ALL |
| zone | zone_code | 历史区位或 ALL |
| events | event_cnt | 有效事件数之和，次 |
| meters | device_cnt | 当前范围内资产去重，台 |
| wh | energy_wh | 时段电量之和，Wh |
| peak_wh | peak_energy_wh | 峰段时段电量之和，Wh |
| peak_share | peak_share | 峰段电量 / 总电量 |
| slots | slot_cnt | 有电量记录的设备时段行数，含零电量 |
| paired | paired_slot_cnt | is_paired 求和 |
| missing | missing_slot_cnt | is_missing 求和 |
| zero | zero_slot_cnt | is_zero 求和 |
| matched_wh | matched_energy_wh | 正秒时段电量之和，Wh |
| run_seconds | run_seconds | 配对秒数之和，缺测对合计贡献 0 |
| wh_per_hour | wh_per_hour | 配对电量 × 3600 / 配对秒数，Wh/运行小时 |
| pair_rate | pair_rate | 正秒时段数 / 用电时段数 |

计数与电量仅在互斥集合间相加，设备数需要重新去重。比率按合并后的组件计算，零分母返回 NULL，最终四舍五入到 DECIMAL(30,6)。占比用 0 到 1 表示。区域和设备日报除零分母外均预期非空。日区中无有效用电的组合不生成行。空输入也不生成全期占位行。
