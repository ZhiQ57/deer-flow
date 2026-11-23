# DataAgent 源码迁移记录

本文件记录从 `backend/packages/harness/deerflow/` 迁出的业务代码、对应目标和当前接入方式。端到端验收通过后，harness 中的 DataAgent 业务实现已删除。当前 Gateway 直接引用本地包，只有启用 DataAgent 能力的对应 lead 运行加载业务提示词与标签工具，其他运行保留官方装配。

## 基线

| 项目 | 值 |
| --- | --- |
| 本地起点 | `523919101` |
| 官方最新 | `2dc68b242` |
| 本地定制与官方的共同基线 | `13e6fc29e` |
| 本地 harness 差异 | 35 个文件（17 新增、18 修改） |

官方 `2dc68b242` 中晚于共同基线的记忆、Windows 路径和子代理并发修复属于上游新提交，不是本地业务代码，迁移时未纳入本包。

## 新增业务文件

| 源（harness） | 目标（本包） |
| --- | --- |
| `agents/service_agent/{__init__,config,contracts,registry,state}.py` | `service/` |
| `agents/service_agent/data_agent/{__init__,const,service_ability,service_config,service_state}.py` | `service/` |
| `agents/service_agent/data_agent/query_intent_approval_middleware.py` | 已删除；澄清改用官方原生 `ClarificationMiddleware` 与 `ask_clarification` |
| `agents/service_agent/data_agent/sql_stage_middleware.py` | `middlewares/sql_stage_middleware.py`（后续已删除） |
| `agents/middlewares/query_labels_middleware.py` | `agents/middlewares/query_labels_middleware.py` |
| `models/qwen_provider.py` | `models/qwen_provider.py` |
| `tools/builtins/ask_intent_approval_tool.py` | 已删除；不再保留审批工具 |
| `tools/builtins/entity_extract_tool.py` | `tools/entity_extract_tool.py`（后续已删除） |
| `tools/builtins/query_labels_tool.py` | `tools/query_labels_tool.py` |

上表记录迁移时的目标。后续已删除 `middlewares/sql_stage_middleware.py`、`tools/entity_extract_tool.py` 和 `prompts/entity_extract.py`；当前业务提示词统一使用 `prompts/` 下的四层 Markdown（`soul.md`、`intent_route.md`、`clarification.md`、`retrieval_guide.md`）。

## 修改过的官方文件（已收敛）

迁移时曾把 18 个官方文件的本地差异抽取为 `integration/` 适配器。核对标签显示路径后确认这些适配器均为休眠代码，已整体删除；当前只保留 `service_states` 的 schema 与 reducer。

| 源（harness） | 当前处理 |
| --- | --- |
| `agents/thread_state.py` | `service/thread_state.py`：`service_states` schema 与 `merge_service_states` reducer |
| `config/agents_config.py` | 不复制配置类；Gateway 的 `app/gateway/service_ability.py` 读取原始 `config.yaml`，官方 `AgentConfig` 仍丢弃未知字段 |
| `persistence/run/sql.py`、`runtime/runs/store/{base,memory}.py` | 删除缓存 token 聚合适配器，改用官方运行存储行为 |
| `runtime/journal.py`、`agents/human_input.py` | 删除历史消息持久化与澄清回复适配器，改用官方行为 |
| `skills/review/analyzer.py`、`subagents/registry.py`、`tools/{__init__,builtins/__init__,tools}.py` | 删除纯重导出，不再补丁宿主注册表或工具列表 |
| 其余装配、进度与委派账本差异 | 删除；提示词和标签只通过配置式中间件接入官方装配 |

## 宿主接入边界

harness 已同步为官方 `upstream/main` (`4d7f770fd`) 的原样代码；官方不提供 `service_ability` 概念。当前接入方式是：

1. 本包以 editable 路径加入 `backend/pyproject.toml` 的 `extensions` 依赖组，Gateway 可以直接 `import data_agent`。
2. Gateway 的 SQL 执行模块和 Agents API 从 `data_agent.service.service_config` / `data_agent.service.registry` 导入配置合同和解析器。
3. 官方 `AgentConfig` 会丢弃未知 YAML 字段；`app/gateway/service_ability.py` 因此从 agent 的原始 `config.yaml` 读取 `service_ability` 块，再交给扩展校验。
4. Gateway 的 `resolve_agent_factory` 返回 `app.gateway.agent_factory.assemble_gateway_agent`。它按最终运行上下文与真实所有者读取定义，仅对带 DataAgent 能力的 `data-agent` lead 运行，调用 `data_agent.agents.lead_agent.agent.build_data_agent_middleware_spec` 生成配置式中间件描述并追加到本次装配，随后调用未修改的官方 `assemble_lead_agent`。默认、bootstrap、子代理及未配置能力的私人定义沿用官方装配。
5. `DataAgentRuntimeMiddleware.tools` 只声明 `publish_intent_labels`，由官方装配统一授权；澄清复用官方内置 `ask_clarification` 和原生 `ClarificationMiddleware`，没有自定义审批中间件。模型请求使用包内四层业务提示词替换独立的原 SOUL 块，保留官方宿主规则、动态上下文与操作员提示词覆盖。提示词摘要写入装配策略参数。
6. 标签使用原生 `messages` 通道持久化 `ToolMessage.artifact`，无需额外业务状态 schema。实时事件提供相同消息 ID，前端以持久化结果替换临时卡片。`next_step=wait_for_user` 展示后结束本回合，等待用户任意下一条输入，无需确认或审批；`auto_continue` 展示后自动执行下一步。旧 `stop`/`auto` 及 `auto try again` 调用仍可运行，新结果统一输出规范值。文件式定义按用户路径优先读取；DB AgentStore 尚不支持原始 `service_ability` 字段桥接。

`integration/` 适配器删除后，以下行为不再由本包提供，全部回到官方实现：

1. 工具授权前后的 `prepare_service_tools` / `validate_authorized_service_tools`。
2. 中间件 compose、schema 归一化与装配描述捕获。
3. Journal 实时捕获和历史 branch seed。
4. Run store 的 token 过滤与聚合。
5. 技能扫描器、子代理 registry 与工具列表的重导出。
6. 系统 Agent 授权、逐用户许可、记忆服务注入和提示词构造仍由宿主通用装配负责。

当前标签路径已接入生产 Gateway：四层业务提示词、七类标签工具和 `next_step` 由本地扩展提供，歧义澄清复用官方 `ask_clarification`，工具授权、原生消息状态和检查点继续使用官方装配。完整的旧 SQL 阶段状态机、记忆后端切换及系统 Agent 许可机制不在本次接入范围。提示词层次、消息合同与页面行为见 [DataAgent 提示词与查询意图卡片](../../../docs/DATA_AGENT_INTENT_LABELS.md)。

## Harness 原始实现删除

以下文件在 ego-browser 端到端验收通过后从 harness 删除：

| 已删除文件 | 说明 |
| --- | --- |
| `agents/service_agent/data_agent/` | DataAgent 能力、配置、状态和 SQL/审批中间件实现 |
| `agents/service_agent/state.py` | 已无引用的旧状态合并实现 |
| `agents/middlewares/query_labels_middleware.py` | 标签中间件实现 |
| `tools/builtins/ask_intent_approval_tool.py` | 审批工具实现 |
| `tools/builtins/query_labels_tool.py` | 标签工具实现 |
| `tools/builtins/entity_extract_tool.py` | 实体抽取工具实现，宿主内置工具列表同步移除 |

随后 `backend/packages/harness` 已整体替换为官方 `upstream/main` 内容，`agents/service_agent/`（含 `contracts.py`、`config.py`、`registry.py`）和 `models/qwen_provider.py` 均已从 harness 删除。扩展内的 `data_agent/models/qwen_provider.py` 是唯一副本，模型配置应使用 `data_agent.models.qwen_provider:QwenChatModel`。

扩展包内的旧审批实现也已删除：`tools/ask_intent_approval_tool.py`、`middlewares/query_intent_approval_middleware.py` 及无引用的 `service/state.py`。`publish_intent_labels` 的 `next_step` 只表达“展示后结束本回合、等待用户下一条输入”（`wait_for_user`）或“展示后自动执行下一步”（`auto_continue`），不表示审批或权限选择；需要澄清时调用原生 `ask_clarification`。

## 验证

```bash
cd backend
uv run python -m pytest \
  tests/test_data_agent_extension.py tests/test_data_agent_prompts.py \
  tests/test_data_agent_intent_labels.py tests/test_data_agent_runtime_middleware.py \
  tests/test_data_agent_state_persistence.py tests/test_gateway_data_agent_runtime.py \
  tests/test_qwen_provider.py -q
uv run ruff check packages/extensions/data_agent
uv run ruff format --check packages/extensions/data_agent
```

`tests/test_gateway_data_agent_runtime.py` 覆盖约定路线：Gateway 解析原始 `service_ability`、追加配置式中间件、调用官方装配器，并验证标签在真实 LangGraph 图中的行为。完整回归使用 `make test` 与 `make test-blocking-io`。

## 本地启用

本包已作为 editable 依赖登记在 `backend/pyproject.toml` 的 `extensions` 依赖组中，正常 `uv sync` / `uv run` 会安装并让 Gateway 直接导入。无需在 `config.yaml` 的 `plugins:` 中登记即可使用 Gateway 的标签与提示词接入、SQL 执行模块和 Agents API 配置解析。

`extension install()` 仍要求宿主支持 `service_ability` 贡献；官方 harness 不支持该贡献，因此不要把本包作为插件启用（会按 `required` 规则报错）。

## 已删除的废弃依赖

`table_rag` 本地实现及其启动包装、配置示例、Docker 服务、Skill、E2E 测试已按用户要求删除。`sqlrag_retrieve` 外部 MCP 接口保留；SQL 数据源绑定只依赖执行数据库 DSN。
