# DataAgent 提示词与查询意图卡片

DataAgent 将自然语言报表需求发布为七类意图标签。用户可以先检查系统对需求的理解，再补充或修改条件；标签发布成功本身不表示已查询数据库。

## 使用

在「智能体」页面选择 `data-agent` 并打开对话。例如发送：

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

歧义澄清不再绑定标签发布。模型收到需求后先判断是否存在会实质改变结果的歧义，需要时调用 DeerFlow 原生 `ask_clarification`，由原生 `ClarificationMiddleware` 中断本回合并展示 `HumanInputCard`；用户回答后继续，再发布完整标签。澄清与发布标签是两个独立步骤。

标签工具用必填字段 `next_step` 表示发布后的执行方式：

| 值 | 行为 |
| --- | --- |
| `stop` | 标签卡展示后结束本回合，等待用户确认或修改；不检索、不执行 SQL |
| `auto` | 模型判断无需人类干预，发布后自动继续检索、生成并执行只读查询，给出真实结果 |

`next_step` 不是审批开关。卡片首行徽标显示「待确认」或「自动继续」；历史 artifact 中的旧 `approval.required` 仅映射为 `stop`/`auto`，不再渲染旧审批组件。

### 编辑与修改请求

七类区域各自提供编辑按钮：查询主题为文本；查询对象、业务指标、分析维度、筛选条件、排序为逐行文本；查询类型、时间粒度、结果展示形式为选择项；日期为日期输入；数量限制为正整数。卡片在本地保存草稿，有改动时可提交。

提交后，前端把原值与新值封装为可见的用户消息「意图标签修改请求」，明确要求按修改内容重新发布完整标签，并默认 `next_step=stop`（除非用户明确要求继续查询）。该消息是一次新的会话请求，不是隐藏审批响应；DataAgent 重新发布标签后仍由用户确认。

## 分层业务提示词

业务文本统一位于 `backend/packages/extensions/data_agent/prompts/`，按以下顺序构建：

| 文件 | 职责 |
| --- | --- |
| `soul.md` | DataAgent 身份、交互原则、工具与数据边界 |
| `intent_route.md` | 七类标签定义、未知值处理、`next_step` 与修改请求 |
| `clarification.md` | 何时用原生 `ask_clarification` 澄清歧义、如何提问、与标签发布的关系 |
| `retrieval_guide.md` | 实际查询时的检索、只读 SQL 与结果依据 |

`clarification.md` 独立成层，便于后续对澄清行为做 A/B 实验；删除或替换该层不影响标签合同与检索规则。`build_data_agent_prompt()` 使用安装包资源读取文件，与工作目录无关；wheel 包含这四个 Markdown 文件。缺失或空文件会使装配失败，不会静默采用部分规则。构建结果在进程内缓存，修改提示词后须重启 Gateway。

Gateway 对最终选中的、具有 DataAgent 能力的 `data-agent` lead 运行追加专用配置式中间件，再委托官方装配器。中间件用包内业务文本替换原系统提示词中的独立 SOUL 块，保留宿主授权、沙箱、动态上下文、消息元数据及操作员覆盖。默认会话、其他 Agent、bootstrap 和子代理不加载这份业务提示词。未带业务能力的同名私人定义仍按普通 Custom Agent 运行。

这条路径保留官方 harness 原样代码，通过本地可编辑安装的 `data_agent` 包实现。不要为此将 `data_agent.extension:install` 加到官方宿主的 `plugins:`：旧安装入口要求官方宿主未实现的 `service_ability` 注册合同。当前 Gateway 桥接支持文件式 Agent 定义；数据库式 AgentStore 尚不能提供这个扩展字段。

## 工具与消息合同

模型调用 `publish_intent_labels`，其 `labels` 参数是一个对象，另有必填 `next_step`（`stop`/`auto`）和可选 `summary`：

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
  "next_step": "stop"
}
```

未知列表使用 `[]`，未知可选值使用 `null`。中间件验证参数，将规范化快照 `{intent, summary, labels, evidence, next_step}` 保存在 `ToolMessage.artifact` 中，并发出 `data_query_labels` 自定义事件。事件的 `tool_call_id` 和 `message_id` 与持久化消息关联；前端实时显示后，以同 ID 的持久化消息替换，避免重复卡片。刷新会话后从持久化 artifact 恢复。中间件只识别工具名 `publish_intent_labels`；历史 artifact 的 `approval` 字段由前端在读取时映射为 `next_step`（`required: true` → `stop`，否则 `auto`）。

标签工具先经过宿主的工具声明过滤和执行时授权检查。成功发布后，`stop` 在再次调用模型前结束本回合；`auto` 则继续到下一模型步骤。未经授权或未注册的工具不会发布标签。参数错误返回可修复的错误消息，不写入标签状态、不发出卡片事件。原生 `ask_clarification` 由宿主内置工具提供，并由原生澄清中间件中断和恢复，不经过 DataAgent 的旧审批中间件。仅展示标签无需检索器或数据库连接；实际查询仍取决于当前运行已提供、已授权的检索和执行工具。

## 验证

```bash
cd backend
uv run --no-sync python -m pytest tests/test_data_agent_extension.py tests/test_data_agent_prompts.py tests/test_data_agent_intent_labels.py tests/test_data_agent_runtime_middleware.py tests/test_gateway_data_agent_runtime.py -q
cd ../frontend
python ../scripts/pnpm.py rstest run data-query.test.ts query-intent-card.dom.test.tsx incremental-stream-state.dom.test.tsx tests/unit/core/messages/utils.test.ts
python ../scripts/pnpm.py check
```

实际页面验收应从智能体列表选择 DataAgent、发送新的标签请求，再检查卡片内容和刷新后的显示；静态样例不能替代这一步。
