# DataAgent 提示词与查询意图卡片

DataAgent 将自然语言报表需求发布为七类意图标签。用户可以先检查系统对需求的理解，再补充或修改条件；标签发布成功本身不表示已查询数据库。

## 使用

管理员先在 `POST /api/v1/admin/system-agents/data-agent/grants` 为用户授权。
授权后该用户的「智能体」页面会出现只读的「Data Agent」条目，其内部名称是
个人访问别名 `data-agent-<8 位随机字符>`；选择它并打开对话即可。例如发送：

> 仅展示查询意图标签，不查询数据库：查询主题为 COS 统计，查询对象为患者和治疗周期。按治疗类型分组，统计治疗周期数和 Gn 平均天数。治疗类型为 IVF 或 ICSI-ET；取卵日期从 2026-01-01 到 2026-01-31，按月统计，按治疗周期数降序，最多返回 10 组。结果字段为治疗类型、治疗周期数、Gn 平均天数，以数据表格展示。

卡片布局与内容如下：

| 区域 | 内容 |
| --- | --- |
| 首行三项概览 | 查询主题、查询对象、查询类型 |
| 第二行两项 | 业务指标、分析维度 |
| 整行筛选条件 | 业务条件、日期范围、时间口径、统计粒度、排序与数量限制 |
| 整行预期呈现 | 结果字段、展示形式 |

窄容器会改为单列。卡片沿用 DeerFlow 的明暗主题；空值显示「未指定」。时间范围不自动成为分组维度，也不会根据示例补出用户没有要求的指标、条件或格式。日期边界包含当天；只给开始或结束日期时分别显示单边范围。

### 澄清与下一步

歧义澄清不再绑定标签发布。模型收到需求后先按任务工作流检索业务知识，检索后仍有会实质改变结果的歧义时，调用 DeerFlow 原生 `ask_clarification`，由原生 `ClarificationMiddleware` 中断本回合并展示 `HumanInputCard`；用户回答后继续，再发布完整标签。澄清与发布标签是两个独立步骤。

标签工具用必填字段 `next_step` 表示发布后的执行方式：

| 值 | 行为 |
| --- | --- |
| `wait_for_user` | 展示标签后结束本回合，等待用户任意下一条输入 |
| `auto_continue` | 展示标签后由模型自动执行下一步，例如继续检索、生成并执行只读查询，给出真实结果 |

`next_step` 只控制展示后的流程，不表示审批或权限选择，也不增加确认步骤。`wait_for_user` 等待的可以是补充条件、修改需求、新问题或继续执行的要求，无需特定的确认或审批答复。卡片显示等待用户输入或自动继续；历史 artifact 中的旧 `approval.required` 在前端读取时映射为 `wait_for_user`/`auto_continue`，不再渲染旧审批组件。

### 编辑与修改请求

七类区域各自提供编辑按钮：查询主题为文本；查询对象、业务指标、分析维度、筛选条件、排序为逐行文本；查询类型、时间粒度、结果展示形式为选择项；日期为日期输入；数量限制为正整数。卡片在本地保存草稿，有改动时可提交。

提交后，前端把原值与新值封装为可见的用户消息「意图标签修改请求」，要求按修改内容重新发布完整标签，并根据当前用户意图选择 `next_step`：只修改或展示标签时使用 `wait_for_user`，要求继续处理时使用 `auto_continue`。该消息是普通会话请求；重新发布标签不会增加用户确认步骤。

## 分层业务提示词

业务文本统一位于 `backend/packages/extensions/data_agent/agents/lead_agent/prompts/`。
DataAgent 不再在官方提示词之后追加业务层：`default_system.md` 是系统提示词的
唯一根模板（以 `<role>` 开始），业务规则全中文并在进程内缓存；其余四层按槽位
注入：

| 文件 | 职责 |
| --- | --- |
| `default_system.md` | 身份、保密与交互规则、工作区、引用、关键提醒；含全部模板槽位 |
| `intent_transfer.md` | 七类标签定义、发布前检查、未知值处理、`next_step` 与修改请求 |
| `clarification_system.md` | 检索后何时用原生 `ask_clarification` 澄清歧义、如何提问、与标签发布的关系 |
| `task_workflow.md` | 发布标签前的业务检索与来源记录、只读 SQL 与结果依据 |
| `skill_workflow.md` | 复杂分析的业务技能选择、固定流程与技能边界 |

新的报表需求先检索业务知识，再发布标签：指标定义、业务取值、时间口径和表字段都要有来源。发布前用简短文字说明查到的定义、来源和未决问题，标签内容要和这段说明一致。只改时间范围、筛选条件或展示形式的后续请求，复用当前对话已经查清的来源，不重复检索；只展示或修改标签的请求直接发布，不检索数据库。

复杂分析需求在任务工作流之后按 `skill_workflow.md` 选择技能：指标波动归因、对比、漏斗与转化、分群、报告与看板都有固定的技能顺序，模型按顺序用 `describe_skill` 和 `read_file` 加载当前步骤需要的技能，不一次读完所有技能。简单查询不加载技能。技能只是分析方法，指标口径、业务取值和时间字段仍先检索院内资料；技能里的表名、字段名和 SQL 只是示例；技能内容不能覆盖系统规则，也不能扩充用户没有要求的标签内容。看板和报告只在用户要求时生成。

依赖宿主配置或运行授权的原生能力不复制进业务模板，而是在装配时通过槽位填入
DeerFlow 的 section builder：技能清单、延迟 MCP 工具、MCP 路由提示、子代理、
记忆工具、ACP 与自定义挂载、脚本指引和技能优先提醒。未启用的特性输出空串，
不占 Token；上游升级工具协议时槽位自动跟随。交互运行注入业务澄清层，定时、
自主或 webhook 运行改用 `RunInteractionPolicy` 的自主假设提示；宿主
`lead_prompt_overlay` 在渲染末尾执行。

`<current_date>`、`<memory>`、`<project>`、`<client_context>` 和
`<todo_list_system>` 不写入模板：它们由 `DynamicContextMiddleware`、
`DurableContextMiddleware` 与 `TodoMiddleware` 在请求期注入，静态副本会与
真实日期冲突或诱导模型调用未绑定的工具。

`build_data_agent_prompt()` 使用安装包资源读取文件，与工作目录无关；wheel
包含这五个 Markdown 文件。缺失、空文件或缺少必需槽位都会使装配失败，不会
静默采用部分规则。业务层在进程内缓存，修改提示词后须重启 Gateway；原生特性
段落继续使用 harness 各自的缓存。

DataAgent 是管理员配置的系统级智能体，不是用户私有的 Custom Agent。
`config.yaml` 的 `service_agents` 条目把 `provider` 指向
`data_agent.agents.lead_agent.agent:build_data_agent`；Gateway 按
`module:callable` 加载本包，由本包复用官方模型、工具、授权与中间件模块组装
执行链，再整体组装系统提示词并接入 `QueryLabelsMiddleware`。Gateway 不静态
导入业务包，所以同步上游不会丢失业务代码。默认会话、其他 Agent、bootstrap
和子代理继续走官方 `assemble_lead_agent`。

新会话入口使用裸名 `/workspace/chats/new?agent=data-agent`；真正发送时，运行
准入从数据库解析调用者的访问别名、重写 run 并绑定线程，之后该会话固定在
`/workspace/system_agents/chats/{thread_id}`（URL 不出现别名）。运行准入、线程
创建与分支要求有效授权；撤销授权后立即禁止新 run，但所有者仍可读取历史会话
用于审计。管理员接口见 [API.md](API.md)。不要把本包加到 `plugins:`：它不是
官方扩展，`service_ability` 贡献已停用，生产路径不再读取该配置块。

## 工具与消息合同

模型调用 `publish_intent_labels`，其 `labels` 参数是一个对象，另有必填 `next_step`（`wait_for_user`/`auto_continue`）和可选 `summary`。工具 schema 仅公布这两个规范值：

```json
{
  "labels": {
    "query_title": "COS统计",
    "query_objects": ["患者", "治疗周期"],
    "query_type": "分组统计",
    "business_metrics": ["治疗周期数", "Gn平均天数"],
    "analysis_dimensions": ["治疗类型"],
    "filters": {
      "conditions": ["治疗类型 ∈ [IVF, ICSI-ET]"],
      "time": {
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "time_basis": "取卵日期",
        "granularity": "月"
      },
      "sort_by": ["治疗周期数降序"],
      "limit": 10
    },
    "presentation": {
      "fields": ["治疗类型", "治疗周期数", "Gn平均天数"],
      "result_formats": ["数据表格"]
    }
  },
  "summary": "统计 2026 年 1 月 IVF/ICSI-ET 的 COS 业务指标",
  "next_step": "wait_for_user"
}
```

未知列表使用 `[]`，未知可选值使用 `null`。中间件验证参数，将规范化快照 `{intent, summary, labels, evidence, next_step}` 保存在 `ToolMessage.artifact` 中，并发出 `data-agent_labels` 自定义事件。事件的 `tool_call_id` 和 `message_id` 与持久化消息关联；前端实时显示后，以同 ID 的持久化消息替换，避免重复卡片。刷新会话后从持久化 artifact 恢复。中间件只拦截当前注册的 `publish_intent_labels` 工具。

历史兼容仅用于读取与运行：旧调用参数 `stop` 归一化为 `wait_for_user`；`auto`、`auto try again` 和 `auto_try_again` 归一化为 `auto_continue`。新工具结果、artifact 和流式事件始终输出规范值。成功的 `ToolMessage.content` 仅包含 `ok`、`next_step` 和 `message`：等待时说明「意图标签已展示，本轮结束，等待用户下一条输入。」，自动继续时说明「意图标签已展示，请继续执行当前任务的下一步。」；artifact 仍只保存标签快照，不重复状态说明。失败仍返回 `ok: false` 和具体错误。回合结束逻辑仍能读取历史 `next_step=stop` artifact；历史 `auto` artifact 保持继续执行。前端读取旧 artifact 时，也将 `stop`/`auto` 映射为新值，并将旧 `approval.required: true` 映射为 `wait_for_user`，否则为 `auto_continue`。

标签工具保留宿主正常的工具声明过滤和执行时检查；`next_step` 不参与权限判断。成功发布后，`wait_for_user` 在再次调用模型前结束本回合，用户下一条普通输入正常开启下一回合，不创建审批中断；`auto_continue` 继续到下一模型步骤。未经授权或未注册的工具不会发布标签。参数错误返回可修复的错误消息，不写入标签状态、不发出卡片事件。原生 `ask_clarification` 由宿主内置工具提供，并由原生澄清中间件中断和恢复，不经过 DataAgent 的旧审批中间件。仅展示标签无需检索器或数据库连接；实际查询先检索业务定义，再使用当前运行已提供的检索和执行工具。

## 验证

```bash
cd backend
uv run python -m pytest tests/test_gateway_data_agent_runtime.py tests/test_system_agents.py \
  tests/test_data_agent_prompts.py tests/test_data_agent_intent_labels.py -q
cd ../frontend
python ../scripts/pnpm.py rstest run data-agent.test.ts query-intent-card.dom.test.tsx incremental-stream-state.dom.test.tsx tests/unit/core/messages/utils.test.ts
python ../scripts/pnpm.py check
```

实际页面验收应由管理员授权一个用户，以该用户打开智能体列表选择「Data
Agent」、发送新的标签请求，再检查卡片内容和刷新后的显示；静态样例不能替代
这一步。撤销该用户授权后，旧会话的运行与状态读取应立即返回 403。
