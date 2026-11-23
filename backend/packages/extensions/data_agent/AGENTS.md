# DataAgent 扩展包 (`backend/packages/extensions/data_agent/`)

本包是 `data_agent.*` 的 DataAgent 业务实现，独立于官方 harness。Gateway
只在请求 `agent_name = "data-agent"` 且该 agent 原始 `config.yaml` 的
`service_ability` 解析成功时追加本包中间件；默认、bootstrap、子代理和私人
Agent 继续走官方 `assemble_lead_agent`。本包不复制图、不接管检查点、不注册
全局工具或中间件。

不要把本包加入 `config.yaml` 的 `plugins:`。官方 harness 没有
`service_ability` 注册合同，`extension.py` 的 `install()` 只服务于该合同，
写入 `plugins:` 会按 `required` 规则报错。Gateway 通过 editable 依赖直接
`import data_agent`。

## 目录

| 路径 | 职责 |
| --- | --- |
| `agents/lead_agent/` | 四层提示词装配；`agent.py` 持有 Gateway 追加的中间件描述与唯一类路径常量 |
| `agents/middlewares/` | `DataAgentRuntimeMiddleware` 注入业务提示词；`QueryLabelsMiddleware` 拦截标签工具 |
| `prompts/` | `soul.md`、`intent_route.md`、`clarification.md`、`retrieval_guide.md`，按此顺序读取 |
| `service/` | 能力配置、注册表、`service_states` schema/reducer 与业务状态机 |
| `tools/` | `publish_intent_labels` 工具与七类标签 schema |
| `models/` | `QwenChatModel` 提示词缓存适配 |
| `extension.py` | 扩展契约入口，仅旧宿主兼容测试使用 |

## 固定合同

- 工具名 `publish_intent_labels`；自定义事件 `data-agent_labels`。
- `next_step` 只输出 `wait_for_user` / `auto_continue`；旧值 `stop`、`auto`、
  `auto try again`、`auto_try_again` 只作为历史输入别名读取。
- artifact 键为 `{intent, summary, labels, evidence, next_step}`；消息 ID 为
  `query-labels:{tool_call_id}`。
- 持久化状态名、注册表键与能力选择名统一为 `data-agent`。

## 验证

```bash
cd backend
uv run python -m pytest tests/test_data_agent_extension.py tests/test_data_agent_prompts.py \
  tests/test_data_agent_intent_labels.py tests/test_data_agent_runtime_middleware.py \
  tests/test_data_agent_state_persistence.py tests/test_gateway_data_agent_runtime.py -q
uv run ruff check packages/extensions/data_agent
uv run ruff format --check packages/extensions/data_agent
```

`tests/test_gateway_data_agent_runtime.py` 覆盖约定路线：Gateway 解析
`service_ability`、追加配置式中间件、调用官方装配器、标签在真实图中短路或继续。

## 陷阱

- 移动 `agents/middlewares/runtime_middleware.py` 时必须同步
  `agents/lead_agent/agent.py` 的 `DATA_AGENT_MIDDLEWARE_CLASS_PATH`；Gateway
  在运行期才解析该路径，单元测试不会捕获遗漏。
- 提示词按固定文件名和顺序读取，缺层或空层直接失败，没有回退。
- `backend/pyproject.toml` 的 `extensions` 依赖组与 `pyproject.toml` 的
  `packages` 列表必须包含新增子包；editable 安装会掩盖遗漏，发布 wheel 不会。
- 本包 docstring 和面向模型的提示词用中文；harness 用英文，两边不要互相统一。
