# 契约 2 · SQLite 接口

src/model.py 只使用标准库，提供 build(db, inputs, mode)。db 为调用者创建的全新 SQLite 内存连接，inputs 为本目录 inputs 的 pathlib.Path，mode 为 'keys'（映射为 asset、区位沿用 locations.csv）或 'v2'（asset 和 zones_v2.csv）。不得修改输入。

- 对两批事件去重取最新版后再排除删除，时长片段先去重。校验同版冲突、设备映射非一对一或缺失、时长冲突或越界、有效事件区位漏联/多联。日用 ISO 日期，slot 为 UTC 时间文本。
- 建立可查询的 aligned(day,zone,asset,slot,events,wh,peak_wh,seconds) 一行一个有电量的设备时段。seconds 缺测 NULL。另提供 runtime_only(asset,slot,seconds)。能量及计数为整数，按设备时段聚合再关联。输出供总控统一汇总，build 成功后可直接 SELECT，异常抛 ValueError 或 sqlite3.IntegrityError。
- 直接运行 python3 -B src/model.py 对两个模式自检并输出 JSON。开发不得依赖预期文件或 v1 实现。总控独立负责汇总 SQL、V1 对比、异常注入、兼容切换、规模实验。
