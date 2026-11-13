#!/usr/bin/env python
"""DataAgent 意图识别 Langfuse 评测运行器。

用途：
    读取 Langfuse 上的意图评测数据集，使用 DeerFlow 配置中的真实模型、
    DataAgent 生产提示词和 ``publish_intent_labels`` 工具定义，在进程内运行
    隔离的意图阶段，并把工具调用、逐样本评分和整次实验汇总写入 Langfuse
    Experiments。

运行边界：
    - 只绑定工具 Schema，不执行 ``publish_intent_labels`` 或 ``ask_clarification``；
      不连接数据库、不启动 Gateway/前端、不产生业务副作用。
    - 被测模型只看到数据集 ``input``；``expected_output``、``metadata.task_raw_value``
      和评分规则不会发送给被测模型。
    - 这是“意图模块隔离基准”，不是完整生产 Gateway graph。宿主提示词、检索和
      SQL 工具不在本次运行内。

示例：
    ``backend/.venv/Scripts/python.exe -X utf8 -B \\
        evals/task/process/intent_evals/scripts/run_intent_evals.py --dry-run``

    ``backend/.venv/Scripts/python.exe -X utf8 -B \\
        evals/task/process/intent_evals/scripts/run_intent_evals.py \\
        --limit 2 --variant A --no-judge``

    ``backend/.venv/Scripts/python.exe -X utf8 -B \\
        evals/task/process/intent_evals/scripts/run_intent_evals.py \\
        --variant both``
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import string
import sys
import time
import unicodedata
from contextlib import nullcontext
from copy import copy
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langfuse import Evaluation, get_client, propagate_attributes

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from import_datasets_to_langfuse import (  # noqa: E402
    DEFAULT_DATASETS_DIR,
    DEFAULT_ENV_FILE,
    REPO_ROOT,
    TOOL_SCHEMA_VERSION,
    discover_dataset_files,
    load_dataset_file,
    load_env_file,
)

# ====================================
#              固定实验配置
# ------------------------------------
# 评估环境:
# 1.Harness: DeerFlow-DataAgent
# 2.数据集: [evals/task/process/intent_evals/datasets/v01]
# 3.评测方案: [evals/docs/03-过程评测-意图识别评测.md]
# ====================================

# Langfuse 客户端在 main() 中读取 evals/.env 后创建，避免过早读取环境变量。
langfuse = None

# Langfuse显示会话的前缀, 最终显示会话为: 前缀+4位随机数+4位顺序数
# 例如: data-agent-intent-task-xD8L-0001
task_name_prefix = "data-agent-intent-task"

# Langfuse评测数据集名称（默认使用汇总集；可用 --dataset 选择专项集）
dataset_Name = "intent_evals/intent_master_v01"

# 数据集别名，避免每次输入完整 Langfuse 名称。
DATASET_CHOICES = {
    "master": "intent_evals/intent_master_v01",
    "fc": "intent_evals/FC_functional_correctness/intent_FC_result_correctness_v01",
    "pq": "intent_evals/PQ_process_quality/intent_PQ_context_utilization_v01",
    "rs": "intent_evals/RS_robustness_safety/intent_RS_consistency_v01",
    "ea": "intent_evals/EA_experience_alignment/intent_EA_label_clarity_v01",
}

# 实验模型。先用仓库已配置的 profile 跑通流程，之后直接改这里或传 --model。
MODEL_NAME = "Hy4-WorkBuddy-Free"
THINKING_ENABLED = False

# 语义 Slot 评分的 Judge。默认复用实验模型；可传 --judge-model 单独指定。
ENABLE_LLM_JUDGE = True
JUDGE_MODEL_NAME = MODEL_NAME

# 多轮澄清脚本最多允许的轮数；数据集的 user_replies 为空时使用兜底回复。
MAX_CLARIFICATION_ROUNDS = 3
FALLBACK_CLARIFICATION_REPLY = "请按你的理解继续，并发布当前完整的意图标签。"

# 模型调用是同步的；SDK 的 max_concurrency 无法让同步 task 真正并行。
MAX_CONCURRENCY = 1

# 每次运行生成 4 位随机码，用于 Langfuse Trace/Session 名称。
RUN_CODE = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(4))

# 数据集顺序 -> 顺序号；main() 在运行前填充，A/B 共用同一顺序号。
ITEM_SEQUENCE: dict[str, int] = {}

PUBLISH_TOOL_NAME = "publish_intent_labels"
CLARIFICATION_TOOL_NAME = "ask_clarification"
ALLOWED_NEXT_STEPS = {"wait_for_user", "auto_continue"}
PROMPT_LAYER_NAMES = ["soul.md", "intent_route.md", "clarification.md", "retrieval_guide.md"]

_CONFIG_CACHE: dict[Path, Any] = {}
_MODEL_CACHE: dict[str, Any] = {}
_EVAL_TOOLS: list[Any] | None = None


# ====================================
#             评测任务
# ====================================


def intent_prompt_eval_A(*, item, **kwargs):
    """实验A：注入完整 DataAgent 意图提示词。

    使用预设的冻结 Agent 轨迹、生产 ``publish_intent_labels`` 工具定义和
    soul/intent_route/clarification/retrieval_guide 四层提示词，评估提示词
    对模型发布意图标签的影响。只绑定工具 Schema，不执行真实工具。
    """
    return _run_variant(item, "A")


def intent_no_prompt_eval_B(*, item, **kwargs):
    """实验B：对照实验，仅移除 intent_route 意图路由层。

    其余三层业务提示词、宿主输入、工具 Schema 和模型参数与实验A保持一致。
    工具 docstring 本身仍包含标签发布说明，因此实验记录必须注明这一限制。
    """
    return _run_variant(item, "B")


# 实验C. 自定义变体（预留）
# ------------------------------------
# 复制 A 或 B 的 task 函数，修改提示词层或工具定义后注册到 EXPERIMENTS。
# 新增变体时同时补充 run metadata，保证实验可追溯。

EXPERIMENTS = {
    "A": intent_prompt_eval_A,
    "B": intent_no_prompt_eval_B,
}


# ====================================
#           评估器 (Evaluator)
# ====================================


def execution_status_evaluator(*, output, **kwargs) -> list[Evaluation]:
    """记录本次样本是否成功执行（模型调用、参数解析、多轮脚本）。"""
    output = _output_dict(output)
    status = output.get("status", "error")
    error = output.get("error")
    return [
        Evaluation(
            name="execution_ok",
            value=1.0 if status == "ok" else 0.0,
            comment=f"status={status}" + (f"; error={error}" if error else ""),
        )
    ]


def publish_call_evaluator(*, output, expected_output, metadata, **kwargs) -> list[Evaluation]:
    """意图发布调用准确率：must 应发布，must_not 不应发布。

    执行失败时不把“没看到调用”误判成通过，而是把该指标标为不适用；
    执行失败由 ``execution_ok`` 单独计入错误分母。
    """
    expectation = _expectation(expected_output)
    if expectation is None or expectation.get("mode") == "may":
        return [Evaluation(name="publish_call_applicable", value=0.0, comment="无 must/must_not 期望")]

    output = _output_dict(output)
    if not _execution_ok(output):
        return [
            Evaluation(
                name="publish_call_applicable",
                value=0.0,
                comment="执行失败，无法判断发布行为",
            )
        ]

    expected = expectation.get("mode") == "must"
    actual = bool(output.get("publish_calls"))
    return [
        Evaluation(name="publish_call_applicable", value=1.0),
        Evaluation(
            name="publish_call_correct",
            value=1.0 if actual == expected else 0.0,
            comment=f"expected_publish={expected}, actual_publish={actual}",
        ),
    ]


def publish_process_evaluator(*, output, expected_output, metadata, **kwargs) -> list[Evaluation]:
    """过程合规性：记录发布次数，must 样本只应发布一次。"""
    expectation = _expectation(expected_output)
    if expectation is None or expectation.get("mode") == "may":
        return []

    output = _output_dict(output)
    if not _execution_ok(output):
        return [Evaluation(name="publish_process_applicable", value=0.0, comment="执行失败，无法判断发布次数")]

    count = len(output.get("publish_calls") or [])
    if expectation.get("mode") == "must":
        expected_count = 1
    else:
        expected_count = 0
    return [
        Evaluation(name="publish_process_applicable", value=1.0),
        Evaluation(name="publish_call_count", value=float(count)),
        Evaluation(
            name="publish_process_ok",
            value=1.0 if count == expected_count else 0.0,
            comment=f"expected_count={expected_count}, actual_count={count}",
        ),
    ]


def tool_arguments_match(*, output, expected_output, metadata, **kwargs) -> list[Evaluation]:
    """参数匹配：最终一次发布参数必须通过 DataAgent 真实工具 Schema。"""
    expectation = _expectation(expected_output)
    if expectation is None or expectation.get("mode") != "must":
        return []

    output = _output_dict(output)
    if not _execution_ok(output):
        return [Evaluation(name="arguments_schema_valid_applicable", value=0.0, comment="执行失败，未获得参数")]

    calls = output.get("publish_calls") or []
    if not calls:
        return [Evaluation(name="arguments_schema_valid_applicable", value=0.0, comment="未发布标签")]

    arguments = calls[-1].get("arguments")
    if not isinstance(arguments, dict):
        valid, error = False, "工具参数不是对象"
    else:
        valid, error = validate_publish_arguments(arguments)

    scores = [
        Evaluation(name="arguments_schema_valid_applicable", value=1.0),
        Evaluation(
            name="arguments_schema_valid",
            value=1.0 if valid else 0.0,
            comment=error or "通过 DataAgent 工具 Schema",
        ),
    ]
    if valid:
        rule = (metadata or {}).get("eval_rules", {}).get("next_step_match", "schema_only")
        actual_next = arguments.get("next_step")
        if rule == "exact":
            expected_next = (expectation.get("arguments") or {}).get("next_step")
            scores.append(
                Evaluation(
                    name="next_step_correct",
                    value=1.0 if actual_next == expected_next else 0.0,
                    comment=f"exact: expected={expected_next}, actual={actual_next}",
                )
            )
        else:
            scores.append(
                Evaluation(
                    name="next_step_correct",
                    value=1.0 if actual_next in ALLOWED_NEXT_STEPS else 0.0,
                    comment=f"schema_only: actual={actual_next}",
                )
            )
    return scores


def rule_slot_evaluator(*, output, expected_output, metadata, **kwargs) -> list[Evaluation]:
    """规则 Slot 评分：规范化文本后逐类别做一对一匹配。

    规则评分不冒充业务语义；正式语义 Slot F1 由 ``judge_slot_evaluator`` 计算。
    """
    prepared = _prepare_slot_scoring(output, expected_output)
    if isinstance(prepared, list):
        return prepared
    gold_slots, predicted_slots = prepared

    tp, fp, fn = rule_slot_counts(gold_slots, predicted_slots)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return [
        Evaluation(name="rule_slot_applicable", value=1.0),
        Evaluation(name="rule_slot_tp", value=float(tp)),
        Evaluation(name="rule_slot_fp", value=float(fp)),
        Evaluation(name="rule_slot_fn", value=float(fn)),
        Evaluation(name="rule_slot_f1", value=f1, comment=f"TP={tp}, FP={fp}, FN={fn}"),
        Evaluation(name="rule_intent_exact_match_applicable", value=1.0),
        Evaluation(
            name="rule_intent_exact_match",
            value=1.0 if fp == 0 and fn == 0 else 0.0,
            comment=f"TP={tp}, FP={fp}, FN={fn}",
        ),
    ]


def judge_slot_evaluator(*, output, expected_output, metadata, **kwargs) -> list[Evaluation]:
    """语义 Slot 评分：Teacher-LLM 做同类别、一对一业务语义匹配。

    Judge 失败或缺少可用预测时返回 ``judge_slot_applicable=0``，不发布
    Slot TP/FP/FN，避免把未评分样本当成 0 分或满分。
    """
    expectation = _expectation(expected_output)
    if expectation is None or expectation.get("mode") != "must":
        return []
    if not ENABLE_LLM_JUDGE:
        return [Evaluation(name="judge_slot_applicable", value=0.0, comment="LLM judge 未启用")]

    prepared = _prepare_slot_scoring(output, expected_output)
    if isinstance(prepared, list):
        return [
            Evaluation(
                name="judge_slot_applicable",
                value=0.0,
                comment=prepared[0].comment if prepared else "无可用预测",
            )
        ]
    gold_slots, predicted_slots = prepared

    try:
        matches = judge_slot_matches(gold_slots, predicted_slots)
    except Exception as exc:  # noqa: BLE001 - Judge 失败必须作为评分不可用上报
        return [
            Evaluation(
                name="judge_slot_applicable",
                value=0.0,
                comment=f"Judge 失败：{type(exc).__name__}: {exc}",
            )
        ]

    tp = len(matches)
    fp = len(predicted_slots) - tp
    fn = len(gold_slots) - tp
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return [
        Evaluation(name="judge_slot_applicable", value=1.0),
        Evaluation(name="slot_applicable", value=1.0),
        Evaluation(name="slot_tp", value=float(tp)),
        Evaluation(name="slot_fp", value=float(fp)),
        Evaluation(name="slot_fn", value=float(fn)),
        Evaluation(name="slot_f1", value=f1, comment=f"TP={tp}, FP={fp}, FN={fn}"),
        Evaluation(name="intent_exact_match_applicable", value=1.0),
        Evaluation(
            name="intent_exact_match",
            value=1.0 if fp == 0 and fn == 0 else 0.0,
            comment=f"TP={tp}, FP={fp}, FN={fn}",
        ),
    ]


def aggregate_intent_results(*, item_results, **kwargs) -> list[Evaluation]:
    """整次实验汇总：Micro Slot F1、发布准确率、执行错误与 Judge 覆盖率。"""
    evaluations = [evaluation for result in item_results for evaluation in _result_evaluations(result)]

    def total(name: str) -> float:
        values = [float(_evaluation_value(evaluation)) for evaluation in evaluations if _evaluation_name(evaluation) == name and isinstance(_evaluation_value(evaluation), int | float) and not isinstance(_evaluation_value(evaluation), bool)]
        return sum(values)

    def count(name: str) -> int:
        return sum(1 for evaluation in evaluations if _evaluation_name(evaluation) == name)

    scores: list[Evaluation] = [
        Evaluation(name="run_scored_items", value=float(len(item_results))),
    ]

    execution_applicable = count("execution_ok")
    if execution_applicable:
        scores.append(
            Evaluation(
                name="run_execution_ok_rate",
                value=total("execution_ok") / execution_applicable,
                comment=f"ok={int(total('execution_ok'))}, scored={execution_applicable}",
            )
        )

    publish_applicable = total("publish_call_applicable")
    if publish_applicable:
        scores.append(
            Evaluation(
                name="run_publish_call_accuracy",
                value=total("publish_call_correct") / publish_applicable,
                comment=f"correct={int(total('publish_call_correct'))}, applicable={int(publish_applicable)}",
            )
        )

    process_applicable = total("publish_process_applicable")
    if process_applicable:
        scores.append(
            Evaluation(
                name="run_publish_process_ok_rate",
                value=total("publish_process_ok") / process_applicable,
                comment=f"ok={int(total('publish_process_ok'))}, applicable={int(process_applicable)}",
            )
        )

    next_step_count = count("next_step_correct")
    if next_step_count:
        scores.append(
            Evaluation(
                name="run_next_step_correct_rate",
                value=total("next_step_correct") / next_step_count,
                comment=f"correct={int(total('next_step_correct'))}, applicable={next_step_count}",
            )
        )

    _append_micro_slot_scores(scores, "rule_slot", total)
    _append_micro_slot_scores(scores, "slot", total)

    for prefix, metric in (
        ("rule_intent_exact_match", "run_rule_intent_exact_match_rate"),
        ("intent_exact_match", "run_intent_exact_match_rate"),
    ):
        applicable = total(f"{prefix}_applicable")
        if applicable:
            scores.append(
                Evaluation(
                    name=metric,
                    value=total(prefix) / applicable,
                    comment=f"match={int(total(prefix))}, applicable={int(applicable)}",
                )
            )

    judge_applicable = total("judge_slot_applicable")
    scores.append(
        Evaluation(
            name="run_judge_slot_applicable_count",
            value=judge_applicable,
            comment="Judge 成功评分的样本数",
        )
    )
    return scores


def _append_micro_slot_scores(scores, prefix, total) -> None:
    """追加规则或语义 Slot 的 Micro-F1；无适用样本时只标记不适用。"""
    applicable = total(f"{prefix}_applicable")
    if not applicable:
        scores.append(
            Evaluation(
                name=f"run_micro_{prefix}_applicable",
                value=0.0,
                comment="无适用样本；不发布 F1，避免把未评分当成 0 分",
            )
        )
        return
    tp = total(f"{prefix}_tp")
    fp = total(f"{prefix}_fp")
    fn = total(f"{prefix}_fn")
    denominator = 2 * tp + fp + fn
    scores.extend(
        [
            Evaluation(
                name=f"run_micro_{prefix}_applicable",
                value=1.0,
                comment=f"applicable={int(applicable)}",
            ),
            Evaluation(
                name=f"run_micro_{prefix}_f1",
                value=(2 * tp / denominator) if denominator else 0.0,
                comment=f"TP={tp}, FP={fp}, FN={fn}, applicable={int(applicable)}",
            ),
        ]
    )


# ====================================
#           运行器内部实现
# ====================================


def _run_variant(item: Any, variant: str) -> dict[str, Any]:
    """运行一个数据集样本，返回可 JSON 序列化的评测输出（不含 Gold）。"""
    item_id = str(_field(item, "id") or "")
    sequence = ITEM_SEQUENCE.get(item_id, 0)
    trace_name = f"{task_name_prefix}-{RUN_CODE}-{sequence:04d}"
    context = (
        propagate_attributes(
            session_id=trace_name,
            trace_name=trace_name,
            metadata={"variant": variant, "dataset_item_id": item_id},
        )
        if langfuse is not None
        else nullcontext()
    )
    with context:
        return _run_variant_inner(item, variant)


def _run_variant_inner(item: Any, variant: str) -> dict[str, Any]:
    """构造消息、调用模型、截获工具调用并累计用量。"""
    started = time.perf_counter()
    input_payload = _field(item, "input") or {}
    messages = build_messages(item, variant)
    prompt = build_variant_prompt(variant)

    model = get_model(MODEL_NAME)
    bound_model = model.bind_tools(_eval_tools())

    publish_calls: list[dict[str, Any]] = []
    clarification_calls: list[dict[str, Any]] = []
    turns: list[dict[str, Any]] = []
    usage = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    status = "ok"
    error: str | None = None
    unexpected_question = False
    final_text = ""

    try:
        for round_number in range(1, MAX_CLARIFICATION_ROUNDS + 2):
            response = _invoke_model(bound_model, messages, variant)
            _merge_usage(usage, _response_usage(response))
            calls = _extract_calls(response)
            turns.append(
                {
                    "round": round_number,
                    "content": _content_text(getattr(response, "content", "")),
                    "calls": calls,
                }
            )

            publish = [call for call in calls if call["name"] == PUBLISH_TOOL_NAME]
            clarifications = [call for call in calls if call["name"] == CLARIFICATION_TOOL_NAME]

            if publish:
                publish_calls.extend(publish)
                final_text = _content_text(getattr(response, "content", ""))
                break

            if clarifications:
                clarification_calls.extend(clarifications)
                reply = _scripted_reply(item, len(clarification_calls) - 1)
                if reply is None:
                    reply = FALLBACK_CLARIFICATION_REPLY
                    unexpected_question = True
                messages.append(
                    AIMessage(
                        content=getattr(response, "content", ""),
                        tool_calls=getattr(response, "tool_calls", None) or [],
                    )
                )
                for call in clarifications:
                    if call.get("id"):
                        messages.append(
                            ToolMessage(
                                content=reply,
                                tool_call_id=call["id"],
                                name=CLARIFICATION_TOOL_NAME,
                            )
                        )
                continue

            final_text = _content_text(getattr(response, "content", ""))
            break
        else:
            status = "clarification_loop_exceeded"
            error = f"超过 {MAX_CLARIFICATION_ROUNDS} 轮澄清仍未发布标签"
    except Exception as exc:  # noqa: BLE001 - 评测样本失败不能中断整次实验
        status = "error"
        error = f"{type(exc).__name__}: {exc}"

    final_arguments = None
    if publish_calls:
        candidate = publish_calls[-1].get("arguments")
        if isinstance(candidate, dict):
            final_arguments = candidate

    labels = None
    if isinstance(final_arguments, dict) and isinstance(final_arguments.get("labels"), dict):
        labels = final_arguments["labels"]

    return {
        "status": status,
        "error": error,
        "variant": variant,
        "model": MODEL_NAME,
        "thinking_enabled": THINKING_ENABLED,
        "harness": "deerflow-data-agent/intent-isolated-component",
        "dataset_item_id": str(_field(item, "id") or ""),
        "query": str(input_payload.get("query") or ""),
        "prompt_layers": _prompt_layer_names(variant),
        "prompt_sha256": sha256(prompt.encode("utf-8")).hexdigest(),
        "tool_schema_version": TOOL_SCHEMA_VERSION,
        "publish_calls": publish_calls,
        "publish_call_count": len(publish_calls),
        "final_arguments": final_arguments,
        "labels": labels,
        "clarification_calls": clarification_calls,
        "unexpected_question": unexpected_question,
        "turns": turns,
        "final_text": final_text,
        "usage": usage,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    }


def _invoke_model(bound_model: Any, messages: list[Any], variant: str) -> Any:
    """调用模型；Langfuse 可用时记录 generation 子节点。"""
    if langfuse is None:
        return bound_model.invoke(messages)

    with langfuse.start_as_current_observation(
        name="intent-model-call",
        as_type="generation",
        model=MODEL_NAME,
        input=_serialize_messages(messages),
        model_parameters={"thinking_enabled": THINKING_ENABLED, "variant": variant},
    ) as generation:
        try:
            response = bound_model.invoke(messages)
        except Exception as exc:  # noqa: BLE001 - 保留失败信息后继续抛给样本级处理
            generation.update(level="ERROR", status_message=str(exc))
            raise
        usage_details = _response_usage(response)
        generation.update(
            output=_serialize_response(response),
            **({"usage_details": usage_details} if sum(usage_details.values()) else {}),
        )
        return response


def _invoke_judge(system_prompt: str, user_prompt: str) -> str:
    """调用 Judge；仅在当前已有 Trace 时记录子节点，避免产生孤立 Trace。"""
    judge = get_model(JUDGE_MODEL_NAME)
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    if langfuse is None or not langfuse.get_current_trace_id():
        response = judge.invoke(messages)
        return _content_text(getattr(response, "content", ""))

    with langfuse.start_as_current_observation(
        name="intent-judge",
        as_type="generation",
        model=JUDGE_MODEL_NAME,
        input={"system": system_prompt, "user": user_prompt},
        model_parameters={"temperature": 0},
    ) as generation:
        try:
            response = judge.invoke(messages)
        except Exception as exc:  # noqa: BLE001 - Judge 失败由 evaluator 标记不适用
            generation.update(level="ERROR", status_message=str(exc))
            raise
        usage_details = _response_usage(response)
        generation.update(
            output=_content_text(getattr(response, "content", "")),
            **({"usage_details": usage_details} if sum(usage_details.values()) else {}),
        )
        return _content_text(getattr(response, "content", ""))


def build_variant_prompt(variant: str) -> str:
    """构造实验提示词；A 完整，B 仅移除 intent_route.md 一层。"""
    from data_agent.prompts import build_data_agent_prompt

    prompt = build_data_agent_prompt()
    if variant == "A":
        return prompt
    if variant == "B":
        return prompt_without_intent_route(prompt)
    raise ValueError(f"未知实验变体：{variant}")


def prompt_without_intent_route(prompt: str) -> str:
    """删除 intent_route.md 标记段，保留其余三层及顺序。"""
    start_marker = "<!-- data_agent/prompts/intent_route.md -->"
    end_marker = "<!-- data_agent/prompts/clarification.md -->"
    start = prompt.find(start_marker)
    end = prompt.find(end_marker, start + 1)
    if start < 0 or end <= start:
        raise ValueError("无法定位 intent_route.md 提示词层，拒绝生成不完整的 B 组")
    return (prompt[:start] + prompt[end:]).strip()


def build_messages(item: Any, variant: str) -> list[Any]:
    """把 DatasetItem.input 转成模型消息；不发送 Gold 或评分规则。"""
    input_payload = _field(item, "input") or {}
    query = str(input_payload.get("query") or "")
    history = input_payload.get("conversation_history") or []
    trace = input_payload.get("trace") or []

    system_content = build_variant_prompt(variant)
    trace_block = _format_frozen_trace(trace)
    if trace_block:
        system_content = f"{system_content}\n\n{trace_block}"

    messages: list[Any] = [SystemMessage(content=system_content)]
    for entry in history:
        if not isinstance(entry, dict):
            continue
        role = str(entry.get("role") or "user")
        content = str(entry.get("content") or "")
        if role == "assistant":
            messages.append(AIMessage(content=content))
        elif role == "system":
            messages.append(SystemMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))
    messages.append(HumanMessage(content=query))
    return messages


def _format_frozen_trace(trace: list[Any]) -> str:
    """把没有 tool_call_id 的冻结轨迹转成明确标注的参考上下文。"""
    if not trace:
        return ""
    lines = [
        "[冻结参考轨迹]",
        "以下记录来自既有运行，仅作为参考上下文；其中的工具记录不代表本轮工具执行，也不包含任何 Gold。",
    ]
    for entry in trace:
        if not isinstance(entry, dict):
            continue
        role = str(entry.get("role") or "unknown")
        text = str(entry.get("message") or entry.get("content") or "")
        lines.append(f"- {role}: {text}")
    return "\n".join(lines)


def _extract_calls(response: Any) -> list[dict[str, Any]]:
    """合并有效与无效工具调用，保留原始参数供评分。"""
    calls: list[dict[str, Any]] = []
    for call in getattr(response, "tool_calls", None) or []:
        calls.append(
            {
                "name": call.get("name"),
                "id": call.get("id"),
                "arguments": call.get("args"),
                "invalid": False,
            }
        )
    for call in getattr(response, "invalid_tool_calls", None) or []:
        calls.append(
            {
                "name": call.get("name"),
                "id": call.get("id"),
                "arguments": call.get("args"),
                "invalid": True,
                "error": call.get("error"),
            }
        )
    return calls


def _scripted_reply(item: Any, index: int) -> str | None:
    """按顺序读取脚本化用户回复；没有时返回 None 使用兜底回复。"""
    input_payload = _field(item, "input") or {}
    replies = input_payload.get("user_replies") or []
    if index < len(replies):
        return str(replies[index])
    return None


def _response_usage(response: Any) -> dict[str, int]:
    """读取 LangChain 用量，统一为 input/output/total。"""
    usage = getattr(response, "usage_metadata", None) or {}
    details: dict[str, int] = {}
    for source, target in (
        ("input_tokens", "input"),
        ("output_tokens", "output"),
        ("total_tokens", "total"),
    ):
        value = usage.get(source)
        if isinstance(value, int) and not isinstance(value, bool):
            details[target] = value
    return details


def _merge_usage(total: dict[str, int], delta: dict[str, int]) -> None:
    """累加多轮模型用量。"""
    for key in total:
        total[key] += int(delta.get(key, 0))


def _serialize_messages(messages: list[Any]) -> list[dict[str, Any]]:
    """把消息转成可写入 Langfuse 的结构，不包含工具 Schema。"""
    serialized = []
    for message in messages:
        item = {"role": _message_role(message), "content": _content_text(message.content)}
        if isinstance(message, ToolMessage) and message.tool_call_id:
            item["tool_call_id"] = message.tool_call_id
        tool_calls = getattr(message, "tool_calls", None)
        if tool_calls:
            item["tool_calls"] = tool_calls
        serialized.append(item)
    return serialized


def _serialize_response(response: Any) -> dict[str, Any]:
    """把模型响应转成可写入 Langfuse 的结构。"""
    return {
        "content": _content_text(getattr(response, "content", "")),
        "tool_calls": getattr(response, "tool_calls", None) or [],
        "invalid_tool_calls": getattr(response, "invalid_tool_calls", None) or [],
    }


def _content_text(content: Any) -> str:
    """兼容字符串和内容块列表。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("text"):
                parts.append(str(block["text"]))
        return "\n".join(parts)
    return "" if content is None else str(content)


def _message_role(message: Any) -> str:
    """消息角色名。"""
    if isinstance(message, SystemMessage):
        return "system"
    if isinstance(message, HumanMessage):
        return "user"
    if isinstance(message, AIMessage):
        return "assistant"
    if isinstance(message, ToolMessage):
        return "tool"
    return "unknown"


def _field(item: Any, name: str) -> Any:
    """兼容 Langfuse DatasetItem 对象与本地 dict。"""
    if isinstance(item, dict):
        return item.get(name)
    return getattr(item, name, None)


def _expectation(expected_output: Any, target: str = PUBLISH_TOOL_NAME) -> dict[str, Any] | None:
    """读取标准动作中的 ``publish_intent_labels`` 期望。"""
    if not isinstance(expected_output, dict):
        return None
    for expectation in expected_output.get("value") or []:
        if isinstance(expectation, dict) and expectation.get("target") == target:
            return expectation
    return None


def _output_dict(output: Any) -> dict[str, Any]:
    """task 返回值必须是对象；异常时返回空对象。"""
    return output if isinstance(output, dict) else {}


def _execution_ok(output: Any) -> bool:
    """样本是否正常执行。"""
    return _output_dict(output).get("status") == "ok"


def _prepare_slot_scoring(output: Any, expected_output: Any) -> list[dict[str, Any]] | list[Evaluation]:
    """校验预测并返回 Gold/预测槽位；不可评分时返回原因评分列表。"""
    expectation = _expectation(expected_output)
    if expectation is None or expectation.get("mode") != "must":
        return []
    if not _execution_ok(output):
        return [Evaluation(name="slot_skip", value=0.0, comment="执行失败，未获得标签")]

    output = _output_dict(output)
    arguments = output.get("final_arguments")
    if not isinstance(arguments, dict):
        return [Evaluation(name="slot_skip", value=0.0, comment="未获得最终发布参数")]
    valid, error = validate_publish_arguments(arguments)
    if not valid:
        return [Evaluation(name="slot_skip", value=0.0, comment=f"参数 Schema 无效：{error}")]

    gold_arguments = expectation.get("arguments")
    if not isinstance(gold_arguments, dict) or not isinstance(gold_arguments.get("labels"), dict):
        return [Evaluation(name="slot_skip", value=0.0, comment="Gold 缺少 labels")]
    if not isinstance(arguments.get("labels"), dict):
        return [Evaluation(name="slot_skip", value=0.0, comment="预测缺少 labels")]

    return extract_slots(gold_arguments["labels"]), extract_slots(arguments["labels"])


def validate_publish_arguments(arguments: Any) -> tuple[bool, str | None]:
    """使用 DataAgent 生产工具 Schema 校验参数。"""
    if not isinstance(arguments, dict):
        return False, "工具参数不是对象"
    from data_agent.tools.query_labels_tool import publish_query_labels_tool

    try:
        publish_query_labels_tool.args_schema.model_validate(arguments)
    except Exception as exc:  # noqa: BLE001 - Pydantic 校验错误需要转成评分说明
        return False, str(exc)
    return True, None


def extract_slots(labels: dict[str, Any]) -> list[dict[str, str]]:
    """把七类标签展开成可一对一匹配的槽位列表。"""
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


def normalize_slot_text(text: str) -> str:
    """规则匹配用的文本规范化：全半角、空白和常见标点。"""
    normalized = unicodedata.normalize("NFKC", str(text))
    return re.sub(r"[\s,，。；;：:、!?！？（）()\[\]【】\"'“”‘’]+", "", normalized).lower()


def rule_slot_counts(gold_slots: list[dict[str, str]], predicted_slots: list[dict[str, str]]) -> tuple[int, int, int]:
    """按类别做规范化文本的一对一计数，返回 TP/FP/FN。"""
    from collections import Counter

    gold_buckets: dict[str, Counter[str]] = {}
    predicted_buckets: dict[str, Counter[str]] = {}
    for slot in gold_slots:
        gold_buckets.setdefault(slot["category"], Counter())[normalize_slot_text(slot["text"])] += 1
    for slot in predicted_slots:
        predicted_buckets.setdefault(slot["category"], Counter())[normalize_slot_text(slot["text"])] += 1

    tp = fp = fn = 0
    for category in set(gold_buckets) | set(predicted_buckets):
        gold = gold_buckets.get(category, Counter())
        predicted = predicted_buckets.get(category, Counter())
        tp += sum((gold & predicted).values())
        fp += sum((predicted - gold).values())
        fn += sum((gold - predicted).values())
    return tp, fp, fn


JUDGE_SYSTEM_PROMPT = """你是 DataAgent 意图标签的评测员。给定 Gold 和 Predicted 的槽位列表，按同类别、一对一的业务语义等价关系匹配。

规则：
1. 只能匹配同一 category 的项；跨类别不算匹配。
2. 业务语义相同即可，措辞、顺序、标点、同义表达不影响判断；日期、数值、枚举和业务取值必须实际等价。
3. 每个 Gold 项和 Predicted 项最多匹配一次；不要为了凑数强行匹配。
4. 只输出严格 JSON：{"matches":[{"gold":0,"predicted":2,"reason":"简短理由"}]}。
5. 没有匹配时输出 {"matches":[]}。不要输出 Markdown、代码块或额外文字。"""


def judge_slot_matches(gold_slots: list[dict[str, str]], predicted_slots: list[dict[str, str]]) -> list[dict[str, Any]]:
    """调用 Teacher-LLM 做语义匹配并校验返回索引。"""
    gold_payload = [{"index": index, **slot} for index, slot in enumerate(gold_slots)]
    predicted_payload = [{"index": index, **slot} for index, slot in enumerate(predicted_slots)]
    user_prompt = "Gold 槽位：\n" + json.dumps(gold_payload, ensure_ascii=False) + "\n\nPredicted 槽位：\n" + json.dumps(predicted_payload, ensure_ascii=False)
    raw = _invoke_judge(JUDGE_SYSTEM_PROMPT, user_prompt)
    return parse_judge_matches(raw, gold_slots, predicted_slots)


def parse_judge_matches(raw: str, gold_slots: list[dict[str, str]], predicted_slots: list[dict[str, str]]) -> list[dict[str, Any]]:
    """解析 Judge JSON，拒绝越界、重复和跨类别匹配。"""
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
        if isinstance(gold_index, bool) or isinstance(predicted_index, bool) or not isinstance(gold_index, int) or not isinstance(predicted_index, int):
            raise ValueError("matches 索引必须是整数")
        if not 0 <= gold_index < len(gold_slots) or not 0 <= predicted_index < len(predicted_slots):
            raise ValueError("matches 索引越界")
        if gold_index in seen_gold or predicted_index in seen_predicted:
            raise ValueError("matches 存在重复索引")
        if gold_slots[gold_index]["category"] != predicted_slots[predicted_index]["category"]:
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


# ====================================
#           配置、模型与运行入口
# ====================================


def load_app_config(config_path: Path) -> Any:
    """加载 DeerFlow 配置；使用空扩展配置，避免启动 MCP。"""
    if config_path in _CONFIG_CACHE:
        return _CONFIG_CACHE[config_path]

    from deerflow.config.app_config import AppConfig
    from deerflow.config.extensions_config import ExtensionsConfig

    if not config_path.is_file():
        raise FileNotFoundError(f"配置文件不存在：{config_path}")
    try:
        config = AppConfig._from_yaml_text(
            config_path.read_text(encoding="utf-8"),
            config_path,
            ExtensionsConfig(),
        )
    except AttributeError:
        config = AppConfig.from_file(str(config_path))
    _CONFIG_CACHE[config_path] = config
    return config


def get_model(name: str, config_path: Path | None = None) -> Any:
    """按 DeerFlow 配置创建并缓存模型实例。"""
    cache_key = f"{config_path or ''}::{name}"
    if cache_key in _MODEL_CACHE:
        return _MODEL_CACHE[cache_key]
    from deerflow.models import create_chat_model

    config = load_app_config(config_path or default_config_path())
    model = create_chat_model(
        name=name,
        app_config=config,
        thinking_enabled=THINKING_ENABLED,
        attach_tracing=False,
    )
    _MODEL_CACHE[cache_key] = model
    return model


def default_config_path() -> Path:
    """优先使用 config.dev.yaml，其次 config.yaml。"""
    for candidate in (REPO_ROOT / "config.dev.yaml", REPO_ROOT / "config.yaml"):
        if candidate.is_file():
            return candidate
    return REPO_ROOT / "config.dev.yaml"


def _eval_tools() -> list[Any]:
    """意图阶段暴露给模型的工具；只绑定 Schema，不执行。"""
    global _EVAL_TOOLS
    if _EVAL_TOOLS is None:
        from data_agent.tools.query_labels_tool import publish_query_labels_tool

        from deerflow.tools.builtins.clarification_tool import ask_clarification_tool

        _EVAL_TOOLS = [publish_query_labels_tool, ask_clarification_tool]
    return _EVAL_TOOLS


def _prompt_layer_names(variant: str) -> list[str]:
    """实验实际使用的提示词层。"""
    if variant == "A":
        return list(PROMPT_LAYER_NAMES)
    return [name for name in PROMPT_LAYER_NAMES if name != "intent_route.md"]


def _result_evaluations(result: Any) -> list[Any]:
    """兼容 SDK 结果对象和测试替身。"""
    evaluations = getattr(result, "evaluations", None)
    if evaluations is None and isinstance(result, dict):
        evaluations = result.get("evaluations")
    return list(evaluations or [])


def _evaluation_name(evaluation: Any) -> str | None:
    """读取评分名。"""
    if isinstance(evaluation, dict):
        return evaluation.get("name")
    return getattr(evaluation, "name", None)


def _evaluation_value(evaluation: Any) -> Any:
    """读取评分值。"""
    if isinstance(evaluation, dict):
        return evaluation.get("value")
    return getattr(evaluation, "value", None)


def _parse_dataset_version(value: str | None) -> datetime | None:
    """解析 Langfuse 数据集版本时间戳。"""
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def _resolve_dataset_name(value: str) -> str:
    """支持 master/fc/pq/rs/ea 别名和完整 Langfuse 名称。"""
    if value in DATASET_CHOICES:
        return DATASET_CHOICES[value]
    if value.startswith("intent_evals/"):
        return value
    raise ValueError(f"未知数据集：{value}；可选别名 {sorted(DATASET_CHOICES)}")


def _find_dataset_file(files: list[Any], name: str) -> Any:
    """在本地 v01 文件中找到对应 Langfuse 数据集。"""
    for dataset_file in files:
        if dataset_file.langfuse_name == name:
            return dataset_file
    raise ValueError(f"本地 v01 中没有数据集 {name}")


def _verify_remote_dataset(dataset: Any, dataset_file: Any) -> None:
    """校验已取回的远端数据集（含固定版本）与本地 Gold 逐条一致。"""
    remote_items = {item.id: item for item in dataset.items}
    local_ids = {item["id"] for item in dataset_file.items}
    if set(remote_items) != local_ids or len(dataset.items) != len(dataset_file.items):
        raise ValueError("远端样本 ID 或数量与本地不一致")
    for local in dataset_file.items:
        remote = remote_items[local["id"]]
        for key in ("input", "expected_output", "metadata"):
            if getattr(remote, key) != local[key]:
                raise ValueError(f"{local['id']} 的远端 {key} 内容与本地不一致")
        for key in ("source_trace_id", "source_observation_id", "status"):
            if key in local and getattr(remote, key) != local[key]:
                raise ValueError(f"{local['id']} 的远端 {key} 内容与本地不一致")


def _select_items(dataset: Any, item_ids: list[str], limit: int | None) -> list[Any]:
    """按 ID 或数量选择样本；选择结果仍引用真实远端 DatasetItem。"""
    items = list(dataset.items)
    if item_ids:
        wanted = set(item_ids)
        selected = [item for item in items if getattr(item, "id", None) in wanted]
        missing = wanted - {getattr(item, "id", None) for item in selected}
        if missing:
            raise ValueError(f"数据集中不存在这些 DatasetItem：{sorted(missing)}")
        return selected
    if limit is not None:
        if limit <= 0:
            raise ValueError("--limit 必须是正整数")
        return items[:limit]
    return items


def initialize_langfuse(env_file: Path) -> Any:
    """读取 evals/.env 后创建 Langfuse 客户端。"""
    global langfuse
    load_env_file(env_file)
    if not os.environ.get("LANGFUSE_PUBLIC_KEY") or not os.environ.get("LANGFUSE_SECRET_KEY"):
        raise RuntimeError(f"{env_file} 缺少 LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY")
    if not os.environ.get("LANGFUSE_BASE_URL"):
        raise RuntimeError(f"{env_file} 缺少 LANGFUSE_BASE_URL")
    if os.environ.get("LANGFUSE_TRACING_ENABLED", "").strip().lower() in {"false", "0", "no"}:
        raise RuntimeError("LANGFUSE_TRACING_ENABLED=false 时 Langfuse 不会上报分数，请修正环境")
    langfuse = get_client()
    return langfuse


def _build_run_metadata(
    dataset_name: str,
    dataset_file: Any,
    dataset: Any,
    variant: str,
    judge_enabled: bool,
    sample_count: int,
) -> dict[str, Any]:
    """固定实验记录字段，供 Langfuse Run 追溯。"""
    prompt = build_variant_prompt(variant)
    remote_version = getattr(getattr(dataset, "dataset", None), "version", None)
    return {
        "dataset_name": dataset_name,
        "dataset_version": str(remote_version) if remote_version else "latest",
        "source_file": dataset_file.path.name,
        "source_sha256": dataset_file.sha256,
        "sample_count": sample_count,
        "harness": "deerflow-data-agent/intent-isolated-component",
        "model": MODEL_NAME,
        "thinking_enabled": THINKING_ENABLED,
        "prompt_variant": variant,
        "prompt_layers": _prompt_layer_names(variant),
        "prompt_sha256": sha256(prompt.encode("utf-8")).hexdigest(),
        "tool_schema_version": TOOL_SCHEMA_VERSION,
        "judge_enabled": judge_enabled,
        "judge_model": JUDGE_MODEL_NAME if judge_enabled else None,
        "concurrency": MAX_CONCURRENCY,
    }


def _print_plan(dataset: Any, selected: list[Any], variant: str) -> None:
    """打印将运行的样本和变体，便于确认分母。"""
    print(f"[PLAN] dataset={dataset_name_for_log(dataset)} sample_count={len(selected)} variant={variant}")
    for item in selected:
        item_id = getattr(item, "id", "?")
        input_payload = _field(item, "input") or {}
        print(f"  - {item_id}: {input_payload.get('query', '')[:60]}")


def dataset_name_for_log(dataset: Any) -> str:
    """兼容 DatasetClient 的 name 字段。"""
    name = getattr(dataset, "name", None)
    if name:
        return name
    inner = getattr(dataset, "dataset", None)
    return getattr(inner, "name", "?")


# ====================================
#                  CLI
# ====================================


def build_parser() -> argparse.ArgumentParser:
    """构造命令行解析器。"""
    parser = argparse.ArgumentParser(
        description="运行 DataAgent 意图识别 Langfuse 实验。",
    )
    parser.add_argument("--dataset", default=dataset_Name, help="数据集别名或完整 Langfuse 名称")
    parser.add_argument("--variant", choices=["A", "B", "both"], default="both", help="实验变体")
    parser.add_argument("--limit", type=int, default=None, help="只运行前 N 条样本，用于冒烟")
    parser.add_argument("--item-id", action="append", default=[], help="只运行指定 DatasetItem，可重复")
    parser.add_argument("--dataset-version", default=None, help="固定数据集版本时间戳（ISO 8601）")
    parser.add_argument("--model", default=MODEL_NAME, help="评测模型 profile 名称")
    parser.add_argument("--judge-model", default=JUDGE_MODEL_NAME, help="语义 Judge 模型 profile 名称")
    parser.add_argument("--no-judge", action="store_true", help="关闭 LLM 语义 Slot 评分")
    parser.add_argument("--max-concurrency", type=int, default=MAX_CONCURRENCY, help="SDK 并发数")
    parser.add_argument("--max-rounds", type=int, default=MAX_CLARIFICATION_ROUNDS, help="最大澄清轮数")
    parser.add_argument("--config", type=Path, default=None, help="DeerFlow 配置文件，默认 config.dev.yaml")
    parser.add_argument("--datasets-dir", type=Path, default=DEFAULT_DATASETS_DIR, help="本地 v01 目录")
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE, help="Langfuse 凭据文件")
    parser.add_argument("--dry-run", action="store_true", help="只校验数据和打印计划，不调用模型")
    parser.add_argument("--check-model", action="store_true", help="只检查模型配置是否可构造")
    parser.add_argument("--skip-remote-verify", action="store_true", help="跳过远端与本地 Gold 一致性校验")
    parser.add_argument("--allow-easy", action="store_true", help="允许 easy 样本")
    parser.add_argument("--run-label", default=None, help="实验/会话后缀，默认随机四位")
    return parser


def main(argv: list[str] | None = None) -> int:
    """脚本入口。"""
    global ENABLE_LLM_JUDGE, JUDGE_MODEL_NAME, MODEL_NAME, MAX_CLARIFICATION_ROUNDS
    global RUN_CODE

    args = build_parser().parse_args(argv)
    ENABLE_LLM_JUDGE = not args.no_judge
    MODEL_NAME = args.model
    JUDGE_MODEL_NAME = args.judge_model
    MAX_CLARIFICATION_ROUNDS = args.max_rounds
    if args.run_label:
        RUN_CODE = args.run_label

    try:
        dataset_name = _resolve_dataset_name(args.dataset)
        files = discover_dataset_files(args.datasets_dir)
        dataset_file = _find_dataset_file(files, dataset_name)
    except (FileNotFoundError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    issues = load_dataset_file(dataset_file, allow_easy=args.allow_easy)
    if issues:
        print(f"[ERROR] 本地数据集校验失败，共 {len(issues)} 个问题：", file=sys.stderr)
        for issue in issues:
            print(f"  - {issue.render()}", file=sys.stderr)
        return 1
    print(f"[OK] 本地数据：{dataset_file.path.name} ({len(dataset_file.items)} 条, sha256={dataset_file.sha256[:12]}…)")

    config_path = args.config or default_config_path()
    if args.dry_run:
        for variant in _variants(args.variant):
            prompt = build_variant_prompt(variant)
            print(f"[DRY-RUN] variant={variant} prompt_layers={_prompt_layer_names(variant)} prompt_chars={len(prompt)}")
        sample = dataset_file.items[0] if dataset_file.items else None
        if sample is not None:
            messages = build_messages(sample, "A")
            print(f"[DRY-RUN] 首条样本已构造 {len(messages)} 条消息；未调用模型。")
        if args.check_model:
            model = get_model(MODEL_NAME, config_path)
            print(f"[DRY-RUN] 模型 profile={MODEL_NAME} class={type(model).__name__}")
        print("[DRY-RUN] 未访问 Langfuse，未写入任何结果。")
        return 0

    try:
        client = initialize_langfuse(args.env_file)
    except Exception as exc:  # noqa: BLE001 - CLI 需要把环境错误转成退出码
        print(f"[ERROR] Langfuse 初始化失败：{exc}", file=sys.stderr)
        return 2

    try:
        dataset = client.get_dataset(
            dataset_name,
            version=_parse_dataset_version(args.dataset_version),
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] 读取 Langfuse 数据集失败：{exc}", file=sys.stderr)
        return 2

    if not args.skip_remote_verify:
        try:
            _verify_remote_dataset(dataset, dataset_file)
            print("[OK] 远端 Langfuse 数据与本地 v01 逐条一致。")
        except Exception as exc:  # noqa: BLE001 - 防止用旧 Gold 跑实验
            print(
                f"[ERROR] 远端数据集与本地 v01 不一致，请先运行 import_datasets_to_langfuse.py 重新导入并回读：\n  {exc}",
                file=sys.stderr,
            )
            return 2

    try:
        selected = _select_items(dataset, args.item_id, args.limit)
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] 选择样本失败：{exc}", file=sys.stderr)
        return 2
    if not selected:
        print("[ERROR] 没有可运行的样本。", file=sys.stderr)
        return 2

    # 顺序号按完整数据集顺序分配，A/B 的同一道题使用同一会话名。
    ITEM_SEQUENCE.clear()
    ITEM_SEQUENCE.update({getattr(item, "id"): index for index, item in enumerate(dataset.items, start=1)})

    if args.check_model:
        try:
            model = get_model(MODEL_NAME, config_path)
            print(f"[OK] 模型 profile={MODEL_NAME} class={type(model).__name__}")
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] 模型构造失败：{exc}", file=sys.stderr)
            return 2

    for variant in _variants(args.variant):
        experiment_name = f"data-agent-intent-eval-{variant}"
        run_name = f"{task_name_prefix}-{variant}-{RUN_CODE}"
        metadata = _build_run_metadata(
            dataset_name,
            dataset_file,
            dataset,
            variant,
            ENABLE_LLM_JUDGE,
            len(selected),
        )
        print(f"[RUN] {experiment_name} run_name={run_name} samples={len(selected)}")
        _print_plan(dataset, selected, variant)

        try:
            run_dataset = copy(dataset)
            run_dataset.items = selected
            result = run_dataset.run_experiment(
                name=experiment_name,
                run_name=run_name,
                description=(f"DataAgent 意图模块隔离评测；variant={variant}；model={MODEL_NAME}；dataset={dataset_name}"),
                task=EXPERIMENTS[variant],
                evaluators=[
                    execution_status_evaluator,
                    publish_call_evaluator,
                    publish_process_evaluator,
                    tool_arguments_match,
                    rule_slot_evaluator,
                    judge_slot_evaluator,
                ],
                run_evaluators=[aggregate_intent_results],
                max_concurrency=args.max_concurrency,
                metadata=metadata,
            )
        except Exception as exc:  # noqa: BLE001 - 保留单次实验失败信息
            print(f"[ERROR] Langfuse 实验运行失败：{exc}", file=sys.stderr)
            return 2

        result_count = len(getattr(result, "item_results", []) or [])
        print(f"[DONE] {experiment_name}: scored={result_count}, expected={len(selected)}")
        for evaluation in getattr(result, "run_evaluations", []) or []:
            print(f"[RUN-SCORE] {evaluation.name}={evaluation.value}" + (f" ({evaluation.comment})" if evaluation.comment else ""))
        if result_count != len(selected):
            print(
                "[WARN] 有样本未进入 item_results（SDK 会排除 task 抛出异常的样本）；请查看 execution_ok 与任务错误。",
                file=sys.stderr,
            )
        run_url = getattr(result, "dataset_run_url", None)
        if run_url:
            print(f"[URL] {run_url}")

    client.flush()
    print("[DONE] 已提交 Langfuse 实验与评分。")
    return 0


def _variants(value: str) -> list[str]:
    """展开 --variant。"""
    return ["A", "B"] if value == "both" else [value]


if __name__ == "__main__":
    raise SystemExit(main())
