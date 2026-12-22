# 设备能耗语义层 V5.0–V5.2

[整体建设方案](../docs/semantic/overall-design.md) · [完整交付与独立验收](../warehouse/energy/reports/v5.0-v5.2-delivery-and-acceptance.md) · [通用设计](../docs/semantic/README.md) · [能耗工程](../warehouse/energy/README.md) · [V4 指标](../warehouse/energy/metrics/README.md) · [独立验收](../docs/codex-team/tasks/general/meter-energy-v5/acceptance.md)

从仓库根目录运行。Python 3.11+，依赖见 [requirements.txt](requirements.txt)。查询在内存中使用 V2 合成数据重建两期 V3.2 快照及 V4.1 新版日报，不需要云端账号。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r semantic/requirements.txt
source .venv/bin/activate
python -B -m semantic.cli validate
python -B -m semantic.cli query --file semantic/validations/query.yaml
python -B -m semantic.cli verify
python -B -m unittest discover -s tests/semantic -v
```

## 一、V5.0 资产与版本

| 入口 | 内容 |
| --- | --- |
| [域契约](domains/energy/domain.yaml) | 责任角色、时区、快照分区、V4 登记来源 |
| [L0 元数据](domains/energy/l0_metadata/metadata.yaml) | 仓库 22 张表、字段类型、pt、DDL 路径和静态加工来源 |
| [L1 术语](domains/energy/l1_glossary/terms.yaml) · [规则](domains/energy/l1_glossary/rules.yaml) | 13 项指标与 4 个维度的名称、别名和业务规则。公式来自 V4 具体版本 |
| [L2 语义模型](domains/energy/l2_semantics/) | 7 个实体、3 条关联、4 个维度、2 组字典、13 项算子绑定和 3 个查询模型 |
| [L3 基础本体](domains/energy/l3_ontology/energy.yaml) | 设备、历史归属、事件、片段和时段对象，属性沿实体追溯至 L0。动作仅登记 |
| [发布清单](domains/energy/releases/) · [冻结文件](domains/energy/versions.lock.json) | 1.0.0 与 2.0.0 引用 V4 的 15 份版本定义、两版区域服务、同一设备服务 |
| [Schema](schemas/) · [本地策略](policies/offline.yaml) | JSON Schema 2020-12 和跨文件校验，限制模型、快照、区域、设备和最大行数 |

L0 来自本仓库 SQL 格式的静态解析。按 DDL 识别列，在 INSERT OVERWRITE 脚本中查找已知 FROM/JOIN 表，包含全量和增量写入。动态 SQL、线上任务实例及实际字段权限需另行取证。元数据中的分区键与加工血缘以工程声明为准。

```bash
python -B -m semantic.cli metadata
python -B -m semantic.cli catalog
python -B -m semantic.cli resolve 峰电量
python -B -m semantic.cli impact --metric energy.peak_energy_wh@2.0.0
python -B -m semantic.cli diff 1.0.0 2.0.0
```

metadata 输出候选 L0。catalog 展开领域定义、V4 目录与发布映射。impact 沿指标依赖返回受影响的清单、消费者与语义版本。diff 比较两份语义发布对应的区域和设备指标版本，只有峰段用电量与占比变化。

## 二、V5.1 查询与编译

```mermaid
flowchart LR
    A[业务 DSL] --> B[结构、术语与策略校验]
    B --> C[清单与指标依赖解析]
    C --> D{请求粒度可直接命中}
    D -->|是| E[ADS 原版或新版]
    D -->|否| F[DWS 时段重算]
    E --> G[生成 SQL 与执行计划]
    F --> G
    G --> H[MaxCompute 预览]
    G --> I[本地快照与服务校验]
    I --> J[SQLite 查询和可追溯结果]
```

[请求样例](validations/query.yaml) 支持 YAML 或同结构 JSON。必填 domain、semantic_release、model、metrics、snapshot.pt。可选 dimensions、filters、order_by、limit。编码可用标准名称或唯一别名，指标可用 @ 显式指定与清单一致的版本。“能耗”会返回歧义错误，需明确为用电量或单位运行小时耗电量。时间使用带引号的日期或 UTC 整刻钟。日期及时间支持 eq、in、between（含两端），编码仅支持 eq 和 in。多个条件按 AND 合并。排序字段须出现在结果中。默认最多返回 100 行，策略上限 1000 行。

| 模型 | 指标 | 支持的维度 | 来源选择 |
| --- | --- | --- | --- |
| energy_zone | 区域清单 13 项 | business_day、zone | 日区域、日全区、全期全区可命中 ADS。跨日只按区等场景回到 DWS |
| energy_device | 设备清单 6 项 | business_day、device | 日设备命中 ADS，其他粒度回到 DWS |
| energy_efficiency | 区域清单 13 项 | business_day、device、zone、time_slot | 始终使用 DWS 设备刻钟层 |

等值固定的键可从分组省略。ALL 由规划器按汇总级别选择，禁止用户把它作为区域。跨日或跨区设备数按 asset_id 重新去重。比率先合并组件再除，零分母返回 NULL，空集不返回占位行。峰段从 V4 window 读取，北京时间左闭右开，分别为 17–20 点和 16–21 点。仅有运行时长的记录在原异常明细中，不进入设备用电时段。

```bash
python -B -m semantic.cli query --domain energy --release 2.0.0 \
  --metrics energy.energy_wh energy.peak_share --dimensions energy.zone \
  --biz-day 2026-04-01 --pt 20260402 --engine sqlite
python -B -m semantic.cli compile --file semantic/validations/query.yaml --engine maxcompute
python -B -m semantic.cli query --release 1.0.0 --model energy_efficiency \
  --metrics 设备数 峰段占比 配对率 --pt 20260402
```

第一条命令预期返回 North 300 Wh、South 750 Wh，新峰段占比均为 1。最后一条返回全期 2 台、0.513514、0.571429。计划提供 query_id、具体服务和指标版本、上游关系、字段来源、SQL 与待执行检查。query 另返回批次、行数及数据。每次执行重新构建样例，标识用于比对计划，不作为访问令牌。

### 关联与数据边界

[关联声明](domains/energy/l2_semantics/relations.yaml)约束已有加工路径。设备在 03 节点按网关和表号映射，查询前从有效事件按 asset_id 回查设备唯一性。历史区域按事件时刻匹配同一 pt 内的左闭右开有效区间。电量与运行时长先分别聚合至资产刻钟，再以用电侧左关联。查询复用已物化路径，不接受任意表名、SQL、Join 或自报身份。

本地执行校验 READY、关系基数、输入范围、区域两版及设备日报对账。若快照包含策略外的区域或设备，拒绝整份快照。策略对合成样例生效，未提供多租户行级裁剪或真实身份认证。MaxCompute 只输出预览 SQL。实际语义网关、MCP、服务端凭证隔离和生产强制访问属于后续阶段。

## 三、V5.2 验算与持续集成

[验算基线](validations/baseline_results/)按服务分开保存。原区域结果沿用 V2 expected.csv 的列值并映射为 V4 列名，新版仅将 4 月 1 日 16:45、20:00 对应的 300 Wh 纳入峰段，设备日报按原始片段和事件逐设备复算。空单元格代表 NULL。verify 分别比较 ADS 与 DWS，包含键、列序、行数和十进制结果，不从待测 SQL 更新基线。

```bash
python -B -m semantic.cli verify --domain energy --release 2.0.0
python -B -m semantic.cli manifest > /tmp/energy-semantic-candidate.json
diff -u semantic/domains/energy/versions.lock.json /tmp/energy-semantic-candidate.json
```

[原始输入复算](../tests/semantic/test_reference.py)另从四份 CSV 开始，按两期快照、两种峰段、两条查询路径逐项核对。测试还覆盖歧义、错误粒度、未授权请求、未就绪快照、异常关联及服务损坏。SQLite 用 REAL 适配 DECIMAL，云端大数精度与执行计划需单独验证。

[GitHub Actions](../.github/workflows/semantic-ci.yml) 在 PR 和 main 推送时运行。PR 以目标提交读取 V4 版本锁，目标已有 V5 锁时同时校验。首次引入需要审核初始清单和基线。锁记录静态语义文件、Schema、查询编译代码、策略、基线及被引用的 V4 定义。新增清单先生成候选锁，核实只有新增条目后再纳入版本控制。共用定义或编译器升级须保留旧版实现路径与引用，不能原地覆盖已冻结文件。设置必需状态检查由仓库管理员在分支保护规则中完成。
