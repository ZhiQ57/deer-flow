# intent-have-prompt-eval-task

- run_label: `full`
- dataset: `intent_evals/intent_master_v01` @ `2026-11-19T04:10:18+00:00`
- harness: `deerflow` (http://localhost:2026)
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
- `publish_call_accuracy` = 0.7553191489361702 — sum=71, applicable=94
- `publish_process_ok_rate_applicable` = 1.0 — applicable=94
- `publish_process_ok_rate` = 0.7659574468085106 — sum=72, applicable=94
- `arguments_schema_valid_rate_applicable` = 1.0 — applicable=89
- `arguments_schema_valid_rate` = 0.7528089887640449 — sum=67, applicable=89
- `next_step_correct_rate` = 0.7528089887640449 — sum=67, applicable=89
- `micro_rule_slot_f1_applicable` = 1.0 — applicable=89
- `micro_rule_slot_f1` = 0.4757785467128028 — TP=275, FP=211, FN=395
- `micro_slot_f1_applicable` = 1.0 — applicable=89
- `micro_slot_f1` = 0.6903114186851211 — TP=399, FP=87, FN=271
- `rule_intent_exact_match_rate_applicable` = 1.0 — applicable=89
- `rule_intent_exact_match_rate` = 0.0 — sum=0, applicable=89
- `intent_exact_match_rate_applicable` = 1.0 — applicable=89
- `intent_exact_match_rate` = 0.12359550561797752 — sum=11, applicable=89
- `judge_slot_applicable_count` = 89.0 — count=89, sum=89
- `judge_error_count` = 0.0 — count=89, sum=0
- `clarification_count` = 2.0 — count=94, sum=2
- `unexpected_question_count` = 2.0 — count=94, sum=2
- `avg_total_tokens` = 15393.712765957447 — sum=1.44701e+06, applicable=94
- `p95_elapsed_seconds_applicable` = 1.0 — count=94
- `p95_elapsed_seconds` = 43.198 — p95, count=94

逐样本证据见 `cases.jsonl`；版本与配置见 `manifest.json`；机读指标见 `metrics.json`。
