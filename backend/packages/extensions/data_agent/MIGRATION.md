# DataAgent 源码迁移记录

本文件记录 DataAgent 业务代码从 `backend/packages/harness/deerflow/` 迁到本包
的历史与当前接入方式。当前生产路径是 **系统 Agent 自有装配**：Gateway 从
`config.yaml` 的 `service_agents` 按 `module:callable` 加载
`build_data_agent`，由本包组装执行链。官方 `assemble_lead_agent` 不受影响。

## 历史基线

| 项目 | 值 |
| --- | --- |
| 本地起点 | `523919101` |
| 官方最新 | `2dc68b242` |
| 本地定制与官方的共同基线 | `13e6fc29e` |
| 本地 harness 差异 | 35 个文件（17 新增、18 修改） |

官方晚于共同基线的记忆、Windows 路径和子代理并发修复属于上游提交，不是
业务代码，迁移时未纳入本包。harness 现已整体替换为官方内容，扩展是业务
实现的唯一副本。

## 业务文件布局

| 源（harness） | 目标（本包） |
| --- | --- |
| `agents/service_agent/*`（能力配置、注册表、状态） | 已删除；改由 Gateway `system_agents` 承接授权与注册 |
| `agents/service_agent/data_agent/query_intent_approval_middleware.py` | 已删除；澄清改用官方 `ClarificationMiddleware` 与 `ask_clarification` |
| `agents/lead_agent` 的业务装配差异 | `agents/lead_agent/agent.py`（`build_data_agent` 统一入口） |
| 业务设置 | `config/data_agent_config.py`（`DataAgentConfig`） |
| 业务提示词组装（整体接管系统提示词 + 原生特性槽位） | `agents/lead_agent/prompt.py` + `agents/lead_agent/prompts/` |
| `agents/middlewares/query_labels_middleware.py` | `agents/middlewares/query_labels_middleware.py` |
| `models/qwen_provider.py` | `models/qwen_provider.py` |
| `tools/builtins/query_labels_tool.py` | `tools/query_labels_tool.py` |
| SQL 阶段与实体抽取中间件、审批工具 | 已删除；SQL 检索与执行改由 MCP server 提供 |

业务提示词统一使用 `agents/lead_agent/prompts/` 下的五层 Markdown
（`default_system.md`、`intent_transfer.md`、`clarification_system.md`、
`task_workflow.md`、`skill_workflow.md`）。`default_system.md` 是系统提示词的唯一根模板（以
`<role>` 开始），原生技能、延迟工具、MCP 路由、子代理、记忆工具、ACP/挂载等
段落通过槽位在装配时由 harness section builder 填入；`<current_date>`、
`<todo_list_system>` 等运行期上下文继续由中间件注入。

## 当前宿主接入边界

1. 本包以 editable 路径加入 `backend/pyproject.toml` 的 `extensions` 依赖组。
2. `config.yaml` 的 `service_agents` 条目声明 `provider:
   data_agent.agents.lead_agent.agent:build_data_agent` 与 `settings`。
   Gateway 启动时把定义同步到 `system_agent_definitions` 表；运行期按
   `module:callable` 加载，不静态 import 本包，因此同步上游不会产生业务导入
   冲突。
3. Gateway 的 `app/gateway/agent_factory.py` 只有一处分派：最终
   `agent_name` 命中服务 Agent 时，用 `provider(config, settings=...,
   app_config=...)` 构建图；否则调用官方 `assemble_lead_agent`。该文件带
   `LOCAL BUSINESS SEAM` 注释，是唯一需要在合并时人工核对的 Gateway 装配点。
4. 管理员通过 `POST /api/v1/admin/system-agents/{name}/grants` 授权用户，
   DB 表 `system_agent_grants` 记录每用户别名 `data-agent-<8 位随机字符>`。
   新会话入口使用裸名 `/workspace/chats/new?agent=data-agent`；发送时准入从
   数据库解析调用者的别名，重写 run 并绑定线程。运行准入、线程创建与分支要求
   有效授权；撤销后禁止新 run，但所有者仍可读取历史会话用于审计。
5. `agents/lead_agent/agent.py` 按官方顺序复用模型解析、工具加载、Layer-1
   授权、延迟工具、中间件构建、HITL、状态 schema 归一化与 `create_agent`；
   差异是系统提示词由本包整体组装（不再调用官方 `apply_prompt_template`）、
   `QueryLabelsMiddleware`、技能走官方 public 加载、无 `update_agent`、以及
   `service_agents` 提供的模型与工具设置。
6. harness 私有符号（下划线名）由 `agents/lead_agent/agent.py` 与
   `agents/lead_agent/prompt.py` 直接导入；上游重命名会在导入时暴露。

## 已删除的旧实现

以下路径已经删除，生产路径与测试都不再引用，不应恢复：

| 文件 | 旧用途 |
| --- | --- |
| `extension.py` | `service_ability` 扩展入口 |
| `service/` | 能力配置、注册表、`service_states` schema/reducer |
| `agents/middlewares/runtime_middleware.py` | 向官方装配追加提示词的旧中间件 |
| `skills/` | 私有 `service_skill` 注册表、内存加载、`skill_config` 选择与注入模板 |
| `agents/middlewares/task_guide_middleware.py` | 拦截 `load_task_guide` 并注入私有任务指南 |
| `tools/load_task_guide_tool.py` | 私有任务指南声明工具 |
| `deerflow-extension.json` | 旧扩展清单元数据 |
| `gateway/provider.py`、`gateway/assembly.py` 等 `gateway/` 目录 | 类路径 provider 与旧装配位置；已迁入 `agents/lead_agent/` |
| Gateway `app/gateway/service_ability.py`、`app/gateway/modules/sql_execution/` | 旧能力解析与直连 SQL 执行 |

旧 `service_ability` 合同在官方 harness 中不存在；把本包加入 `plugins:` 会
按 `required` 规则报错。

## 验证

```bash
cd backend
uv run python -m pytest \
  tests/test_gateway_data_agent_runtime.py tests/test_system_agents.py \
  tests/test_data_agent_intent_labels.py tests/test_data_agent_prompts.py \
  tests/test_data_agent_settings.py tests/test_qwenpaw_public_skills.py \
  tests/test_qwen_provider.py -q
uv run ruff check packages/extensions/data_agent
uv run ruff format --check packages/extensions/data_agent
```

完整回归使用 `make test` 与 `make test-blocking-io`。提示词层次、消息合同与
页面行为见 [DataAgent 提示词与查询意图卡片](../../../docs/DATA_AGENT_INTENT_LABELS.md)。

## 已删除的废弃依赖

`table_rag` 本地实现及其启动包装、配置示例、Docker 服务、Skill、E2E 测试已按
用户要求删除。`sqlrag_retrieve` 不再由 DataAgent 硬性要求：MCP 工具统一由
`extensions_config.json` 配置，旧的 `sqlrag_tool_name` /
`require_sqlrag_retrieve` 设置已删除；SQL 数据源绑定只依赖执行数据库 DSN，
位于 MCP server 侧。
