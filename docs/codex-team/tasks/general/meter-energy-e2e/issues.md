# MET-01 首批电量不一致

analyst 初稿首批 1500 Wh，architect 逐事件复算 1550 Wh。暂停冻结预期并退回 analyst。解除条件为列出存活事件并核对每个分区及合计。

已解除。总控独立按网关与事件键核算，analyst 逐条复算确认首批 North 分母漏计 G2/f 的 50 Wh。三方一致，详见 [修订](roles/analyst.md) 和 [阻塞快照](evidence/met-01-state.json)。冻结输入、接口和预期后启动开发。

## OPS-01 实现恢复验证

operations 在环境检查后交付的验证待办。quality 已在 energy-v1 真正执行异常批次、重放与空库恢复，逐条确认 11 个版本与日报，已关闭。见[独立验收](roles/quality.md)。
