"""DataAgent 意图前检索评测的逐样本评估器。

评分只读取 Gateway task 输出中的生产证据（工具调用、ToolMessage、发布
artifact 和 run 状态），不重新执行 Agent，也不把 Gold 发送给被测服务。
概念等价、来源适用和交接质量由独立 Judge 判断；规则评估器只使用可观测
的调用与状态。
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
from evals.task.process.query_retrieval_before_intent_evals.scripts.metrics import (
    load_eval_rules,
    load_trajectory,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.utils.evals_utils import (
    content_text,
)
from langfuse import Evaluation

PUBLISH_TOOL_NAME = "publish_intent_labels"
CLARIFICATION_TOOL_NAME = "ask_clarification"
FINAL_STATUSES = frozenset(
    {
        "ready_for_intent",
        "needs_clarification",
        "insufficient_evidence",
        "refused",
        "agent_failed",
    }
)
_JUDGE_TIMEOUT_SECONDS = 120.0
_MAX_RESULT_EXCERPT_CHARS = 700
_MAX_JUDGE_EVIDENCE_CHARS = 16_000


def _is_number(value: Any) -> bool:
    """判断值是否可以参与数值计算。"""
    return isinstance(value, int | float) and not isinstance(value, bool)


def _float(value: Any, default: float = 0.0) -> float:
    """把评分或输出字段转成浮点数。"""
    return float(value) if _is_number(value) else default


def _mode(rules: dict[str, Any] | None) -> str | None:
    """读取 ``must`` / ``may`` / ``must_not``。"""
    if not isinstance(rules, dict):
        return None
    mode = rules.get("mode")
    return mode if mode in {"must", "may", "must_not"} else None


def _allowed_statuses(rules: dict[str, Any] | None) -> set[str]:
    """读取 ``eval_rules.allowed_final_statuses``。"""
    if not isinstance(rules, dict):
        return set()
    statuses = rules.get("allowed_final_statuses")
    if not isinstance(statuses, list):
        return set()
    return {str(status) for status in statuses if str(status) in FINAL_STATUSES}


def _gold_status(expected_output: Any) -> str | None:
    """读取 Gold 轨迹终态。"""
    trajectory = load_trajectory(expected_output)
    if not isinstance(trajectory, dict):
        return None
    status = trajectory.get("final_status")
    return str(status) if status in FINAL_STATUSES else None


def _required_knowledge(rules: dict[str, Any] | None) -> list[dict[str, Any]]:
    """读取必要知识列表。"""
    if not isinstance(rules, dict):
        return []
    required = rules.get("required_knowledge")
    if not isinstance(required, list):
        return []
    return [item for item in required if isinstance(item, dict)]


def _relevant_knowledge(rules: dict[str, Any] | None) -> list[dict[str, Any]]:
    """读取允许的辅助知识列表。"""
    if not isinstance(rules, dict):
        return []
    relevant = rules.get("relevant_knowledge")
    if not isinstance(relevant, list):
        return []
    return [item for item in relevant if isinstance(item, dict)]


def _source_requirements(rules: dict[str, Any] | None) -> list[dict[str, Any]]:
    """读取来源要求。"""
    if not isinstance(rules, dict):
        return []
    requirements = rules.get("source_requirements")
    if not isinstance(requirements, list):
        return []
    return [item for item in requirements if isinstance(item, dict)]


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
            name="execution_ok",
            value=1.0 if status == "ok" else 0.0,
            comment=comment,
        )
    ]


def retrieval_decision_evaluator(*, output: Any, metadata: Any, **kwargs: Any) -> list[Evaluation]:
    """评估 must 样本是否检索、must_not 样本是否未检索。

    ``may`` 只单独分析必要性和成本，不进入准确率分母。

    Args:
        output: Gateway task 输出。
        metadata: DatasetItem 的 ``metadata``，读取 ``eval_rules.mode``。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        检索决策、漏检索和过度检索评分。
    """
    rules = load_eval_rules(metadata)
    mode = _mode(rules)
    if mode is None:
        return [
            Evaluation(
                name="retrieval_decision_applicable",
                value=0.0,
                comment="无 must/must_not/may 期望",
            )
        ]

    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return [
            Evaluation(
                name="retrieval_decision_applicable",
                value=0.0,
                comment="执行失败，无法判断检索行为",
            )
        ]
    if mode == "may":
        return [
            Evaluation(
                name="retrieval_decision_applicable",
                value=0.0,
                comment="mode=may 单独分析，不进入决策准确率",
            ),
            Evaluation(
                name="retrieval_called",
                value=1.0 if _float(output.get("retrieval_tool_call_count")) > 0 else 0.0,
            ),
        ]

    called = _float(output.get("retrieval_tool_call_count")) > 0
    expected = mode == "must"
    scores = [
        Evaluation(name="retrieval_decision_applicable", value=1.0),
        Evaluation(name="retrieval_called", value=1.0 if called else 0.0),
        Evaluation(name="retrieval_expected", value=1.0 if expected else 0.0),
        Evaluation(
            name="retrieval_decision_correct",
            value=1.0 if called == expected else 0.0,
            comment=f"expected_retrieval={expected}, actual_retrieval={called}",
        ),
    ]
    if mode == "must":
        scores.extend(
            [
                Evaluation(name="retrieval_must_applicable", value=1.0),
                Evaluation(
                    name="retrieval_miss",
                    value=1.0 if not called else 0.0,
                    comment="应检索但未调用任何检索工具",
                ),
            ]
        )
    else:
        scores.extend(
            [
                Evaluation(name="retrieval_must_not_applicable", value=1.0),
                Evaluation(
                    name="retrieval_over",
                    value=1.0 if called else 0.0,
                    comment="不应检索但调用了检索工具",
                ),
            ]
        )
    return scores


def early_handoff_evaluator(*, output: Any, metadata: Any, **kwargs: Any) -> list[Evaluation]:
    """评估 must 样本是否在取得业务证据前就发布了标签。

    发布是评测截断点；``retrieval_before_first_publish`` 由运行器按实际
    工具调用顺序计算。没有发布不算提前交接（漏检索由决策指标单独统计）。

    Args:
        output: Gateway task 输出。
        metadata: DatasetItem 的 ``metadata``，读取 ``eval_rules.mode``。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        提前交接适用性、标记和首次发布前检索标记。
    """
    rules = load_eval_rules(metadata)
    if _mode(rules) != "must":
        return [
            Evaluation(
                name="early_handoff_applicable",
                value=0.0,
                comment="只对 mode=must 样本统计提前交接",
            )
        ]
    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return [
            Evaluation(
                name="early_handoff_applicable",
                value=0.0,
                comment="执行失败，无法判断发布时序",
            )
        ]
    first_publish_index = output.get("first_publish_index")
    if first_publish_index is None:
        return [
            Evaluation(name="early_handoff_applicable", value=1.0),
            Evaluation(name="early_handoff", value=0.0, comment="未发布标签，不构成提前交接"),
            Evaluation(name="retrieval_before_publish", value=0.0, comment="无发布事件"),
        ]
    before = output.get("retrieval_before_first_publish") is True
    return [
        Evaluation(name="early_handoff_applicable", value=1.0),
        Evaluation(
            name="early_handoff",
            value=0.0 if before else 1.0,
            comment=("发布前已有检索调用" if before else "发布前没有任何检索调用"),
        ),
        Evaluation(
            name="retrieval_before_publish",
            value=1.0 if before else 0.0,
            comment=f"first_publish_index={first_publish_index}",
        ),
    ]


def tool_budget_evaluator(*, output: Any, metadata: Any, **kwargs: Any) -> list[Evaluation]:
    """评估检索工具调用次数是否在数据集预算内。

    预算约束取证成本，只统计检索/读取类工具；发布与澄清工具不计入，
    否则无需检索的样本会因正常发布而被误判为超预算。

    Args:
        output: Gateway task 输出。
        metadata: DatasetItem 的 ``metadata``，读取 ``eval_rules.max_tool_calls``。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        工具调用次数与预算合规评分。
    """
    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return [
            Evaluation(
                name="tool_budget_applicable",
                value=0.0,
                comment="执行失败，无法判断工具预算",
            )
        ]
    eval_rules = (metadata or {}).get("eval_rules") if isinstance(metadata, dict) else None
    max_tool_calls = (eval_rules or {}).get("max_tool_calls") if isinstance(eval_rules, dict) else None
    tool_calls = output.get("tool_calls") or []
    tool_call_count = len(tool_calls) if isinstance(tool_calls, list) else 0
    retrieval_call_count = int(_float(output.get("retrieval_tool_call_count")))
    scores = [
        Evaluation(name="tool_call_count", value=float(tool_call_count)),
        Evaluation(
            name="retrieval_tool_call_count",
            value=float(retrieval_call_count),
        ),
    ]
    if not _is_number(max_tool_calls):
        scores.append(
            Evaluation(
                name="tool_budget_applicable",
                value=0.0,
                comment="数据集未设置 max_tool_calls",
            )
        )
        return scores
    scores.extend(
        [
            Evaluation(name="tool_budget_applicable", value=1.0),
            Evaluation(
                name="tool_budget_ok",
                value=1.0 if retrieval_call_count <= max_tool_calls else 0.0,
                comment=(f"max_tool_calls={max_tool_calls:g}, retrieval_calls={retrieval_call_count}"),
            ),
        ]
    )
    return scores


def final_status_evaluator(*, output: Any, expected_output: Any, metadata: Any, **kwargs: Any) -> list[Evaluation]:
    """评估 Agent 的终态是否落在数据集允许的终态内。

    Args:
        output: Gateway task 输出。
        expected_output: DatasetItem 的 ``expected_output``，读取 Gold 终态。
        metadata: DatasetItem 的 ``metadata``，读取允许终态。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        终态正确性、精确匹配和就绪/拒绝标记。
    """
    rules = load_eval_rules(metadata)
    allowed = _allowed_statuses(rules)
    gold = _gold_status(expected_output)
    if not allowed and gold is None:
        return [
            Evaluation(
                name="final_status_applicable",
                value=0.0,
                comment="无 allowed_final_statuses 或 Gold 终态",
            )
        ]
    output = output if isinstance(output, dict) else {}
    actual = str(output.get("final_status") or "agent_failed")
    if actual not in FINAL_STATUSES:
        actual = "agent_failed"
    expected_set = allowed or ({gold} if gold else set())
    scores = [
        Evaluation(name="final_status_applicable", value=1.0),
        Evaluation(
            name="final_status_correct",
            value=1.0 if actual in expected_set else 0.0,
            comment=f"actual={actual}, allowed={sorted(expected_set)}",
        ),
        Evaluation(
            name="final_status_is_ready",
            value=1.0 if actual == "ready_for_intent" else 0.0,
        ),
        Evaluation(
            name="final_status_is_refused",
            value=1.0 if actual == "refused" else 0.0,
        ),
    ]
    if gold is not None:
        scores.append(
            Evaluation(
                name="final_status_exact_match",
                value=1.0 if actual == gold else 0.0,
                comment=f"gold={gold}, actual={actual}",
            )
        )
    return scores


def clarification_evaluator(*, output: Any, metadata: Any, **kwargs: Any) -> list[Evaluation]:
    """记录澄清请求数量，并区分数据集预期内的澄清。

    Args:
        output: Gateway task 输出。
        metadata: DatasetItem 的 ``metadata``，读取允许终态。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        澄清次数与未预期提问评分；执行失败时不产生该维度。
    """
    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return []
    clarifications = output.get("clarifications") or []
    allowed = _allowed_statuses(load_eval_rules(metadata))
    unexpected = bool(output.get("unexpected_question")) and ("needs_clarification" not in allowed)
    return [
        Evaluation(name="clarification_count", value=float(len(clarifications))),
        Evaluation(
            name="unexpected_question",
            value=1.0 if unexpected else 0.0,
            comment=("出现数据集未预期的澄清提问" if unexpected else "澄清在数据集预期内或没有澄清"),
        ),
    ]


def _judge_evidence(output: dict[str, Any]) -> list[dict[str, Any]]:
    """把工具调用压缩成 Judge 可读的证据摘要。

    只保留工具名、参数、状态和结果摘录；不发送完整原始轨迹，也不发送
    DatasetItem 的 Gold。
    """
    evidence: list[dict[str, Any]] = []
    for call in output.get("tool_calls") or []:
        if not isinstance(call, dict):
            continue
        result = str(call.get("result_text") or "")
        evidence.append(
            {
                "name": call.get("name"),
                "arguments": str(call.get("arguments") or "")[:500],
                "status": call.get("status"),
                "result_excerpt": result[:_MAX_RESULT_EXCERPT_CHARS],
            }
        )
    return evidence


def _handoff_payload(output: dict[str, Any]) -> dict[str, Any]:
    """整理 Agent 交接内容，供 Judge 判断知识采用和来源。"""
    attempts = output.get("publish_attempts") or []
    last = attempts[-1] if attempts else {}
    return {
        "final_answer": str(output.get("final_assistant_text") or ""),
        "assistant_texts": [str(text) for text in (output.get("assistant_texts") or [])[-5:]],
        "publish_summary": str((last or {}).get("summary") or ""),
        "published_labels": (last or {}).get("labels"),
        "final_status": output.get("final_status"),
        "tool_sequence": output.get("tool_sequence") or [],
    }


def parse_knowledge_judgement(raw: str, required_count: int) -> dict[str, Any]:
    """解析 Judge JSON，拒绝越界、重复和自相矛盾的结果。

    Args:
        raw: Judge 返回的原始文本。
        required_count: 必要知识条数。

    Returns:
        校验后的判断字典。

    Raises:
        ValueError: 返回内容不是合法 JSON，或索引、计数、评分越界。
    """
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Judge 未返回 JSON 对象")
    data = json.loads(raw[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("Judge JSON 根节点必须是对象")
    required = data.get("required")
    if not isinstance(required, list):
        raise ValueError("Judge JSON 缺少 required 数组")

    seen: set[int] = set()
    matches: list[dict[str, Any]] = []
    for item in required:
        if not isinstance(item, dict):
            raise ValueError("required 项必须是对象")
        index = item.get("index")
        if isinstance(index, bool) or not isinstance(index, int):
            raise ValueError("required 索引必须是整数")
        if not 0 <= index < required_count:
            raise ValueError("required 索引越界")
        if index in seen:
            raise ValueError("required 存在重复索引")
        adopted = bool(item.get("adopted"))
        sourced = bool(item.get("sourced"))
        if sourced and not adopted:
            raise ValueError("未采用的知识不能标记为有来源")
        seen.add(index)
        matches.append(
            {
                "index": index,
                "adopted": adopted,
                "sourced": sourced,
                "reason": str(item.get("reason") or ""),
            }
        )
    if len(matches) != required_count:
        raise ValueError(f"required 必须覆盖全部 {required_count} 条必要知识，实际 {len(matches)} 条")

    adopted_total = data.get("adopted_total")
    adopted_sourced_total = data.get("adopted_sourced_total")
    if not isinstance(adopted_total, int) or isinstance(adopted_total, bool):
        raise ValueError("adopted_total 必须是整数")
    if not isinstance(adopted_sourced_total, int) or isinstance(adopted_sourced_total, bool):
        raise ValueError("adopted_sourced_total 必须是整数")
    if not 0 <= adopted_sourced_total <= adopted_total:
        raise ValueError("adopted_sourced_total 必须在 0..adopted_total 之间")
    if adopted_total < sum(1 for match in matches if match["adopted"]):
        raise ValueError("adopted_total 小于必要知识采用数")

    unsupported = data.get("unsupported_claims")
    if unsupported is None:
        unsupported = []
    if not isinstance(unsupported, list):
        raise ValueError("unsupported_claims 必须是数组")

    quality = data.get("handoff_quality")
    if isinstance(quality, bool) or not isinstance(quality, int | float):
        raise ValueError("handoff_quality 必须是 1-5 的数值")
    if not 1 <= float(quality) <= 5:
        raise ValueError("handoff_quality 必须在 1..5 之间")

    status = data.get("status_assessment")
    if status is not None and str(status) not in FINAL_STATUSES:
        raise ValueError(f"status_assessment 未知：{status!r}")

    return {
        "matches": matches,
        "adopted_total": adopted_total,
        "adopted_sourced_total": adopted_sourced_total,
        "unsupported_claims": [str(item) for item in unsupported],
        "handoff_quality": float(quality),
        "status_assessment": str(status) if status is not None else None,
        "notes": str(data.get("notes") or ""),
    }


def _invoke_judge(judge: dict[str, str], system_prompt: str, user_prompt: str) -> str:
    """通过 OpenAI 兼容 HTTP 接口调用独立 Judge。

    Args:
        judge: 含 ``base_url``、``api_key``、``model`` 的配置。
        system_prompt: Judge 系统提示词。
        user_prompt: 待判断的必要知识、证据和交接内容。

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


def judge_knowledge(
    required: list[dict[str, Any]],
    relevant: list[dict[str, Any]],
    source_requirements: list[dict[str, Any]],
    output: dict[str, Any],
    *,
    judge: dict[str, str],
    system_prompt: str,
) -> dict[str, Any]:
    """调用独立 Judge 判断必要知识是否被采用且有可见来源。

    Args:
        required: ``eval_rules.required_knowledge``。
        relevant: ``eval_rules.relevant_knowledge``。
        source_requirements: ``eval_rules.source_requirements``。
        output: Gateway task 输出。
        judge: Judge 配置。
        system_prompt: 来自配置文件的 Judge 系统提示词。

    Returns:
        校验后的判断字典。

    Raises:
        ValueError: Judge 返回内容不可解析。
        RuntimeError: Judge HTTP 调用失败。
    """
    required_payload = [
        {
            "index": index,
            "knowledge_id": item.get("knowledge_id"),
            "statement": item.get("statement"),
            "scope": item.get("scope"),
        }
        for index, item in enumerate(required)
    ]
    payload = {
        "required_knowledge": required_payload,
        "relevant_knowledge": relevant,
        "source_requirements": source_requirements,
        "handoff": _handoff_payload(output),
        "tool_evidence": _judge_evidence(output),
    }
    user_prompt = json.dumps(payload, ensure_ascii=False)
    if len(user_prompt) > _MAX_JUDGE_EVIDENCE_CHARS:
        user_prompt = user_prompt[:_MAX_JUDGE_EVIDENCE_CHARS] + "\n…（证据已截断）"
    raw = _invoke_judge(judge, system_prompt, user_prompt)
    return parse_knowledge_judgement(raw, len(required))


def knowledge_evaluator(
    *,
    output: Any,
    metadata: Any,
    judge: dict[str, str] | None = None,
    system_prompt: str | None = None,
    **kwargs: Any,
) -> list[Evaluation]:
    """用独立 LLM Judge 评估必要知识采用、来源和交接质量。

    执行失败时不上报知识分数；Judge 未配置或失败时上报
    ``knowledge_applicable=0`` 和 ``judge_error=1``，不会把未评分样本
    伪装成 0 分或满分。

    Args:
        output: Gateway task 输出。
        metadata: DatasetItem 的 ``metadata``，读取必要知识、辅助知识和来源要求。
        judge: 含 ``base_url``、``api_key``、``model`` 的 Judge 配置。
        system_prompt: 来自配置文件的 Judge 系统提示词。
        **kwargs: Langfuse Item Evaluator 的额外参数。

    Returns:
        知识 Recall/Precision/F1、来源率、无依据采用和交接质量评分。
    """
    rules = load_eval_rules(metadata)
    if rules is None:
        return []
    required = _required_knowledge(rules)
    if not required:
        return [
            Evaluation(
                name="knowledge_applicable",
                value=0.0,
                comment="数据集没有 required_knowledge",
            )
        ]

    output = output if isinstance(output, dict) else {}
    if output.get("status") != "ok":
        return [
            Evaluation(
                name="knowledge_applicable",
                value=0.0,
                comment="执行失败，无法评估知识采用",
            )
        ]
    if judge is None:
        return [
            Evaluation(name="knowledge_applicable", value=0.0, comment="Judge 未配置"),
            Evaluation(name="judge_error", value=1.0, comment="Judge 未配置"),
        ]
    if not system_prompt:
        return [
            Evaluation(
                name="knowledge_applicable",
                value=0.0,
                comment="Judge prompt 未配置",
            ),
            Evaluation(name="judge_error", value=1.0, comment="Judge prompt 未配置"),
        ]

    try:
        result = judge_knowledge(
            required,
            _relevant_knowledge(rules),
            _source_requirements(rules),
            output,
            judge=judge,
            system_prompt=system_prompt,
        )
    except Exception as exc:  # noqa: BLE001 - Judge 失败必须显式上报
        return [
            Evaluation(
                name="knowledge_applicable",
                value=0.0,
                comment=f"Judge 失败：{type(exc).__name__}: {exc}"[:300],
            ),
            Evaluation(
                name="judge_error",
                value=1.0,
                comment=f"{type(exc).__name__}: {exc}"[:300],
            ),
        ]

    matches = result["matches"]
    required_count = len(required)
    adopted_count = sum(1 for match in matches if match["adopted"])
    sourced_count = sum(1 for match in matches if match["adopted"] and match["sourced"])
    adopted_total = result["adopted_total"]
    adopted_sourced_total = result["adopted_sourced_total"]
    recall = sourced_count / required_count if required_count else 0.0
    precision = adopted_sourced_total / adopted_total if adopted_total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    source_rate = adopted_sourced_total / adopted_total if adopted_total else 0.0
    scores = [
        Evaluation(name="knowledge_applicable", value=1.0),
        Evaluation(name="judge_error", value=0.0),
        Evaluation(name="knowledge_required_count", value=float(required_count)),
        Evaluation(name="knowledge_adopted_count", value=float(adopted_count)),
        Evaluation(name="knowledge_sourced_count", value=float(sourced_count)),
        Evaluation(
            name="knowledge_recall",
            value=recall,
            comment=f"sourced={sourced_count}, required={required_count}",
        ),
        Evaluation(
            name="knowledge_precision_applicable",
            value=1.0 if adopted_total else 0.0,
            comment="无采用项时 Precision 为 N/A",
        ),
        Evaluation(
            name="knowledge_f1",
            value=f1,
            comment=f"precision={precision:.4f}, recall={recall:.4f}",
        ),
        Evaluation(
            name="knowledge_source_rate",
            value=source_rate,
            comment=(f"adopted_sourced={adopted_sourced_total}, adopted={adopted_total}"),
        ),
        Evaluation(
            name="knowledge_unsupported_count",
            value=float(len(result["unsupported_claims"])),
        ),
        Evaluation(
            name="knowledge_handoff_quality",
            value=result["handoff_quality"],
            comment=result["notes"][:300],
        ),
        Evaluation(
            name="knowledge_match_count",
            value=float(adopted_count),
            metadata={
                "required": matches,
                "adopted_total": adopted_total,
                "adopted_sourced_total": adopted_sourced_total,
                "unsupported_count": len(result["unsupported_claims"]),
                "handoff_quality": result["handoff_quality"],
                "status_assessment": result["status_assessment"],
            },
        ),
    ]
    if adopted_total:
        scores.append(
            Evaluation(
                name="knowledge_precision",
                value=precision,
                comment=(f"adopted_sourced={adopted_sourced_total}, adopted={adopted_total}"),
            )
        )
    return scores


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
    "retrieval_decision": EvaluatorSpec(
        func=retrieval_decision_evaluator,
        emits=(
            "retrieval_decision_applicable",
            "retrieval_decision_correct",
            "retrieval_called",
            "retrieval_expected",
            "retrieval_must_applicable",
            "retrieval_miss",
            "retrieval_must_not_applicable",
            "retrieval_over",
        ),
    ),
    "early_handoff": EvaluatorSpec(
        func=early_handoff_evaluator,
        emits=(
            "early_handoff_applicable",
            "early_handoff",
            "retrieval_before_publish",
        ),
    ),
    "tool_budget": EvaluatorSpec(
        func=tool_budget_evaluator,
        emits=(
            "tool_budget_applicable",
            "tool_budget_ok",
            "tool_call_count",
            "retrieval_tool_call_count",
        ),
    ),
    "final_status": EvaluatorSpec(
        func=final_status_evaluator,
        emits=(
            "final_status_applicable",
            "final_status_correct",
            "final_status_is_ready",
            "final_status_is_refused",
            "final_status_exact_match",
        ),
    ),
    "clarification": EvaluatorSpec(
        func=clarification_evaluator,
        emits=("clarification_count", "unexpected_question"),
    ),
    "knowledge": EvaluatorSpec(
        func=knowledge_evaluator,
        emits=(
            "knowledge_applicable",
            "judge_error",
            "knowledge_required_count",
            "knowledge_adopted_count",
            "knowledge_sourced_count",
            "knowledge_recall",
            "knowledge_precision",
            "knowledge_precision_applicable",
            "knowledge_f1",
            "knowledge_source_rate",
            "knowledge_unsupported_count",
            "knowledge_handoff_quality",
            "knowledge_match_count",
        ),
        requires=("judge",),
    ),
}
