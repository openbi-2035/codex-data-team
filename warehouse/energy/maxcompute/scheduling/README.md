# V3.2 · 设备能耗 DataWorks 调度集成

[案例与字段契约](../../../../docs/examples/energy/README.md) · [节点定义](workflow.json) · [编译器](../../../../tools/energy/schedule.py) · [运行与补数](runbook.md) · [调度测试](../../../../tests/energy/verify_schedule.py)

在 V3.1 四张 ODS 完整快照就绪后启动。上游提供电量、片段、映射和历史区位，日调度还依赖独立的输入清单。服务端读取通过验收的 pt。V3.2 交付仓库内的 FlowSpec 1.1.0 模板、参数、节点 SQL 和离线验证。未创建云端工作流。模板中的工作空间绑定需要在 V3.3 核实。

## 从仓库根目录运行

使用 Python 3.11+ 标准库。下列命令只写新目录。省略 --out 可只查看节点、依赖、来源与参数。重复运行请使用新的输出路径。

```sh
S=warehouse/energy/maxcompute/scheduling
OUT=$(mktemp -d)
python3 -B tools/energy/schedule.py "$S/profiles/full.json" --out "$OUT/full"
python3 -B tools/energy/schedule.py "$S/profiles/incremental.json" --daily --out "$OUT/daily"
python3 -B tools/energy/schedule.py "$S/profiles/incremental.json" --out "$OUT/incremental"
python3 -B tools/energy/schedule.py "$S/profiles/backfill.json" --out "$OUT/backfill"
python3 -B tests/energy/verify_schedule.py
```

每个目录包含 flowspec.json 和按节点名拆分的 SQL。节点内嵌 SQL 与拆分文件由同一编译结果生成。日调度为 CycleWorkflow，固定批次为 ManualWorkflow。节点 ID 是模板内引用。使用 [bindings.example.json](bindings.example.json) 的本地副本填写数据源名、负责人 ID、资源组标识、开发目录、输出命名空间及各输入节点实际输出名，使用 `--bindings 文件路径` 生成环境副本。保留占位符的文件只供审阅。不要写入密码或密钥。外部输入为已存在的就绪依赖，四个 ODS 同步任务、DDL 以及导出查询不参与周期写入。

| 配置 | 用途 | 节点 | 时间与参数 |
| --- | --- | ---: | --- |
| [full](profiles/full.json) | 首次建立基线，或新分区全量恢复 | 25 | 手动，固定日期，跳过前序与差异节点 |
| [incremental](profiles/incremental.json) | 指定前序与目标分区重建 | 30 | 手动，使用文件里的批次和行数 |
| incremental 加 --daily | 每日处理上一业务日快照 | 30 | 建议北京时间 02:00，T+1，实例同时等待上游成功 |
| [backfill](profiles/backfill.json) | 强制重算窗口内业务日 | 30 | 手动，按闭区间重算，变更越界则停止 |

时间为案例建议值，尚无源端到达 SLA。自动重试次数配置为 0，避免业务错误反复运行。单个 pt 的所有操作由一个工作流独占。手动与周期实例不得同时写入相同 pt。

## 参数契约

| 名称 | 日调度绑定 | 手动样例及语义 |
| --- | --- | --- |
| bizdate | `$bizdate` | 20260402，目标快照日期。全部写入保持 `pt='${bizdate}'` |
| prev_pt | `${yyyymmdd-1}` | 20260401，早于目标且 READY 的基线，full 为 NONE |
| run_mode | incremental | full、incremental、backfill，按使用的配置文件编译不同 DAG |
| batch_id | 输入清单 | energy_02，来源版本标识，限英文字母、数字、下划线和短横线 |
| assets_rows、zones_v2_rows | 输入清单 | 2、3，设备映射及区位行数，必须为正 |
| events_rows、runtime_rows | 输入清单 | 13、10，含重复投递的行数，允许真实空批次 |
| window_start、window_end | NONE | 仅 backfill 使用 YYYY-MM-DD，含起止两天，作用于业务日期 biz_day |

日调度生成时，用相邻日期的配置做静态检查。实际日期从系统参数取值，批次和行数从当日 ctl_energy_input 读取，日调度 SQL 不嵌入样本行数。每个节点只携带所用参数。手动运行修改配置后重新编译，保持所有节点的参数一致。切换模式需要重新生成对应 DAG。

## 依赖 DAG

实线为同周期，虚线为跨周期。图中使用了简写，完整节点逐项配置在 [workflow.json](workflow.json)。手动增量无跨周期边，仍需查询前序 READY。全量由 open_batch 直接进入 snapshot，versions 直接参与 match_check，events 与 segments 各自进入原 06 与 07。

```mermaid
flowchart TD
    ods[四个 ODS 上游与日清单] --> open_batch
    prior[前一周期 ready] -.-> open_batch
    open_batch --> baseline --> snapshot --> source --> asset
    asset --> zone_check --> zone --> match_check
    asset --> event_check --> versions --> history_check --> match_check
    asset --> segment_check --> segments
    match_check --> events
    events --> changes
    segments --> changes
    changes --> window_check --> days
    days --> energy_slot
    days --> runtime_slot
    energy_slot --> slot_check
    energy_slot --> slot_balance
    runtime_slot --> slot_check
    runtime_slot --> slot_balance
    slot_check --> efficiency
    slot_balance --> efficiency
    efficiency --> daily --> zone_ads
    efficiency --> device_ads
    efficiency --> quality_ads
    zone_ads --> dashboard_check
    zone_ads --> reconcile --> balance
    dashboard_check --> ready
    balance --> ready
    device_ads --> ready
    quality_ads --> ready
```

| 节点组 | 输入、输出及失败处理 |
| --- | --- |
| open_batch、baseline、snapshot、source | 已验收目标拒绝重复覆盖。非全量要求唯一前序 READY，并对照前序清单核对原始电量条数、去重版本数及实际版本表行数。核对清单和源端条数，检查时间、资产唯一性 |
| asset、zone_check、zone、event_check、versions、history_check、match_check、events | 复用 V3.1 的 01–04。增量分别对照前序原始事件和版本明细，检查历史版本仍在且内容不变，防止只传新批、丢失删除版本或同版改写 |
| segment_check、segments | 复用 05，片段去重、秒数校验。与用电链路可并行 |
| changes、window_check、days | 写变更行，检查补数范围，汇总受影响业务日 |
| energy_slot、runtime_slot、slot_check、slot_balance | 全量沿用 06/07，增量重建受影响日。逐设备时段核对事件数、电量、峰段和秒数，包括零秒行是否丢失 |
| efficiency、daily、zone_ads、device_ads、quality_ads | 复用 08–12，全量生成完整的能效、汇总与消费快照 |
| dashboard_check、reconcile、balance、ready | 复用 13，按 14 口径先落日区差异再检查。所有分支通过后写 READY。15 只作按需导出 |

编译器检查同周期拓扑、唯一写入者、SQL 表依赖、参数覆盖和 ready 对全图的依赖。异常查询编译为含 FAILIF 的 SQL，计数大于零即触发节点失败。排障时用配置中 check 指向的原始查询定位异常行，日调度优先使用 daily 指向的源文件。

## 增量边界与控制表

初始化时先执行 V3.1 两份 DDL，再执行 [控制表 DDL](control/ddl.sql) 和 [增量表 DDL](incremental/ddl.sql)。分区列均为 pt STRING。

| 表 | 单分区粒度 | 用途 |
| --- | --- | --- |
| ctl_energy_input | 日调度一条来源清单 | 上游完成四表后写入，记录批次和独立预期行数 |
| ctl_energy_event_change | 事实类型、完整明细、OLD 或 NEW | 两份有效明细的双向差集，保留两侧日期和资产 |
| ctl_energy_affected_date | 一行业务日 | 增量和补数两张时段表共同使用 |
| ctl_energy_reconcile | 业务日与区域 | 明细减日报的事件数、电量、峰段差异 |
| ctl_energy_batch | 一条 READY 记录 | 记录模式、基线、窗口、输入版本及行数。失败实例由运维中心记录 |

V3.1 的 batch 是来源事件批次，案例保留批次 1、2 的约束。batch_id 是整份输入清单的版本。pt 是加载快照的日期，biz_day 取 UTC+8 的业务日期。例如 pt=20260402 覆盖 4 月 1 日、2 日两天。来源必须提供完整版本历史，包括删除记录。同版更改映射会被阻断，身份换键需先单独迁移。运行片段和区域历史以完整快照为准，可更正或移除。

[changes.sql](incremental/changes.sql) 按完整明细分组，利用两份不同 pt 的存在性识别变化，区位变动也会改变事件明细。两侧均出现的相同行被排除。取新旧日期并集，同日多处变化仍只重建一次。[energy.sql](incremental/energy.sql) 和 [runtime.sql](incremental/runtime.sql) 从当前 DWD 汇总受影响日，再拼接上期未受影响日。无变化时复制上期时段，旧日已空时不复制旧行。全量模式不读取变更和日期表。

本版优化范围是 06/07 的聚合计算。上游仍读完整快照，差异检测和对账仍需扫描明细，08–12 重算以保证跨区去重及分母一致。实际扫描量和成本待 DEV 同负载验证。

## 平台依据

使用阿里云的 [ODPS SQL 节点说明](https://help.aliyun.com/zh/dataworks/user-guide/create-an-odps-sql-node/)、[时间参数规则](https://help.aliyun.com/zh/dataworks/user-guide/supported-formats-of-scheduling-parameters)、[同周期与跨周期依赖](https://help.aliyun.com/zh/dataworks/user-guide/scheduling-dependency-configuration-guide) 和 [FAILIF 函数](https://help.aliyun.com/zh/maxcompute/failif)。模板字段参考官方 [DataWorks Spec 固定版本](https://github.com/aliyun/dataworks-spec/tree/a92e8ae5d5bcd4d7c598ae8510f8ab2c897aad4b/spec/src/test/resources/version/1.x.y)。本地只验证结构与 SQL 适配结果。实际平台对象 ID、工作流导入、节点参数替换、跨周期实例生成及阻断效果需在 DEV 回查。
