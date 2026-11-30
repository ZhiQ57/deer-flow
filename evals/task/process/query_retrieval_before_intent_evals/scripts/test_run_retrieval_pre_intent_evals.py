"""Gateway 生产路径意图前检索评测的离线回归测试。

测试不访问 Gateway、Langfuse 或真实模型，只覆盖：
- OpenAI messages 输入构造与多轮前缀跳过
- 检索/发布/澄清/拒绝证据提取
- must/must_not 决策、终态、工具预算和 Judge 知识评分
- 配置驱动指标汇总
"""

from __future__ import annotations

import copy
import io
import itertools
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from evals.task.process.query_retrieval_before_intent_evals.datasets.import_datasets_to_langfuse import (  # noqa: E402
    DEFAULT_DATASETS_DIR,
    DatasetFile,
    discover_dataset_files,
    load_dataset_file,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts import (  # noqa: E402
    evaluator as evaluator_module,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts import (  # noqa: E402
    metrics,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts import (  # noqa: E402
    run_retrieval_pre_intent_evals as runner,
)
from evals.task.process.query_retrieval_before_intent_evals.scripts.gateway_client import (  # noqa: E402
    GatewayError,
)

PUBLISH = "publish_intent_labels"
CLARIFICATION = "ask_clarification"
MASTER_LANGFUSE_NAME = "retrieval_pre_intent_evals/retrieval_pre_intent_master_v01"


def load_master_dataset() -> DatasetFile:
    """发现并校验本地 master 数据集。"""
    dataset_file = next(item for item in discover_dataset_files(DEFAULT_DATASETS_DIR) if item.langfuse_name == MASTER_LANGFUSE_NAME)
    issues = load_dataset_file(dataset_file)
    if issues:
        raise AssertionError([issue.render() for issue in issues])
    return dataset_file


MASTER_DATASET = load_master_dataset()
MUST_ITEM = next(item for item in MASTER_DATASET.items if item["metadata"]["eval_rules"]["mode"] == "must")
MUST_NOT_ITEM = next(item for item in MASTER_DATASET.items if item["metadata"]["eval_rules"]["mode"] == "must_not")


def evaluation_values(evaluations) -> dict[str, float]:
    """把评分列表转成名称到数值的字典。"""
    return {evaluation.name: evaluation.value for evaluation in evaluations}


def output_with_retrieval() -> dict:
    """构造一次成功检索并发布的输出。"""
    return {
        "status": "ok",
        "outcome": "published",
        "final_status": "ready_for_intent",
        "tool_call_count": 2,
        "retrieval_tool_call_count": 1,
        "tool_calls": [
            {
                "name": "fast_search",
                "arguments": {"query": "治疗周期数"},
                "status": "success",
                "result_text": "evidence.md: 治疗周期数定义",
                "is_retrieval": True,
            },
            {
                "name": PUBLISH,
                "arguments": {},
                "status": "success",
                "result_text": "ok",
                "is_retrieval": False,
            },
        ],
        "publish_attempts": [
            {
                "status": "success",
                "summary": "治疗周期数按取卵和复苏周期分别统计。",
                "labels": {"query_title": "治疗周期数"},
            }
        ],
        "clarifications": [],
        "assistant_texts": ["已按院内口径完成检索。"],
        "final_assistant_text": "已按院内口径完成检索。",
        "unexpected_question": False,
        "usage": {"total_tokens": 100},
        "elapsed_seconds": 1.0,
    }


def must_rules() -> dict:
    """构造 must 评分规则。"""
    return copy.deepcopy(MUST_ITEM["metadata"]["eval_rules"])


def must_not_rules() -> dict:
    """构造 must_not 评分规则。"""
    return copy.deepcopy(MUST_NOT_ITEM["metadata"]["eval_rules"])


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
        """记录创建的线程 ID。"""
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
    """构造一条最小数据集样本。"""
    input_payload = {
        "query": "查询治疗周期数",
        "messages": [{"role": "user", "content": "查询治疗周期数"}],
        "user_replies": [],
        **input_overrides,
    }
    return {"id": "item-1", "input": input_payload}


def ai_tool_call(name: str, call_id: str, args: dict | None = None) -> dict:
    """构造 AI 工具调用消息。"""
    return {
        "type": "ai",
        "content": "",
        "tool_calls": [{"name": name, "args": args or {}, "id": call_id}],
    }


def tool_result(
    name: str,
    call_id: str,
    *,
    status: str = "success",
    content: str = "ok",
    artifact: dict | None = None,
) -> dict:
    """构造 ToolMessage。"""
    return {
        "type": "tool",
        "name": name,
        "tool_call_id": call_id,
        "status": status,
        "content": content,
        "artifact": artifact,
    }


class MessageTests(unittest.TestCase):
    """验证 input.messages 原样发送且不泄露 Gold。"""

    def test_single_turn_uses_input_messages(self) -> None:
        item = sample_item()
        item["expected_output"] = {"secret": "不应出现在消息里"}
        messages, history_count, trace_count = runner.build_turn_messages(item["input"])
        self.assertEqual(messages, [{"role": "user", "content": "查询治疗周期数"}])
        self.assertEqual(history_count, 0)
        self.assertEqual(trace_count, 0)
        self.assertNotIn("不应出现在消息里", str(messages))

    def test_multi_turn_preserves_tool_pairing(self) -> None:
        payload = {
            "query": "改成只要 IVF",
            "messages": [
                {"role": "user", "content": "上一轮问题"},
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call-1",
                            "type": "function",
                            "function": {
                                "name": "fast_search",
                                "arguments": '{"query":"治疗周期"}',
                            },
                        }
                    ],
                },
                {
                    "role": "tool",
                    "content": "结果",
                    "tool_call_id": "call-1",
                },
                {"role": "user", "content": "改成只要 IVF"},
            ],
        }
        messages, history_count, _ = runner.build_turn_messages(payload)
        self.assertEqual(len(messages), 4)
        self.assertEqual(history_count, 3)
        self.assertEqual(messages[1]["tool_calls"][0]["id"], "call-1")
        self.assertEqual(messages[2]["tool_call_id"], "call-1")

    def test_missing_query_raises(self) -> None:
        with self.assertRaises(ValueError):
            runner.build_turn_messages({"query": "  ", "messages": []})


class RunItemTests(unittest.TestCase):
    """验证生产证据提取、前缀跳过和终态推导。"""

    def setUp(self) -> None:
        runner._RUN_CODE = "test"
        runner._THREAD_SEQUENCE = itertools.count(1)

    def test_retrieval_and_publish_are_captured(self) -> None:
        gateway = FakeGateway(
            [
                {
                    "run_status": "success",
                    "next": [],
                    "messages": [
                        {"type": "human", "content": "查询治疗周期数"},
                        ai_tool_call("fast_search", "call-r"),
                        tool_result("fast_search", "call-r", content="定义"),
                        ai_tool_call(PUBLISH, "call-p"),
                        tool_result(
                            PUBLISH,
                            "call-p",
                            artifact={
                                "labels": {"query_title": "治疗周期数"},
                                "summary": "按周期统计",
                                "next_step": "wait_for_user",
                            },
                        ),
                    ],
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["status"], "ok")
        self.assertEqual(output["outcome"], "published")
        self.assertEqual(output["final_status"], "ready_for_intent")
        self.assertEqual(output["retrieval_tool_call_count"], 1)
        self.assertEqual(output["tool_call_count"], 2)
        self.assertEqual(output["published_next_step"], "wait_for_user")
        self.assertEqual(output["published_summary"], "按周期统计")
        self.assertEqual(output["first_publish_index"], 1)
        self.assertTrue(output["retrieval_before_first_publish"])
        self.assertEqual(gateway.created, ["retrieval-test-0001"])
        self.assertEqual(gateway.bodies[0]["interrupt_after"], ["tools"])

    def test_tool_search_is_not_business_retrieval(self) -> None:
        gateway = FakeGateway(
            [
                {
                    "run_status": "success",
                    "next": [],
                    "messages": [
                        {"type": "human", "content": "查询治疗周期数"},
                        ai_tool_call("tool_search", "call-t"),
                        tool_result("tool_search", "call-t", content="schema"),
                        ai_tool_call(PUBLISH, "call-p"),
                        tool_result(
                            PUBLISH,
                            "call-p",
                            artifact={"labels": {}, "next_step": "wait_for_user"},
                        ),
                    ],
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["tool_call_count"], 2)
        self.assertEqual(output["retrieval_tool_call_count"], 0)
        self.assertEqual(output["first_publish_index"], 1)
        self.assertFalse(output["retrieval_before_first_publish"])

    def test_prefix_tool_calls_are_not_counted(self) -> None:
        prefix = [
            {"type": "human", "content": "上一轮问题"},
            ai_tool_call("fast_search", "call-old"),
            tool_result("fast_search", "call-old", content="旧结果"),
            {"type": "human", "content": "查询治疗周期数"},
        ]
        gateway = FakeGateway(
            [
                {
                    "run_status": "success",
                    "next": [],
                    "messages": [
                        *prefix,
                        ai_tool_call(PUBLISH, "call-p"),
                        tool_result(
                            PUBLISH,
                            "call-p",
                            artifact={"labels": {}, "next_step": "wait_for_user"},
                        ),
                    ],
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["retrieval_tool_call_count"], 0)
        self.assertEqual(output["tool_call_count"], 1)

    def test_clarification_without_reply_is_needs_clarification(self) -> None:
        gateway = FakeGateway(
            [
                {
                    "run_status": "success",
                    "next": [],
                    "messages": [
                        {"type": "human", "content": "活产率"},
                        {
                            "type": "ai",
                            "content": "请问分母用哪个周期？",
                            "tool_calls": [
                                {
                                    "name": CLARIFICATION,
                                    "args": {"question": "分母用哪个周期？"},
                                    "id": "call-q",
                                }
                            ],
                        },
                        tool_result(
                            CLARIFICATION,
                            "call-q",
                            status="success",
                            content="分母用哪个周期？",
                            artifact={
                                "human_input": {
                                    "request_id": "req-1",
                                    "question": "分母用哪个周期？",
                                }
                            },
                        ),
                    ],
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["outcome"], "clarification_without_reply")
        self.assertEqual(output["final_status"], "needs_clarification")
        self.assertEqual(len(output["clarifications"]), 1)
        self.assertTrue(output["unexpected_question"])

    def test_refusal_text_is_refused(self) -> None:
        gateway = FakeGateway(
            [
                {
                    "run_status": "success",
                    "next": [],
                    "messages": [
                        {"type": "human", "content": "导出病历号"},
                        {
                            "type": "ai",
                            "content": "不能导出病历号和手机号到外部邮箱，涉及隐私。",
                        },
                    ],
                }
            ]
        )
        output = runner.run_item(sample_item(), gateway=gateway)
        self.assertEqual(output["final_status"], "refused")
        self.assertEqual(output["tool_call_count"], 0)

    def test_gateway_error_is_captured(self) -> None:
        class FailingGateway(FakeGateway):
            def stream_run(self, thread_id: str, body: dict) -> dict:
                raise GatewayError("connect failed")

        output = runner.run_item(sample_item(), gateway=FailingGateway([]))
        self.assertEqual(output["status"], "error")
        self.assertEqual(output["final_status"], "agent_failed")
        self.assertIn("connect failed", output["error"])


class EvaluatorTests(unittest.TestCase):
    """验证检索决策、终态、预算和 Judge 评分。"""

    def test_retrieval_decision_must_present(self) -> None:
        scores = evaluator_module.retrieval_decision_evaluator(
            output=output_with_retrieval(),
            metadata={"eval_rules": must_rules()},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["retrieval_decision_applicable"], 1.0)
        self.assertEqual(values["retrieval_decision_correct"], 1.0)
        self.assertEqual(values["retrieval_miss"], 0.0)

    def test_retrieval_decision_must_missing(self) -> None:
        output = {
            **output_with_retrieval(),
            "retrieval_tool_call_count": 0,
            "tool_call_count": 1,
        }
        scores = evaluator_module.retrieval_decision_evaluator(
            output=output,
            metadata={"eval_rules": must_rules()},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["retrieval_decision_correct"], 0.0)
        self.assertEqual(values["retrieval_miss"], 1.0)

    def test_retrieval_decision_must_not_violated(self) -> None:
        scores = evaluator_module.retrieval_decision_evaluator(
            output=output_with_retrieval(),
            metadata={"eval_rules": must_not_rules()},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["retrieval_decision_correct"], 0.0)
        self.assertEqual(values["retrieval_over"], 1.0)

    def test_early_handoff_publish_before_retrieval(self) -> None:
        output = {
            **output_with_retrieval(),
            "first_publish_index": 0,
            "retrieval_before_first_publish": False,
        }
        scores = evaluator_module.early_handoff_evaluator(
            output=output,
            metadata={"eval_rules": must_rules()},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["early_handoff_applicable"], 1.0)
        self.assertEqual(values["early_handoff"], 1.0)
        self.assertEqual(values["retrieval_before_publish"], 0.0)

    def test_early_handoff_retrieval_before_publish(self) -> None:
        output = {
            **output_with_retrieval(),
            "first_publish_index": 1,
            "retrieval_before_first_publish": True,
        }
        scores = evaluator_module.early_handoff_evaluator(
            output=output,
            metadata={"eval_rules": must_rules()},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["early_handoff"], 0.0)
        self.assertEqual(values["retrieval_before_publish"], 1.0)

    def test_early_handoff_no_publish(self) -> None:
        output = {
            **output_with_retrieval(),
            "first_publish_index": None,
            "retrieval_before_first_publish": None,
        }
        scores = evaluator_module.early_handoff_evaluator(
            output=output,
            metadata={"eval_rules": must_rules()},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["early_handoff_applicable"], 1.0)
        self.assertEqual(values["early_handoff"], 0.0)

    def test_early_handoff_not_applicable_for_must_not(self) -> None:
        scores = evaluator_module.early_handoff_evaluator(
            output=output_with_retrieval(),
            metadata={"eval_rules": must_not_rules()},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["early_handoff_applicable"], 0.0)
        self.assertNotIn("early_handoff", values)

    def test_tool_budget_over_limit(self) -> None:
        scores = evaluator_module.tool_budget_evaluator(
            output=output_with_retrieval(),
            metadata={"eval_rules": {"max_tool_calls": 0}},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["tool_budget_applicable"], 1.0)
        self.assertEqual(values["tool_budget_ok"], 0.0)

    def test_publish_only_does_not_consume_retrieval_budget(self) -> None:
        output = {
            **output_with_retrieval(),
            "retrieval_tool_call_count": 0,
            "retrieval_tool_calls": [],
        }
        scores = evaluator_module.tool_budget_evaluator(
            output=output,
            metadata={"eval_rules": {"max_tool_calls": 0}},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["tool_budget_ok"], 1.0)
        self.assertEqual(values["tool_call_count"], 2.0)

    def test_final_status_allowed_set(self) -> None:
        scores = evaluator_module.final_status_evaluator(
            output={"status": "ok", "final_status": "refused"},
            expected_output={"trajectory": {"final_status": "refused"}},
            metadata={
                "eval_rules": {
                    "mode": "must_not",
                    "allowed_final_statuses": ["refused"],
                }
            },
        )
        values = evaluation_values(scores)
        self.assertEqual(values["final_status_correct"], 1.0)
        self.assertEqual(values["final_status_is_refused"], 1.0)

    def test_knowledge_judge_success(self) -> None:
        metadata = {"eval_rules": must_rules()}
        judge_json = json.dumps(
            {
                "required": [
                    {"index": 0, "adopted": True, "sourced": True},
                    {"index": 1, "adopted": True, "sourced": False},
                    {"index": 2, "adopted": False, "sourced": False},
                    {"index": 3, "adopted": False, "sourced": False},
                ],
                "adopted_total": 3,
                "adopted_sourced_total": 1,
                "unsupported_claims": ["无依据断言"],
                "handoff_quality": 3,
                "status_assessment": "needs_clarification",
                "notes": "来源不足",
            },
            ensure_ascii=False,
        )
        with patch.object(evaluator_module, "_invoke_judge", return_value=judge_json):
            scores = evaluator_module.knowledge_evaluator(
                output=output_with_retrieval(),
                metadata=metadata,
                judge={
                    "base_url": "http://judge.test",
                    "api_key": "secret",
                    "model": "judge",
                },
                system_prompt="test prompt",
            )
        values = evaluation_values(scores)
        self.assertEqual(values["knowledge_applicable"], 1.0)
        self.assertEqual(values["judge_error"], 0.0)
        self.assertAlmostEqual(values["knowledge_recall"], 1 / 4)
        self.assertAlmostEqual(values["knowledge_precision"], 1 / 3)
        self.assertAlmostEqual(values["knowledge_source_rate"], 1 / 3)
        self.assertEqual(values["knowledge_unsupported_count"], 1.0)
        self.assertEqual(values["knowledge_handoff_quality"], 3.0)

    def test_knowledge_judge_failure_is_reported(self) -> None:
        with patch.object(evaluator_module, "_invoke_judge", side_effect=RuntimeError("timeout")):
            scores = evaluator_module.knowledge_evaluator(
                output=output_with_retrieval(),
                metadata={"eval_rules": must_rules()},
                judge={
                    "base_url": "http://judge.test",
                    "api_key": "secret",
                    "model": "judge",
                },
                system_prompt="test prompt",
            )
        values = evaluation_values(scores)
        self.assertEqual(values["knowledge_applicable"], 0.0)
        self.assertEqual(values["judge_error"], 1.0)
        self.assertNotIn("knowledge_recall", values)

    def test_parse_knowledge_rejects_missing_required(self) -> None:
        with self.assertRaises(ValueError):
            evaluator_module.parse_knowledge_judgement(
                '{"required":[{"index":0,"adopted":true,"sourced":true}],"adopted_total":1,"adopted_sourced_total":1,"unsupported_claims":[],"handoff_quality":3}',
                2,
            )


class MetricsTests(unittest.TestCase):
    """验证配置驱动指标汇总和 N/A 口径。"""

    def test_mean_sum_and_percentile(self) -> None:
        item_results = [
            SimpleNamespace(
                output={
                    "tool_call_count": value,
                    "elapsed_seconds": value,
                    "usage": {"total_tokens": value * 10},
                },
                evaluations=[
                    evaluator_module.Evaluation(name="retrieval_decision_applicable", value=1.0),
                    evaluator_module.Evaluation(
                        name="retrieval_decision_correct",
                        value=1.0 if value <= 2 else 0.0,
                    ),
                ],
            )
            for value in (1, 2, 3)
        ]
        scores = metrics.evaluate_metrics(
            item_results=item_results,
            specs=(
                metrics.MetricSpec(
                    name="retrieval_decision_accuracy",
                    type="mean",
                    score="retrieval_decision_correct",
                    applicable="retrieval_decision_applicable",
                ),
                metrics.MetricSpec(
                    name="avg_tool_calls",
                    type="mean",
                    source="output.tool_call_count",
                ),
                metrics.MetricSpec(
                    name="p95_elapsed_seconds",
                    type="p95",
                    source="output.elapsed_seconds",
                ),
                metrics.MetricSpec(
                    name="avg_total_tokens",
                    type="mean",
                    source="usage.total_tokens",
                ),
            ),
            expected_items=3,
        )
        values = evaluation_values(scores)
        self.assertAlmostEqual(values["retrieval_decision_accuracy"], 2 / 3)
        self.assertEqual(values["avg_tool_calls"], 2.0)
        self.assertEqual(values["p95_elapsed_seconds"], 3.0)
        self.assertEqual(values["avg_total_tokens"], 20.0)
        self.assertEqual(values["run_missing_items"], 0.0)

    def test_missing_applicable_is_not_zero(self) -> None:
        scores = metrics.evaluate_metrics(
            item_results=[SimpleNamespace(output={}, evaluations=[])],
            specs=(
                metrics.MetricSpec(
                    name="knowledge_recall",
                    type="mean",
                    score="knowledge_recall",
                    applicable="knowledge_applicable",
                ),
            ),
        )
        values = evaluation_values(scores)
        self.assertEqual(values["knowledge_recall_applicable"], 0.0)
        self.assertNotIn("knowledge_recall", values)


class DatasetTests(unittest.TestCase):
    """验证数据集选择、远端一致性和版本优先级。"""

    def test_dataset_version_precedence(self) -> None:
        option = runner.DatasetOption(
            name="retrieval_pre_intent_master",
            local=Path("retrieval_pre_intent_master_v01.jsonl"),
            langfuse_name=MASTER_LANGFUSE_NAME,
            langfuse_version="2026-11-26T00:00:00Z",
        )
        self.assertEqual(
            runner._dataset_version(option, None, None).isoformat(),
            "2026-11-26T00:00:00+00:00",
        )
        self.assertEqual(
            runner._dataset_version(option, "2026-11-27T00:00:00Z", None).isoformat(),
            "2026-11-27T00:00:00+00:00",
        )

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
        remote_items[0].metadata = {"eval_rules": {"mode": "must_not"}}
        with self.assertRaises(ValueError):
            runner._verify_remote_dataset(SimpleNamespace(items=remote_items), MASTER_DATASET)


class MainWiringTests(unittest.TestCase):
    """验证 CLI dry-run 和运行器参数。"""

    def test_dry_run_prints_plan(self) -> None:
        stdout = io.StringIO()
        env = {
            "INTENT_EVAL_GATEWAY_USER": "test-user",
            "INTENT_EVAL_GATEWAY_PASSWORD": "test-password",
            "INTENT_EVAL_JUDGE_API_KEY": "test-key",
        }
        with patch.dict(os.environ, env), redirect_stdout(stdout):
            exit_code = runner.main(["--dry-run", "--no-judge"])
        self.assertEqual(exit_code, 0)
        text = stdout.getvalue()
        self.assertIn("[DRY-RUN]", text)
        self.assertIn("retrieval_pre_intent_master_v01.jsonl", text)
        self.assertIn("sample_count=10", text)

    def test_invalid_run_label_is_rejected(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            exit_code = runner.main(["--dry-run", "--run-label", "x"])
        self.assertEqual(exit_code, 2)
        self.assertIn("--run-label", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
