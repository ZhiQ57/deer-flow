# 专项智能体执行路径分析

日期：2026-11-12。范围：保留前端智能体页面与 `agent_name` 路由，分析后端更便捷、可扩展的专项智能体配置与执行路径。本文只做分析和方案设计，不修改运行时代码。

## 1. 结论

1. **官方没有废弃“智能体页面 + agent_name 路由”**。Custom Agent 仍是官方支持的机制，官方 Gateway 已经把 `assistant_id` 规范化成 `agent_name`，同时写入 `configurable` 和 `context`。前端每次请求再额外传一份 `context.agent_name` 是冗余的，不是官方要求。
2. **当前的不便主要来自后端装配层，而不是路由方式**。`service_ability` 是本地对核心 `lead_agent`、`DeerFlowClient`、Agents API、SQL 路由和两个 middleware 的侵入式扩展；同一个 `AgentConfig` 在多个入口被重复加载和解释。
3. **推荐的目标不是“每个智能体一个 LangGraph”**。官方是共享 `lead_agent` 工厂 + 按 `agent_name` 注入配置/SOUL。这个模式应保留，避免图缓存、运行生命周期和 IM/定时任务入口分叉。
4. **推荐分三阶段演进**：
   - 阶段一：把 `AgentConfig` 加载与运行时能力解析收敛到一个 `resolve_agent_runtime()`，消除重复加载和 DataAgent 专用 context key 的扩散。
   - 阶段二：把 `service_ability` 升级为通用 `runtime_profile` 配置块，DataAgent 作为第一个 provider；Agents API 只暴露安全的 `provider`/选择器，DSN、执行预算等仍由运维配置控制。
   - 阶段三：在扩展契约中增加 `AgentRuntimeContributor` 工具/运行时钩子，把 DataAgent provider 移到扩展包，核心只保留通用契约。
5. **最容易立刻改善体验的一步是存储布局**：当前 `backend/.deer-flow/agents/data-agent` 属于官方旧版共享布局，是只读回退路径；官方当前布局是 `{base_dir}/users/{user_id}/agents/{name}` 或 `agent_storage.backend: db`。把专项智能体迁到 per-user 或 DB 布局，UI/API 才能真正管理它。

## 2. 官方现状核实

### 2.1 Custom Agent 是官方机制

官方文档和代码都把 Custom Agent 描述为正式能力：

- `backend/docs/API.md` 说明 `assistant_id` 可以绑定 `lead_agent` 或 custom agent，并列出 custom-agent 聊天路由与导入导出格式。
- `docs/guide/im-channels.md` 明确说明：`assistant_id` 设为 custom agent 名称时，DeerFlow 仍走 `lead_agent`，并把该名称注入为 `agent_name`。
- `backend/app/gateway/services.py` 的 `resolve_agent_factory()` 对任何 `assistant_id` 都返回 `assemble_lead_agent`，路由发生在装配内部读取 `agent_name` 时。

因此，“动态注册 LeadAgent”本质上就是官方 shared-factory 模式，不存在被废弃的问题。真正需要改的是运行时能力的挂载方式。

### 2.2 Gateway 已经负责 agent_name 路由

`build_run_config()` 的关键行为：

- `custom_agent_name(assistant_id)` 会 trim、转小写、把 `_` 转成 `-`，并要求结果为 `[a-z0-9-]+`。
- 非默认 `assistant_id` 会被写入 `configurable.agent_name` 和 `context.agent_name`。
- 如果调用方已经显式传入 `agent_name`，该值优先于 `assistant_id` 派生值。
- 同时设置 `run_name`，便于运行记录按智能体归类。

这意味着前端只要把 `assistantId` 设为 `agent_name`，后端就足以加载对应的 `config.yaml` 和 `SOUL.md`；`context.agent_name` 只在兼容旧调用方或需要显式覆盖时才有意义。

### 2.3 官方 AgentConfig 字段

`AgentConfig` 已经覆盖了大部分专项智能体的声明式配置：

| 字段 | 作用 |
| --- | --- |
| `model` / `model_settings` / `thinking_enabled` / `reasoning_effort` | 模型与推理默认值 |
| `tool_groups` | 工具组白名单 |
| `skills` | 技能白名单；`None` 全部、`[]` 全禁 |
| `mcp_plugins` | MCP 安装实例选择；`None` 全部、`[]` 全禁 |
| `knowledge_scope` | 默认知识库范围 |
| `allowed_subagents` | 子代理白名单；`None` 全部、`[]` 硬拒绝 |
| `memory_enabled` | 是否启用记忆 |
| `github` | GitHub 事件绑定 |
| `display_name` / `description` | 展示信息 |

唯一不属于官方字段的是本地新增的 `service_ability`。它也是当前 DataAgent 运行时能力进入核心的唯一入口。

### 2.4 官方扩展契约的边界

官方扩展 API 已经提供：

- `MiddlewareContributor.contribute_middlewares(app_store, ctx)`，其中 `AgentBuildContext` 带 `scope`、`agent_name`、`model_name` 和 `HostPolicySnapshot`。
- `MiddlewarePlacement`，用语义位置（`MODEL_LOGICAL`、`TOOL_VISIBLE` 等）声明 middleware 的挂载位置。
- `AgentAssemblyObserver`，观察最终装配描述符。
- `TaskLifecycleContributor`，观察 lead/subagent 任务生命周期。
- `PluginContribution.tools`，注册插件级模型工具（按插件启用，不按智能体装配）。

**缺口**：扩展契约没有“按智能体贡献可执行工具、系统提示片段、运行上下文或完整运行时装配”的钩子。`MiddlewareContributor` 可以按 `agent_name` 条件挂 middleware，但 LangChain middleware 的 `wrap_model_call` 主要适合过滤/改写模型请求，不适合把新工具可靠地注册进 ToolNode 执行图。因此，DataAgent 的 `publish_query_labels`、`ask_intent_approval` 等业务工具仍需要宿主级装配钩子。

## 3. 当前实现盘点

### 3.1 请求与装配主链

```text
前端智能体页面
└─ useThreadStream(assistantId = agent_name)
   └─ POST /api/threads/{thread_id}/runs/stream
      └─ Gateway build_run_config()
         ├─ configurable.agent_name = agent_name
         └─ context.agent_name = agent_name
            └─ assemble_lead_agent()
               ├─ load_agent_config(agent_name, user_id)
               ├─ resolve_nested_service_ability_safely(agent_config)
               ├─ get_available_tools(...)
               ├─ service_ability.filter_tools(raw_tools)
               ├─ service_ability.build_tools()
               ├─ build_middlewares(..., service_ability=...)
               ├─ context["data_query_service_ability"] = ...
               ├─ context["data_query_sql_subagent_allowed"] = ...
               └─ create_agent(shared lead graph)
```

### 3.2 service_ability 的耦合面

`service_ability` 在 `backend/` 中约 80 处引用，集中在：

| 文件 | 引用数 | 角色 |
| --- | ---: | --- |
| `agents/service_agent/registry.py` | 24 | 注册表、解析、状态合并 |
| `agents/lead_agent/agent.py` | 23 | 工具过滤/构建、middleware、context 注入 |
| `client.py` | 14 | 嵌入式客户端重复装配与缓存键 |
| `agents/middlewares/query_labels_middleware.py` | 5 | 读取 `data_query_service_ability` |
| `app/gateway/routers/agents.py` | 4 | Agent API 返回脱敏 metadata |
| `app/gateway/modules/sql_execution/router.py` | 3 | 手动 SQL 路由解析能力 |
| `app/gateway/modules/sql_execution/run_context.py` | 2 | SQL run context 解析能力 |
| `agents/service_agent/data_agent/*` | 2 | provider 自身实现 |

核心问题不是引用数量本身，而是这些引用分布在多个层次：

- `assemble_lead_agent()` 负责加载 AgentConfig 并解析 service ability。
- `build_middlewares()` 在 `service_ability is None` 时再次 `load_agent_config()` 并解析，形成第二条装配路径。
- `DeerFlowClient._ensure_agent()` 重复加载 AgentConfig、解析 service ability、注入 `data_query_*` context、把 service ability 配置放进图缓存键。
- `agents.py` 只把 `service_ability` 作为只读 metadata 返回；`AgentCreateRequest` / `AgentUpdateRequest` 不接受它，因此 UI 创建的智能体无法成为 DataAgent。
- `sql_execution/router.py` 和 `run_context.py` 直接 `import DataAgentServiceAbility` 并做 `isinstance` 检查，Gateway 的 SQL 模块因此依赖具体业务类，而不是通用能力接口。

### 3.3 前端重复传递 agent_name

前端当前同时发送：

- `assistantId: agent_name`（`page.tsx` 的 `useThreadStream` 参数）。
- `context: { ...settings.context, agent_name }`。
- 提交时的 `runContext = { agent_name }`。
- `useThreadStream` 内部用 `context.agent_name` 生成新建 thread 的 optimistic metadata 和 `threads.update`。

后端 `build_run_config()` 已经从 `assistant_id` 派生并写入 `agent_name`，所以运行时不必再依赖前端 `context.agent_name`。但前端线程列表/缓存仍需要 `metadata.agent_name` 来分组，因此不能简单删掉；正确做法是把 metadata 的来源改成 `assistantId`，而不是 `context.agent_name`。

### 3.4 存储布局

`resolve_agent_dir()` 的解析顺序是：

1. `{base_dir}/users/{user_id}/agents/{name}/`（当前 per-user 布局）。
2. `{base_dir}/agents/{name}/`（旧版共享布局，只读回退）。

`backend/.deer-flow/agents/data-agent` 属于第 2 种旧布局。官方当前推荐 per-user 布局，或 `agent_storage.backend: db`。旧布局能读，但不适合作为 UI 管理、多人使用或 DB 迁移的目标。

### 3.5 SQL 执行路径本身是合理的

当前有两条 SQL 路径，建议保留：

- 模型/子代理：`task -> sql-subagent -> sql_execute -> 外部 MCP`。
- 前端手动执行：`POST /api/threads/{thread_id}/sql/execute -> Gateway SQL 路由 -> Result Panel`。

`service_ability.sql_execution` 只服务于手动 SQL 路由，不应把 SQL 工具重新注入 AgentLoop。这个边界是正确的，后续重构只需要把“从 AgentConfig 读取 SQL 能力”改为通过通用 runtime provider/capability 获取。

## 4. 方案比较

| 方案 | 做法 | 优点 | 缺点 | 适用 |
| --- | --- | --- | --- | --- |
| A. 只补 API | 保持 `service_ability` 现状，把字段加进 Agents API 和导入导出 | 改动最小，快速让 UI 可配置 | DataAgent 逻辑仍散落在核心；API 暴露 DSN 等运维配置有权限风险 | 短期止血 |
| B. 通用 runtime_profile + 单一 resolver | 新增通用 `runtime_profile`，DataAgent 作为第一个 provider；统一 Gateway、Client、SQL 路由的解析 | 核心不再认识 DataAgent 键；新增专项智能体只需配置 + provider；可逐步迁移 | 仍需要核心维护 provider 契约；扩展性受限于核心 | **推荐先做** |
| C. 扩展钩子 + DataAgent 外置 | 在扩展 API 增加 `AgentRuntimeContributor`，DataAgent 作为 `plugins:` 扩展 | 最符合“扩展优先”；核心零业务逻辑；运维可控 | 需要新增工具/运行时钩子；扩展打包、信任和测试成本最高 | 目标架构，阶段三 |

推荐组合：**先做 B，再演进到 C**。B 解决当前 80% 的重复装配和耦合；C 解决“核心不应内置业务”的长期问题。不要直接跳到 C，因为当前扩展契约缺少可执行工具钩子，强行用 middleware 注入工具会把执行语义弄得更脆弱。

## 5. 推荐方案：通用 runtime_profile

### 5.1 配置形态

新增通用配置块，DataAgent 只是其中一个 provider：

```yaml
name: data-agent
description: 面向 Text2SQL / NL2SQL 的专业数据分析智能体
model: Qwen3.6-plus
tool_groups: [file:read]
allowed_subagents: [general-purpose, bash, sql-subagent]
skills: [table-rag-agent, data-analysis, chart-visualization]

runtime_profile:
  provider: data_query
  version: 1
  settings:
    enable_sql_rag: true
    table_rag_config: tablerag.yaml
    data_source_id: text2sql-mysql-local
    source_binding_mode: logical_data_source
    confirmation_mode: always
    sql_subagent_name: sql-subagent
    sql_execution:
      enabled: true
      database_type: mysql
      dsn_env: DATA_AGENT_MYSQL_DSN
      readonly: true
      statement_timeout_seconds: 10
      max_rows: 100
      max_cell_chars: 2000
      max_result_chars: 100000
      allowed_schemas: [text2sql]
```

兼容旧配置：

```yaml
# 过渡期兼容；新配置使用 runtime_profile
service_ability:
  type: data_query
  version: 1
  ...
```

解析优先级：`runtime_profile` > `service_ability`。两者同时存在时，前者生效并记录一次 deprecation warning；过渡期结束后删除 `service_ability` 别名。

### 5.2 核心契约

```python
class AgentRuntimeProfile(Protocol):
    name: str

    def validate(self, agent_config: AgentConfig) -> None: ...
    def filter_tools(self, tools: list[BaseTool], ctx: RuntimeBuildContext) -> list[BaseTool]: ...
    def build_tools(self, ctx: RuntimeBuildContext) -> list[BaseTool]: ...
    def build_middlewares(self, ctx: RuntimeBuildContext) -> list[AgentMiddleware]: ...
    def build_context(self, ctx: RuntimeBuildContext) -> Mapping[str, Any]: ...
    def public_metadata(self) -> dict[str, Any]: ...
```

`RuntimeBuildContext` 至少包含：

- `agent_name`
- `user_id`
- `agent_config`
- `app_config`
- `request_config` / `runtime_context`

`ResolvedAgentRuntime` 把“加载后的 AgentConfig + provider 实例 + provider 配置”放在一个对象里，供所有入口复用：

```python
@dataclass(frozen=True)
class ResolvedAgentRuntime:
    agent_name: str | None
    agent_config: AgentConfig | None
    profile: AgentRuntimeProfile | None
    profile_config: BaseModel | None
```

统一入口：

```python
def resolve_agent_runtime(
    agent_name: str | None,
    *,
    user_id: str | None,
    app_config: AppConfig | None = None,
) -> ResolvedAgentRuntime:
    ...
```

职责：

1. 只加载一次 `AgentConfig`。
2. 解析 `runtime_profile` 或旧的 `service_ability`。
3. 用 provider 自己的 Pydantic 模型校验 `settings`。
4. 返回不可变结果，供装配、客户端、SQL 路由复用。
5. 可按 `(agent_name, user_id, config_revision)` 做进程内缓存；配置变更时由现有 agent config revision / reset 机制失效。

### 5.3 装配点收敛

目标调用关系：

```text
resolve_agent_runtime()
├─ assemble_lead_agent()
│  ├─ tools = profile.filter_tools(base_tools) + profile.build_tools()
│  ├─ middlewares = base + profile.build_middlewares()
│  └─ context.update(profile.build_context())
├─ build_middlewares()   # 接收已解析结果，不再 load_agent_config
├─ DeerFlowClient._ensure_agent()
├─ GET /api/agents       # public_metadata()
└─ SQL execution router / run_context
   └─ profile 实现 SqlExecutionCapability 时提供 sql_execution 配置
```

具体迁移点：

| 位置 | 现状 | 目标 |
| --- | --- | --- |
| `assemble_lead_agent()` | 自行 `load_agent_config` + `resolve_nested_service_ability_safely` | 调用 `resolve_agent_runtime()` |
| `build_middlewares()` | `service_ability is None` 时再次加载 AgentConfig | 接收 `ResolvedAgentRuntime`；删除内部 fallback |
| `DeerFlowClient._ensure_agent()` | 重复加载、解析、注入 context、拼缓存键 | 复用 resolver；缓存键使用 provider 配置的规范化 JSON |
| `GET /api/agents` | 只读返回 `service_ability` | 返回 `runtime_profile` 脱敏 metadata，并保留旧字段别名 |
| `POST/PUT /api/agents` | 不接受 runtime 配置 | 只接受安全的 `provider`/选择器；完整 settings 仍由运维配置 |
| `sql_execution/router.py` | `isinstance(DataAgentServiceAbility)` | 通过 `SqlExecutionCapability` 协议获取配置 |
| `sql_execution/run_context.py` | 直接依赖 DataAgent 具体类 | 同上 |
| `query_labels_middleware.py` | 读取 `data_query_service_ability` | 读取通用 `runtime_profile` 或 provider 自己的子键 |
| `sql_stage_middleware.py` | 读取 `data_query_*` | 同上，过渡期保留旧键 |
| IM channel manager | 已按 `assistant_id` 路由 | 保持；需要能力判断时复用 resolver |

### 5.4 SQL 能力接口

不要让 Gateway SQL 模块依赖 `DataAgentServiceAbility`。增加一个窄接口：

```python
class SqlExecutionCapability(Protocol):
    @property
    def enabled(self) -> bool: ...
    @property
    def config(self) -> SqlExecutionConfig: ...
```

`DataQueryRuntimeProfile` 实现该接口；SQL 路由通过 `resolved.profile` 做 `isinstance(profile, SqlExecutionCapability)` 判断。这样 Gateway 只认识“可执行 SQL 的能力”，不认识 DataAgent 类型。

### 5.5 Agents API 的权限边界

`runtime_profile.settings` 里包含 `dsn_env`、`allowed_schemas`、`data_source_id` 等配置。这些不应无条件暴露给普通用户：

- `dsn_env` 指向 Gateway 进程环境变量。若允许用户任意指定，可能把 A 租户的智能体指向 B 租户的数据源。
- `allowed_schemas` 是数据库边界，不能由前端任意放宽。
- `sql_execution` 的超时、行数、结果预算是运维策略。

建议：

1. `runtime_profile` 保持非 managed 字段，由运维通过 `config.yaml` / DB 定义，UI 编辑其他字段时不会被覆盖。
2. Agents API 只新增可安全选择的 `runtime_profile.provider` 和一个受控的 `preset`/`data_source_id`；服务端用运维声明的 allowlist 校验。
3. 导入/导出只携带 `provider` 和非敏感选择器；`dsn_env`、凭据、执行预算不进入包。
4. `GET /api/agents` 继续只返回脱敏 metadata（类似现有 `service_ability.public_metadata()`）。

这样既能让 UI 方便地创建“数据查询智能体”，又不会把数据库权限下放给普通用户。

## 6. 前端改造建议

前端智能体页面和 `assistantId = agent_name` 保留。建议做三处小收敛：

1. `useThreadStream` 的 `context` 不再强行附加 `agent_name`。运行请求只依赖 `assistantId`；Gateway 会派生 `configurable.agent_name` 和 `context.agent_name`。
2. `useThreadStream` 创建 thread 时的 optimistic metadata 和 `threads.update` 改用 `assistantId` 作为 `agent_name` 来源，不再读 `context.agent_name`。这样线程列表分组能力不变，但只有一个事实来源。
3. `handleSubmitHumanInput`、`handleSubmit` 的 `runContext` 不再单独放 `agent_name`；如果某些旧接口仍需要，可在 API 层兼容，不要在前端复制三份。

`SidecarProvider` 如果会用 `agent_name` 创建独立线程，可以继续保留显式参数；它应该接收 `agentName`，而不是从运行 context 里推断。

这项改造不改变页面路由、不改变用户可见行为，只是把“智能体标识”从前端三处重复传递收敛为 `assistantId` 一处。

## 7. 分阶段实施步骤

### 阶段一：统一解析器（小到中等）

目标：行为不变，先消除重复加载和 DataAgent 键扩散。

1. 新增 `ResolvedAgentRuntime` 和 `resolve_agent_runtime()`。
2. `assemble_lead_agent()` 改为调用 resolver。
3. `build_middlewares()` 接收 resolved runtime；删除内部 `load_agent_config` fallback。
4. `DeerFlowClient._ensure_agent()` 复用 resolver；保持缓存键包含 provider 配置。
5. `GET /api/agents` 通过 resolver 生成 metadata。
6. 保留 `service_ability` 和 `data_query_*` 作为过渡别名。
7. 测试：
   - resolver 的 `runtime_profile`/`service_ability` 优先级和错误语义。
   - `load_agent_config` 在单次装配中只调用一次。
   - plain agent 不产生 runtime 工具/middleware/context。
   - DataAgent 的 SQL 工具过滤、审批 middleware、context 注入与现状一致。
   - 嵌入式客户端缓存键随 runtime 配置变化。

### 阶段二：runtime_profile 与 API（中等）

目标：让专项智能体成为可声明、可管理的配置，而不是手写核心字段。

1. `AgentConfig` 增加 `runtime_profile`，保留 `service_ability` 兼容别名。
2. 新增 `AgentRuntimeProfileConfig`（`provider`、`version`、`settings`）。
3. 把 DataAgent 的 `DataAgentServiceAbility` 改为 `DataQueryRuntimeProfile`，实现通用协议和 `SqlExecutionCapability`。
4. SQL 路由/run context 改用能力接口，删除对 `DataAgentServiceAbility` 的直接依赖。
5. Agents API 增加安全的 `provider`/preset 选择；完整 settings 保持运维控制。
6. 迁移文档和模板：`docs/agents/data-agent/config.yaml`、`docs/guide/data-agent 数据流走向.md`、Agents API 文档。
7. 前端 SQL 面板判断从 `agent.service_ability.type` 迁移到 `agent.runtime_profile.provider`；过渡期两者都支持。
8. 测试覆盖 API 创建/更新保留非 managed 字段、脱敏、allowlist 拒绝。

### 阶段三：扩展化（大）

目标：核心不内置 DataAgent 业务。

1. 在 `deerflow_extension_api` 增加 `AgentRuntimeContributor`：
   ```python
   class AgentRuntimeContributor(Protocol):
       def contribute_agent_runtime(
           self,
           app_store: ExtensionData,
           ctx: AgentBuildContext,
       ) -> AgentRuntimeContribution | None: ...
   ```
   `AgentRuntimeContribution` 至少包含 `tools`、`middlewares`、`context`、`public_metadata`，可选 `prompt_section`。
2. 宿主在 `_assemble_lead_agent()` 的基础工具之后、授权过滤之前合并贡献；贡献的工具必须进入 `create_agent(tools=...)`、授权候选和装配描述符。
3. `ExtensionRegistry` / `LoadedExtensions` 增加 contributor 桶和 `has_agent_runtime_contributors` 快路径。
4. 把 `DataQueryRuntimeProfile`、两个业务 middleware、两个业务工具和 SQL 能力实现移到扩展包；通过 `plugins:` 安装。
5. 核心只保留 `resolve_agent_runtime()` + 扩展钩子；删除 `agents/service_agent/data_agent/` 对核心的导入。
6. 扩展是运维控制的可信代码：仍按现有规则从可信来源安装，改扩展后重启 Gateway。

若团队暂不准备承担扩展打包成本，阶段三可以延后；阶段一和阶段二已经能把“新增专项智能体”的成本从“改核心 5 个文件”降到“新增一个 provider + 配置”。

## 8. 不建议做的事

1. **不要为每个专项智能体注册独立 LangGraph assistant**。官方共享 `lead_agent` 是有意的：图缓存、运行生命周期、审批回滚、IM/定时任务路由都围绕它设计。独立图会让这些路径分叉。
2. **不要恢复 `mcp_tools` 工具名白名单**。官方已经用 `mcp_plugins` 选择安装实例，工具面由模型自主决定；SQL SubAgent 的 `tools: [sql_execute]` 仍然保留，这是子代理自己的工具边界。
3. **不要把 SQL 执行重新注入 AgentLoop**。模型/子代理走外部 MCP；手动执行走 Gateway SQL 路由。两者不要合并。
4. **不要让用户直接写 `runtime_profile.settings`**。尤其是 `dsn_env` 和 `allowed_schemas`；只暴露受控选择器。
5. **不要让前端继续维护三份 `agent_name`**。`assistantId` 是唯一来源，metadata 从它派生。
6. **不要用 middleware 强行注入可执行工具**。middleware 适合过滤/改写模型请求，不适合改变 ToolNode 的可执行工具集；工具贡献应由宿主级 runtime 钩子完成。

## 9. 验收标准

阶段一/二完成后应满足：

- 同一 `(agent_name, user_id)` 在 Gateway、`DeerFlowClient`、IM 通道路径解析出相同的 runtime profile。
- `assemble_lead_agent()`、`build_middlewares()`、`DeerFlowClient` 不再各自加载并解释 `service_ability`。
- 核心代码中不再出现 `data_query_service_ability`、`data_query_sql_subagent_allowed` 以外的 DataAgent 专用键；阶段二后这些键收敛为通用 `runtime_profile`。
- Gateway SQL 模块不再 `import DataAgentServiceAbility`，只依赖 `SqlExecutionCapability`。
- UI 可以用 `runtime_profile.provider` 创建专项智能体；DSN、schema、执行预算仍由运维 allowlist 控制。
- 普通 custom agent 不产生任何 runtime 工具/middleware/context，行为与官方默认一致。
- 现有后端定向测试、前端 `pnpm check` 和相关组件测试通过；新增 resolver/API/扩展钩子测试。
- 文档明确：专项智能体优先用官方 `AgentConfig` 字段；运行时行为通过 provider/扩展表达；不通过修改 `lead_agent` 核心分支实现。

## 10. 参考位置

- Gateway 路由：`backend/app/gateway/services.py` 的 `custom_agent_name()`、`build_run_config()`、`resolve_agent_factory()`。
- Agent 配置：`backend/packages/harness/deerflow/config/agents_config.py` 的 `AgentConfig`、`MANAGED_AGENT_CONFIG_FIELDS`、`resolve_agent_dir()`、`load_agent_config()`。
- Lead 装配：`backend/packages/harness/deerflow/agents/lead_agent/agent.py` 的 `assemble_lead_agent()`、`build_middlewares()`。
- 嵌入式客户端：`backend/packages/harness/deerflow/client.py` 的 `_ensure_agent()`。
- DataAgent 能力：`backend/packages/harness/deerflow/agents/service_agent/registry.py`、`contracts.py`、`data_agent/service_ability.py`。
- Agents API：`backend/app/gateway/routers/agents.py` 的 `AgentResponse`、`AgentCreateRequest`、`AgentUpdateRequest`。
- SQL 路由：`backend/app/gateway/modules/sql_execution/router.py`、`run_context.py`。
- 扩展契约：`backend/packages/extension-api/deerflow_extension_api/contracts.py`、`placement.py`、`plugins.py`。
- 前端页面：`frontend/src/app/workspace/agents/[agent_name]/chats/[thread_id]/page.tsx`、`frontend/src/core/threads/hooks.ts`。
- 官方文档：`backend/docs/API.md`、`docs/guide/im-channels.md`、`docs/guide/subagents.md`、`backend/docs/CONFIGURATION.md`。
