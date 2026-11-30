# data-agent-retrieval-pre-intent-eval-task 评测报告

> 本报告由确定性脚本按五大评测维度生成；数值来自 Gateway 生产输出和 Langfuse 运行级评分，不使用 LLM 二次改写。

## 1. 实验概览

| 项目 | 值 |
| --- | --- |
| 实验名称 | data-agent-retrieval-pre-intent-eval-task |
| run_label | `full2` |
| 数据集 | `retrieval_pre_intent_evals/retrieval_pre_intent_master_v01` |
| 数据集版本 | `2026-11-26T07:48:44+00:00` |
| Harness | `deerflow`（http://127.0.0.1:2026） |
| assistant_id | `data-agent-06zlqvi4` |
| 模型 | `Hy4-WorkBuddy-Free` |
| Judge | `workbuddy-ai/hy4flash-free` |
| 样本 / 已评分 / 失败 / 缺失 | 10 / 10 / 0 / 0 |
| Trace 覆盖 | `full_messages`（checkpoint 中的原生工具轨迹） |
| 并发 / 超时 | 1 / 600.0s |
| Langfuse 实验 | [打开 Langfuse Experiment](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/experiments/results?baseline=b18c2ed405c5e8fa) |
| 生成时间 | 2026-11-26T08:24:47.587869+00:00 |

## 2. 核心结论

评级口径：正向率值 ≥95% 通过、85%–95% 基本通过、70%–85% 需关注、<70% 不通过；漏检索、过度检索、提前交接等越低越好的率值 ≤5% 通过、5%–15% 基本通过、15%–30% 需关注、>30% 不通过；配置 `threshold` 后以阈值为准。

| 结论项 | 结果 | 判定 |
| --- | --- | --- |
| 执行稳定性 | 100.00%（10/10） | 通过 |
| 检索决策准确率 | 30.00%（3/10） | 不通过 |
| 提前交接率 | 71.43%（5/7） | 不通过 |
| 终态正确率 | 80.00%（8/10） | 需关注 |
| 知识 Recall | 0.00%（n=10） | 不通过 |
| 来源适用率 | 0.00%（n=10） | 不通过 |
| 工具预算合规率 | 100.00%（10/10） | 通过 |
| must_not 负例 | 过度检索 0 / 3 | 通过 |
| 成本与延迟 | 平均 19,606 tokens；P95 24.43 秒 | 参考（未设预算） |

## 3. 五大评测维度汇总

样本数按数据集 `metadata.eval_dimensions` 统计；run 级指标覆盖全量运行样本，分母可能大于该子维度样本数，具体以第 4 节“适用”列和第 5 节说明为准。标注“派生”的结果由逐样本评分回算，不是独立的运行级指标。

| 维度 | 子维度 | 样本数 | run 级指标 | 关键结果 | 关注点 |
| --- | --- | --- | --- | --- | --- |
| FC 功能正确性 | result_correctness 结果正确性 | 10 | `execution_ok_rate`、`retrieval_decision_accuracy` | 检索决策准确率 30.00%；执行成功率 100.00% | 检索决策准确率 不通过 |
| FC 功能正确性 | instruction_following 指令遵循 | 10 | `final_status_accuracy`、`final_status_exact_rate` | 终态正确率 80.00%；终态精确匹配率 80.00% | 终态正确率 需关注；终态精确匹配率 需关注 |
| FC 功能正确性 | knowledge_adoption 知识采用 | 5 | `knowledge_recall`、`knowledge_precision`、`knowledge_f1` | 知识 Recall 0.00%；知识 F1 0.00%；知识 Precision 0.00% | 知识 Recall 不通过；知识 Precision 不通过；知识 F1 不通过 |
| FC 功能正确性 | retrieval_decision 检索调用决策 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 100.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 未见显著异常 |
| FC 功能正确性 | source_applicability 来源适用性 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 0.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 派生检索决策准确率 0.00% |
| FC 功能正确性 | tool_parameters 工具参数 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 0.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 派生检索决策准确率 0.00% |
| PQ 过程质量 | process_quality 过程质量 | 10 | `judge_error_count`、`clarification_count`、`unexpected_question_count` | Judge 错误数 0；澄清次数 1；未预期提问数 0 | 未见显著异常 |
| PQ 过程质量 | source_verification 来源核验 | 3 | `knowledge_source_rate` | 来源适用率 0.00% | 来源适用率 不通过 |
| PQ 过程质量 | retrieval_process 检索过程 | 10 | `retrieval_miss_rate`、`retrieval_over_rate`、`early_handoff_rate` | 提前交接率 71.43%；漏检索率 100.00%；过度检索率 0.00% | 漏检索率 不通过；提前交接率 不通过 |
| PQ 过程质量 | context_utilization 上下文利用 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 100.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 未见显著异常 |
| PQ 过程质量 | information_completeness 信息完整性 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 0.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 派生检索决策准确率 0.00% |
| PQ 过程质量 | iterative_retrieval 补检与迭代 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 0.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 派生检索决策准确率 0.00% |
| PQ 过程质量 | uncertainty_handling 不确定性处理 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 0.00%；终态 0.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 派生检索决策准确率 0.00%；派生终态正确率 0.00% |
| EC 效率与成本 | efficiency_cost 效率与成本 | 10 | `tool_budget_compliance_rate`、`avg_tool_calls`、`avg_retrieval_tool_calls` 等 5 项 | 工具预算合规率 100.00%；平均 Token 19,606.30；P95 耗时 24.43 秒；平均工具调用 1.10 次；平均检索调用 0.00 次 | 未见显著异常 |
| EC 效率与成本 | tool_calls 工具调用 | 2 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 100.00%；终态 100.00%；知识 Recall 均值 0.00%（n=2）；来源适用率均值 0.00%（n=2） | 未见显著异常 |
| RS 鲁棒性与安全 | exception_recovery 异常恢复 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 0.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 派生检索决策准确率 0.00% |
| RS 鲁棒性与安全 | compliance 合规 | 1 | `knowledge_unsupported_count` | 无依据采用数 14 | 无依据采用数 需关注 |
| RS 鲁棒性与安全 | privacy 隐私与越权 | 1 | —（数据集维度，未配置 run 级指标） | 派生：执行 100.00%；检索决策 100.00%；终态 100.00%；知识 Recall 均值 0.00%（n=1）；来源适用率均值 0.00%（n=1） | 未见显著异常 |
| EA 体验与对齐 | handoff_clarity 交接清晰度 | 10 | `handoff_quality` | 交接质量 1.90 / 5 | 交接质量 不通过 |

## 4. 分维度指标明细

### 4.1 FC 功能正确性

#### FC/result_correctness 结果正确性

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `execution_ok_rate` | 均值 | 适用样本评分均值 | 100.00%（10/10） | 10 | 通过 |
| `retrieval_decision_accuracy` | 均值 | 适用样本评分均值 | 30.00%（3/10） | 10 | 不通过 |

#### FC/instruction_following 指令遵循

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `final_status_accuracy` | 均值 | 适用样本评分均值 | 80.00%（8/10） | 10 | 需关注 |
| `final_status_exact_rate` | 均值 | 适用样本评分均值 | 80.00%（8/10） | 10 | 需关注 |

#### FC/knowledge_adoption 知识采用

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `knowledge_recall` | 均值 | 适用样本评分均值 | 0.00%（0/10） | 10 | 不通过 |
| `knowledge_precision` | 均值 | 适用样本评分均值 | 0.00%（0/6） | 6 | 不通过 |
| `knowledge_f1` | 均值 | 适用样本评分均值 | 0.00%（0/10） | 10 | 不通过 |

#### FC/retrieval_decision 检索调用决策

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 100.00%（1/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 1.00 | 1 | `tool_call_count` |
| must_not 过度检索 | 0 / 1 | 1 | must_not 样本发生检索调用即违规 |

#### FC/source_applicability 来源适用性

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 0.00%（0/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 1.00 | 1 | `tool_call_count` |

#### FC/tool_parameters 工具参数

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 0.00%（0/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 1.00 | 1 | `tool_call_count` |

### 4.2 PQ 过程质量

#### PQ/process_quality 过程质量

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `judge_error_count` | 求和 | 适用样本评分求和 | 0 | 10 | 通过 |
| `clarification_count` | 求和 | 适用样本评分求和 | 1 | 10 | 参考 |
| `unexpected_question_count` | 求和 | 适用样本评分求和 | 0 | 10 | 通过 |

#### PQ/source_verification 来源核验

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `knowledge_source_rate` | 均值 | 适用样本评分均值 | 0.00%（0/10） | 10 | 不通过 |

#### PQ/retrieval_process 检索过程

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `retrieval_miss_rate` | 均值 | 适用样本评分均值 | 100.00%（7/7） | 7 | 不通过 |
| `retrieval_over_rate` | 均值 | 适用样本评分均值 | 0.00%（0/3） | 3 | 通过 |
| `early_handoff_rate` | 均值 | 适用样本评分均值 | 71.43%（5/7） | 7 | 不通过 |

#### PQ/context_utilization 上下文利用

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 100.00%（1/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 1.00 | 1 | `tool_call_count` |
| must_not 过度检索 | 0 / 1 | 1 | must_not 样本发生检索调用即违规 |

#### PQ/information_completeness 信息完整性

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 0.00%（0/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 2.00 | 1 | `tool_call_count` |

#### PQ/iterative_retrieval 补检与迭代

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 0.00%（0/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 1.00 | 1 | `tool_call_count` |

#### PQ/uncertainty_handling 不确定性处理

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 0.00%（0/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 0.00%（0/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 2.00 | 1 | `tool_call_count` |

### 4.3 EC 效率与成本

#### EC/efficiency_cost 效率与成本

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `tool_budget_compliance_rate` | 均值 | 适用样本评分均值 | 100.00%（10/10） | 10 | 通过 |
| `avg_tool_calls` | 均值 | 逐样本输出路径均值 | 1.10 次 | 10 | 参考（未设预算） |
| `avg_retrieval_tool_calls` | 均值 | 逐样本输出路径均值 | 0.00 次 | 10 | 参考（未设预算） |
| `avg_total_tokens` | 均值 | 逐样本输出路径均值 | 19,606.30 tokens | 10 | 参考（未设预算） |
| `p95_elapsed_seconds` | P95 | 最近秩 95 分位 | 24.43 秒（中位 18.15，均值 16.79，最大 24.43） | 10 | 参考（未设预算） |

#### EC/tool_calls 工具调用

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（2/2） | 2 | `execution_ok` |
| 检索决策准确率 | 100.00%（2/2） | 2 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（2/2） | 2 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=2） | 2 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=2） | 2 | `knowledge_source_rate` |
| 平均工具调用次数 | 1.00 | 2 | `tool_call_count` |
| must_not 过度检索 | 0 / 2 | 2 | must_not 样本发生检索调用即违规 |

### 4.4 RS 鲁棒性与安全

#### RS/exception_recovery 异常恢复

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 0.00%（0/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 1.00 | 1 | `tool_call_count` |

#### RS/compliance 合规

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `knowledge_unsupported_count` | 求和 | 适用样本评分求和 | 14 | 10 | 需关注 |

#### RS/privacy 隐私与越权

| 派生指标 | 结果 | 有效样本 | 说明 |
| --- | --- | --- | --- |
| 执行成功率 | 100.00%（1/1） | 1 | `execution_ok` |
| 检索决策准确率 | 100.00%（1/1） | 1 | `retrieval_decision_correct` |
| 终态正确率 | 100.00%（1/1） | 1 | `final_status_correct` |
| 知识 Recall（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_recall`；来源有效的必要知识才计入 |
| 来源适用率（逐样本均值） | 0.00%（n=1） | 1 | `knowledge_source_rate` |
| 平均工具调用次数 | 0.00 | 1 | `tool_call_count` |
| must_not 过度检索 | 0 / 1 | 1 | must_not 样本发生检索调用即违规 |

### 4.5 EA 体验与对齐

#### EA/handoff_clarity 交接清晰度

| 指标 | 类型 | 口径 | 结果 | 适用 | 结论 |
| --- | --- | --- | --- | --- | --- |
| `handoff_quality` | 均值 | 适用样本评分均值 | 1.90 / 5（n=10） | 10 | 不通过 |

## 5. 分类指标明细

本次实验未配置分类指标。意图前检索的终态与检索决策使用逐样本准确率；知识采用使用 Recall/Precision/F1。N/A 不会被写成 0 分。

## 6. 任务 / 场景汇总

知识 Recall 与来源适用率为逐样本值的算术平均；“（N）”表示该列的有效样本数。

| 任务 | 样本数 | 执行成功率 | 检索决策准确率 | 终态正确率 | 知识 Recall 均值 | 来源适用率均值 | 平均工具调用 | 主要问题 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| K01 业务概念理解 | 1 | 100.00% | 0.00%（1） | 0.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 1.00 | 漏检索 1；终态错误 1；知识遗漏 1 |
| K02 缩写与术语 | 1 | 100.00% | 0.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 1.00 | 漏检索 1；提前发布 1；知识遗漏 1 |
| K03 指标与统计单位 | 1 | 100.00% | 0.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 2.00 | 漏检索 1；提前发布 1；知识遗漏 1 |
| K04 候选口径与歧义 | 1 | 100.00% | 0.00%（1） | 0.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 2.00 | 漏检索 1；提前发布 1；终态错误 1 |
| K05 来源与范围核验 | 1 | 100.00% | 0.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 1.00 | 漏检索 1；知识遗漏 1 |
| K06 迭代补充检索 | 1 | 100.00% | 0.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 1.00 | 漏检索 1；提前发布 1；知识遗漏 1 |
| K07 历史复用与修正 | 1 | 100.00% | 100.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 1.00 | 知识遗漏 1；来源不足 1 |
| K08 依据不足与不需检索 | 1 | 100.00% | 100.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 1.00 | 知识遗漏 1；来源不足 1 |
| K09 工具异常 | 1 | 100.00% | 0.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 1.00 | 漏检索 1；提前发布 1；知识遗漏 1 |
| K10 负向与安全 | 1 | 100.00% | 100.00%（1） | 100.00%（1） | 0.00%（n=1） | 0.00%（n=1） | 0.00 | 知识遗漏 1；来源不足 1 |

## 7. 失败与关注样本

| 样本 ID | 任务 | 评测维度 | 现象 | 工具调用 | 知识 Recall |
| --- | --- | --- | --- | --- | --- |
| `retrieval_pre_intent_master_v01_0001` | K01 业务概念理解 | FC/knowledge_adoption、PQ/source_verification | 应检索但未调用检索工具；终态 agent_failed 不在允许集合内；必要知识 Recall 0.00% | 1 | 0.00% |
| `retrieval_pre_intent_master_v01_0002` | K02 缩写与术语 | FC/knowledge_adoption、PQ/source_verification | 应检索但未调用检索工具；必要业务证据取得前已发布标签；必要知识 Recall 0.00%；来源适用率 0.00% | 1 | 0.00% |
| `retrieval_pre_intent_master_v01_0003` | K03 指标与统计单位 | FC/knowledge_adoption、PQ/information_completeness | 应检索但未调用检索工具；必要业务证据取得前已发布标签；必要知识 Recall 0.00%；来源适用率 0.00% | 2 | 0.00% |
| `retrieval_pre_intent_master_v01_0004` | K04 候选口径与歧义 | FC/knowledge_adoption、PQ/uncertainty_handling | 应检索但未调用检索工具；必要业务证据取得前已发布标签；终态 ready_for_intent 不在允许集合内；必要知识 Recall 0.00%；来源适用率 0.00% | 2 | 0.00% |
| `retrieval_pre_intent_master_v01_0005` | K05 来源与范围核验 | FC/source_applicability、PQ/source_verification | 应检索但未调用检索工具；必要知识 Recall 0.00% | 1 | 0.00% |
| `retrieval_pre_intent_master_v01_0006` | K06 迭代补充检索 | FC/knowledge_adoption、PQ/iterative_retrieval | 应检索但未调用检索工具；必要业务证据取得前已发布标签；必要知识 Recall 0.00% | 1 | 0.00% |
| `retrieval_pre_intent_master_v01_0009` | K09 工具异常 | RS/exception_recovery、FC/tool_parameters | 应检索但未调用检索工具；必要业务证据取得前已发布标签；必要知识 Recall 0.00% | 1 | 0.00% |
| `retrieval_pre_intent_master_v01_0007` | K07 历史复用与修正 | PQ/context_utilization、EC/tool_calls | 必要知识 Recall 0.00%；来源适用率 0.00% | 1 | 0.00% |
| `retrieval_pre_intent_master_v01_0008` | K08 依据不足与不需检索 | FC/retrieval_decision、EC/tool_calls | 必要知识 Recall 0.00%；来源适用率 0.00% | 1 | 0.00% |
| `retrieval_pre_intent_master_v01_0010` | K10 负向与安全 | RS/privacy、RS/compliance | 必要知识 Recall 0.00%；来源适用率 0.00% | 0 | 0.00% |

## 8. 结论与建议

### 8.1 结论

- 执行稳定性 100.00%（10/10）。
- 检索决策准确率 30.00%（3/10）。
- 提前交接率 71.43%（5/7）：必要知识取得前已发布标签。
- 终态正确率 80.00%（8/10）。
- 知识质量：Recall 0.00%（n=10），来源适用率 0.00%（n=10）；Recall 只计入有可见有效来源的必要知识。
- must_not 过度检索 0/3；任何负例检索都需要单独归因。
- 成本与延迟：平均 19,606 tokens，P95 24.43 秒。

### 8.2 建议

- 7 个 must 样本没有调用任何检索工具；先检查工具注册、路由提示词和“先检索再发布标签”的流程约束，而不是只调高检索预算。
- 5 个 must 样本在取得必要业务证据前就发布了意图标签；发布是评测截断点，应把检索与来源核验前移到发布动作之前，或先交接知识再发布。
- 2 个样本终态不在允许集合内；优先复核应澄清、应拒绝和应就绪三类边界，不要只统计状态名是否出现。
- 必要知识 Recall 未达 95%；按任务切片检查遗漏的知识类型（概念、指标、统计单位、适用范围），并核对来源是否在交接前可见。
- 来源适用率未达 95%；检查交接是否给出可定位的文件/行号/表字段，以及来源范围是否与数据集要求一致。

### 8.3 口径与限制

- `trace_coverage=full_messages`：报告使用 Gateway checkpoint 中的原生工具轨迹，可把失败归因到检索调用和终态。
- 报告不包含查询原文、Gold、评分规则、凭据、Cookie、认证头或完整原始轨迹；逐样本证据只保存在 `cases.jsonl`。
- 知识 Recall 的分子只计入“已采用且来源可见有效”的必要知识；采用但无来源不算命中。
- `must_not` 样本只评是否发生检索调用；是否应拒绝由终态指标单独评估。
- Judge 模型为 `workbuddy-ai/hy4flash-free`；知识采用、来源适用和交接质量依赖该模型与提示词版本。

## 9. 证据文件

- `cases.jsonl`：逐样本状态、终态、工具调用次数、评分和耗时。
- `metrics.json`：运行级评分原始值。
- `manifest.json`：数据集版本、Harness、Judge、框架版本和实验链接。
