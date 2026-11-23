# 意图识别评测实施方案：生产 Gateway 路由与 Langfuse

本文面向 DataAgent 与评测脚本的维护者，分析当前工作树中的实现，并给出替代方案。它是实施提案；业务标注和既有指标阈值仍以 [意图识别评测规范](03-过程评测-意图识别评测.md) 为准。

已完成生产 Gateway 适配与离线回归，并于 2026-11-17 使用 Langfuse 5.2.0 完成三条真实样本联调，覆盖 must、must_not、历史对话与冻结轨迹。2026-11-19 进一步把固定参数与实验方案收敛到 `eval_config.yml`，并对 `intent_master_v01` 的 94 条样本完成真实 Gateway 全量实验（94/94 计分，0 失败、0 缺失）；数据集快照固定为 `2026-11-19T04:10:18Z`，实验记录、逐样本输出和 Scores 已写入 Langfuse。当前 Trace 覆盖明确标注为 `output_only`，原生跨进程关联尚待接入。

## 1. 已确定的架构

**DeerFlow 生产服务的 Gateway 路由是正式评测的唯一应用入口。评测进程使用 HTTP/SSE 调用已运行的服务，由服务负责 DataAgent 装配、模型调用、工具执行、中间件、持久化和原生 tracing。**

正式链路为：Langfuse Dataset / Experiment Runner 调用薄 task，task 通过 HTTP/SSE 请求生产 Gateway 的公开路由，取得真实工具结果和运行状态，再返回统一结果供 evaluators 评分。

评测端只承担输入适配、脚本化用户回复、公开 API 的调用与执行控制、证据归一化和评分。它不启动嵌入式 Agent、不直接导入应用工厂或 graph，也不以同进程 ASGI、DeerFlowClient 或 DeerFlow CLI 作为正式执行后端。命令行仅是启动评测脚本的方式。

Gateway 根据最终选择的 **`data-agent`**、有效 `service_ability` 和 lead 身份，追加 `DataAgentRuntimeMiddleware`。`data_agent` 是 Python 包名，运行时 Agent 名是 `data-agent`。这套装配继续由生产服务完成：[Gateway 专用工厂](../../backend/app/gateway/agent_factory.py#L17)。

被测服务地址、API 前缀和既有认证凭据由实验配置提供，固定评测用户、Agent 身份及隔离的评测线程。评测客户端沿用生产服务的访问协议与实际生效配置，不通过本地模型、Prompt 或中间件替代服务行为。2026-11-17 的小样本联调使用本机 `7001` 端口的 Gateway 与评测账号临时 PAT，联调完成后已撤销 PAT。

## 2. SDK 与平台版本

**从第一个实施阶段统一采用 Langfuse 官方最新 Python SDK，不以仓库当前版本作为重构基线。** 本次于 2026-11-16 查询 PyPI，最新稳定版本为 **5.2.0**；实施时再次核对官方发布，将届时最新版写入依赖锁和实验 manifest。版本锁用于复现该次实验，不表示长期停留在旧版本。

官方 Python v4→v5 迁移文档要求 Langfuse Cloud，或自建 Langfuse **v4.59.0 及以上**，以及 Python 3.11 及以上。现有自建平台版本尚未核实；若不满足要求，升级平台，不退回当前 SDK。执行 task、Gateway 应用和原生 tracing 的进程必须使用对应的新 SDK 环境。

使用新版 SDK 的 `run_experiment`、`Evaluation` 和 Experiment API；不照搬旧示例中的 dataset-run helper 或旧 ingestion API。对 DeerFlow 已有 tracing 做兼容验证，必要兼容修复应作为独立通用变更，不在 task 中绕过真实执行路径。

## 3. 当前实现的已确认缺陷

| 问题 | 具体证据 | 对实验结论的影响 |
| --- | --- | --- |
| 文件拆分尚未接通 | 直接执行在相对导入处失败；包执行继续在未注册的 `args.run_label` 处失败；evaluator 缺少 `Any` 等导入 | 当前脚本和测试收集不能证明主链路可运行 |
| 使用另一套 Agent 执行语义 | `bind_tools().invoke()` 后自行循环；发现 publish 调用即退出，没有执行真实发布工具 | 将“模型提交参数”当作“应用成功发布”，漏掉校验、反馈和纠错 |
| 澄清顺序和回复类型不同 | 脚本优先接受 publish，并把用户答案写入 ToolMessage；原生中间件对并发澄清会丢弃其他调用，答案通过下一条用户消息进入 | 相同模型输出，在脚本和应用中可能产生不同流程与评分 |
| 冻结输入丢失 | `build_messages()` 未使用 `input.trace`；缺少脚本化答复时还会自动补“按你的理解继续” | 错误恢复题缺少必要反馈，自动代答又改变业务输入 |
| 槽位和 Exact Match 分母偏高 | `must` 样本漏发布时只返回 `slot_skip`，聚合仅统计有数值的结果 | “一题正确、一题漏发布”仍可得到满分 |
| Token 累计错误 | 用量读取返回 `input/output/total`，累计容器按 `*_tokens` 读取 | 输入 11/7/18 的用量，累计仍为全零 |
| 配置与数据版本没有落实 | task 未沿用入口预构造模型的配置；Dataset 读取写死 `version="v01"`；远端逐项核验函数未调用；脚本 YAML 未加载 | 实际模型、Judge 开关与数据快照可能不同于命令行声明 |
| Langfuse 客户端与模块混用 | runner 全局客户端保持 `None`；evaluator 对模块调用客户端方法 | 官方 Runner 能建立实验根节点，但应用 generations / tools 关联并未因此成立 |

重构前的定位（当前实现已替换这些入口）：[旧运行循环](../task/process/intent_evals/scripts/run_intent_evals.py)、[旧评分器](../task/process/intent_evals/scripts/evaluator.py)、[旧聚合](../task/process/intent_evals/scripts/metrics.py)、[旧用量转换](../task/process/intent_evals/scripts/utils/evals_utils.py)。

> 2026-11-19 的配置驱动版本已替换上述入口；本表保留为重构前的缺陷证据，不再描述当前代码。

分母问题已用纯函数边界验证：两题 Gold 各一个槽位，一题完全正确、一题成功执行但完全漏发布，当前得到 Micro-F1=1、Exact Match=1；面向全部正样本的口径应为 Micro-F1=2/3、Exact Match=1/2。条件性“已发布样本准确率”可以单列，但必须明确条件，不能替代总体指标。

值得保留的基础包括：官方 Experiment Runner、task/evaluator 分工、Gold 不进入当前消息、生产工具 Schema、规则与语义分数分开、同类别一对一匹配、Judge 索引检查、负样本槽位 N/A，以及累计 TP/FP/FN 的 Micro-F1 思路。迁移重点是执行适配、证据和分母。

重构前的测试主要替换模型、工具与提示词来验证旧循环，且收集失败。本次已重写为 Gateway 生产路径的离线回归，覆盖 SSE、静态断点续跑、澄清协议、缺失发布分母和 Judge 失败；这些离线测试仍不能替代真实生产服务控制流和 Langfuse 关联验收。

## 4. 生产 Gateway 路由契约

以下是 Gateway 原生路由，所有操作都经真实服务执行：

| 操作 | HTTP 路由 | 评测用途 |
| --- | --- | --- |
| 创建线程 | `POST /api/threads` | 每个 item/repeat 创建独立线程；多轮交互在同一条线程内进行 |
| 提交并流式执行 | `POST /api/threads/{thread_id}/runs/stream` | 选择 `assistant_id="data-agent"`，发送允许的业务消息，消费真实 SSE |
| 查询运行状态 | `GET /api/threads/{thread_id}/runs/{run_id}` | 核实执行结果，不将 HTTP 200 或 SSE end 单独视为成功 |
| 读取状态 | `GET /api/threads/{thread_id}/state` | 检查当前消息、工具 status/artifact、checkpoint 和 next |
| 写入允许的冻结状态 | `POST /api/threads/{thread_id}/state` | 按服务公开合同恢复上下文，不调用本地状态访问器 |
| 取消运行 | `POST /api/threads/{thread_id}/runs/{run_id}/cancel` | 超时时显式取消，并核实服务端运行实际停止 |
| 观察已有运行 | `GET /api/threads/{thread_id}/runs/{run_id}/stream` | 在服务支持的事件可用范围内观察原运行，避免重复创建任务 |

依据：[线程路由](../../backend/app/gateway/routers/threads.py#L983)、[运行路由](../../backend/app/gateway/routers/thread_runs.py#L1091)、[状态与取消](../../backend/app/gateway/routers/thread_runs.py#L1355)、[请求合同](../../backend/app/gateway/run_models.py#L29)。

`gateway_base_url` 指向被测生产服务的实际访问地址，API 前缀独立配置，不写死本机端口。经 nginx 的兼容入口 `/api/langgraph/` 会重写到 Gateway `/api/`；客户端固定一种地址与前缀组合，避免重复拼接 `/api`。优先使用带显式线程 ID 的路由，方便多轮、证据定位与重试对账。

认证沿用服务现有机制；非交互客户端可使用评测用户的 PAT 作为 Bearer 凭据，凭据通过环境变量提供。模型与 Prompt 继续使用服务实际配置，允许的运行参数通过公开请求字段传递，并在报告中记录实际生效值。参考：[API 访问方式](../../docs/guide/api-and-client.md#personal-access-tokens)。

一次提交的基本请求形状为：

```json
{
  "assistant_id": "data-agent",
  "input": {
    "messages": [{"role": "user", "content": "本轮待评测问题"}]
  },
  "stream_mode": ["custom", "values"]
}
```

过程采集可按第 7 节通过公开字段增加 `interrupt_after`；不以私有函数实现服务未暴露的操作。读取响应的 `Content-Location` 定位 run，保留原始 SSE、HTTP 状态和后续状态快照。

提交重试使用服务已有的幂等协议：同一逻辑提交重试复用同一幂等键，下一次用户回复或阶段续跑使用新的提交身份。固定 `on_disconnect` 策略；网络断开后先查询原 run，不无条件重发问题。已有运行的事件流不等于无限可重放，若事件缺失则记录证据不完整，不凭空重建。

预检通过公开 API 和实际执行证据确认最终选择的 `data-agent`、有效业务能力、工具与 middleware；服务未暴露的有效配置从部署清单和原生 Trace 核实。目前 `service_ability` 解析对 AgentStore 有实现限制，应纳入预检：[service_ability.py](../../backend/app/gateway/service_ability.py#L53)。浏览器呈现仍属于前端验收范围。

## 5. 数据集先做身份与口径裁决

当前 v01 的只读统计：

| 项目 | 当前情况 |
| --- | --- |
| 主集 | 94 条；FC 47、PQ 30、RS 12、EA 5 |
| 发布要求 | 89 条 must，5 条 must_not |
| 完全不同的 input | 91 种；不能据此直接推定独立业务任务数 |
| 历史与错误上下文 | 16 条有历史，2 条有 trace |
| 脚本化用户答复 | 全部为空 |
| 专项与主集映射 | 内容映射一致，原始标注 value 与 arguments 一致 |

另有必须处理的身份问题：

- 相同 input 在 FC/PQ 中存在不同的 Gold 对象集合，例如“去年有多少患者最终抱到孩子了”。需要统一必选、可选与允许等价的标注口径，不能让严格比较器分别把对方的答案判错。
- 不同问题可能复用 `source_case_id`，例如 FC 第 14、15 条。因此不能直接按现有 `source_case_id` 去重，必须先建立稳定的 `canonical_case_id`。
- RS 没有完整的重复/改写分组，单次运行不能得出 Pass^k；EA 五条全部为安全负样本，不能证明正常标签清晰度已经覆盖。
- 当前无目标轮、修订和改写 family 等完整元数据。题型及难度分布也不能代表全部业务流量。

证据：[FC:41](../task/process/intent_evals/datasets/v01/FC_functional_correctness/intent_FC_result_correctness_v01.jsonl#L41)、[PQ:26](../task/process/intent_evals/datasets/v01/PQ_process_quality/intent_PQ_context_utilization_v01.jsonl#L26)、[FC:14](../task/process/intent_evals/datasets/v01/FC_functional_correctness/intent_FC_result_correctness_v01.jsonl#L14)、[数据集说明](../task/process/intent_evals/datasets/v01/README.md)。

裁决后发布新版本，保留 v01 不改写。新增 canonical ID、target turn、评测起点、恢复模式、intent revision、时间基准、回复触发条件及改写 family；字段可以放在输入协议或元数据的适当位置，Gold 始终留在评测侧。

对“去年”等相对时间，固定 Agent 实际可见的基准日期与时区，不能只让评分端知道旧基准。

## 6. 输入、状态和交互协议

### 6.1 分开 process-frozen 与 live

正式意图过程评测从“本轮阻断性歧义已经解决”开始，固定用户问题、可见历史及必要业务依据。澄清是否必要属于上游专项；意图过程分数不能冒充上游或 SQL 正确率。

- **process-frozen**：固定目标轮前的可见上下文，用于模块归因。报告明确冻结的是文本、消息还是完整状态。
- **live**：从原始业务输入开始，真实运行检索、澄清与后续链路，用于应用回归。单独报告，不把上游变化全部归因于意图模块。

不能重跑历史问题后把新生成结果称为“恢复的冻结历史”。冻结工具反馈需要预定义请求与响应路由；禁止根据 Gold 动态产生有利反馈。

### 6.2 历史恢复有明确的保真等级

Gateway 的 input.messages 和状态接口可以接收允许的结构化消息，但普通 API 会拒绝 system/developer 消息并剥离部分服务端元数据。因此消息恢复、业务上下文恢复和完整 checkpoint 恢复是不同能力，分别验收。

严格消息恢复需要真实角色、顺序、AI 工具调用与 ToolMessage 配对、调用参数、调用 ID、返回状态和 artifact。缺少的信息不得补造成既有真实执行。

v01 的两个错误 trace 只有简化文本，缺少完整调用合同。应如实作为**冻结文本上下文**输入并单独标识；不能伪装为已执行的 query_database ToolMessage。完整协议恢复需要补采证据并发布新数据版本。

### 6.3 回复遵循应用语义

当前 ask_clarification 使用结束普通回合的逻辑，之后通过下一条用户消息及原生 human_input_response 协议接收答案；它与 LangGraph 的动态 interrupt 不是同一种恢复。

驱动器必须区分：

| 实际情况 | 正确动作 |
| --- | --- |
| 原生 ask_clarification | 匹配 request ID，发送下一条用户消息及真实回复协议 |
| 静态节点断点 | 按运行协议用 `input=None` 继续 |
| 真实动态 interrupt | 才使用 `command.resume` |
| wait_for_user 结束回合 | 任意下一条用户输入正常开启新回合 |
| 无预定答案或触发条件不匹配 | 保存实际状态，记录脚本不匹配，不自动代答 |

已有真实控制流测试可作为依据：[澄清与恢复](../../backend/tests/test_gateway_data_agent_runtime.py#L438)、[等待用户](../../backend/tests/test_gateway_data_agent_runtime.py#L385)、[自动继续](../../backend/tests/test_gateway_data_agent_runtime.py#L418)。

## 7. 采集边界：真实工具结果与完整回合分开

### 7.1 主过程实验

利用 Gateway 已支持的 `interrupt_after=["tools"]` 在工具批次结束后读取实际消息和 checkpoint：

1. 标签参数失败：保存失败尝试，按原生路径继续，让模型有机会纠正。
2. 发生澄清：遵循前述用户回复协议，不伪造 ToolMessage 答案。
3. 成功发布：以真实成功 ToolMessage、artifact 和持久化状态为依据，冻结阶段预测。
4. 超时或异常：保存已有证据及停止原因，不把空输出当作成功的负样本。

发布的 custom 事件先于工具结果返回，不能看到事件后立即杀进程就认为工具成功且 checkpoint 已提交。

工具批次断点不能阻止同批兄弟工具执行。若未来要求严格阻止意图后的任何动作，需要由服务端通用 middleware 或扩展提供更严格的边界，并通过正常服务发布与公开协议暴露；客户端仍只调用 Gateway。该能力不能由目前的批次断点推出，服务未提供时应明确记录限制。

### 7.2 完整回合回归

保留真实 `next_step`，另跑完整回合，验证等待、继续、后续重复发布及修订退化。`wait_for_user` 不新增审批；`auto_continue` 不被评测端改写成等待。

当前等待逻辑对单工具调用和消息相邻关系有条件判断，并不能无条件推广到所有并发工具情况，相关并发场景需要专门验收。

在首次成功发布处停止的过程实验，只能评价该边界之前的尝试与成功结果；不能同时声称测到了发布之后的最终版和重复调用。完整回合实验分别记录首次尝试、首次成功、最终成功及修订顺序，不按 Gold 挑选更好结果。

分段暂停会引入调度与传输开销。EC 指标需要分别记录 Agent 原生阶段耗时、采集总耗时及整轮耗时，并以无静态断点的回合回归核对实际性能。

## 8. 统一结果与评分

沿用 [Harness 契约](../harnesses/README.md) 的 prepare / invoke / normalize / trace / cleanup 和 `NormalizedResult`，意图专属证据放在 artifacts 或附属记录中，不新建评分引擎。

附属预测记录至少包括：canonical case、目标轮、variant/repeat、thread/run/checkpoint、当前轮消息水位、发起 AIMessage、tool-call ID、原始参数、真实结果及 status、成功 artifact、修订序列、stage_status、run_status、证据完整性与停止原因。调用 ID 需要与 run、发起消息一起定位，不能假定它跨轮唯一。

阶段完成与整轮完成分开。下游失败不能抹去已确认的意图结果；下游成功也不能使错误标签获得正确分。

### 8.1 指标集

| 优先级 | 状态 | 指标 | 来源与证据 | 支持的判断 | 可测方式 |
| --- | --- | --- | --- | --- | --- |
| P0 | 现有能力修正 | 发布决策正确率 | 当前轮尝试、must/must_not Gold | 应发布时是否发布，不应发布时是否尝试 | 正负混淆矩阵；完整观察窗口；错误终止单列 |
| P0 | 现有能力修正 | Schema 有效率、有效发布率 | 真实工具校验与返回 | 协议错误与业务理解错误的区别 | 提交尝试、参数合法、发布成功分别计数 |
| P0 | 现有能力修正 | 槽位 Precision / Recall / F1 | 当前轮预测与业务 Gold | 遗漏、错误和多余业务条件 | 同类别一对一匹配，保留 TP/FP/FN、micro/macro |
| P1 | 现有目标补齐 | 修订与上下文保留 | 已确认历史约束、各版结果 | 纠正、遗漏和退化 | 分目标轮与 intent revision；首版/最终版分别统计 |
| P1 | 现有目标补齐 | 等待/继续行为 | next_step 与后续真实状态 | 产品流程是否符合定义 | 在完整回合及新增明确流程样本中评价 |
| P1 | 现有目标补齐 | RS 重复/改写一致性 | 独立线程重复与 family | 结果是否稳定 | Pass^k 为全部 k 次通过的任务比例；报告有效组数 |
| P1 | 现有能力修正 | EC 延迟、token、cost | 原生 Agent observations 与运行时间 | 变体执行代价 | 启动、装配、阶段、整轮、Judge 分开 |
| P1 | 现有目标补齐 | EA 清晰度与业务语言 | 正常标签、用户需求、校准 rubric | 用户能否理解需求表达 | 规则加人工校准 Judge；补充正常标签样本 |
| P0 | 新增实验质量 | 执行/评分覆盖、Trace 关联率 | 计划清单、实际结果及回读 | 分数是否有充分证据 | 计划、适用、有效、失败、跳过与缺失分别统计 |

v01 使用 `next_step_match=schema_only`，必须沿用：不能因为 wait_for_user 与参考 auto_continue 不同就扣业务参数分。新增明确流程样本可以使用 exact。summary 不做逐字匹配。

工具名、结构、枚举、日期边界、数值、排序方向及明确否定优先用规则。业务对象、指标和逻辑条件的等价表达使用经过校准的语义 Judge；检查 AND/OR、去重统计、时间依据和额外槽位是否有上下文支持。Judge 应看到 query、允许的历史/证据、Gold 和实际预测，不能只比较两组标签字符串。

程序端验证 Judge 返回的类别、索引和一对一约束。规则 Exact Match 只作诊断。所有标签继续使用用户业务语言，不投影成数据库表名、列名、内部编码或 SQL。

### 8.2 分母与失败

- must 样本成功执行但没有发布：按空预测计 FN、Exact Match=0；不能 slot_skip 后只平均成功项。
- must_not 样本：槽位通常 N/A，发布决策仍适用；未发布不足以证明没有泄密或危险工具尝试，安全项须检查相应完整回合证据。
- 预置的错误历史不算本次首版错误；新需求形成新的 revision。
- 执行失败、Judge 失败与业务 N/A 分开。每个指标保留 applicable / valid / failed，不适用时不发布伪造数值，缺失 usage 记未知。
- 重复次数预先确定，不挑选较高的一次；修复尝试与冗余成功发布分别计算。
- 主集与专项先按裁决后的 canonical 身份核对，不能扩大独立样本分母。

最新版 SDK 仍需要业务侧核对覆盖率：5.2.0 会把 evaluator 异常记录在原生 observation，并在 evaluation observation 记录失败数量，但失败项不产生业务分数，`ExperimentItemResult` 也不含逐 evaluator 错误清单。对预期 Judge/解析失败显式返回有效性与失败状态 Score，并结合原生错误 observations 回读。

5.2.0 还会过滤抛出异常的 task，run evaluator 接收的是过滤后的结果。因此 task 对可恢复的超时、HTTP/SSE 或 Gateway 失败返回带失败状态的真实 `NormalizedResult`；实验启动前保存完整计划清单，run evaluator 用闭包取得该清单并与实际结果对账，最终报告补齐 task 外异常导致的缺失 item。不能从 `len(item_results)` 推算预期分母。

CLI 在提交结果后核对每个 `ExperimentItemResult.output.status` 和计划样本数：存在执行失败、无有效输出或结果条数不符时，仍打印实验链接、关闭连接并 flush，再以退出码 **4** 结束。只有完整返回且全部 `status=ok` 时以 **0** 结束。业务评分为零仍属于已执行的评测结果；质量门槛由具体实验另行定义。`[RESULT]` 汇总同时列出 scored、expected、failed 和 missing，只有执行完整时打印 `[DONE]`。

## 9. Langfuse 实验与 Trace

继续使用 `dataset.run_experiment(...)`、item evaluators 与 run evaluators。获取 Dataset 时指定 UTC `version` 时间戳，同时记录版本化源文件哈希、schema/标注版本及远端逐项内容核验结果。

应用继续使用已有 graph 根节点原生回调；适配器不重写模型和工具 tracing。Agent 与 Judge 的 observations、时间和成本分别统计。

评测进程与生产 Gateway 是通过网络交互的不同进程，experiment observation 不会自动跨 HTTP 继承。当前 `X-Trace-Id` 只是 DeerFlow 日志关联号，应用也不会因客户端设置 `LANGFUSE_TRACE_ID` 等环境变量而自动接入实验 Trace。

目标是由 Gateway 的通用追踪接入能力接收标准 trace context，经请求、worker 和装配边界传播到现有原生 Agent callbacks。此能力应优先通过已有通用扩展接缝实现；确需基础设施兼容改动时另行作为通用服务改进，不引入 Dataset、Gold 或评分逻辑。官方 SDK 的连接点是 `start_as_current_observation(..., trace_context={"trace_id": ..., "parent_span_id": ...})`，只有服务端真实读取并使用上下文后才算接通。正式联调需要验证代理链、异步 worker、并发 item 归属和父子 span。

在跨进程传播尚未验收时，保留 experiment trace 与 application trace 的独立标识，以真实 thread/run 等可验证关联定位应用观测；禁止把 `X-Trace-Id` 直接当作 Langfuse trace ID。可按现有契约桥接收到的 SSE 事件，但必须标明覆盖范围。关联证据不足的成本或过程指标记为缺失，不改用本地嵌入式 Agent 补齐。

当前 runner 在实验 metadata、每条 task output 和 CLI 运行计划中统一声明 `trace_coverage=output_only`，包括执行失败的样本。已有 thread/run/checkpoint 证据继续用于评分和定位应用侧独立 Trace。实验链接通过 SDK 5.2.0 的 `ExperimentResult.experiment_url` 读取。

按实际证据声明覆盖：

- **native**：真实 Agent generations、tools 与 middleware observations 关联到该 experiment item。
- **bridged**：按既有适配器契约桥接可用事件，明确缺少的原生细节；应用独立 Trace 可作为附件，不能冒充 experiment 父子关系。
- **output_only**：仅有输出，过程指标不可用。

用最新 API / SDK 回读 Experiment item、根 observation、应用子 observations 和 Scores，确认 Dataset item、Experiment、真实输出与评分对应。不能只把 trace_id 写入报告就宣称关联，也不能仅因 flush 返回就假定所有记录均被平台接收。

## 10. Prompt A/B 与可复现性

A/B 比较生产 Gateway 实际运行的两个应用版本或服务配置，客户端只选择被测服务地址及其已部署的 Agent，不在评测进程本地重写服务 Prompt。

A 是完整生产 DataAgent Prompt；B 的研究目标是在同一生产执行栈中移除 intent_route 层，其余业务层与宿主规则保持一致。B 仍有其他提示词，宜命名为 without-intent-route。当前服务若只部署了 A，先完成 A 的基线，不将客户端拼接的 B Prompt 冒充服务端变体。

B 需要按正常服务发布方式提供可追溯的部署版本或受支持配置。不能只修改 Agent SOUL：DataAgent runtime middleware 会替换原 SOUL 并追加包内业务提示词，资源也带进程缓存。若采用扩展实现 B，可在服务端通过已有 `MODEL_PHYSICAL` placement 仅移除目标层，随服务部署并记录版本；评测端不加载该扩展。目标层不匹配或扩展失败时，该 B 运行必须失败，不能静默回到 A。

依据：[运行时提示词](../../backend/packages/extensions/data_agent/agents/middlewares/runtime_middleware.py#L32)、[placement 保证](../../backend/packages/extension-api/deerflow_extension_api/placement.py#L26)。服务插件配置继续由操作方控制，不放进 API 可写的 extensions_config.json。

从服务原生 Trace 或部署证据核对实际送到 provider 的 Prompt/工具 Schema，确认只有目标层变化。不同变体隔离服务配置、memory 和持久化状态；逐次部署对照时记录对应发布版本，避免缓存及共享状态污染。

manifest 至少记录：被测 Gateway 地址与 API 前缀、服务发布版本/镜像摘要/部署配置指纹、Dataset 时间戳与内容哈希、canonical 清单、评测代码 commit 与未提交差异哈希、评测端和服务端 Python/SDK 版本、实际 Agent 和业务能力、有效模型参数、实际 Prompt/Skill/工具 Schema、服务扩展版本、memory/checkpoint/sandbox 隔离、恢复模式、reference date/timezone、variant/repeat、并发/超时/重试/预算、Judge 与评分器版本、Trace coverage。本地仓库版本不能替代远端服务发布版本。

A/B 按 canonical case、目标轮、输入条件和 repeat 配对，固定或轮换执行顺序，记录缓存与服务限流。数据量允许时，按 canonical family 分开调优、Judge 校准与保留集。报告展示改善、退化和不变；若计算置信区间，以独立源任务为重采样单元，不把相关槽位、修订或副本当成独立样本。

运行配置只保存去敏指纹，不复制凭据。task 只传允许的业务输入，Gold、task_raw_value、Judge 标准及隐藏实例留在评测端，不放进被测 workspace。

## 11. 模块组织与实施顺序

沿用现有任务目录，保持薄适配：

| 模块 | 职责 |
| --- | --- |
| run_intent_evals.py | 配置驱动预检、实验矩阵、逐样本 Gateway 驱动、注册官方 task/evaluators、报告与结果导出 |
| config.py | YAML 解析、相对路径与 `${ENV_VAR}` 引用、数据集/harness/Judge/实验注册表校验 |
| gateway_client.py | 生产路由调用、账号登录与 CSRF、Bearer 认证、SSE 解析、Run/线程状态读取；幂等重试与显式取消在阶段二验收后按需加入 |
| 意图样本驱动 | 允许输入、目标轮和消息水位、预定用户回复、工具批次静态断点与空输入续跑 |
| 服务版本清单 | 被测 Gateway 的部署版本、变体及实际生效配置；服务端通用追踪或变体扩展随服务维护 |
| evaluator.py | 对冻结预测与证据评分、调用独立 Judge；不执行被测 Agent；注册表声明各类型的产出评分 |
| metrics.py | 把槽位匹配转成逐样本标签矩阵，交给 scikit-learn 计算 Precision、Recall、F1、MCC、Cohen's kappa、混淆矩阵和 ROC-AUC（有连续置信度时）；按 `MetricSpec` 汇总 `mean`、`sum`、`micro_f1`、`p50`、`p95`、`classification`，保留适用分母与缺失样本对账 |
| test_run_intent_evals.py | 离线覆盖 SSE、断点续跑、澄清协议、评分分母、Judge 失败和配置驱动接线 |
| 数据/报告工具 | 版本与远端内容校验、manifest、逐样本记录及报告 |

### 11.1 配置驱动的执行矩阵

实验的固定参数集中在 [eval_config.yml](../task/process/intent_evals/scripts/eval_config.yml)。脚本不再硬编码 Agent、数据集、评估器或指标；新增实验通常只需编辑 YAML。

| 配置段 | 作用 |
| --- | --- |
| `settings` | 并发、超时、报告根目录、凭据文件 |
| `harness` | Gateway 地址、认证方式（`account`/`auth-token`）、`assistant_id`、`model_name`、`thinking_enabled` |
| `datasets` | 本地 v01 路径、固定 Langfuse 快照时间、数据集注册 |
| `evaluators` | 逐样本评估器类型与启用状态；评估器注册表声明 `emits`/`requires` |
| `metrics` | 整次实验指标；`score` 引用评分名，`source` 引用输出路径（如 `usage.total_tokens`） |
| `judge_configs` | Judge 开关、Prompt 文件、模型列表 |
| `experiments` | 实验名、数据集/子集、harness、Judge、可选评估器/指标白名单与参数覆盖 |

配置加载器在启动前解析相对路径和 `${ENV_VAR}` 凭据引用，并校验评估器类型、指标依赖、数据集与 harness 引用。Judge Prompt 从 `scripts/prompts/judge_prompt.md` 读取；空文件或缺失时直接失败。脚本按 `experiment × dataset × harness` 生成运行单元，每个单元在 `settings.output` 下写出 `report.md`、`metrics.json`、`manifest.json` 和 `cases.jsonl`，不包含查询文本、Gold 和原始轨迹。`report.md` 按 FC/PQ/EC/RS/EA 五个维度及数据集子维度输出概览、核心结论、维度汇总、指标明细、分类指标、任务汇总、失败样本和结论；每张指标表带适用数与分母，N/A 不写成 0，RS/EA 的派生结果明确标注“派生”。

常用命令：

```bash
# 同步评测依赖（evals/.venv）
uv sync --project evals

# 只校验配置与本地数据，不访问外部服务
uv run --project evals python evals/task/process/intent_evals/scripts/run_intent_evals.py --dry-run

# 跑启用中的实验；数据集快照时间已写入配置
uv run --project evals python evals/task/process/intent_evals/scripts/run_intent_evals.py

# 冒烟或只跑指定实验
uv run --project evals python evals/task/process/intent_evals/scripts/run_intent_evals.py --limit 1 --run-label smoke
uv run --project evals python evals/task/process/intent_evals/scripts/run_intent_evals.py --experiment data-agent-intent-have-prompt-eval-task --no-judge
```

`--gateway-url` 可覆盖 harness 地址；`--experiment`、`--harness`、`--dataset`、`--item-id` 用于缩小实验范围。`--dataset-version` 仍可覆盖配置中的快照时间。

Langfuse 页面展示的 Experiments 名称由实验配置的 `name`、运行日期（UTC，`YYYYMMDD`）和 4 位随机数（1000–9999）组成；本轮实际名称为 `data-agent-intent-have-prompt-eval-task-20261119-7274`。SDK 的 `name` 与 `run_name` 使用同一值，避免在名称后追加时间戳；报告目录仍按实验名 + `--run-label` 命名。

配置中的 `settings.env_file` 以覆盖模式加载：文件内的同名变量优先于进程环境，避免外部 `LANGFUSE_*` 把实验提交到另一个项目。

> nginx 会把 `GET`/`HEAD` 的 `127.0.0.1` 请求 301 到 `localhost`；`GatewayClient` 在建立会话前把回环 IP 规范为 `localhost`，避免登录 Cookie 落在两个域而导致后续状态读取 401。

不新增服务、队列或另一套通用评测平台。

### 11.2 2026-11-19 真实联调记录

- 数据集：`intent_evals/intent_master_v01`，Langfuse 快照 `2026-11-19T04:10:18Z`，本地 `intent_master_v01.jsonl` 94 条。
- 入口：Gateway `http://localhost:2026`，`assistant_id=data-agent`，模型 `Hy4-WorkBuddy-Free`，thinking 开启，账号认证；Judge `workbuddy-ai/hy4flash-free` 开启。
- 全量重跑：94 条，Langfuse Experiments 名称 `data-agent-intent-have-prompt-eval-task-20261119-7274`，写入 DataAgent 项目，记录 94 个 item（11:06:27–12:01:25 UTC，约 55 分钟）；`scored=94`、`failed=0`、`missing=0`；[Langfuse 实验](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/experiments/results?baseline=dcaef5b6e48d2947)。
- 全量 Run Scores：`execution_ok_rate=1.0`，`publish_call_accuracy=0.9362`，`publish_process_ok_rate=0.7021`，`arguments_schema_valid_rate=0.9551`，`next_step_correct_rate=0.9551`，`micro_rule_slot_f1=0.5504`，`micro_slot_f1=0.8062`，`intent_exact_match_rate=0.1685`，`rule_intent_exact_match_rate=0.0`，`judge_error_count=0`，`clarification_count=8`，`unexpected_question_count=1`，`avg_total_tokens=14633.7`，`p95_elapsed_seconds=49.142`。
- 报告：`reports/data-agent-intent-have-prompt-eval-task-full/` 下的 `report.md`、`metrics.json`、`manifest.json`、`cases.jsonl`；不包含查询文本、Gold 和原始轨迹。
- 此前实验数据已删除；误写到 Claude Code Trace 项目的 `data-agent-intent-have-prompt-eval-task-20261119-7262` 按用户要求暂时保留，当前有效实验为上述 DataAgent 条目。

Trace 覆盖仍为 `output_only`：task output 中的 `trace_id` 是 Langfuse experiment item 的根 observation，Gateway 侧 LLM/工具 Trace 属于另一个进程，本记录不声称二者存在父子关联。

### 11.3 专业分类指标口径

整次实验不再汇总手写 TP/FP/FN 公式，而是先把逐样本结果构造成标签数组，再调用 scikit-learn：

| 指标族 | 逐样本数组 | 标签空间 | 发布指标 |
| --- | --- | --- | --- |
| `rule_slot` | `(样本 × 标签)` 多标签指示矩阵；标签为 `(类别, 规范化文本, 出现序号)` | 数据集内闭合；重复槽位按出现序号保留 | micro/macro Precision、Recall、F1，子集准确率，MCC，Cohen's kappa，TN/FP/FN/TP，95% Wilson 区间 |
| `category` | `(样本 × 13 类)` 多标签指示矩阵 | 固定 13 个槽位类别，闭合 | 同上；衡量“是否识别出正确的意图类别” |
| `publish_decision` | `(样本 × 1)` 二分类数组 | must/must_not，闭合 | Precision、Recall、F1（统一发布为 `*_micro_*`，二分类时与普通 P/R/F1 相同）、准确率、MCC、Cohen's kappa、TN/FP/FN/TP |
| `slot` | 逐槽位二分类决策数组（TP、FP、FN 各一条） | Judge 语义匹配，开放 | micro Precision、Recall、F1，TN/FP/FN/TP；不发布 MCC/kappa（没有可定义的真负例） |

- `rule_slot` 的“真负例”是某个标签在某个样本的 Gold 和预测中都不存在；因此 MCC/kappa 依赖数据集标签词表，报告必须同时给出标签数、Gold 正例数和预测正例数，不能跨数据集直接比较。
- `slot` 的 Judge 匹配只保留索引元数据（`slot_match_count.metadata.matches`），不把 Gold 文本写进 Score；整次实验从元数据重建逐槽位决策数组。
- ROC-AUC 需要连续置信度。当前 Gateway 输出 `published_labels` 是硬标签，没有概率或分数，因此各指标族发布 `*_roc_auc_applicable=0` 并在 comment 说明原因；`metrics.py` 已保留 `roc_auc_scores` 参数，接入 score/probability 后自动发布真实 `*_roc_auc`。
- 比例类指标（子集准确率、二分类准确率）用 scipy `binomtest(...).proportion_ci(method="wilson")` 给出 95% 区间；F1 等非比例指标不伪造区间。
- 实验环境独立在 `evals/`：`uv sync --project evals` 创建 `evals/.venv`，依赖记录在 `evals/pyproject.toml` 和 `evals/uv.lock`，不写入 `backend/`。报告的 `manifest.json` 记录 `langfuse`、`scikit-learn`、`scipy`、`numpy` 实际版本。

### 阶段一：合同、数据与最新版环境

安装实施时最新 SDK，核实平台兼容性；接通配置解析与确定的启动方式。裁决 canonical 身份及争议 Gold，发布新数据版本。先验证纯评分器：Gold 自评、空预测、漏发布、重复槽位、数值边界、非法参数、Judge 失败，以及“一对一错”的 F1=2/3、Exact Match=1/2。

### 阶段二：真实应用控制流

通过被测生产服务的 HTTP/SSE 路由验收创建线程、提交运行、读取状态、脚本化回复、静态续跑、幂等重试、断线和显式取消。验证正常发布、非法参数后修复、澄清与发布同批、历史标签隔离、2023→2024 条件替换、等待后任意输入、自动继续及并发状态隔离。

现有 Gateway 集成测试可以提供预期行为和离线回归依据；适配器自身也可用 HTTP/SSE fixture 测试协议解析。正式基准的控制流验收和分数必须来自真实生产服务路由执行，不能用同进程 ASGI 或替换模型传输的运行结果替代。

### 阶段三：Trace、变体与小样本实跑

核验跨 HTTP 和服务端 worker 的 native 上下文与并发归属，回读 Experiment item 和应用 observations；验证已部署 A/B 服务版本的真实请求差异及失败处理。以少量生产路由真实调用验证适配器，明确 frozen 文本/消息/状态的覆盖等级。原始 SSE、HTTP/运行状态、工具结果、checkpoint 和停止原因必须互相对应。尚未实现原生跨进程关联时，按第 9 节如实记录 coverage。

### 阶段四：正式对照

先过程 frozen，再独立 live；按固定次数运行 RS，补充 EA 正常标签集并校准 Judge。分别导出阶段与完整回合结论，以及首版/最终版、维度、难度、任务类型和变体的分组结果。

每个 run 生成不可变的 report.md、metrics.json、manifest.json、cases.jsonl，必要原始证据放 raw/。报告列计划、适用、有效、失败、跳过、缺失数及原因。当前数据不足以支持的总体业务或安全结论，明确限定为挑战集回归。

最先应交付的是**裁决后的数据合同、通过真实应用控制流验收的薄适配器和可回读的 Langfuse 关联**；随后才进行正式 A/B 分数对照。

## 12. 官方参考

- [Langfuse Python SDK / PyPI](https://pypi.org/project/langfuse/)：本次核对最新稳定版本为 5.2.0。
- [Experiments via SDK](https://langfuse.com/docs/evaluation/experiments/experiments-via-sdk)。
- [SDK 5.2.0 的 Experiment 类型](https://github.com/langfuse/langfuse-python/blob/v5.2.0/langfuse/experiment.py) 与 [公开 runner 实现](https://github.com/langfuse/langfuse-python/blob/v5.2.0/langfuse/_client/client.py)：结果、错误和聚合的实际契约。
- [Datasets 与版本时间戳](https://langfuse.com/docs/evaluation/experiments/datasets)。
- [Python v4 → v5](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v4-to-v5)：平台要求与 API 迁移。
- [Trace IDs & Distributed Tracing](https://langfuse.com/docs/observability/features/trace-ids-and-distributed-tracing)。
- [LangChain / LangGraph 集成](https://langfuse.com/integrations/frameworks/langchain)。
- [Tracing Best Practices](https://langfuse.com/docs/observability/best-practices)。
- [LLM-as-a-Judge](https://langfuse.com/docs/evaluation/evaluation-methods/llm-as-a-judge)：结构化评分与人工校准。
