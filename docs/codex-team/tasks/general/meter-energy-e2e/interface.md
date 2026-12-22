# 离线接口约定 energy-v1

使用 Python 标准库。src/pipeline.py 暴露三个函数，输入连接由调用者用 sqlite3.connect(':memory:') 默认参数建立，未设置 row_factory。参数均位置传入。

- init(db, locations) 加载区位和模型。locations 为 csv.DictReader 返回的字典列表，时间均为规范 UTC 字符串。允许初始化含区位空洞或重叠的测试库，在应用事件时按存活事件检查匹配条数。
- apply(db, events) 原子提交一批 DictReader 事件字典列表，整数字段也是字符串。冲突或有效区位匹配失败必须抛出 ValueError 或 sqlite3.IntegrityError，保留之前已提交结果。允许多批一起逆序输入。批次号不属于业务负载。
- report(db) 返回按 day、zone 排序的 list[tuple]，列顺序见任务卡，日期 YYYY-MM-DD，比例为数字或 None。
- 直接运行 python3 -B src/pipeline.py 从脚本相对路径读取 inputs，执行两批和逆序重放，将自检结果打印为 JSON。导入模块不自动执行。所有库均使用内存，严禁读取其他数据。

本次正数占比按六位小数四舍五入，零分母为 NULL。验收以任务卡和本接口为准。
