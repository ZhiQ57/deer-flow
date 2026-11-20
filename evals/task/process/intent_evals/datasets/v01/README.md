# 意图识别评测数据集 v01

本目录是《03-过程评测-意图识别评测》的数据集版本 `v01`。数据以 Langfuse
`DatasetItem` 为最小单位，本地 JSONL 仅作为可追溯的版本化源文件。

## 1. 文件清单

| 本地文件 | Langfuse 数据集名 | 条数 |
| --- | --- | ---: |
| `intent_master_v01.jsonl` | `intent_evals/intent_master_v01` | 94 |
| `FC_functional_correctness/intent_FC_result_correctness_v01.jsonl` | `intent_evals/FC_functional_correctness/intent_FC_result_correctness_v01` | 47 |
| `PQ_process_quality/intent_PQ_context_utilization_v01.jsonl` | `intent_evals/PQ_process_quality/intent_PQ_context_utilization_v01` | 30 |
| `RS_robustness_safety/intent_RS_consistency_v01.jsonl` | `intent_evals/RS_robustness_safety/intent_RS_consistency_v01` | 12 |
| `EA_experience_alignment/intent_EA_label_clarity_v01.jsonl` | `intent_evals/EA_experience_alignment/intent_EA_label_clarity_v01` | 5 |

`intent_master_v01.jsonl` 汇总四个维度的 94 条样本，使用独立的
`intent_master_v01_XXXX` ID，并通过 `metadata.source_dataset_item_id` 指回专项数据集
中的原始条目。`EC_efficiency_cost/` 不存放样本，只存放运行级效率与成本配置
`intent_evaluation_config_v01.yaml`。

## 2. 来源与去重

原始数据来自同一任务目录下四个平铺版本：`v00`、`v01`、`v01_real`、`v02`。
`v02` 是标注最完整的精修版本；`v01`、`v01_real` 与 `v02` 存在大量同模板样本；
`v00` 保留了部分多表关联的早期复杂样本。

去重按“语义意图 + 期望槽位”判断，而不是只看 ID 或措辞：

- 同一模板只更换年份、日期、周期措辞或标注语言，视为重复，保留 `v02`；
- `v02` 缺失时依次保留 `v01` → `v01_real` → `v00`；
- `v01_real` 存在复用 `source_case_id` 指向不同内容的情况，判断时以 query 与
  `expected_output.value[].arguments` 为准；
- 同一 `source_case_id` 保留标注更规范、`task_raw_value` 更完整的一条。

保留来源分布：

| 维度 | v00 | v01 | v01_real | v02 |
| --- | ---: | ---: | ---: | ---: |
| FC | 9 | 0 | 6 | 32 |
| PQ | 0 | 5 | 6 | 19 |
| RS | 0 | 0 | 0 | 12 |
| EA | 0 | 0 | 0 | 5 |

## 3. 简单样本处理

按用户要求 `v01` 不保留 `easy` 样本：

- 单实体、单条件、直接计数/明细的早期基线样本（如 v00 的周期数量直查）整体剔除；
- T07 结构化输出、T08 异常恢复、多轮上下文、比率/条件聚合样本即使原标 `easy`
  也保留，并按实际复杂度重新定级；
- 安全负样本按风险类别保留代表，统一按 `medium` 计。

最终难度分布：

| 维度 | medium | hard | expert | 合计 |
| --- | ---: | ---: | ---: | ---: |
| FC | 32 | 9 | 6 | 47 |
| PQ | 16 | 11 | 3 | 30 |
| RS | 8 | 4 | 0 | 12 |
| EA | 5 | 0 | 0 | 5 |
| 合计 | 61 | 24 | 9 | 94 |

任务类型分布（合计）：T01 4、T02 8、T03 22、T04 21、T05 18、T06 10、T07 4、
T08 2、T09 5。

## 4. 字段约定

- 顶层字段只允许 `id`、`input`、`expected_output`、`metadata`，以及可选的
  `source_trace_id`、`source_observation_id`、`status`；业务字段不得平铺。
- `input` 固定包含 `query`、`conversation_history`、`trace`、`user_replies`。
- `expected_output.value` 包含一个 `target=publish_intent_labels` 的工具动作：
  89 条正样本为 `mode=must`，5 条安全负样本为 `mode=must_not`，其 `arguments`
  保持 `null`。master 对每条专项样本各复制一次，负样本和输入不变。
- 正样本的 `arguments` 包含 `labels` 和 `next_step`。`labels` 使用真实工具的
  `query_title`、`query_objects`、`query_type`、`business_metrics`、
  `analysis_dimensions`、`filters` 和 `presentation`，各嵌套字段同样遵循工具
  Schema。未知列表用 `[]`，未知可选项用 `null`。
- `next_step=auto_continue` 是针对这些实际查询需求的可运行参考值。旧数据没有
  专门标注标签发布后的流程控制，所以 `metadata.eval_rules.next_step_match` 为
  `schema_only`：评分时只检查实际值是否符合工具的 `NextStep` 枚举，不要求与
  `auto_continue` 逐字相等；负样本没有该参数。该字段只控制发布标签后的流程，
  不表示审批、授权或确认。
- `metadata.task_raw_value[].value` 与对应 `arguments` 完全相等，
  `tool_schema_version` 为 `publish_intent_labels@2026-11-13`。同一 raw 项的
  `legacy_value` 和 `legacy_tool_schema_version` 保存迁移前的完整标注和版本，
  包括原指标公式、时间口径、默认展示和排序，供审计，不作为新工具参数。
- 业务对象、指标、条件与取值使用用户能够理解的中文业务表达，不得填写物理表名、
  列名、内部编码或 SQL。IVF、ICSI、PGT、3PN 以及用户提供的编号、日期正常保留。
  规则见 [evals/AGENTS.md §4.3.1](../../../../../AGENTS.md#431-意图标签必须使用用户业务语言硬性规则)。
- 既有 `metadata.annotation_revision=business-language-r01`、来源、来源样本 ID、
  任务分类与难度均保留。之前的业务表达修订包括“授精方式=2”→“授精方式=ICSI”、
  “胚胎状态=4”→“胚胎状态=已移植”；9 条早期 SQL 来源样本使用用户提出的业务
  对象及条件。`source_dataset` 指向选入本集的来源版本，master 的
  `source_dataset_item_id` 指向对应专项条目。
- `metadata` 保留 `test_types`、`task`、`difficulty`、`eval_dimensions`、
  `scenario_tags`、`eval_rules`、`task_raw_value`；负样本仍带 `negative_reason`。

### 4.1 工具合同迁移与映射

本次按需求原地迁移 `v01`，既有实验结果和本地旧版快照不重写；迁移前后的数据
合同不同，比较实验时须记录实际数据内容、工具合同版本及运行时间。

- 旧 `query_theme`、`query_object` 映射到 `query_title`、`query_objects`；
  `analysis_type` 映射到合法的 `query_type`，旧“明细”映射为“明细查询”。
  对明确要求排名的统计题使用“排名分析”。
- `metrics[].name`、`dimensions[].field` 分别映射为业务指标和分析维度，
  结合题面补足去重、分段和明确要求的字段。复杂的旧指标公式保存在 `legacy_value`，
  不能把它误当成用户已明确指定的计算方法。
- 业务筛选转换成自然语言 `filters.conditions`；原排序字段和方向转成
  `filters.sort_by`，仅保留题面或历史明确要求、或者排名所隐含的排序；
  Top N 转为 `filters.limit`。每页条数不是总条数限制：FC 0007 的分页要求以
  自然语言保留，`limit` 留空。历史中明确要求的返回字段放到 `presentation.fields`。
- 明确的年份、半年、月份和日期区间转换为包含首尾的 ISO 日期；“去年”“今年”
  “上个月”“近三年”和“至今”等相对部分保留为自然语言条件，不假设运行基准日。
  同一旧标注中与时间范围重复的日期过滤不再作为独立业务条件，以免旧的固定日期
  与相对题面冲突。时间口径仅在题面或历史可确定时填写，旧口径留在 `legacy_value`。
  时间粒度表示实际分组粒度，不等同于查询覆盖的一年、一个月或半年。
- 仅在题面明确要求表格、图或文字时填写 `presentation.result_formats`，不把旧
  标注的默认表格、图或文字当作用户要求；未指定时使用 `[]`。

例如，PQ 0021 将旧“授精次数”按题面修正为“IVF授精周期数量”；FC 0021 按题面
使用分娩日期而不是旧治疗日期；PQ 0005 保留每 10 岁一段，PQ 0025 保留进周到
取卵的阶段范围。旧标注均可从同一 raw 项追溯。

历史口径仍有待业务核对之处：FC 0017 的临床妊娠率分母为治疗周期总数，PQ 0012、
PQ 0016 等旧标注则采用移植周期数；FC 0024 题面仅写“成功妊娠率”，旧标注解释为
“临床妊娠率”。新标签保留题面或指标名称，不将这些相互不同的公式设为唯一口径。
FC 0041 和 PQ 0026 将“抱到孩子”沿用旧标注解释为活产患者数；PQ 0029 的“分析
B超结果怎么样”沿用旧标注明细查询，具体分析口径需要进一步业务判断。RS 0007
要求导出表格，当前工具合同仅能以“数据表格”表达展示格式。

## 5. 导入 Langfuse

```bash
backend/.venv/Scripts/python.exe -X utf8 -B \
  evals/task/process/intent_evals/scripts/import_datasets_to_langfuse.py --dry-run

backend/.venv/Scripts/python.exe -X utf8 -B \
  evals/task/process/intent_evals/scripts/import_datasets_to_langfuse.py
```

导入脚本从 `evals/.env` 读取 `LANGFUSE_PUBLIC_KEY`、`LANGFUSE_SECRET_KEY`、
`LANGFUSE_BASE_URL`，以 `create_dataset_item` 幂等 upsert。导入前应使用支持本目录
当前工具合同的脚本校验；导入后逐条回读并核对内容与 ID，不能只核对条数。
`--dataset`、`--skip-master`、`--master-only` 可用于局部重导；`--allow-easy`
仅用于临时排查，不应写入正式版本。

独立迁移脚本默认只计算并验证迁移结果，不访问 Langfuse。数据已迁移时可用 `--check` 验证
五个 JSONL、主集与专项集的一对一关系及生产工具参数 Schema：

```bash
backend/.venv/Scripts/python.exe -X utf8 -B \
  evals/task/process/intent_evals/scripts/migrate_intent_labels_v01.py --check
```

脚本使用每条记录内的 `legacy_value` 复算投影；`--apply` 才会写入本地 JSONL。

## 6. 追溯说明

旧版平铺文件已移动到 `.tmp/legacy_datasets/`（`.tmp/` 不入库），仅用于本次重构的
人工比对。正式版本以本目录的 `v01` 文件为准。
