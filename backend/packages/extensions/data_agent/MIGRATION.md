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

导入本包不会自动安装 hooks，也不会改变默认或私人 Agent。当前已接入的运行路径是：

1. `extension install()` 通过 `registry.service_ability()` 发布名为 `data-agent` 的能力贡献；持久化业务状态名 `data_query` 由 `state_names` 声明。
2. harness 的 `resolve_nested_service_ability_safely()` / `resolve_service_ability_safely()` 只解析已安装扩展贡献；`merge_service_states()` 使用扩展的状态合并函数。`SERVICE_ABILITY_REGISTRY` 仅作为空的宿主兼容入口保留，不再包含 DataAgent 实现。
3. 因此 `agent_name=data-agent` 的 Lead Agent 装配会使用 `data_agent.*` 的工具、中间件和配置模型；未安装扩展时不会回退到 harness 旧实现。
4. 扩展必须由扩展管理器安装并出现在 `config.yaml` 的 `plugins:` 中；仅把源码放在 `backend/packages/extensions/` 不会被宿主自动加载。

以下适配点仍未接入生产 Gateway/Client 路径：

1. 工具授权前后调用 `prepare_service_tools` / `validate_authorized_service_tools`。
2. 中间件 compose、schema 归一化和装配描述捕获前调用 `insert_service_middlewares`。
3. Full/delta 图与 `CheckpointStateAccessor` 使用 `get_data_agent_thread_state_schema` 返回的同一 schema。
4. Journal 的实时捕获和历史 branch seed 使用 `should_persist_human_input_message`。
5. Run store 完成自身授权筛选后调用 `aggregate_token_usage_rows`。
6. `SqlStageMiddleware` 需要宿主提供实现了 `SqlSnapshotValidator` 的快照校验器；Gateway 现有的 `SqlExecutionService` 使用 flow 合同，不能直接当作该协议使用。
7. 系统 Agent 授权、逐用户许可、记忆服务注入和提示词构造仍由宿主通用装配负责。

当前状态是“源码已迁移且 harness 业务实现已删除，`agent_name=data-agent` 的 service ability 选择、工具、业务中间件和状态合并全部由扩展提供”，其余宿主适配点尚未切换。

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

宿主仍保留三类非业务实现：

- `agents/service_agent/contracts.py`：通用 service ability 适配器协议。
- `agents/service_agent/config.py`：Gateway 手动 SQL 路由使用的 DataAgent 配置合同。
- `models/qwen_provider.py`：模型配置 `use: deerflow.models.qwen_provider:QwenChatModel` 的宿主 provider；扩展内保留迁移副本供独立安装使用。

## 验证

```bash
PYTHONPATH=backend uv run --no-sync --project backend python -m pytest \
  backend/tests/test_data_agent_extension.py backend/tests/test_sql_executor.py \
  backend/tests/test_sql_execution_router.py \
  backend/tests/service_agent/test-data-agent/test_data_agent_config.py -q
```

验收测试 `tests/test_data_agent_extension.py::test_data_agent_request_uses_extension_assembly_and_intercepts_labels` 覆盖 `agent_name=data-agent` 的真实 Lead Agent 装配和图执行，并断言标签工具由扩展中间件拦截。

另外使用 `git archive 2dc68b242` 的干净官方 harness 快照验证了本包全部模块可导入。

## 本地启用

源码目录不会被宿主自动加载。需要在仓库根目录安装并登记到 `config.yaml` 的 `plugins:`，然后重启 Gateway：

```bash
make extension-install SOURCE="$(pwd)/backend/packages/extensions/data_agent"
```

安装后 `agent_name=data-agent` 的 `service_ability` 解析会命中本包的 `data-agent` 贡献；移除插件后不再回退 harness 旧实现，DataAgent 请求会因缺少可用 service ability 而失败。

## 已删除的废弃依赖

`table_rag` 本地实现及其启动包装、配置示例、Docker 服务、Skill、E2E 测试已按用户要求删除。`sqlrag_retrieve` 外部 MCP 接口保留；SQL 数据源绑定只依赖执行数据库 DSN。
