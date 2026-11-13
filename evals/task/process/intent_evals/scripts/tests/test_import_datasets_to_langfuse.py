"""DataAgent 意图标签数据校验与 Langfuse 回读的回归测试。"""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from import_datasets_to_langfuse import (
    DEFAULT_DATASETS_DIR,
    TOOL_SCHEMA_VERSION,
    DatasetFile,
    discover_dataset_files,
    import_dataset,
    load_dataset_file,
    validate_global_item_ids,
    validate_item,
    verify_dataset,
)


class BusinessLabelTests(unittest.TestCase):
    """验证工具合同、业务语义和既有标注的保存。"""

    def setUp(self) -> None:
        self.dataset = DatasetFile(
            path=Path("intent_FC_result_correctness_v01.jsonl"),
            stem="intent_FC_result_correctness_v01",
            dimension_dir="FC_functional_correctness",
            langfuse_name="intent_evals/FC_functional_correctness/intent_FC_result_correctness_v01",
        )
        legacy = {
            "query_theme": "ICSI治疗周期统计",
            "query_object": ["治疗周期"],
            "query_method": "统计分析",
            "analysis_type": "单值统计",
            "metrics": [
                {
                    "name": "周期数量",
                    "expression": "统计符合条件的治疗周期数量，每个周期只计一次",
                }
            ],
            "dimensions": [],
            "filters": [{"field": "授精方式", "operator": "=", "value": "ICSI"}],
            "time_condition": {
                "field": "周期日期",
                "range": "2024年",
                "granularity": "年",
                "calculation_basis": "周期日期",
            },
            "sort": [],
            "limit": None,
            "presentation": "表格",
        }
        arguments = {
            "labels": {
                "query_title": "ICSI治疗周期统计",
                "query_objects": ["治疗周期"],
                "query_type": "单值统计",
                "business_metrics": ["周期数量"],
                "analysis_dimensions": [],
                "filters": {
                    "conditions": ["授精方式=ICSI"],
                    "time": {
                        "start_date": "2024-01-01",
                        "end_date": "2024-12-31",
                        "time_basis": "周期日期",
                        "granularity": None,
                    },
                    "sort_by": [],
                    "limit": None,
                },
                "presentation": {"fields": [], "result_formats": []},
            },
            "next_step": "auto_continue",
        }
        self.item = {
            "id": "intent_fc_result_correctness_v01_0001",
            "input": {
                "query": "统计2024年ICSI治疗周期数量",
                "conversation_history": [],
                "trace": [],
                "user_replies": [],
            },
            "expected_output": {
                "value": [
                    {
                        "kind": "tool_call",
                        "target": "publish_intent_labels",
                        "mode": "must",
                        "arguments": copy.deepcopy(arguments),
                    }
                ]
            },
            "metadata": {
                "test_types": ["intent"],
                "task": "T03 单指标统计",
                "difficulty": "medium",
                "eval_dimensions": ["FC/result_correctness"],
                "scenario_tags": [],
                "eval_rules": {
                    "order": "strict",
                    "slot_match": {"mode": "semantic_equivalence"},
                    "next_step_match": "schema_only",
                },
                "task_raw_value": [
                    {
                        "target": "publish_intent_labels",
                        "tool_schema_version": TOOL_SCHEMA_VERSION,
                        "value": copy.deepcopy(arguments),
                        "legacy_tool_schema_version": "intent_label@2026-11-10",
                        "legacy_value": legacy,
                    }
                ],
            },
        }

    def issues(self) -> list[str]:
        return [
            issue.message
            for issue in validate_item(
                self.item, dataset_file=self.dataset, line=1, allow_easy=False
            )
        ]

    def test_business_terms_and_user_identifiers_are_allowed(self) -> None:
        arguments = self.item["expected_output"]["value"][0]["arguments"]
        arguments["labels"]["filters"]["conditions"].extend(
            ["病历号=2023-0456", "年龄>=35"]
        )
        self.item["metadata"]["task_raw_value"][0]["value"] = copy.deepcopy(arguments)
        self.assertEqual([], self.issues())

    def test_tool_schema_rejects_legacy_fields_and_invalid_types(self) -> None:
        base = copy.deepcopy(self.item)
        for change in (
            lambda a: a.pop("next_step"),
            lambda a: a.update(next_step="stop"),
            lambda a: a.update(query_theme="旧主题"),
            lambda a: a.update(labels=[]),
            lambda a: a["labels"]["filters"]["time"].update(start_date="2024-02-30"),
            lambda a: a["labels"]["filters"].update(limit=0),
            lambda a: a["labels"]["presentation"].update(result_formats=["表格"]),
        ):
            with self.subTest(change=change):
                self.item = copy.deepcopy(base)
                change(self.item["expected_output"]["value"][0]["arguments"])
                self.assertTrue(any("Schema" in issue for issue in self.issues()))

    def test_physical_names_are_rejected_in_all_label_slots(self) -> None:
        base = copy.deepcopy(self.item)
        for field, value in (
            ("query_objects", ["treatment_cycle"]),
            ("query_objects", ["embryopgt"]),
            ("query_objects", ["EmbryoOperationRecord"]),
            ("business_metrics", ["patient_count"]),
            ("analysis_dimensions", ["cycle_type"]),
        ):
            with self.subTest(field=field, value=value):
                self.item = copy.deepcopy(base)
                self.item["expected_output"]["value"][0]["arguments"]["labels"][
                    field
                ] = value
                self.assertTrue(
                    any("业务" in issue or "数据库" in issue for issue in self.issues())
                )

    def test_sql_is_rejected_even_with_chinese_identifiers(self) -> None:
        labels = self.item["expected_output"]["value"][0]["arguments"]["labels"]
        for expression in (
            "COUNT(DISTINCT patient_id)",
            "COUNT(DISTINCT 患者编号)",
            "SUM(CASE WHEN 妊娠类型='临床妊娠' THEN 1 ELSE 0 END)",
        ):
            with self.subTest(expression=expression):
                labels["business_metrics"] = [expression]
                self.assertTrue(any("SQL" in issue for issue in self.issues()))

    def test_database_codes_are_rejected_but_numeric_thresholds_are_allowed(
        self,
    ) -> None:
        labels = self.item["expected_output"]["value"][0]["arguments"]["labels"]
        for condition in (
            "授精方式=2",
            "授精方式 IN [2,4]",
            "胚胎状态=4",
            "周期类型=1",
            "胚胎状态=TRANSFERRED",
            "patient=1",
        ):
            with self.subTest(condition=condition):
                labels["filters"]["conditions"] = [condition]
                self.assertTrue(
                    any("编码" in issue or "业务" in issue for issue in self.issues())
                )

    def test_raw_annotation_is_checked_and_must_match_expected(self) -> None:
        raw = self.item["metadata"]["task_raw_value"][0]
        raw["value"]["labels"]["query_objects"] = ["patient"]
        messages = self.issues()
        self.assertTrue(
            any("task_raw_value" in issue and "业务" in issue for issue in messages)
        )
        self.assertTrue(any("一致" in issue for issue in messages))
        raw["legacy_value"]["metrics"][0]["expression"] = "COUNT(DISTINCT patient_id)"
        self.assertTrue(
            any("legacy_value" in issue and "SQL" in issue for issue in self.issues())
        )

    def test_historical_labels_are_checked_without_rewriting_tool_errors(self) -> None:
        self.item["input"]["trace"] = [
            {
                "role": "tool",
                "message": '<tool-response>{"code":"INVALID_PARAMETER","message":"参数错误"}</tool-response>',
            }
        ]
        self.assertEqual([], self.issues())
        for historical in (
            {"labels": {"query_title": "患者", "query_objects": ["treatment_cycle"]}},
            {
                **copy.deepcopy(
                    self.item["metadata"]["task_raw_value"][0]["legacy_value"]
                ),
                "query_object": ["treatment_cycle"],
            },
        ):
            with self.subTest(historical=historical):
                self.item["input"]["conversation_history"] = [
                    {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "name": "publish_intent_labels",
                                "arguments": json.dumps(historical, ensure_ascii=False),
                            }
                        ],
                    }
                ]
                self.assertTrue(
                    any(
                        "conversation_history" in issue and "业务" in issue
                        for issue in self.issues()
                    )
                )

    def test_negative_expectation_keeps_null_annotation(self) -> None:
        self.item["expected_output"]["value"][0].update(mode="must_not", arguments=None)
        raw = self.item["metadata"]["task_raw_value"][0]
        raw["value"] = None
        raw["legacy_value"] = None
        self.assertEqual([], self.issues())

    def test_duplicate_item_ids_within_one_file_are_rejected(self) -> None:
        self.dataset.items = [self.item, copy.deepcopy(self.item)]
        self.assertTrue(validate_global_item_ids([self.dataset]))

    def test_same_count_but_stale_remote_content_is_rejected(self) -> None:
        self.dataset.items = [self.item]
        stale = copy.deepcopy(self.item["expected_output"])
        stale["value"][0]["arguments"]["labels"]["query_objects"] = ["treatment_cycle"]
        remote = SimpleNamespace(
            id=self.item["id"],
            input=self.item["input"],
            expected_output=stale,
            metadata=self.item["metadata"],
        )
        client = SimpleNamespace(
            get_dataset=lambda name: SimpleNamespace(items=[remote])
        )
        with self.assertRaisesRegex(ValueError, "内容|一致"):
            verify_dataset(client, self.dataset)

    def test_import_upserts_and_verifies_the_full_content(self) -> None:
        self.dataset.items = [self.item]
        written = []
        client = SimpleNamespace(
            create_dataset=lambda **kwargs: None,
            create_dataset_item=lambda **kwargs: written.append(kwargs),
            get_dataset=lambda name: SimpleNamespace(
                items=[SimpleNamespace(**written[0])]
            ),
        )
        self.assertEqual(1, import_dataset(client, self.dataset, verbose=False))
        self.assertEqual(1, verify_dataset(client, self.dataset))
        self.assertEqual(self.item["expected_output"], written[0]["expected_output"])

    def test_dataset_creation_errors_are_not_silently_ignored(self) -> None:
        class ApiFailure(Exception):
            status_code = 500

        def fail(**kwargs):
            raise ApiFailure("service failure")

        self.dataset.items = [self.item]
        client = SimpleNamespace(
            create_dataset=fail,
            get_dataset=lambda name: SimpleNamespace(items=[]),
        )
        with self.assertRaises(ApiFailure):
            import_dataset(client, self.dataset, verbose=False)

    def test_real_datasets_and_master_remain_consistent(self) -> None:
        datasets = discover_dataset_files(DEFAULT_DATASETS_DIR)
        sources = {}
        master = []
        for dataset in datasets:
            issues = load_dataset_file(dataset, allow_easy=False)
            self.assertEqual([], [issue.render() for issue in issues])
            if dataset.is_master:
                master = dataset.items
            else:
                sources.update({item["id"]: item for item in dataset.items})
        self.assertEqual([], validate_global_item_ids(datasets))
        self.assertEqual(94, len(sources))
        self.assertEqual(94, len(master))
        for item in master:
            source = sources[item["metadata"]["source_dataset_item_id"]]
            self.assertEqual(source["input"], item["input"])
            self.assertEqual(source["expected_output"], item["expected_output"])
            metadata = dict(item["metadata"])
            metadata.pop("source_dataset_item_id")
            self.assertEqual(source["metadata"], metadata)
            self.assertEqual(json.loads(json.dumps(item, ensure_ascii=False)), item)


if __name__ == "__main__":
    unittest.main()
