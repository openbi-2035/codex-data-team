# 从零搭建一个数仓业务域

[项目首页](../README.md) · [数仓设计手册](architecture/README.md) · [智能体协作手册](codex-team/README.md) · [语义层设计](semantic/README.md)

本指南从一张**分组日达标率报表**出发，演示需求如何变成可验收的数据资产。练习使用[合成契约](../warehouse/inspection.md)。需要查看跨事实关联、SQL、版本切换或调度实现时，沿各节的设备能耗链接进入工程。

## 1. 准备仓库与协作环境

在项目根目录使用 Python 3.11+。仅阅读和执行数仓离线测试时使用标准库即可。运行语义层时按[依赖清单](../semantic/requirements.txt)单独安装。

```sh
python3 --version
python3 -B tools/codex-team/validate_agents.py
python3 -B tools/codex-team/validate_task.py
python3 -B tools/codex-team/build_task_index.py --check
python3 -B tools/codex-team/test_integration.py
```

在 Codex 中打开仓库根目录，核对 [AGENTS.md](../AGENTS.md)、[角色注册](../.codex/config.toml)和[角色指令](../.codex/agents/)。已有配置包括总控可调用的五个角色。静态检查应列出四个只读角色和一个可写工作区的 engineer。已安装 Codex 命令行且需要核对实际加载配置时，可额外运行 `python3 -B tools/codex-team/validate_agents.py --runtime`。实际调用与交付通过任务报告记录。

若从空仓库开始采用这套组织方式，先建立任务管理和架构规范，再按需添加业务域。

| 先后 | 需要准备的资产 | 何时可以继续 |
| --- | --- | --- |
| 第一步 | 根规则、角色配置、[团队模板与状态结构](codex-team/README.md)、[团队工具](../tools/codex-team/) | 能登记一项任务并核对角色边界 |
| 第二步 | [架构手册](architecture/README.md)、[数据契约](architecture/contract.md) | 需求、键和样例能被另一人独立复算 |
| 第三步 | 业务域目录、源数据样例、物理模型、测试 | 单批结果可重建，重复执行稳定 |
| 第四步 | 指标版本、语义绑定、消费接口 | 旧版可重放，新版差异有解释 |
| 第五步 | 调度、监控、恢复和环境绑定 | 数据、权限、资源及消费者验收就绪 |

本仓库的团队集成测试与语义样例引用历史合成输入。只抽取模板到空仓库时，要为新域另建样本、基线、入口和 CI 路径。保留本仓库完整结构即可复现已有测试。

## 2. 把报表需求写成可以核对的任务

假设检验负责人提出“每天看各组达标率，设备调组后按检验当时的组别统计”。先由总控登记范围，analyst 写出预期，architect 核对模型和来源。以下答案仅适用于练习。

| 需求问题 | 示例答案 |
| --- | --- |
| 谁用、怎样读取 | 检验负责人按列名读取内部日报，次日输入核对后刷新 |
| 一行是什么 | UTC 业务日与设备组的唯一组合，有有效检验才输出 |
| 一次检验是什么 | 单一来源内的一个事件编号。选择最高整数版本的完整记录后排除撤销 |
| 归属按哪个时间 | 事件时间。生效时刻包含，失效时刻不包含 |
| 计算如何复核 | 保留达标数和有效检验数，合并后相除，百分比保留两位，零分母返回空值 |
| 哪些行为会阻断发布 | 同版本内容冲突、有效事件漏联、重复命中历史区间、分组对账不一致 |

**任务卡记录这次要做什么，数据契约记录资产长期提供什么。** 用[任务卡模板](codex-team/task-template.md)登记本次授权、来源、分工和交付路径，用[契约模板](architecture/contract.md)维护字段类型、空值、历史、更新和服务范围。首次接入真实数据时重新确认项目、环境和最小访问范围。

## 3. 从一条更正记录确定模型

设备 X 在 12:00 从 A 组迁往 B 组。一条达标检验的发生时间由 11:59 更正为 12:00。若关联设备当前组别，历史日报会在迁移后跟着变化。应保留原始版本和设备组历史。

| 层次 | 练习中的行与键 | 关键处理 |
| --- | --- | --- |
| ODS | 一次来源投递，投递编号 | 保留事件编号、版本、操作、时间和结果 |
| DIM | 一段设备组历史，设备与生效时刻 | 时间区间不重叠，开放区间允许无失效时间 |
| DWD | 一次有效检验，事件编号 | 先选版再过滤撤销，按事件时间唯一匹配组别 |
| DWS | 日期与设备组 | 计算达标数和有效数，保留分子分母 |
| ADS | 供日报读取的日期与设备组 | 输出组件和达标率，固定单位、精度、列序和权限 |

历史关联的核心条件如下。完整实现还应校验未命中和多次命中。

```sql
e.device_id = g.device_id
AND e.event_time >= g.valid_from
AND (g.valid_to IS NULL OR e.event_time < g.valid_to)
```

多过程建模时，把每个过程作为总线矩阵的一行、共享维度作为列，明确角色与历史有效期。若明细粒度不同，先分别汇总到共同粒度再关联。参考[事实类型与总线矩阵](architecture/modeling.md)和[设备能耗模型](../warehouse/energy/model.md)。

<a id="first-task"></a>

## 4. 从角色分工到第一项研发任务

只想学习时，可直接使用[首页](../README.md)的只读练习。决定创建任务后，下面的示例在工作区新增一张任务卡，目录已存在时停止。实际接入请替换任务 ID 和业务内容。

```sh
task_dir=docs/codex-team/tasks/general/inspection-daily-v1
mkdir "$task_dir" && cp docs/codex-team/task-template.md "$task_dir/task.md"
```

将模板中的待填项改为第 2 节已确认的信息。多阶段开发按 L3 管理，初始状态可采用下方 JSON，保存到同一目录的 state.json。只有实际完成后才更新状态和证据路径。

```json
{
  "task_id": "inspection-daily-v1",
  "business_domain": "检验质量",
  "complexity": "L3",
  "status": "planned",
  "current_stage": "待核对业务需求和字段",
  "contract_version": 1,
  "owner": "总控",
  "environment": "offline",
  "roles": {
    "analyst": {"status": "pending"},
    "architect": {"status": "pending"},
    "engineer": {"status": "pending", "depends_on": ["analyst", "architect"]},
    "quality": {"status": "pending", "depends_on": ["engineer"]},
    "operations": {"status": "pending", "depends_on": ["quality"]}
  },
  "verification": {
    "static_review": "未执行",
    "actual_query": "不适用",
    "dev_execution": "未执行",
    "production_comparison": "不适用"
  },
  "blockers": [],
  "next_action": "确认指标定义与输入字段"
}
```

在 Codex 中可以使用以下任务说明。先由总控确认任务卡已填写，按实际环境调度角色。

```text
按 AGENTS.md 和 inspection-daily-v1 任务卡完成分组检验日报。
仅使用 warehouse/inspection.md 的合成契约，在本地构造可重放样例。
analyst 提交更正前后各组的分子分母，architect 核对键与历史区间。
总控合并结论后，将 warehouse/inspection/ 和 tests/inspection/ 分给 engineer。
请实现可重复运行的 SQLite 加工和集成测试，保留更正、撤销和重复投递场景。
quality 用原始样例独立复算，operations 检查重跑范围和恢复步骤。
总控记录实际执行者、版本、未验证项和验收结果，不连接云端。
```

每次交接按[交接模板](codex-team/handoff-template.md)登记输入、输出、文件负责人和解除条件。只读角色返回报告，由总控写入任务目录。遇到口径冲突先退回定义环节，遇到计算错误退回实现环节。已完成任务可参考[实际 V5 任务卡](codex-team/tasks/general/meter-energy-v5/task.md)与[验收记录](codex-team/tasks/general/meter-energy-v5/acceptance.md)。

## 5. 实现接入、重放与独立验收

先固定一批完整输入并保留基线。切到增量前，确认快照边界、版本顺序、删除表示和迟到范围。事件更正时取新旧业务日期与组别的并集，重算受影响分组，清除已无有效事件的汇总行，再与相同快照的全量结果核对。

| 验收场景 | A 组 | B 组 | 全部 |
| --- | --- | --- | --- |
| 更正前 | 1/2 | 9/10 | 10/12，83.33% |
| 更正为 12:00 | 0/1 | 10/11 | 10/12，83.33% |
| 重放更正批次 | 0/1 | 10/11 | 10/12，83.33% |

三次合计完全相同。验收时逐组比较键和两项计数，才能发现分组归属错误。撤销场景还需确认旧版本不会恢复。扩展检查见[边界样例](../warehouse/checks.md)、[数据接入](architecture/integration.md)及[故障恢复](architecture/operations.md)。

完成或恢复练习任务时执行以下命令。第一条会重新生成任务索引，后两条检查状态和索引一致性。

```sh
python3 -B tools/codex-team/build_task_index.py
python3 -B tools/codex-team/validate_task.py --resume inspection-daily-v1
python3 -B tools/codex-team/build_task_index.py --check
```

## 6. 把样例扩展成可维护的数仓

| 新需求 | 设计选择 | 可运行参考 |
| --- | --- | --- |
| 增加第二个事实过程 | 统一设备与时间粒度，分别汇总后再合并 | [SQL 工程](../warehouse/energy/maxcompute/README.md) |
| 改变指标口径 | 新版本、新服务清单、旧接口保留、单独比较差异 | [指标版本管理](architecture/metric-versioning.md) · [双版本案例](../warehouse/energy/metrics/README.md) |
| 提供智能体查询 | 声明术语、维度、关联与范围，精确绑定指标版本 | [设计](semantic/README.md) · [执行与验算](../semantic/README.md) |
| 上线运行 | 检查输入、资源、权限、时效、对账、恢复与回退 | [平台适配](architecture/platforms.md) · [治理](architecture/governance.md) · [调度案例](../warehouse/energy/maxcompute/scheduling/README.md) |

正式模型和实现按域放在 `warehouse/<domain>/`，语义定义放在 `semantic/domains/<domain>/`，测试放在 `tests/<domain>/`。现有语义 CLI 绑定 energy 域。接入新域时还需配套加载器、策略、模型、基线和查询测试。长期维护的契约与代码随业务域走，任务目录保留过程证据，完整交付报告放在业务域的 reports 目录。
