"""DataAgent 意图评测运行器的离线回归测试。

测试不访问 Langfuse、不调用真实模型，只覆盖：
- 提示词 A/B 分层
- 消息构造与冻结轨迹
- 工具调用截获与多轮澄清
- must/must_not、Schema、规则 Slot 与整次实验汇总
"""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_intent_evals as runner
from import_datasets_to_langfuse import DatasetFile, load_dataset_file
from langchain_core.messages import AIMessage


def load_gold_arguments() -> dict:
    """从 v01 首条正样本读取真实 Gold 参数。"""
    dataset = DatasetFile(
        path=runner.DEFAULT_DATASETS_DIR / "FC_functional_correctness" / "intent_FC_result_correctness_v01.jsonl",
        stem="intent_FC_result_correctness_v01",
        dimension_dir="FC_functional_correctness",
        langfuse_name="intent_evals/FC_functional_correctness/intent_FC_result_correctness_v01",
    )
    issues = load_dataset_file(dataset, allow_easy=False)
    if issues:
        raise AssertionError([issue.render() for issue in issues])
    return copy.deepcopy(dataset.items[0]["expected_output"]["value"][0]["arguments"])


GOLD_ARGUMENTS = load_gold_arguments()


def must_expectation() -> dict:
    """构造 must 期望。"""
    return {
        "kind": "tool_call",
        "target": "publish_intent_labels",
        "mode": "must",
        "arguments": copy.deepcopy(GOLD_ARGUMENTS),
    }


def must_not_expectation() -> dict:
    """构造 must_not 期望。"""
    return {
        "kind": "tool_call",
        "target": "publish_intent_labels",
        "mode": "must_not",
        "arguments": None,
    }


def output_with_publish() -> dict:
    """构造成功发布标签的 task 输出。"""
    return {
        "status": "ok",
        "error": None,
        "publish_calls": [
            {
                "name": "publish_intent_labels",
                "id": "call-1",
                "arguments": copy.deepcopy(GOLD_ARGUMENTS),
                "invalid": False,
            }
        ],
        "final_arguments": copy.deepcopy(GOLD_ARGUMENTS),
        "labels": copy.deepcopy(GOLD_ARGUMENTS["labels"]),
    }


def evaluation_values(evaluations) -> dict[str, float]:
    """把评分列表转成名称到数值的字典。"""
    return {evaluation.name: evaluation.value for evaluation in evaluations}


class PromptLayerTests(unittest.TestCase):
    """验证 A/B 只差 intent_route 一层。"""

    def test_remove_intent_route_keeps_other_layers(self) -> None:
        prompt = "<!-- data_agent/prompts/soul.md -->\nSOUL\n<!-- data_agent/prompts/intent_route.md -->\nROUTE\n<!-- data_agent/prompts/clarification.md -->\nCLARIFY\n<!-- data_agent/prompts/retrieval_guide.md -->\nRETRIEVAL\n"
        result = runner.prompt_without_intent_route(prompt)
        self.assertIn("SOUL", result)
        self.assertIn("CLARIFY", result)
        self.assertIn("RETRIEVAL", result)
        self.assertNotIn("ROUTE", result)
        self.assertNotIn("intent_route.md", result)

    def test_remove_intent_route_refuses_missing_markers(self) -> None:
        with self.assertRaises(ValueError):
            runner.prompt_without_intent_route("no markers here")

    def test_variant_layer_metadata(self) -> None:
        self.assertEqual(runner._prompt_layer_names("A"), runner.PROMPT_LAYER_NAMES)
        self.assertNotIn("intent_route.md", runner._prompt_layer_names("B"))


class MessageTests(unittest.TestCase):
    """验证被测模型只看到 input 上下文。"""

    def test_build_messages_includes_history_and_frozen_trace(self) -> None:
        item = {
            "id": "item-1",
            "input": {
                "query": "那按科室分组呢",
                "conversation_history": [
                    {"role": "user", "content": "查询2024年患者数量"},
                    {"role": "assistant", "content": "好的"},
                ],
                "trace": [{"role": "assistant", "message": "旧工具记录"}],
            },
            "expected_output": {"secret": "不应出现在消息里"},
        }
        with patch.object(runner, "build_variant_prompt", return_value="SYSTEM"):
            messages = runner.build_messages(item, "A")

        self.assertEqual(messages[0].content.splitlines()[0], "SYSTEM")
        self.assertIn("冻结参考轨迹", messages[0].content)
        self.assertIn("旧工具记录", messages[0].content)
        self.assertEqual([message.type for message in messages], ["system", "human", "ai", "human"])
        self.assertEqual(messages[-1].content, "那按科室分组呢")
        self.assertNotIn("不应出现在消息里", str([message.content for message in messages]))


class ExtractCallTests(unittest.TestCase):
    """验证有效与无效工具调用都被保留。"""

    def test_extract_calls_keeps_invalid(self) -> None:
        response = SimpleNamespace(
            tool_calls=[{"name": "publish_intent_labels", "id": "1", "args": {"a": 1}}],
            invalid_tool_calls=[{"name": "publish_intent_labels", "id": "2", "args": "{bad", "error": "parse"}],
        )
        calls = runner._extract_calls(response)
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[1]["invalid"])
        self.assertEqual(calls[1]["error"], "parse")


class VariantLoopTests(unittest.TestCase):
    """验证发布与澄清的多轮处理，不访问网络。"""

    def setUp(self) -> None:
        runner.langfuse = None

    def _item(self) -> dict:
        return {
            "id": "item-1",
            "input": {
                "query": "查询患者",
                "conversation_history": [],
                "trace": [],
                "user_replies": ["按2024年"],
            },
        }

    def test_publish_is_captured(self) -> None:
        response = AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "publish_intent_labels",
                    "args": copy.deepcopy(GOLD_ARGUMENTS),
                    "id": "call-1",
                    "type": "tool_call",
                }
            ],
        )
        stub = SimpleNamespace(bind_tools=lambda tools: stub, invoke=lambda messages: response)
        with (
            patch.object(runner, "get_model", return_value=stub),
            patch.object(runner, "_eval_tools", return_value=[]),
            patch.object(runner, "build_variant_prompt", return_value="SYSTEM"),
        ):
            output = runner._run_variant_inner(self._item(), "A")

        self.assertEqual(output["status"], "ok")
        self.assertEqual(output["publish_call_count"], 1)
        self.assertEqual(output["final_arguments"]["next_step"], GOLD_ARGUMENTS["next_step"])
        self.assertIsNotNone(output["labels"])

    def test_clarification_uses_scripted_reply(self) -> None:
        clarification = AIMessage(
            content="请问时间范围？",
            tool_calls=[
                {
                    "name": "ask_clarification",
                    "args": {"question": "时间范围？"},
                    "id": "call-q",
                    "type": "tool_call",
                }
            ],
        )
        publish = AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "publish_intent_labels",
                    "args": copy.deepcopy(GOLD_ARGUMENTS),
                    "id": "call-1",
                    "type": "tool_call",
                }
            ],
        )
        seen_messages: list = []

        class Stub:
            def bind_tools(self, tools):
                return self

            def invoke(self, messages):
                seen_messages.append(list(messages))
                return clarification if len(seen_messages) == 1 else publish

        with (
            patch.object(runner, "get_model", return_value=Stub()),
            patch.object(runner, "_eval_tools", return_value=[]),
            patch.object(runner, "build_variant_prompt", return_value="SYSTEM"),
        ):
            output = runner._run_variant_inner(self._item(), "A")

        self.assertEqual(output["status"], "ok")
        self.assertEqual(len(output["clarification_calls"]), 1)
        self.assertFalse(output["unexpected_question"])
        second_round = seen_messages[1]
        self.assertIn("按2024年", [message.content for message in second_round])


class EvaluatorTests(unittest.TestCase):
    """验证评分口径与适用性。"""

    def test_publish_call_must_present(self) -> None:
        scores = runner.publish_call_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["publish_call_applicable"], 1.0)
        self.assertEqual(values["publish_call_correct"], 1.0)

    def test_publish_call_must_missing(self) -> None:
        scores = runner.publish_call_evaluator(
            output={**output_with_publish(), "publish_calls": [], "final_arguments": None, "labels": None},
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        self.assertEqual(evaluation_values(scores)["publish_call_correct"], 0.0)

    def test_publish_call_must_not_violated(self) -> None:
        scores = runner.publish_call_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_not_expectation()]},
            metadata={},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["publish_call_applicable"], 1.0)
        self.assertEqual(values["publish_call_correct"], 0.0)

    def test_publish_call_execution_error_is_not_applicable(self) -> None:
        scores = runner.publish_call_evaluator(
            output={"status": "error", "error": "boom"},
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["publish_call_applicable"], 0.0)
        self.assertNotIn("publish_call_correct", values)

    def test_schema_accepts_gold_arguments(self) -> None:
        scores = runner.tool_arguments_match(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
            metadata={"eval_rules": {"next_step_match": "schema_only"}},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["arguments_schema_valid_applicable"], 1.0)
        self.assertEqual(values["arguments_schema_valid"], 1.0)
        self.assertEqual(values["next_step_correct"], 1.0)

    def test_schema_rejects_invalid_enum(self) -> None:
        output = output_with_publish()
        invalid_arguments = {
            "labels": {"query_type": "不存在的查询类型"},
            "next_step": "auto_continue",
        }
        output["final_arguments"] = invalid_arguments
        output["publish_calls"][-1]["arguments"] = invalid_arguments
        scores = runner.tool_arguments_match(
            output=output,
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        self.assertEqual(evaluation_values(scores)["arguments_schema_valid"], 0.0)

    def test_rule_slot_exact_match(self) -> None:
        scores = runner.rule_slot_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["rule_slot_applicable"], 1.0)
        self.assertEqual(values["rule_intent_exact_match"], 1.0)
        self.assertEqual(values["rule_slot_fp"], 0.0)
        self.assertEqual(values["rule_slot_fn"], 0.0)

    def test_rule_slot_reports_mismatch(self) -> None:
        output = output_with_publish()
        labels = copy.deepcopy(output["final_arguments"]["labels"])
        labels["query_type"] = "趋势分析" if labels["query_type"] != "趋势分析" else "明细查询"
        output["final_arguments"] = {**output["final_arguments"], "labels": labels}
        scores = runner.rule_slot_evaluator(
            output=output,
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        values = evaluation_values(scores)
        self.assertEqual(values["rule_intent_exact_match"], 0.0)
        self.assertGreater(values["rule_slot_fp"] + values["rule_slot_fn"], 0)

    def test_aggregate_micro_f1(self) -> None:
        evaluations = runner.rule_slot_evaluator(
            output=output_with_publish(),
            expected_output={"value": [must_expectation()]},
            metadata={},
        )
        item_results = [SimpleNamespace(evaluations=evaluations)]
        run_scores = runner.aggregate_intent_results(item_results=item_results)
        values = evaluation_values(run_scores)
        self.assertEqual(values["run_scored_items"], 1.0)
        self.assertEqual(values["run_micro_rule_slot_f1"], 1.0)

    def test_aggregate_marks_judge_unavailable(self) -> None:
        item_results = [
            SimpleNamespace(
                evaluations=[
                    runner.Evaluation(name="judge_slot_applicable", value=0.0),
                    runner.Evaluation(name="slot_skip", value=0.0),
                ]
            )
        ]
        run_scores = runner.aggregate_intent_results(item_results=item_results)
        values = evaluation_values(run_scores)
        self.assertEqual(values["run_micro_slot_applicable"], 0.0)
        self.assertNotIn("run_micro_slot_f1", values)


class SlotAndJudgeParsingTests(unittest.TestCase):
    """验证槽位展开和 Judge JSON 的严格解析。"""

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
            "presentation": {
                "fields": ["患者姓名"],
                "result_formats": ["数据表格"],
            },
        }
        slots = runner.extract_slots(labels)
        categories = {slot["category"] for slot in slots}
        self.assertEqual(
            categories,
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

    def test_rule_counts_one_to_one(self) -> None:
        gold = [
            {"category": "查询对象", "text": "患者"},
            {"category": "查询对象", "text": "就诊记录"},
        ]
        predicted = [
            {"category": "查询对象", "text": " 患者 "},
            {"category": "查询对象", "text": "科室"},
        ]
        self.assertEqual(runner.rule_slot_counts(gold, predicted), (1, 1, 1))

    def test_parse_judge_matches_valid(self) -> None:
        gold = [{"category": "查询对象", "text": "患者"}]
        predicted = [{"category": "查询对象", "text": "病人"}]
        matches = runner.parse_judge_matches('{"matches":[{"gold":0,"predicted":0,"reason":"同义"}]}', gold, predicted)
        self.assertEqual(matches[0]["reason"], "同义")

    def test_parse_judge_rejects_cross_category(self) -> None:
        gold = [{"category": "查询对象", "text": "患者"}]
        predicted = [{"category": "业务指标", "text": "患者"}]
        with self.assertRaises(ValueError):
            runner.parse_judge_matches('{"matches":[{"gold":0,"predicted":0}]}', gold, predicted)

    def test_parse_judge_rejects_duplicate(self) -> None:
        gold = [
            {"category": "查询对象", "text": "患者"},
            {"category": "查询对象", "text": "就诊"},
        ]
        predicted = [{"category": "查询对象", "text": "病人"}]
        with self.assertRaises(ValueError):
            runner.parse_judge_matches(
                '{"matches":[{"gold":0,"predicted":0},{"gold":1,"predicted":0}]}',
                gold,
                predicted,
            )


class SelectionTests(unittest.TestCase):
    """验证数据集选择和别名。"""

    def test_resolve_dataset_alias(self) -> None:
        self.assertEqual(runner._resolve_dataset_name("master"), "intent_evals/intent_master_v01")
        with self.assertRaises(ValueError):
            runner._resolve_dataset_name("unknown")

    def test_select_items_by_id_and_limit(self) -> None:
        dataset = SimpleNamespace(items=[SimpleNamespace(id=f"id-{i}") for i in range(5)])
        self.assertEqual([item.id for item in runner._select_items(dataset, ["id-2"], None)], ["id-2"])
        self.assertEqual(len(runner._select_items(dataset, [], 2)), 2)
        with self.assertRaises(ValueError):
            runner._select_items(dataset, ["missing"], None)


class RemoteVerifyTests(unittest.TestCase):
    """验证固定版本取回后的远端 Gold 一致性检查。"""

    def setUp(self) -> None:
        self.dataset_file = DatasetFile(
            path=runner.DEFAULT_DATASETS_DIR / "FC_functional_correctness" / "intent_FC_result_correctness_v01.jsonl",
            stem="intent_FC_result_correctness_v01",
            dimension_dir="FC_functional_correctness",
            langfuse_name="intent_evals/FC_functional_correctness/intent_FC_result_correctness_v01",
        )
        issues = load_dataset_file(self.dataset_file, allow_easy=False)
        self.assertEqual(issues, [])

    def _remote_dataset(self):
        items = []
        for local in self.dataset_file.items:
            payload = {
                "id": local["id"],
                "input": local["input"],
                "expected_output": local["expected_output"],
                "metadata": local["metadata"],
            }
            for key in ("source_trace_id", "source_observation_id", "status"):
                if key in local:
                    payload[key] = local[key]
            items.append(SimpleNamespace(**payload))
        return SimpleNamespace(items=items)

    def test_exact_match_passes(self) -> None:
        runner._verify_remote_dataset(self._remote_dataset(), self.dataset_file)

    def test_changed_gold_raises(self) -> None:
        remote = self._remote_dataset()
        remote.items[0].expected_output = {"value": []}
        with self.assertRaises(ValueError):
            runner._verify_remote_dataset(remote, self.dataset_file)

    def test_missing_item_raises(self) -> None:
        remote = self._remote_dataset()
        remote.items.pop()
        with self.assertRaises(ValueError):
            runner._verify_remote_dataset(remote, self.dataset_file)


if __name__ == "__main__":
    unittest.main()
