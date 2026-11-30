# 外部应用对接指南（Gateway HTTP API）

本文面向需要在 DeerFlow 之外接入 Gateway 的调用方：

- **外部前端**：替换或扩展官方 Web 前端，展示会话列表、历史消息、流式对话、上传与产物。
- **外部服务**：由平台后端代终端用户调用会话/运行接口，或调用 `data-agent` 等系统智能体。
- **自动化脚本**：用个人访问令牌（PAT）批量创建会话、发起运行、读取结果。

本文把对接所需的接口定义直接写在这里；更完整的行为说明（项目管理、定时任务、渠道、技能等）见 [API Reference](../../backend/docs/API.md)。

---

## 1. 入口与路径

| 入口 | 说明 |
| --- | --- |
| `http://<host>:2026` | Nginx 统一入口。外部应用应只使用这个 origin |
| `/api/langgraph/*` | LangGraph 兼容路径，由 Nginx / Next.js 代理重写为 Gateway 原生 `/api/*` |
| `/api/*` | Gateway 原生路径。直连 Gateway `:8001` 时只能使用这一组 |

两条路径一一对应：`/api/langgraph/threads` 重写后就是 `/api/threads`，`/api/langgraph/runs/stream` 就是 `/api/runs/stream`。**推荐外部应用统一走 `:2026` 的 `/api/langgraph/*`**，这样 LangGraph SDK（Python / JS）可以直接使用；如果直连 `:8001`，请使用本文列出的 `/api/*` 原生路径。

> 路径重写不是 Gateway 自身的能力。Nginx 配置见 [docker/nginx/nginx.conf](../../docker/nginx/nginx.conf)；Next.js 开发代理见 `frontend/next.config.js`。

以下所有路径省略 Base URL。

---

## 2. 认证

### 2.1 三种方式怎么选

| 方式 | 凭证 | 适用场景 | 能访问什么 | 关键限制 |
| --- | --- | --- | --- | --- |
| 浏览器会话 | `access_token` Cookie + `csrf_token` Cookie | 外部 Web 前端的用户登录态 | 按用户角色授权的全部路由 | 需要处理 CSRF；跨站部署受 Cookie SameSite 限制 |
| Personal Access Token（PAT） | `Authorization: Bearer dfp_...` | 脚本、CI、后端自动化 | **仅** thread/run 生命周期路由和 projects 路由白名单 | 不能访问 agents/models/features/uploads/artifacts/thread messages 等路由；永远没有管理员能力；需要 SQLite/PostgreSQL |
| Internal Auth | `X-DeerFlow-Internal-Token` + `X-DeerFlow-Owner-User-Id` | 平台后端代终端用户调用（BFF、IM 网关） | 标准 thread/run 接口（仍受权限与 owner 检查） | 平台自己负责认证终端用户；**写请求仍需 CSRF 双提交**；共享密钥泄露影响大 |

选择建议：

1. **浏览器里的外部前端**：优先把前端和 Gateway 部署在同源（都由同一个 Nginx 暴露），使用浏览器会话。
2. **跨站前端**：不要让浏览器直接携带 DeerFlow Cookie 调 Gateway；在自家后端做 BFF，用 Internal Auth 转发。
3. **无用户交互的后端任务**：用 PAT，但要接受第 2.3 节的路由限制。

### 2.2 浏览器会话

#### 登录

```http
POST /api/v1/auth/login/local
Content-Type: application/x-www-form-urlencoded
```

| 表单字段 | 类型 | 说明 |
| --- | --- | --- |
| `username` | string | 登录邮箱 |
| `password` | string | 登录密码 |
| `remember_me` | bool | 可选，默认 `true` |

**响应 `200`**

```json
{
  "expires_in": 604800,
  "needs_setup": false
}
```

同时通过 `Set-Cookie` 写入：

- `access_token`：HttpOnly 会话 Cookie，后续请求自动携带。
- `csrf_token`：非 HttpOnly，供前端读取后放进请求头。

登录失败返回 `401`：

```json
{ "detail": { "code": "invalid_credentials", "message": "Incorrect email or password" } }
```

其他公开认证接口：

| 接口 | 说明 |
| --- | --- |
| `POST /api/v1/auth/register` | 自注册（`auth.local.allow_registration` 开启时）；body `{email, password, remember_me}` |
| `POST /api/v1/auth/logout` | 清 Cookie |
| `GET /api/v1/auth/setup-status` | 查询是否还需要创建首个管理员 |
| `POST /api/v1/auth/initialize` | 创建首个管理员（仅在无管理员时可用） |

#### 查询当前用户

```http
GET /api/v1/auth/me
```

**响应 `200`**

```json
{
  "id": "4f0c...",
  "email": "user@example.com",
  "system_role": "user",
  "disabled": false,
  "needs_setup": false,
  "oauth_provider": null,
  "permissions": ["threads:read", "threads:write", "runs:create", "runs:read"]
}
```

`permissions` 只在该接口返回，可用于前端隐藏无权限入口。

#### CSRF

所有 `POST` / `PUT` / `PATCH` / `DELETE` 请求（登录、注册、初始化、登出，以及 `/api/webhooks/*` 入站 webhook 除外）都必须带双提交令牌：

```http
X-CSRF-Token: <csrf_token Cookie 的值>
Cookie: csrf_token=<与 X-CSRF-Token 相同的值>
```

缺少或不匹配返回 `403`：

```json
{ "detail": "CSRF token missing. Include X-CSRF-Token header." }
```

携带 `Authorization` 头的请求（PAT）跳过 Cookie 双提交校验；使用 Internal Auth 的请求**不跳过**。

> 本地/测试环境可设置 `DEER_FLOW_AUTH_DISABLED=1` 关闭认证与 CSRF；该模式在显式生产环境（`DEER_FLOW_ENV=prod`）下无效，不要用于共享部署。

#### Cookie 与跨站

- `access_token` 为 `SameSite=Lax`，`csrf_token` 为 `SameSite=Strict`。
- 同站不同端口（例如 `localhost:3000` 调 `localhost:2026`）可以工作；不同站点之间浏览器不会发送这些 Cookie，必须改用 BFF + Internal Auth。
- 跨 origin 部署时设置 `GATEWAY_CORS_ORIGINS`，见第 2.5 节。

### 2.3 个人访问令牌（PAT）

PAT 只能用**交互式会话**创建（PAT 不能管理 PAT）。

#### 创建

```http
POST /api/v1/auth/pats
Content-Type: application/json
Cookie: <会话 Cookie（浏览器自动携带）>
X-CSRF-Token: <csrf_token Cookie 的值>
```

```json
{
  "name": "report-bot",
  "scopes": ["threads:read", "threads:write", "runs:create", "runs:read"],
  "expires_in_days": 90
}
```

**响应 `201`**

```json
{
  "id": "0f0c...",
  "name": "report-bot",
  "scopes": ["threads:read", "threads:write", "runs:create", "runs:read"],
  "expires_at": "2026-02-28T10:30:00Z",
  "created_at": "2026-11-30T10:30:00Z",
  "token": "dfp_..."
}
```

`token` 只返回这一次；服务端只存 SHA-256 摘要。`expires_in_days` 省略表示不过期（1–365）。

可用 scope：`threads:read`、`threads:write`、`threads:delete`、`runs:create`、`runs:read`、`runs:cancel`、`projects:read`、`projects:write`、`projects:delete`。PAT 只能收窄所属用户的权限。

#### 列表与撤销

列表和撤销同样要求**交互式会话**（PAT 不能管理 PAT）。

```http
GET    /api/v1/auth/pats
DELETE /api/v1/auth/pats/{pat_id}
```

#### 使用

```http
POST /api/threads/search
Authorization: Bearer dfp_...
Content-Type: application/json

{}
```

> 请求一旦携带 `Authorization` 头但校验失败，直接 `401`，不会回退到 Cookie。

#### PAT 路由白名单（重要）

PAT 请求采用**默认拒绝**：只有下列路由可达，其余一律 `403`（无论 scope 如何）。

| 路径 | 方法 |
| --- | --- |
| `/api/threads` | POST（创建） |
| `/api/threads/search` | POST（列表） |
| `/api/threads/{thread_id}` | GET / PATCH / DELETE |
| `/api/threads/{thread_id}/goal` | GET / PUT / DELETE |
| `/api/threads/{thread_id}/state` | GET / POST |
| `/api/threads/{thread_id}/compact`、`history`、`branches` | POST |
| `/api/threads/{thread_id}/move` | POST |
| `/api/threads/{thread_id}/runs` | GET / POST |
| `/api/threads/{thread_id}/runs/page` | GET（当前策略下被 `{run_id}` 规则命中，实际可用） |
| `/api/threads/{thread_id}/runs/stream`、`wait`、`regenerate/prepare`、`edit-regenerate/prepare` | POST |
| `/api/threads/{thread_id}/runs/{run_id}` | GET |
| `/api/threads/{thread_id}/runs/{run_id}/cancel` | POST |
| `/api/threads/{thread_id}/runs/{run_id}/join`、`messages`、`events`、`workspace-changes` | GET |
| `/api/threads/{thread_id}/runs/{run_id}/stream` | GET / POST |
| `/api/threads/{thread_id}/runs/{run_id}/artifacts/archive` | GET / POST |
| `/api/runs/stream`、`/api/runs/wait` | POST（无状态） |
| `/api/runs/{run_id}/messages`、`/api/runs/{run_id}/feedback` | GET |
| `/api/projects` 及其子路由 | 见 `backend/app/gateway/auth/pat.py` |

因此，**PAT 不能**：

- 读取会话消息列表：`GET /api/threads/{thread_id}/messages` 和 `/messages/page` 都不在白名单；
- 上传文件、下载产物、列出 agents/models/features；
- 执行任何管理员操作。

PAT 需要读取对话内容时，使用 `GET /api/threads/{thread_id}/state`（返回 `values.messages`）或 `POST /api/threads/{thread_id}/history`。

### 2.4 Internal Auth（平台后端代用户调用）

Gateway 侧配置：

```bash
export DEER_FLOW_INTERNAL_AUTH_TOKEN="<long-random-secret>"
```

每次请求携带：

| 请求头 | 必填 | 说明 |
| --- | --- | --- |
| `X-DeerFlow-Internal-Token` | 是 | 必须等于 `DEER_FLOW_INTERNAL_AUTH_TOKEN` |
| `X-DeerFlow-Owner-User-Id` | 需要用户隔离时必填 | 平台侧用户 ID；省略时归入 `default` 桶 |
| `X-CSRF-Token` | 写请求必填 | 与 `csrf_token` Cookie 相同 |
| `Cookie: csrf_token=...` | 写请求必填 | 双提交校验 |

Internal Auth 不创建 `users` 行，只把 owner 写进 `threads_meta.user_id` / `runs.user_id`；Gateway 只校验平台密钥，不校验 owner 是否是真实终端用户——**终端用户认证由平台负责**。

**写请求示例**

```bash
CSRF="$(openssl rand -hex 16)"

curl -s -X POST http://localhost:2026/api/threads \
  -H "X-DeerFlow-Internal-Token: $DEER_FLOW_INTERNAL_AUTH_TOKEN" \
  -H "X-DeerFlow-Owner-User-Id: platform_user_123" \
  -H "X-CSRF-Token: $CSRF" \
  -H "Cookie: csrf_token=$CSRF" \
  -H "Content-Type: application/json" \
  -d '{}'
```

> Internal Auth 不豁免 `CSRFMiddleware`。如果用外部 HTTP 客户端调用，务必同时发送匹配的 `X-CSRF-Token` 头和 `csrf_token` Cookie；两者取任意相同的随机值即可。

### 2.5 CORS、代理与 SSE

跨 origin 浏览器部署时设置：

```bash
GATEWAY_CORS_ORIGINS=http://localhost:3000,https://app.example.com
```

Gateway 对该白名单启用带凭据的 CORS，并额外暴露：

- `Content-Location`：新建运行的 `thread_id` / `run_id` 所在响应头。
- `X-Trace-Id`：请求追踪 ID。

反向代理要求：

- 不要压缩 `text/event-stream`。Gateway 已发送 `Cache-Control: no-cache, no-transform`、`X-Accel-Buffering: no`，自建代理也应关闭缓冲/压缩。
- SSE 连接可能长时间空闲，代理读超时需要覆盖完整对话时长。

---

## 3. 会话（Thread）接口

Thread 是 DeerFlow 的“会话/对话”对象。Thread ID 规则：1–64 个 ASCII 字母、数字、`-` 或 `_`；省略时由 Gateway 生成 UUID；显式传入已存在的 ID 时创建接口是幂等的，直接返回既有记录。

### 3.1 创建会话

需要 `threads:write`。

```http
POST /api/threads
Content-Type: application/json
```

```json
{
  "thread_id": null,
  "assistant_id": null,
  "metadata": {},
  "project_id": null
}
```

| 字段 | 说明 |
| --- | --- |
| `thread_id` | 可选；自定义 ID 必须符合上述规则 |
| `assistant_id` | 可选；普通智能体名或系统智能体**别名**。绑定系统智能体时不能传裸配置名 `data-agent`，见第 7 节 |
| `metadata` | 初始元数据；服务端保留键会被剥离 |
| `project_id` | 可选；把会话放入项目 |

**响应 `200`**

```json
{
  "thread_id": "abc123",
  "status": "idle",
  "created_at": "2026-11-30T10:30:00+00:00",
  "updated_at": "2026-11-30T10:30:00+00:00",
  "metadata": {},
  "values": {},
  "interrupts": {},
  "unread": null
}
```

### 3.2 搜索/列出会话

需要 `threads:read`。会话侧边栏使用的接口。

```http
POST /api/threads/search
Content-Type: application/json
```

```json
{
  "archived": false,
  "metadata": {},
  "project_id": null,
  "limit": 20,
  "offset": 0,
  "status": null
}
```

| 字段 | 说明 |
| --- | --- |
| `archived` | 严格布尔。省略=全部；`false`=未归档（含历史无标记记录）；`true`=已归档 |
| `metadata` | 精确匹配过滤，键和值类型受后端限制；非法值返回 `400` |
| `project_id` | 省略=不过滤；`null`=仅未分配项目的会话；字符串=该项目成员 |
| `limit` / `offset` | `1..1000` / `>=0`，默认 `100` / `0` |
| `status` | 可选，按 `idle` / `busy` / `interrupted` / `error` 过滤 |

**响应 `200`**：`ThreadResponse` 数组。

```json
[
  {
    "thread_id": "abc123",
    "status": "idle",
    "created_at": "2026-11-30T10:30:00+00:00",
    "updated_at": "2026-11-30T11:00:00+00:00",
    "metadata": { "deerflow_pinned": true },
    "values": { "title": "季度报表分析" },
    "interrupts": {},
    "unread": false
  }
]
```

- 列表中的 `values` 只带标题（`title`），不返回完整状态，适合侧边栏。
- `unread` 依赖 SQL 持久化（SQLite/PostgreSQL）；内存后端返回 `null`。
- 结果始终按当前认证用户过滤。

### 3.3 读取会话详情与状态

```http
GET /api/threads/{thread_id}
```

**响应 `200`**

```json
{
  "thread_id": "abc123",
  "status": "idle",
  "created_at": "2026-11-30T10:30:00+00:00",
  "updated_at": "2026-11-30T11:00:00+00:00",
  "metadata": {},
  "values": {
    "messages": [],
    "title": "季度报表分析",
    "artifacts": [],
    "thread_data": {},
    "sandbox": {}
  },
  "interrupts": {},
  "unread": null
}
```

`status` 取值：`idle`、`busy`、`interrupted`、`error`。`values` 是当前 checkpoint 的完整状态，可能较大；侧边栏请用 3.2。

只读取图状态（LangGraph 语义）：

```http
GET /api/threads/{thread_id}/state
```

```json
{
  "values": {},
  "next": [],
  "metadata": {},
  "checkpoint": {},
  "checkpoint_id": "1ef...",
  "parent_checkpoint_id": null,
  "created_at": "2026-11-30T11:00:00+00:00",
  "tasks": []
}
```

### 3.4 修改会话

```http
PATCH /api/threads/{thread_id}
Content-Type: application/json
```

```json
{
  "metadata": {
    "deerflow_pinned": true,
    "deerflow_archived": false,
    "custom_key": "custom_value"
  }
}
```

- `metadata` 合并写入，不会整体替换。
- `deerflow_pinned` / `deerflow_archived` 为 UI 组织标记；只修改这两个布尔键时不会刷新 `updated_at`。
- `owner_id`、`user_id`、项目 ID、来源标记、系统智能体绑定键等服务端保留键会被剥离。

**响应 `200`**：`ThreadResponse`。

### 3.5 删除会话

```http
DELETE /api/threads/{thread_id}
```

**响应 `200`**

```json
{ "success": true, "message": "Deleted local thread data for abc123" }
```

删除会移除 checkpoint、DeerFlow 管理的文件、元数据和所有用户的已读标记。会话仍在执行时返回 `409`。

### 3.6 历史 checkpoint

```http
POST /api/threads/{thread_id}/history
Content-Type: application/json
```

```json
{ "limit": 10, "before": null }
```

`limit` 为 `1..100`。只有最新一条带完整 `messages`；更早的条目只带标题和线程数据。用于分支/回放，不用于普通消息分页。

---

## 4. 消息历史

### 4.1 分页读取（推荐）

需要 `runs:read`。

```http
GET /api/threads/{thread_id}/messages/page?limit=50&before_seq=123
```

| 查询参数 | 说明 |
| --- | --- |
| `limit` | `1..200`，默认 `50` |
| `before_seq` | 向后翻页游标；省略表示从最新一页开始 |

**响应 `200`**

```json
{
  "data": [
    {
      "thread_id": "abc123",
      "run_id": "run-1",
      "event_type": "llm.human.input",
      "category": "message",
      "content": {
        "type": "human",
        "id": "msg-1",
        "content": "帮我分析这份报表"
      },
      "metadata": {},
      "seq": 101,
      "created_at": "2026-11-30T10:31:00+00:00",
      "feedback": null
    },
    {
      "thread_id": "abc123",
      "run_id": "run-1",
      "event_type": "llm.ai.response",
      "category": "message",
      "content": {
        "type": "ai",
        "id": "msg-2",
        "content": "好的，我先读取文件。",
        "additional_kwargs": {
          "turn_duration": 12
        }
      },
      "metadata": {},
      "seq": 102,
      "created_at": "2026-11-30T10:31:05+00:00",
      "feedback": {
        "feedback_id": "fb-1",
        "rating": 1,
        "comment": null
      }
    }
  ],
  "has_more": true,
  "next_before_seq": 101
}
```

约定：

- 页内按 `seq` 升序（旧→新）；整体是**向后翻页**。
- `has_more=true` 时，把 `next_before_seq` 作为下一次 `before_seq` 取更早的一页。
- 该接口不接受 `after_seq`，传入返回 `422`。
- 只返回与 Web UI 相同口径的可见消息：middleware 内部行、subagent 内部回复、被重新生成覆盖的旧 run 会被过滤。
- `content` 是 LangChain 消息的 `model_dump()`：`type` 为 `human` / `ai` / `tool` / `system`；多模态内容可能是数组；工具消息带 `tool_call_id`，AI 消息可能带 `tool_calls`。
- `feedback` 只挂在该 run 最后一条可见 AI 消息上，其余行为 `null`；`rating` 是整数 `1`（赞）或 `-1`（踩）。
- `turn_duration` 是 run 的实际耗时（秒），写在最后一条可见 AI 消息的 `content.additional_kwargs.turn_duration` 里，不是行的顶层字段。

### 4.2 旧版消息列表

```http
GET /api/threads/{thread_id}/messages?limit=50&before_seq=123&after_seq=100
```

返回同一行结构的数组，支持双向游标。新代码建议使用 4.1。

### 4.3 单次运行的消息

```http
GET /api/threads/{thread_id}/runs/{run_id}/messages?limit=50&after_seq=0
```

**响应 `200`**

```json
{ "data": [], "has_more": false }
```

### 4.4 持久化事件流

```http
GET /api/threads/{thread_id}/runs/{run_id}/events?limit=500&after_seq=0&event_types=message,llm.ai.response&task_id=...
```

返回该 run 的完整事件（调试/审计用），按 `seq` 递增；`limit` 为 `1..2000`。同一份数据也是断线恢复时重建 UI 的依据。

---

## 5. 发起运行与流式响应

### 5.1 请求体

流式、等待、后台创建三种运行接口共用同一请求模型：

```json
{
  "assistant_id": "lead_agent",
  "input": {
    "messages": [
      { "role": "user", "content": "帮我分析这份报表" }
    ]
  },
  "config": {
    "recursion_limit": 100,
    "configurable": {
      "thread_id": "abc123",
      "model_name": "gpt-4",
      "thinking_enabled": false,
      "is_plan_mode": false
    }
  },
  "context": {
    "locale": "zh-CN",
    "client": {
      "name": "my-external-frontend",
      "capabilities": { "artifacts": true, "charts": true },
      "preferences": { "chart": "present" }
    }
  },
  "metadata": {},
  "stream_mode": ["values", "messages-tuple", "custom"],
  "on_disconnect": "cancel",
  "multitask_strategy": "reject"
}
```

| 字段 | 说明 |
| --- | --- |
| `assistant_id` | `lead_agent`（默认）、自定义智能体名、或系统智能体配置名/别名 |
| `input.messages` | 用户输入；没有 `id` 时 Gateway 会补一个并在 run 记录与 checkpoint 中保持一致 |
| `config.configurable.thread_id` | 无状态接口用它续接会话；路径式接口以 URL 中的 `thread_id` 为准 |
| `config.configurable.model_name` | 覆盖默认模型 |
| `config.configurable.thinking_enabled` | 是否开启扩展思考 |
| `config.configurable.is_plan_mode` | 是否开启 TodoList 计划模式 |
| `context.locale` | `en-US` / `zh-CN`，控制本轮回复与记忆写入语言 |
| `context.client` | 告知智能体客户端能展示什么（产物、CSV、图表等），仅作为提示 |
| `stream_mode` | 支持 `values`、`messages-tuple`、`custom`、`updates`、`debug`、`tasks`、`checkpoints`；其他值返回 `422` |
| `on_disconnect` | `cancel`（默认，客户端断开即取消）或 `continue`（继续执行） |
| `multitask_strategy` | `reject`（默认）、`interrupt`、`rollback`；后两者对 PAT 需要 `runs:cancel` |
| `conversation_references` | 可选，最多 3 个显式引用的会话；需要 `read_conversation` 工具开启并要求 `runs:read`，详见 `API.md` |

不支持并返回 `422` 的选项：`webhook`、`stream_resumable=true`、`after_seconds`、`feedback_keys`、非空 `on_completion`、`if_not_exists="reject"`、`multitask_strategy="enqueue"`，以及未声明的 SDK 选项（如 `checkpoint_during`、`durability`）。

### 5.2 创建并流式运行

```http
POST /api/threads/{thread_id}/runs/stream
Content-Type: application/json
Accept: text/event-stream
Idempotency-Key: <可选>
```

**响应 `200`**：SSE 流，并带：

```http
Content-Location: /api/threads/{thread_id}/runs/{run_id}
Content-Type: text/event-stream
Cache-Control: no-cache, no-transform
```

无状态版本（自动创建 thread）：

```http
POST /api/runs/stream
```

`Content-Location` 中的 `thread_id`、`run_id` 必须保存；下一轮把 `thread_id` 放进 `config.configurable.thread_id` 即可续接。

curl 示例：

```bash
curl -s -D headers.txt -N -X POST \
  http://localhost:2026/api/threads/abc123/runs/stream \
  -H "Authorization: Bearer dfp_..." \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{
    "input": {"messages": [{"role": "user", "content": "你好"}]},
    "config": {"configurable": {"model_name": "gpt-4"}},
    "stream_mode": ["values", "messages-tuple", "custom"]
  }'
```

### 5.3 SSE 帧

每个事件形如：

```text
event: <name>
data: <json>
id: <可选>
```

| 事件 | data | 说明 |
| --- | --- | --- |
| `metadata` | `{"run_id": "...", "thread_id": "..."}` | 流的第一个事件 |
| `values` | 完整状态对象 | 含 `messages`、`title` 等，适合快照式渲染 |
| `messages` | `[消息对象, 运行元数据]` | 增量文本/工具调用；按 `id` 合并 |
| `custom` | 业务自定义对象 | 见下方 `type` |
| `updates` / `debug` / `tasks` / `checkpoints` | 对应 LangGraph 语义 | 按需请求 |
| `end` | `null` | 正常结束 |
| `error` | `{"name": "...", "message": "..."}` | 运行失败，通常后接 `end` |
| `gap` | `{"code": "stream_replay_gap", ...}` | 重放窗口不足；必须重读持久化状态 |
| `:heartbeat` | — | SSE 注释行，保活用，忽略即可 |

`messages` 事件的消息对象至少包含 `type`（`ai` / `tool` / `human`）、`id`、`content`；AI 增量文本按同一个 `id` 累积。工具调用在 `tool_calls` 中，工具结果在后续 `type="tool"` 的消息中。

`custom` 事件的 `type` 常见值：

- `data-agent_labels`：data-agent 发布的查询意图标签快照，结构为 `{type, tool_call_id, message_id, labels}`。
- `task_started`、`task_running`、`task_completed`、`task_failed`、`task_cancelled`、`task_timed_out`：子智能体任务进度。

外部前端可以忽略 `custom`，只用 `values` + `messages`；需要展示 data-agent 业务卡片时再消费。

**断线重连**：把最后收到的 SSE `id` 放进 `Last-Event-ID` 头重新订阅；若窗口已被裁剪，服务端先发 `gap` 并关闭订阅。此时应重新读取 `GET /api/threads/{thread_id}/state` 与 `GET .../messages/page`，再按 `gap.latest_available_event_id` 继续跟随，或重新加入流。`gap` 不会取消运行。

### 5.4 等待、后台运行、查询、取消、加入

| 接口 | 说明 |
| --- | --- |
| `POST /api/threads/{thread_id}/runs/wait` | 创建并阻塞到结束，返回最终状态；失败返回 `{"status": "error", "error": "...", "__error__": {...}}` |
| `POST /api/runs/wait` | 无状态等待版 |
| `POST /api/threads/{thread_id}/runs` | 后台创建，立即返回 `RunResponse` |
| `GET /api/threads/{thread_id}/runs` | 该会话全部运行（无分页，大对话慎用） |
| `GET /api/threads/{thread_id}/runs/page?limit=50&before_created_at=...&before_run_id=...` | 最新优先的键集分页；两个游标必须同时提供 |
| `GET /api/threads/{thread_id}/runs/{run_id}` | 单个运行详情 |
| `POST /api/threads/{thread_id}/runs/{run_id}/cancel` | 取消运行 |
| `GET /api/threads/{thread_id}/runs/{run_id}/join` | 从当前时刻加入运行流（观察者，不会取消运行） |
| `POST /api/threads/{thread_id}/runs/{run_id}/stream?action=interrupt\|rollback` | 先取消/回滚再订阅；需要 `runs:cancel`。`GET` 版本只观察，带 `action` 返回 `405` |

`RunResponse`：

```json
{
  "run_id": "run-1",
  "thread_id": "abc123",
  "assistant_id": "lead_agent",
  "status": "running",
  "metadata": {},
  "kwargs": {},
  "multitask_strategy": "reject",
  "created_at": "2026-11-30T10:30:00+00:00",
  "updated_at": "2026-11-30T10:30:05+00:00",
  "total_input_tokens": 0,
  "total_output_tokens": 0,
  "total_tokens": 0,
  "llm_call_count": 0,
  "lead_agent_tokens": 0,
  "subagent_tokens": 0,
  "middleware_tokens": 0,
  "message_count": 0,
  "stop_reason": null
}
```

运行状态：`pending`、`running`、`success`、`waiting_for_input`、`error`、`timeout`、`interrupted`。

### 5.5 幂等

线程级 `runs`、`runs/stream`、`runs/wait` 接受 `Idempotency-Key`（最长 255 字符）。同一个用户 + 同一个 `thread_id` + 同一个 key 重试时复用原运行，不会重复执行；请求内容变化返回 `409`。只应在“同一个用户动作的重试”时复用 key，新动作请生成新 key。

---

## 6. 智能体、模型与特性

以下接口 PAT 不可用（`403`），需要浏览器会话或 Internal Auth。

### 6.1 列出智能体

需要 `agents:read`，并且部署开启 `agents_api.enabled: true`。

```http
GET /api/agents
```

> 该路由受 `agents_api.enabled` 控制，默认 `false`。未开启时返回 `403 Custom-agent management API is disabled...`。需要外部应用发现智能体（包括 data-agent 别名）时，在 `config.yaml` 中设置 `agents_api.enabled: true`。

**响应 `200`**

```json
{
  "agents": [
    {
      "name": "data-agent-7f3a9c2e",
      "display_name": "数据问答智能体",
      "description": "面向业务数据的问答智能体",
      "model": null,
      "tool_groups": null,
      "skills": [],
      "allowed_subagents": null,
      "thinking_enabled": null,
      "reasoning_effort": null,
      "service_ability": null,
      "system_agent": true,
      "system_agent_name": "data-agent",
      "soul": ""
    },
    {
      "name": "research-lead",
      "display_name": "研究助手",
      "description": "自定义智能体",
      "system_agent": false,
      "system_agent_name": null,
      "soul": "..."
    }
  ]
}
```

- 系统智能体条目的 `name` 是**当前用户的个人别名**（`data-agent-<8 位>`），只读。
- `system_agent_name` 是运维配置的规范名（`data-agent`），可用于新建会话入口 URL，但**不要**拿它去创建绑定线程（见第 7 节）。
- 系统智能体排在自定义智能体之前。

### 6.2 列出模型

```http
GET /api/models
```

```json
{
  "models": [
    {
      "name": "gpt-4",
      "display_name": "GPT-4",
      "supports_thinking": false,
      "supports_reasoning_effort": false,
      "reasoning": { "thinking": "unsupported", "effort": null, "history": null, "source": "legacy" }
    }
  ]
}
```

### 6.3 特性开关

```http
GET /api/features
```

```json
{
  "agents_api": { "enabled": true },
  "browser_control": { "enabled": false },
  "mcp_tasks": { "enabled": false },
  "subagent_batches": { "enabled": false, "repository_available": false, "worker_running": false, "max_running": 0 },
  "conversation_references": { "enabled": false, "max_references": 3 },
  "knowledge_base": { "scope_selection_enabled": false },
  "scheduled_tasks": { "available": true, "running": true, "tool_enabled": false, "min_interval_seconds": 60, "group_notifications": false },
  "thread_activity": { "available": true },
  "run_inputs": false,
  "tool_approval": { "enabled": false, "default_mode": "ask", "allowed_modes": [] }
}
```

外部前端可以用它决定是否展示“未读/活动流”“定时任务”“对话引用”等入口。

---

## 7. data-agent（系统智能体）

data-agent 是运维在 `config.yaml` 的 `service_agents` 中配置的系统智能体，例如：

```yaml
service_agents:
  - name: data-agent
    display_name: "数据问答智能体"
    description: "面向业务数据的问答智能体"
    enabled: true
    provider: data_agent.agents.lead_agent.agent:build_data_agent
    settings:
      subagent_enabled: true
      memory_enabled: true
      default_model: all
      mcp_plugins: ["all", "vfssql-mcp"]
```

用户不能直接运行裸名 `data-agent`，必须先由管理员授权。

### 7.1 管理员配置与授权

以下接口要求**交互式管理员会话**；PAT 永远没有管理员能力，Internal Auth 也不满足管理员检查。

| 接口 | 说明 |
| --- | --- |
| `GET /api/v1/admin/system-agents` | 列出已配置的系统智能体 `{name, display_name, description, provider, enabled, model}` |
| `GET /api/v1/admin/system-agents/{agent_name}/grants` | 列出授权（含已撤销） |
| `POST /api/v1/admin/system-agents/{agent_name}/grants` | 授权 |
| `DELETE /api/v1/admin/system-agents/{agent_name}/grants/{user_id}` | 撤销 |
| `GET /api/v1/admin/system-agents/reserved-names` | 用户自建智能体不可占用的名称 |

授权请求：

```http
POST /api/v1/admin/system-agents/data-agent/grants
Content-Type: application/json
```

```json
{ "user_id": "4f0c...", "expires_at": null }
```

**响应 `201`**

```json
{
  "user_id": "4f0c...",
  "email": "user@example.com",
  "agent_name": "data-agent",
  "access_name": "data-agent-7f3a9c2e",
  "enabled": true,
  "granted_by": "admin-id",
  "created_at": "2026-11-30T10:00:00Z",
  "updated_at": "2026-11-30T10:00:00Z",
  "expires_at": null,
  "revoked_at": null,
  "active": true
}
```

- 重复授权会重新启用同一个别名；别名稳定，不会轮换。
- 撤销后别名保留，可再次授权恢复。
- 禁用用户或禁用的系统智能体会被拒绝（`404` / `409`）。

### 7.2 用户发现别名

用户登录后调用 `GET /api/agents`（见 6.1；需要 `agents_api.enabled: true`），找到 `system_agent: true` 且 `system_agent_name: "data-agent"` 的条目，其 `name` 就是该用户的别名。

### 7.3 发起运行

运行准入接受两种写法：

- 规范名 `data-agent`
- 用户别名 `data-agent-7f3a9c2e`

Gateway 会用当前认证用户解析授权，把运行重写为别名，并在写 thread/run 记录前绑定线程。

```http
POST /api/threads/{thread_id}/runs/stream
Content-Type: application/json
```

```json
{
  "assistant_id": "data-agent",
  "input": {
    "messages": [
      { "role": "user", "content": "查询 2026 年 1 月各治疗类型的周期数" }
    ]
  },
  "stream_mode": ["values", "messages-tuple", "custom"]
}
```

**必须同时传 `assistant_id`。** 只把名字放进 `config.configurable.agent_name` 而把 `assistant_id` 留空（或写成 `lead_agent`），会返回 `403 system_agent_assistant_id_mismatch`。准入要求 `assistant_id` 规范化后等于运行解析出的智能体名。

**创建线程时注意**：`POST /api/threads` 的 `assistant_id` 只接受**已授权的别名**；传裸名 `data-agent` 会返回 `403 system_agent_forbidden`。推荐做法是：

1. `POST /api/threads` 不传 `assistant_id`；
2. 第一次运行时传 `assistant_id: "data-agent"`，准入后线程自动绑定到用户别名。

一旦线程绑定，后续运行必须继续解析到同一个别名，否则返回 `system_agent_thread_mismatch`。

### 7.4 授权错误

失败返回 `403`，`detail` 为结构化对象：

```json
{
  "detail": {
    "code": "system_agent_forbidden",
    "message": "You do not have access to this system agent",
    "agent_name": "data-agent"
  }
}
```

| code | 含义 |
| --- | --- |
| `system_agent_forbidden` | 无授权、已撤销、已过期，或使用了别人的别名 |
| `system_agent_access_name_required` | 使用了既不是别名也不是规范名的写法 |
| `system_agent_identity_required` | 没有可用的登录用户身份 |
| `system_agent_assistant_id_mismatch` | `assistant_id` 与运行的智能体名不一致 |
| `system_agent_thread_mismatch` | 线程已绑定另一个智能体 |
| `system_agent_unavailable` | 系统智能体被禁用或授权存储不可用（503） |
| `system_agent_thread_binding_unavailable` | 线程绑定存储不可用（503） |

撤销授权或禁用智能体后，用户仍可读取已有会话（审计用途），但不能发起新运行或创建新线程。

### 7.5 流式输出

data-agent 与普通智能体使用同一套 SSE 协议。业务相关输出：

- `custom` 事件 `type="data-agent_labels"`：查询意图标签快照。
- `custom` 事件 `task_*`：SQL 子智能体进度。
- 最终回答仍然通过 `messages` / `values` 输出。
- 手动“执行 SQL”在官方前端是独立路由，不属于 AgentLoop；外部应用如果不需要该按钮，可以完全忽略。

标签字段、澄清流程和卡片合同见 [DataAgent 提示词与查询意图卡片](../../backend/docs/DATA_AGENT_INTENT_LABELS.md)。

---

## 8. 文件上传与产物

以下接口 PAT 不可用（`403`），需要浏览器会话或 Internal Auth。

### 8.1 上传文件

需要 `threads:write`。

```http
POST /api/threads/{thread_id}/uploads
Content-Type: multipart/form-data
```

表单字段 `files`（可重复）。**响应 `200`**

```json
{
  "success": true,
  "files": [
    {
      "filename": "report.pdf",
      "size": 1234567,
      "path": ".deer-flow/threads/abc123/user-data/uploads/report.pdf",
      "virtual_path": "/mnt/user-data/uploads/report.pdf",
      "artifact_url": "/api/threads/abc123/artifacts/mnt/user-data/uploads/report.pdf"
    }
  ],
  "message": "Successfully uploaded 1 file(s)"
}
```

同名文件不会覆盖，会自动改名为 `report_1.pdf`。

### 8.2 列出/删除上传

列表需要 `threads:read`，删除需要 `threads:delete`。

```http
GET    /api/threads/{thread_id}/uploads/list
DELETE /api/threads/{thread_id}/uploads/{filename}
```

### 8.3 下载产物

需要 `threads:read`。

```http
GET /api/threads/{thread_id}/artifacts/{path}?download=false
```

`path` 为 `mnt/user-data/uploads/...` 或 `mnt/user-data/outputs/...`。HTML/XML/SVG 等主动内容始终以附件返回，避免在应用 origin 执行脚本。

---

## 9. 典型流程

### 9.1 外部前端（Cookie 会话）

```text
1. POST /api/v1/auth/login/local          → 获得 access_token / csrf_token
2. GET  /api/v1/auth/me                   → 读取角色与 permissions
3. POST /api/threads/search               → 渲染会话侧边栏
4. GET  /api/threads/{id}/messages/page   → 渲染历史消息
5. POST /api/threads/{id}/runs/stream     → 发送消息并消费 SSE
6. 断线时 GET /api/threads/{id}/state + /messages/page 重建 UI
```

### 9.2 平台后端（Internal Auth）

```text
1. 平台完成终端用户认证，得到 platform_user_id
2. POST /api/threads（带 X-DeerFlow-Owner-User-Id 和 CSRF 对）
3. POST /api/threads/{id}/runs/stream 或 /runs/wait
4. 平台把 SSE/结果转成自己的协议返回给终端用户
```

同一个 `platform_user_id` 的会话在 DeerFlow 内按 owner 隔离；不同平台用户互不可见。

### 9.3 自动化脚本（PAT）

```bash
# 建会话
curl -s -X POST http://localhost:2026/api/threads \
  -H "Authorization: Bearer $DF_PAT" \
  -H "Content-Type: application/json" -d '{}'

# 发消息并等待结果（PAT 可用）
curl -s -X POST http://localhost:2026/api/threads/abc123/runs/wait \
  -H "Authorization: Bearer $DF_PAT" \
  -H "Content-Type: application/json" \
  -d '{"input":{"messages":[{"role":"user","content":"总结这份报表"}]}}'

# 读取对话内容（PAT 不可用 messages/page，改用 state）
curl -s http://localhost:2026/api/threads/abc123/state \
  -H "Authorization: Bearer $DF_PAT"
```

### 9.4 data-agent

```text
管理员：
  POST /api/v1/admin/system-agents/data-agent/grants  {user_id}

用户前端：
  1. GET  /api/agents                     → 找到 system_agent_name=data-agent 的条目
  2. POST /api/threads                    → 不传 assistant_id
  3. POST /api/threads/{id}/runs/stream   → assistant_id 传 "data-agent" 或别名
  4. 消费 SSE：messages / values / custom(data-agent_labels, task_*)
```

---

## 10. 错误、限制与排障

### 10.1 错误格式

大多数接口：

```json
{ "detail": "Error message" }
```

系统智能体准入、定时任务、技能导出返回结构化 `detail` 对象（带 `code` / `message` / `params`）。

| 状态码 | 含义 |
| --- | --- |
| `400` | 请求内容非法（例如 metadata 过滤值不支持） |
| `401` | 未认证；携带了无效 `Authorization` 也会直接 401 |
| `403` | 无权限、PAT 访问白名单外路由、CSRF 失败 |
| `404` | 资源不存在或不属于当前用户（不区分“存在但无权限”） |
| `409` | 状态冲突（线程执行中、幂等重试内容不一致、名称冲突） |
| `413` | 上传/导出超过大小限制 |
| `422` | 参数校验失败、不支持的 stream mode / run 选项 |
| `429` | 登录限流或导出并发占满 |
| `500` | 服务端错误，`detail` 为固定文本，具体异常在 Gateway 日志 |
| `503` | 后端能力不可用（数据库、线程存储、调度器、系统智能体授权存储等） |

### 10.2 必须注意的坑

1. **PAT 不是“万能 API Key”。** 它只放行 thread/run 生命周期路由；会话消息分页、上传、产物、agents/models/features 都会被 `403`。需要这些能力时使用浏览器会话或 Internal Auth。
2. **Internal Auth 仍需 CSRF。** 写请求必须同时带 `X-CSRF-Token` 和 `csrf_token` Cookie，否则 `403 CSRF token missing`。
3. **`/api/langgraph/*` 只存在于代理层。** 直连 `:8001` 时请使用 `/api/*`。
4. **SSE 不要经过会压缩或缓冲的代理。** 否则前端会看到“整段回复一次性出现”。
5. **`messages/page` 与 `state` 口径不同。** `messages/page` 是 UI 可见消息（过滤内部行）；`state.values.messages` 是 checkpoint 原始状态，可能包含内部消息。按用途选择。
6. **data-agent 创建线程不要传裸名。** 先建空线程，运行时传 `assistant_id: "data-agent"`；或创建时传用户别名。
7. **跨站 Cookie。** `SameSite` 会阻止不同站点之间的会话 Cookie；跨站场景请在自家后端做 BFF + Internal Auth。
8. **实时特性依赖 SQL。** 未读/活动流（`thread_activity`）需要 SQLite/PostgreSQL；内存后端返回不可用或 `null`。

### 10.3 获取最新 schema

开发/调试环境默认开启 FastAPI 文档：

- Swagger UI：`/docs`
- OpenAPI JSON：`/openapi.json`

生产环境可用 `GATEWAY_ENABLE_DOCS=false` 关闭。本文未覆盖的路由（项目、定时任务、技能、MCP、渠道等）以 OpenAPI 与实际路由代码为准，并参见 [API Reference](../../backend/docs/API.md)。

---

## 11. 相关文档

| 内容 | 文档 |
| --- | --- |
| 完整 API 参考 | [backend/docs/API.md](../../backend/docs/API.md) |
| 认证与用户隔离设计 | [backend/docs/AUTH_DESIGN.md](../../backend/docs/AUTH_DESIGN.md) |
| PAT 与嵌入式 Python 客户端 | [api-and-client.md](api-and-client.md) |
| 流式实现细节 | [backend/docs/STREAMING.md](../../backend/docs/STREAMING.md) |
| 持久化事件流合同 | [backend/docs/RUN_EVENT_STREAM.md](../../backend/docs/RUN_EVENT_STREAM.md) |
| data-agent 标签与卡片合同 | [backend/docs/DATA_AGENT_INTENT_LABELS.md](../../backend/docs/DATA_AGENT_INTENT_LABELS.md) |
| 部署与跨域配置 | [deployment.md](deployment.md) |
