# DataAgent 源码迁移记录

本文件记录从 `backend/packages/harness/deerflow/` 迁出的业务代码、对应目标和当前验证状态。端到端验收通过后，harness 中的 DataAgent 业务实现已删除；安装并启用扩展后，`agent_name=data-agent` 使用扩展路径，默认会话和私人 Agent 路径不变。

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
| `agents/service_agent/data_agent/{__init__,const,service_ability,service_config,service_state}.py` | `service/data_query/` |
| `agents/service_agent/data_agent/query_intent_approval_middleware.py` | `middlewares/query_intent_approval_middleware.py` |
| `agents/service_agent/data_agent/sql_stage_middleware.py` | `middlewares/sql_stage_middleware.py` |
| `agents/middlewares/query_labels_middleware.py` | `middlewares/query_labels_middleware.py` |
| `models/qwen_provider.py` | `models/qwen_provider.py` |
| `tools/builtins/ask_intent_approval_tool.py` | `tools/ask_intent_approval_tool.py` |
| `tools/builtins/entity_extract_tool.py` | `tools/entity_extract_tool.py` |
| `tools/builtins/query_labels_tool.py` | `tools/query_labels_tool.py` |

实体抽取提示词从工具模块拆到 `prompts/entity_extract.py`，工具模块改为从该模块导入，文本内容保持一致。

## 修改过的官方文件

| 源（harness） | 迁移方式 |
| --- | --- |
| `agents/human_input.py` | `integration/human_input.py`：复用官方校验并保留 `flow_id` |
| `agents/lead_agent/agent.py` | `integration/assembly.py`、`integration/subagents.py`：显式装配步骤与委派默认值 |
| `client.py` | `integration/assembly.py`：客户端上下文、缓存键和工具准备 |
| `agents/middlewares/delegation_ledger.py` | `integration/delegation_ledger.py`：原生 metadata 优先，兼容旧 SQL 错误信封 |
| `agents/middlewares/tool_progress_middleware.py` | `integration/progress.py`：审批工具加入默认豁免集合 |
| `agents/thread_state.py` | `integration/state.py`：`service_states` schema 与 reducer |
| `config/agents_config.py` | `integration/config.py`：保留 `service_ability` 字段的配置子类 |
| `config/extensions_config.py` | `integration/config.py`：`tool_name_prefix` 子类（与原默认一致） |
| `config/tool_progress_config.py` | `integration/config.py`：审批感知默认值 |
| `persistence/run/sql.py` | `integration/token_usage.py`：缓存 token 纯聚合 |
| `runtime/journal.py` | `integration/journal.py`：隐藏审批回复的持久化策略 |
| `runtime/runs/store/base.py` | `integration/token_usage.py`：响应 TypedDict |
| `runtime/runs/store/memory.py` | `integration/token_usage.py`：运行筛选与聚合 |
| `skills/review/analyzer.py` | `integration/skills.py`：公开 scanner 重导出，无策略变化 |
| `subagents/registry.py` | `integration/subagents.py`：原生 registry 重导出，无注册行为 |
| `tools/__init__.py` | `integration/tools.py`：迁后工具重导出 |
| `tools/builtins/__init__.py` | `integration/tools.py`：迁后工具重导出 |
| `tools/tools.py` | `integration/tools.py`：`entity_extract_tool` 内置候选 |

## 宿主接入边界

harness 已同步为官方 `upstream/main` (`4d7f770fd`) 的原样代码；官方不提供 `service_ability` 概念。当前接入方式是：

1. 本包以 editable 路径加入 `backend/pyproject.toml` 的 `extensions` 依赖组，Gateway 可以直接 `import data_agent`。
2. Gateway 的 SQL 执行模块和 Agents API 从 `data_agent.service.data_query.service_config` / `data_agent.service.registry` 导入配置合同和解析器。
3. 官方 `AgentConfig` 会丢弃未知 YAML 字段；`app/gateway/service_ability.py` 因此从 agent 的原始 `config.yaml` 读取 `service_ability` 块，再交给扩展校验。
4. 官方 harness 的 Lead Agent/Client 装配没有 service ability 钩子，`agent_name=data-agent` 的运行不会自动注入扩展工具、业务中间件或状态合并；这些运行期适配点仍未接入。

以下适配点仍未接入生产 Gateway/Client 路径：

1. 工具授权前后调用 `prepare_service_tools` / `validate_authorized_service_tools`。
2. 中间件 compose、schema 归一化和装配描述捕获前调用 `insert_service_middlewares`。
3. Full/delta 图与 `CheckpointStateAccessor` 使用 `get_data_agent_thread_state_schema` 返回的同一 schema。
4. Journal 的实时捕获和历史 branch seed 使用 `should_persist_human_input_message`。
5. Run store 完成自身授权筛选后调用 `aggregate_token_usage_rows`。
6. `SqlStageMiddleware` 需要宿主提供实现了 `SqlSnapshotValidator` 的快照校验器；Gateway 现有的 `SqlExecutionService` 使用 flow 合同，不能直接当作该协议使用。
7. 系统 Agent 授权、逐用户许可、记忆服务注入和提示词构造仍由宿主通用装配负责。

当前状态是“Gateway 的 DataAgent 配置解析已切换到本地扩展包，harness 与官方一致；扩展工具、业务中间件和状态合并尚未进入官方运行装配”。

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

## 验证

```bash
cd backend
uv run --no-sync python -m pytest \
  tests/test_sql_execution_router.py tests/test_sql_executor.py \
  tests/test_custom_agent.py tests/test_lead_agent_model_resolution.py \
  tests/test_qwen_provider.py -q
```

`tests/test_data_agent_extension.py::test_gateway_reads_service_ability_through_extension` 覆盖 Gateway 通过扩展解析原始 `service_ability` 配置的路径。

## 本地启用

本包已作为 editable 依赖登记在 `backend/pyproject.toml` 的 `extensions` 依赖组中，正常 `uv sync` / `uv run` 会安装并让 Gateway 直接导入。无需在 `config.yaml` 的 `plugins:` 中登记即可使用 Gateway 的 SQL 执行和 Agents API 配置解析。

`extension install()` 仍要求宿主支持 `service_ability` 贡献；官方 harness 不支持该贡献，因此不要把本包作为插件启用（会按 `required` 规则报错）。

## 已删除的废弃依赖

`table_rag` 本地实现及其启动包装、配置示例、Docker 服务、Skill、E2E 测试已按用户要求删除。`sqlrag_retrieve` 外部 MCP 接口保留；SQL 数据源绑定只依赖执行数据库 DSN。
