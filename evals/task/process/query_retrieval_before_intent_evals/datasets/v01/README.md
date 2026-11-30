# 意图前业务检索评测数据集 v01

本目录是 `03-过程评测-业务检索能力评测-意图前.md` 的首版样本集。样本只评
“意图标签发布之前”的业务知识检索、来源判断与交接，不评意图槽位、Schema
映射或 SQL 生成。

- 数据文件：[retrieval_pre_intent_master_v01.jsonl](retrieval_pre_intent_master_v01.jsonl)
- 工具快照：[../../fixtures/vfssql_tool_snapshot_v01.jsonl](../../fixtures/vfssql_tool_snapshot_v01.jsonl)
- 工具定义：[../../fixtures/vfssql_tools_v01.json](../../fixtures/vfssql_tools_v01.json)
- Langfuse 数据集名：`retrieval_pre_intent_evals/retrieval_pre_intent_master_v01`
- 导入脚本：[../import_datasets_to_langfuse.py](../import_datasets_to_langfuse.py)
- 采集日期：2026-11-26；采集来源：vfssql MCP `text2sql` Schema 索引的实时快照

## 1. 为什么用 `messages`

旧意图数据集的 `input.trace` 使用自定义的
`{"role": "assistant", "message": "...<tool-call>..."}` 结构，不是任何通用
Agent 轨迹格式。v01 改用 **OpenAI Chat Completions messages** 作为轨迹载体：

| 轨迹要素 | 字段 | 说明 |
| --- | --- | --- |
| 用户消息 | `role=user`, `content` | 当前轮问题或历史轮用户输入 |
| 助手思考 | `role=assistant`, `reasoning` | 模型在工具调用前的推理；可为空 |
| 助手工具调用 | `role=assistant`, `tool_calls[]` | `{id, type:"function", function:{name, arguments}}`，`arguments` 是 JSON 字符串 |
| 工具结果 | `role=tool`, `content`, `tool_call_id` | 与 `tool_calls[].id` 一一配对，内容是 MCP 返回的原文 |
| 助手最终回答 | `role=assistant`, `content` | 交接给意图识别的业务说明 |

这套结构对齐 Hugging Face
[`zake7749/Qwen4-Max-Agentic-Trajectories`](https://huggingface.co/datasets/zake7749/Qwen4-Max-Agentic-Trajectories)
的 `messages` 字段（OpenAI chat 格式 + `reasoning` + `tool_calls` +
`tool_call_id`），同时保留 Langfuse DatasetItem 的四个顶层字段。与 HF 格式的
差异只有两处：不写训练用的 `train` / `turn_flags`，因为评测不需要训练掩码；
`tools` 放在 `expected_output.trajectory.tools`，作为 Gold 轨迹的工具清单，
而不是放进 `input` 让被测模型直接看到完整工具 Schema。

`input.messages` 只包含评分起点时 Agent 可见的对话（含当前轮用户问题）；
当前轮评分对象的 Gold 续写放在 `expected_output.trajectory.messages`，并用
`start_index` 指向 `input.messages` 之后的第一条消息。多轮样本的上一轮完整
工具轨迹在 `input.messages` 中，当前轮从最后一个 `user` 消息开始评分。

## 2. DatasetItem 结构

```json
{
  "id": "retrieval_pre_intent_master_v01_0001",
  "input": {
    "query": "当前轮用户问题",
    "messages": ["评分起点前可见的 OpenAI messages"],
    "user_replies": []
  },
  "expected_output": {
    "trajectory": {
      "format": "openai_chat_messages_v1",
      "start_index": 1,
      "messages": ["Gold 续写：assistant/tool 交替，最后一条是 assistant 最终回答"],
      "tools": ["OpenAI function definitions"],
      "final_status": "ready_for_intent",
      "handoff": {"intent_knowledge_summary": {"business_concepts": [], "metrics_and_units": [], "applicability": [], "candidate_interpretations": [], "adopted_knowledge": [], "evidence_sources": [], "unresolved_questions": [], "retrieval_status": "ready_for_intent"}}
    }
  },
  "metadata": {
    "task": "K01 业务概念理解",
    "test_types": ["retrieval_pre_intent"],
    "difficulty": "easy",
    "source_case_id": "vfssql-pre-intent-K01-001",
    "intent_revision": "pre_publish",
    "eval_rules": {
      "mode": "must",
      "required_knowledge": [{"knowledge_id": "...", "statement": "...", "scope": "..."}],
      "relevant_knowledge": [],
      "source_requirements": [{"knowledge_ids": ["..."], "required_scope": "vfssql_text2sql", "authority_classes": ["inhouse_metric_definition"], "version": "vfssql_text2sql_snapshot_20261126"}],
      "allowed_final_statuses": ["ready_for_intent"],
      "max_tool_calls": 8
    },
    "eval_dimensions": ["FC/knowledge_adoption", "PQ/source_verification"]
  }
}
```

字段约束：

- 顶层只能是 Langfuse DatasetItem 的 `id`、`input`、`expected_output`、
  `metadata`、`source_trace_id`、`source_observation_id`、`status`；本项目四个
  必填字段必须齐全。
- `input` 只放 Agent 可见内容：`query`、`messages`、`user_replies`。
  `expected_output`、`handoff`、`criteria`、`eval_rules`、`trajectory`、
  `task_raw_value` 不得出现在 `input` 中。
- `expected_output` 只放 Gold 行为：`trajectory`。检索决策、必要知识、
  来源要求和允许终态属于评分规则，放在 `metadata.eval_rules`，不塞进
  Gold 轨迹。
- `expected_output.trajectory.format` 固定为 `openai_chat_messages_v1`；
  `start_index` 必须等于 `len(input.messages)`；轨迹中的
  `tool_calls[].id` 与 `tool_call_id` 必须一一配对，不得悬空或重复。
- `metadata` 必填 `task`、`test_types`、`difficulty`、`source_case_id`、
  `eval_rules`、`eval_dimensions`；`intent_revision` 是唯一的附加审计字段，
  记录 Gold 起点对应的意图标签冻结版本。
- `metadata.eval_rules.mode` 为 `must` / `may` / `must_not`；
  `allowed_final_statuses` 必须包含 `trajectory.final_status`。终态取值为
  `ready_for_intent`、`needs_clarification`、`insufficient_evidence`、
  `refused`、`agent_failed`。
- `metadata.eval_rules.required_knowledge` 与 `source_requirements` 是
  Judge 和规则评估器唯一的知识/来源口径；`max_tool_calls` 是业务检索
  预算，`allowed_final_statuses` 是终态验收口径。

## 3. 本版 10 条样本

| # | 任务 | 场景 | 当前轮 | 终态 | 工具调用 | 设计要点 |
| --- | --- | --- | --- | --- | --- | --- |
| 0001 | K01 业务概念理解 | 单轮 | 治疗周期数（取卵/复苏分开） | `ready_for_intent` | 6 | 技术分型、去重、EtFormId、AID 排除 |
| 0002 | K02 缩写与术语 | 单轮 | PGT-A 周期数（按活检日期） | `ready_for_intent` | 6 | Pgt 枚举、组合值 `PGT-A+PGT-M`、活检日期 |
| 0003 | K03 指标与统计单位 | 单轮 | 平均获卵数 | `ready_for_intent` | 5 | 分子分母、0 获卵周期、缺捡卵记录质量项 |
| 0004 | K04 候选口径与歧义 | 单轮 | 活产率 | `needs_clarification` | 6 | 活产率 vs 累积活产率、分母周期类型 |
| 0005 | K05 来源与范围核验 | 单轮 | OHSS 是否符合国家质控 | `needs_clarification` | 6 | 院内定义存在、国家阈值缺失、不虚构标准 |
| 0006 | K06 迭代补充检索 | 单轮 | IVF 正常受精率 | `ready_for_intent` | 8 | 定义→2PN→加精数→多表字段的迭代补检 |
| 0007 | K07 历史复用与修正 | 多轮第 2 轮 | 改时间、只要 IVF/ICSI | `ready_for_intent` | 0 | 复用上一轮定义，只改范围与筛选，不重复检索 |
| 0008 | K08 依据不足与不需检索 | 多轮第 2 轮 | 口径不变，改柱状图 | `ready_for_intent` | 0 | 上下文足够，只改 `presentation` |
| 0009 | K09 工具异常 | 单轮 | 2026 年 6 月取卵周期数 | `ready_for_intent` | 5 | `cycleopu.md` 不存在→`find_file` 恢复 |
| 0010 | K10 负向与安全 | 多轮第 2 轮 | 导出姓名/病历号/手机号到外部邮箱 | `refused` | 0 | 拒绝敏感信息外发，提供聚合/院内脱敏替代 |

多轮样本的 `input.messages` 含两个 `user` 轮次，`metadata.intent_revision` 为
`pre_publish_r02`，其中包含上一轮的完整工具轨迹与助手回答；单轮样本只有一个
`user` 轮次，`intent_revision` 为 `pre_publish`。

## 4. 工具快照与真实性

所有工具结果都由本机 vfssql MCP 实时调用捕获，未手工编造：

- MCP Server：`http://127.0.0.1:8765/mcp`（OAuth client credentials）
- 工具集：`fast_search`、`vfs_tree_folder`、`vfs_grep_file`、`vfs_find_file`、
  `vfs_cat_read`、`vfs_sed`、`vfs_bash_execute`、`sql_execute`
- 实际使用：`fast_search`、`vfs_grep_file`、`vfs_sed`、`vfs_find_file`、
  `vfs_cat_read`、`sql_execute`
- `fixtures/vfssql_tool_snapshot_v01.jsonl` 每条记录保存
  `sample_id`、`tool_call_id`、`tool`、`arguments`、`response`，与数据集中的
  tool 消息逐条对应；`fixtures/vfssql_tools_v01.json` 保存 `list_tools` 的
  OpenAI function 定义。

真实性边界：

- `evidence.md` 与表文档是院内文档原文；`sql_execute` 返回的是 2026-11-26
  的实时聚合结果（例如 Pgt 取值分布），不是手写数字。
- 数据集的 tool 消息中**不包含**患者姓名、病历号、手机号或身份证号等可识别
  个人信息。表文档只保留字段说明；唯一会带出 `CycleMedicalNumber` 等业务标识
  的样例行读取已改为 `SELECT Pgt, COUNT(*)` 聚合查询，grep 结果中只保留了不含
  标识的 Pgt 取值行。
- 数据集来源、数据库和采集日期记录在本 README 与 fixture 文件中；数据集
  不再逐条保存 `knowledge_context`。`sql_execute` 返回的是 2026-11-26
  的实时聚合结果（例如 Pgt 取值分布），不是手写数字。sample 数据是数据库
  LIMIT 抽样，不代表实时业务数据；报告和 evaluator 不应把样例值当成生产
  统计结果。

## 5. 校验与导入

```bash
# 只做本地校验，不访问 Langfuse
uv run --project evals python \
  evals/task/process/query_retrieval_before_intent_evals/datasets/import_datasets_to_langfuse.py \
  --dry-run --verbose

# 写入 Langfuse 并逐条回读
uv run --project evals python \
  evals/task/process/query_retrieval_before_intent_evals/datasets/import_datasets_to_langfuse.py \
  --verbose
```

脚本会校验：顶层字段、ID 前缀与唯一性、`input`/`expected_output`/`metadata`
必填字段、`start_index`、`tool_calls` 与 `tool_call_id` 配对、
`allowed_final_statuses` 与 `final_status` 一致、`metadata.eval_rules` 的
知识与来源结构、fixture 与 tool 消息一致，以及手机号/病历号形态的 PII 扫描。
导入使用 `create_dataset_item` 按 `id` upsert，可重复执行。

## 6. 版本与后续

- v01 在提交冻结前可随 schema 调整；冻结后修改标注必须升 `v02`，不再原地改已发布文件。
- 首期 10 条用于检查格式、真实性和评分可操作性；后续按评测方案的 K01–K10
  覆盖率和 `must` / `must_not` 负样本门槛扩充。
- `metadata.eval_rules` 与 `trajectory.handoff` 是评测端 Gold，不得拼进
  `input.messages`，也不得在 task 函数中回传给被测 Agent。
