"""Gateway 生产路径意图评测的离线回归测试。

测试不访问 Gateway、Langfuse 或真实模型，只覆盖：
- SSE 解析和 run_id 提取
- 消息构造、冻结轨迹注入和澄清回复协议
- 发布证据提取与静态断点恢复
- must/must_not、参数、Slot、Judge 和 Run 级汇总
"""

from __future__ import annotations

import copy
import io
import itertools
import json
import os
import sys
import tempfile
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import numpy as np
from langfuse.experiment import Evaluation, ExperimentItemResult, ExperimentResult

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from evals.task.process.intent_evals.datasets.import_datasets_to_langfuse import (  # noqa: E402
    DEFAULT_DATASETS_DIR,
    DatasetFile,
    discover_dataset_files,
    load_dataset_file,
    load_env_file,
)
from evals.task.process.intent_evals.scripts import evaluator as evaluator_module  # noqa: E402
from evals.task.process.intent_evals.scripts import (
    gateway_client,  # noqa: E402
    metrics,  # noqa: E402
)
from evals.task.process.intent_evals.scripts import run_intent_evals as runner  # noqa: E402
from evals.task.process.intent_evals.scripts.gateway_client import (
    GatewayClient,
    GatewayError,
)  # noqa: E402

PUBLISH = "publish_intent_labels"
CLARIFICATION = "ask_clarification"
MASTER_LANGFUSE_NAME = "intent_evals/intent_master_v01"


def load_master_dataset() -> DatasetFile:
    """发现并校验本地 master 数据集。

    Returns:
        已通过校验的 ``DatasetFile``。
    """
    dataset_file = next(item for item in discover_dataset_files(DEFAULT_DATASETS_DIR) if item.langfuse_name == MASTER_LANGFUSE_NAME)
    issues = load_dataset_file(dataset_file, allow_easy=False)
    if issues:
        raise AssertionError([issue.render() for issue in issues])
    return dataset_file


MASTER_DATASET = load_master_dataset()
MUST_ITEM = next(item for item in MASTER_DATASET.items if item["expected_output"]["value"][0]["mode"] == "must")
GOLD_ARGUMENTS = copy.deepcopy(MUST_ITEM["expected_output"]["value"][0]["arguments"])
GOLD_LABELS = copy.deepcopy(GOLD_ARGUMENTS["labels"])


def must_expectation() -> dict:
    """构造 must 期望。

    Returns:
        含 Gold 参数的工具调用期望。
    """
    return {
        "kind": "tool_call",
        "target": PUBLISH,
        "mode": "must",
        "arguments": copy.deepcopy(GOLD_ARGUMENTS),
    }


def must_not_expectation() -> dict:
    """构造 must_not 期望。

    Returns:
        不含参数的工具调用期望。
    """
    return {
        "kind": "tool_call",
        "target": PUBLISH,
        "mode": "must_not",
        "arguments": None,
    }


def output_with_publish() -> dict:
    """构造成功发布的 task 输出。

    Returns:
        含生产 artifact 标签和下一轮流程的输出字典。
    """
    arguments = copy.deepcopy(GOLD_ARGUMENTS)
    return {
        "status": "ok",
        "error": None,
        "outcome": "published",
        "publish_attempts": [
            {
                "name": PUBLISH,
                "tool_call_id": "call-1",
                "arguments": arguments,
                "status": "success",
                "error": None,
                "next_step": arguments["next_step"],
                "labels": copy.deepcopy(arguments["labels"]),
            }
        ],
        "published_labels": copy.deepcopy(arguments["labels"]),
        "published_next_step": arguments["next_step"],
        "clarifications": [],
        "unexpected_question": False,
    }


def evaluation_values(evaluations) -> dict[str, float]:
    """把评分列表转成名称到数值的字典。

    Args:
        evaluations: Langfuse ``Evaluation`` 列表。

    Returns:
        名称到数值的映射。
    """
    return {evaluation.name: evaluation.value for evaluation in evaluations}


def publish_ai_message(call_id: str = "call-p") -> dict:
    """构造 AI 发布工具调用消息。

    Args:
        call_id: 工具调用 ID。

    Returns:
        Gateway 序列化后的 AI 消息。
    """
    return {
        "type": "ai",
        "content": "",
        "tool_calls": [
            {
                "name": PUBLISH,
                "args": {
                    "labels": copy.deepcopy(GOLD_LABELS),
                    "next_step": "auto_continue",
                },
                "id": call_id,
            }
        ],
    }


def publish_tool_message(call_id: str = "call-p", *, status: str = "success") -> dict:
    """构造发布工具结果消息。

    Args:
        call_id: 对应工具调用 ID。
        status: ``success`` 或 ``error``。

    Returns:
        Gateway 序列化后的 ToolMessage。
    """
    if status == "success":
        artifact = {
            "labels": copy.deepcopy(GOLD_LABELS),
            "next_step": "auto_continue",
            "summary": None,
        }
        content = json.dumps(
            {"ok": True, "next_step": "auto_continue", "message": "ok"},
            ensure_ascii=False,
        )
    else:
        artifact = None
        content = json.dumps({"ok": False, "error": "labels.query_title 不能为空"}, ensure_ascii=False)
    return {
        "type": "tool",
        "name": PUBLISH,
        "tool_call_id": call_id,
        "status": status,
        "content": content,
        "artifact": artifact,
    }


def clarification_messages() -> list[dict]:
    """构造一次澄清请求的 AI 和工具消息。

    Returns:
        两条 Gateway 序列化消息。
    """
    return [
        {
            "type": "ai",
            "content": "请问时间范围？",
            "tool_calls": [
                {
                    "name": CLARIFICATION,
                    "args": {"question": "时间范围？"},
                    "id": "call-q",
                }
            ],
        },
        {
            "type": "tool",
            "name": CLARIFICATION,
            "tool_call_id": "call-q",
            "status": None,
            "content": "时间范围？",
            "artifact": {"human_input": {"request_id": "req-1", "question": "时间范围？"}},
        },
    ]


class FakeGateway:
    """按脚本返回 run 状态和线程状态的 Gateway 替身。"""

    base_url = "http://gateway.test"

    def __init__(self, runs: list[dict]) -> None:
        """初始化替身。

        Args:
            runs: 每次 run 的 ``run_status``、``next`` 和累积 ``messages``。
        """
        self.runs = runs
        self.index = -1
        self.bodies: list[dict] = []
        self.created: list[str] = []
        self.created_assistants: list[str | None] = []

    def create_thread(self, thread_id: str, assistant_id: str | None = None) -> None:
        """记录创建的线程 ID。

        Args:
            thread_id: 线程 ID。
            assistant_id: 线程绑定的 Agent。
        """
        self.created.append(thread_id)
        self.created_assistants.append(assistant_id)

    def stream_run(self, thread_id: str, body: dict) -> dict:
        """记录请求体并返回固定 run_id。"""
        self.index += 1
        self.bodies.append(body)
        return {"run_id": f"run-{self.index + 1}", "event_counts": {"end": 1}}

    def get_run(self, thread_id: str, run_id: str) -> dict:
        """返回当前 run 的状态和 token 用量。"""
        return {
            "status": self.runs[self.index]["run_status"],
            "total_input_tokens": 10,
            "total_output_tokens": 5,
            "total_tokens": 15,
            "llm_call_count": 1,
            "stop_reason": None,
        }

    def get_state(self, thread_id: str) -> dict:
        """返回当前 run 后的线程状态。"""
        spec = self.runs[self.index]
        return {
            "values": {"messages": copy.deepcopy(spec["messages"])},
            "next": spec.get("next", []),
        }


def sample_item(**input_overrides) -> dict:
    """构造一条最小数据集样本。

    Args:
        **input_overrides: 覆盖 ``input`` 中的字段。

    Returns:
        Langfuse DatasetItem 形状的字典。
    """
    input_payload = {
        "query": "查询患者",
        "conversation_history": [],
        "trace": [],
        "user_replies": [],
        **input_overrides,
    }
    return {"id": "item-1", "input": input_payload}


class SSEParsingTests(unittest.TestCase):
    """验证 SSE 解析和 run_id 提取。"""

    def test_parse_events_and_ignore_heartbeat(self) -> None:
        response = SimpleNamespace(
            iter_lines=lambda: iter(
                [
                    ": heartbeat",
                    "event: metadata",
                    'data: {"run_id": "r1"}',
                    "",
                    "event: end",
                    "data: {}",
                    "",
                ]
            )
        )
        self.assertEqual(
            list(gateway_client.iter_sse(response)),
            [("metadata", {"run_id": "r1"}), ("end", {})],
        )

    def test_invalid_json_raises(self) -> None:
        response = SimpleNamespace(iter_lines=lambda: iter(["event: values", "data: {bad", ""]))
        with self.assertRaises(GatewayError):
            list(gateway_client.iter_sse(response))

    def test_run_id_from_content_location(self) -> None:
        self.assertEqual(gateway_client._run_id_from_location("/api/threads/t1/runs/r1"), "r1")
        self.assertEqual(gateway_client._run_id_from_location("/api/threads/t1/runs/r1/"), "r1")
        self.assertIsNone(gateway_client._run_id_from_location(None))

    def test_loopback_url_uses_localhost(self) -> None:
        self.assertEqual(
            gateway_client._canonical_loopback_url("http://127.0.0.1:2026"),
            "http://localhost:2026",
        )
        self.assertEqual(
            gateway_client._canonical_loopback_url("http://gateway.test"),
            "http://gateway.test",
        )

    def test_stream_run_uses_production_route(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.path, "/api/threads/t1/runs/stream")
            return httpx.Response(
                200,
                text="event: metadata\ndata: {}\n\nevent: end\ndata: {}\n\n",
                headers={"content-location": "/api/threads/t1/runs/run-1"},
            )

        client = GatewayClient("http://gateway.test")
        client._client.close()
        client._client = httpx.Client(
            base_url="http://gateway.test",
            transport=httpx.MockTransport(handler),
        )
        try:
            result = client.stream_run("t1", {"assistant_id": "data-agent"})
        finally:
            client.close()
        self.assertEqual(result["run_id"], "run-1")
        self.assertEqual(result["event_counts"], {"metadata": 1, "end": 1})


class MessageTests(unittest.TestCase):
    """验证被测服务只看到 input，冻结轨迹不伪装成 ToolMessage。"""

    def test_history_trace_and_query(self) -> None:
        item = sample_item(
            conversation_history=[
                {"role": "user", "content": "上一个问题"},
                {"role": "assistant", "content": "上一个回答"},
            ],
            trace=[
                {
                    "role": "assistant",
                    "message": "正在查询<tool-call>query_database</tool-call>",
                },
                {
                    "role": "tool",
                    "message": '<tool-response>{"status":"error"}</tool-response>',
                },
            ],
        )
        item["expected_output"] = {"secret": "不应出现在消息里"}
        messages, history_count, trace_count = runner.build_turn_messages(item["input"])
        self.assertEqual([message["role"] for message in messages], ["user", "assistant", "user"])
        self.assertEqual(history_count, 2)
        self.assertEqual(trace_count, 2)
        self.assertIn("冻结的工具轨迹", messages[-1]["content"])
        self.assertIn("query_database", messages[-1]["content"])
        self.assertIn("查询患者", messages[-1]["content"])
        self.assertNotIn("不应出现在消息里", str(messages))

    def test_empty_query_raises(self) -> None:
        with self.assertRaises(ValueError):
            runner.build_turn_messages({"query": "  "})


class RunItemTests(unittest.TestCase):
    """验证生产证据提取、断点恢复和澄清协议。"""

    def setUp(self) -> None:
        runner._RUN_CODE = "test"
        runner._THREAD_SEQUENCE = itertools.count(1)

    def test_publish_is_captured_from_checkpoint(self) -> None:
        gateway = FakeGateway(
            [
                {
                    "run_status": "waiting_for_input",
                    "next": ["model"],
                    "messages": [publish_ai_message(), publish_tool_message()],
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["status"], "ok")
        self.assertEqual(output["outcome"], "published")
        self.assertEqual(output["trace_coverage"], "output_only")
        self.assertEqual(output["publish_success_count"], 1)
        self.assertEqual(output["published_labels"], GOLD_LABELS)
        self.assertEqual(output["published_next_step"], "auto_continue")
        self.assertTrue(output["stage_paused"])
        self.assertEqual(output["run_ids"], ["run-1"])
        self.assertEqual(output["usage"]["total_tokens"], 15)
        self.assertEqual(gateway.created, ["intent-test-0001"])
        self.assertEqual(gateway.created_assistants, ["data-agent"])
        self.assertEqual(gateway.bodies[0]["interrupt_after"], ["tools"])

    def test_failed_publish_resumes_with_null_input_and_retries(self) -> None:
        first_messages = [
            publish_ai_message("call-1"),
            publish_tool_message("call-1", status="error"),
        ]
        gateway = FakeGateway(
            [
                {
                    "run_status": "waiting_for_input",
                    "next": ["model"],
                    "messages": first_messages,
                },
                {
                    "run_status": "success",
                    "next": [],
                    "messages": [
                        *first_messages,
                        publish_ai_message("call-2"),
                        publish_tool_message("call-2"),
                    ],
                },
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["status"], "ok")
        self.assertEqual(output["outcome"], "published")
        self.assertEqual(len(output["publish_attempts"]), 2)
        self.assertEqual(output["publish_attempts"][0]["status"], "error")
        self.assertIn("query_title", output["publish_attempts"][0]["error"])
        self.assertIsNone(gateway.bodies[1]["input"])
        self.assertEqual(output["usage"]["total_tokens"], 30)

    def test_clarification_reply_uses_human_input_protocol(self) -> None:
        first_messages = clarification_messages()
        gateway = FakeGateway(
            [
                {"run_status": "success", "next": [], "messages": first_messages},
                {
                    "run_status": "waiting_for_input",
                    "next": ["model"],
                    "messages": [
                        *first_messages,
                        {"type": "human", "content": "按2024年"},
                        publish_ai_message(),
                        publish_tool_message(),
                    ],
                },
            ]
        )
        output = runner.run_item(sample_item(user_replies=["按2024年"]), gateway=gateway)
        self.assertEqual(output["outcome"], "published")
        self.assertEqual(output["clarification_reply_count"], 1)
        self.assertEqual(len(output["clarifications"]), 1)
        self.assertEqual(output["clarifications"][0]["request_id"], "req-1")
        reply = gateway.bodies[1]["input"]["messages"][0]
        self.assertEqual(reply["content"], "按2024年")
        self.assertEqual(reply["additional_kwargs"]["human_input_response"]["request_id"], "req-1")
        self.assertTrue(reply["additional_kwargs"]["hide_from_ui"])

    def test_clarification_without_reply_is_not_fabricated(self) -> None:
        gateway = FakeGateway(
            [
                {
                    "run_status": "success",
                    "next": [],
                    "messages": clarification_messages(),
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["status"], "ok")
        self.assertEqual(output["outcome"], "clarification_without_reply")
        self.assertTrue(output["unexpected_question"])
        self.assertEqual(output["clarification_reply_count"], 0)
        self.assertEqual(len(gateway.bodies), 1)

    def test_missing_publish_records_empty_prediction(self) -> None:
        gateway = FakeGateway(
            [
                {
                    "run_status": "success",
                    "next": [],
                    "messages": [{"type": "ai", "content": "无法处理该问题", "tool_calls": []}],
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["outcome"], "no_publish")
        self.assertEqual(output["publish_attempts"], [])
        self.assertIsNone(output["published_labels"])

    def test_gateway_error_is_captured(self) -> None:
        class FailingGateway(FakeGateway):
            def stream_run(self, thread_id: str, body: dict) -> dict:
                raise GatewayError("connect failed")

        output = runner.run_item(sample_item(), gateway=FailingGateway([]))
        self.assertEqual(output["status"], "error")
        self.assertEqual(output["outcome"], "error")
        self.assertEqual(output["trace_coverage"], "output_only")
        self.assertIn("connect failed", output["error"])


class EvaluatorTests(unittest.TestCase):
    """验证评分口径、分母和 Judge 可用性。"""

    def test_publish_call_must_present(self) -> None:
        scores = evaluator_module.publish_call_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["publish_call_applicable"], 1.0)
        self.assertEqual(values["publish_call_correct"], 1.0)

    def test_publish_call_must_missing(self) -> None:
        scores = evaluator_module.publish_call_evaluator(
            output={
                **output_with_publish(),
                "publish_attempts": [],
                "published_labels": None,
            },
            expected_output={"value": [must_expectation()]},
        )
        self.assertEqual(evaluation_values(scores)["publish_call_correct"], 0.0)

    def test_publish_call_must_not_violated(self) -> None:
        scores = evaluator_module.publish_call_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_not_expectation()]},
        )
        self.assertEqual(evaluation_values(scores)["publish_call_correct"], 0.0)

    def test_execution_error_is_not_applicable(self) -> None:
        scores = evaluator_module.publish_call_evaluator(
            output={"status": "error", "error": "boom", "outcome": "error"},
            expected_output={"value": [must_expectation()]},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["publish_call_applicable"], 0.0)
        self.assertNotIn("publish_call_correct", values)

    def test_retry_counts_as_process_violation_but_publish_succeeds(self) -> None:
        output = output_with_publish()
        output["publish_attempts"].insert(
            0,
            {
                "status": "error",
                "error": "invalid",
                "arguments": {},
                "next_step": None,
                "labels": None,
            },
        )
        scores = evaluator_module.publish_process_evaluator(
            output=output,
            expected_output={"value": [must_expectation()]},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["publish_attempt_count"], 2.0)
        self.assertEqual(values["publish_success_count"], 1.0)
        self.assertEqual(values["publish_process_ok"], 0.0)

    def test_arguments_accept_production_result(self) -> None:
        scores = evaluator_module.arguments_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
            metadata={"eval_rules": {"next_step_match": "schema_only"}},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["arguments_schema_valid_applicable"], 1.0)
        self.assertEqual(values["arguments_schema_valid"], 1.0)
        self.assertEqual(values["next_step_correct"], 1.0)

    def test_arguments_missing_publish_counts_as_invalid(self) -> None:
        output = {
            **output_with_publish(),
            "publish_attempts": [],
            "published_labels": None,
        }
        scores = evaluator_module.arguments_evaluator(
            output=output,
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["arguments_schema_valid"], 0.0)
        self.assertEqual(values["next_step_correct"], 0.0)

    def test_arguments_exact_next_step(self) -> None:
        output = output_with_publish()
        output["publish_attempts"][-1]["next_step"] = "wait_for_user"
        scores = evaluator_module.arguments_evaluator(
            output=output,
            expected_output={"value": [must_expectation()]},
            metadata={"eval_rules": {"next_step_match": "exact"}},
        )
        self.assertEqual(evaluation_values(scores)["next_step_correct"], 0.0)

    def test_rule_slot_missing_publish_counts_all_gold_as_fn(self) -> None:
        scores = evaluator_module.rule_slot_evaluator(
            output={
                **output_with_publish(),
                "publish_attempts": [],
                "published_labels": None,
            },
            expected_output={"value": [must_expectation()]},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["rule_slot_applicable"], 1.0)
        self.assertEqual(values["rule_slot_precision"], 0.0)
        self.assertEqual(values["rule_slot_recall"], 0.0)
        self.assertEqual(values["rule_slot_f1"], 0.0)
        self.assertGreater(values["rule_slot_fn"], 0)
        self.assertEqual(values["rule_intent_exact_match"], 0.0)

    def test_rule_slot_exact_match(self) -> None:
        scores = evaluator_module.rule_slot_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["rule_slot_precision"], 1.0)
        self.assertEqual(values["rule_slot_recall"], 1.0)
        self.assertEqual(values["rule_slot_f1"], 1.0)
        self.assertEqual(values["rule_intent_exact_match"], 1.0)

    def test_judge_skips_call_for_empty_prediction(self) -> None:
        with patch.object(
            evaluator_module,
            "_invoke_judge",
            side_effect=AssertionError("不应调用 Judge"),
        ):
            scores = evaluator_module.judge_slot_evaluator(
                output={
                    **output_with_publish(),
                    "publish_attempts": [],
                    "published_labels": None,
                },
                expected_output={"value": [must_expectation()]},
                judge={
                    "base_url": "http://judge.test",
                    "api_key": "secret",
                    "model": "judge",
                },
                system_prompt="test prompt",
            )
        values = evaluation_values(scores)
        self.assertEqual(values["judge_slot_applicable"], 1.0)
        self.assertEqual(values["judge_error"], 0.0)
        self.assertEqual(values["slot_precision"], 0.0)
        self.assertEqual(values["slot_recall"], 0.0)
        self.assertGreater(values["slot_fn"], 0)
        evidence = next(score for score in scores if score.name == "slot_match_count")
        self.assertEqual(evidence.metadata["matches"], [])
        self.assertEqual(evidence.metadata["predicted_count"], 0)

    def test_judge_success(self) -> None:
        expected_output = {"value": [must_expectation()]}
        with patch.object(
            evaluator_module,
            "_invoke_judge",
            return_value='{"matches":[{"gold":0,"predicted":0}]}',
        ):
            scores = evaluator_module.judge_slot_evaluator(
                output=output_with_publish(),
                expected_output=expected_output,
                judge={
                    "base_url": "http://judge.test",
                    "api_key": "secret",
                    "model": "judge",
                },
                system_prompt="test prompt",
            )
        values = evaluation_values(scores)
        self.assertEqual(values["judge_slot_applicable"], 1.0)
        self.assertEqual(values["judge_error"], 0.0)
        self.assertGreater(values["slot_precision"], 0)
        self.assertGreater(values["slot_recall"], 0)
        self.assertGreater(values["slot_tp"], 0)
        evidence = next(score for score in scores if score.name == "slot_match_count")
        self.assertEqual(evidence.metadata["matches"][0]["gold"], 0)

    def test_judge_failure_is_reported(self) -> None:
        with patch.object(evaluator_module, "_invoke_judge", side_effect=RuntimeError("timeout")):
            scores = evaluator_module.judge_slot_evaluator(
                output=output_with_publish(),
                expected_output={"value": [must_expectation()]},
                judge={
                    "base_url": "http://judge.test",
                    "api_key": "secret",
                    "model": "judge",
                },
                system_prompt="test prompt",
            )
        values = evaluation_values(scores)
        self.assertEqual(values["judge_slot_applicable"], 0.0)
        self.assertEqual(values["judge_error"], 1.0)
        self.assertNotIn("slot_f1", values)

    def test_parse_judge_rejects_cross_category(self) -> None:
        with self.assertRaises(ValueError):
            evaluator_module.parse_judge_matches(
                '{"matches":[{"gold":0,"predicted":0}]}',
                [{"category": "查询对象", "text": "患者"}],
                [{"category": "业务指标", "text": "患者"}],
            )


class MetricsTests(unittest.TestCase):
    """验证配置驱动的指标汇总和缺失样本口径。"""

    def test_mean_and_micro_f1(self) -> None:
        evaluations = evaluator_module.rule_slot_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
        )
        item_results = [SimpleNamespace(evaluations=evaluations)]
        scores = metrics.evaluate_metrics(
            item_results=item_results,
            specs=(
                metrics.MetricSpec(
                    name="micro_rule_slot_f1",
                    type="micro_f1",
                    tp="rule_slot_tp",
                    fp="rule_slot_fp",
                    fn="rule_slot_fn",
                    applicable="rule_slot_applicable",
                ),
                metrics.MetricSpec(
                    name="rule_exact_rate",
                    type="mean",
                    score="rule_intent_exact_match",
                    applicable="rule_intent_exact_match_applicable",
                ),
            ),
            expected_items=2,
            judge_configured=True,
        )
        values = evaluation_values(scores)
        self.assertEqual(values["run_scored_items"], 1.0)
        self.assertEqual(values["run_expected_items"], 2.0)
        self.assertEqual(values["run_missing_items"], 1.0)
        self.assertEqual(values["run_judge_configured"], 1.0)
        self.assertEqual(values["micro_rule_slot_f1"], 1.0)
        self.assertEqual(values["micro_rule_slot_f1_applicable"], 1.0)
        self.assertEqual(values["rule_exact_rate"], 1.0)

    def test_missing_publish_stays_in_denominator(self) -> None:
        expected_output = {"value": [must_expectation()]}
        correct = evaluator_module.rule_slot_evaluator(
            output=output_with_publish(),
            expected_output=expected_output,
        )
        missing = evaluator_module.rule_slot_evaluator(
            output={
                **output_with_publish(),
                "publish_attempts": [],
                "published_labels": None,
            },
            expected_output=expected_output,
        )
        scores = metrics.evaluate_metrics(
            item_results=[
                SimpleNamespace(evaluations=correct),
                SimpleNamespace(evaluations=missing),
            ],
            specs=(
                metrics.MetricSpec(
                    name="micro_rule_slot_f1",
                    type="micro_f1",
                    tp="rule_slot_tp",
                    fp="rule_slot_fp",
                    fn="rule_slot_fn",
                    applicable="rule_slot_applicable",
                ),
                metrics.MetricSpec(
                    name="rule_exact_rate",
                    type="mean",
                    score="rule_intent_exact_match",
                    applicable="rule_intent_exact_match_applicable",
                ),
            ),
            expected_items=2,
        )
        values = evaluation_values(scores)
        self.assertAlmostEqual(values["micro_rule_slot_f1"], 2 / 3)
        self.assertEqual(values["rule_exact_rate"], 0.5)

    def test_sum_and_na_metrics(self) -> None:
        item_results = [
            SimpleNamespace(
                evaluations=[
                    evaluator_module.Evaluation(name="judge_slot_applicable", value=0.0),
                    evaluator_module.Evaluation(name="judge_error", value=1.0),
                ]
            )
        ]
        scores = metrics.evaluate_metrics(
            item_results=item_results,
            specs=(
                metrics.MetricSpec(name="judge_error_count", type="sum", score="judge_error"),
                metrics.MetricSpec(
                    name="micro_slot_f1",
                    type="micro_f1",
                    tp="slot_tp",
                    fp="slot_fp",
                    fn="slot_fn",
                    applicable="slot_applicable",
                ),
                metrics.MetricSpec(name="avg_total_tokens", type="mean", source="usage.total_tokens"),
            ),
            expected_items=1,
        )
        values = evaluation_values(scores)
        self.assertEqual(values["judge_error_count"], 1.0)
        self.assertEqual(values["micro_slot_f1_applicable"], 0.0)
        self.assertNotIn("micro_slot_f1", values)
        self.assertEqual(values["avg_total_tokens_applicable"], 0.0)
        self.assertNotIn("avg_total_tokens", values)

    def test_source_mean_and_percentile(self) -> None:
        item_results = [SimpleNamespace(output={"usage": {"total_tokens": value}, "elapsed_seconds": value}) for value in (1.0, 2.0, 3.0, 4.0)]
        scores = metrics.evaluate_metrics(
            item_results=item_results,
            specs=(
                metrics.MetricSpec(name="avg_total_tokens", type="mean", source="usage.total_tokens"),
                metrics.MetricSpec(
                    name="p95_elapsed_seconds",
                    type="p95",
                    source="output.elapsed_seconds",
                ),
                metrics.MetricSpec(
                    name="p50_elapsed_seconds",
                    type="p50",
                    source="output.elapsed_seconds",
                ),
            ),
        )
        values = evaluation_values(scores)
        self.assertEqual(values["avg_total_tokens"], 2.5)
        self.assertEqual(values["p95_elapsed_seconds"], 4.0)
        self.assertEqual(values["p50_elapsed_seconds"], 2.0)
        self.assertEqual(values["p95_elapsed_seconds_applicable"], 1.0)


class SklearnClassificationTests(unittest.TestCase):
    """验证逐样本标签数组和 scikit-learn 分类指标。"""

    @staticmethod
    def _result(
        output: dict,
        expected_output: dict,
        item_id: str,
        evaluations: list | None = None,
    ) -> SimpleNamespace:
        """构造带 DatasetItem 的样本结果。"""
        return SimpleNamespace(
            item=SimpleNamespace(id=item_id, expected_output=expected_output),
            output=output,
            evaluations=evaluations or [],
        )

    def test_rule_slot_counts_preserves_duplicate_slots(self) -> None:
        gold = [
            {"category": "查询对象", "text": "患者"},
            {"category": "查询对象", "text": "患者"},
        ]
        predicted = [{"category": "查询对象", "text": "患者"}]
        self.assertEqual(metrics.rule_slot_counts(gold, predicted), (1, 0, 1))

    def test_rule_slot_classification_uses_label_matrix(self) -> None:
        expected = {"value": [must_expectation()]}
        exact = self._result(output_with_publish(), expected, "exact")
        missing = self._result(
            {
                **output_with_publish(),
                "publish_attempts": [],
                "published_labels": None,
            },
            expected,
            "missing",
        )
        scores = metrics.evaluate_metrics(
            item_results=[exact, missing],
            specs=(
                metrics.MetricSpec(
                    name="rule_slot_classification",
                    type="classification",
                    family="rule_slot",
                ),
            ),
        )
        values = evaluation_values(scores)
        self.assertEqual(values["rule_slot_classification_samples"], 2.0)
        self.assertEqual(values["rule_slot_classification_tp"], 6.0)
        self.assertEqual(values["rule_slot_classification_fn"], 6.0)
        self.assertAlmostEqual(values["rule_slot_classification_micro_f1"], 2 / 3)
        self.assertEqual(values["rule_slot_classification_accuracy"], 0.5)
        self.assertIn("rule_slot_classification_accuracy_ci_low", values)
        self.assertEqual(values["rule_slot_classification_roc_auc_applicable"], 0.0)

    def test_rule_slot_classification_reports_mcc_and_kappa(self) -> None:
        def title_result(title: str, item_id: str) -> SimpleNamespace:
            expected = {
                "value": [
                    {
                        "kind": "tool_call",
                        "target": PUBLISH,
                        "mode": "must",
                        "arguments": {
                            "labels": {"query_title": title},
                            "next_step": "wait_for_user",
                        },
                    }
                ]
            }
            output = {"status": "ok", "published_labels": {"query_title": title}}
            return self._result(output, expected, item_id)

        scores = metrics.evaluate_metrics(
            item_results=[
                title_result("主题甲", "first"),
                title_result("主题乙", "second"),
            ],
            specs=(
                metrics.MetricSpec(
                    name="slot_matrix",
                    type="classification",
                    family="rule_slot",
                ),
            ),
        )
        values = evaluation_values(scores)
        self.assertEqual(values["slot_matrix_tn"], 2.0)
        self.assertEqual(values["slot_matrix_fp"], 0.0)
        self.assertEqual(values["slot_matrix_fn"], 0.0)
        self.assertEqual(values["slot_matrix_tp"], 2.0)
        self.assertEqual(values["slot_matrix_mcc"], 1.0)
        self.assertEqual(values["slot_matrix_cohen_kappa"], 1.0)

    def test_publish_decision_classification_with_both_classes(self) -> None:
        must = self._result(
            output_with_publish(),
            {"value": [must_expectation()]},
            "must",
        )
        must_not = self._result(
            {
                **output_with_publish(),
                "publish_attempts": [],
                "published_labels": None,
            },
            {"value": [must_not_expectation()]},
            "must_not",
        )
        scores = metrics.evaluate_metrics(
            item_results=[must, must_not],
            specs=(
                metrics.MetricSpec(
                    name="publish_decision",
                    type="classification",
                    family="publish_decision",
                ),
            ),
        )
        values = evaluation_values(scores)
        self.assertEqual(values["publish_decision_samples"], 2.0)
        self.assertEqual(values["publish_decision_accuracy"], 1.0)
        self.assertEqual(values["publish_decision_tn"], 1.0)
        self.assertEqual(values["publish_decision_tp"], 1.0)
        self.assertEqual(values["publish_decision_mcc"], 1.0)
        self.assertEqual(values["publish_decision_cohen_kappa"], 1.0)

    def test_category_classification_uses_closed_category_space(self) -> None:
        expected = {
            "value": [
                {
                    "kind": "tool_call",
                    "target": PUBLISH,
                    "mode": "must",
                    "arguments": {
                        "labels": {
                            "query_title": "主题",
                            "query_objects": ["患者"],
                        },
                        "next_step": "wait_for_user",
                    },
                }
            ]
        }
        result = self._result(
            {"status": "ok", "published_labels": {"query_title": "主题"}},
            expected,
            "category",
        )
        scores = metrics.evaluate_metrics(
            item_results=[result],
            specs=(
                metrics.MetricSpec(
                    name="category",
                    type="classification",
                    family="category",
                ),
            ),
        )
        values = evaluation_values(scores)
        self.assertEqual(values["category_label_count"], 13.0)
        self.assertEqual(values["category_tn"], 11.0)
        self.assertEqual(values["category_fp"], 0.0)
        self.assertEqual(values["category_fn"], 1.0)
        self.assertEqual(values["category_tp"], 1.0)
        self.assertAlmostEqual(values["category_micro_f1"], 2 / 3)
        self.assertIn("category_mcc", values)
        self.assertIn("category_cohen_kappa", values)

    def test_judge_slot_classification_reads_match_metadata(self) -> None:
        expected = {
            "value": [
                {
                    "kind": "tool_call",
                    "target": PUBLISH,
                    "mode": "must",
                    "arguments": {
                        "labels": {
                            "query_title": "主题",
                            "query_type": "明细查询",
                        },
                        "next_step": "wait_for_user",
                    },
                }
            ]
        }
        result = self._result(
            {
                "status": "ok",
                "published_labels": {
                    "query_title": "主题",
                    "query_type": "汇总查询",
                },
            },
            expected,
            "judge",
            evaluations=[
                Evaluation(
                    name="slot_match_count",
                    value=1.0,
                    metadata={
                        "matches": [{"gold": 0, "predicted": 0}],
                        "gold_count": 2,
                        "predicted_count": 2,
                    },
                )
            ],
        )
        scores = metrics.evaluate_metrics(
            item_results=[result],
            specs=(
                metrics.MetricSpec(
                    name="judge_slot_classification",
                    type="classification",
                    family="slot",
                ),
            ),
        )
        values = evaluation_values(scores)
        self.assertEqual(values["judge_slot_classification_decisions"], 3.0)
        self.assertEqual(values["judge_slot_classification_tp"], 1.0)
        self.assertEqual(values["judge_slot_classification_fp"], 1.0)
        self.assertEqual(values["judge_slot_classification_fn"], 1.0)
        self.assertAlmostEqual(values["judge_slot_classification_micro_f1"], 0.5)
        self.assertEqual(values["judge_slot_classification_mcc_applicable"], 0.0)

    def test_roc_auc_uses_scores_when_available(self) -> None:
        data = metrics.ClassificationData(
            y_true=np.array([[1], [0], [1], [0]]),
            y_pred=np.array([[1], [0], [1], [0]]),
            average="binary",
            unit="samples",
            accuracy=True,
            macro=True,
            mcc=True,
            roc_auc_scores=np.array([[0.9], [0.1], [0.8], [0.2]]),
        )
        values = evaluation_values(metrics._classification_evaluations("scored", data))
        self.assertEqual(values["scored_roc_auc_applicable"], 1.0)
        self.assertEqual(values["scored_roc_auc"], 1.0)


class DatasetTests(unittest.TestCase):
    """验证数据集选择、远端一致性和槽位展开。"""

    def test_dataset_version_precedence(self) -> None:
        option = runner.DatasetOption(
            name="intent_master",
            local=Path("intent_master_v01.jsonl"),
            langfuse_name=MASTER_LANGFUSE_NAME,
            langfuse_version="2026-01-01T00:00:00Z",
        )
        self.assertEqual(
            runner._dataset_version(option, None, None).isoformat(),
            "2026-01-01T00:00:00+00:00",
        )
        self.assertEqual(
            runner._dataset_version(option, "2026-02-01T00:00:00Z", None).isoformat(),
            "2026-02-01T00:00:00+00:00",
        )
        no_version = runner.DatasetOption(
            name="intent_master",
            local=Path("intent_master_v01.jsonl"),
            langfuse_name=MASTER_LANGFUSE_NAME,
            langfuse_version=None,
        )
        self.assertIsNone(runner._dataset_version(no_version, None, None))

    def test_select_items_by_id_and_limit(self) -> None:
        dataset = SimpleNamespace(items=[SimpleNamespace(id=f"id-{i}") for i in range(5)])
        self.assertEqual(
            [item.id for item in runner._select_items(dataset, ["id-2"], None)],
            ["id-2"],
        )
        self.assertEqual(len(runner._select_items(dataset, [], 2)), 2)
        with self.assertRaises(ValueError):
            runner._select_items(dataset, ["missing"], None)

    def test_remote_dataset_matches_local_gold(self) -> None:
        remote_items = [
            SimpleNamespace(
                id=local["id"],
                input=local["input"],
                expected_output=local["expected_output"],
                metadata=local["metadata"],
            )
            for local in MASTER_DATASET.items
        ]
        runner._verify_remote_dataset(SimpleNamespace(items=remote_items), MASTER_DATASET)

    def test_changed_remote_gold_raises(self) -> None:
        remote_items = [
            SimpleNamespace(
                id=local["id"],
                input=local["input"],
                expected_output=local["expected_output"],
                metadata=local["metadata"],
            )
            for local in MASTER_DATASET.items
        ]
        remote_items[0].expected_output = {"value": []}
        with self.assertRaises(ValueError):
            runner._verify_remote_dataset(SimpleNamespace(items=remote_items), MASTER_DATASET)

    def test_extract_slots_covers_all_categories(self) -> None:
        labels = {
            "query_title": "主题",
            "query_objects": ["对象"],
            "query_type": "明细查询",
            "business_metrics": ["指标"],
            "analysis_dimensions": ["维度"],
            "filters": {
                "conditions": ["条件"],
                "time": {
                    "start_date": "2024-01-01",
                    "end_date": "2024-12-31",
                    "time_basis": "就诊时间",
                    "granularity": "月",
                },
                "sort_by": ["患者数量降序"],
                "limit": 10,
            },
            "presentation": {"fields": ["患者姓名"], "result_formats": ["数据表格"]},
        }
        self.assertEqual(
            {slot["category"] for slot in metrics.extract_slots(labels)},
            {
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
            },
        )


class MainWiringTests(unittest.TestCase):
    """验证 CLI 预检和 Langfuse Experiment 注册参数。"""

    class FakeDataset:
        """记录实验参数，并使用真实 SDK 类型返回指定样本结果。"""

        def __init__(self, items: list[SimpleNamespace], outputs: list[object] | None = None) -> None:
            """配置实验输入和模拟返回的 task 输出。

            Args:
                items: 与本地数据一致的 DatasetItem 列表。
                outputs: 指定返回输出；空列表模拟结果缺失，默认全部执行成功。
            """
            self.items = items
            self.outputs = outputs
            self.version = "2026-11-13T00:00:00+00:00"
            self.calls: list[dict] = []

        def run_experiment(self, **kwargs):
            """返回完整或缺失的结果，业务评分为零以验证退出码语义。

            Args:
                **kwargs: CLI 传入的实验参数。

            Returns:
                使用真实 SDK 类型构造的实验结果。
            """
            self.calls.append(kwargs)
            outputs = self.outputs
            if outputs is None:
                outputs = [{"status": "ok"} for _ in self.items]
            return ExperimentResult(
                name=kwargs["name"],
                run_name=kwargs["run_name"],
                description=kwargs["description"],
                item_results=[
                    ExperimentItemResult(
                        item=item,
                        output=output,
                        evaluations=[Evaluation(name="publish_call_correct", value=0.0)],
                        trace_id="eval-trace",
                    )
                    for item, output in zip(self.items, outputs)
                ],
                run_evaluations=[Evaluation(name="run_publish_call_accuracy", value=0.0)],
                experiment_id="experiment-test",
                experiment_url="http://langfuse.test/experiments/experiment-test",
            )

    class FakeLangfuseClient:
        """返回固定 Dataset 的 Langfuse 客户端替身。"""

        def __init__(self, dataset) -> None:
            self.dataset = dataset
            self.requested: tuple | None = None
            self.flushed = False

        def get_dataset(self, name, *, version=None):
            """记录数据集请求。"""
            self.requested = (name, version)
            return self.dataset

        def flush(self) -> None:
            """记录 flush。"""
            self.flushed = True

    class FakeGatewayClient:
        """健康检查通过的 Gateway 客户端替身。"""

        instances: list[MainWiringTests.FakeGatewayClient] = []

        def __init__(self, base_url: str, *, token=None, timeout=300.0) -> None:
            self.base_url = base_url
            self.token = token
            self.timeout = timeout
            self.closed = False
            self.instances.append(self)

        def health(self) -> dict:
            """返回健康状态。"""
            return {"status": "ok"}

        def close(self) -> None:
            """记录关闭。"""
            self.closed = True

    def setUp(self) -> None:
        self._temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp_dir.cleanup)
        self.config_path = Path(self._temp_dir.name) / "eval_config.yml"
        self.config_path.write_text(self._config_text(), encoding="utf-8")
        self.no_version_path = Path(self._temp_dir.name) / "no_version.yml"
        self.no_version_path.write_text(
            self._config_text().replace('  langfuse_version: "2026-11-13T00:00:00Z"\n', ""),
            encoding="utf-8",
        )

    @staticmethod
    def _config_text() -> str:
        """构造使用本地 master 数据集的测试配置。"""
        dataset_path = str(DEFAULT_DATASETS_DIR).replace("\\", "/")
        return f"""settings:
  concurrency: 1
  timeout_seconds: 30
  output: reports
  env_file: missing.env

harness:
  - name: deerflow
    run_type: gateway
    url: http://gateway.test
    auth:
      type: auth-token
    parameter:
      - assistant_id: data-agent
      - model_name: test-model
      - thinking_enabled: false

datasets:
  version: v01
  path: {dataset_path}
  langfuse_version: "2026-11-13T00:00:00Z"
  options:
    - name: intent_master
      local: intent_master_v01.jsonl
      langfuse_name: intent_evals/intent_master_v01

evaluators:
  - name: execution_status
    type: execution_status
    enabled: true
  - name: publish_call
    type: publish_call
    enabled: true
  - name: publish_process
    type: publish_process
    enabled: true
  - name: arguments
    type: arguments
    enabled: true
  - name: clarification
    type: clarification
    enabled: true
  - name: rule_slot
    type: rule_slot
    enabled: true
  - name: judge_slot
    type: judge_slot
    enabled: true

metrics:
  - name: execution_ok_rate
    type: mean
    score: execution_ok
  - name: micro_rule_slot_f1
    type: micro_f1
    tp: rule_slot_tp
    fp: rule_slot_fp
    fn: rule_slot_fn
    applicable: rule_slot_applicable
  - name: judge_error_count
    type: sum
    score: judge_error
  - name: avg_total_tokens
    type: mean
    source: usage.total_tokens
  - name: p95_elapsed_seconds
    type: p95
    source: output.elapsed_seconds

judge_configs:
  enable: false
  prompt: prompts/judge_prompt.md
  models: []

experiments:
  - name: intent-have-prompt-eval-task
    enabled: true
    dataset:
      version: v01
      options:
        - intent_master
    harnesses: deerflow
"""

    def _config_args(self, path: Path | None = None) -> list[str]:
        """返回指向临时配置的 CLI 参数。"""
        return ["--config", str(path or self.config_path)]

    def _remote_items(self) -> list[SimpleNamespace]:
        """把本地 master 数据转成远端 DatasetItem 形状。"""
        return [
            SimpleNamespace(
                id=local["id"],
                input=local["input"],
                expected_output=local["expected_output"],
                metadata=local["metadata"],
            )
            for local in MASTER_DATASET.items
        ]

    def test_main_registers_gateway_experiment(self) -> None:
        """业务评分为零仍正常退出，并通过新版属性打印实验链接。"""
        dataset = self.FakeDataset(self._remote_items())
        client = self.FakeLangfuseClient(dataset)
        self.FakeGatewayClient.instances = []
        stdout = io.StringIO()
        with (
            patch.object(runner, "get_client", return_value=client),
            patch.object(runner, "GatewayClient", self.FakeGatewayClient),
            patch.object(runner.langfuse_sdk, "__version__", "5.2.0"),
            patch.dict("os.environ", {"DEER_FLOW_AUTH_DISABLED": "1"}),
            warnings.catch_warnings(),
            redirect_stdout(stdout),
        ):
            warnings.simplefilter("error", DeprecationWarning)
            exit_code = runner.main(
                [
                    *self._config_args(),
                    "--dataset-version",
                    "2026-11-13T00:00:00Z",
                    "--no-judge",
                    "--limit",
                    "1",
                    "--run-label",
                    "wiring",
                ]
            )

        self.assertEqual(exit_code, 0)
        self.assertIn("[URL] http://langfuse.test/experiments/experiment-test", stdout.getvalue())
        self.assertTrue(client.flushed)
        self.assertTrue(self.FakeGatewayClient.instances[0].closed)
        self.assertEqual(client.requested[0], MASTER_LANGFUSE_NAME)
        self.assertEqual(len(dataset.calls), 1)
        call = dataset.calls[0]
        self.assertEqual(call["name"], call["run_name"])
        self.assertRegex(call["run_name"], r"^intent-have-prompt-eval-task-\d{8}-\d{4}$")
        self.assertEqual(call["metadata"]["sample_count"], 1)
        self.assertEqual(call["metadata"]["run_label"], "wiring")
        self.assertEqual(call["metadata"]["trace_coverage"], "output_only")
        self.assertEqual(call["metadata"]["model_name"], "test-model")
        self.assertFalse(call["metadata"]["judge_enabled"])
        self.assertEqual(len(call["evaluators"]), 6)
        self.assertEqual(call["run_evaluators"][0].keywords["expected_items"], 1)
        self.assertFalse(call["run_evaluators"][0].keywords["judge_configured"])
        self.assertEqual(self.FakeGatewayClient.instances[0].base_url, "http://gateway.test")
        report_dir = Path(self._temp_dir.name) / "reports" / "intent-have-prompt-eval-task-wiring"
        for name in ("report.md", "metrics.json", "manifest.json", "cases.jsonl"):
            self.assertTrue((report_dir / name).is_file(), name)
        manifest = json.loads((report_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["settings"]["concurrency"], 1)
        self.assertIn("langfuse_sdk", manifest["framework"])
        report = (report_dir / "report.md").read_text(encoding="utf-8")
        self.assertIn("## 3. 五大评测维度汇总", report)
        self.assertIn("## 4. 分维度指标明细", report)
        self.assertNotIn("## Run scores", report)

    def test_main_returns_failure_after_submitting_failed_or_incomplete_results(
        self,
    ) -> None:
        """执行失败、缺失或无有效状态的输出必须非零退出，且完成资源清理。"""
        scenarios = [
            ("all_failed", [{"status": "error", "error": "HTTP 403"}], 1),
            ("partly_failed", [{"status": "ok"}, {"status": "error"}], 2),
            ("all_missing", [], 1),
            ("partly_missing", [{"status": "ok"}], 2),
            ("missing_output", [None], 1),
            ("missing_status", [{}], 1),
        ]
        for name, outputs, limit in scenarios:
            with self.subTest(name=name):
                dataset = self.FakeDataset(self._remote_items(), outputs=outputs)
                client = self.FakeLangfuseClient(dataset)
                self.FakeGatewayClient.instances = []
                stdout, stderr = io.StringIO(), io.StringIO()
                with (
                    patch.object(runner, "get_client", return_value=client),
                    patch.object(runner, "GatewayClient", self.FakeGatewayClient),
                    patch.object(runner.langfuse_sdk, "__version__", "5.2.0"),
                    patch.dict("os.environ", {"DEER_FLOW_AUTH_DISABLED": "1"}),
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    exit_code = runner.main(
                        [
                            *self._config_args(),
                            "--dataset-version",
                            "2026-11-13T00:00:00Z",
                            "--no-judge",
                            "--limit",
                            str(limit),
                            "--run-label",
                            "failure",
                        ]
                    )
                self.assertEqual(exit_code, 4)
                self.assertIn("[ERROR]", stderr.getvalue())
                self.assertNotIn("[DONE]", stdout.getvalue())
                self.assertIn("[URL]", stdout.getvalue())
                self.assertTrue(client.flushed)
                self.assertTrue(self.FakeGatewayClient.instances[0].closed)

    def test_main_requires_dataset_version(self) -> None:
        self.assertEqual(runner.main([*self._config_args(), "--no-judge", "--dry-run"]), 0)
        with (
            patch.object(runner, "get_client", return_value=self.FakeLangfuseClient(None)),
            patch.object(runner.langfuse_sdk, "__version__", "5.2.0"),
        ):
            exit_code = runner.main([*self._config_args(self.no_version_path), "--no-judge"])
        self.assertEqual(exit_code, 2)

    def test_explicit_judge_evaluator_requires_judge(self) -> None:
        config = runner.load_eval_config(self.config_path)
        experiment = replace(config.experiments[0], evaluators=("judge_slot",))
        with self.assertRaises(ValueError):
            runner._build_evaluators(config, experiment, None)

    def _classification_config(self, family: str) -> Path:
        """写入带分类指标的临时配置。"""
        text = self._config_text().replace(
            "metrics:\n",
            (f"metrics:\n  - name: rule_slot_classification\n    type: classification\n    family: {family}\n"),
        )
        path = Path(self._temp_dir.name) / f"classification-{family}.yml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_config_accepts_classification_metric(self) -> None:
        config = runner.load_eval_config(self._classification_config("rule_slot"))
        spec = config.metrics["rule_slot_classification"]
        self.assertEqual(spec.type, "classification")
        self.assertEqual(spec.family, "rule_slot")

    def test_config_rejects_unknown_classification_family(self) -> None:
        with self.assertRaises(ValueError):
            runner.load_eval_config(self._classification_config("unknown"))

    def test_classification_metric_requires_emitted_scores(self) -> None:
        config = runner.load_eval_config(self._classification_config("rule_slot"))
        experiment = replace(
            config.experiments[0],
            metrics=("rule_slot_classification",),
            evaluators=("publish_call",),
        )
        with self.assertRaises(ValueError):
            runner._resolve_metrics(config, experiment, {"publish_call_applicable"})


class EnvFilePrecedenceTests(unittest.TestCase):
    """凭据文件优先级：评测配置的 env_file 应覆盖外部同名变量。"""

    def test_override_replaces_ambient_value(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_file = Path(temp_dir) / ".env"
            file_value = "from" + "-file"
            env_file.write_text(f"LANGFUSE_PUBLIC_KEY={file_value}\n", encoding="utf-8")
            with patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "from-ambient"}):
                load_env_file(env_file, override=True)
                self.assertEqual(os.environ["LANGFUSE_PUBLIC_KEY"], file_value)

    def test_default_keeps_ambient_value(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_file = Path(temp_dir) / ".env"
            env_file.write_text("LANGFUSE_PUBLIC_KEY=from-file\n", encoding="utf-8")
            with patch.dict(os.environ, {"LANGFUSE_PUBLIC_KEY": "from-ambient"}):
                load_env_file(env_file)
                self.assertEqual(os.environ["LANGFUSE_PUBLIC_KEY"], "from-ambient")


if __name__ == "__main__":
    unittest.main()
