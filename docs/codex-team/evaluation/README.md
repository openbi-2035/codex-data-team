# 数仓协作验证

使用 Python 3.11+，在仓库根目录执行。全部使用标准库，运行测试会创建临时目录与内存 SQLite 数据库。无需数仓连接。

1. 读取[合成案例](cases/warehouse.md)、[预期结果](expected/v1.json)、[集成场景](integration/scenarios.md)。
2. 执行 `python3 -B tools/codex-team/test_integration.py` 检查角色静态配置、索引、恢复、事件重放、度量与跨域关联。数值基线用于回归，不覆盖人工判断。
3. 按实际角色返回和独立验证逐项评估，单独记录未执行、失败和复验。仅运行脚本不能替代角色调用与独立验收。
4. [本轮验证记录](results/2026-12-21.md)链接到实际任务交付。未来版本单独保留预期和结果。
