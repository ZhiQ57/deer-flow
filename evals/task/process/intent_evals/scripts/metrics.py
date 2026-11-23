"""意图评测的槽位展开、逐样本标签矩阵和配置驱动的指标汇总。

槽位匹配先转成逐样本标签矩阵，再交给 scikit-learn 计算 Precision、Recall、
F1、MCC、Cohen's kappa 和混淆矩阵；本模块不自行实现这些统计公式。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from evals.task.process.intent_evals.scripts.utils.evals_utils import (
    normalize_slot_text,
)
from langfuse import Evaluation
from scipy.stats import binomtest
from sklearn.metrics import (
    accuracy_score,
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)

PUBLISH_TOOL_NAME = "publish_intent_labels"
METRIC_TYPES = frozenset({"mean", "sum", "micro_f1", "p50", "p95", "classification"})
CLASSIFICATION_FAMILIES = frozenset({"rule_slot", "slot", "category", "publish_decision"})
SLOT_CATEGORIES = (
    "查询主题",
    "查询对象",
    "查询类型",
    "业务指标",
    "分析维度",
    "筛选条件",
    "时间范围",
    "时间口径",
    "时间粒度",
    "排序",
    "数量限制",
    "结果字段",
    "展示形式",
)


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


@dataclass(frozen=True)
class SlotSample:
    """一个样本的 Gold 槽位、预测槽位和 Judge 匹配结果。"""

    sample_id: str
    gold: tuple[dict[str, str], ...]
    predicted: tuple[dict[str, str], ...]
    matches: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True)
class LabelMatrix:
    """逐样本多标签矩阵；行是样本，列是标签词表。"""

    y_true: np.ndarray
    y_pred: np.ndarray
    labels: tuple[Any, ...]
    sample_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ClassificationData:
    """一组已经对齐、可直接交给 scikit-learn 的标签数组。"""

    y_true: np.ndarray
    y_pred: np.ndarray
    average: str
    unit: str
    accuracy: bool
    macro: bool
    mcc: bool
    roc_auc_scores: np.ndarray | None = None


def load_gold_output(expected_output: Any, target: str = PUBLISH_TOOL_NAME) -> dict[str, Any] | None:
    """读取标准动作中的 ``publish_intent_labels`` 期望。

    Args:
        expected_output: DatasetItem 的 ``expected_output``。
        target: 工具名，默认 ``publish_intent_labels``。

    Returns:
        匹配的期望字典；不存在时返回 ``None``。
    """
    if not isinstance(expected_output, dict):
        return None
    for expectation in expected_output.get("value") or []:
        if isinstance(expectation, dict) and expectation.get("target") == target:
            return expectation
    return None


def slot_inputs(
    output: Any,
    expected_output: Any,
) -> tuple[list[dict[str, str]] | None, list[dict[str, str]] | None, str | None]:
    """准备 Gold 和预测槽位。

    Args:
        output: Gateway task 输出。
        expected_output: DatasetItem 的 ``expected_output``。

    Returns:
        ``(gold_slots, predicted_slots, reason)``。当返回原因时，前两项为
        ``None``；``reason`` 为 ``no_expectation``、``execution_failed`` 或
        ``gold_missing``。
    """
    expectation = load_gold_output(expected_output)
    if expectation is None or expectation.get("mode") != "must":
        return None, None, "no_expectation"

    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return None, None, "execution_failed"

    gold_arguments = expectation.get("arguments")
    if not isinstance(gold_arguments, dict) or not isinstance(gold_arguments.get("labels"), dict):
        return None, None, "gold_missing"

    labels = output.get("published_labels")
    if not isinstance(labels, dict):
        labels = {}
    return extract_slots(gold_arguments["labels"]), extract_slots(labels), None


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


def _evaluation_metadata(evaluation: Any) -> dict[str, Any] | None:
    """读取评分元数据；元数据只保存索引，不保存 Gold 文本。"""
    metadata = getattr(evaluation, "metadata", None)
    if metadata is None and isinstance(evaluation, dict):
        metadata = evaluation.get("metadata")
    return metadata if isinstance(metadata, dict) else None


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


def _decision_arrays(tp: int, fp: int, fn: int) -> tuple[np.ndarray, np.ndarray]:
    """把 TP/FP/FN 还原成逐槽位二分类标签数组。

    每条 TP 是 ``(1, 1)``，FP 是 ``(0, 1)``，FN 是 ``(1, 0)``；这样
    scikit-learn 的 Precision、Recall、F1 与混淆矩阵都直接基于数组计算。
    """
    y_true = np.asarray([1] * tp + [0] * fp + [1] * fn, dtype=int)
    y_pred = np.asarray([1] * tp + [1] * fp + [0] * fn, dtype=int)
    return y_true, y_pred


def decision_metric_values(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """用 scikit-learn 计算单个样本的 Precision、Recall、F1。"""
    y_true, y_pred = _decision_arrays(tp, fp, fn)
    if y_true.size == 0:
        return 0.0, 0.0, 0.0
    return (
        float(precision_score(y_true, y_pred, zero_division=0)),
        float(recall_score(y_true, y_pred, zero_division=0)),
        float(f1_score(y_true, y_pred, zero_division=0)),
    )


def _micro_f1_evaluations(spec: MetricSpec, evaluations: list[Any]) -> list[Evaluation]:
    """构造 micro-F1 指标。

    分母使用所有适用样本的 TP/FP/FN 总和；没有适用样本时只报告
    ``<name>_applicable=0``，不发布 F1。
    """
    tp = int(sum(_score_values(evaluations, spec.tp)))
    fp = int(sum(_score_values(evaluations, spec.fp)))
    fn = int(sum(_score_values(evaluations, spec.fn)))
    applicable = sum(_score_values(evaluations, spec.applicable)) if spec.applicable else (1.0 if tp + fp + fn else 0.0)
    if applicable <= 0:
        return [
            Evaluation(
                name=f"{spec.name}_applicable",
                value=0.0,
                comment="无适用样本；不发布 F1，避免把未评分当成 0 分",
            )
        ]
    y_true, y_pred = _decision_arrays(tp, fp, fn)
    value = float(f1_score(y_true, y_pred, zero_division=0)) if y_true.size else 0.0
    return [
        Evaluation(
            name=f"{spec.name}_applicable",
            value=1.0,
            comment=f"applicable={applicable:g}",
        ),
        Evaluation(
            name=spec.name,
            value=value,
            comment=f"TP={tp}, FP={fp}, FN={fn}",
        ),
    ]


def _percentile_evaluations(spec: MetricSpec, values: list[float], percentile: int) -> list[Evaluation]:
    """构造最近秩百分位指标；没有数值时只报告不可适用。

    NumPy 的 ``inverted_cdf`` 与原先 ``ceil(p/100*n)-1`` 的最近秩口径一致。
    """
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


def _binary_confusion(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[int, int, int, int]:
    """用 scikit-learn 的混淆矩阵读取 TN、FP、FN、TP。"""
    tn, fp, fn, tp = confusion_matrix(y_true.ravel(), y_pred.ravel(), labels=[0, 1]).ravel()
    return int(tn), int(fp), int(fn), int(tp)


def _wilson_interval(successes: int, total: int) -> tuple[float, float] | None:
    """计算二项比例的 95% Wilson 置信区间。"""
    if total <= 0:
        return None
    interval = binomtest(successes, total).proportion_ci(method="wilson", confidence_level=0.95)
    return float(interval.low), float(interval.high)


def _classification_evaluations(prefix: str, data: ClassificationData) -> list[Evaluation]:
    """用 scikit-learn 计算一组分类指标。

    ``data.average`` 为 ``micro`` 时按多标签矩阵计算；为 ``binary`` 时按
    单个二分类任务计算。开放标签空间的 Judge 槽位只发布 P/R/F1 和混淆
    矩阵，不发布依赖真负例的 MCC、Cohen's kappa。
    """
    y_true, y_pred = data.y_true, data.y_pred
    if y_true.size == 0:
        return [Evaluation(name=f"{prefix}_applicable", value=0.0, comment="无适用样本")]
    flat_true = y_true.ravel()
    flat_pred = y_pred.ravel()
    positives = int(flat_true.sum())
    predicted = int(flat_pred.sum())
    if positives == 0 and predicted == 0:
        return [
            Evaluation(
                name=f"{prefix}_applicable",
                value=0.0,
                comment="Gold 与预测均为空，分类指标未定义",
            )
        ]

    rows = int(y_true.shape[0])
    labels = int(y_true.shape[1]) if y_true.ndim == 2 else 1
    scores = [
        Evaluation(
            name=f"{prefix}_applicable",
            value=1.0,
            comment=(f"rows={rows}, labels={labels}, gold_positive={positives}, predicted_positive={predicted}"),
        ),
        Evaluation(name=f"{prefix}_{data.unit}", value=float(rows)),
        Evaluation(name=f"{prefix}_gold_positive", value=float(positives)),
        Evaluation(name=f"{prefix}_predicted_positive", value=float(predicted)),
    ]
    if labels > 1:
        scores.append(Evaluation(name=f"{prefix}_label_count", value=float(labels)))
    scores.extend(
        [
            Evaluation(
                name=f"{prefix}_micro_precision",
                value=float(precision_score(y_true, y_pred, average=data.average, zero_division=0)),
            ),
            Evaluation(
                name=f"{prefix}_micro_recall",
                value=float(recall_score(y_true, y_pred, average=data.average, zero_division=0)),
            ),
            Evaluation(
                name=f"{prefix}_micro_f1",
                value=float(f1_score(y_true, y_pred, average=data.average, zero_division=0)),
            ),
        ]
    )
    if data.macro:
        scores.extend(
            [
                Evaluation(
                    name=f"{prefix}_macro_precision",
                    value=float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
                ),
                Evaluation(
                    name=f"{prefix}_macro_recall",
                    value=float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
                ),
                Evaluation(
                    name=f"{prefix}_macro_f1",
                    value=float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
                ),
            ]
        )

    tn, fp, fn, tp = _binary_confusion(flat_true, flat_pred)
    scores.extend(
        [
            Evaluation(name=f"{prefix}_tn", value=float(tn)),
            Evaluation(name=f"{prefix}_fp", value=float(fp)),
            Evaluation(name=f"{prefix}_fn", value=float(fn)),
            Evaluation(
                name=f"{prefix}_tp",
                value=float(tp),
                comment=f"confusion_matrix=[[TN={tn}, FP={fp}], [FN={fn}, TP={tp}]]",
            ),
        ]
    )

    both_true = 0 < positives < flat_true.size
    both_pred = 0 < predicted < flat_pred.size
    if data.mcc and both_true and both_pred:
        scores.extend(
            [
                Evaluation(
                    name=f"{prefix}_mcc",
                    value=float(matthews_corrcoef(flat_true, flat_pred)),
                ),
                Evaluation(
                    name=f"{prefix}_cohen_kappa",
                    value=float(cohen_kappa_score(flat_true, flat_pred)),
                ),
            ]
        )
    elif data.mcc:
        scores.extend(
            [
                Evaluation(
                    name=f"{prefix}_mcc_applicable",
                    value=0.0,
                    comment="标签只有单一类别，MCC 未定义",
                ),
                Evaluation(
                    name=f"{prefix}_cohen_kappa_applicable",
                    value=0.0,
                    comment="标签只有单一类别，Cohen's kappa 未定义",
                ),
            ]
        )
    else:
        scores.extend(
            [
                Evaluation(
                    name=f"{prefix}_mcc_applicable",
                    value=0.0,
                    comment="开放标签空间没有可定义的真负例，不发布 MCC",
                ),
                Evaluation(
                    name=f"{prefix}_cohen_kappa_applicable",
                    value=0.0,
                    comment="开放标签空间没有可定义的真负例，不发布 Cohen's kappa",
                ),
            ]
        )

    if data.accuracy:
        accuracy = float(accuracy_score(y_true, y_pred))
        scores.append(
            Evaluation(
                name=f"{prefix}_accuracy",
                value=accuracy,
                comment="多标签子集准确率（Exact Match）" if labels > 1 else "二分类准确率",
            )
        )
        interval = _wilson_interval(int(round(accuracy * rows)), rows)
        if interval is not None:
            scores.extend(
                [
                    Evaluation(
                        name=f"{prefix}_accuracy_ci_low",
                        value=interval[0],
                        comment="95% Wilson 置信区间",
                    ),
                    Evaluation(
                        name=f"{prefix}_accuracy_ci_high",
                        value=interval[1],
                        comment="95% Wilson 置信区间",
                    ),
                ]
            )

    if data.roc_auc_scores is None:
        scores.append(
            Evaluation(
                name=f"{prefix}_roc_auc_applicable",
                value=0.0,
                comment=("生产输出为硬标签，未提供连续置信度；ROC-AUC 不适用。接入 score/probability 后可发布真实 ROC-AUC。"),
            )
        )
    elif both_true:
        scores.extend(
            [
                Evaluation(name=f"{prefix}_roc_auc_applicable", value=1.0),
                Evaluation(
                    name=f"{prefix}_roc_auc",
                    value=float(roc_auc_score(flat_true, data.roc_auc_scores.ravel())),
                ),
            ]
        )
    else:
        scores.append(
            Evaluation(
                name=f"{prefix}_roc_auc_applicable",
                value=0.0,
                comment="标签只有单一类别，ROC-AUC 未定义",
            )
        )
    return scores


def _slot_presence_keys(
    slots: tuple[dict[str, str], ...] | list[dict[str, str]],
) -> set[tuple[str, str, int]]:
    """把槽位列表转成带出现序号的标签集合。

    同一个 ``(类别, 规范化文本)`` 的第 1 次出现是 ``occurrence=0``，第 2 次
    是 ``occurrence=1``。这样多标签矩阵不会把重复槽位折叠成一个标签，也
    就不需要另写一套多重集匹配公式。
    """
    counts: dict[tuple[str, str], int] = {}
    keys: set[tuple[str, str, int]] = set()
    for slot in slots:
        base = (slot["category"], normalize_slot_text(slot["text"]))
        occurrence = counts.get(base, 0)
        keys.add((*base, occurrence))
        counts[base] = occurrence + 1
    return keys


def build_label_matrix(samples: list[SlotSample]) -> LabelMatrix:
    """构造逐样本多标签矩阵，列是全局标签词表。"""
    per_sample: list[tuple[set[tuple[str, str, int]], set[tuple[str, str, int]]]] = []
    vocabulary: set[tuple[str, str, int]] = set()
    for sample in samples:
        gold = _slot_presence_keys(sample.gold)
        predicted = _slot_presence_keys(sample.predicted)
        per_sample.append((gold, predicted))
        vocabulary.update(gold)
        vocabulary.update(predicted)
    labels = tuple(sorted(vocabulary))
    index = {label: position for position, label in enumerate(labels)}
    y_true = np.zeros((len(samples), len(labels)), dtype=int)
    y_pred = np.zeros_like(y_true)
    for row, (gold, predicted) in enumerate(per_sample):
        for label in gold:
            y_true[row, index[label]] = 1
        for label in predicted:
            y_pred[row, index[label]] = 1
    return LabelMatrix(
        y_true=y_true,
        y_pred=y_pred,
        labels=labels,
        sample_ids=tuple(sample.sample_id for sample in samples),
    )


def build_category_matrix(samples: list[SlotSample]) -> LabelMatrix:
    """构造“槽位类别是否存在”的逐样本多标签矩阵。"""
    index = {category: position for position, category in enumerate(SLOT_CATEGORIES)}
    y_true = np.zeros((len(samples), len(SLOT_CATEGORIES)), dtype=int)
    y_pred = np.zeros_like(y_true)
    for row, sample in enumerate(samples):
        for slot in sample.gold:
            y_true[row, index[slot["category"]]] = 1
        for slot in sample.predicted:
            y_pred[row, index[slot["category"]]] = 1
    return LabelMatrix(
        y_true=y_true,
        y_pred=y_pred,
        labels=SLOT_CATEGORIES,
        sample_ids=tuple(sample.sample_id for sample in samples),
    )


def build_slot_decision_arrays(
    samples: list[SlotSample],
) -> tuple[np.ndarray, np.ndarray]:
    """把 Judge 匹配结果还原成逐槽位二分类标签数组。"""
    y_true: list[int] = []
    y_pred: list[int] = []
    for sample in samples:
        tp = len(sample.matches)
        fp = len(sample.predicted) - tp
        fn = len(sample.gold) - tp
        y_true.extend([1] * tp + [0] * fp + [1] * fn)
        y_pred.extend([1] * tp + [1] * fp + [0] * fn)
    return np.asarray(y_true, dtype=int), np.asarray(y_pred, dtype=int)


def _result_parts(result: Any) -> tuple[Any, Any, str]:
    """读取样本的 expected_output、output 和 DatasetItem ID。"""
    item = getattr(result, "item", None)
    if item is None and isinstance(result, dict):
        item = result.get("item")
    expected = getattr(item, "expected_output", None) if item is not None else None
    if expected is None and isinstance(item, dict):
        expected = item.get("expected_output")
    output = getattr(result, "output", None)
    if output is None and isinstance(result, dict):
        output = result.get("output")
    sample_id = getattr(item, "id", None) if item is not None else None
    if sample_id is None and isinstance(item, dict):
        sample_id = item.get("id")
    return expected, output, str(sample_id or "")


def rule_slot_samples(item_results: list[Any]) -> list[SlotSample]:
    """从样本结果中重建规则槽位的 Gold/预测对。"""
    samples: list[SlotSample] = []
    for result in item_results:
        expected, output, sample_id = _result_parts(result)
        gold, predicted, reason = slot_inputs(output, expected)
        if reason is not None:
            continue
        samples.append(
            SlotSample(
                sample_id=sample_id,
                gold=tuple(gold or ()),
                predicted=tuple(predicted or ()),
            )
        )
    return samples


def _slot_evidence(result: Any) -> dict[str, Any] | None:
    """读取 Judge 评分附带的匹配索引元数据。"""
    for evaluation in _result_evaluations(result):
        if _evaluation_name(evaluation) != "slot_match_count":
            continue
        metadata = _evaluation_metadata(evaluation)
        if metadata is not None:
            return metadata
    return None


def judge_slot_samples(item_results: list[Any]) -> list[SlotSample]:
    """从样本结果中重建 Judge 槽位和匹配对。"""
    samples: list[SlotSample] = []
    for result in item_results:
        evidence = _slot_evidence(result)
        if evidence is None:
            continue
        expected, output, sample_id = _result_parts(result)
        gold, predicted, reason = slot_inputs(output, expected)
        if reason is not None:
            continue
        matches = tuple((int(match["gold"]), int(match["predicted"])) for match in evidence.get("matches") or [] if isinstance(match, dict))
        samples.append(
            SlotSample(
                sample_id=sample_id,
                gold=tuple(gold or ()),
                predicted=tuple(predicted or ()),
                matches=matches,
            )
        )
    return samples


def build_publish_matrix(item_results: list[Any]) -> LabelMatrix:
    """构造 must/must_not 发布决策的逐样本二分类矩阵。"""
    y_true: list[int] = []
    y_pred: list[int] = []
    sample_ids: list[str] = []
    for result in item_results:
        expected, output, sample_id = _result_parts(result)
        expectation = load_gold_output(expected)
        if expectation is None or expectation.get("mode") not in {"must", "must_not"}:
            continue
        output = output if isinstance(output, dict) else {}
        if output.get("status") != "ok":
            continue
        attempts = output.get("publish_attempts") or []
        expected_publish = expectation.get("mode") == "must"
        actual_publish = any(attempt.get("status") == "success" for attempt in attempts) if expected_publish else bool(attempts)
        y_true.append(1 if expected_publish else 0)
        y_pred.append(1 if actual_publish else 0)
        sample_ids.append(sample_id)
    return LabelMatrix(
        y_true=np.asarray(y_true, dtype=int).reshape(-1, 1),
        y_pred=np.asarray(y_pred, dtype=int).reshape(-1, 1),
        labels=("publish",),
        sample_ids=tuple(sample_ids),
    )


def classification_data(item_results: list[Any], family: str) -> ClassificationData:
    """按指标族构造 scikit-learn 需要的逐样本标签数组。"""
    if family == "rule_slot":
        matrix = build_label_matrix(rule_slot_samples(item_results))
        return ClassificationData(
            y_true=matrix.y_true,
            y_pred=matrix.y_pred,
            average="micro",
            unit="samples",
            accuracy=True,
            macro=True,
            mcc=True,
        )
    if family == "slot":
        y_true, y_pred = build_slot_decision_arrays(judge_slot_samples(item_results))
        return ClassificationData(
            y_true=y_true,
            y_pred=y_pred,
            average="binary",
            unit="decisions",
            accuracy=False,
            macro=False,
            mcc=False,
        )
    if family == "category":
        matrix = build_category_matrix(rule_slot_samples(item_results))
        return ClassificationData(
            y_true=matrix.y_true,
            y_pred=matrix.y_pred,
            average="micro",
            unit="samples",
            accuracy=True,
            macro=True,
            mcc=True,
        )
    if family == "publish_decision":
        matrix = build_publish_matrix(item_results)
        return ClassificationData(
            y_true=matrix.y_true,
            y_pred=matrix.y_pred,
            average="binary",
            unit="samples",
            accuracy=True,
            macro=True,
            mcc=True,
        )
    raise ValueError(f"未知分类指标族：{family}")


def _classification_metric_evaluations(
    spec: MetricSpec,
    item_results: list[Any],
    cache: dict[str, ClassificationData],
) -> list[Evaluation]:
    """按配置的分类指标族计算并缓存逐样本标签数组。"""
    if spec.family not in cache:
        cache[spec.family] = classification_data(item_results, spec.family)
    return _classification_evaluations(spec.name, cache[spec.family])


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

    classification_cache: dict[str, ClassificationData] = {}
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
        elif spec.type == "micro_f1":
            scores.extend(_micro_f1_evaluations(spec, evaluations))
        elif spec.type in {"p50", "p95"}:
            values = _source_values(item_results, spec.source)
            scores.extend(_percentile_evaluations(spec, values, 50 if spec.type == "p50" else 95))
        elif spec.type == "classification":
            scores.extend(_classification_metric_evaluations(spec, item_results, classification_cache))
        else:
            raise ValueError(f"未知指标类型：{spec.type}")
    return scores


def extract_slots(labels: dict[str, Any]) -> list[dict[str, str]]:
    """把意图标签展开成可一对一匹配的槽位列表。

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

    通过逐样本多标签矩阵和 scikit-learn 混淆矩阵得到 TP/FP/FN，不再手写
    多重集计数公式。
    """
    matrix = build_label_matrix(
        [
            SlotSample(
                sample_id="",
                gold=tuple(gold_slots),
                predicted=tuple(predicted_slots),
            )
        ]
    )
    if matrix.y_true.size == 0:
        return 0, 0, 0
    _, fp, fn, tp = _binary_confusion(matrix.y_true, matrix.y_pred)
    return tp, fp, fn
