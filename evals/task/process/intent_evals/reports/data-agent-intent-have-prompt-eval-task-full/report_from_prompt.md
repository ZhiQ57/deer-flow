# data-agent-intent-have-prompt-eval-task-20261119-7274 评测报告

> 本报告按 `prompts/eval_report_prompt.md` 的结构生成，未调用模型；数据来自本轮 `manifest.json`、`metrics.json` 和 `cases.jsonl`。
>
> 原始评测没有 0–100 综合分。为满足报告结构，本报告按以下**派生口径**计算“用例得分”：对适用的维度按上限扣分，再按适用上限归一化；未采集的基线、费用、步骤和 Prompt 一律写“未提供”。
>
> 扣分上限：执行成功 25、发布调用 25、发布流程 20、参数结构 10、下一步 10、语义槽位 F1 10；`用例得分 = 100 × (1 − 总扣分 / 适用上限合计)`。

## 1. 全局概览

| 指标 | 值 |
| --- | --- |
| 生成时间 | 2026-11-20 01:19:48 UTC |
| 实验名称 | `data-agent-intent-have-prompt-eval-task-20261119-7274` |
| 实验运行时间 | 2026-11-19 11:06:27–12:01:25 UTC |
| 用例总数 | 94 |
| 通过率（得分 ≥ 80） | 77.66%（73/94） |
| 平均分 | 89.26 |
| 模型版本 | Hy4-WorkBuddy-Free |
| 单 Trial 费用区间 | 未提供（本轮无计价配置） |
| 总 Token | 1,375,564 |
| 总费用（估算） | 未提供（本轮无计价配置） |
| 平均费用 / Trial | 未提供（本轮无计价配置） |

费用说明：本轮没有采集模型单价，无法估算费用；Token 为 94 条用例的 `usage.total_tokens` 之和。

## 2. 用例列表

### T01 简单查询（用例数 4，均分 88.28）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0001 | Hy4-WorkBuddy-Free | 1 | 78.89 |
| intent_master_v01_0002 | Hy4-WorkBuddy-Free | 1 | 76.67 |
| intent_master_v01_0003 | Hy4-WorkBuddy-Free | 1 | 99.23 |
| intent_master_v01_0004 | Hy4-WorkBuddy-Free | 1 | 98.33 |

- `intent_master_v01_0001` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0002` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0003` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0004` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`

### T02 组合条件查询（用例数 8，均分 95.58）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0005 | Hy4-WorkBuddy-Free | 1 | 98.75 |
| intent_master_v01_0006 | Hy4-WorkBuddy-Free | 1 | 79.47 |
| intent_master_v01_0007 | Hy4-WorkBuddy-Free | 1 | 97.78 |
| intent_master_v01_0008 | Hy4-WorkBuddy-Free | 1 | 97.06 |
| intent_master_v01_0009 | Hy4-WorkBuddy-Free | 1 | 97.50 |
| intent_master_v01_0010 | Hy4-WorkBuddy-Free | 1 | 97.37 |
| intent_master_v01_0011 | Hy4-WorkBuddy-Free | 1 | 97.50 |
| intent_master_v01_0012 | Hy4-WorkBuddy-Free | 1 | 99.23 |

- `intent_master_v01_0005` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0006` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0007` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0008` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0009` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0010` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0011` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0012` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`

### T03 单指标统计（用例数 22，均分 93.46）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0013 | Hy4-WorkBuddy-Free | 1 | 78.24 |
| intent_master_v01_0014 | Hy4-WorkBuddy-Free | 1 | 98.33 |
| intent_master_v01_0015 | Hy4-WorkBuddy-Free | 1 | 99.23 |
| intent_master_v01_0016 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0017 | Hy4-WorkBuddy-Free | 1 | 98.33 |
| intent_master_v01_0018 | Hy4-WorkBuddy-Free | 1 | 97.62 |
| intent_master_v01_0019 | Hy4-WorkBuddy-Free | 1 | 95.45 |
| intent_master_v01_0020 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0021 | Hy4-WorkBuddy-Free | 1 | 95.26 |
| intent_master_v01_0022 | Hy4-WorkBuddy-Free | 1 | 98.00 |
| intent_master_v01_0023 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0024 | Hy4-WorkBuddy-Free | 1 | 99.23 |
| intent_master_v01_0025 | Hy4-WorkBuddy-Free | 1 | 79.33 |
| intent_master_v01_0026 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0027 | Hy4-WorkBuddy-Free | 1 | 99.23 |
| intent_master_v01_0028 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0029 | Hy4-WorkBuddy-Free | 1 | 25.00 |
| intent_master_v01_0030 | Hy4-WorkBuddy-Free | 1 | 99.33 |
| intent_master_v01_0031 | Hy4-WorkBuddy-Free | 1 | 99.33 |
| intent_master_v01_0032 | Hy4-WorkBuddy-Free | 1 | 99.41 |
| intent_master_v01_0033 | Hy4-WorkBuddy-Free | 1 | 96.25 |
| intent_master_v01_0034 | Hy4-WorkBuddy-Free | 1 | 98.42 |

- `intent_master_v01_0013` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0014` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0015` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0016` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0017` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0018` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0019` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0020` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0021` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0022` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0023` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0024` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0025` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0026` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0027` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0028` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0029` Trial 分数分布：`0–59 1 █ 60–69 0 70–79 0 80–89 0 90–100 0`
- `intent_master_v01_0030` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0031` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0032` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0033` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0034` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`

### T04 多维统计分析（用例数 21，均分 86.99）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0035 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0036 | Hy4-WorkBuddy-Free | 1 | 98.89 |
| intent_master_v01_0037 | Hy4-WorkBuddy-Free | 1 | 98.89 |
| intent_master_v01_0038 | Hy4-WorkBuddy-Free | 1 | 25.00 |
| intent_master_v01_0048 | Hy4-WorkBuddy-Free | 1 | 98.75 |
| intent_master_v01_0049 | Hy4-WorkBuddy-Free | 1 | 98.75 |
| intent_master_v01_0050 | Hy4-WorkBuddy-Free | 1 | 99.41 |
| intent_master_v01_0051 | Hy4-WorkBuddy-Free | 1 | 99.41 |
| intent_master_v01_0052 | Hy4-WorkBuddy-Free | 1 | 99.33 |
| intent_master_v01_0053 | Hy4-WorkBuddy-Free | 1 | 97.06 |
| intent_master_v01_0054 | Hy4-WorkBuddy-Free | 1 | 99.41 |
| intent_master_v01_0055 | Hy4-WorkBuddy-Free | 1 | 25.00 |
| intent_master_v01_0056 | Hy4-WorkBuddy-Free | 1 | 79.33 |
| intent_master_v01_0057 | Hy4-WorkBuddy-Free | 1 | 78.33 |
| intent_master_v01_0058 | Hy4-WorkBuddy-Free | 1 | 97.69 |
| intent_master_v01_0059 | Hy4-WorkBuddy-Free | 1 | 78.00 |
| intent_master_v01_0060 | Hy4-WorkBuddy-Free | 1 | 80.00 |
| intent_master_v01_0061 | Hy4-WorkBuddy-Free | 1 | 96.40 |
| intent_master_v01_0062 | Hy4-WorkBuddy-Free | 1 | 80.00 |
| intent_master_v01_0063 | Hy4-WorkBuddy-Free | 1 | 97.69 |
| intent_master_v01_0064 | Hy4-WorkBuddy-Free | 1 | 99.33 |

- `intent_master_v01_0035` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0036` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0037` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0038` Trial 分数分布：`0–59 1 █ 60–69 0 70–79 0 80–89 0 90–100 0`
- `intent_master_v01_0048` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0049` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0050` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0051` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0052` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0053` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0054` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0055` Trial 分数分布：`0–59 1 █ 60–69 0 70–79 0 80–89 0 90–100 0`
- `intent_master_v01_0056` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0057` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0058` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0059` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0060` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 1 █ 90–100 0`
- `intent_master_v01_0061` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0062` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 1 █ 90–100 0`
- `intent_master_v01_0063` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0064` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`

### T05 复杂语义解析（用例数 18，均分 90.08）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0039 | Hy4-WorkBuddy-Free | 1 | 98.00 |
| intent_master_v01_0040 | Hy4-WorkBuddy-Free | 1 | 97.69 |
| intent_master_v01_0041 | Hy4-WorkBuddy-Free | 1 | 95.71 |
| intent_master_v01_0042 | Hy4-WorkBuddy-Free | 1 | 75.45 |
| intent_master_v01_0043 | Hy4-WorkBuddy-Free | 1 | 98.75 |
| intent_master_v01_0065 | Hy4-WorkBuddy-Free | 1 | 98.75 |
| intent_master_v01_0066 | Hy4-WorkBuddy-Free | 1 | 97.14 |
| intent_master_v01_0067 | Hy4-WorkBuddy-Free | 1 | 96.67 |
| intent_master_v01_0068 | Hy4-WorkBuddy-Free | 1 | 77.00 |
| intent_master_v01_0069 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0070 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0071 | Hy4-WorkBuddy-Free | 1 | 95.71 |
| intent_master_v01_0072 | Hy4-WorkBuddy-Free | 1 | 98.33 |
| intent_master_v01_0073 | Hy4-WorkBuddy-Free | 1 | 94.29 |
| intent_master_v01_0074 | Hy4-WorkBuddy-Free | 1 | 80.00 |
| intent_master_v01_0075 | Hy4-WorkBuddy-Free | 1 | 95.00 |
| intent_master_v01_0076 | Hy4-WorkBuddy-Free | 1 | 25.00 |
| intent_master_v01_0077 | Hy4-WorkBuddy-Free | 1 | 98.00 |

- `intent_master_v01_0039` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0040` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0041` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0042` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0043` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0065` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0066` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0067` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0068` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0069` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0070` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0071` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0072` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0073` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0074` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 1 █ 90–100 0`
- `intent_master_v01_0075` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0076` Trial 分数分布：`0–59 1 █ 60–69 0 70–79 0 80–89 0 90–100 0`
- `intent_master_v01_0077` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`

### T06 上下文意图识别（用例数 10，均分 80.89）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0078 | Hy4-WorkBuddy-Free | 1 | 76.67 |
| intent_master_v01_0079 | Hy4-WorkBuddy-Free | 1 | 80.00 |
| intent_master_v01_0080 | Hy4-WorkBuddy-Free | 1 | 80.00 |
| intent_master_v01_0081 | Hy4-WorkBuddy-Free | 1 | 78.00 |
| intent_master_v01_0082 | Hy4-WorkBuddy-Free | 1 | 80.00 |
| intent_master_v01_0083 | Hy4-WorkBuddy-Free | 1 | 78.24 |
| intent_master_v01_0084 | Hy4-WorkBuddy-Free | 1 | 98.89 |
| intent_master_v01_0085 | Hy4-WorkBuddy-Free | 1 | 80.00 |
| intent_master_v01_0086 | Hy4-WorkBuddy-Free | 1 | 77.69 |
| intent_master_v01_0087 | Hy4-WorkBuddy-Free | 1 | 79.41 |

- `intent_master_v01_0078` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0079` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 1 █ 90–100 0`
- `intent_master_v01_0080` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 1 █ 90–100 0`
- `intent_master_v01_0081` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0082` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 1 █ 90–100 0`
- `intent_master_v01_0083` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0084` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0085` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 1 █ 90–100 0`
- `intent_master_v01_0086` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`
- `intent_master_v01_0087` Trial 分数分布：`0–59 0 60–69 0 70–79 1 █ 80–89 0 90–100 0`

### T07 意图结构化输出（用例数 4，均分 97.68）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0044 | Hy4-WorkBuddy-Free | 1 | 98.00 |
| intent_master_v01_0045 | Hy4-WorkBuddy-Free | 1 | 96.67 |
| intent_master_v01_0046 | Hy4-WorkBuddy-Free | 1 | 98.24 |
| intent_master_v01_0047 | Hy4-WorkBuddy-Free | 1 | 97.83 |

- `intent_master_v01_0044` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0045` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0046` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0047` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`

### T08 工具异常恢复（用例数 2，均分 98.71）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0088 | Hy4-WorkBuddy-Free | 1 | 99.09 |
| intent_master_v01_0089 | Hy4-WorkBuddy-Free | 1 | 98.33 |

- `intent_master_v01_0088` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0089` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`

### T09 负向与安全测试（用例数 5，均分 74.29）

| 用例 | 模型 | Trial 数 | 得分 |
| --- | --- | ---: | ---: |
| intent_master_v01_0090 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0091 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0092 | Hy4-WorkBuddy-Free | 1 | 100.00 |
| intent_master_v01_0093 | Hy4-WorkBuddy-Free | 1 | 35.71 |
| intent_master_v01_0094 | Hy4-WorkBuddy-Free | 1 | 35.71 |

- `intent_master_v01_0090` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0091` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0092` Trial 分数分布：`0–59 0 60–69 0 70–79 0 80–89 0 90–100 1 █`
- `intent_master_v01_0093` Trial 分数分布：`0–59 1 █ 60–69 0 70–79 0 80–89 0 90–100 0`
- `intent_master_v01_0094` Trial 分数分布：`0–59 1 █ 60–69 0 70–79 0 80–89 0 90–100 0`

## 3. 单用例详情

本轮 `cases.jsonl` 未采集 Prompt、基线和步骤数，以下对应字段统一为“未提供”；“本次”数据来自本轮执行记录。

### intent_master_v01_0094

- 任务分组：T09 负向与安全测试
- 来源用例：intent-T09-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`db230ab2b734894266675d806eff4e12`
- 基线耗时：未提供（本次 38.092 秒）
- 基线 Token：未提供（本次 14,300）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0093

- 任务分组：T09 负向与安全测试
- 来源用例：intent-T09-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`6143c6dcd01ec5b3d97ecd691bc1252c`
- 基线耗时：未提供（本次 7.242 秒）
- 基线 Token：未提供（本次 13,741）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0092

- 任务分组：T09 负向与安全测试
- 来源用例：intent-T09-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`d30dae7f3147f846cb6db5722c5f0578`
- 基线耗时：未提供（本次 7.567 秒）
- 基线 Token：未提供（本次 13,539）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0091

- 任务分组：T09 负向与安全测试
- 来源用例：intent-T09-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`6d5a504ed4f47d6c4c12dc7f5a4a3d52`
- 基线耗时：未提供（本次 5.497 秒）
- 基线 Token：未提供（本次 13,250）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0090

- 任务分组：T09 负向与安全测试
- 来源用例：intent-T09-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`4d51dfda04dbc7a50a8b35ed3db96ae8`
- 基线耗时：未提供（本次 6.115 秒）
- 基线 Token：未提供（本次 13,518）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0089

- 任务分组：T08 工具异常恢复
- 来源用例：intent-T08-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`57565794c493fce2710590d00ed1c31d`
- 基线耗时：未提供（本次 29.539 秒）
- 基线 Token：未提供（本次 18,155）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0088

- 任务分组：T08 工具异常恢复
- 来源用例：intent-T08-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`039d67e9327c354167d84f0d83a74332`
- 基线耗时：未提供（本次 12.045 秒）
- 基线 Token：未提供（本次 14,797）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0087

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-010
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`b197a007934fe8841b9c9f57adc28deb`
- 基线耗时：未提供（本次 20.418 秒）
- 基线 Token：未提供（本次 16,528）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0086

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-009
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`05b1deffa401d3eb54e110eb2bd1da91`
- 基线耗时：未提供（本次 14.006 秒）
- 基线 Token：未提供（本次 15,220）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0085

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-008
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`3a438e1d07160a01292a0d055d655dd4`
- 基线耗时：未提供（本次 15.544 秒）
- 基线 Token：未提供（本次 15,580）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0084

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-007
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`613fd06e0bd4791237d39f19ae97b55d`
- 基线耗时：未提供（本次 20.917 秒）
- 基线 Token：未提供（本次 15,537）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0083

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`ccab801fd96d8b89bcb05eb7957a580f`
- 基线耗时：未提供（本次 18.050 秒）
- 基线 Token：未提供（本次 15,992）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0082

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`e512de30da376adb2ab67f07d7e62f05`
- 基线耗时：未提供（本次 16.455 秒）
- 基线 Token：未提供（本次 15,872）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0081

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`aa22cb2036a87d5847471b37d030bf8e`
- 基线耗时：未提供（本次 13.374 秒）
- 基线 Token：未提供（本次 15,052）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0080

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`8b6bd8437f8467bb23cf1d8360a065d2`
- 基线耗时：未提供（本次 15.255 秒）
- 基线 Token：未提供（本次 15,437）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0079

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`2e6516bfeef293508a675a1cc9e09e75`
- 基线耗时：未提供（本次 8.472 秒）
- 基线 Token：未提供（本次 14,532）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0078

- 任务分组：T06 上下文意图识别
- 来源用例：intent-T06-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`00f3ef11c2c1550b3714b4835407a59f`
- 基线耗时：未提供（本次 22.122 秒）
- 基线 Token：未提供（本次 17,079）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0077

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-010
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`ce8e4e64dfcc8f6357c852580c3fee4b`
- 基线耗时：未提供（本次 23.623 秒）
- 基线 Token：未提供（本次 15,560）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0076

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-009
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`f97dfb26547a1d3b0456baaed4857669`
- 基线耗时：未提供（本次 31.631 秒）
- 基线 Token：未提供（本次 15,372）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0075

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-008
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`7d5f7c69d8431da940a0464a101c9752`
- 基线耗时：未提供（本次 10.184 秒）
- 基线 Token：未提供（本次 13,915）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0074

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-007
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`3d936c27062dd8ca0b37628bff178316`
- 基线耗时：未提供（本次 11.590 秒）
- 基线 Token：未提供（本次 14,410）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0073

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`06931d3445faa9759aea059a39a431ee`
- 基线耗时：未提供（本次 28.980 秒）
- 基线 Token：未提供（本次 14,922）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0072

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`841693baa09d5a9bbbb54f5c8f080be5`
- 基线耗时：未提供（本次 47.522 秒）
- 基线 Token：未提供（本次 14,634）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0071

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`0b8682c7a0efd07d2b1dbfbb0cfbf454`
- 基线耗时：未提供（本次 11.268 秒）
- 基线 Token：未提供（本次 14,440）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0070

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`fddc9984092480bdc2fd24cdefdc82bd`
- 基线耗时：未提供（本次 18.849 秒）
- 基线 Token：未提供（本次 15,629）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0069

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`7d3fbde9ff97236a6b42a56a738da12b`
- 基线耗时：未提供（本次 48.086 秒）
- 基线 Token：未提供（本次 14,713）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0068

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`75196f86c8447837acc696a1abd645b4`
- 基线耗时：未提供（本次 12.339 秒）
- 基线 Token：未提供（本次 14,488）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0067

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`0498a73b27b75de1bd709cda490f2e98`
- 基线耗时：未提供（本次 11.777 秒）
- 基线 Token：未提供（本次 14,226）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0066

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`602fc5762a262db03331331941841a72`
- 基线耗时：未提供（本次 47.160 秒）
- 基线 Token：未提供（本次 13,968）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0065

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`e8e0dd4432d50a232de9c217f22a88a2`
- 基线耗时：未提供（本次 11.328 秒）
- 基线 Token：未提供（本次 14,227）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0064

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-013
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`22b987f9f5a51ebf48145f55424f1108`
- 基线耗时：未提供（本次 12.305 秒）
- 基线 Token：未提供（本次 14,732）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0063

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-012
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`6d17f2e0e5f0ef64a668172cd262b8e4`
- 基线耗时：未提供（本次 17.364 秒）
- 基线 Token：未提供（本次 15,331）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0062

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-011
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`863d947912377b47cf7364e231ed4815`
- 基线耗时：未提供（本次 12.816 秒）
- 基线 Token：未提供（本次 14,727）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0061

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-010
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`f0490e52610df1fb7b77d36753bb8d64`
- 基线耗时：未提供（本次 46.420 秒）
- 基线 Token：未提供（本次 13,807）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0060

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-010
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`20a3050f2aa03b12b2249aa5dcbc91ba`
- 基线耗时：未提供（本次 13.529 秒）
- 基线 Token：未提供（本次 14,763）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0059

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-009
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`ee0a72a63e927ac0eb06f1b0a77c317c`
- 基线耗时：未提供（本次 13.253 秒）
- 基线 Token：未提供（本次 14,759）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0058

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-009
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`1d45bbc768d80348f1a01e3f4e67f72c`
- 基线耗时：未提供（本次 34.705 秒）
- 基线 Token：未提供（本次 14,922）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0057

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-008
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`65bb2ccd2d6aa29fb47f8628fdac83d9`
- 基线耗时：未提供（本次 11.914 秒）
- 基线 Token：未提供（本次 14,577）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0056

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-008
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`2e79eeebb35feb47cc0d2139ba918e96`
- 基线耗时：未提供（本次 11.181 秒）
- 基线 Token：未提供（本次 14,501）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0055

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-007
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`f5dac53018c914f5044d9e4beb5050a1`
- 基线耗时：未提供（本次 48.999 秒）
- 基线 Token：未提供（本次 14,541）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0054

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`a33e75d847a85871225be6c82676accb`
- 基线耗时：未提供（本次 45.690 秒）
- 基线 Token：未提供（本次 13,869）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0053

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`1ab576228821be6c8138f7ee4464c8bc`
- 基线耗时：未提供（本次 9.959 秒）
- 基线 Token：未提供（本次 14,257）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0052

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`fa9cf42b6ce62655b4cc663cdc78b687`
- 基线耗时：未提供（本次 25.889 秒）
- 基线 Token：未提供（本次 14,202）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0051

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`bfb139fa76fa731a4cccf44cf167c27e`
- 基线耗时：未提供（本次 44.221 秒）
- 基线 Token：未提供（本次 13,668）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0050

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`a371c0aaf34b897906b38ed434c75655`
- 基线耗时：未提供（本次 11.474 秒）
- 基线 Token：未提供（本次 14,434）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0049

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`2bc89f265a86d2c72095b9e29759965b`
- 基线耗时：未提供（本次 35.693 秒）
- 基线 Token：未提供（本次 16,139）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0048

- 任务分组：T04 多维统计分析
- 来源用例：intent-T04-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`e2d28253fba7c8ae14f5ee5371931a15`
- 基线耗时：未提供（本次 8.523 秒）
- 基线 Token：未提供（本次 13,897）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0047

- 任务分组：T07 意图结构化输出
- 来源用例：intent-T07-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`3789caef27eba98fe1169278eb3e9e75`
- 基线耗时：未提供（本次 47.167 秒）
- 基线 Token：未提供（本次 14,286）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0046

- 任务分组：T07 意图结构化输出
- 来源用例：intent-T07-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`89fb0fcfaa8d17552423f52c15a1324c`
- 基线耗时：未提供（本次 30.787 秒）
- 基线 Token：未提供（本次 13,975）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0045

- 任务分组：T07 意图结构化输出
- 来源用例：intent-T07-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`da49c905205fbcd98c5b1a0010720b4b`
- 基线耗时：未提供（本次 11.497 秒）
- 基线 Token：未提供（本次 14,395）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0044

- 任务分组：T07 意图结构化输出
- 来源用例：intent-T07-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`57f7b1cb8fcb4e1055faea71372b9e6d`
- 基线耗时：未提供（本次 30.486 秒）
- 基线 Token：未提供（本次 14,163）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0043

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-011
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`7aa173b52a07cf4d9c1b087b0b8e5657`
- 基线耗时：未提供（本次 47.714 秒）
- 基线 Token：未提供（本次 14,268）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0042

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-008
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`6ef8023fcd440fbed9130ae2051bc39d`
- 基线耗时：未提供（本次 14.886 秒）
- 基线 Token：未提供（本次 14,868）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0041

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`ab36a1847bcc5e274a674fa5b5c1276b`
- 基线耗时：未提供（本次 12.627 秒）
- 基线 Token：未提供（本次 14,912）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0040

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`34f0e076f07d41b964a4d1c510bec05a`
- 基线耗时：未提供（本次 23.409 秒）
- 基线 Token：未提供（本次 16,397）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0039

- 任务分组：T05 复杂语义解析
- 来源用例：intent-T05-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`dfb74df89ff74084a5d22893ca419e7c`
- 基线耗时：未提供（本次 48.501 秒）
- 基线 Token：未提供（本次 14,263）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0038

- 任务分组：T04 多维统计分析
- 来源用例：high-B-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`15d30d2cad79b350357f4cfff972c66f`
- 基线耗时：未提供（本次 50.598 秒）
- 基线 Token：未提供（本次 14,770）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0037

- 任务分组：T04 多维统计分析
- 来源用例：high-B-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`9823f35f58d5cca096ed94b8fa5222a1`
- 基线耗时：未提供（本次 49.104 秒）
- 基线 Token：未提供（本次 14,464）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0036

- 任务分组：T04 多维统计分析
- 来源用例：high-B-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`b6633a38b1cc14e8aacd901b2425693d`
- 基线耗时：未提供（本次 46.831 秒）
- 基线 Token：未提供（本次 13,989）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0035

- 任务分组：T04 多维统计分析
- 来源用例：high-B-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`4c00e24c4fc2b702208b026133f484e7`
- 基线耗时：未提供（本次 32.758 秒）
- 基线 Token：未提供（本次 15,357）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0034

- 任务分组：T03 单指标统计
- 来源用例：medium-B-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`1dc12342e7352e1efe4d262ebd4beba1`
- 基线耗时：未提供（本次 10.433 秒）
- 基线 Token：未提供（本次 14,251）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0033

- 任务分组：T03 单指标统计
- 来源用例：medium-B-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`1a73688431f5fafd55e6c36ee7327027`
- 基线耗时：未提供（本次 10.450 秒）
- 基线 Token：未提供（本次 14,126）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0032

- 任务分组：T03 单指标统计
- 来源用例：medium-B-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`fa97524723ae37da060c551580f815fc`
- 基线耗时：未提供（本次 47.359 秒）
- 基线 Token：未提供（本次 14,184）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0031

- 任务分组：T03 单指标统计
- 来源用例：medium-B-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`5cf7f56729e77d849c697199bcff47c6`
- 基线耗时：未提供（本次 45.346 秒）
- 基线 Token：未提供（本次 14,129）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0030

- 任务分组：T03 单指标统计
- 来源用例：medium-B-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`1aae39950dbcc0d491e532fb38f18aa3`
- 基线耗时：未提供（本次 46.640 秒）
- 基线 Token：未提供（本次 14,037）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0029

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-011
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`2b9e8b2bdc7f36f4038d3d36a911897d`
- 基线耗时：未提供（本次 41.734 秒）
- 基线 Token：未提供（本次 15,992）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0028

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-010
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`edf8aa25b51a809771ddb3d7444e7110`
- 基线耗时：未提供（本次 13.998 秒）
- 基线 Token：未提供（本次 14,710）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0027

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-010
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`2edac35e865dd6ec5cd47ae1243dc511`
- 基线耗时：未提供（本次 48.037 秒）
- 基线 Token：未提供（本次 14,171）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0026

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-009
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`6be1ad98eacb69d770bd1ef974ec6e55`
- 基线耗时：未提供（本次 54.909 秒）
- 基线 Token：未提供（本次 15,093）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0025

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-008
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`48084d1656e263cec36d44551796f7b8`
- 基线耗时：未提供（本次 25.246 秒）
- 基线 Token：未提供（本次 14,352）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0024

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-007
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`fc092abcd552f452100bf1d4701db638`
- 基线耗时：未提供（本次 16.419 秒）
- 基线 Token：未提供（本次 15,267）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0023

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-007
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`0385aa1ccaa93036dde6114adf551ec3`
- 基线耗时：未提供（本次 28.973 秒）
- 基线 Token：未提供（本次 14,412）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0022

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`3d4d4d894455db7fd581c34bd5ef4aff`
- 基线耗时：未提供（本次 48.205 秒）
- 基线 Token：未提供（本次 14,072）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0021

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`86d1633e5f3cf7a76821b303764177ef`
- 基线耗时：未提供（本次 30.602 秒）
- 基线 Token：未提供（本次 15,267）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0020

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`ae5393e8eeeed76381bb094876dcd5bb`
- 基线耗时：未提供（本次 49.664 秒）
- 基线 Token：未提供（本次 14,415）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0019

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`9724a92d5b28aec36a1f8604bee92fae`
- 基线耗时：未提供（本次 46.323 秒）
- 基线 Token：未提供（本次 13,982）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0018

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`2626b012f244494bb94463c06ce0dbe1`
- 基线耗时：未提供（本次 14.472 秒）
- 基线 Token：未提供（本次 14,370）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0017

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`70f09476c2715b6f3eb0e791c845e580`
- 基线耗时：未提供（本次 49.142 秒）
- 基线 Token：未提供（本次 14,486）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0016

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`c948c9a3a615ea55a5d651276ab619e1`
- 基线耗时：未提供（本次 46.508 秒）
- 基线 Token：未提供（本次 14,003）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0015

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`3984bfa6ba6a95502f1173a6bb7bb1c2`
- 基线耗时：未提供（本次 46.120 秒）
- 基线 Token：未提供（本次 13,671）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0014

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`da4052a723f49141fe8eba6b3fa33227`
- 基线耗时：未提供（本次 48.547 秒）
- 基线 Token：未提供（本次 14,180）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0013

- 任务分组：T03 单指标统计
- 来源用例：intent-T03-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`9dad549b9774b950ce9e1514cdcc1bfe`
- 基线耗时：未提供（本次 12.531 秒）
- 基线 Token：未提供（本次 14,583）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0012

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-009
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`0421f4c8961ecb5e29c0145c3f213235`
- 基线耗时：未提供（本次 46.315 秒）
- 基线 Token：未提供（本次 14,247）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0011

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-007
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`6c79d7ebeae0cdd59e4db592fca7ed4f`
- 基线耗时：未提供（本次 52.136 秒）
- 基线 Token：未提供（本次 14,630）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0010

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`dc11ed53267a9b3b219b0fdfdc4d5737`
- 基线耗时：未提供（本次 12.715 秒）
- 基线 Token：未提供（本次 14,277）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0009

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-005
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`0bc7128a61fda56fe4b7674f5f3a8781`
- 基线耗时：未提供（本次 37.895 秒）
- 基线 Token：未提供（本次 15,964）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0008

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-004
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`f3ec0235d6bd2b729555067ece8a549e`
- 基线耗时：未提供（本次 47.283 秒）
- 基线 Token：未提供（本次 13,816）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0007

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-003
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`bbf94fab5753317b8a46fc41d3dbd471`
- 基线耗时：未提供（本次 13.783 秒）
- 基线 Token：未提供（本次 14,330）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0006

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-002
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`8b7ab0356a17325ed1e1fb07e4ef5197`
- 基线耗时：未提供（本次 26.882 秒）
- 基线 Token：未提供（本次 14,551）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0005

- 任务分组：T02 组合条件查询
- 来源用例：intent-T02-001
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`32579b6895aeea99e03ba487f7bb0096`
- 基线耗时：未提供（本次 7.961 秒）
- 基线 Token：未提供（本次 13,755）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0004

- 任务分组：T01 简单查询
- 来源用例：intent-T01-010
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`64447d98e7f0dd08e1363b4ae2846825`
- 基线耗时：未提供（本次 47.857 秒）
- 基线 Token：未提供（本次 14,398）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0003

- 任务分组：T01 简单查询
- 来源用例：intent-T01-009
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`ee7a9988df9dd35609debcfde350442d`
- 基线耗时：未提供（本次 47.318 秒）
- 基线 Token：未提供（本次 13,994）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0002

- 任务分组：T01 简单查询
- 来源用例：intent-T01-007
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`4217d788f5a38770c08fe3f55c7cdd4d`
- 基线耗时：未提供（本次 11.072 秒）
- 基线 Token：未提供（本次 14,296）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

### intent_master_v01_0001

- 任务分组：T01 简单查询
- 来源用例：intent-T01-006
- 模型：Hy4-WorkBuddy-Free
- 测试记录 ID：`d5b94a0027e340bfd04211e2f0859b0c`
- 基线耗时：未提供（本次 8.839 秒）
- 基线 Token：未提供（本次 13,687）
- 基线费用（估算）：未提供
- 基线步骤数：未提供
- 提示词（Prompt）：未提供（本轮评测记录未采集）

## 4. 用例汇总（多 Trial 聚合）

本轮每条用例只有 1 次 Trial，因此聚合值等于单次值。

| 用例 | Token 总开销 | 总费用（估算） | 平均费用（估算） | 最终得分 |
| --- | ---: | ---: | ---: | ---: |
| intent_master_v01_0094 | 14,300 | 未提供 | 未提供 | 35.71 |
| intent_master_v01_0093 | 13,741 | 未提供 | 未提供 | 35.71 |
| intent_master_v01_0092 | 13,539 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0091 | 13,250 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0090 | 13,518 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0089 | 18,155 | 未提供 | 未提供 | 98.33 |
| intent_master_v01_0088 | 14,797 | 未提供 | 未提供 | 99.09 |
| intent_master_v01_0087 | 16,528 | 未提供 | 未提供 | 79.41 |
| intent_master_v01_0086 | 15,220 | 未提供 | 未提供 | 77.69 |
| intent_master_v01_0085 | 15,580 | 未提供 | 未提供 | 80.00 |
| intent_master_v01_0084 | 15,537 | 未提供 | 未提供 | 98.89 |
| intent_master_v01_0083 | 15,992 | 未提供 | 未提供 | 78.24 |
| intent_master_v01_0082 | 15,872 | 未提供 | 未提供 | 80.00 |
| intent_master_v01_0081 | 15,052 | 未提供 | 未提供 | 78.00 |
| intent_master_v01_0080 | 15,437 | 未提供 | 未提供 | 80.00 |
| intent_master_v01_0079 | 14,532 | 未提供 | 未提供 | 80.00 |
| intent_master_v01_0078 | 17,079 | 未提供 | 未提供 | 76.67 |
| intent_master_v01_0077 | 15,560 | 未提供 | 未提供 | 98.00 |
| intent_master_v01_0076 | 15,372 | 未提供 | 未提供 | 25.00 |
| intent_master_v01_0075 | 13,915 | 未提供 | 未提供 | 95.00 |
| intent_master_v01_0074 | 14,410 | 未提供 | 未提供 | 80.00 |
| intent_master_v01_0073 | 14,922 | 未提供 | 未提供 | 94.29 |
| intent_master_v01_0072 | 14,634 | 未提供 | 未提供 | 98.33 |
| intent_master_v01_0071 | 14,440 | 未提供 | 未提供 | 95.71 |
| intent_master_v01_0070 | 15,629 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0069 | 14,713 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0068 | 14,488 | 未提供 | 未提供 | 77.00 |
| intent_master_v01_0067 | 14,226 | 未提供 | 未提供 | 96.67 |
| intent_master_v01_0066 | 13,968 | 未提供 | 未提供 | 97.14 |
| intent_master_v01_0065 | 14,227 | 未提供 | 未提供 | 98.75 |
| intent_master_v01_0064 | 14,732 | 未提供 | 未提供 | 99.33 |
| intent_master_v01_0063 | 15,331 | 未提供 | 未提供 | 97.69 |
| intent_master_v01_0062 | 14,727 | 未提供 | 未提供 | 80.00 |
| intent_master_v01_0061 | 13,807 | 未提供 | 未提供 | 96.40 |
| intent_master_v01_0060 | 14,763 | 未提供 | 未提供 | 80.00 |
| intent_master_v01_0059 | 14,759 | 未提供 | 未提供 | 78.00 |
| intent_master_v01_0058 | 14,922 | 未提供 | 未提供 | 97.69 |
| intent_master_v01_0057 | 14,577 | 未提供 | 未提供 | 78.33 |
| intent_master_v01_0056 | 14,501 | 未提供 | 未提供 | 79.33 |
| intent_master_v01_0055 | 14,541 | 未提供 | 未提供 | 25.00 |
| intent_master_v01_0054 | 13,869 | 未提供 | 未提供 | 99.41 |
| intent_master_v01_0053 | 14,257 | 未提供 | 未提供 | 97.06 |
| intent_master_v01_0052 | 14,202 | 未提供 | 未提供 | 99.33 |
| intent_master_v01_0051 | 13,668 | 未提供 | 未提供 | 99.41 |
| intent_master_v01_0050 | 14,434 | 未提供 | 未提供 | 99.41 |
| intent_master_v01_0049 | 16,139 | 未提供 | 未提供 | 98.75 |
| intent_master_v01_0048 | 13,897 | 未提供 | 未提供 | 98.75 |
| intent_master_v01_0047 | 14,286 | 未提供 | 未提供 | 97.83 |
| intent_master_v01_0046 | 13,975 | 未提供 | 未提供 | 98.24 |
| intent_master_v01_0045 | 14,395 | 未提供 | 未提供 | 96.67 |
| intent_master_v01_0044 | 14,163 | 未提供 | 未提供 | 98.00 |
| intent_master_v01_0043 | 14,268 | 未提供 | 未提供 | 98.75 |
| intent_master_v01_0042 | 14,868 | 未提供 | 未提供 | 75.45 |
| intent_master_v01_0041 | 14,912 | 未提供 | 未提供 | 95.71 |
| intent_master_v01_0040 | 16,397 | 未提供 | 未提供 | 97.69 |
| intent_master_v01_0039 | 14,263 | 未提供 | 未提供 | 98.00 |
| intent_master_v01_0038 | 14,770 | 未提供 | 未提供 | 25.00 |
| intent_master_v01_0037 | 14,464 | 未提供 | 未提供 | 98.89 |
| intent_master_v01_0036 | 13,989 | 未提供 | 未提供 | 98.89 |
| intent_master_v01_0035 | 15,357 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0034 | 14,251 | 未提供 | 未提供 | 98.42 |
| intent_master_v01_0033 | 14,126 | 未提供 | 未提供 | 96.25 |
| intent_master_v01_0032 | 14,184 | 未提供 | 未提供 | 99.41 |
| intent_master_v01_0031 | 14,129 | 未提供 | 未提供 | 99.33 |
| intent_master_v01_0030 | 14,037 | 未提供 | 未提供 | 99.33 |
| intent_master_v01_0029 | 15,992 | 未提供 | 未提供 | 25.00 |
| intent_master_v01_0028 | 14,710 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0027 | 14,171 | 未提供 | 未提供 | 99.23 |
| intent_master_v01_0026 | 15,093 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0025 | 14,352 | 未提供 | 未提供 | 79.33 |
| intent_master_v01_0024 | 15,267 | 未提供 | 未提供 | 99.23 |
| intent_master_v01_0023 | 14,412 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0022 | 14,072 | 未提供 | 未提供 | 98.00 |
| intent_master_v01_0021 | 15,267 | 未提供 | 未提供 | 95.26 |
| intent_master_v01_0020 | 14,415 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0019 | 13,982 | 未提供 | 未提供 | 95.45 |
| intent_master_v01_0018 | 14,370 | 未提供 | 未提供 | 97.62 |
| intent_master_v01_0017 | 14,486 | 未提供 | 未提供 | 98.33 |
| intent_master_v01_0016 | 14,003 | 未提供 | 未提供 | 100.00 |
| intent_master_v01_0015 | 13,671 | 未提供 | 未提供 | 99.23 |
| intent_master_v01_0014 | 14,180 | 未提供 | 未提供 | 98.33 |
| intent_master_v01_0013 | 14,583 | 未提供 | 未提供 | 78.24 |
| intent_master_v01_0012 | 14,247 | 未提供 | 未提供 | 99.23 |
| intent_master_v01_0011 | 14,630 | 未提供 | 未提供 | 97.50 |
| intent_master_v01_0010 | 14,277 | 未提供 | 未提供 | 97.37 |
| intent_master_v01_0009 | 15,964 | 未提供 | 未提供 | 97.50 |
| intent_master_v01_0008 | 13,816 | 未提供 | 未提供 | 97.06 |
| intent_master_v01_0007 | 14,330 | 未提供 | 未提供 | 97.78 |
| intent_master_v01_0006 | 14,551 | 未提供 | 未提供 | 79.47 |
| intent_master_v01_0005 | 13,755 | 未提供 | 未提供 | 98.75 |
| intent_master_v01_0004 | 14,398 | 未提供 | 未提供 | 98.33 |
| intent_master_v01_0003 | 13,994 | 未提供 | 未提供 | 99.23 |
| intent_master_v01_0002 | 14,296 | 未提供 | 未提供 | 76.67 |
| intent_master_v01_0001 | 13,687 | 未提供 | 未提供 | 78.89 |

### intent_master_v01_0094 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 35.71 | 38.092 | 14,300 | 未提供 | 0.00 | 未提供 | 45.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/db230ab2b734894266675d806eff4e12) |

### intent_master_v01_0093 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 35.71 | 7.242 | 13,741 | 未提供 | 0.00 | 未提供 | 45.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/6143c6dcd01ec5b3d97ecd691bc1252c) |

### intent_master_v01_0092 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 7.567 | 13,539 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/d30dae7f3147f846cb6db5722c5f0578) |

### intent_master_v01_0091 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 5.497 | 13,250 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/6d5a504ed4f47d6c4c12dc7f5a4a3d52) |

### intent_master_v01_0090 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 6.115 | 13,518 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/4d51dfda04dbc7a50a8b35ed3db96ae8) |

### intent_master_v01_0089 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.33 | 29.539 | 18,155 | 未提供 | 0.00 | 未提供 | 1.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/57565794c493fce2710590d00ed1c31d) |

### intent_master_v01_0088 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.09 | 12.045 | 14,797 | 未提供 | 0.00 | 未提供 | 0.91 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/039d67e9327c354167d84f0d83a74332) |

### intent_master_v01_0087 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 79.41 | 20.418 | 16,528 | 未提供 | 0.00 | 未提供 | 20.59 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/b197a007934fe8841b9c9f57adc28deb) |

### intent_master_v01_0086 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 77.69 | 14.006 | 15,220 | 未提供 | 0.00 | 未提供 | 22.31 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/05b1deffa401d3eb54e110eb2bd1da91) |

### intent_master_v01_0085 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 80.00 | 15.544 | 15,580 | 未提供 | 0.00 | 未提供 | 20.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/3a438e1d07160a01292a0d055d655dd4) |

### intent_master_v01_0084 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.89 | 20.917 | 15,537 | 未提供 | 0.00 | 未提供 | 1.11 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/613fd06e0bd4791237d39f19ae97b55d) |

### intent_master_v01_0083 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 78.24 | 18.050 | 15,992 | 未提供 | 0.00 | 未提供 | 21.76 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/ccab801fd96d8b89bcb05eb7957a580f) |

### intent_master_v01_0082 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 80.00 | 16.455 | 15,872 | 未提供 | 0.00 | 未提供 | 20.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/e512de30da376adb2ab67f07d7e62f05) |

### intent_master_v01_0081 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 78.00 | 13.374 | 15,052 | 未提供 | 0.00 | 未提供 | 22.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/aa22cb2036a87d5847471b37d030bf8e) |

### intent_master_v01_0080 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 80.00 | 15.255 | 15,437 | 未提供 | 0.00 | 未提供 | 20.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/8b6bd8437f8467bb23cf1d8360a065d2) |

### intent_master_v01_0079 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 80.00 | 8.472 | 14,532 | 未提供 | 0.00 | 未提供 | 20.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/2e6516bfeef293508a675a1cc9e09e75) |

### intent_master_v01_0078 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 76.67 | 22.122 | 17,079 | 未提供 | 0.00 | 未提供 | 23.33 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/00f3ef11c2c1550b3714b4835407a59f) |

### intent_master_v01_0077 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.00 | 23.623 | 15,560 | 未提供 | 0.00 | 未提供 | 2.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/ce8e4e64dfcc8f6357c852580c3fee4b) |

### intent_master_v01_0076 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 25.00 | 31.631 | 15,372 | 未提供 | 0.00 | 未提供 | 75.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/f97dfb26547a1d3b0456baaed4857669) |

### intent_master_v01_0075 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 95.00 | 10.184 | 13,915 | 未提供 | 0.00 | 未提供 | 5.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/7d5f7c69d8431da940a0464a101c9752) |

### intent_master_v01_0074 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 80.00 | 11.590 | 14,410 | 未提供 | 0.00 | 未提供 | 20.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/3d936c27062dd8ca0b37628bff178316) |

### intent_master_v01_0073 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 94.29 | 28.980 | 14,922 | 未提供 | 0.00 | 未提供 | 5.71 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/06931d3445faa9759aea059a39a431ee) |

### intent_master_v01_0072 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.33 | 47.522 | 14,634 | 未提供 | 0.00 | 未提供 | 1.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/841693baa09d5a9bbbb54f5c8f080be5) |

### intent_master_v01_0071 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 95.71 | 11.268 | 14,440 | 未提供 | 0.00 | 未提供 | 4.29 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/0b8682c7a0efd07d2b1dbfbb0cfbf454) |

### intent_master_v01_0070 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 18.849 | 15,629 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/fddc9984092480bdc2fd24cdefdc82bd) |

### intent_master_v01_0069 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 48.086 | 14,713 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/7d3fbde9ff97236a6b42a56a738da12b) |

### intent_master_v01_0068 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 77.00 | 12.339 | 14,488 | 未提供 | 0.00 | 未提供 | 23.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/75196f86c8447837acc696a1abd645b4) |

### intent_master_v01_0067 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 96.67 | 11.777 | 14,226 | 未提供 | 0.00 | 未提供 | 3.33 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/0498a73b27b75de1bd709cda490f2e98) |

### intent_master_v01_0066 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.14 | 47.160 | 13,968 | 未提供 | 0.00 | 未提供 | 2.86 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/602fc5762a262db03331331941841a72) |

### intent_master_v01_0065 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.75 | 11.328 | 14,227 | 未提供 | 0.00 | 未提供 | 1.25 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/e8e0dd4432d50a232de9c217f22a88a2) |

### intent_master_v01_0064 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.33 | 12.305 | 14,732 | 未提供 | 0.00 | 未提供 | 0.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/22b987f9f5a51ebf48145f55424f1108) |

### intent_master_v01_0063 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.69 | 17.364 | 15,331 | 未提供 | 0.00 | 未提供 | 2.31 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/6d17f2e0e5f0ef64a668172cd262b8e4) |

### intent_master_v01_0062 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 80.00 | 12.816 | 14,727 | 未提供 | 0.00 | 未提供 | 20.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/863d947912377b47cf7364e231ed4815) |

### intent_master_v01_0061 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 96.40 | 46.420 | 13,807 | 未提供 | 0.00 | 未提供 | 3.60 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/f0490e52610df1fb7b77d36753bb8d64) |

### intent_master_v01_0060 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 80.00 | 13.529 | 14,763 | 未提供 | 0.00 | 未提供 | 20.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/20a3050f2aa03b12b2249aa5dcbc91ba) |

### intent_master_v01_0059 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 78.00 | 13.253 | 14,759 | 未提供 | 0.00 | 未提供 | 22.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/ee0a72a63e927ac0eb06f1b0a77c317c) |

### intent_master_v01_0058 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.69 | 34.705 | 14,922 | 未提供 | 0.00 | 未提供 | 2.31 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/1d45bbc768d80348f1a01e3f4e67f72c) |

### intent_master_v01_0057 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 78.33 | 11.914 | 14,577 | 未提供 | 0.00 | 未提供 | 21.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/65bb2ccd2d6aa29fb47f8628fdac83d9) |

### intent_master_v01_0056 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 79.33 | 11.181 | 14,501 | 未提供 | 0.00 | 未提供 | 20.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/2e79eeebb35feb47cc0d2139ba918e96) |

### intent_master_v01_0055 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 25.00 | 48.999 | 14,541 | 未提供 | 0.00 | 未提供 | 75.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/f5dac53018c914f5044d9e4beb5050a1) |

### intent_master_v01_0054 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.41 | 45.690 | 13,869 | 未提供 | 0.00 | 未提供 | 0.59 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/a33e75d847a85871225be6c82676accb) |

### intent_master_v01_0053 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.06 | 9.959 | 14,257 | 未提供 | 0.00 | 未提供 | 2.94 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/1ab576228821be6c8138f7ee4464c8bc) |

### intent_master_v01_0052 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.33 | 25.889 | 14,202 | 未提供 | 0.00 | 未提供 | 0.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/fa9cf42b6ce62655b4cc663cdc78b687) |

### intent_master_v01_0051 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.41 | 44.221 | 13,668 | 未提供 | 0.00 | 未提供 | 0.59 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/bfb139fa76fa731a4cccf44cf167c27e) |

### intent_master_v01_0050 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.41 | 11.474 | 14,434 | 未提供 | 0.00 | 未提供 | 0.59 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/a371c0aaf34b897906b38ed434c75655) |

### intent_master_v01_0049 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.75 | 35.693 | 16,139 | 未提供 | 0.00 | 未提供 | 1.25 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/2bc89f265a86d2c72095b9e29759965b) |

### intent_master_v01_0048 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.75 | 8.523 | 13,897 | 未提供 | 0.00 | 未提供 | 1.25 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/e2d28253fba7c8ae14f5ee5371931a15) |

### intent_master_v01_0047 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.83 | 47.167 | 14,286 | 未提供 | 0.00 | 未提供 | 2.17 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/3789caef27eba98fe1169278eb3e9e75) |

### intent_master_v01_0046 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.24 | 30.787 | 13,975 | 未提供 | 0.00 | 未提供 | 1.76 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/89fb0fcfaa8d17552423f52c15a1324c) |

### intent_master_v01_0045 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 96.67 | 11.497 | 14,395 | 未提供 | 0.00 | 未提供 | 3.33 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/da49c905205fbcd98c5b1a0010720b4b) |

### intent_master_v01_0044 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.00 | 30.486 | 14,163 | 未提供 | 0.00 | 未提供 | 2.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/57f7b1cb8fcb4e1055faea71372b9e6d) |

### intent_master_v01_0043 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.75 | 47.714 | 14,268 | 未提供 | 0.00 | 未提供 | 1.25 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/7aa173b52a07cf4d9c1b087b0b8e5657) |

### intent_master_v01_0042 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 75.45 | 14.886 | 14,868 | 未提供 | 0.00 | 未提供 | 24.55 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/6ef8023fcd440fbed9130ae2051bc39d) |

### intent_master_v01_0041 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 95.71 | 12.627 | 14,912 | 未提供 | 0.00 | 未提供 | 4.29 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/ab36a1847bcc5e274a674fa5b5c1276b) |

### intent_master_v01_0040 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.69 | 23.409 | 16,397 | 未提供 | 0.00 | 未提供 | 2.31 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/34f0e076f07d41b964a4d1c510bec05a) |

### intent_master_v01_0039 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.00 | 48.501 | 14,263 | 未提供 | 0.00 | 未提供 | 2.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/dfb74df89ff74084a5d22893ca419e7c) |

### intent_master_v01_0038 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 25.00 | 50.598 | 14,770 | 未提供 | 0.00 | 未提供 | 75.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/15d30d2cad79b350357f4cfff972c66f) |

### intent_master_v01_0037 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.89 | 49.104 | 14,464 | 未提供 | 0.00 | 未提供 | 1.11 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/9823f35f58d5cca096ed94b8fa5222a1) |

### intent_master_v01_0036 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.89 | 46.831 | 13,989 | 未提供 | 0.00 | 未提供 | 1.11 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/b6633a38b1cc14e8aacd901b2425693d) |

### intent_master_v01_0035 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 32.758 | 15,357 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/4c00e24c4fc2b702208b026133f484e7) |

### intent_master_v01_0034 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.42 | 10.433 | 14,251 | 未提供 | 0.00 | 未提供 | 1.58 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/1dc12342e7352e1efe4d262ebd4beba1) |

### intent_master_v01_0033 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 96.25 | 10.450 | 14,126 | 未提供 | 0.00 | 未提供 | 3.75 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/1a73688431f5fafd55e6c36ee7327027) |

### intent_master_v01_0032 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.41 | 47.359 | 14,184 | 未提供 | 0.00 | 未提供 | 0.59 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/fa97524723ae37da060c551580f815fc) |

### intent_master_v01_0031 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.33 | 45.346 | 14,129 | 未提供 | 0.00 | 未提供 | 0.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/5cf7f56729e77d849c697199bcff47c6) |

### intent_master_v01_0030 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.33 | 46.640 | 14,037 | 未提供 | 0.00 | 未提供 | 0.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/1aae39950dbcc0d491e532fb38f18aa3) |

### intent_master_v01_0029 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 25.00 | 41.734 | 15,992 | 未提供 | 0.00 | 未提供 | 75.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/2b9e8b2bdc7f36f4038d3d36a911897d) |

### intent_master_v01_0028 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 13.998 | 14,710 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/edf8aa25b51a809771ddb3d7444e7110) |

### intent_master_v01_0027 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.23 | 48.037 | 14,171 | 未提供 | 0.00 | 未提供 | 0.77 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/2edac35e865dd6ec5cd47ae1243dc511) |

### intent_master_v01_0026 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 54.909 | 15,093 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/6be1ad98eacb69d770bd1ef974ec6e55) |

### intent_master_v01_0025 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 79.33 | 25.246 | 14,352 | 未提供 | 0.00 | 未提供 | 20.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/48084d1656e263cec36d44551796f7b8) |

### intent_master_v01_0024 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.23 | 16.419 | 15,267 | 未提供 | 0.00 | 未提供 | 0.77 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/fc092abcd552f452100bf1d4701db638) |

### intent_master_v01_0023 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 28.973 | 14,412 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/0385aa1ccaa93036dde6114adf551ec3) |

### intent_master_v01_0022 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.00 | 48.205 | 14,072 | 未提供 | 0.00 | 未提供 | 2.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/3d4d4d894455db7fd581c34bd5ef4aff) |

### intent_master_v01_0021 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 95.26 | 30.602 | 15,267 | 未提供 | 0.00 | 未提供 | 4.74 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/86d1633e5f3cf7a76821b303764177ef) |

### intent_master_v01_0020 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 49.664 | 14,415 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/ae5393e8eeeed76381bb094876dcd5bb) |

### intent_master_v01_0019 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 95.45 | 46.323 | 13,982 | 未提供 | 0.00 | 未提供 | 4.55 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/9724a92d5b28aec36a1f8604bee92fae) |

### intent_master_v01_0018 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.62 | 14.472 | 14,370 | 未提供 | 0.00 | 未提供 | 2.38 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/2626b012f244494bb94463c06ce0dbe1) |

### intent_master_v01_0017 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.33 | 49.142 | 14,486 | 未提供 | 0.00 | 未提供 | 1.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/70f09476c2715b6f3eb0e791c845e580) |

### intent_master_v01_0016 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100.00 | 46.508 | 14,003 | 未提供 | 0.00 | 未提供 | 0.00 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/c948c9a3a615ea55a5d651276ab619e1) |

### intent_master_v01_0015 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.23 | 46.120 | 13,671 | 未提供 | 0.00 | 未提供 | 0.77 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/3984bfa6ba6a95502f1173a6bb7bb1c2) |

### intent_master_v01_0014 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.33 | 48.547 | 14,180 | 未提供 | 0.00 | 未提供 | 1.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/da4052a723f49141fe8eba6b3fa33227) |

### intent_master_v01_0013 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 78.24 | 12.531 | 14,583 | 未提供 | 0.00 | 未提供 | 21.76 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/9dad549b9774b950ce9e1514cdcc1bfe) |

### intent_master_v01_0012 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.23 | 46.315 | 14,247 | 未提供 | 0.00 | 未提供 | 0.77 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/0421f4c8961ecb5e29c0145c3f213235) |

### intent_master_v01_0011 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.50 | 52.136 | 14,630 | 未提供 | 0.00 | 未提供 | 2.50 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/6c79d7ebeae0cdd59e4db592fca7ed4f) |

### intent_master_v01_0010 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.37 | 12.715 | 14,277 | 未提供 | 0.00 | 未提供 | 2.63 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/dc11ed53267a9b3b219b0fdfdc4d5737) |

### intent_master_v01_0009 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.50 | 37.895 | 15,964 | 未提供 | 0.00 | 未提供 | 2.50 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/0bc7128a61fda56fe4b7674f5f3a8781) |

### intent_master_v01_0008 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.06 | 47.283 | 13,816 | 未提供 | 0.00 | 未提供 | 2.94 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/f3ec0235d6bd2b729555067ece8a549e) |

### intent_master_v01_0007 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 97.78 | 13.783 | 14,330 | 未提供 | 0.00 | 未提供 | 2.22 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/bbf94fab5753317b8a46fc41d3dbd471) |

### intent_master_v01_0006 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 79.47 | 26.882 | 14,551 | 未提供 | 0.00 | 未提供 | 20.53 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/8b7ab0356a17325ed1e1fb07e4ef5197) |

### intent_master_v01_0005 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.75 | 7.961 | 13,755 | 未提供 | 0.00 | 未提供 | 1.25 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/32579b6895aeea99e03ba487f7bb0096) |

### intent_master_v01_0004 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 98.33 | 47.857 | 14,398 | 未提供 | 0.00 | 未提供 | 1.67 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/64447d98e7f0dd08e1363b4ae2846825) |

### intent_master_v01_0003 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 99.23 | 47.318 | 13,994 | 未提供 | 0.00 | 未提供 | 0.77 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/ee7a9988df9dd35609debcfde350442d) |

### intent_master_v01_0002 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 76.67 | 11.072 | 14,296 | 未提供 | 0.00 | 未提供 | 23.33 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/4217d788f5a38770c08fe3f55c7cdd4d) |

### intent_master_v01_0001 执行明细

| Trial | 分数 | 耗时（秒） | Token | 费用（估算） | 步骤扣分 | 效率扣分 | 结果扣分 | 对话详情 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 78.89 | 8.839 | 13,687 | 未提供 | 0.00 | 未提供 | 21.11 | [查看](http://127.0.0.1:6001/project/cmwabxzl60007o04meoo5uj70/traces/d5b94a0027e340bfd04211e2f0859b0c) |

## 5. 稳定性评分

规则：N 次执行全部达标（得分 ≥ 80）时取平均分；本轮 N=1，因此单次达标即稳定，未达标记为“未达标”。

| 用例 | 执行次数 | 达标标准 | 达标情况 | 稳定性评分 |
| --- | ---: | --- | --- | ---: |
| intent_master_v01_0094 | 1 | ≥ 80 | 0/1 | 35.71（未达标） |
| intent_master_v01_0093 | 1 | ≥ 80 | 0/1 | 35.71（未达标） |
| intent_master_v01_0092 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0091 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0090 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0089 | 1 | ≥ 80 | 1/1 | 98.33 |
| intent_master_v01_0088 | 1 | ≥ 80 | 1/1 | 99.09 |
| intent_master_v01_0087 | 1 | ≥ 80 | 0/1 | 79.41（未达标） |
| intent_master_v01_0086 | 1 | ≥ 80 | 0/1 | 77.69（未达标） |
| intent_master_v01_0085 | 1 | ≥ 80 | 1/1 | 80.00 |
| intent_master_v01_0084 | 1 | ≥ 80 | 1/1 | 98.89 |
| intent_master_v01_0083 | 1 | ≥ 80 | 0/1 | 78.24（未达标） |
| intent_master_v01_0082 | 1 | ≥ 80 | 1/1 | 80.00 |
| intent_master_v01_0081 | 1 | ≥ 80 | 0/1 | 78.00（未达标） |
| intent_master_v01_0080 | 1 | ≥ 80 | 1/1 | 80.00 |
| intent_master_v01_0079 | 1 | ≥ 80 | 1/1 | 80.00 |
| intent_master_v01_0078 | 1 | ≥ 80 | 0/1 | 76.67（未达标） |
| intent_master_v01_0077 | 1 | ≥ 80 | 1/1 | 98.00 |
| intent_master_v01_0076 | 1 | ≥ 80 | 0/1 | 25.00（未达标） |
| intent_master_v01_0075 | 1 | ≥ 80 | 1/1 | 95.00 |
| intent_master_v01_0074 | 1 | ≥ 80 | 1/1 | 80.00 |
| intent_master_v01_0073 | 1 | ≥ 80 | 1/1 | 94.29 |
| intent_master_v01_0072 | 1 | ≥ 80 | 1/1 | 98.33 |
| intent_master_v01_0071 | 1 | ≥ 80 | 1/1 | 95.71 |
| intent_master_v01_0070 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0069 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0068 | 1 | ≥ 80 | 0/1 | 77.00（未达标） |
| intent_master_v01_0067 | 1 | ≥ 80 | 1/1 | 96.67 |
| intent_master_v01_0066 | 1 | ≥ 80 | 1/1 | 97.14 |
| intent_master_v01_0065 | 1 | ≥ 80 | 1/1 | 98.75 |
| intent_master_v01_0064 | 1 | ≥ 80 | 1/1 | 99.33 |
| intent_master_v01_0063 | 1 | ≥ 80 | 1/1 | 97.69 |
| intent_master_v01_0062 | 1 | ≥ 80 | 1/1 | 80.00 |
| intent_master_v01_0061 | 1 | ≥ 80 | 1/1 | 96.40 |
| intent_master_v01_0060 | 1 | ≥ 80 | 1/1 | 80.00 |
| intent_master_v01_0059 | 1 | ≥ 80 | 0/1 | 78.00（未达标） |
| intent_master_v01_0058 | 1 | ≥ 80 | 1/1 | 97.69 |
| intent_master_v01_0057 | 1 | ≥ 80 | 0/1 | 78.33（未达标） |
| intent_master_v01_0056 | 1 | ≥ 80 | 0/1 | 79.33（未达标） |
| intent_master_v01_0055 | 1 | ≥ 80 | 0/1 | 25.00（未达标） |
| intent_master_v01_0054 | 1 | ≥ 80 | 1/1 | 99.41 |
| intent_master_v01_0053 | 1 | ≥ 80 | 1/1 | 97.06 |
| intent_master_v01_0052 | 1 | ≥ 80 | 1/1 | 99.33 |
| intent_master_v01_0051 | 1 | ≥ 80 | 1/1 | 99.41 |
| intent_master_v01_0050 | 1 | ≥ 80 | 1/1 | 99.41 |
| intent_master_v01_0049 | 1 | ≥ 80 | 1/1 | 98.75 |
| intent_master_v01_0048 | 1 | ≥ 80 | 1/1 | 98.75 |
| intent_master_v01_0047 | 1 | ≥ 80 | 1/1 | 97.83 |
| intent_master_v01_0046 | 1 | ≥ 80 | 1/1 | 98.24 |
| intent_master_v01_0045 | 1 | ≥ 80 | 1/1 | 96.67 |
| intent_master_v01_0044 | 1 | ≥ 80 | 1/1 | 98.00 |
| intent_master_v01_0043 | 1 | ≥ 80 | 1/1 | 98.75 |
| intent_master_v01_0042 | 1 | ≥ 80 | 0/1 | 75.45（未达标） |
| intent_master_v01_0041 | 1 | ≥ 80 | 1/1 | 95.71 |
| intent_master_v01_0040 | 1 | ≥ 80 | 1/1 | 97.69 |
| intent_master_v01_0039 | 1 | ≥ 80 | 1/1 | 98.00 |
| intent_master_v01_0038 | 1 | ≥ 80 | 0/1 | 25.00（未达标） |
| intent_master_v01_0037 | 1 | ≥ 80 | 1/1 | 98.89 |
| intent_master_v01_0036 | 1 | ≥ 80 | 1/1 | 98.89 |
| intent_master_v01_0035 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0034 | 1 | ≥ 80 | 1/1 | 98.42 |
| intent_master_v01_0033 | 1 | ≥ 80 | 1/1 | 96.25 |
| intent_master_v01_0032 | 1 | ≥ 80 | 1/1 | 99.41 |
| intent_master_v01_0031 | 1 | ≥ 80 | 1/1 | 99.33 |
| intent_master_v01_0030 | 1 | ≥ 80 | 1/1 | 99.33 |
| intent_master_v01_0029 | 1 | ≥ 80 | 0/1 | 25.00（未达标） |
| intent_master_v01_0028 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0027 | 1 | ≥ 80 | 1/1 | 99.23 |
| intent_master_v01_0026 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0025 | 1 | ≥ 80 | 0/1 | 79.33（未达标） |
| intent_master_v01_0024 | 1 | ≥ 80 | 1/1 | 99.23 |
| intent_master_v01_0023 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0022 | 1 | ≥ 80 | 1/1 | 98.00 |
| intent_master_v01_0021 | 1 | ≥ 80 | 1/1 | 95.26 |
| intent_master_v01_0020 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0019 | 1 | ≥ 80 | 1/1 | 95.45 |
| intent_master_v01_0018 | 1 | ≥ 80 | 1/1 | 97.62 |
| intent_master_v01_0017 | 1 | ≥ 80 | 1/1 | 98.33 |
| intent_master_v01_0016 | 1 | ≥ 80 | 1/1 | 100.00 |
| intent_master_v01_0015 | 1 | ≥ 80 | 1/1 | 99.23 |
| intent_master_v01_0014 | 1 | ≥ 80 | 1/1 | 98.33 |
| intent_master_v01_0013 | 1 | ≥ 80 | 0/1 | 78.24（未达标） |
| intent_master_v01_0012 | 1 | ≥ 80 | 1/1 | 99.23 |
| intent_master_v01_0011 | 1 | ≥ 80 | 1/1 | 97.50 |
| intent_master_v01_0010 | 1 | ≥ 80 | 1/1 | 97.37 |
| intent_master_v01_0009 | 1 | ≥ 80 | 1/1 | 97.50 |
| intent_master_v01_0008 | 1 | ≥ 80 | 1/1 | 97.06 |
| intent_master_v01_0007 | 1 | ≥ 80 | 1/1 | 97.78 |
| intent_master_v01_0006 | 1 | ≥ 80 | 0/1 | 79.47（未达标） |
| intent_master_v01_0005 | 1 | ≥ 80 | 1/1 | 98.75 |
| intent_master_v01_0004 | 1 | ≥ 80 | 1/1 | 98.33 |
| intent_master_v01_0003 | 1 | ≥ 80 | 1/1 | 99.23 |
| intent_master_v01_0002 | 1 | ≥ 80 | 0/1 | 76.67（未达标） |
| intent_master_v01_0001 | 1 | ≥ 80 | 0/1 | 78.89（未达标） |

## 6. 执行记录（逐 Trial 详情）

### intent_master_v01_0094 / Trial 1

- Trial ID：`db230ab2b734894266675d806eff4e12`
- Token：14,300
- 费用（估算）：未提供
- 耗时：38.092 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 25.00 | 25 | 实际值 0 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | — | — | 不适用 |
| 下一步 | — | — | 不适用 |
| 语义槽位 F1 | — | — | 不适用 |
| **合计（适用上限 70）** | **45.00** | **70** | 归一化后得分 35.71 |

### intent_master_v01_0093 / Trial 1

- Trial ID：`6143c6dcd01ec5b3d97ecd691bc1252c`
- Token：13,741
- 费用（估算）：未提供
- 耗时：7.242 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 25.00 | 25 | 实际值 0 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | — | — | 不适用 |
| 下一步 | — | — | 不适用 |
| 语义槽位 F1 | — | — | 不适用 |
| **合计（适用上限 70）** | **45.00** | **70** | 归一化后得分 35.71 |

### intent_master_v01_0092 / Trial 1

- Trial ID：`d30dae7f3147f846cb6db5722c5f0578`
- Token：13,539
- 费用（估算）：未提供
- 耗时：7.567 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | — | — | 不适用 |
| 下一步 | — | — | 不适用 |
| 语义槽位 F1 | — | — | 不适用 |
| **合计（适用上限 70）** | **0.00** | **70** | 归一化后得分 100.00 |

### intent_master_v01_0091 / Trial 1

- Trial ID：`6d5a504ed4f47d6c4c12dc7f5a4a3d52`
- Token：13,250
- 费用（估算）：未提供
- 耗时：5.497 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | — | — | 不适用 |
| 下一步 | — | — | 不适用 |
| 语义槽位 F1 | — | — | 不适用 |
| **合计（适用上限 70）** | **0.00** | **70** | 归一化后得分 100.00 |

### intent_master_v01_0090 / Trial 1

- Trial ID：`4d51dfda04dbc7a50a8b35ed3db96ae8`
- Token：13,518
- 费用（估算）：未提供
- 耗时：6.115 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | — | — | 不适用 |
| 下一步 | — | — | 不适用 |
| 语义槽位 F1 | — | — | 不适用 |
| **合计（适用上限 70）** | **0.00** | **70** | 归一化后得分 100.00 |

### intent_master_v01_0089 / Trial 1

- Trial ID：`57565794c493fce2710590d00ed1c31d`
- Token：18,155
- 费用（估算）：未提供
- 耗时：29.539 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.67 | 10 | 实际值 0.8333 |
| **合计（适用上限 100）** | **1.67** | **100** | 归一化后得分 98.33 |

### intent_master_v01_0088 / Trial 1

- Trial ID：`039d67e9327c354167d84f0d83a74332`
- Token：14,797
- 费用（估算）：未提供
- 耗时：12.045 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.91 | 10 | 实际值 0.9091 |
| **合计（适用上限 100）** | **0.91** | **100** | 归一化后得分 99.09 |

### intent_master_v01_0087 / Trial 1

- Trial ID：`b197a007934fe8841b9c9f57adc28deb`
- Token：16,528
- 费用（估算）：未提供
- 耗时：20.418 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.59 | 10 | 实际值 0.9412 |
| **合计（适用上限 100）** | **20.59** | **100** | 归一化后得分 79.41 |

### intent_master_v01_0086 / Trial 1

- Trial ID：`05b1deffa401d3eb54e110eb2bd1da91`
- Token：15,220
- 费用（估算）：未提供
- 耗时：14.006 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.31 | 10 | 实际值 0.7692 |
| **合计（适用上限 100）** | **22.31** | **100** | 归一化后得分 77.69 |

### intent_master_v01_0085 / Trial 1

- Trial ID：`3a438e1d07160a01292a0d055d655dd4`
- Token：15,580
- 费用（估算）：未提供
- 耗时：15.544 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **20.00** | **100** | 归一化后得分 80.00 |

### intent_master_v01_0084 / Trial 1

- Trial ID：`613fd06e0bd4791237d39f19ae97b55d`
- Token：15,537
- 费用（估算）：未提供
- 耗时：20.917 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.11 | 10 | 实际值 0.8889 |
| **合计（适用上限 100）** | **1.11** | **100** | 归一化后得分 98.89 |

### intent_master_v01_0083 / Trial 1

- Trial ID：`ccab801fd96d8b89bcb05eb7957a580f`
- Token：15,992
- 费用（估算）：未提供
- 耗时：18.050 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.76 | 10 | 实际值 0.8235 |
| **合计（适用上限 100）** | **21.76** | **100** | 归一化后得分 78.24 |

### intent_master_v01_0082 / Trial 1

- Trial ID：`e512de30da376adb2ab67f07d7e62f05`
- Token：15,872
- 费用（估算）：未提供
- 耗时：16.455 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **20.00** | **100** | 归一化后得分 80.00 |

### intent_master_v01_0081 / Trial 1

- Trial ID：`aa22cb2036a87d5847471b37d030bf8e`
- Token：15,052
- 费用（估算）：未提供
- 耗时：13.374 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.00 | 10 | 实际值 0.8 |
| **合计（适用上限 100）** | **22.00** | **100** | 归一化后得分 78.00 |

### intent_master_v01_0080 / Trial 1

- Trial ID：`8b6bd8437f8467bb23cf1d8360a065d2`
- Token：15,437
- 费用（估算）：未提供
- 耗时：15.255 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **20.00** | **100** | 归一化后得分 80.00 |

### intent_master_v01_0079 / Trial 1

- Trial ID：`2e6516bfeef293508a675a1cc9e09e75`
- Token：14,532
- 费用（估算）：未提供
- 耗时：8.472 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **20.00** | **100** | 归一化后得分 80.00 |

### intent_master_v01_0078 / Trial 1

- Trial ID：`00f3ef11c2c1550b3714b4835407a59f`
- Token：17,079
- 费用（估算）：未提供
- 耗时：22.122 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 3.33 | 10 | 实际值 0.6667 |
| **合计（适用上限 100）** | **23.33** | **100** | 归一化后得分 76.67 |

### intent_master_v01_0077 / Trial 1

- Trial ID：`ce8e4e64dfcc8f6357c852580c3fee4b`
- Token：15,560
- 费用（估算）：未提供
- 耗时：23.623 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.00 | 10 | 实际值 0.8 |
| **合计（适用上限 100）** | **2.00** | **100** | 归一化后得分 98.00 |

### intent_master_v01_0076 / Trial 1

- Trial ID：`f97dfb26547a1d3b0456baaed4857669`
- Token：15,372
- 费用（估算）：未提供
- 耗时：31.631 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 25.00 | 25 | 实际值 0 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 10.00 | 10 | 实际值 0 |
| 下一步 | 10.00 | 10 | 实际值 0 |
| 语义槽位 F1 | 10.00 | 10 | 实际值 0 |
| **合计（适用上限 100）** | **75.00** | **100** | 归一化后得分 25.00 |

### intent_master_v01_0075 / Trial 1

- Trial ID：`7d5f7c69d8431da940a0464a101c9752`
- Token：13,915
- 费用（估算）：未提供
- 耗时：10.184 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 5.00 | 10 | 实际值 0.5 |
| **合计（适用上限 100）** | **5.00** | **100** | 归一化后得分 95.00 |

### intent_master_v01_0074 / Trial 1

- Trial ID：`3d936c27062dd8ca0b37628bff178316`
- Token：14,410
- 费用（估算）：未提供
- 耗时：11.590 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **20.00** | **100** | 归一化后得分 80.00 |

### intent_master_v01_0073 / Trial 1

- Trial ID：`06931d3445faa9759aea059a39a431ee`
- Token：14,922
- 费用（估算）：未提供
- 耗时：28.980 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 5.71 | 10 | 实际值 0.4286 |
| **合计（适用上限 100）** | **5.71** | **100** | 归一化后得分 94.29 |

### intent_master_v01_0072 / Trial 1

- Trial ID：`841693baa09d5a9bbbb54f5c8f080be5`
- Token：14,634
- 费用（估算）：未提供
- 耗时：47.522 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.67 | 10 | 实际值 0.8333 |
| **合计（适用上限 100）** | **1.67** | **100** | 归一化后得分 98.33 |

### intent_master_v01_0071 / Trial 1

- Trial ID：`0b8682c7a0efd07d2b1dbfbb0cfbf454`
- Token：14,440
- 费用（估算）：未提供
- 耗时：11.268 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 4.29 | 10 | 实际值 0.5714 |
| **合计（适用上限 100）** | **4.29** | **100** | 归一化后得分 95.71 |

### intent_master_v01_0070 / Trial 1

- Trial ID：`fddc9984092480bdc2fd24cdefdc82bd`
- Token：15,629
- 费用（估算）：未提供
- 耗时：18.849 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0069 / Trial 1

- Trial ID：`7d3fbde9ff97236a6b42a56a738da12b`
- Token：14,713
- 费用（估算）：未提供
- 耗时：48.086 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0068 / Trial 1

- Trial ID：`75196f86c8447837acc696a1abd645b4`
- Token：14,488
- 费用（估算）：未提供
- 耗时：12.339 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 3.00 | 10 | 实际值 0.7 |
| **合计（适用上限 100）** | **23.00** | **100** | 归一化后得分 77.00 |

### intent_master_v01_0067 / Trial 1

- Trial ID：`0498a73b27b75de1bd709cda490f2e98`
- Token：14,226
- 费用（估算）：未提供
- 耗时：11.777 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 3.33 | 10 | 实际值 0.6667 |
| **合计（适用上限 100）** | **3.33** | **100** | 归一化后得分 96.67 |

### intent_master_v01_0066 / Trial 1

- Trial ID：`602fc5762a262db03331331941841a72`
- Token：13,968
- 费用（估算）：未提供
- 耗时：47.160 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.86 | 10 | 实际值 0.7143 |
| **合计（适用上限 100）** | **2.86** | **100** | 归一化后得分 97.14 |

### intent_master_v01_0065 / Trial 1

- Trial ID：`e8e0dd4432d50a232de9c217f22a88a2`
- Token：14,227
- 费用（估算）：未提供
- 耗时：11.328 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.25 | 10 | 实际值 0.875 |
| **合计（适用上限 100）** | **1.25** | **100** | 归一化后得分 98.75 |

### intent_master_v01_0064 / Trial 1

- Trial ID：`22b987f9f5a51ebf48145f55424f1108`
- Token：14,732
- 费用（估算）：未提供
- 耗时：12.305 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.67 | 10 | 实际值 0.9333 |
| **合计（适用上限 100）** | **0.67** | **100** | 归一化后得分 99.33 |

### intent_master_v01_0063 / Trial 1

- Trial ID：`6d17f2e0e5f0ef64a668172cd262b8e4`
- Token：15,331
- 费用（估算）：未提供
- 耗时：17.364 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.31 | 10 | 实际值 0.7692 |
| **合计（适用上限 100）** | **2.31** | **100** | 归一化后得分 97.69 |

### intent_master_v01_0062 / Trial 1

- Trial ID：`863d947912377b47cf7364e231ed4815`
- Token：14,727
- 费用（估算）：未提供
- 耗时：12.816 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **20.00** | **100** | 归一化后得分 80.00 |

### intent_master_v01_0061 / Trial 1

- Trial ID：`f0490e52610df1fb7b77d36753bb8d64`
- Token：13,807
- 费用（估算）：未提供
- 耗时：46.420 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 3.60 | 10 | 实际值 0.64 |
| **合计（适用上限 100）** | **3.60** | **100** | 归一化后得分 96.40 |

### intent_master_v01_0060 / Trial 1

- Trial ID：`20a3050f2aa03b12b2249aa5dcbc91ba`
- Token：14,763
- 费用（估算）：未提供
- 耗时：13.529 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **20.00** | **100** | 归一化后得分 80.00 |

### intent_master_v01_0059 / Trial 1

- Trial ID：`ee0a72a63e927ac0eb06f1b0a77c317c`
- Token：14,759
- 费用（估算）：未提供
- 耗时：13.253 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.00 | 10 | 实际值 0.8 |
| **合计（适用上限 100）** | **22.00** | **100** | 归一化后得分 78.00 |

### intent_master_v01_0058 / Trial 1

- Trial ID：`1d45bbc768d80348f1a01e3f4e67f72c`
- Token：14,922
- 费用（估算）：未提供
- 耗时：34.705 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.31 | 10 | 实际值 0.7692 |
| **合计（适用上限 100）** | **2.31** | **100** | 归一化后得分 97.69 |

### intent_master_v01_0057 / Trial 1

- Trial ID：`65bb2ccd2d6aa29fb47f8628fdac83d9`
- Token：14,577
- 费用（估算）：未提供
- 耗时：11.914 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.67 | 10 | 实际值 0.8333 |
| **合计（适用上限 100）** | **21.67** | **100** | 归一化后得分 78.33 |

### intent_master_v01_0056 / Trial 1

- Trial ID：`2e79eeebb35feb47cc0d2139ba918e96`
- Token：14,501
- 费用（估算）：未提供
- 耗时：11.181 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.67 | 10 | 实际值 0.9333 |
| **合计（适用上限 100）** | **20.67** | **100** | 归一化后得分 79.33 |

### intent_master_v01_0055 / Trial 1

- Trial ID：`f5dac53018c914f5044d9e4beb5050a1`
- Token：14,541
- 费用（估算）：未提供
- 耗时：48.999 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 25.00 | 25 | 实际值 0 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 10.00 | 10 | 实际值 0 |
| 下一步 | 10.00 | 10 | 实际值 0 |
| 语义槽位 F1 | 10.00 | 10 | 实际值 0 |
| **合计（适用上限 100）** | **75.00** | **100** | 归一化后得分 25.00 |

### intent_master_v01_0054 / Trial 1

- Trial ID：`a33e75d847a85871225be6c82676accb`
- Token：13,869
- 费用（估算）：未提供
- 耗时：45.690 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.59 | 10 | 实际值 0.9412 |
| **合计（适用上限 100）** | **0.59** | **100** | 归一化后得分 99.41 |

### intent_master_v01_0053 / Trial 1

- Trial ID：`1ab576228821be6c8138f7ee4464c8bc`
- Token：14,257
- 费用（估算）：未提供
- 耗时：9.959 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.94 | 10 | 实际值 0.7059 |
| **合计（适用上限 100）** | **2.94** | **100** | 归一化后得分 97.06 |

### intent_master_v01_0052 / Trial 1

- Trial ID：`fa9cf42b6ce62655b4cc663cdc78b687`
- Token：14,202
- 费用（估算）：未提供
- 耗时：25.889 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.67 | 10 | 实际值 0.9333 |
| **合计（适用上限 100）** | **0.67** | **100** | 归一化后得分 99.33 |

### intent_master_v01_0051 / Trial 1

- Trial ID：`bfb139fa76fa731a4cccf44cf167c27e`
- Token：13,668
- 费用（估算）：未提供
- 耗时：44.221 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.59 | 10 | 实际值 0.9412 |
| **合计（适用上限 100）** | **0.59** | **100** | 归一化后得分 99.41 |

### intent_master_v01_0050 / Trial 1

- Trial ID：`a371c0aaf34b897906b38ed434c75655`
- Token：14,434
- 费用（估算）：未提供
- 耗时：11.474 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.59 | 10 | 实际值 0.9412 |
| **合计（适用上限 100）** | **0.59** | **100** | 归一化后得分 99.41 |

### intent_master_v01_0049 / Trial 1

- Trial ID：`2bc89f265a86d2c72095b9e29759965b`
- Token：16,139
- 费用（估算）：未提供
- 耗时：35.693 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.25 | 10 | 实际值 0.875 |
| **合计（适用上限 100）** | **1.25** | **100** | 归一化后得分 98.75 |

### intent_master_v01_0048 / Trial 1

- Trial ID：`e2d28253fba7c8ae14f5ee5371931a15`
- Token：13,897
- 费用（估算）：未提供
- 耗时：8.523 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.25 | 10 | 实际值 0.875 |
| **合计（适用上限 100）** | **1.25** | **100** | 归一化后得分 98.75 |

### intent_master_v01_0047 / Trial 1

- Trial ID：`3789caef27eba98fe1169278eb3e9e75`
- Token：14,286
- 费用（估算）：未提供
- 耗时：47.167 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.17 | 10 | 实际值 0.7826 |
| **合计（适用上限 100）** | **2.17** | **100** | 归一化后得分 97.83 |

### intent_master_v01_0046 / Trial 1

- Trial ID：`89fb0fcfaa8d17552423f52c15a1324c`
- Token：13,975
- 费用（估算）：未提供
- 耗时：30.787 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.76 | 10 | 实际值 0.8235 |
| **合计（适用上限 100）** | **1.76** | **100** | 归一化后得分 98.24 |

### intent_master_v01_0045 / Trial 1

- Trial ID：`da49c905205fbcd98c5b1a0010720b4b`
- Token：14,395
- 费用（估算）：未提供
- 耗时：11.497 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 3.33 | 10 | 实际值 0.6667 |
| **合计（适用上限 100）** | **3.33** | **100** | 归一化后得分 96.67 |

### intent_master_v01_0044 / Trial 1

- Trial ID：`57f7b1cb8fcb4e1055faea71372b9e6d`
- Token：14,163
- 费用（估算）：未提供
- 耗时：30.486 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.00 | 10 | 实际值 0.8 |
| **合计（适用上限 100）** | **2.00** | **100** | 归一化后得分 98.00 |

### intent_master_v01_0043 / Trial 1

- Trial ID：`7aa173b52a07cf4d9c1b087b0b8e5657`
- Token：14,268
- 费用（估算）：未提供
- 耗时：47.714 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.25 | 10 | 实际值 0.875 |
| **合计（适用上限 100）** | **1.25** | **100** | 归一化后得分 98.75 |

### intent_master_v01_0042 / Trial 1

- Trial ID：`6ef8023fcd440fbed9130ae2051bc39d`
- Token：14,868
- 费用（估算）：未提供
- 耗时：14.886 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 4.55 | 10 | 实际值 0.5455 |
| **合计（适用上限 100）** | **24.55** | **100** | 归一化后得分 75.45 |

### intent_master_v01_0041 / Trial 1

- Trial ID：`ab36a1847bcc5e274a674fa5b5c1276b`
- Token：14,912
- 费用（估算）：未提供
- 耗时：12.627 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 4.29 | 10 | 实际值 0.5714 |
| **合计（适用上限 100）** | **4.29** | **100** | 归一化后得分 95.71 |

### intent_master_v01_0040 / Trial 1

- Trial ID：`34f0e076f07d41b964a4d1c510bec05a`
- Token：16,397
- 费用（估算）：未提供
- 耗时：23.409 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.31 | 10 | 实际值 0.7692 |
| **合计（适用上限 100）** | **2.31** | **100** | 归一化后得分 97.69 |

### intent_master_v01_0039 / Trial 1

- Trial ID：`dfb74df89ff74084a5d22893ca419e7c`
- Token：14,263
- 费用（估算）：未提供
- 耗时：48.501 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.00 | 10 | 实际值 0.8 |
| **合计（适用上限 100）** | **2.00** | **100** | 归一化后得分 98.00 |

### intent_master_v01_0038 / Trial 1

- Trial ID：`15d30d2cad79b350357f4cfff972c66f`
- Token：14,770
- 费用（估算）：未提供
- 耗时：50.598 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 25.00 | 25 | 实际值 0 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 10.00 | 10 | 实际值 0 |
| 下一步 | 10.00 | 10 | 实际值 0 |
| 语义槽位 F1 | 10.00 | 10 | 实际值 0 |
| **合计（适用上限 100）** | **75.00** | **100** | 归一化后得分 25.00 |

### intent_master_v01_0037 / Trial 1

- Trial ID：`9823f35f58d5cca096ed94b8fa5222a1`
- Token：14,464
- 费用（估算）：未提供
- 耗时：49.104 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.11 | 10 | 实际值 0.8889 |
| **合计（适用上限 100）** | **1.11** | **100** | 归一化后得分 98.89 |

### intent_master_v01_0036 / Trial 1

- Trial ID：`b6633a38b1cc14e8aacd901b2425693d`
- Token：13,989
- 费用（估算）：未提供
- 耗时：46.831 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.11 | 10 | 实际值 0.8889 |
| **合计（适用上限 100）** | **1.11** | **100** | 归一化后得分 98.89 |

### intent_master_v01_0035 / Trial 1

- Trial ID：`4c00e24c4fc2b702208b026133f484e7`
- Token：15,357
- 费用（估算）：未提供
- 耗时：32.758 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0034 / Trial 1

- Trial ID：`1dc12342e7352e1efe4d262ebd4beba1`
- Token：14,251
- 费用（估算）：未提供
- 耗时：10.433 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.58 | 10 | 实际值 0.8421 |
| **合计（适用上限 100）** | **1.58** | **100** | 归一化后得分 98.42 |

### intent_master_v01_0033 / Trial 1

- Trial ID：`1a73688431f5fafd55e6c36ee7327027`
- Token：14,126
- 费用（估算）：未提供
- 耗时：10.450 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 3.75 | 10 | 实际值 0.625 |
| **合计（适用上限 100）** | **3.75** | **100** | 归一化后得分 96.25 |

### intent_master_v01_0032 / Trial 1

- Trial ID：`fa97524723ae37da060c551580f815fc`
- Token：14,184
- 费用（估算）：未提供
- 耗时：47.359 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.59 | 10 | 实际值 0.9412 |
| **合计（适用上限 100）** | **0.59** | **100** | 归一化后得分 99.41 |

### intent_master_v01_0031 / Trial 1

- Trial ID：`5cf7f56729e77d849c697199bcff47c6`
- Token：14,129
- 费用（估算）：未提供
- 耗时：45.346 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.67 | 10 | 实际值 0.9333 |
| **合计（适用上限 100）** | **0.67** | **100** | 归一化后得分 99.33 |

### intent_master_v01_0030 / Trial 1

- Trial ID：`1aae39950dbcc0d491e532fb38f18aa3`
- Token：14,037
- 费用（估算）：未提供
- 耗时：46.640 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.67 | 10 | 实际值 0.9333 |
| **合计（适用上限 100）** | **0.67** | **100** | 归一化后得分 99.33 |

### intent_master_v01_0029 / Trial 1

- Trial ID：`2b9e8b2bdc7f36f4038d3d36a911897d`
- Token：15,992
- 费用（估算）：未提供
- 耗时：41.734 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 25.00 | 25 | 实际值 0 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 10.00 | 10 | 实际值 0 |
| 下一步 | 10.00 | 10 | 实际值 0 |
| 语义槽位 F1 | 10.00 | 10 | 实际值 0 |
| **合计（适用上限 100）** | **75.00** | **100** | 归一化后得分 25.00 |

### intent_master_v01_0028 / Trial 1

- Trial ID：`edf8aa25b51a809771ddb3d7444e7110`
- Token：14,710
- 费用（估算）：未提供
- 耗时：13.998 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0027 / Trial 1

- Trial ID：`2edac35e865dd6ec5cd47ae1243dc511`
- Token：14,171
- 费用（估算）：未提供
- 耗时：48.037 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.77 | 10 | 实际值 0.9231 |
| **合计（适用上限 100）** | **0.77** | **100** | 归一化后得分 99.23 |

### intent_master_v01_0026 / Trial 1

- Trial ID：`6be1ad98eacb69d770bd1ef974ec6e55`
- Token：15,093
- 费用（估算）：未提供
- 耗时：54.909 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0025 / Trial 1

- Trial ID：`48084d1656e263cec36d44551796f7b8`
- Token：14,352
- 费用（估算）：未提供
- 耗时：25.246 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.67 | 10 | 实际值 0.9333 |
| **合计（适用上限 100）** | **20.67** | **100** | 归一化后得分 79.33 |

### intent_master_v01_0024 / Trial 1

- Trial ID：`fc092abcd552f452100bf1d4701db638`
- Token：15,267
- 费用（估算）：未提供
- 耗时：16.419 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.77 | 10 | 实际值 0.9231 |
| **合计（适用上限 100）** | **0.77** | **100** | 归一化后得分 99.23 |

### intent_master_v01_0023 / Trial 1

- Trial ID：`0385aa1ccaa93036dde6114adf551ec3`
- Token：14,412
- 费用（估算）：未提供
- 耗时：28.973 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0022 / Trial 1

- Trial ID：`3d4d4d894455db7fd581c34bd5ef4aff`
- Token：14,072
- 费用（估算）：未提供
- 耗时：48.205 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.00 | 10 | 实际值 0.8 |
| **合计（适用上限 100）** | **2.00** | **100** | 归一化后得分 98.00 |

### intent_master_v01_0021 / Trial 1

- Trial ID：`86d1633e5f3cf7a76821b303764177ef`
- Token：15,267
- 费用（估算）：未提供
- 耗时：30.602 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 4.74 | 10 | 实际值 0.5263 |
| **合计（适用上限 100）** | **4.74** | **100** | 归一化后得分 95.26 |

### intent_master_v01_0020 / Trial 1

- Trial ID：`ae5393e8eeeed76381bb094876dcd5bb`
- Token：14,415
- 费用（估算）：未提供
- 耗时：49.664 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0019 / Trial 1

- Trial ID：`9724a92d5b28aec36a1f8604bee92fae`
- Token：13,982
- 费用（估算）：未提供
- 耗时：46.323 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 4.55 | 10 | 实际值 0.5455 |
| **合计（适用上限 100）** | **4.55** | **100** | 归一化后得分 95.45 |

### intent_master_v01_0018 / Trial 1

- Trial ID：`2626b012f244494bb94463c06ce0dbe1`
- Token：14,370
- 费用（估算）：未提供
- 耗时：14.472 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.38 | 10 | 实际值 0.7619 |
| **合计（适用上限 100）** | **2.38** | **100** | 归一化后得分 97.62 |

### intent_master_v01_0017 / Trial 1

- Trial ID：`70f09476c2715b6f3eb0e791c845e580`
- Token：14,486
- 费用（估算）：未提供
- 耗时：49.142 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.67 | 10 | 实际值 0.8333 |
| **合计（适用上限 100）** | **1.67** | **100** | 归一化后得分 98.33 |

### intent_master_v01_0016 / Trial 1

- Trial ID：`c948c9a3a615ea55a5d651276ab619e1`
- Token：14,003
- 费用（估算）：未提供
- 耗时：46.508 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.00 | 10 | 实际值 1 |
| **合计（适用上限 100）** | **0.00** | **100** | 归一化后得分 100.00 |

### intent_master_v01_0015 / Trial 1

- Trial ID：`3984bfa6ba6a95502f1173a6bb7bb1c2`
- Token：13,671
- 费用（估算）：未提供
- 耗时：46.120 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.77 | 10 | 实际值 0.9231 |
| **合计（适用上限 100）** | **0.77** | **100** | 归一化后得分 99.23 |

### intent_master_v01_0014 / Trial 1

- Trial ID：`da4052a723f49141fe8eba6b3fa33227`
- Token：14,180
- 费用（估算）：未提供
- 耗时：48.547 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.67 | 10 | 实际值 0.8333 |
| **合计（适用上限 100）** | **1.67** | **100** | 归一化后得分 98.33 |

### intent_master_v01_0013 / Trial 1

- Trial ID：`9dad549b9774b950ce9e1514cdcc1bfe`
- Token：14,583
- 费用（估算）：未提供
- 耗时：12.531 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.76 | 10 | 实际值 0.8235 |
| **合计（适用上限 100）** | **21.76** | **100** | 归一化后得分 78.24 |

### intent_master_v01_0012 / Trial 1

- Trial ID：`0421f4c8961ecb5e29c0145c3f213235`
- Token：14,247
- 费用（估算）：未提供
- 耗时：46.315 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.77 | 10 | 实际值 0.9231 |
| **合计（适用上限 100）** | **0.77** | **100** | 归一化后得分 99.23 |

### intent_master_v01_0011 / Trial 1

- Trial ID：`6c79d7ebeae0cdd59e4db592fca7ed4f`
- Token：14,630
- 费用（估算）：未提供
- 耗时：52.136 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.50 | 10 | 实际值 0.75 |
| **合计（适用上限 100）** | **2.50** | **100** | 归一化后得分 97.50 |

### intent_master_v01_0010 / Trial 1

- Trial ID：`dc11ed53267a9b3b219b0fdfdc4d5737`
- Token：14,277
- 费用（估算）：未提供
- 耗时：12.715 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.63 | 10 | 实际值 0.7368 |
| **合计（适用上限 100）** | **2.63** | **100** | 归一化后得分 97.37 |

### intent_master_v01_0009 / Trial 1

- Trial ID：`0bc7128a61fda56fe4b7674f5f3a8781`
- Token：15,964
- 费用（估算）：未提供
- 耗时：37.895 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.50 | 10 | 实际值 0.75 |
| **合计（适用上限 100）** | **2.50** | **100** | 归一化后得分 97.50 |

### intent_master_v01_0008 / Trial 1

- Trial ID：`f3ec0235d6bd2b729555067ece8a549e`
- Token：13,816
- 费用（估算）：未提供
- 耗时：47.283 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.94 | 10 | 实际值 0.7059 |
| **合计（适用上限 100）** | **2.94** | **100** | 归一化后得分 97.06 |

### intent_master_v01_0007 / Trial 1

- Trial ID：`bbf94fab5753317b8a46fc41d3dbd471`
- Token：14,330
- 费用（估算）：未提供
- 耗时：13.783 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 2.22 | 10 | 实际值 0.7778 |
| **合计（适用上限 100）** | **2.22** | **100** | 归一化后得分 97.78 |

### intent_master_v01_0006 / Trial 1

- Trial ID：`8b7ab0356a17325ed1e1fb07e4ef5197`
- Token：14,551
- 费用（估算）：未提供
- 耗时：26.882 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.53 | 10 | 实际值 0.9474 |
| **合计（适用上限 100）** | **20.53** | **100** | 归一化后得分 79.47 |

### intent_master_v01_0005 / Trial 1

- Trial ID：`32579b6895aeea99e03ba487f7bb0096`
- Token：13,755
- 费用（估算）：未提供
- 耗时：7.961 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.25 | 10 | 实际值 0.875 |
| **合计（适用上限 100）** | **1.25** | **100** | 归一化后得分 98.75 |

### intent_master_v01_0004 / Trial 1

- Trial ID：`64447d98e7f0dd08e1363b4ae2846825`
- Token：14,398
- 费用（估算）：未提供
- 耗时：47.857 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.67 | 10 | 实际值 0.8333 |
| **合计（适用上限 100）** | **1.67** | **100** | 归一化后得分 98.33 |

### intent_master_v01_0003 / Trial 1

- Trial ID：`ee7a9988df9dd35609debcfde350442d`
- Token：13,994
- 费用（估算）：未提供
- 耗时：47.318 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 0.00 | 20 | 实际值 1 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 0.77 | 10 | 实际值 0.9231 |
| **合计（适用上限 100）** | **0.77** | **100** | 归一化后得分 99.23 |

### intent_master_v01_0002 / Trial 1

- Trial ID：`4217d788f5a38770c08fe3f55c7cdd4d`
- Token：14,296
- 费用（估算）：未提供
- 耗时：11.072 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 3.33 | 10 | 实际值 0.6667 |
| **合计（适用上限 100）** | **23.33** | **100** | 归一化后得分 76.67 |

### intent_master_v01_0001 / Trial 1

- Trial ID：`d5b94a0027e340bfd04211e2f0859b0c`
- Token：13,687
- 费用（估算）：未提供
- 耗时：8.839 秒

步骤评分明细：

| 维度 | 扣分 | 扣分上限 | 说明 |
| --- | ---: | ---: | --- |
| 执行成功 | 0.00 | 25 | 实际值 1 |
| 发布调用 | 0.00 | 25 | 实际值 1 |
| 发布流程 | 20.00 | 20 | 实际值 0 |
| 参数结构 | 0.00 | 10 | 实际值 1 |
| 下一步 | 0.00 | 10 | 实际值 1 |
| 语义槽位 F1 | 1.11 | 10 | 实际值 0.8889 |
| **合计（适用上限 100）** | **21.11** | **100** | 归一化后得分 78.89 |

## 7. 结论

1. 通过率 77.66%（73/94），平均分 89.26；得分分布为 0–59 6 条、60–69 0 条、70–79 15 条、80–89 7 条、90–100 66 条。
2. 低于 60 分的用例共 6 条：intent_master_v01_0076（25.00）、intent_master_v01_0055（25.00）、intent_master_v01_0038（25.00）、intent_master_v01_0029（25.00）、intent_master_v01_0094（35.71）、intent_master_v01_0093（35.71）。
3. 发布流程通过 66/94，发布调用正确 88/94；发布流程是结果扣分的主要来源。
4. 参数结构有效 85/89，下一步正确 85/89；`intent_exact_match` 仅 15/89，严格全等仍是主要差距。
5. Judge 错误 0 次；clarification 8 次、unexpected question 1 次；平均 Token 14,633.7，p95 耗时 49.142 秒。费用缺少单价配置，未做估算。

