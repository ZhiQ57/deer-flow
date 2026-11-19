"""DataAgent 意图评测的逐样本评估器。

评分只读取 Gateway task 输出中的生产证据（ToolMessage、artifact 和 run
状态），不重新执行 Agent，也不把 Gold 发送给被测服务。
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
from evals.task.process.intent_evals.scripts.metrics import (
    extract_slots,
    rule_slot_counts,
)
from evals.task.process.intent_evals.scripts.utils.evals_utils import content_text
from langfuse import Evaluation

PUBLISH_TOOL_NAME = "publish_intent_labels"
ALLOWED_NEXT_STEPS = {"wait_for_user", "auto_continue"}
_JUDGE_TIMEOUT_SECONDS = 60.0


def load_gold_output(
    expected_output: Any, target: str = PUBLISH_TOOL_NAME
) -> dict[str, Any] | None:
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


def _slot_inputs(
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
    if not isinstance(gold_arguments, dict) or not isinstance(
        gold_arguments.get("labels"), dict
    ):
        return None, None, "gold_missing"

    labels = output.get("published_labels")
    if not isinstance(labels, dict):
        labels = {}
    return extract_slots(gold_arguments["labels"]), extract_slots(labels), None


def _slot_metric_evaluations(
    *,
    prefix: str,
    exact_match_prefix: str,
    tp: int,
    fp: int,
    fn: int,
) -> list[Evaluation]:
    """构造 Slot 的 TP/FP/FN、F1 和完全匹配评分。

    Args:
        prefix: ``rule_slot`` 或 ``slot``。
        exact_match_prefix: ``rule_intent_exact_match`` 或 ``intent_exact_match``。
        tp: 一对一匹配数。
        fp: 未被匹配的预测槽位数。
        fn: 未被匹配的 Gold 槽位数。

    Returns:
        评分列表。
    """
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    exact_match = 1.0 if fp == 0 and fn == 0 else 0.0
    return [
        Evaluation(name=f"{prefix}_applicable", value=1.0),
        Evaluation(name=f"{prefix}_tp", value=float(tp)),
        Evaluation(name=f"{prefix}_fp", value=float(fp)),
        Evaluation(name=f"{prefix}_fn", value=float(fn)),
        Evaluation(name=f"{prefix}_f1", value=f1, comment=f"TP={tp}, FP={fp}, FN={fn}"),
        Evaluation(name=f"{exact_match_prefix}_applicable", value=1.0),
        Evaluation(
            name=exact_match_prefix,
            value=exact_match,
            comment=f"TP={tp}, FP={fp}, FN={fn}",
        ),
    ]


def parse_judge_matches(
    raw: str,
    gold_slots: list[dict[str, str]],
    predicted_slots: list[dict[str, str]],
) -> list[dict[str, Any]]:
    """解析 Judge JSON，拒绝越界、重复和跨类别匹配。

    Args:
        raw: Judge 返回的原始文本。
        gold_slots: Gold 槽位列表。
        predicted_slots: 预测槽位列表。

    Returns:
        校验后的匹配列表。

    Raises:
        ValueError: 返回内容不是合法 JSON，或匹配索引越界、重复、跨类别。
    """
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Judge 未返回 JSON 对象")
    data = json.loads(raw[start : end + 1])
    matches = data.get("matches") if isinstance(data, dict) else None
    if not isinstance(matches, list):
        raise ValueError("Judge JSON 缺少 matches 数组")

    seen_gold: set[int] = set()
    seen_predicted: set[int] = set()
    result: list[dict[str, Any]] = []
    for match in matches:
        if not isinstance(match, dict):
            raise ValueError("matches 项必须是对象")
        gold_index = match.get("gold")
        predicted_index = match.get("predicted", match.get("pred"))
        if (
            isinstance(gold_index, bool)
            or isinstance(predicted_index, bool)
            or not isinstance(gold_index, int)
            or not isinstance(predicted_index, int)
        ):
            raise ValueError("matches 索引必须是整数")
        if not 0 <= gold_index < len(gold_slots) or not 0 <= predicted_index < len(
            predicted_slots
        ):
            raise ValueError("matches 索引越界")
        if gold_index in seen_gold or predicted_index in seen_predicted:
            raise ValueError("matches 存在重复索引")
        if (
            gold_slots[gold_index]["category"]
            != predicted_slots[predicted_index]["category"]
        ):
            raise ValueError("matches 不允许跨类别匹配")
        seen_gold.add(gold_index)
        seen_predicted.add(predicted_index)
        result.append(
            {
                "gold": gold_index,
                "predicted": predicted_index,
                "reason": str(match.get("reason") or ""),
            }
        )
    return result


def _invoke_judge(judge: dict[str, str], system_prompt: str, user_prompt: str) -> str:
    """通过 OpenAI 兼容 HTTP 接口调用独立 Judge。

    Args:
        judge: 含 ``base_url``、``api_key``、``model`` 的配置。
        system_prompt: Judge 系统提示词。
        user_prompt: 待匹配的 Gold 和预测槽位。

    Returns:
        Judge 的文本响应。

    Raises:
        RuntimeError: HTTP 请求失败或响应缺少文本内容。
    """
    url = f"{judge['base_url'].rstrip('/')}/chat/completions"
    payload = {
        "model": judge["model"],
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0,
    }
    try:
        response = httpx.post(
            url,
            headers={"Authorization": f"Bearer {judge['api_key']}"},
            json=payload,
            timeout=_JUDGE_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Judge HTTP 请求失败：{exc}") from exc
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Judge 响应缺少 choices[0].message.content") from exc
    return content_text(content)


def judge_slot_matches(
    gold_slots: list[dict[str, str]],
    predicted_slots: list[dict[str, str]],
    *,
    judge: dict[str, str],
    system_prompt: str,
) -> list[dict[str, Any]]:
    """调用独立 Judge 做同类别、一对一的语义匹配。

    Args:
        gold_slots: Gold 槽位列表。
        predicted_slots: 预测槽位列表。
        judge: Judge 配置。
        system_prompt: 来自配置文件的 Judge 系统提示词。

    Returns:
        校验后的匹配列表。

    Raises:
        ValueError: Judge 返回内容不可解析。
        RuntimeError: Judge HTTP 调用失败。
    """
    gold_payload = [{"index": index, **slot} for index, slot in enumerate(gold_slots)]
    predicted_payload = [
        {"index": index, **slot} for index, slot in enumerate(predicted_slots)
    ]
    user_prompt = (
        "Gold 槽位：\n"
        + json.dumps(gold_payload, ensure_ascii=False)
        + "\n\nPredicted 槽位：\n"
        + json.dumps(predicted_payload, ensure_ascii=False)
    )
    raw = _invoke_judge(judge, system_prompt, user_prompt)
    return parse_judge_matches(raw, gold_slots, predicted_slots)


def execution_status_evaluator(*, output: Any, **kwargs: Any) -> list[Evaluation]:
    """记录样本是否由 Gateway 正常执行完成。

    Args:
        output: Gateway task 输出。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        ``execution_ok`` 评分。
    """
    output = output if isinstance(output, dict) else {}
    status = output.get("status", "error")
    outcome = output.get("outcome", "unknown")
    error = output.get("error")
    comment = f"status={status}, outcome={outcome}"
    if error:
        comment += f"; error={error}"
    return [
        Evaluation(
            name="execution_ok", value=1.0 if status == "ok" else 0.0, comment=comment
        )
    ]


def publish_call_evaluator(
    *, output: Any, expected_output: Any, **kwargs: Any
) -> list[Evaluation]:
    """评估 must 样本是否成功发布、must_not 样本是否未调用发布工具。

    Args:
        output: Gateway task 输出。
        expected_output: DatasetItem 的 ``expected_output``。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        ``publish_call_applicable`` 和 ``publish_call_correct`` 评分。
    """
    expectation = load_gold_output(expected_output)
    if expectation is None or expectation.get("mode") not in {"must", "must_not"}:
        return [
            Evaluation(
                name="publish_call_applicable",
                value=0.0,
                comment="无 must/must_not 期望",
            )
        ]

    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return [
            Evaluation(
                name="publish_call_applicable",
                value=0.0,
                comment="执行失败，无法判断发布行为",
            )
        ]

    attempts = output.get("publish_attempts") or []
    if expectation.get("mode") == "must":
        actual = any(attempt.get("status") == "success" for attempt in attempts)
    else:
        actual = bool(attempts)
    expected = expectation.get("mode") == "must"
    return [
        Evaluation(name="publish_call_applicable", value=1.0),
        Evaluation(
            name="publish_call_correct",
            value=1.0 if actual == expected else 0.0,
            comment=f"expected_publish={expected}, actual_publish={actual}",
        ),
    ]


def publish_process_evaluator(
    *, output: Any, expected_output: Any, **kwargs: Any
) -> list[Evaluation]:
    """评估发布次数：must 只发布一次，must_not 不应调用。

    Args:
        output: Gateway task 输出。
        expected_output: DatasetItem 的 ``expected_output``。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        发布次数与过程合规评分。
    """
    expectation = load_gold_output(expected_output)
    if expectation is None or expectation.get("mode") not in {"must", "must_not"}:
        return []

    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return [
            Evaluation(
                name="publish_process_applicable",
                value=0.0,
                comment="执行失败，无法判断发布次数",
            )
        ]

    attempts = output.get("publish_attempts") or []
    successes = sum(1 for attempt in attempts if attempt.get("status") == "success")
    expected_count = 1 if expectation.get("mode") == "must" else 0
    return [
        Evaluation(name="publish_process_applicable", value=1.0),
        Evaluation(name="publish_attempt_count", value=float(len(attempts))),
        Evaluation(name="publish_success_count", value=float(successes)),
        Evaluation(
            name="publish_process_ok",
            value=1.0 if len(attempts) == expected_count else 0.0,
            comment=f"expected_count={expected_count}, actual_count={len(attempts)}",
        ),
    ]


def arguments_evaluator(
    *, output: Any, expected_output: Any, metadata: Any, **kwargs: Any
) -> list[Evaluation]:
    """评估最终发布是否被生产工具接受，以及 ``next_step`` 是否符合规则。

    参数合法性以 Gateway 中 DataAgent middleware 的真实校验结果为准：
    只有 ``status=success`` 且带 artifact 的 ToolMessage 才算通过。

    Args:
        output: Gateway task 输出。
        expected_output: DatasetItem 的 ``expected_output``。
        metadata: DatasetItem 的 ``metadata``。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        参数有效性与 ``next_step`` 评分。
    """
    expectation = load_gold_output(expected_output)
    if expectation is None or expectation.get("mode") != "must":
        return []

    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return [
            Evaluation(
                name="arguments_schema_valid_applicable",
                value=0.0,
                comment="执行失败，未获得参数",
            )
        ]

    attempts = output.get("publish_attempts") or []
    last = attempts[-1] if attempts else None
    valid = bool(last and last.get("status") == "success")
    if not attempts:
        schema_comment = "未调用发布工具"
    elif valid:
        schema_comment = "生产工具已接受最终发布参数"
    else:
        schema_comment = str((last or {}).get("error") or "最终发布未被生产工具接受")[
            :300
        ]

    actual_next_step = (last or {}).get("next_step") if valid else None
    eval_rules = (
        (metadata or {}).get("eval_rules") if isinstance(metadata, dict) else None
    )
    next_step_rule = (
        (eval_rules or {}).get("next_step_match", "schema_only")
        if isinstance(eval_rules, dict)
        else "schema_only"
    )
    if next_step_rule == "exact":
        expected_next_step = (expectation.get("arguments") or {}).get("next_step")
        next_step_ok = actual_next_step == expected_next_step
        next_step_comment = (
            f"exact: expected={expected_next_step}, actual={actual_next_step}"
        )
    else:
        next_step_ok = actual_next_step in ALLOWED_NEXT_STEPS
        next_step_comment = f"schema_only: actual={actual_next_step}"

    return [
        Evaluation(name="arguments_schema_valid_applicable", value=1.0),
        Evaluation(
            name="arguments_schema_valid",
            value=1.0 if valid else 0.0,
            comment=schema_comment,
        ),
        Evaluation(
            name="next_step_correct",
            value=1.0 if next_step_ok else 0.0,
            comment=next_step_comment,
        ),
    ]


def clarification_evaluator(*, output: Any, **kwargs: Any) -> list[Evaluation]:
    """记录澄清请求数量和脚本化回复是否覆盖。

    Args:
        output: Gateway task 输出。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        澄清次数与未覆盖澄清评分；执行失败时不产生该维度。
    """
    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return []
    clarifications = output.get("clarifications") or []
    return [
        Evaluation(name="clarification_count", value=float(len(clarifications))),
        Evaluation(
            name="unexpected_question",
            value=1.0 if output.get("unexpected_question") else 0.0,
            comment="数据集没有可用脚本化回复"
            if output.get("unexpected_question")
            else "澄清均有脚本化回复",
        ),
    ]


def rule_slot_evaluator(
    *, output: Any, expected_output: Any, **kwargs: Any
) -> list[Evaluation]:
    """用规范化文本做规则 Slot 评分。

    未发布标签时预测槽位为空，Gold 槽位全部计入 FN；不会把缺失预测
    从分母中移除。

    Args:
        output: Gateway task 输出。
        expected_output: DatasetItem 的 ``expected_output``。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        规则 Slot 的 TP/FP/FN、F1 和完全匹配评分。
    """
    gold_slots, predicted_slots, reason = _slot_inputs(output, expected_output)
    if reason == "no_expectation":
        return []
    if reason is not None or gold_slots is None or predicted_slots is None:
        return [
            Evaluation(
                name="rule_slot_applicable", value=0.0, comment=reason or "无可用槽位"
            )
        ]

    tp, fp, fn = rule_slot_counts(gold_slots, predicted_slots)
    return _slot_metric_evaluations(
        prefix="rule_slot",
        exact_match_prefix="rule_intent_exact_match",
        tp=tp,
        fp=fp,
        fn=fn,
    )


def judge_slot_evaluator(
    *,
    output: Any,
    expected_output: Any,
    judge: dict[str, str] | None = None,
    system_prompt: str | None = None,
    **kwargs: Any,
) -> list[Evaluation]:
    """用独立 LLM Judge 做同类别、一对一的业务语义 Slot 评分。

    预测为空时不需要调用 Judge，直接按 Gold FN 计分；Judge 未配置或
    失败时上报 ``judge_slot_applicable=0`` 和 ``judge_error=1``，不会
    把未评分样本伪装成 0 分或满分。

    Args:
        output: Gateway task 输出。
        expected_output: DatasetItem 的 ``expected_output``。
        judge: 含 ``base_url``、``api_key``、``model`` 的 Judge 配置。
        system_prompt: 来自配置文件的 Judge 系统提示词。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        语义 Slot 评分和 Judge 可用性评分。
    """
    gold_slots, predicted_slots, reason = _slot_inputs(output, expected_output)
    if reason == "no_expectation":
        return []
    if reason is not None or gold_slots is None or predicted_slots is None:
        return [
            Evaluation(
                name="judge_slot_applicable", value=0.0, comment=reason or "无可用槽位"
            )
        ]

    if not predicted_slots:
        return [
            Evaluation(
                name="judge_slot_applicable",
                value=1.0,
                comment="预测为空，按全部 FN 计分",
            ),
            Evaluation(name="judge_error", value=0.0),
            *_slot_metric_evaluations(
                prefix="slot",
                exact_match_prefix="intent_exact_match",
                tp=0,
                fp=0,
                fn=len(gold_slots),
            ),
        ]

    if judge is None:
        return [
            Evaluation(name="judge_slot_applicable", value=0.0, comment="Judge 未配置"),
            Evaluation(name="judge_error", value=1.0, comment="Judge 未配置"),
        ]
    if not system_prompt:
        return [
            Evaluation(
                name="judge_slot_applicable",
                value=0.0,
                comment="Judge prompt 未配置",
            ),
            Evaluation(
                name="judge_error",
                value=1.0,
                comment="Judge prompt 未配置",
            ),
        ]

    try:
        matches = judge_slot_matches(
            gold_slots, predicted_slots, judge=judge, system_prompt=system_prompt
        )
    except Exception as exc:  # noqa: BLE001 - Judge 失败必须显式上报
        return [
            Evaluation(
                name="judge_slot_applicable",
                value=0.0,
                comment=f"Judge 失败：{type(exc).__name__}: {exc}"[:300],
            ),
            Evaluation(
                name="judge_error",
                value=1.0,
                comment=f"{type(exc).__name__}: {exc}"[:300],
            ),
        ]

    tp = len(matches)
    fp = len(predicted_slots) - tp
    fn = len(gold_slots) - tp
    return [
        Evaluation(name="judge_slot_applicable", value=1.0),
        Evaluation(name="judge_error", value=0.0),
        *_slot_metric_evaluations(
            prefix="slot",
            exact_match_prefix="intent_exact_match",
            tp=tp,
            fp=fp,
            fn=fn,
        ),
    ]


@dataclass(frozen=True)
class EvaluatorSpec:
    """评估器注册项。

    ``emits`` 列出可能产生的评分名，``requires`` 列出运行时依赖；
    配置加载器据此检查指标引用的评分是否存在。
    """

    func: Callable[..., list[Evaluation]]
    emits: tuple[str, ...]
    requires: tuple[str, ...] = ()


EVALUATOR_REGISTRY: dict[str, EvaluatorSpec] = {
    "execution_status": EvaluatorSpec(
        func=execution_status_evaluator,
        emits=("execution_ok",),
    ),
    "publish_call": EvaluatorSpec(
        func=publish_call_evaluator,
        emits=("publish_call_applicable", "publish_call_correct"),
    ),
    "publish_process": EvaluatorSpec(
        func=publish_process_evaluator,
        emits=(
            "publish_process_applicable",
            "publish_attempt_count",
            "publish_success_count",
            "publish_process_ok",
        ),
    ),
    "arguments": EvaluatorSpec(
        func=arguments_evaluator,
        emits=(
            "arguments_schema_valid_applicable",
            "arguments_schema_valid",
            "next_step_correct",
        ),
    ),
    "clarification": EvaluatorSpec(
        func=clarification_evaluator,
        emits=("clarification_count", "unexpected_question"),
    ),
    "rule_slot": EvaluatorSpec(
        func=rule_slot_evaluator,
        emits=(
            "rule_slot_applicable",
            "rule_slot_tp",
            "rule_slot_fp",
            "rule_slot_fn",
            "rule_slot_f1",
            "rule_intent_exact_match_applicable",
            "rule_intent_exact_match",
        ),
    ),
    "judge_slot": EvaluatorSpec(
        func=judge_slot_evaluator,
        emits=(
            "judge_slot_applicable",
            "judge_error",
            "slot_applicable",
            "slot_tp",
            "slot_fp",
            "slot_fn",
            "slot_f1",
            "intent_exact_match_applicable",
            "intent_exact_match",
        ),
        requires=("judge",),
    ),
}
