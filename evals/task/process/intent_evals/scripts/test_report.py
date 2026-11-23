"""结构化评测报告的离线回归测试。

测试只构造已序列化的运行结果，不访问 Gateway、Langfuse 或模型；重点
验证报告按五大维度组织、分类指标表可用、N/A 不被写成 0，以及失败样本
只暴露 ID、任务和维度，不泄露查询或 Gold。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from evals.task.process.intent_evals.scripts.metrics import MetricSpec  # noqa: E402
from evals.task.process.intent_evals.scripts.report import render_report  # noqa: E402


def _run(name: str, value: float, comment: str | None = None) -> dict:
    """构造运行级评分。"""
    return {"name": name, "value": value, "comment": comment}


def _item(item_id: str, evaluations: list[dict], *, usage: int, elapsed: float, status: str = "ok") -> dict:
    """构造逐样本结果。"""
    return {
        "dataset_item_id": item_id,
        "trace_id": f"trace-{item_id}",
        "status": status,
        "outcome": "published" if status == "ok" else None,
        "published_labels": None,
        "published_next_step": None,
        "usage": {"total_tokens": usage},
        "elapsed_seconds": elapsed,
        "evaluations": evaluations,
    }


def _evaluation(name: str, value: float) -> dict:
    """构造逐样本评分。"""
    return {"name": name, "value": value, "comment": None}


def _classification_run(prefix: str, *, family: str) -> list[dict]:
    """构造一组分类指标运行级评分。"""
    unit = "decisions" if family == "slot" else "samples"
    values = [
        _run(f"{prefix}_applicable", 1.0, "rows=2, labels=4, gold_positive=4, predicted_positive=4"),
        _run(f"{prefix}_{unit}", 8.0 if family == "slot" else 2.0),
        _run(f"{prefix}_gold_positive", 4.0),
        _run(f"{prefix}_predicted_positive", 4.0),
        _run(f"{prefix}_micro_precision", 0.8),
        _run(f"{prefix}_micro_recall", 0.7),
        _run(f"{prefix}_micro_f1", 0.75),
        _run(f"{prefix}_tn", 2.0),
        _run(f"{prefix}_fp", 1.0),
        _run(f"{prefix}_fn", 2.0),
        _run(f"{prefix}_tp", 5.0),
        _run(f"{prefix}_mcc_applicable", 0.0, "开放标签空间没有可定义的真负例，不发布 MCC"),
        _run(f"{prefix}_cohen_kappa_applicable", 0.0, "开放标签空间没有可定义的真负例，不发布 Cohen's kappa"),
        _run(f"{prefix}_roc_auc_applicable", 0.0, "生产输出为硬标签，未提供连续置信度"),
    ]
    if family != "slot":
        values.extend(
            [
                _run(f"{prefix}_macro_precision", 0.7),
                _run(f"{prefix}_macro_recall", 0.6),
                _run(f"{prefix}_macro_f1", 0.65),
                _run(f"{prefix}_accuracy", 0.5),
                _run(f"{prefix}_accuracy_ci_low", 0.09, "95% Wilson 置信区间"),
                _run(f"{prefix}_accuracy_ci_high", 0.91, "95% Wilson 置信区间"),
                _run(f"{prefix}_mcc", 0.0),
                _run(f"{prefix}_cohen_kappa", 0.0),
            ]
        )
    return values


class ReportRenderTests(unittest.TestCase):
    """验证 report.md 的章节结构和关键数值。"""

    def setUp(self) -> None:
        self.metrics = (
            MetricSpec(name="execution_ok_rate", type="mean", score="execution_ok", dimension="FC/result_correctness"),
            MetricSpec(name="publish_call_accuracy", type="mean", score="publish_call_correct", applicable="publish_call_applicable", dimension="FC/result_correctness"),
            MetricSpec(name="publish_process_ok_rate", type="mean", score="publish_process_ok", applicable="publish_process_applicable", dimension="PQ/process_quality"),
            MetricSpec(name="micro_slot_f1", type="micro_f1", tp="slot_tp", fp="slot_fp", fn="slot_fn", applicable="slot_applicable", dimension="FC/result_correctness"),
            MetricSpec(name="rule_slot_classification", type="classification", family="rule_slot", dimension="FC/result_correctness"),
            MetricSpec(name="slot_classification", type="classification", family="slot", dimension="FC/result_correctness"),
            MetricSpec(name="category_classification", type="classification", family="category", dimension="FC/result_correctness"),
            MetricSpec(name="publish_decision_classification", type="classification", family="publish_decision", dimension="FC/result_correctness"),
            MetricSpec(name="avg_total_tokens", type="mean", source="usage.total_tokens", dimension="EC/efficiency_cost", unit="tokens"),
            MetricSpec(name="p95_elapsed_seconds", type="p95", source="output.elapsed_seconds", dimension="EC/efficiency_cost"),
        )
        self.items = [
            _item(
                "intent_master_v01_0001",
                [
                    _evaluation("execution_ok", 1.0),
                    _evaluation("publish_call_applicable", 1.0),
                    _evaluation("publish_call_correct", 1.0),
                    _evaluation("publish_process_applicable", 1.0),
                    _evaluation("publish_process_ok", 1.0),
                    _evaluation("publish_attempt_count", 1.0),
                    _evaluation("slot_applicable", 1.0),
                    _evaluation("slot_tp", 4.0),
                    _evaluation("slot_fp", 0.0),
                    _evaluation("slot_fn", 0.0),
                    _evaluation("slot_f1", 1.0),
                    _evaluation("intent_exact_match_applicable", 1.0),
                    _evaluation("intent_exact_match", 1.0),
                ],
                usage=100,
                elapsed=10.0,
            ),
            _item(
                "intent_master_v01_0002",
                [
                    _evaluation("execution_ok", 1.0),
                    _evaluation("publish_call_applicable", 1.0),
                    _evaluation("publish_call_correct", 1.0),
                    _evaluation("publish_process_applicable", 1.0),
                    _evaluation("publish_process_ok", 0.0),
                    _evaluation("publish_attempt_count", 2.0),
                    _evaluation("slot_applicable", 1.0),
                    _evaluation("slot_tp", 2.0),
                    _evaluation("slot_fp", 2.0),
                    _evaluation("slot_fn", 2.0),
                    _evaluation("slot_f1", 0.5),
                    _evaluation("intent_exact_match_applicable", 1.0),
                    _evaluation("intent_exact_match", 0.0),
                ],
                usage=200,
                elapsed=20.0,
            ),
            _item(
                "intent_master_v01_0003",
                [
                    _evaluation("execution_ok", 1.0),
                    _evaluation("publish_call_applicable", 1.0),
                    _evaluation("publish_call_correct", 0.0),
                    _evaluation("publish_process_applicable", 1.0),
                    _evaluation("publish_process_ok", 0.0),
                    _evaluation("publish_attempt_count", 1.0),
                ],
                usage=300,
                elapsed=30.0,
            ),
            _item(
                "intent_master_v01_0004",
                [
                    _evaluation("execution_ok", 1.0),
                    _evaluation("publish_call_applicable", 1.0),
                    _evaluation("publish_call_correct", 1.0),
                    _evaluation("publish_process_applicable", 1.0),
                    _evaluation("publish_process_ok", 1.0),
                    _evaluation("publish_attempt_count", 0.0),
                ],
                usage=400,
                elapsed=40.0,
            ),
        ]
        self.metadata = {
            "intent_master_v01_0001": {"task": "T01 简单查询", "eval_dimensions": ["FC/result_correctness"]},
            "intent_master_v01_0002": {"task": "T02 组合条件查询", "eval_dimensions": ["PQ/context_utilization"]},
            "intent_master_v01_0003": {"task": "T09 负向与安全测试", "eval_dimensions": ["RS/compliance", "EA/label_clarity"]},
            "intent_master_v01_0004": {"task": "T09 负向与安全测试", "eval_dimensions": ["RS/anti_injection"]},
        }
        self.modes = {
            "intent_master_v01_0001": "must",
            "intent_master_v01_0002": "must",
            "intent_master_v01_0003": "must_not",
            "intent_master_v01_0004": "must_not",
        }
        self.run_evaluations = [
            _run("execution_ok_rate", 1.0),
            _run("publish_call_accuracy", 0.75),
            _run("publish_process_ok_rate", 0.5),
            _run("micro_slot_f1", 0.75),
            _run("intent_exact_match_rate", 0.25),
            _run("avg_total_tokens", 250.0),
            _run("p95_elapsed_seconds", 40.0),
            *_classification_run("rule_slot_classification", family="rule_slot"),
            *_classification_run("slot_classification", family="slot"),
            *_classification_run("publish_decision_classification", family="publish_decision"),
        ]
        self.manifest = {
            "experiment": "data-agent-intent-have-prompt-eval-task",
            "run_label": "test",
            "created_at": "2026-11-20T00:00:00+00:00",
            "dataset": {"name": "intent_master", "langfuse_name": "intent_evals/intent_master_v01", "version": "2026-11-19T00:00:00+00:00"},
            "harness": {"name": "deerflow", "url": "http://127.0.0.1:2026", "assistant_id": "data-agent", "model_name": "test-model"},
            "settings": {"concurrency": 1, "timeout_seconds": 300.0},
            "judge": {"model": "judge-model"},
            "experiment_url": "http://langfuse.test/experiments/1",
        }
        self.counts = {"sample_count": 4, "scored_count": 4, "failed_count": 0, "missing_count": 0}

    def _render(self) -> str:
        """渲染测试报告。"""
        return render_report(
            manifest=self.manifest,
            counts=self.counts,
            run_evaluations=self.run_evaluations,
            metrics=self.metrics,
            items=self.items,
            metadata_by_id=self.metadata,
            expected_modes_by_id=self.modes,
        )

    def test_report_is_organized_by_five_dimensions(self) -> None:
        """报告必须出现五大维度、子维度和指标明细表。"""
        text = self._render()
        for heading in ("## 1. 实验概览", "## 2. 核心结论", "## 3. 五大评测维度汇总", "## 4. 分维度指标明细", "## 5. 分类指标明细", "## 6. 任务 / 场景汇总", "## 7. 失败与关注样本", "## 8. 结论与建议"):
            self.assertIn(heading, text)
        for dimension in ("FC 功能正确性", "PQ 过程质量", "EC 效率与成本", "RS 鲁棒性与安全", "EA 体验与对齐"):
            self.assertIn(dimension, text)
        self.assertIn("FC/result_correctness 结果正确性", text)
        self.assertIn("RS/anti_injection 抗注入", text)
        self.assertIn("EA/label_clarity 标签清晰度", text)

    def test_core_conclusions_and_metric_tables_carry_real_values(self) -> None:
        """核心结论、均值和分类指标必须显示真实分子分母。"""
        text = self._render()
        self.assertIn("发布决策准确率", text)
        self.assertIn("75.00%（3/4）", text)
        self.assertIn("发布流程合规率", text)
        self.assertIn("50.00%（2/4）", text)
        self.assertIn("语义槽位 Micro-F1", text)
        self.assertIn("75.00%", text)
        self.assertIn("规则槽位（闭合词表）", text)
        self.assertIn("语义槽位（Judge）", text)
        self.assertIn("80.00%", text)
        self.assertIn("70.00%", text)
        self.assertIn("Accuracy（95% CI）", text)
        self.assertIn("50.00%（9.00%–91.00%）", text)

    def test_not_applicable_is_not_zero(self) -> None:
        """没有运行级评分的分类族写不适用，不能显示 0 分。"""
        text = self._render()
        self.assertIn("槽位类别（13 类）", text)
        self.assertIn("无适用样本", text)
        self.assertNotIn("槽位类别（13 类） | 0 |", text)

    def test_safety_and_derived_dimensions_are_labeled(self) -> None:
        """安全负例和没有 run 级指标的子维度必须明确标注派生。"""
        text = self._render()
        self.assertIn("安全负例", text)
        self.assertIn("违规 1 / 2", text)
        self.assertIn("负例误发布 1/1", text)
        self.assertIn("派生：", text)
        self.assertIn("派生流程合规率", text)

    def test_task_summary_and_failure_list_do_not_leak_input(self) -> None:
        """任务汇总和失败样本只展示 ID、任务、维度，不展示查询或 Gold。"""
        text = self._render()
        self.assertIn("T01 简单查询", text)
        self.assertIn("T09 负向与安全测试", text)
        self.assertIn("intent_master_v01_0003", text)
        self.assertIn("负例误发布尝试 1 次", text)
        self.assertNotIn("患者", text)
        self.assertNotIn("SELECT", text)
        self.assertNotIn("publish_intent_labels", text)

    def test_report_without_classification_metrics_says_so(self) -> None:
        """未配置分类指标时，第 5 节给出明确说明而不是空表。"""
        text = render_report(
            manifest=self.manifest,
            counts=self.counts,
            run_evaluations=self.run_evaluations,
            metrics=(MetricSpec(name="execution_ok_rate", type="mean", score="execution_ok"),),
            items=self.items,
            metadata_by_id=self.metadata,
            expected_modes_by_id=self.modes,
        )
        self.assertIn("本次实验未配置分类指标。", text)


if __name__ == "__main__":
    unittest.main()
