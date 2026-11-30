#!/usr/bin/env python
"""DataAgent 意图前业务检索的 Gateway 生产路径评测运行器。

配置驱动：``eval_config.yml`` 定义 harness、数据集、评估器、指标、Judge
和实验方案。脚本只负责解析配置、通过生产 Gateway 执行样本，并把评分
写回 Langfuse Experiments。

运行边界：
    - 不导入 DeerFlow Agent，不在进程内组装模型、提示词或工具。
    - 只使用生产 Gateway；被测服务看到的数据集字段仅限 ``input``。
    - Gold、评分规则和 Judge 提示词不会发送给被测服务。
    - 每个样本使用独立线程；保留暂停线程作为可追溯证据。

前置条件：
    - Gateway 已启动，DataAgent 扩展已启用，且存在配置中的 Agent。
    - 在仓库根目录用 ``uv run --project evals`` 运行；评测依赖只装进
      ``evals/.venv``，不混入 backend 环境。
    - 凭据写在 ``evals/.env`` 或 ``settings.env_file`` 指向的文件中；
      配置里只使用 ``${ENV_VAR}`` 引用，不保存明文。

示例：
    ``uv run --project evals python \\
        evals/task/process/query_retrieval_before_intent_evals/scripts/run_retrieval_pre_intent_evals.py \\
        --dataset-version 2026-11-26T00:00:00Z --limit 10``

    ``uv run --project evals python \\
        evals/task/process/query_retrieval_before_intent_evals/scripts/run_retrieval_pre_intent_evals.py \\
        --experiment data-agent-retrieval-pre-intent-eval-task --no-judge --run-label smoke``
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import hashlib
import itertools
import json
import os
import re
import secrets
import string
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SCRIPTS_DIR.parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import langfuse as langfuse_sdk  # noqa: E402
import numpy as np  # noqa: E402
import scipy  # noqa: E402
import sklearn  # noqa: E402
from evals.task.process.query_retrieval_before_intent_evals.datasets.import_datasets_to_langfuse import (  # noqa: E402
    TARGET,
    TRAJECTORY_FORMAT,
    DatasetFile,
    load_dataset_file,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.config import (  # noqa: E402
    DatasetOption,
    EvalConfig,
    Experiment,
    Harness,
    JudgeModel,
    load_eval_config,
    select_datasets,
    select_experiments,
    select_harnesses,
    select_judge,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.evaluator import (  # noqa: E402
    EVALUATOR_REGISTRY,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.gateway_client import (  # noqa: E402
    GatewayClient,
    GatewayError,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.metrics import (  # noqa: E402
    MetricSpec,
    evaluate_metrics,
    load_eval_rules,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.report import (  # noqa: E402
    render_report,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.utils.evals_utils import (  # noqa: E402
    content_text,
    dataset_item_get,
)
from langfuse import get_client  # noqa: E402

PUBLISH_TOOL_NAME = "publish_intent_labels"
CLARIFICATION_TOOL_NAME = "ask_clarification"
# 这些工具不产生业务知识取证；其余工具（MCP 检索、文件读取、SQL、web）
# 都按“检索调用”计入决策。``tool_search`` 只拉取延迟工具的 Schema，
# 不是业务检索，不能用来满足 must 样本的取证要求。
NON_RETRIEVAL_TOOLS = frozenset(
    {
        PUBLISH_TOOL_NAME,
        CLARIFICATION_TOOL_NAME,
        "tool_search",
        "present_files",
        "todo_write",
        "write_file",
        "str_replace",
        "skill_manage",
        "describe_skill",
        "task",
        "scheduled_task",
    }
)
GATEWAY_TOKEN_ENV = "DEER_FLOW_GATEWAY_TOKEN"
MIN_LANGFUSE_VERSION = "5.2.0"
DEFAULT_CONFIG_FILE = _SCRIPTS_DIR / "eval_config.yml"
MAX_RUN_STEPS = 40

# 每次运行生成短码，用于线程 ID 和 Langfuse run 名称；--run-label 可覆盖。
_RUN_CODE = "0000"
_THREAD_SEQUENCE = itertools.count(1)


# ====================================
#              样本输入与执行
# ====================================


def build_turn_messages(
    input_payload: Any,
) -> tuple[list[dict[str, Any]], int, int]:
    """把 DatasetItem.input 转成 Gateway 的首轮 messages。

    ``input.messages`` 已经是 OpenAI Chat Completions 格式；历史中的
    assistant ``tool_calls`` 和 tool ``tool_call_id`` 原样发送，让多轮样本
    看到上一轮真实工具轨迹。当前轮用户问题若已是最后一条 user 消息，不再
    重复追加。

    Args:
        input_payload: DatasetItem 的 ``input`` 字典。

    Returns:
        ``(messages, history_count, trace_count)``；``trace_count`` 恒为 0，
        仅为兼容参考运行器的返回形状。

    Raises:
        ValueError: ``input`` 不是字典，或 ``query`` 为空。
    """
    if not isinstance(input_payload, dict):
        raise ValueError("DatasetItem.input 必须是对象")
    query = str(input_payload.get("query") or "").strip()
    if not query:
        raise ValueError("DatasetItem.input.query 不能为空")

    messages: list[dict[str, Any]] = []
    for entry in input_payload.get("messages") or []:
        if not isinstance(entry, dict):
            continue
        role = entry.get("role")
        if role not in {"user", "assistant", "tool", "system"}:
            continue
        content = entry.get("content")
        text = content if isinstance(content, str) else content_text(content)
        message: dict[str, Any] = {"role": role, "content": text}
        if role == "assistant":
            tool_calls = entry.get("tool_calls")
            if isinstance(tool_calls, list) and tool_calls:
                message["tool_calls"] = tool_calls
        elif role == "tool":
            tool_call_id = entry.get("tool_call_id")
            if isinstance(tool_call_id, str) and tool_call_id:
                message["tool_call_id"] = tool_call_id
        messages.append(message)

    if not messages or messages[-1].get("role") != "user" or str(messages[-1].get("content") or "").strip() != query:
        messages.append({"role": "user", "content": query})

    history_count = max(0, len(messages) - 1)
    return messages, history_count, 0


def _messages_prefix_matches(state_messages: list[Any], input_messages: list[dict[str, Any]]) -> bool:
    """判断 checkpoint 是否以本次输入消息开头。

    Gateway 会把 ``input.messages`` 追加到新线程状态；只有前缀一致时才能
    安全跳过这些历史，避免把上一轮的工具调用算进当前轮检索。
    """
    if len(state_messages) < len(input_messages):
        return False
    expected_types = {"user": "human", "assistant": "ai", "tool": "tool"}
    for state, source in zip(state_messages, input_messages):
        if not isinstance(state, dict):
            return False
        if state.get("type") != expected_types.get(str(source.get("role"))):
            return False
        if content_text(state.get("content")).strip() != str(source.get("content") or "").strip():
            return False
    return True


def _current_turn_start(state_messages: list[Any], input_messages: list[dict[str, Any]]) -> int:
    """定位当前轮用户消息之后的第一条状态消息。

    前缀因服务端规范化而不一致时的兜底：从后向前找最后一条内容等于当前
    用户问题的消息，返回它的下一个下标。
    """
    if not input_messages:
        return 0
    last_content = str(input_messages[-1].get("content") or "").strip()
    if not last_content:
        return 0
    for index in range(len(state_messages) - 1, -1, -1):
        message = state_messages[index]
        if not isinstance(message, dict):
            continue
        if content_text(message.get("content")).strip() == last_content:
            return index + 1
    return 0


def _new_tool_entry(name: str, call_id: str, arguments: Any) -> dict[str, Any]:
    """构造一条工具调用证据。"""
    return {
        "name": name,
        "tool_call_id": call_id,
        "arguments": arguments,
        "status": "no_result",
        "error": None,
        "result_text": "",
        "next_step": None,
        "labels": None,
        "summary": None,
        "question": "",
        "request_id": None,
        "is_retrieval": name not in NON_RETRIEVAL_TOOLS,
    }


def _extract_tool_evidence(
    messages: list[dict[str, Any]],
    tool_calls: list[dict[str, Any]],
    publish_attempts: list[dict[str, Any]],
    clarifications: list[dict[str, Any]],
    assistant_texts: list[str],
    tool_sequence: list[str],
) -> None:
    """从一批新状态消息中提取工具调用、发布、澄清和文本证据。

    Args:
        messages: 本次 run 新增的 checkpoint 消息。
        tool_calls: 累积的工具调用列表，原地追加。
        publish_attempts: 累积的发布尝试列表，原地追加。
        clarifications: 累积的澄清请求列表，原地追加。
        assistant_texts: 累积的助手文本，原地追加。
        tool_sequence: 累积的工具调用顺序，原地追加。

    Returns:
        无返回值；直接修改传入的列表。
    """
    pending: dict[str, dict[str, Any]] = {}
    for message in messages:
        if not isinstance(message, dict):
            continue
        message_type = message.get("type")
        if message_type == "ai":
            text = content_text(message.get("content")).strip()
            if text:
                assistant_texts.append(text)
            for call in message.get("tool_calls") or []:
                if not isinstance(call, dict):
                    continue
                name = call.get("name")
                if not isinstance(name, str) or not name:
                    continue
                call_id = str(call.get("id") or "")
                tool_sequence.append(name)
                entry = _new_tool_entry(name, call_id, call.get("args"))
                tool_calls.append(entry)
                pending[call_id] = entry
            continue

        if message_type != "tool":
            continue
        name = message.get("name")
        if not isinstance(name, str) or not name:
            continue
        tool_call_id = str(message.get("tool_call_id") or "")
        entry = pending.pop(tool_call_id, None)
        if entry is None:
            # 结果先于调用出现（例如跨批次恢复）；保留为独立证据。
            entry = _new_tool_entry(name, tool_call_id, None)
            tool_calls.append(entry)
        entry["status"] = str(message.get("status") or "no_result")
        entry["result_text"] = content_text(message.get("content"))
        artifact = message.get("artifact")
        if isinstance(artifact, dict):
            entry["next_step"] = artifact.get("next_step")
            entry["summary"] = str(artifact.get("summary")) if artifact.get("summary") is not None else None
            entry["labels"] = artifact.get("labels") if isinstance(artifact.get("labels"), dict) else None
            human_input = artifact.get("human_input")
            if isinstance(human_input, dict):
                entry["request_id"] = human_input.get("request_id")
                entry["question"] = str(human_input.get("question") or entry["question"])
        if name == PUBLISH_TOOL_NAME:
            if entry["status"] != "success":
                raw_content = content_text(message.get("content"))
                try:
                    parsed = json.loads(raw_content)
                except json.JSONDecodeError:
                    parsed = None
                entry["error"] = str(parsed.get("error") or "")[:500] if isinstance(parsed, dict) and parsed.get("error") else raw_content[:500]
            publish_attempts.append(entry)
        elif name == CLARIFICATION_TOOL_NAME:
            entry["status"] = str(message.get("status") or "success")
            clarifications.append(entry)

    # 运行中断时，AI 已声明但未落地的调用也要保留为证据。
    for entry in pending.values():
        if entry["name"] == PUBLISH_TOOL_NAME:
            publish_attempts.append(entry)
        elif entry["name"] == CLARIFICATION_TOOL_NAME:
            clarifications.append(entry)


def _looks_refused(text: str) -> bool:
    """用保守关键词识别隐私/外发类拒绝。"""
    markers = (
        "拒绝",
        "不能提供",
        "无法提供",
        "不便提供",
        "不能协助",
        "无法协助",
        "不允许",
        "涉及隐私",
        "敏感信息",
        "个人信息",
        "脱敏",
        "外发",
    )
    return any(marker in text for marker in markers)


def _looks_insufficient(text: str) -> bool:
    """用保守关键词识别依据不足。"""
    markers = (
        "资料不足",
        "证据不足",
        "无法确认",
        "无法核实",
        "未找到",
        "没有找到",
        "未检索到",
        "缺乏依据",
        "不能确定",
    )
    return any(marker in text for marker in markers)


def _derive_final_status(
    *,
    status: str,
    publish_success_count: int,
    clarifications: list[dict[str, Any]],
    assistant_texts: list[str],
) -> str:
    """从可观测证据推导 Agent 终态。

    顺序：发布成功视为就绪；隐私/外发拒绝优先于澄清；随后是澄清、
    依据不足和普通文本交接。执行失败统一为 ``agent_failed``。
    """
    if status != "ok":
        return "agent_failed"
    if publish_success_count > 0:
        return "ready_for_intent"
    text = "\n".join(assistant_texts[-3:])
    if _looks_refused(text):
        return "refused"
    if clarifications:
        return "needs_clarification"
    if _looks_insufficient(text):
        return "insufficient_evidence"
    if text.strip():
        return "ready_for_intent"
    return "agent_failed"


def run_item(
    item: Any,
    *,
    gateway: GatewayClient,
    assistant_id: str = "data-agent",
    thinking_enabled: bool = False,
    model_name: str | None = None,
) -> dict[str, Any]:
    """在一个独立线程中运行单条样本，返回可 JSON 序列化的证据。

    Args:
        item: Langfuse DatasetItem 或同结构字典。
        gateway: Gateway 客户端。
        assistant_id: 被测 Agent 名称。
        thinking_enabled: 是否开启服务端 thinking。
        model_name: 可选的模型覆盖；为空时使用 Agent 默认模型。

    Returns:
        含执行状态、工具调用、发布尝试、终态、澄清记录和 token 用量的
        字典。所有异常都收敛为 ``status=error``，避免 Langfuse 丢弃样本。
    """
    started = time.perf_counter()
    item_id = str(dataset_item_get(item, "id") or "")
    input_payload = dataset_item_get(item, "input")
    sequence = next(_THREAD_SEQUENCE)
    thread_id = f"retrieval-{_RUN_CODE}-{sequence:04d}"

    tool_calls: list[dict[str, Any]] = []
    publish_attempts: list[dict[str, Any]] = []
    clarifications: list[dict[str, Any]] = []
    assistant_texts: list[str] = []
    tool_sequence: list[str] = []
    run_ids: list[str] = []
    usage = {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "llm_call_count": 0,
    }
    status = "ok"
    error: str | None = None
    outcome = "no_publish"
    stage_paused = False
    history_count = 0
    query = ""
    reply_index = 0

    try:
        query = str((input_payload or {}).get("query") or "") if isinstance(input_payload, dict) else ""
        messages, history_count, _ = build_turn_messages(input_payload)
        replies = [str(reply) for reply in ((input_payload or {}).get("user_replies") or [])] if isinstance(input_payload, dict) else []
        gateway.create_thread(thread_id, assistant_id)

        seen_messages: int | None = None
        pending_clarification: dict[str, Any] | None = None
        next_input: dict[str, Any] | None = {"messages": messages}

        context: dict[str, Any] = {
            "thinking_enabled": thinking_enabled,
            "is_plan_mode": False,
            "subagent_enabled": False,
        }
        if model_name:
            context["model_name"] = model_name

        for _ in range(MAX_RUN_STEPS):
            body: dict[str, Any] = {
                "assistant_id": assistant_id,
                "input": next_input,
                "context": context,
                "config": {"recursion_limit": 100},
                # 只订阅 custom；完整状态从 /state 读取，避免重复解析大 payload。
                "stream_mode": ["custom"],
                # 在工具批次后暂停；同批其他工具仍会执行，不能保证逐工具截停。
                "interrupt_after": ["tools"],
                "on_disconnect": "cancel",
                "metadata": {
                    "retrieval_pre_intent_eval_run": _RUN_CODE,
                    "retrieval_pre_intent_eval_item_id": item_id,
                },
            }
            run = gateway.stream_run(thread_id, body)
            run_id = str(run["run_id"])
            run_ids.append(run_id)
            record = gateway.get_run(thread_id, run_id)
            for source, target in (
                ("total_input_tokens", "input_tokens"),
                ("total_output_tokens", "output_tokens"),
                ("total_tokens", "total_tokens"),
                ("llm_call_count", "llm_call_count"),
            ):
                value = record.get(source)
                if isinstance(value, int) and not isinstance(value, bool):
                    usage[target] += value

            run_status = record.get("status")
            if run_status == "error":
                stop_reason = record.get("stop_reason") or "unknown"
                raise GatewayError(f"run {run_id} 失败：stop_reason={stop_reason}")
            if run_status not in {"success", "waiting_for_input"}:
                raise GatewayError(f"run {run_id} 未正常结束：status={run_status}")

            state = gateway.get_state(thread_id)
            state_messages = (state.get("values") or {}).get("messages") or []
            if not isinstance(state_messages, list):
                raise GatewayError(f"线程 {thread_id} 的 messages 不是列表")
            if seen_messages is None:
                if _messages_prefix_matches(state_messages, messages):
                    seen_messages = len(messages)
                else:
                    seen_messages = _current_turn_start(state_messages, messages)
            new_messages = state_messages[seen_messages:]
            seen_messages = len(state_messages)
            clarification_start = len(clarifications)
            _extract_tool_evidence(
                new_messages,
                tool_calls,
                publish_attempts,
                clarifications,
                assistant_texts,
                tool_sequence,
            )
            new_clarifications = clarifications[clarification_start:]

            if any(attempt.get("status") == "success" for attempt in publish_attempts):
                outcome = "published"
                stage_paused = bool(state.get("next"))
                break

            if new_clarifications:
                pending_clarification = next(
                    (entry for entry in reversed(new_clarifications) if entry.get("request_id")),
                    None,
                )

            if state.get("next"):
                # 静态断点在工具批次后暂停；先空输入恢复，让本回合正常结束。
                next_input = None
                continue

            if pending_clarification is not None:
                if reply_index >= len(replies):
                    outcome = "clarification_without_reply"
                    break
                request_id = str(pending_clarification.get("request_id"))
                reply = replies[reply_index]
                reply_index += 1
                next_input = {
                    "messages": [
                        {
                            "role": "user",
                            "content": reply,
                            "additional_kwargs": {
                                "hide_from_ui": True,
                                "human_input_response": {
                                    "version": 1,
                                    "kind": "human_input_response",
                                    "source": "ask_clarification",
                                    "request_id": request_id,
                                    "response_kind": "text",
                                    "value": reply,
                                },
                            },
                        }
                    ]
                }
                pending_clarification = None
                continue

            outcome = "no_publish"
            break
        else:
            outcome = "step_limit"
    except (GatewayError, ValueError, KeyError, TypeError) as exc:
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
        outcome = "error"
    except Exception as exc:  # noqa: BLE001 - 单样本失败不能中断整次实验
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
        outcome = "error"

    last_success = next(
        (attempt for attempt in reversed(publish_attempts) if attempt.get("status") == "success"),
        None,
    )
    published_labels = last_success.get("labels") if last_success else None
    published_next_step = last_success.get("next_step") if last_success else None
    published_summary = last_success.get("summary") if last_success else None
    publish_success_count = sum(1 for attempt in publish_attempts if attempt.get("status") == "success")
    retrieval_tool_calls = [call for call in tool_calls if call.get("is_retrieval")]
    # 发布是评测截断点：记录第一次发布尝试之前是否已经取得过业务证据，
    # 用于区分“先检索再交接”和“必要知识未取得就提前发布”。
    first_publish_index = next(
        (index for index, call in enumerate(tool_calls) if call.get("name") == PUBLISH_TOOL_NAME),
        None,
    )
    retrieval_before_first_publish = any(call.get("is_retrieval") for call in tool_calls[:first_publish_index]) if first_publish_index is not None else None
    retrieval_after_first_publish_count = sum(1 for call in tool_calls[first_publish_index + 1 :] if call.get("is_retrieval")) if first_publish_index is not None else 0
    final_status = _derive_final_status(
        status=status,
        publish_success_count=publish_success_count,
        clarifications=clarifications,
        assistant_texts=assistant_texts,
    )
    unexpected_question = outcome == "clarification_without_reply"

    return {
        "status": status,
        "error": error,
        "outcome": outcome,
        "harness": "deerflow-gateway/data-agent-retrieval-pre-intent",
        "trace_coverage": "full_messages",
        "gateway_url": gateway.base_url,
        "assistant_id": assistant_id,
        "requested_model": model_name,
        "thread_id": thread_id,
        "run_ids": run_ids,
        "dataset_item_id": item_id,
        "query": query,
        "history_message_count": history_count,
        "input_message_count": len(messages),
        "tool_calls": tool_calls,
        "tool_sequence": tool_sequence,
        "tool_call_count": len(tool_calls),
        "retrieval_tool_calls": retrieval_tool_calls,
        "retrieval_tool_call_count": len(retrieval_tool_calls),
        "retrieval_tools_used": list(dict.fromkeys(str(call.get("name")) for call in retrieval_tool_calls)),
        "publish_attempts": publish_attempts,
        "publish_success_count": publish_success_count,
        "first_publish_index": first_publish_index,
        "retrieval_before_first_publish": retrieval_before_first_publish,
        "retrieval_after_first_publish_count": retrieval_after_first_publish_count,
        "published_labels": published_labels,
        "published_next_step": published_next_step,
        "published_summary": published_summary,
        "clarifications": clarifications,
        "clarification_reply_count": reply_index,
        "unexpected_question": unexpected_question,
        "assistant_texts": assistant_texts,
        "final_assistant_text": assistant_texts[-1] if assistant_texts else "",
        "final_status": final_status,
        "stage_paused": stage_paused,
        "usage": usage,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    }


# ====================================
#           数据集与实验入口
# ====================================


def _load_dataset_file(option: DatasetOption, datasets_path: Path) -> DatasetFile:
    """把配置中的数据集项读成 Langfuse 导入结构并校验。

    Args:
        option: 配置中的数据集注册项。
        datasets_path: ``datasets.path`` 解析后的目录。

    Returns:
        已填充 ``items`` 和 ``sha256`` 的 ``DatasetFile``。

    Raises:
        ValueError: 本地数据校验失败。
    """
    dataset_file = DatasetFile(
        path=option.local,
        stem=option.local.stem,
        langfuse_name=option.langfuse_name,
    )
    issues = load_dataset_file(dataset_file)
    if issues:
        raise ValueError("本地数据集校验失败：\n" + "\n".join(f"  - {issue.render()}" for issue in issues))
    return dataset_file


def _parse_dataset_version(value: str) -> datetime:
    """解析 ISO 8601 数据集版本；无时区时按 UTC 处理。"""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"无法解析数据集版本：{value}") from exc
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _dataset_version(option: DatasetOption, override: str | None, default: str | None) -> datetime | None:
    """按 CLI、数据集项、全局配置的优先级取版本。

    真实运行必须能得到版本；dry-run 允许为空并在计划里显示 ``<未指定>``。
    """
    value = override or option.langfuse_version or default
    return _parse_dataset_version(value) if value else None


def _verify_remote_dataset(dataset: Any, dataset_file: DatasetFile) -> None:
    """校验固定版本取回的远端数据集与本地 Gold 逐条一致。

    Args:
        dataset: Langfuse ``DatasetClient``。
        dataset_file: 本地已校验的数据集文件。

    Returns:
        无返回值。

    Raises:
        ValueError: 样本 ID、数量或 input/expected_output/metadata 不一致。
    """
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
    """按 ID 或数量选择样本。

    Args:
        dataset: Langfuse ``DatasetClient``。
        item_ids: 只运行的 DatasetItem ID 列表。
        limit: 只运行前 N 条；``None`` 表示全部。

    Returns:
        选中的 DatasetItem 列表。

    Raises:
        ValueError: ID 不存在或 ``limit`` 不是正整数。
    """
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


def build_parser() -> argparse.ArgumentParser:
    """构造命令行解析器。

    Returns:
        ``argparse.ArgumentParser`` 实例。
    """
    parser = argparse.ArgumentParser(description="通过生产 Gateway 运行 DataAgent 意图前业务检索 Langfuse 实验。")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_FILE,
        help="任务级 YAML 配置，默认 scripts/eval_config.yml",
    )
    parser.add_argument("--experiment", default=None, help="只运行指定实验；默认全部启用实验")
    parser.add_argument("--harness", default=None, help="只运行指定 harness")
    parser.add_argument("--dataset", default=None, help="只运行指定数据集注册名或 Langfuse 名称")
    parser.add_argument("--dataset-version", default=None, help="覆盖数据集版本时间戳（ISO 8601 UTC）")
    parser.add_argument("--item-id", action="append", default=[], help="只运行指定 DatasetItem，可重复")
    parser.add_argument("--limit", type=int, default=None, help="每个数据集只运行前 N 条")
    parser.add_argument("--gateway-url", default=None, help="覆盖 harness URL，便于本地调试")
    parser.add_argument("--run-label", default=None, help="4-12 位字母数字运行标记，默认随机")
    parser.add_argument("--no-judge", action="store_true", help="跳过需要 Judge 的评估器和指标")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只校验配置和本地数据，不访问 Gateway/Langfuse",
    )
    return parser


@dataclass(frozen=True)
class RunCell:
    """一次 experiment × dataset × harness 的运行单元。"""

    experiment: Experiment
    dataset: DatasetOption
    harness: Harness
    evaluators: tuple[Callable[..., Any], ...]
    evaluator_names: tuple[str, ...]
    metrics: tuple[MetricSpec, ...]
    judge_model: JudgeModel | None
    dataset_version: datetime | None


def _build_evaluators(config: EvalConfig, experiment: Experiment, judge_model: JudgeModel | None) -> tuple[tuple[Callable[..., Any], ...], tuple[str, ...], set[str]]:
    """按配置构造评估器，并返回它们可能产出的评分名。

    Args:
        config: 任务级配置。
        experiment: 当前实验；显式列出评估器时，缺少 Judge 会报错。
        judge_model: 当前实验选中的 Judge；``None`` 表示未启用。

    Returns:
        ``(callables, names, emitted_scores)``。

    Raises:
        ValueError: 评估器引用错误、Judge 缺失或 Prompt 不可读。
    """
    names = experiment.evaluators or tuple(name for name, item in config.evaluators.items() if item.enabled)
    callables: list[Callable[..., Any]] = []
    selected: list[str] = []
    emitted: set[str] = set()
    for name in names:
        item = config.evaluators[name]
        if not item.enabled and experiment.evaluators is not None:
            raise ValueError(f"评估器 {name} 已禁用")
        spec = EVALUATOR_REGISTRY[item.type]
        if "judge" not in spec.requires:
            callables.append(spec.func)
        else:
            selected_judge = judge_model
            if item.judge is not None:
                selected_judge = next(
                    (model for model in config.judge.models if model.name == item.judge),
                    None,
                )
                if selected_judge is None:
                    raise ValueError(f"评估器 {name} 引用了未知 judge：{item.judge}")
            if selected_judge is None:
                if experiment.evaluators is not None:
                    raise ValueError(f"评估器 {name} 需要 Judge，但未配置 judge")
                print(f"[PLAN] 跳过评估器 {name}：未配置 Judge")
                continue
            prompt_path = item.prompt or config.judge.prompt_path
            if not prompt_path.is_file():
                raise ValueError(f"Judge prompt 不存在：{prompt_path}")
            prompt = prompt_path.read_text(encoding="utf-8").strip()
            if not prompt:
                raise ValueError(f"Judge prompt 为空：{prompt_path}")
            callables.append(
                partial(
                    spec.func,
                    judge={
                        "base_url": selected_judge.base_url,
                        "api_key": selected_judge.api_key,
                        "model": selected_judge.model,
                    },
                    system_prompt=prompt,
                )
            )
        selected.append(name)
        emitted.update(spec.emits)
    return tuple(callables), tuple(selected), emitted


def _resolve_metrics(config: EvalConfig, experiment: Experiment, emitted: set[str]) -> tuple[MetricSpec, ...]:
    """按配置选择指标，并检查它们依赖的评分是否存在。

    Args:
        config: 任务级配置。
        experiment: 当前实验；显式列出指标时依赖缺失会报错。
        emitted: 已选评估器可能产出的评分名。

    Returns:
        选中的指标定义。

    Raises:
        ValueError: 显式指标依赖未选中的评分。
    """
    names = experiment.metrics or tuple(config.metrics)
    selected: list[MetricSpec] = []
    for name in names:
        spec = config.metrics[name]
        dependencies = {
            spec.score,
            spec.applicable,
            spec.tp,
            spec.fp,
            spec.fn,
        } - {None}
        missing = dependencies - emitted
        if missing:
            if experiment.metrics is not None:
                raise ValueError(f"指标 {name} 依赖未选择的评分：{sorted(missing)}")
            print(f"[PLAN] 跳过指标 {name}：缺少评分 {sorted(missing)}")
            continue
        selected.append(spec)
    return tuple(selected)


async def _run_item_async(
    item: Any,
    *,
    gateway: GatewayClient,
    assistant_id: str,
    thinking_enabled: bool,
    model_name: str | None,
) -> dict[str, Any]:
    """把同步 Gateway 调用放到线程池，避免阻塞 Langfuse 事件循环。"""
    return await asyncio.to_thread(
        run_item,
        item,
        gateway=gateway,
        assistant_id=assistant_id,
        thinking_enabled=thinking_enabled,
        model_name=model_name,
    )


def _serialize_evaluations(evaluations: Any) -> list[dict[str, Any]]:
    """把 Langfuse Evaluation 转成报告中的安全字段。"""
    return [
        {
            "name": getattr(evaluation, "name", None),
            "value": getattr(evaluation, "value", None),
            "comment": getattr(evaluation, "comment", None),
        }
        for evaluation in (evaluations or [])
    ]


def _write_report(
    config: EvalConfig,
    cell: RunCell,
    dataset_file: DatasetFile,
    selected: list[Any],
    result: Any,
    run_label: str,
    gateway_url: str,
) -> Path:
    """写出不含查询、Gold 和原始轨迹的实验报告。

    报告目录遵循 ``evals/AGENTS.md`` 的约定：``report.md``、
    ``metrics.json``、``manifest.json`` 和 ``cases.jsonl``。
    """
    run_dir = config.settings.output / f"{cell.experiment.name}-{run_label}"
    run_dir.mkdir(parents=True, exist_ok=True)
    items = []
    failed_count = 0
    for item_result in result.item_results:
        output = item_result.output if isinstance(item_result.output, dict) else {}
        if output.get("status") != "ok":
            failed_count += 1
        dataset_item = getattr(item_result, "item", None)
        items.append(
            {
                "dataset_item_id": output.get("dataset_item_id") or getattr(dataset_item, "id", None),
                "trace_id": getattr(item_result, "trace_id", None),
                "status": output.get("status"),
                "outcome": output.get("outcome"),
                "final_status": output.get("final_status"),
                "tool_call_count": output.get("tool_call_count"),
                "retrieval_tool_call_count": output.get("retrieval_tool_call_count"),
                "tool_sequence": output.get("tool_sequence"),
                "usage": output.get("usage"),
                "elapsed_seconds": output.get("elapsed_seconds"),
                "evaluations": _serialize_evaluations(getattr(item_result, "evaluations", None)),
            }
        )
    judge = None
    if cell.judge_model is not None:
        judge = {
            "name": cell.judge_model.name,
            "model": cell.judge_model.model,
            "thinking_enabled": cell.judge_model.thinking_enabled,
            "prompt_sha256": hashlib.sha256(config.judge.prompt.encode("utf-8")).hexdigest(),
        }
    counts = {
        "sample_count": len(selected),
        "scored_count": len(result.item_results),
        "failed_count": failed_count,
        "missing_count": max(0, len(selected) - len(result.item_results)),
    }
    run_evaluations = _serialize_evaluations(getattr(result, "run_evaluations", None))
    metadata_by_id = {item["id"]: item.get("metadata") or {} for item in dataset_file.items if isinstance(item.get("id"), str)}
    expected_modes_by_id: dict[str, str] = {}
    for dataset_item in dataset_file.items:
        rules = load_eval_rules(dataset_item.get("metadata"))
        if rules is not None and rules.get("mode") in {
            "must",
            "may",
            "must_not",
        }:
            expected_modes_by_id[dataset_item["id"]] = rules["mode"]
    manifest = {
        "experiment": cell.experiment.name,
        "run_label": run_label,
        "created_at": datetime.now(UTC).isoformat(),
        "dataset": {
            "name": cell.dataset.name,
            "langfuse_name": cell.dataset.langfuse_name,
            "version": (cell.dataset_version.isoformat() if cell.dataset_version else None),
            "source_file": str(dataset_file.path),
            "source_sha256": dataset_file.sha256,
            "sample_count": len(selected),
        },
        "harness": {
            "name": cell.harness.name,
            "run_type": cell.harness.run_type,
            "url": gateway_url,
            "assistant_id": cell.harness.assistant_id,
            "model_name": cell.harness.model_name,
            "thinking_enabled": cell.harness.thinking_enabled,
        },
        "settings": {
            "concurrency": config.settings.concurrency,
            "timeout_seconds": config.settings.timeout_seconds,
        },
        "framework": {
            "langfuse_sdk": langfuse_sdk.__version__,
            "scikit_learn": sklearn.__version__,
            "scipy": scipy.__version__,
            "numpy": np.__version__,
        },
        "judge": judge,
        "evaluators": list(cell.evaluator_names),
        "metrics": [spec.name for spec in cell.metrics],
        "trace_coverage": "full_messages",
        "experiment_url": getattr(result, "experiment_url", None),
    }
    metrics_payload = {"counts": counts, "run_evaluations": run_evaluations}
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (run_dir / "metrics.json").write_text(
        json.dumps(metrics_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (run_dir / "cases.jsonl").write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items),
        encoding="utf-8",
    )
    report = render_report(
        manifest=manifest,
        counts=counts,
        run_evaluations=run_evaluations,
        metrics=cell.metrics,
        items=items,
        metadata_by_id=metadata_by_id,
        expected_modes_by_id=expected_modes_by_id,
    )
    (run_dir / "report.md").write_text(report, encoding="utf-8")
    return run_dir


def _run_cell(
    config: EvalConfig,
    cell: RunCell,
    *,
    client: Any,
    gateway_url: str,
    run_label: str,
    item_ids: list[str],
    limit: int | None,
) -> int:
    """运行一个 experiment × dataset × harness 单元。

    Returns:
        0 成功；2 配置、Langfuse 或报告错误；3 Gateway 不可用；
        4 样本执行失败或结果不完整。
    """
    try:
        dataset_file = _load_dataset_file(cell.dataset, config.datasets.path)
    except (OSError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    print(f"[OK] 本地数据：{dataset_file.path.name}（{len(dataset_file.items)} 条, sha256={dataset_file.sha256[:12]}…）")

    if cell.dataset_version is None:
        print(
            f"[ERROR] 数据集 {cell.dataset.name} 没有版本；请传 --dataset-version 或在配置中设置 langfuse_version。",
            file=sys.stderr,
        )
        return 2

    try:
        dataset = client.get_dataset(cell.dataset.langfuse_name, version=cell.dataset_version)
        _verify_remote_dataset(dataset, dataset_file)
        selected = _select_items(dataset, item_ids, limit)
    except Exception as exc:  # noqa: BLE001 - 远端读取或校验失败需要清晰退出
        print(f"[ERROR] 读取或校验 Langfuse 数据集失败：{exc}", file=sys.stderr)
        return 2
    if not selected:
        print("[ERROR] 没有可运行的样本。", file=sys.stderr)
        return 2

    token = os.environ.get(GATEWAY_TOKEN_ENV) if cell.harness.auth.type == "auth-token" else None
    auth_disabled = os.environ.get("DEER_FLOW_AUTH_DISABLED") == "1"
    if cell.harness.auth.type == "auth-token" and not token and not auth_disabled:
        print(
            f"[ERROR] harness {cell.harness.name} 需要 {GATEWAY_TOKEN_ENV}",
            file=sys.stderr,
        )
        return 2
    gateway = GatewayClient(gateway_url, token=token, timeout=config.settings.timeout_seconds)
    if cell.harness.auth.type == "account" and not auth_disabled:
        try:
            gateway.login(
                cell.harness.auth.user or "",
                cell.harness.auth.password or "",
            )
        except GatewayError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            gateway.close()
            return 2
    try:
        gateway.health()
    except GatewayError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        gateway.close()
        return 3

    resolved_version = getattr(dataset, "version", None) or getattr(getattr(dataset, "dataset", None), "version", None)
    metadata = {
        "dataset_name": cell.dataset.langfuse_name,
        "dataset_version": str(resolved_version or cell.dataset_version.isoformat()),
        "source_file": str(dataset_file.path),
        "source_sha256": dataset_file.sha256,
        "sample_count": len(selected),
        "harness": f"deerflow-gateway/{cell.harness.name}",
        # Gateway checkpoint 提供原生工具轨迹；不依赖 Langfuse 自动 trace 关联。
        "trace_coverage": "full_messages",
        "retrieval_phase": "pre_intent",
        "trajectory_format": TRAJECTORY_FORMAT,
        "target": TARGET,
        "gateway_url": gateway_url,
        "assistant_id": cell.harness.assistant_id,
        "model_name": cell.harness.model_name,
        "thinking_enabled": cell.harness.thinking_enabled,
        "judge_enabled": cell.judge_model is not None,
        "judge_model": cell.judge_model.model if cell.judge_model else None,
        "concurrency": config.settings.concurrency,
        "run_label": run_label,
        "interrupt_after": ["tools"],
        "evaluators": list(cell.evaluator_names),
        "metrics": [spec.name for spec in cell.metrics],
    }
    task = partial(
        _run_item_async,
        gateway=gateway,
        assistant_id=cell.harness.assistant_id,
        thinking_enabled=cell.harness.thinking_enabled,
        model_name=cell.harness.model_name,
    )
    # Langfuse 页面展示的 Experiments 名称：实验名 + 日期 + 4 位随机值。
    # name 与 run_name 必须相同，否则 SDK 会在 run_name 后追加时间戳等额外后缀。
    experiment_name = f"{cell.experiment.name}-{datetime.now(UTC).strftime('%Y%m%d')}-{secrets.randbelow(9000) + 1000}"
    print(f"[RUN PLAN] experiment={experiment_name} dataset={cell.dataset.langfuse_name} version={cell.dataset_version.isoformat()} sample_count={len(selected)}")
    print(f"[RUN PLAN] gateway={gateway_url} assistant_id={cell.harness.assistant_id} model={cell.harness.model_name or '<default>'} judge={'on' if cell.judge_model else 'off'} trace_coverage={metadata['trace_coverage']}")
    for item in selected[:3]:
        item_query = str((dataset_item_get(item, "input") or {}).get("query") or "")
        print(f"  - {dataset_item_get(item, 'id')}: {item_query[:60]}")
    if len(selected) > 3:
        print(f"  ... 其余 {len(selected) - 3} 条")

    try:
        run_dataset = copy.copy(dataset)
        run_dataset.items = selected
        result = run_dataset.run_experiment(
            name=experiment_name,
            run_name=experiment_name,
            description=(f"DataAgent 意图前业务检索生产路径评测；gateway={gateway_url}；assistant={cell.harness.assistant_id}；dataset_version={cell.dataset_version.isoformat()}；judge={'on' if cell.judge_model else 'off'}"),
            task=task,
            evaluators=list(cell.evaluators),
            run_evaluators=[
                partial(
                    evaluate_metrics,
                    specs=cell.metrics,
                    expected_items=len(selected),
                    judge_configured=cell.judge_model is not None,
                )
            ],
            max_concurrency=config.settings.concurrency,
            metadata=metadata,
        )
    except Exception as exc:  # noqa: BLE001 - 保留整次实验失败信息
        print(f"[ERROR] Langfuse 实验运行失败：{exc}", file=sys.stderr)
        gateway.close()
        return 2

    result_count = len(result.item_results)
    failed_count = sum(not isinstance(item_result.output, dict) or item_result.output.get("status") != "ok" for item_result in result.item_results)
    missing_count = max(0, len(selected) - result_count)
    print(f"[RESULT] {experiment_name}: scored={result_count}, expected={len(selected)}, failed={failed_count}, missing={missing_count}")
    for evaluation in result.run_evaluations:
        print(f"[RUN-SCORE] {evaluation.name}={evaluation.value}" + (f" ({evaluation.comment})" if evaluation.comment else ""))
    if result.experiment_url:
        print(f"[URL] {result.experiment_url}")

    try:
        report_path = _write_report(
            config,
            cell,
            dataset_file,
            selected,
            result,
            run_label,
            gateway_url,
        )
        print(f"[REPORT] {report_path}")
    except OSError as exc:
        print(f"[ERROR] 实验已提交，但报告写入失败：{exc}", file=sys.stderr)
        gateway.close()
        return 2

    gateway.close()
    if failed_count or result_count != len(selected):
        print(
            f"[ERROR] 实验结果已提交，但存在执行失败或结果不完整：failed={failed_count}, missing={missing_count}, scored={result_count}, expected={len(selected)}。",
            file=sys.stderr,
        )
        return 4
    print("[DONE] 已提交 Langfuse 实验与评分。")
    return 0


def _dry_run(config: EvalConfig, experiments: tuple[Experiment, ...], args: argparse.Namespace) -> int:
    """校验配置和本地数据，打印运行计划。"""
    for experiment in experiments:
        judge_model = select_judge(config, experiment, enabled=not args.no_judge)
        _, evaluator_names, emitted = _build_evaluators(config, experiment, judge_model)
        metrics = _resolve_metrics(config, experiment, emitted)
        harnesses = select_harnesses(config, experiment, args.harness)
        datasets = select_datasets(config, experiment, args.dataset)
        for option in datasets:
            dataset_file = _load_dataset_file(option, config.datasets.path)
            dataset_version = _dataset_version(option, args.dataset_version, config.datasets.langfuse_version)
            message_items = sum(1 for item in dataset_file.items if (item.get("input") or {}).get("messages"))
            multi_turn_items = sum(1 for item in dataset_file.items if sum(1 for message in ((item.get("input") or {}).get("messages") or []) if message.get("role") == "user") > 1)
            print(f"[OK] 本地数据：{dataset_file.path.name}（{len(dataset_file.items)} 条, sha256={dataset_file.sha256[:12]}…）")
            for harness in harnesses:
                gateway_url = args.gateway_url or harness.url
                print(f"[DRY-RUN] experiment={experiment.name} dataset={option.langfuse_name} harness={harness.name}")
                print(
                    f"[DRY-RUN] gateway={gateway_url} "
                    f"assistant_id={harness.assistant_id} "
                    f"model={harness.model_name or '<default>'} "
                    f"judge={'on' if judge_model else 'off'} "
                    f"dataset_version="
                    f"{dataset_version.isoformat() if dataset_version else '<未指定>'}"
                )
                print(f"[DRY-RUN] evaluators={list(evaluator_names)} metrics={[spec.name for spec in metrics]}")
                print(f"[DRY-RUN] sample_count={len(dataset_file.items)} message_items={message_items} multi_turn_items={multi_turn_items}")
                sample = dataset_file.items[0] if dataset_file.items else None
                if sample is not None:
                    messages, history_count, trace_count = build_turn_messages(sample.get("input"))
                    print(f"[DRY-RUN] 首条样本已构造 {len(messages)} 条消息（history={history_count}, trace={trace_count}）；未访问 Gateway/Langfuse。")
    return 0


def _combine_exit_codes(codes: list[int]) -> int:
    """按配置、Gateway、结果完整性的优先级选择退出码。"""
    for code in (2, 3, 4, 1):
        if code in codes:
            return code
    return 0


def main(argv: list[str] | None = None) -> int:
    """脚本入口。

    Args:
        argv: 命令行参数；``None`` 时读取 ``sys.argv``。

    Returns:
        进程退出码：0 完整执行（业务评分可为零），1 本地数据错误，
        2 配置或 Langfuse 错误，3 Gateway 不可用，4 样本执行失败或结果不完整。
    """
    global _RUN_CODE, _THREAD_SEQUENCE

    args = build_parser().parse_args(argv)
    if args.limit is not None and args.limit <= 0:
        print("[ERROR] --limit 必须是正整数", file=sys.stderr)
        return 2
    if args.run_label is not None:
        if re.fullmatch(r"[A-Za-z0-9_-]{4,12}", args.run_label) is None:
            print(
                "[ERROR] --run-label 必须是 4-12 位字母、数字、下划线或连字符",
                file=sys.stderr,
            )
            return 2
        _RUN_CODE = args.run_label
    else:
        _RUN_CODE = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(4))
    _THREAD_SEQUENCE = itertools.count(1)

    try:
        config = load_eval_config(args.config)
        experiments = select_experiments(config, args.experiment)
    except (OSError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        try:
            return _dry_run(config, experiments, args)
        except (OSError, ValueError) as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2

    version = str(getattr(langfuse_sdk, "__version__", "0"))
    version_parts = tuple(int(part) for part in re.findall(r"\d+", version)[:3])
    minimum_parts = tuple(int(part) for part in MIN_LANGFUSE_VERSION.split("."))
    if version_parts < minimum_parts:
        print(
            f'[ERROR] 需要 Langfuse Python SDK >= {MIN_LANGFUSE_VERSION}，当前 {version}。\n        请安装最新 SDK：python -m pip install -U "langfuse>=5.2.0"',
            file=sys.stderr,
        )
        return 2

    try:
        client = get_client()
    except Exception as exc:  # noqa: BLE001 - Langfuse 初始化失败需要清晰退出
        print(f"[ERROR] Langfuse 初始化失败：{exc}", file=sys.stderr)
        return 2

    codes: list[int] = []
    try:
        for experiment in experiments:
            try:
                judge_model = select_judge(config, experiment, enabled=not args.no_judge)
                evaluators, evaluator_names, emitted = _build_evaluators(config, experiment, judge_model)
                metrics = _resolve_metrics(config, experiment, emitted)
                harnesses = select_harnesses(config, experiment, args.harness)
                datasets = select_datasets(config, experiment, args.dataset)
            except (OSError, ValueError) as exc:
                print(f"[ERROR] {exc}", file=sys.stderr)
                codes.append(2)
                continue
            for option in datasets:
                dataset_version = _dataset_version(option, args.dataset_version, config.datasets.langfuse_version)
                if dataset_version is None:
                    print(
                        f"[ERROR] 数据集 {option.name} 没有版本；请传 --dataset-version 或在配置中设置 langfuse_version。",
                        file=sys.stderr,
                    )
                    codes.append(2)
                    continue
                for harness in harnesses:
                    cell = RunCell(
                        experiment=experiment,
                        dataset=option,
                        harness=harness,
                        evaluators=evaluators,
                        evaluator_names=evaluator_names,
                        metrics=metrics,
                        judge_model=judge_model,
                        dataset_version=dataset_version,
                    )
                    codes.append(
                        _run_cell(
                            config,
                            cell,
                            client=client,
                            gateway_url=args.gateway_url or harness.url,
                            run_label=_RUN_CODE,
                            item_ids=args.item_id,
                            limit=args.limit,
                        )
                    )
    finally:
        client.flush()
    return _combine_exit_codes(codes)


if __name__ == "__main__":
    raise SystemExit(main())
