"""意图评测的槽位展开、匹配计数和配置驱动的指标汇总。"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Any

from evals.task.process.intent_evals.scripts.utils.evals_utils import (
    normalize_slot_text,
)
from langfuse import Evaluation

METRIC_TYPES = frozenset({"mean", "sum", "micro_f1", "p50", "p95"})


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
    dimension: str | None = None
    description: str | None = None
    unit: str | None = None
    higher_is_better: bool | None = None
    threshold: float | None = None


def _result_evaluations(result: Any) -> list[Any]:
    """兼容 SDK 结果对象和测试替身，读取单个样本的评分列表。

    Args:
        result: ``ExperimentItemResult`` 或同结构字典。

    Returns:
        评分对象列表；缺失时返回空列表。
    """
    evaluations = getattr(result, "evaluations", None)
    if evaluations is None and isinstance(result, dict):
        evaluations = result.get("evaluations")
    return list(evaluations or [])


def _evaluation_value(evaluation: Any) -> Any:
    """读取评分值。

    Args:
        evaluation: Langfuse ``Evaluation`` 或同结构字典。

    Returns:
        评分值；缺失时返回 ``None``。
    """
    if isinstance(evaluation, dict):
        return evaluation.get("value")
    return getattr(evaluation, "value", None)


def _evaluation_name(evaluation: Any) -> str | None:
    """读取评分名称。

    Args:
        evaluation: Langfuse ``Evaluation`` 或同结构字典。

    Returns:
        评分名称；缺失时返回 ``None``。
    """
    if isinstance(evaluation, dict):
        return evaluation.get("name")
    return getattr(evaluation, "name", None)


def _is_number(value: Any) -> bool:
    """判断值是否是可以参与指标计算的数值。"""
    return isinstance(value, int | float) and not isinstance(value, bool)


def _score_values(evaluations: list[Any], name: str | None) -> list[float]:
    """收集某个评分名的全部数值。

    Args:
        evaluations: 所有样本的评分对象。
        name: 评分名；为 ``None`` 时返回空列表。

    Returns:
        数值列表。
    """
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

    Args:
        item_results: 样本结果。
        source: 点分路径。

    Returns:
        数值列表。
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


def _mean_evaluations(
    spec: MetricSpec, values: list[float], denominator: float
) -> list[Evaluation]:
    """构造 mean 指标；分母为 0 时只报告不可适用。"""
    if denominator <= 0:
        return [
            Evaluation(
                name=f"{spec.name}_applicable",
                value=0.0,
                comment="无适用样本；不发布指标，避免把未评分当成 0 分",
            )
        ]
    total = sum(values)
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
    total = sum(values)
    return [
        Evaluation(
            name=spec.name,
            value=total,
            comment=f"count={len(values)}, sum={total:g}",
        )
    ]


def _micro_f1_evaluations(spec: MetricSpec, evaluations: list[Any]) -> list[Evaluation]:
    """构造 micro-F1 指标。

    分母使用所有适用样本的 TP/FP/FN 总和；没有适用样本时只报告
    ``<name>_applicable=0``，不发布 F1。
    """
    tp = sum(_score_values(evaluations, spec.tp))
    fp = sum(_score_values(evaluations, spec.fp))
    fn = sum(_score_values(evaluations, spec.fn))
    applicable = (
        sum(_score_values(evaluations, spec.applicable))
        if spec.applicable
        else (1.0 if tp + fp + fn else 0.0)
    )
    if applicable <= 0:
        return [
            Evaluation(
                name=f"{spec.name}_applicable",
                value=0.0,
                comment="无适用样本；不发布 F1，避免把未评分当成 0 分",
            )
        ]
    denominator = 2 * tp + fp + fn
    return [
        Evaluation(
            name=f"{spec.name}_applicable",
            value=1.0,
            comment=f"applicable={applicable:g}",
        ),
        Evaluation(
            name=spec.name,
            value=(2 * tp / denominator) if denominator else 0.0,
            comment=f"TP={tp:g}, FP={fp:g}, FN={fn:g}",
        ),
    ]


def _percentile_evaluations(
    spec: MetricSpec, values: list[float], percentile: int
) -> list[Evaluation]:
    """构造最近秩百分位指标；没有数值时只报告不可适用。"""
    if not values:
        return [
            Evaluation(
                name=f"{spec.name}_applicable",
                value=0.0,
                comment="无可用数值；不发布指标",
            )
        ]
    ordered = sorted(values)
    index = max(0, math.ceil(percentile / 100 * len(ordered)) - 1)
    return [
        Evaluation(
            name=f"{spec.name}_applicable",
            value=1.0,
            comment=f"count={len(ordered)}",
        ),
        Evaluation(
            name=spec.name,
            value=ordered[index],
            comment=f"p{percentile}, count={len(ordered)}",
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

    Args:
        item_results: Langfuse 传入的有效样本结果；task 抛异常的样本
            不会出现在这里。
        specs: 配置中的指标定义。
        expected_items: 计划运行的样本数，用于显式报告未计分样本。
        judge_configured: 本次实验是否配置了可用的 LLM Judge。
        **kwargs: Langfuse Run Evaluator 的额外参数。

    Returns:
        写入 Langfuse 的 Run 级评分列表。
    """
    evaluations = [
        evaluation
        for result in item_results
        for evaluation in _result_evaluations(result)
    ]
    scores: list[Evaluation] = [
        Evaluation(name="run_scored_items", value=float(len(item_results))),
        Evaluation(name="run_judge_configured", value=1.0 if judge_configured else 0.0),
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
                denominator = (
                    sum(_score_values(evaluations, spec.applicable))
                    if spec.applicable
                    else len(values)
                )
                scores.extend(_mean_evaluations(spec, values, denominator))
        elif spec.type == "sum":
            scores.extend(
                _sum_evaluations(spec, _score_values(evaluations, spec.score))
            )
        elif spec.type == "micro_f1":
            scores.extend(_micro_f1_evaluations(spec, evaluations))
        elif spec.type in {"p50", "p95"}:
            values = _source_values(item_results, spec.source)
            scores.extend(
                _percentile_evaluations(spec, values, 50 if spec.type == "p50" else 95)
            )
        else:
            raise ValueError(f"未知指标类型：{spec.type}")
    return scores


def extract_slots(labels: dict[str, Any]) -> list[dict[str, str]]:
    """把七类意图标签展开成可一对一匹配的槽位列表。

    Args:
        labels: DataAgent 发布 artifact 中的 ``labels`` 对象。

    Returns:
        ``{"category": 类别, "text": 文本}`` 列表；空值不生成槽位。
    """
    slots: list[dict[str, str]] = []

    def add(category: str, value: Any) -> None:
        if value is None:
            return
        text = str(value).strip()
        if text:
            slots.append({"category": category, "text": text})

    add("查询主题", labels.get("query_title"))
    for value in labels.get("query_objects") or []:
        add("查询对象", value)
    add("查询类型", labels.get("query_type"))
    for value in labels.get("business_metrics") or []:
        add("业务指标", value)
    for value in labels.get("analysis_dimensions") or []:
        add("分析维度", value)

    filters = labels.get("filters") or {}
    for value in filters.get("conditions") or []:
        add("筛选条件", value)
    time_condition = filters.get("time") or {}
    start = time_condition.get("start_date")
    end = time_condition.get("end_date")
    if start or end:
        add("时间范围", f"{start or '未指定'}至{end or '未指定'}")
    add("时间口径", time_condition.get("time_basis"))
    add("时间粒度", time_condition.get("granularity"))
    for value in filters.get("sort_by") or []:
        add("排序", value)
    if filters.get("limit") is not None:
        add("数量限制", f"最多{filters['limit']}条")

    presentation = labels.get("presentation") or {}
    for value in presentation.get("fields") or []:
        add("结果字段", value)
    for value in presentation.get("result_formats") or []:
        add("展示形式", value)
    return slots


def rule_slot_counts(
    gold_slots: list[dict[str, str]],
    predicted_slots: list[dict[str, str]],
) -> tuple[int, int, int]:
    """按类别做规范化文本的一对一匹配。

    Args:
        gold_slots: Gold 槽位列表。
        predicted_slots: 预测槽位列表。

    Returns:
        ``(tp, fp, fn)``。
    """
    gold_buckets: dict[str, Counter[str]] = {}
    predicted_buckets: dict[str, Counter[str]] = {}
    for slot in gold_slots:
        gold_buckets.setdefault(slot["category"], Counter())[
            normalize_slot_text(slot["text"])
        ] += 1
    for slot in predicted_slots:
        predicted_buckets.setdefault(slot["category"], Counter())[
            normalize_slot_text(slot["text"])
        ] += 1

    tp = fp = fn = 0
    for category in set(gold_buckets) | set(predicted_buckets):
        gold = gold_buckets.get(category, Counter())
        predicted = predicted_buckets.get(category, Counter())
        tp += sum((gold & predicted).values())
        fp += sum((predicted - gold).values())
        fn += sum((gold - predicted).values())
    return tp, fp, fn
