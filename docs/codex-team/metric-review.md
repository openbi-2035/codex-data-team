# 指标变更审核与交接

[协作入口](README.md) · [版本规范](../architecture/metric-versioning.md) · [案例操作](../../warehouse/energy/metrics/README.md)

| 阶段 | 责任人 | 交接条件 |
| --- | --- | --- |
| 申请 | 业务负责人、analyst | 在任务卡登记用途、消费人群、旧版与目标版、范围、生效时间、追溯政策、样例及预期差异 |
| 评审 | architect、业务负责人 | 查重并确认新编码或版本，列出上下游、物理表、接口兼容、回退条件，业务负责人确认口径 |
| 实现 | engineer、总控 | 短期分支新增定义与服务清单，补齐依赖、DDL、计算、对账和边界测试，生成目录。保留旧服务 |
| 验收 | quality | 以相同输入独立复算并核对未变化字段和旧消费者。记录提交、清单、批次、差异、缺陷、复验结果 |
| 发布 | operations、发布审批人 | 核实环境、资源、权限、调度顺序和双跑成本。记录实际授权、审批人、发布时间和运行结果，按消费者分批切换 |
| 退出 | 总控、消费者负责人 | 观察质量和时效。异常时恢复先前绑定并复验，保留旧接口直到依赖清零且回退期结束 |

申请、批准、验收和线上状态分别记录。离线清单只登记 OFFLINE，正式发布另建追加式记录。每次切换保留消费者、前后清单、Git 提交、业务有效区间、输入快照、运行批次、责任人、操作时间和回滚结果。只读角色提交报告，由总控归档。人员和审批权限按环境落实。

## 合并检查

首次建设核对全部定义及样例。后续变更从受保护的目标分支取出已审核的版本锁作为独立基线。审核新文件和 SQL 差异，禁止直接替换旧定义、删除旧锁条目或将旧消费者自动改绑到最新版本。可在仓库根目录执行以下示例，前提是本地 origin/main 已更新且包含首版锁。

```sh
git show origin/main:warehouse/energy/metrics/versions.lock.json > /tmp/energy-reviewed-lock.json &&
python3 -B tools/metrics/registry.py --baseline /tmp/energy-reviewed-lock.json &&
python3 -B tests/energy/metrics/verify_metrics.py
```

对账异常、依赖缺失、版本冲突、接口不匹配或旧服务回归失败时，保留原绑定，退回对应责任人。平台发布及真实补数按项目授权单独执行。
