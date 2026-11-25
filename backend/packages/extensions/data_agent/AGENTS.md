# DataAgent 扩展包 (`backend/packages/extensions/data_agent/`)

`data_agent.*` 是 Data-Agent 业务实现，独立于官方 harness。Gateway 从
`config.yaml` 的 `service_agents` 按 `module:callable` 加载
`data_agent.agents.lead_agent.agent:build_data_agent`，由本包自己组装
LangGraph 执行链；官方 `assemble_lead_agent` 仍是默认与私人 Agent 的路径。
Gateway 静态代码不 import 本包，所以同步上游不会丢失业务代码。

不要把本包加入 `plugins:`：它不实现官方扩展贡献。管理员按用户发放授权，授权行
携带访问别名 `data-agent-<8 位随机字符>`。裸名 `data-agent` 只是新会话入口和
运行选择器：用户在 `/workspace/chats/new?agent=data-agent` 发送请求时，
Gateway 才从数据库解析调用者的别名并绑定线程。

## 目录

| 路径 | 职责 |
| --- | --- |
| `agents/lead_agent/agent.py` | 统一装配入口 `build_data_agent(config, *, settings, app_config=None)` |
| `agents/lead_agent/settings.py` | `service_agents[].settings` 的校验模型 |
| `agents/lead_agent/toolset.py` | 声明中间件绑定的 `publish_intent_labels`；不维护 MCP 工具白名单或名称合同 |
| `agents/lead_agent/harness_compat.py` | 唯一引用 harness 私有符号的文件 |
| `agents/lead_agent/prompt.py` | 从头组装系统提示词：中文根模板 + harness 原生特性插槽 |
| `agents/lead_agent/prompts/` | 根模板 `default_system.md` 与三个业务层，按序读取 |
| `agents/middlewares/query_labels_middleware.py` | 声明并绑定 `publish_intent_labels` |
| `tools/query_labels_tool.py` | 标签工具与七类标签 schema |
| `models/qwen_provider.py` | `QwenChatModel` 提示词缓存适配 |

## 固定合同

- 系统提示词由 `build_data_agent_prompt()` 整体组装，`<role>` 是根结构，不调用
  官方 `apply_prompt_template`。原生特性槽位在装配时由 harness section builder
  填充；新增槽位要同时登记在 `prompt.py` 的 `_REQUIRED_TEMPLATE_SLOTS` 与模板中。
  宿主 `lead_prompt_overlay` 末尾执行。
- 运行期事实不写进模板：`<current_date>`、`<memory>`/`<project>`/
  `<client_context>`、`<todo_list_system>`（仅 `is_plan_mode`）由中间件注入。
  交互运行注入业务澄清层，非交互运行改用 `RunInteractionPolicy` 的自主提示。
- 工具名 `publish_intent_labels`；自定义事件 `data-agent_labels`。
- `next_step` 只输出 `wait_for_user` / `auto_continue`；旧值 `stop`、`auto`、
  `auto try again`、`auto_try_again` 只作为历史输入别名读取。
- 消息 ID 为 `query-labels:{tool_call_id}`；artifact 键为
  `{intent, summary, labels, evidence, next_step}`。
- 数据只经 MCP 访问：检索与 SQL 执行都由 MCP server 提供，工具由
  `extensions_config.json` 统一下发；本包不维护工具名合同，也没有数据库连接或
  直连执行模块。旧的 `sqlrag_tool_name` / `require_sqlrag_retrieve` 设置已删除。
- Skills 全部走官方 public 路径：`<skills.path>/public/<name>/SKILL.md`，由
  `get_enabled_skills_for_config` 加载、官方授权过滤后投影到
  `/mnt/skills/public/<name>/`。`skills.deferred_discovery: true` 时提示词只有
  `<skill_index>`，模型用 `describe_skill` 取详情；否则渲染完整元数据。本包不维护
  `service_skill` / `skill_config` 白名单。

## 验证

```bash
cd backend
uv run python -m pytest tests/test_gateway_data_agent_runtime.py \
  tests/test_system_agents.py tests/test_data_agent_intent_labels.py \
  tests/test_data_agent_prompts.py tests/test_qwenpaw_public_skills.py \
  tests/test_qwen_provider.py -q
uv run ruff check packages/extensions/data_agent
uv run ruff format --check packages/extensions/data_agent
```

`tests/test_gateway_data_agent_runtime.py` 覆盖真实 Gateway 路线：管理员授权、
裸名入口在发送时解析为别名、标签在 LangGraph 中短路或继续，以及撤销后禁止新
run 但保留历史读取。`tests/test_system_agents.py` 覆盖 Gateway 侧的注册表、
定义同步、授权与状态门禁。

## 陷阱

- 上游重命名 harness 私有符号时只改 `agents/lead_agent/harness_compat.py` 的
  导入；散落到 `agent.py` 会让一次同步失败变成多处失败。原生 section builder
  同此。
- 不要在 `agent.py` 重调 `apply_prompt_template` 或拼接业务层；也不要把
  `<current_date>`、`<todo_list_system>`、`skill_manage` 引导写回模板，它们由
  中间件和原生技能段落按运行期提供。
- `publish_intent_labels` 由 `QueryLabelsMiddleware` 声明，不能再加入
  `create_agent` 的显式工具列表，否则重复注册且 Layer-1 授权结果不一致。
  它必须出现在 `toolset.declared_business_tools()` 的授权候选里。
- 不要重新引入 `service_skill` / `skill_config` / `load_task_guide`。DataAgent
  的 skill 可见性只由顶层 `skills` 配置和官方授权过滤决定；`describe_skill`
  由 `build_skill_search_setup` 生成，并加入 Layer-1 授权候选。
- 修改 `DataAgentSettings` 字段必须同步 `config.example.yaml`；该模型
  `extra="forbid"`，多一个字段会让装配在运行期失败。`default_model` 写
  `all`/空值表示不限定；`mcp_plugins` 含 `"all"` 时设置模型会归一为不限，
  否则 Gateway 会把它当成插件 ID 过滤掉全部工具。
- 提示词按固定文件名和顺序读取，缺层或空层直接失败，没有回退。
- QwenPaw 派生的 public Skill 保留脚本和 `references/`、`resources/`；脚本路径写
  `/mnt/skills/public/<name>/...`，不要改回 `<skill-dir>`。宿主工具名要换成
  DeerFlow 的 `ask_clarification` 或 MCP 检索/执行；QwenPaw 的 `execute_read`、
  `PlanCreate`、Context Manager 配方和 Session 产物目录不可用。
- `backend/pyproject.toml` 的 `extensions` 依赖组与 `pyproject.toml` 的
  `packages` 列表必须包含新增子包；editable 安装会掩盖遗漏，发布 wheel 不会。
- 本包 docstring 和面向模型的提示词用中文；harness 用英文，两边不要互相统一。
