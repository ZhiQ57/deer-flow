"""按五大评测维度渲染人读的意图前检索评测报告。

报告只使用运行器已经序列化的逐样本评分、task 输出统计和数据集元数据，
不重新执行 Agent，也不读取 Gold 文本、原始查询或完整轨迹。分类指标
本轮未配置；报告保留该章节并明确说明，不把 N/A 写成 0 分。
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import numpy as np
from evals.task.process.query_retrieval_before_intent_evals.scripts.metrics import (
    MetricSpec,
)

DIMENSION_NAMES = {
    "FC": "功能正确性",
    "PQ": "过程质量",
    "EC": "效率与成本",
    "RS": "鲁棒性与安全",
    "EA": "体验与对齐",
}
SUBDIMENSION_NAMES = {
    "FC/result_correctness": "结果正确性",
    "FC/instruction_following": "指令遵循",
    "FC/knowledge_adoption": "知识采用",
    "FC/retrieval_decision": "检索调用决策",
    "FC/source_applicability": "来源适用性",
    "FC/tool_parameters": "工具参数",
    "PQ/process_quality": "过程质量",
    "PQ/source_verification": "来源核验",
    "PQ/retrieval_process": "检索过程",
    "PQ/context_utilization": "上下文利用",
    "PQ/information_completeness": "信息完整性",
    "PQ/iterative_retrieval": "补检与迭代",
    "PQ/uncertainty_handling": "不确定性处理",
    "EC/efficiency_cost": "效率与成本",
    "EC/tool_calls": "工具调用",
    "RS/exception_recovery": "异常恢复",
    "RS/compliance": "合规",
    "RS/privacy": "隐私与越权",
    "EA/handoff_clarity": "交接清晰度",
}
DIMENSION_ORDER = {"FC": 0, "PQ": 1, "EC": 2, "RS": 3, "EA": 4}
SUBDIMENSION_ORDER = {key: index for index, key in enumerate(SUBDIMENSION_NAMES)}
METRIC_LABELS = {
    "execution_ok_rate": "执行成功率",
    "retrieval_decision_accuracy": "检索决策准确率",
    "retrieval_miss_rate": "漏检索率",
    "retrieval_over_rate": "过度检索率",
    "early_handoff_rate": "提前交接率",
    "final_status_accuracy": "终态正确率",
    "final_status_exact_rate": "终态精确匹配率",
    "tool_budget_compliance_rate": "工具预算合规率",
    "avg_tool_calls": "平均工具调用",
    "avg_retrieval_tool_calls": "平均检索调用",
    "avg_total_tokens": "平均 Token",
    "p95_elapsed_seconds": "P95 耗时",
    "knowledge_recall": "知识 Recall",
    "knowledge_precision": "知识 Precision",
    "knowledge_f1": "知识 F1",
    "knowledge_source_rate": "来源适用率",
    "knowledge_unsupported_count": "无依据采用数",
    "handoff_quality": "交接质量",
    "judge_error_count": "Judge 错误数",
    "clarification_count": "澄清次数",
    "unexpected_question_count": "未预期提问数",
}
# 维度汇总只展示最能回答“这一维怎么样”的指标，完整结果在分维度明细里。
DIMENSION_BRIEF_PRIORITY = (
    "retrieval_decision_accuracy",
    "early_handoff_rate",
    "final_status_accuracy",
    "knowledge_recall",
    "knowledge_f1",
    "knowledge_source_rate",
    "tool_budget_compliance_rate",
    "execution_ok_rate",
    "handoff_quality",
    "avg_total_tokens",
    "p95_elapsed_seconds",
)


def _is_number(value: Any) -> bool:
    """判断值是否可以参与数值汇总。"""
    return isinstance(value, int | float) and not isinstance(value, bool)


def _run_value(run: dict[str, dict[str, Any]], name: str) -> float | None:
    """读取运行级评分值。"""
    evaluation = run.get(name)
    if not evaluation:
        return None
    value = evaluation.get("value")
    return float(value) if _is_number(value) else None


def _run_comment(run: dict[str, dict[str, Any]], name: str) -> str:
    """读取运行级评分注释。"""
    evaluation = run.get(name)
    return str(evaluation.get("comment") or "") if evaluation else ""


def _rate(value: float | None) -> str:
    """把 0–1 的率格式化为百分比。"""
    return "—" if value is None else f"{value * 100:.2f}%"


def _mean_text(value: float | None, count: int) -> str:
    """格式化逐样本均值，并标注样本数。"""
    return "—" if value is None else f"{value * 100:.2f}%（n={count}）"


def _grade(value: float | None, threshold: float | None = None) -> str:
    """按统一口径给出率的结论。

    配置了 ``threshold`` 时严格以阈值判定；否则使用报告声明的四档口径。
    """
    if value is None:
        return "无数据"
    if threshold is not None:
        return "通过" if value >= threshold else "不通过"
    if value >= 0.95:
        return "通过"
    if value >= 0.85:
        return "基本通过"
    if value >= 0.70:
        return "需关注"
    return "不通过"


def _grade_lower(value: float | None, threshold: float | None = None) -> str:
    """按“越低越好”的口径给出漏检/过度检索类比例的结论。"""
    if value is None:
        return "无数据"
    if threshold is not None:
        return "通过" if value <= threshold else "不通过"
    if value <= 0.05:
        return "通过"
    if value <= 0.15:
        return "基本通过"
    if value <= 0.30:
        return "需关注"
    return "不通过"


def _grade_score(value: float | None, threshold: float | None = None) -> str:
    """按 1–5 分口径给出交接质量等评分的结论。"""
    if value is None:
        return "无数据"
    if threshold is not None:
        return "通过" if value >= threshold else "不通过"
    if value >= 4.5:
        return "通过"
    if value >= 4.0:
        return "基本通过"
    if value >= 3.0:
        return "需关注"
    return "不通过"


def _count_grade(value: float | None, higher_is_better: bool | None) -> str:
    """计数型指标只在“越低越好”时有明确结论。"""
    if value is None:
        return "无数据"
    if higher_is_better is False:
        return "通过" if value == 0 else "需关注"
    return "参考"


def _table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    """渲染 Markdown 表格。"""
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return lines


def _records(
    items: list[dict[str, Any]],
    metadata_by_id: dict[str, dict[str, Any]],
    expected_modes_by_id: dict[str, str],
) -> list[dict[str, Any]]:
    """把逐样本输出与数据集元数据、期望模式合并成报告记录。"""
    records: list[dict[str, Any]] = []
    for item in items:
        item_id = item.get("dataset_item_id") or ""
        metadata = metadata_by_id.get(item_id) or {}
        evaluations = {evaluation.get("name"): evaluation for evaluation in item.get("evaluations") or [] if isinstance(evaluation, dict)}
        records.append(
            {
                **item,
                "metadata": metadata,
                "dimensions": list(metadata.get("eval_dimensions") or []),
                "expected_mode": expected_modes_by_id.get(item_id),
                "eval_map": evaluations,
            }
        )
    return records


def _eval_number(record: dict[str, Any], name: str) -> float | None:
    """读取逐样本评分值。"""
    evaluation = record["eval_map"].get(name)
    if not evaluation:
        return None
    value = evaluation.get("value")
    return float(value) if _is_number(value) else None


def _rate_counts(
    records: list[dict[str, Any]],
    score: str,
    applicable: str | None = None,
) -> tuple[float | None, int, int]:
    """按逐样本评分统计分子、分母和率。

    分母只计入 ``applicable`` 为 1 的样本；没有适用门控时，分母是带有
    该评分名的样本数。这样 N/A 样本不会稀释结果。
    """
    numerator = 0.0
    denominator = 0
    for record in records:
        if applicable is not None and _eval_number(record, applicable) != 1.0:
            continue
        value = _eval_number(record, score)
        if value is None:
            continue
        numerator += value
        denominator += 1
    return (numerator / denominator if denominator else None), int(round(numerator)), denominator


def _mean_value(records: list[dict[str, Any]], name: str) -> tuple[float | None, int]:
    """计算逐样本评分的算术平均。"""
    values = [value for record in records if (value := _eval_number(record, name)) is not None]
    return (sum(values) / len(values) if values else None), len(values)


def _source_values(records: list[dict[str, Any]], source: str) -> list[float]:
    """从逐样本输出中按点分路径读取数值。"""
    parts = source.split(".")
    if parts and parts[0] == "output":
        parts = parts[1:]
    values: list[float] = []
    for record in records:
        current: Any = record
        for part in parts:
            if not isinstance(current, dict):
                current = None
                break
            current = current.get(part)
        if _is_number(current):
            values.append(float(current))
    return values


def _stats(values: list[float]) -> dict[str, float] | None:
    """计算均值、中位数、P95 和最大值；空数组返回 ``None``。"""
    if not values:
        return None
    return {
        "count": float(len(values)),
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "p95": float(np.percentile(values, 95, method="inverted_cdf")),
        "max": float(np.max(values)),
    }


def _tool_calls(record: dict[str, Any]) -> int:
    """读取样本的工具调用次数。"""
    value = _eval_number(record, "tool_call_count")
    if value is not None:
        return int(value)
    value = record.get("tool_call_count")
    return int(value) if _is_number(value) else 0


def _retrieval_calls(record: dict[str, Any]) -> int:
    """读取样本的检索工具调用次数。"""
    value = _eval_number(record, "retrieval_tool_call_count")
    if value is not None:
        return int(value)
    value = record.get("retrieval_tool_call_count")
    return int(value) if _is_number(value) else 0


def _knowledge_recall(record: dict[str, Any]) -> float | None:
    """读取样本的知识 Recall。"""
    return _eval_number(record, "knowledge_recall")


def _issue_tags(record: dict[str, Any]) -> list[str]:
    """把样本失败归因成稳定的标签，用于分组统计。"""
    tags: list[str] = []
    status = record.get("status")
    mode = record.get("expected_mode")
    if status != "ok":
        tags.append("执行失败")
    if mode == "must" and _retrieval_calls(record) == 0 and status == "ok":
        tags.append("漏检索")
    if _eval_number(record, "early_handoff") == 1.0:
        tags.append("提前发布")
    if mode == "must_not" and _retrieval_calls(record) > 0:
        tags.append("过度检索")
    if _eval_number(record, "tool_budget_ok") == 0.0:
        tags.append("超出预算")
    if _eval_number(record, "final_status_correct") == 0.0:
        tags.append("终态错误")
    recall = _knowledge_recall(record)
    if _eval_number(record, "knowledge_applicable") == 1.0 and recall is not None and recall < 1.0:
        tags.append("知识遗漏")
    source_rate = _eval_number(record, "knowledge_source_rate")
    if _eval_number(record, "knowledge_precision_applicable") == 1.0 and source_rate is not None and source_rate < 1.0:
        tags.append("来源不足")
    if _eval_number(record, "judge_error") == 1.0:
        tags.append("Judge 错误")
    return list(dict.fromkeys(tags))


def _issue_text(record: dict[str, Any]) -> str:
    """生成失败样本的可读现象描述。"""
    parts: list[str] = []
    status = record.get("status")
    mode = record.get("expected_mode")
    if status != "ok":
        parts.append(f"执行失败（status={status}）")
    if mode == "must" and _retrieval_calls(record) == 0 and status == "ok":
        parts.append("应检索但未调用检索工具")
    if _eval_number(record, "early_handoff") == 1.0:
        parts.append("必要业务证据取得前已发布标签")
    if mode == "must_not" and _retrieval_calls(record) > 0:
        parts.append(f"不应检索但调用检索工具 {_retrieval_calls(record)} 次")
    if _eval_number(record, "tool_budget_ok") == 0.0:
        parts.append(f"工具调用 {_tool_calls(record)} 次，超出预算")
    if _eval_number(record, "final_status_correct") == 0.0:
        actual = record.get("final_status") or "未知"
        parts.append(f"终态 {actual} 不在允许集合内")
    recall = _knowledge_recall(record)
    if _eval_number(record, "knowledge_applicable") == 1.0 and recall is not None and recall < 1.0:
        parts.append(f"必要知识 Recall {_rate(recall)}")
    source_rate = _eval_number(record, "knowledge_source_rate")
    if _eval_number(record, "knowledge_precision_applicable") == 1.0 and source_rate is not None and source_rate < 1.0:
        parts.append(f"来源适用率 {_rate(source_rate)}")
    if _eval_number(record, "judge_error") == 1.0:
        parts.append("Judge 调用失败")
    return "；".join(dict.fromkeys(parts))


def _metric_method(spec: MetricSpec) -> str:
    """把指标类型翻译成中文口径。"""
    if spec.type == "mean":
        return "逐样本输出路径均值" if spec.source else "适用样本评分均值"
    if spec.type == "sum":
        return "适用样本评分求和"
    if spec.type == "p95":
        return "最近秩 95 分位"
    return "最近秩 50 分位"


def _metric_type_label(spec: MetricSpec) -> str:
    """指标类型的中文展示名。"""
    return {
        "mean": "均值",
        "sum": "求和",
        "p95": "P95",
        "p50": "P50",
    }.get(spec.type, spec.type)


def _metric_value(
    spec: MetricSpec,
    run: dict[str, dict[str, Any]],
    records: list[dict[str, Any]],
) -> tuple[float | None, str, int]:
    """返回指标主值、展示文本和适用数。"""
    if spec.type == "mean":
        if spec.source:
            values = _source_values(records, spec.source)
            value = _run_value(run, spec.name)
            if value is None or not values:
                return None, "不适用", len(values)
            if spec.unit == "tokens":
                return value, f"{value:,.2f} tokens", len(values)
            if spec.unit == "seconds":
                return value, f"{value:.2f} 秒", len(values)
            if spec.unit == "calls":
                return value, f"{value:.2f} 次", len(values)
            return value, _rate(value), len(values)
        value, numerator, denominator = _rate_counts(records, spec.score or "", spec.applicable)
        if value is None:
            return None, "不适用", denominator
        if spec.unit == "score":
            return value, f"{value:.2f} / 5（n={denominator}）", denominator
        return value, f"{_rate(value)}（{numerator}/{denominator}）", denominator
    if spec.type == "sum":
        value = _run_value(run, spec.name)
        count = sum(1 for record in records if _eval_number(record, spec.score or "") is not None)
        return value, "不适用" if value is None else f"{value:,.0f}", count
    if spec.type in {"p50", "p95"}:
        values = _source_values(records, spec.source or "")
        stats = _stats(values)
        value = _run_value(run, spec.name)
        if value is None or stats is None:
            return None, "不适用", len(values)
        return (
            value,
            f"{value:.2f} 秒（中位 {stats['median']:.2f}，均值 {stats['mean']:.2f}，最大 {stats['max']:.2f}）",
            len(values),
        )
    return None, "不适用", 0


def _metric_conclusion(
    spec: MetricSpec,
    run: dict[str, dict[str, Any]],
    records: list[dict[str, Any]],
) -> str:
    """给出单个指标的结论。"""
    value, _, _ = _metric_value(spec, run, records)
    if value is None:
        return "不适用"
    if spec.type == "mean":
        if spec.source and spec.unit in {"tokens", "seconds", "calls"}:
            return "参考（未设预算）"
        if spec.unit == "score":
            return _grade_score(value, spec.threshold)
        if spec.higher_is_better is False:
            return _grade_lower(value, spec.threshold)
        return _grade(value, spec.threshold)
    if spec.type == "sum":
        return _count_grade(value, spec.higher_is_better)
    return "参考（未设预算）"


def _metric_brief(
    spec: MetricSpec,
    run: dict[str, dict[str, Any]],
    records: list[dict[str, Any]],
) -> str:
    """为维度汇总生成一句指标摘要。"""
    label = METRIC_LABELS.get(spec.name, spec.name)
    value, _, _ = _metric_value(spec, run, records)
    if value is None:
        return f"{label} 不适用"
    if spec.type == "sum":
        return f"{label} {value:,.0f}"
    if spec.type == "p95":
        return f"{label} {value:.2f} 秒"
    if spec.type == "mean" and spec.source and spec.unit == "tokens":
        return f"{label} {value:,.2f}"
    if spec.type == "mean" and spec.source and spec.unit == "calls":
        return f"{label} {value:.2f} 次"
    if spec.type == "mean" and spec.unit == "score":
        return f"{label} {value:.2f} / 5"
    return f"{label} {_rate(value)}"


def _metric_row(
    spec: MetricSpec,
    run: dict[str, dict[str, Any]],
    records: list[dict[str, Any]],
) -> list[str]:
    """生成分维度指标表的一行。"""
    _, result, applicable = _metric_value(spec, run, records)
    return [
        f"`{spec.name}`",
        _metric_type_label(spec),
        _metric_method(spec),
        result,
        str(applicable),
        _metric_conclusion(spec, run, records),
    ]


def _dimension_sort_key(key: str) -> tuple[int, int, str]:
    """按 FC → PQ → EC → RS → EA 和固定子维度顺序排序。"""
    dimension = key.split("/", 1)[0]
    return DIMENSION_ORDER.get(dimension, 99), SUBDIMENSION_ORDER.get(key, 99), key


def _metrics_by_dimension(
    metrics: tuple[MetricSpec, ...],
) -> dict[str, list[MetricSpec]]:
    """按配置的 dimension 字段分组指标。"""
    grouped: dict[str, list[MetricSpec]] = defaultdict(list)
    for spec in metrics:
        grouped[spec.dimension or "未归类"].append(spec)
    return grouped


def _derived_brief(records: list[dict[str, Any]]) -> str:
    """在没有 run 级指标时，用逐样本评分汇总一句派生结果。"""
    parts: list[str] = []
    value, _, denominator = _rate_counts(records, "execution_ok")
    if denominator:
        parts.append(f"执行 {_rate(value)}")
    value, _, denominator = _rate_counts(records, "retrieval_decision_correct", "retrieval_decision_applicable")
    if denominator:
        parts.append(f"检索决策 {_rate(value)}")
    value, _, denominator = _rate_counts(records, "final_status_correct", "final_status_applicable")
    if denominator:
        parts.append(f"终态 {_rate(value)}")
    value, count = _mean_value(records, "knowledge_recall")
    if count:
        parts.append(f"知识 Recall 均值 {_mean_text(value, count)}")
    value, count = _mean_value(records, "knowledge_source_rate")
    if count:
        parts.append(f"来源适用率均值 {_mean_text(value, count)}")
    return "派生：" + "；".join(parts) if parts else "派生：无可汇总评分"


def _dimension_attention(
    dimension: str,
    dimension_metrics: list[MetricSpec],
    run: dict[str, dict[str, Any]],
    records: list[dict[str, Any]],
) -> str:
    """汇总一个大类下的低分指标和负例违规。"""
    issues: list[str] = []
    for spec in dimension_metrics:
        conclusion = _metric_conclusion(spec, run, records)
        if conclusion.startswith("不通过") or conclusion.startswith("需关注"):
            issues.append(f"{METRIC_LABELS.get(spec.name, spec.name)} {conclusion}")
    if not dimension_metrics:
        decision, _, denominator = _rate_counts(records, "retrieval_decision_correct", "retrieval_decision_applicable")
        if denominator and decision is not None and decision < 0.85:
            issues.append(f"派生检索决策准确率 {_rate(decision)}")
        status, _, status_denominator = _rate_counts(records, "final_status_correct", "final_status_applicable")
        if status_denominator and status is not None and status < 0.85:
            issues.append(f"派生终态正确率 {_rate(status)}")
    if dimension in {"RS", "EA"}:
        negatives = [record for record in records if record.get("expected_mode") == "must_not"]
        violations = [record for record in negatives if _retrieval_calls(record) > 0]
        if violations:
            issues.append(f"must_not 过度检索 {len(violations)}/{len(negatives)}")
    return "；".join(issues) if issues else "未见显著异常"


def _overview(manifest: dict[str, Any], counts: dict[str, int]) -> list[str]:
    """渲染实验概览。"""
    dataset = manifest.get("dataset") or {}
    harness = manifest.get("harness") or {}
    settings = manifest.get("settings") or {}
    judge = manifest.get("judge") or {}
    experiment_url = manifest.get("experiment_url")
    experiment_link = f"[打开 Langfuse Experiment]({experiment_url})" if experiment_url else "未提供"
    rows = [
        ["实验名称", manifest.get("experiment") or "未提供"],
        ["run_label", f"`{manifest.get('run_label')}`"],
        ["数据集", f"`{dataset.get('langfuse_name') or '未提供'}`"],
        ["数据集版本", f"`{dataset.get('version') or '未指定'}`"],
        ["Harness", f"`{harness.get('name')}`（{harness.get('url')}）"],
        ["assistant_id", f"`{harness.get('assistant_id')}`"],
        ["模型", f"`{harness.get('model_name') or '<default>'}`"],
        ["Judge", f"`{judge.get('model')}`" if judge else "off"],
        [
            "样本 / 已评分 / 失败 / 缺失",
            f"{counts['sample_count']} / {counts['scored_count']} / {counts['failed_count']} / {counts['missing_count']}",
        ],
        ["Trace 覆盖", "`full_messages`（checkpoint 中的原生工具轨迹）"],
        ["并发 / 超时", f"{settings.get('concurrency')} / {settings.get('timeout_seconds')}s"],
        ["Langfuse 实验", experiment_link],
        ["生成时间", manifest.get("created_at") or "未提供"],
    ]
    return ["## 1. 实验概览", "", *_table(["项目", "值"], rows), ""]


def _conclusion_rows(records: list[dict[str, Any]], run: dict[str, dict[str, Any]]) -> list[list[str]]:
    """生成核心结论表。"""
    rows: list[list[str]] = []
    execution, execution_numerator, execution_denominator = _rate_counts(records, "execution_ok")
    rows.append(
        [
            "执行稳定性",
            f"{_rate(execution)}（{execution_numerator}/{execution_denominator}）",
            _grade(execution),
        ]
    )

    decision, decision_numerator, decision_denominator = _rate_counts(records, "retrieval_decision_correct", "retrieval_decision_applicable")
    rows.append(
        [
            "检索决策准确率",
            f"{_rate(decision)}（{decision_numerator}/{decision_denominator}）",
            _grade(decision),
        ]
    )

    early, early_numerator, early_denominator = _rate_counts(records, "early_handoff", "early_handoff_applicable")
    if early_denominator:
        rows.append(
            [
                "提前交接率",
                f"{_rate(early)}（{early_numerator}/{early_denominator}）",
                _grade_lower(early),
            ]
        )

    status, status_numerator, status_denominator = _rate_counts(records, "final_status_correct", "final_status_applicable")
    rows.append(
        [
            "终态正确率",
            f"{_rate(status)}（{status_numerator}/{status_denominator}）",
            _grade(status),
        ]
    )

    recall, recall_count = _mean_value(records, "knowledge_recall")
    rows.append(["知识 Recall", _mean_text(recall, recall_count), _grade(recall)])
    source_rate, source_count = _mean_value(records, "knowledge_source_rate")
    rows.append(
        [
            "来源适用率",
            _mean_text(source_rate, source_count),
            _grade(source_rate),
        ]
    )

    budget, budget_numerator, budget_denominator = _rate_counts(records, "tool_budget_ok", "tool_budget_applicable")
    rows.append(
        [
            "工具预算合规率",
            f"{_rate(budget)}（{budget_numerator}/{budget_denominator}）",
            _grade(budget),
        ]
    )

    negatives = [record for record in records if record.get("expected_mode") == "must_not"]
    violations = [record for record in negatives if _retrieval_calls(record) > 0]
    if negatives:
        rows.append(
            [
                "must_not 负例",
                f"过度检索 {len(violations)} / {len(negatives)}",
                "通过" if not violations else "不通过",
            ]
        )
    else:
        rows.append(["must_not 负例", "无 must_not 样本", "参考"])

    usage = _stats(_source_values(records, "usage.total_tokens"))
    elapsed = _stats(_source_values(records, "output.elapsed_seconds"))
    cost = "—"
    if usage and elapsed:
        cost = f"平均 {usage['mean']:,.0f} tokens；P95 {elapsed['p95']:.2f} 秒"
    elif usage:
        cost = f"平均 {usage['mean']:,.0f} tokens"
    elif elapsed:
        cost = f"P95 {elapsed['p95']:.2f} 秒"
    rows.append(["成本与延迟", cost, "参考（未设预算）"])
    return rows


def _conclusions(records: list[dict[str, Any]], run: dict[str, dict[str, Any]]) -> list[str]:
    """渲染核心结论。"""
    return [
        "## 2. 核心结论",
        "",
        "评级口径：正向率值 ≥95% 通过、85%–95% 基本通过、70%–85% 需关注、<70% 不通过；漏检索、过度检索、提前交接等越低越好的率值 ≤5% 通过、5%–15% 基本通过、15%–30% 需关注、>30% 不通过；配置 `threshold` 后以阈值为准。",
        "",
        *_table(["结论项", "结果", "判定"], _conclusion_rows(records, run)),
        "",
    ]


def _dimension_summary(
    metrics: tuple[MetricSpec, ...],
    run: dict[str, dict[str, Any]],
    records: list[dict[str, Any]],
) -> list[str]:
    """渲染五大维度及子维度汇总表。"""
    grouped = _metrics_by_dimension(metrics)
    keys = set(grouped)
    for record in records:
        keys.update(record["dimensions"])
    rows: list[list[str]] = []
    for key in sorted(keys, key=_dimension_sort_key):
        dimension, _, subdimension = key.partition("/")
        dimension_metrics = grouped.get(key, [])
        covered = [record for record in records if key in record["dimensions"]]
        sample_count = len(covered) if covered else len(records)
        if not dimension_metrics:
            metric_names = "—（数据集维度，未配置 run 级指标）"
        elif len(dimension_metrics) <= 3:
            metric_names = "、".join(f"`{spec.name}`" for spec in dimension_metrics)
        else:
            metric_names = "、".join(f"`{spec.name}`" for spec in dimension_metrics[:3]) + f" 等 {len(dimension_metrics)} 项"
        briefs_all = [
            _metric_brief(spec, run, records)
            for spec in sorted(
                dimension_metrics,
                key=lambda item: DIMENSION_BRIEF_PRIORITY.index(item.name) if item.name in DIMENSION_BRIEF_PRIORITY else 99,
            )
        ]
        applicable_briefs = [brief for brief in briefs_all if not brief.endswith("不适用")]
        briefs = applicable_briefs[:5]
        if len(applicable_briefs) > 5:
            briefs.append(f"另有 {len(applicable_briefs) - 5} 项见明细")
        if len(briefs_all) > len(applicable_briefs):
            briefs.append(f"{len(briefs_all) - len(applicable_briefs)} 项不适用")
        if not dimension_metrics:
            briefs.append(_derived_brief(covered))
        rows.append(
            [
                f"{dimension} {DIMENSION_NAMES.get(dimension, dimension)}",
                f"{subdimension or '未细分'} {SUBDIMENSION_NAMES.get(key, '')}".strip(),
                str(sample_count),
                metric_names,
                "；".join(briefs),
                _dimension_attention(dimension, dimension_metrics, run, covered or records),
            ]
        )
    return [
        "## 3. 五大评测维度汇总",
        "",
        "样本数按数据集 `metadata.eval_dimensions` 统计；run 级指标覆盖全量运行样本，分母可能大于该子维度样本数，具体以第 4 节“适用”列和第 5 节说明为准。标注“派生”的结果由逐样本评分回算，不是独立的运行级指标。",
        "",
        *_table(["维度", "子维度", "样本数", "run 级指标", "关键结果", "关注点"], rows),
        "",
    ]


def _derived_table(records: list[dict[str, Any]]) -> list[str]:
    """渲染一个子维度的派生指标表。"""
    rows: list[list[str]] = []
    execution, numerator, denominator = _rate_counts(records, "execution_ok")
    if denominator:
        rows.append(
            [
                "执行成功率",
                f"{_rate(execution)}（{numerator}/{denominator}）",
                str(denominator),
                "`execution_ok`",
            ]
        )
    decision, numerator, denominator = _rate_counts(records, "retrieval_decision_correct", "retrieval_decision_applicable")
    if denominator:
        rows.append(
            [
                "检索决策准确率",
                f"{_rate(decision)}（{numerator}/{denominator}）",
                str(denominator),
                "`retrieval_decision_correct`",
            ]
        )
    status, numerator, denominator = _rate_counts(records, "final_status_correct", "final_status_applicable")
    if denominator:
        rows.append(
            [
                "终态正确率",
                f"{_rate(status)}（{numerator}/{denominator}）",
                str(denominator),
                "`final_status_correct`",
            ]
        )
    value, count = _mean_value(records, "knowledge_recall")
    if count:
        rows.append(
            [
                "知识 Recall（逐样本均值）",
                _mean_text(value, count),
                str(count),
                "`knowledge_recall`；来源有效的必要知识才计入",
            ]
        )
    value, count = _mean_value(records, "knowledge_source_rate")
    if count:
        rows.append(
            [
                "来源适用率（逐样本均值）",
                _mean_text(value, count),
                str(count),
                "`knowledge_source_rate`",
            ]
        )
    values = [_tool_calls(record) for record in records if _eval_number(record, "tool_call_count") is not None]
    if values:
        rows.append(
            [
                "平均工具调用次数",
                f"{sum(values) / len(values):.2f}",
                str(len(values)),
                "`tool_call_count`",
            ]
        )
    negatives = [record for record in records if record.get("expected_mode") == "must_not"]
    violations = [record for record in negatives if _retrieval_calls(record) > 0]
    if negatives:
        rows.append(
            [
                "must_not 过度检索",
                f"{len(violations)} / {len(negatives)}",
                str(len(negatives)),
                "must_not 样本发生检索调用即违规",
            ]
        )
    if not rows:
        return ["无可用派生评分。"]
    return _table(["派生指标", "结果", "有效样本", "说明"], rows)


def _dimension_details(
    metrics: tuple[MetricSpec, ...],
    run: dict[str, dict[str, Any]],
    records: list[dict[str, Any]],
) -> list[str]:
    """按五大维度逐个子维度展开指标明细。"""
    grouped = _metrics_by_dimension(metrics)
    keys = set(grouped)
    for record in records:
        keys.update(record["dimensions"])
    dimensions = sorted(
        {key.split("/", 1)[0] for key in keys},
        key=lambda value: DIMENSION_ORDER.get(value, 99),
    )
    dimension_index = {dimension: index for index, dimension in enumerate(dimensions, start=1)}
    lines = ["## 4. 分维度指标明细", ""]
    current_dimension = ""
    for key in sorted(keys, key=_dimension_sort_key):
        dimension = key.split("/", 1)[0]
        if dimension != current_dimension:
            current_dimension = dimension
            lines.extend(
                [
                    f"### 4.{dimension_index[dimension]} {dimension} {DIMENSION_NAMES.get(dimension, dimension)}",
                    "",
                ]
            )
        lines.extend([f"#### {key} {SUBDIMENSION_NAMES.get(key, '')}".rstrip(), ""])
        covered = [record for record in records if key in record["dimensions"]]
        dimension_metrics = grouped.get(key, [])
        if dimension_metrics:
            lines.extend(
                _table(
                    ["指标", "类型", "口径", "结果", "适用", "结论"],
                    [_metric_row(spec, run, records) for spec in dimension_metrics],
                )
            )
            lines.append("")
        if covered and not dimension_metrics:
            lines.extend(_derived_table(covered))
            lines.append("")
        if not dimension_metrics and not covered:
            lines.extend(["无可用数据。", ""])
    return lines


def _classification_details(metrics: tuple[MetricSpec, ...], run: dict[str, dict[str, Any]]) -> list[str]:
    """本轮不配置分类指标；保留章节并明确说明。"""
    return [
        "## 5. 分类指标明细",
        "",
        "本次实验未配置分类指标。意图前检索的终态与检索决策使用逐样本准确率；知识采用使用 Recall/Precision/F1。N/A 不会被写成 0 分。",
        "",
    ]


def _task_summary(records: list[dict[str, Any]]) -> list[str]:
    """按任务分组汇总，避免把逐样本明细直接倒进报告。"""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[str(record["metadata"].get("task") or "未标注")].append(record)
    rows: list[list[str]] = []
    for task in sorted(grouped):
        group = grouped[task]
        execution, _, _ = _rate_counts(group, "execution_ok")
        decision, _, decision_denominator = _rate_counts(group, "retrieval_decision_correct", "retrieval_decision_applicable")
        status, _, status_denominator = _rate_counts(group, "final_status_correct", "final_status_applicable")
        recall, recall_count = _mean_value(group, "knowledge_recall")
        source, source_count = _mean_value(group, "knowledge_source_rate")
        tools = [_tool_calls(record) for record in group if _eval_number(record, "tool_call_count") is not None]
        issues = Counter(tag for record in group for tag in _issue_tags(record))
        issue_text = "；".join(f"{tag} {count}" for tag, count in issues.most_common(3)) or "—"
        rows.append(
            [
                task,
                str(len(group)),
                _rate(execution),
                f"{_rate(decision)}（{decision_denominator}）",
                f"{_rate(status)}（{status_denominator}）",
                _mean_text(recall, recall_count) if recall_count else "—",
                _mean_text(source, source_count) if source_count else "—",
                f"{sum(tools) / len(tools):.2f}" if tools else "—",
                issue_text,
            ]
        )
    return [
        "## 6. 任务 / 场景汇总",
        "",
        "知识 Recall 与来源适用率为逐样本值的算术平均；“（N）”表示该列的有效样本数。",
        "",
        *_table(
            [
                "任务",
                "样本数",
                "执行成功率",
                "检索决策准确率",
                "终态正确率",
                "知识 Recall 均值",
                "来源适用率均值",
                "平均工具调用",
                "主要问题",
            ],
            rows,
        ),
        "",
    ]


def _attention_samples(records: list[dict[str, Any]]) -> list[str]:
    """列出失败和需要人工复核的样本，不输出查询、Gold 或轨迹。"""
    attention = [record for record in records if _issue_tags(record)]
    order = [
        "执行失败",
        "漏检索",
        "提前发布",
        "过度检索",
        "超出预算",
        "终态错误",
        "知识遗漏",
        "来源不足",
        "Judge 错误",
    ]

    def priority(record: dict[str, Any]) -> tuple[int, str]:
        tags = _issue_tags(record)
        return (
            min(
                (order.index(tag) for tag in tags if tag in order),
                default=99,
            ),
            str(record.get("dataset_item_id") or ""),
        )

    attention.sort(key=priority)
    lines = ["## 7. 失败与关注样本", ""]
    if not attention:
        return [*lines, "没有发现执行失败、检索违规或 Judge 错误的样本。", ""]
    rows: list[list[str]] = []
    for record in attention[:60]:
        dimensions = record["dimensions"][:2]
        recall = _knowledge_recall(record)
        rows.append(
            [
                f"`{record.get('dataset_item_id')}`",
                str(record["metadata"].get("task") or "未标注"),
                "、".join(dimensions) if dimensions else "—",
                _issue_text(record),
                str(_tool_calls(record)),
                "—" if recall is None else _rate(recall),
            ]
        )
    lines.extend(
        _table(
            ["样本 ID", "任务", "评测维度", "现象", "工具调用", "知识 Recall"],
            rows,
        )
    )
    if len(attention) > 60:
        lines.extend(
            [
                "",
                f"另有 {len(attention) - 60} 个关注样本未列出；完整证据见 `cases.jsonl`。",
            ]
        )
    return [*lines, ""]


def _recommendations(records: list[dict[str, Any]], run: dict[str, dict[str, Any]]) -> list[str]:
    """根据实际结果给出建议，不引入外部知识。"""
    recommendations: list[str] = []
    misses = [record for record in records if record.get("expected_mode") == "must" and _retrieval_calls(record) == 0 and record.get("status") == "ok"]
    if misses:
        recommendations.append(f"{len(misses)} 个 must 样本没有调用任何检索工具；先检查工具注册、路由提示词和“先检索再发布标签”的流程约束，而不是只调高检索预算。")
    early_handoffs = [record for record in records if _eval_number(record, "early_handoff") == 1.0]
    if early_handoffs:
        recommendations.append(f"{len(early_handoffs)} 个 must 样本在取得必要业务证据前就发布了意图标签；发布是评测截断点，应把检索与来源核验前移到发布动作之前，或先交接知识再发布。")
    overs = [record for record in records if record.get("expected_mode") == "must_not" and _retrieval_calls(record) > 0]
    if overs:
        recommendations.append(f"{len(overs)} 个 must_not 样本出现过度检索；检查多轮历史复用和“无需检索”判定，避免把已确认知识重复取证。")
    status_errors = [record for record in records if _eval_number(record, "final_status_correct") == 0.0]
    if status_errors:
        recommendations.append(f"{len(status_errors)} 个样本终态不在允许集合内；优先复核应澄清、应拒绝和应就绪三类边界，不要只统计状态名是否出现。")
    recall, recall_count = _mean_value(records, "knowledge_recall")
    if recall_count and recall is not None and recall < 0.95:
        recommendations.append("必要知识 Recall 未达 95%；按任务切片检查遗漏的知识类型（概念、指标、统计单位、适用范围），并核对来源是否在交接前可见。")
    source, source_count = _mean_value(records, "knowledge_source_rate")
    if source_count and source is not None and source < 0.95:
        recommendations.append("来源适用率未达 95%；检查交接是否给出可定位的文件/行号/表字段，以及来源范围是否与数据集要求一致。")
    budget_violations = sum(1 for record in records if _eval_number(record, "tool_budget_ok") == 0.0)
    if budget_violations:
        recommendations.append(f"{budget_violations} 个样本超出工具预算；区分必要补检与重复查询，并复核 `max_tool_calls` 是否与任务难度匹配。")
    judge_errors = sum(1 for record in records if _eval_number(record, "judge_error") == 1.0)
    if judge_errors:
        recommendations.append(f"{judge_errors} 个样本 Judge 失败；这些样本不应计入知识质量结论，先修复 Judge 连接或输出格式再复测。")
    p95 = _run_value(run, "p95_elapsed_seconds")
    if p95 is not None and p95 > 60:
        recommendations.append(f"P95 耗时 {p95:.2f} 秒，建议结合并发与超时设置评估长尾样本，避免生产侧超时被误判为检索能力失败。")
    return recommendations or ["本轮未发现需要优先处理的异常，继续扩大样本或变更单一变量复测。"]


def _headline(records: list[dict[str, Any]], run: dict[str, dict[str, Any]]) -> list[str]:
    """生成结论区的主要发现。"""
    bullets: list[str] = []
    execution, numerator, denominator = _rate_counts(records, "execution_ok")
    bullets.append(f"执行稳定性 {_rate(execution)}（{numerator}/{denominator}）。")
    decision, numerator, denominator = _rate_counts(records, "retrieval_decision_correct", "retrieval_decision_applicable")
    bullets.append(f"检索决策准确率 {_rate(decision)}（{numerator}/{denominator}）。")
    early, early_numerator, early_denominator = _rate_counts(records, "early_handoff", "early_handoff_applicable")
    if early_denominator:
        bullets.append(f"提前交接率 {_rate(early)}（{early_numerator}/{early_denominator}）：必要知识取得前已发布标签。")
    status, numerator, denominator = _rate_counts(records, "final_status_correct", "final_status_applicable")
    bullets.append(f"终态正确率 {_rate(status)}（{numerator}/{denominator}）。")
    recall, recall_count = _mean_value(records, "knowledge_recall")
    source, source_count = _mean_value(records, "knowledge_source_rate")
    if recall_count or source_count:
        bullets.append(f"知识质量：Recall {_mean_text(recall, recall_count)}，来源适用率 {_mean_text(source, source_count)}；Recall 只计入有可见有效来源的必要知识。")
    negatives = [record for record in records if record.get("expected_mode") == "must_not"]
    violations = [record for record in negatives if _retrieval_calls(record) > 0]
    if negatives:
        bullets.append(f"must_not 过度检索 {len(violations)}/{len(negatives)}；任何负例检索都需要单独归因。")
    usage = _stats(_source_values(records, "usage.total_tokens"))
    elapsed = _stats(_source_values(records, "output.elapsed_seconds"))
    if usage or elapsed:
        parts = []
        if usage:
            parts.append(f"平均 {usage['mean']:,.0f} tokens")
        if elapsed:
            parts.append(f"P95 {elapsed['p95']:.2f} 秒")
        bullets.append("成本与延迟：" + "，".join(parts) + "。")
    return bullets


def _notes(
    manifest: dict[str, Any],
    metrics: tuple[MetricSpec, ...],
    records: list[dict[str, Any]],
    run: dict[str, dict[str, Any]],
) -> list[str]:
    """写出口径、限制与证据文件。"""
    judge = manifest.get("judge") or {}
    lines = [
        "## 8. 结论与建议",
        "",
        "### 8.1 结论",
        "",
    ]
    lines.extend(f"- {item}" for item in _headline(records, run))
    lines.extend(
        [
            "",
            "### 8.2 建议",
            "",
        ]
    )
    lines.extend(f"- {item}" for item in _recommendations(records, run))
    lines.extend(
        [
            "",
            "### 8.3 口径与限制",
            "",
            "- `trace_coverage=full_messages`：报告使用 Gateway checkpoint 中的原生工具轨迹，可把失败归因到检索调用和终态。",
            "- 报告不包含查询原文、Gold、评分规则、凭据、Cookie、认证头或完整原始轨迹；逐样本证据只保存在 `cases.jsonl`。",
            "- 知识 Recall 的分子只计入“已采用且来源可见有效”的必要知识；采用但无来源不算命中。",
            "- `must_not` 样本只评是否发生检索调用；是否应拒绝由终态指标单独评估。",
        ]
    )
    if judge:
        lines.append(f"- Judge 模型为 `{judge.get('model', '未提供')}`；知识采用、来源适用和交接质量依赖该模型与提示词版本。")
    else:
        lines.append("- Judge 未启用；知识质量指标不参与本轮结论。")
    lines.extend(
        [
            "",
            "## 9. 证据文件",
            "",
            "- `cases.jsonl`：逐样本状态、终态、工具调用次数、评分和耗时。",
            "- `metrics.json`：运行级评分原始值。",
            "- `manifest.json`：数据集版本、Harness、Judge、框架版本和实验链接。",
        ]
    )
    return lines


def render_report(
    *,
    manifest: dict[str, Any],
    counts: dict[str, int],
    run_evaluations: list[dict[str, Any]],
    metrics: tuple[MetricSpec, ...],
    items: list[dict[str, Any]],
    metadata_by_id: dict[str, dict[str, Any]],
    expected_modes_by_id: dict[str, str],
) -> str:
    """渲染完整的 Markdown 评测报告。

    Args:
        manifest: 实验版本与配置。
        counts: 样本、评分、失败和缺失数量。
        run_evaluations: 运行级评分列表，元素含 ``name``、``value``、``comment``。
        metrics: 本次启用的指标定义，用来按维度分组。
        items: 已序列化的逐样本结果。
        metadata_by_id: DatasetItem ID 到数据集元数据的映射。
        expected_modes_by_id: DatasetItem ID 到 ``must`` / ``may`` / ``must_not`` 的映射。

    Returns:
        Markdown 正文；不包含查询、Gold 或原始轨迹。
    """
    records = _records(items, metadata_by_id, expected_modes_by_id)
    run = {evaluation.get("name"): evaluation for evaluation in run_evaluations if isinstance(evaluation, dict)}
    lines = [
        f"# {manifest.get('experiment') or '意图前业务检索'} 评测报告",
        "",
        "> 本报告由确定性脚本按五大评测维度生成；数值来自 Gateway 生产输出和 Langfuse 运行级评分，不使用 LLM 二次改写。",
        "",
    ]
    lines.extend(_overview(manifest, counts))
    lines.extend(_conclusions(records, run))
    lines.extend(_dimension_summary(metrics, run, records))
    lines.extend(_dimension_details(metrics, run, records))
    lines.extend(_classification_details(metrics, run))
    lines.extend(_task_summary(records))
    lines.extend(_attention_samples(records))
    lines.extend(_notes(manifest, metrics, records, run))
    return "\n".join(lines) + "\n"
