"""意图前检索评测的配置驱动指标汇总。

评估器把逐样本证据写成 ``Evaluation``；本模块只负责按 ``MetricSpec``
汇总 mean / sum / P50 / P95，或从 task 输出的点分路径读取数值。业务
判断留在 evaluator 和 Judge 中，这里不重新解释 Gold。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from langfuse import Evaluation

METRIC_TYPES = frozenset({"mean", "sum", "p50", "p95"})


@dataclass(frozen=True)
class MetricSpec:
    """配置中的一条整次实验指标。

    指标只引用评估器产出的评分名，或 task 输出中的数值路径，不包含
    任何 Gold 或评分规则。
    """

    name: str
    type: str
    score: str | None = None
    applicable: str | None = None
    tp: str | None = None
    fp: str | None = None
    fn: str | None = None
    source: str | None = None
    family: str | None = None
    dimension: str | None = None
    description: str | None = None
    unit: str | None = None
    higher_is_better: bool | None = None
    threshold: float | None = None


def load_eval_rules(metadata: Any) -> dict[str, Any] | None:
    """读取 DatasetItem 的评分规则。

    Gold 行为放在 ``expected_output.trajectory``，检索决策、必要知识和
    允许终态等评分口径放在 ``metadata.eval_rules``；两者职责分开，避免
    把评分规则误当成 Gold 轨迹的一部分。

    Args:
        metadata: DatasetItem 的 ``metadata``。

    Returns:
        ``eval_rules`` 字典；不存在时返回 ``None``。
    """
    if not isinstance(metadata, dict):
        return None
    rules = metadata.get("eval_rules")
    return rules if isinstance(rules, dict) else None


def load_trajectory(expected_output: Any) -> dict[str, Any] | None:
    """读取 Gold 轨迹的终态与交接摘要。

    Args:
        expected_output: DatasetItem 的 ``expected_output``。

    Returns:
        ``trajectory`` 字典；不存在时返回 ``None``。
    """
    if not isinstance(expected_output, dict):
        return None
    trajectory = expected_output.get("trajectory")
    return trajectory if isinstance(trajectory, dict) else None


def decision_metric_values(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """计算单个样本或一组的 Precision、Recall、F1。

    分母为 0 时返回 0，不把未定义比例伪装成满分。
    """
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def _result_evaluations(result: Any) -> list[Any]:
    """兼容 SDK 结果对象和测试替身，读取单个样本的评分列表。"""
    evaluations = getattr(result, "evaluations", None)
    if evaluations is None and isinstance(result, dict):
        evaluations = result.get("evaluations")
    return list(evaluations or [])


def _evaluation_value(evaluation: Any) -> Any:
    """读取评分值。"""
    if isinstance(evaluation, dict):
        return evaluation.get("value")
    return getattr(evaluation, "value", None)


def _evaluation_name(evaluation: Any) -> str | None:
    """读取评分名称。"""
    if isinstance(evaluation, dict):
        return evaluation.get("name")
    return getattr(evaluation, "name", None)


def _is_number(value: Any) -> bool:
    """判断值是否是可以参与指标计算的数值。"""
    return isinstance(value, int | float) and not isinstance(value, bool)


def _score_values(evaluations: list[Any], name: str | None) -> list[float]:
    """收集某个评分名的全部数值。"""
    if name is None:
        return []
    values: list[float] = []
    for evaluation in evaluations:
        if _evaluation_name(evaluation) != name:
            continue
        value = _evaluation_value(evaluation)
        if _is_number(value):
            values.append(float(value))
    return values


def _source_values(item_results: list[Any], source: str | None) -> list[float]:
    """从 task 输出的点分路径中收集数值。

    ``source`` 相对 ``ExperimentItemResult.output``。配置里可以写
    ``usage.total_tokens``，也可以为了强调来源写 ``output.elapsed_seconds``；
    前缀 ``output.`` 会被去掉。
    """
    if source is None:
        return []
    parts = source.split(".")
    if parts[0] == "output":
        parts = parts[1:]
    values: list[float] = []
    for result in item_results:
        current: Any = getattr(result, "output", None)
        if current is None and isinstance(result, dict):
            current = result.get("output")
        for part in parts:
            if not isinstance(current, dict):
                current = None
                break
            current = current.get(part)
        if _is_number(current):
            values.append(float(current))
    return values


def _mean_evaluations(spec: MetricSpec, values: list[float], denominator: float) -> list[Evaluation]:
    """构造 mean 指标；分母为 0 时只报告不可适用。"""
    if denominator <= 0:
        return [
            Evaluation(
                name=f"{spec.name}_applicable",
                value=0.0,
                comment="无适用样本；不发布指标，避免把未评分当成 0 分",
            )
        ]
    total = float(np.sum(values))
    scores: list[Evaluation] = []
    if spec.applicable:
        scores.append(
            Evaluation(
                name=f"{spec.name}_applicable",
                value=1.0,
                comment=f"applicable={denominator:g}",
            )
        )
    scores.append(
        Evaluation(
            name=spec.name,
            value=total / denominator,
            comment=f"sum={total:g}, applicable={denominator:g}",
        )
    )
    return scores


def _sum_evaluations(spec: MetricSpec, values: list[float]) -> list[Evaluation]:
    """构造 sum 指标；没有样本时总和为 0。"""
    total = float(np.sum(values))
    return [
        Evaluation(
            name=spec.name,
            value=total,
            comment=f"count={len(values)}, sum={total:g}",
        )
    ]


def _percentile_evaluations(spec: MetricSpec, values: list[float], percentile: int) -> list[Evaluation]:
    """构造最近秩百分位指标；没有数值时只报告不可适用。"""
    if not values:
        return [
            Evaluation(
                name=f"{spec.name}_applicable",
                value=0.0,
                comment="无可用数值；不发布指标",
            )
        ]
    value = float(np.percentile(values, percentile, method="inverted_cdf"))
    return [
        Evaluation(
            name=f"{spec.name}_applicable",
            value=1.0,
            comment=f"count={len(values)}",
        ),
        Evaluation(
            name=spec.name,
            value=value,
            comment=f"p{percentile}, count={len(values)}",
        ),
    ]


def evaluate_metrics(
    *,
    item_results: list[Any],
    specs: list[MetricSpec] | tuple[MetricSpec, ...],
    expected_items: int | None = None,
    judge_configured: bool = False,
    **kwargs: Any,
) -> list[Evaluation]:
    """按配置汇总整次实验的指标。

    始终写入样本覆盖情况；每个配置指标由 ``MetricSpec.type`` 决定算法。
    没有适用样本的指标只写 ``<name>_applicable=0``，不把未评分当成 0 分。
    """
    evaluations = [evaluation for result in item_results for evaluation in _result_evaluations(result)]
    scores: list[Evaluation] = [
        Evaluation(name="run_scored_items", value=float(len(item_results))),
        Evaluation(
            name="run_judge_configured",
            value=1.0 if judge_configured else 0.0,
        ),
    ]
    if expected_items is not None:
        scores.extend(
            [
                Evaluation(name="run_expected_items", value=float(expected_items)),
                Evaluation(
                    name="run_missing_items",
                    value=float(max(0, expected_items - len(item_results))),
                    comment="task 异常或未返回结果的样本数；为 0 才表示全部进入评分",
                ),
            ]
        )

    for spec in specs:
        if spec.type == "mean":
            if spec.source:
                values = _source_values(item_results, spec.source)
                scores.extend(_mean_evaluations(spec, values, len(values)))
            else:
                values = _score_values(evaluations, spec.score)
                denominator = sum(_score_values(evaluations, spec.applicable)) if spec.applicable else len(values)
                scores.extend(_mean_evaluations(spec, values, denominator))
        elif spec.type == "sum":
            scores.extend(_sum_evaluations(spec, _score_values(evaluations, spec.score)))
        elif spec.type in {"p50", "p95"}:
            values = _source_values(item_results, spec.source)
            scores.extend(_percentile_evaluations(spec, values, 50 if spec.type == "p50" else 95))
        else:
            raise ValueError(f"未知指标类型：{spec.type}")
    return scores
