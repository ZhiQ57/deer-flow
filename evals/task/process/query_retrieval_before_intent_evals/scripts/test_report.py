"""意图前检索评测报告的离线回归测试。

报告只消费运行器序列化后的安全字段；测试重点验证九节结构、N/A 口径、
漏检/过度检索的低值优先结论，以及不泄露查询、Gold 和原始轨迹。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from evals.task.process.query_retrieval_before_intent_evals.scripts.metrics import (  # noqa: E402
    MetricSpec,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.report import (  # noqa: E402
    render_report,
)


def evaluation(name: str, value: float, comment: str | None = None) -> dict:
    """构造一个序列化后的评分。"""
    return {"name": name, "value": value, "comment": comment}


def item(
    item_id: str,
    *,
    mode: str,
    tool_calls: int,
    retrieval_calls: int,
    recall: float,
    source_rate: float,
    quality: float,
    final_status: str = "ready_for_intent",
) -> dict:
    """构造一条逐样本结果。"""
    return {
        "dataset_item_id": item_id,
        "trace_id": None,
        "status": "ok",
        "outcome": "published" if retrieval_calls else "no_publish",
        "final_status": final_status,
        "tool_call_count": tool_calls,
        "retrieval_tool_call_count": retrieval_calls,
        "tool_sequence": ["fast_search"] * retrieval_calls + ["publish_intent_labels"],
        "usage": {"input_tokens": 80, "output_tokens": 20, "total_tokens": 100},
        "elapsed_seconds": 10.0,
        "evaluations": [
            evaluation("execution_ok", 1.0),
            evaluation("retrieval_decision_applicable", 1.0),
            evaluation(
                "retrieval_decision_correct",
                1.0 if (mode == "must") == (retrieval_calls > 0) else 0.0,
            ),
            evaluation("final_status_applicable", 1.0),
            evaluation("final_status_correct", 1.0),
            evaluation("final_status_exact_match", 1.0),
            evaluation("tool_budget_applicable", 1.0),
            evaluation("tool_budget_ok", 1.0),
            evaluation("tool_call_count", float(tool_calls)),
            evaluation("retrieval_tool_call_count", float(retrieval_calls)),
            evaluation("knowledge_applicable", 1.0),
            evaluation("knowledge_recall", recall),
            evaluation("knowledge_source_rate", source_rate),
            evaluation("knowledge_f1", recall),
            evaluation("knowledge_handoff_quality", quality),
            evaluation("knowledge_match_count", 1.0),
            evaluation("judge_error", 0.0),
        ],
    }


def build_item(
    item_id: str,
    *,
    mode: str,
    tool_calls: int,
    retrieval_calls: int,
    recall: float,
    source_rate: float,
    quality: float,
) -> dict:
    """构造带 must/must_not 门控评分的逐样本结果。"""
    record = item(
        item_id,
        mode=mode,
        tool_calls=tool_calls,
        retrieval_calls=retrieval_calls,
        recall=recall,
        source_rate=source_rate,
        quality=quality,
    )
    if mode == "must":
        record["evaluations"].extend(
            [
                evaluation("retrieval_must_applicable", 1.0),
                evaluation("retrieval_miss", 1.0 if retrieval_calls == 0 else 0.0),
                evaluation("early_handoff_applicable", 1.0),
                evaluation("early_handoff", 1.0 if retrieval_calls == 0 else 0.0),
            ]
        )
    else:
        record["evaluations"].extend(
            [
                evaluation("retrieval_must_not_applicable", 1.0),
                evaluation("retrieval_over", 1.0 if retrieval_calls > 0 else 0.0),
            ]
        )
    return record


def build_metrics() -> tuple[MetricSpec, ...]:
    """构造与 eval_config.yml 同口径的指标子集。"""
    return (
        MetricSpec(
            name="execution_ok_rate",
            type="mean",
            score="execution_ok",
            dimension="FC/result_correctness",
            higher_is_better=True,
        ),
        MetricSpec(
            name="retrieval_decision_accuracy",
            type="mean",
            score="retrieval_decision_correct",
            applicable="retrieval_decision_applicable",
            dimension="FC/result_correctness",
            higher_is_better=True,
        ),
        MetricSpec(
            name="retrieval_miss_rate",
            type="mean",
            score="retrieval_miss",
            applicable="retrieval_must_applicable",
            dimension="PQ/retrieval_process",
            higher_is_better=False,
        ),
        MetricSpec(
            name="retrieval_over_rate",
            type="mean",
            score="retrieval_over",
            applicable="retrieval_must_not_applicable",
            dimension="PQ/retrieval_process",
            higher_is_better=False,
        ),
        MetricSpec(
            name="early_handoff_rate",
            type="mean",
            score="early_handoff",
            applicable="early_handoff_applicable",
            dimension="PQ/retrieval_process",
            higher_is_better=False,
        ),
        MetricSpec(
            name="final_status_accuracy",
            type="mean",
            score="final_status_correct",
            applicable="final_status_applicable",
            dimension="FC/instruction_following",
            higher_is_better=True,
        ),
        MetricSpec(
            name="tool_budget_compliance_rate",
            type="mean",
            score="tool_budget_ok",
            applicable="tool_budget_applicable",
            dimension="EC/efficiency_cost",
            higher_is_better=True,
        ),
        MetricSpec(
            name="knowledge_recall",
            type="mean",
            score="knowledge_recall",
            applicable="knowledge_applicable",
            dimension="FC/knowledge_adoption",
            higher_is_better=True,
        ),
        MetricSpec(
            name="knowledge_precision",
            type="mean",
            score="knowledge_precision",
            applicable="knowledge_precision_applicable",
            dimension="FC/knowledge_adoption",
            higher_is_better=True,
        ),
        MetricSpec(
            name="knowledge_f1",
            type="mean",
            score="knowledge_f1",
            applicable="knowledge_applicable",
            dimension="FC/knowledge_adoption",
            higher_is_better=True,
        ),
        MetricSpec(
            name="knowledge_source_rate",
            type="mean",
            score="knowledge_source_rate",
            applicable="knowledge_applicable",
            dimension="PQ/source_verification",
            higher_is_better=True,
        ),
        MetricSpec(
            name="handoff_quality",
            type="mean",
            score="knowledge_handoff_quality",
            applicable="knowledge_applicable",
            dimension="EA/handoff_clarity",
            unit="score",
            higher_is_better=True,
        ),
        MetricSpec(
            name="judge_error_count",
            type="sum",
            score="judge_error",
            dimension="PQ/process_quality",
            higher_is_better=False,
        ),
        MetricSpec(
            name="avg_tool_calls",
            type="mean",
            source="output.tool_call_count",
            dimension="EC/efficiency_cost",
            unit="calls",
            higher_is_better=False,
        ),
        MetricSpec(
            name="avg_total_tokens",
            type="mean",
            source="usage.total_tokens",
            dimension="EC/efficiency_cost",
            unit="tokens",
            higher_is_better=False,
        ),
        MetricSpec(
            name="p95_elapsed_seconds",
            type="p95",
            source="output.elapsed_seconds",
            dimension="EC/efficiency_cost",
            unit="seconds",
            higher_is_better=False,
        ),
    )


def build_run_evaluations() -> list[dict]:
    """构造运行级指标，数值与逐样本结果一致。"""
    return [
        evaluation("run_scored_items", 2),
        evaluation("run_expected_items", 2),
        evaluation("run_missing_items", 0),
        evaluation("execution_ok_rate", 1.0, "sum=2, applicable=2"),
        evaluation("retrieval_decision_accuracy", 0.0, "sum=0, applicable=2"),
        evaluation("retrieval_miss_rate", 1.0, "sum=1, applicable=1"),
        evaluation("retrieval_over_rate", 1.0, "sum=1, applicable=1"),
        evaluation("early_handoff_rate", 1.0, "sum=1, applicable=1"),
        evaluation("final_status_accuracy", 1.0, "sum=2, applicable=2"),
        evaluation("tool_budget_compliance_rate", 1.0, "sum=2, applicable=2"),
        evaluation("knowledge_recall", 0.25, "sum=0.5, applicable=2"),
        evaluation("knowledge_f1", 0.25, "sum=0.5, applicable=2"),
        evaluation("knowledge_source_rate", 0.25, "sum=0.5, applicable=2"),
        evaluation("handoff_quality", 2.0, "sum=4, applicable=2"),
        evaluation("judge_error_count", 0.0, "count=2, sum=0"),
        evaluation("avg_tool_calls", 1.5, "sum=3, applicable=2"),
        evaluation("avg_total_tokens", 100.0, "sum=200, applicable=2"),
        evaluation("p95_elapsed_seconds", 10.0, "p95, count=2"),
    ]


class ReportTests(unittest.TestCase):
    """验证报告结构和关键口径。"""

    def setUp(self) -> None:
        self.manifest = {
            "experiment": "data-agent-retrieval-pre-intent-eval-task",
            "run_label": "test",
            "created_at": "2026-11-26T00:00:00+00:00",
            "dataset": {
                "name": "retrieval_pre_intent_master",
                "langfuse_name": ("retrieval_pre_intent_evals/retrieval_pre_intent_master_v01"),
                "version": "2026-11-26T07:48:44+00:00",
                "source_file": "retrieval_pre_intent_master_v01.jsonl",
                "source_sha256": "abc",
                "sample_count": 2,
            },
            "harness": {
                "name": "deerflow",
                "url": "http://127.0.0.1:2026",
                "assistant_id": "data-agent-06zlqvi4",
                "model_name": "Hy4-WorkBuddy-Free",
                "thinking_enabled": True,
            },
            "settings": {"concurrency": 1, "timeout_seconds": 600},
            "judge": {
                "name": "llm-judge",
                "model": "workbuddy-ai/hy4flash-free",
                "thinking_enabled": True,
                "prompt_sha256": "def",
            },
            "evaluators": ["execution_status", "retrieval_decision"],
            "metrics": [spec.name for spec in build_metrics()],
            "trace_coverage": "full_messages",
            "experiment_url": "http://langfuse.test/experiment",
        }
        self.counts = {
            "sample_count": 2,
            "scored_count": 2,
            "failed_count": 0,
            "missing_count": 0,
        }
        self.items = [
            build_item(
                "item-1",
                mode="must",
                tool_calls=1,
                retrieval_calls=0,
                recall=0.0,
                source_rate=0.0,
                quality=1.0,
            ),
            build_item(
                "item-2",
                mode="must_not",
                tool_calls=2,
                retrieval_calls=1,
                recall=0.5,
                source_rate=0.5,
                quality=3.0,
            ),
        ]
        self.metadata_by_id = {
            "item-1": {
                "task": "K01",
                "difficulty": "L2",
                "eval_dimensions": [
                    "FC/knowledge_adoption",
                    "PQ/retrieval_process",
                    "RS/compliance",
                    "EA/handoff_clarity",
                ],
                "gold_sentinel": "GOLD_SENTINEL_SHOULD_NOT_APPEAR",
            },
            "item-2": {
                "task": "K07",
                "difficulty": "L3",
                "eval_dimensions": [
                    "FC/result_correctness",
                    "PQ/retrieval_process",
                    "RS/compliance",
                ],
                "gold_sentinel": "GOLD_SENTINEL_SHOULD_NOT_APPEAR",
            },
        }
        self.expected_modes = {"item-1": "must", "item-2": "must_not"}
        self.report = render_report(
            manifest=self.manifest,
            counts=self.counts,
            run_evaluations=build_run_evaluations(),
            metrics=build_metrics(),
            items=self.items,
            metadata_by_id=self.metadata_by_id,
            expected_modes_by_id=self.expected_modes,
        )

    def test_nine_sections_in_order(self) -> None:
        positions = [self.report.index(f"## {index}. ") for index in range(1, 10)]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("## 1. 实验概览", self.report)
        self.assertIn("## 9. 证据文件", self.report)

    def test_core_conclusions(self) -> None:
        self.assertIn("检索决策准确率 0.00%（0/2）", self.report)
        self.assertIn("提前交接率 100.00%（1/1）", self.report)
        self.assertIn("must_not 过度检索 1/1", self.report)
        self.assertIn("知识 Recall | 25.00%（n=2）", self.report)
        self.assertIn("交接质量 2.00 / 5", self.report)

    def test_lower_is_better_rates_are_graded_as_failures(self) -> None:
        miss_row = next(line for line in self.report.splitlines() if line.startswith("| `retrieval_miss_rate`"))
        over_row = next(line for line in self.report.splitlines() if line.startswith("| `retrieval_over_rate`"))
        self.assertIn("不通过", miss_row)
        self.assertIn("不通过", over_row)
        early_row = next(line for line in self.report.splitlines() if line.startswith("| `early_handoff_rate`"))
        self.assertIn("不通过", early_row)

    def test_na_is_not_rendered_as_zero(self) -> None:
        precision_row = next(line for line in self.report.splitlines() if line.startswith("| `knowledge_precision`"))
        self.assertIn("不适用", precision_row)
        self.assertNotIn("0.00%", precision_row)

    def test_attention_samples_are_listed(self) -> None:
        self.assertIn("`item-1`", self.report)
        self.assertIn("`item-2`", self.report)
        self.assertIn("漏检索", self.report)
        self.assertIn("必要业务证据取得前已发布标签", self.report)
        self.assertIn("过度检索", self.report)

    def test_no_gold_or_query_leakage(self) -> None:
        self.assertNotIn("GOLD_SENTINEL_SHOULD_NOT_APPEAR", self.report)
        self.assertNotIn("查询治疗周期数", self.report)
        self.assertNotIn("tool_sequence", self.report)

    def test_classification_section_is_explicit(self) -> None:
        self.assertIn("本次实验未配置分类指标", self.report)


if __name__ == "__main__":
    unittest.main()
