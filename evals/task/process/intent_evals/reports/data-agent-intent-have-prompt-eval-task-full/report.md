# data-agent-intent-have-prompt-eval-task

- run_label: `full`
- dataset: `intent_evals/intent_master_v01` @ `2026-11-19T04:10:18+00:00`
- harness: `deerflow` (http://127.0.0.1:2026)
- assistant_id: `data-agent`
- model: `Hy4-WorkBuddy-Free`
- judge: `workbuddy-ai/hy4flash-free`
- trace_coverage: `output_only`
- concurrency: 1, timeout: 300s
- samples: 94, scored: 94, failed: 0, missing: 0

## Run scores

- `run_scored_items` = 94.0
- `run_judge_configured` = 1.0
- `run_expected_items` = 94.0
- `run_missing_items` = 0.0 — task 异常或未返回结果的样本数；为 0 才表示全部进入评分
- `execution_ok_rate` = 1.0 — sum=94, applicable=94
- `publish_call_accuracy_applicable` = 1.0 — applicable=94
- `publish_call_accuracy` = 0.9361702127659575 — sum=88, applicable=94
- `publish_process_ok_rate_applicable` = 1.0 — applicable=94
- `publish_process_ok_rate` = 0.7021276595744681 — sum=66, applicable=94
- `arguments_schema_valid_rate_applicable` = 1.0 — applicable=89
- `arguments_schema_valid_rate` = 0.9550561797752809 — sum=85, applicable=89
- `next_step_correct_rate` = 0.9550561797752809 — sum=85, applicable=89
- `micro_rule_slot_f1_applicable` = 1.0 — applicable=89
- `micro_rule_slot_f1` = 0.5503875968992248 — TP=355, FP=265, FN=315
- `micro_slot_f1_applicable` = 1.0 — applicable=89
- `micro_slot_f1` = 0.8062015503875969 — TP=520, FP=100, FN=150
- `rule_intent_exact_match_rate_applicable` = 1.0 — applicable=89
- `rule_intent_exact_match_rate` = 0.0 — sum=0, applicable=89
- `intent_exact_match_rate_applicable` = 1.0 — applicable=89
- `intent_exact_match_rate` = 0.16853932584269662 — sum=15, applicable=89
- `judge_slot_applicable_count` = 89.0 — count=89, sum=89
- `judge_error_count` = 0.0 — count=89, sum=0
- `clarification_count` = 8.0 — count=94, sum=8
- `unexpected_question_count` = 1.0 — count=94, sum=1
- `avg_total_tokens` = 14633.659574468085 — sum=1.37556e+06, applicable=94
- `p95_elapsed_seconds_applicable` = 1.0 — count=94
- `p95_elapsed_seconds` = 49.142 — p95, count=94

逐样本证据见 `cases.jsonl`；版本与配置见 `manifest.json`；机读指标见 `metrics.json`。
