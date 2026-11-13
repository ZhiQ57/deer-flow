#!/usr/bin/env python3
"""Project the v01 intent dataset onto the production labels tool contract.

Run with the backend virtualenv. The default is a dry run; --apply writes the
JSONL files and --check verifies that the existing files are already migrated.
The original annotation is retained in each task_raw_value entry.
"""

from __future__ import annotations

import argparse
import calendar
import copy
import importlib.util
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = TASK_DIR / "datasets" / "v01"
REPO_DIR = Path(__file__).resolve().parents[5]
TOOL_PATH = (
    REPO_DIR / "backend/packages/extensions/data_agent/tools/query_labels_tool.py"
)
OLD_TOOL = "publish_intent_label"
NEW_TOOL = "publish_intent_labels"
NEW_SCHEMA = "publish_intent_labels@2026-11-13"


def tool_args_model():
    spec = importlib.util.spec_from_file_location(
        "intent_labels_migration_contract", TOOL_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load tool contract: {TOOL_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.publish_query_labels_tool.args_schema


def special_id(row):
    return row["metadata"].get("source_dataset_item_id", row["id"])


def visible_user_text(row):
    history = row["input"]["conversation_history"]
    return " ".join(
        [
            *(str(m.get("content", "")) for m in history if m.get("role") == "user"),
            row["input"]["query"],
        ]
    )


def temporal_range(old, row):
    """Resolve explicit calendar bounds and retain unanchored ranges in words."""
    if old is None:
        return None, None, []
    raw_range = old["range"]
    compact = re.sub(r"\s+", "", raw_range)
    if special_id(row) == "intent_rs_consistency_v01_0011":
        # Keep the visible query's open-ended range without inventing an end date.
        return date(2023, 1, 1).isoformat(), None, ["2023年以来至今"]
    if "{{" in compact:
        match = re.search(r"\d{4}-\d{2}-\d{2}", compact)
        return None, match.group(0) if match else None, [raw_range]
    if compact in {"去年", "今年", "上个月", "近三年"}:
        return None, None, [raw_range]
    match = re.fullmatch(r"(\d{4})年至今", compact)
    if match:
        return f"{match[1]}-01-01", None, [raw_range]
    match = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2})至(\d{4}-\d{2}-\d{2})(?:（含首尾日期）)?", compact
    )
    if match:
        return match[1], match[2], []
    match = re.fullmatch(r"(\d{4})年至(\d{4})年", compact)
    if match:
        return f"{match[1]}-01-01", f"{match[2]}-12-31", []
    match = re.fullmatch(r"(\d{4})年上半年", compact)
    if match:
        return f"{match[1]}-01-01", f"{match[1]}-06-30", []
    match = re.fullmatch(r"(\d{4})年(\d{1,2})月至(\d{1,2})月", compact)
    if match:
        year, first, last = map(int, match.groups())
        return (
            f"{year:04d}-{first:02d}-01",
            f"{year:04d}-{last:02d}-{calendar.monthrange(year, last)[1]:02d}",
            [],
        )
    match = re.fullmatch(r"(\d{4})年(\d{1,2})月", compact)
    if match:
        year, month = map(int, match.groups())
        return (
            f"{year:04d}-{month:02d}-01",
            f"{year:04d}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}",
            [],
        )
    match = re.fullmatch(r"(\d{4})年", compact)
    if match:
        return f"{match[1]}-01-01", f"{match[1]}-12-31", []
    raise ValueError(f"Unrecognized time range for {row['id']}: {raw_range}")


def time_basis(old, row):
    if old is None:
        return None
    text = visible_user_text(row)
    basis = old.get("calculation_basis") or old.get("field")
    if basis and basis in text:
        return basis
    if "建档" in text:
        return "建档日期"
    if "足月分娩" in text:
        return "分娩日期"
    if "已移植的胚胎" in text or "成功移植" in text or "每周的移植周期" in text:
        return "移植时间"
    if "做了多少次授精" in text:
        return "授精日期"
    return None


def time_granularity(row, dimensions):
    text = visible_user_text(row)
    if re.search(r"(?:每周|各周|按周)(?!期)|周度", text):
        return "周"
    if re.search(r"每个?月|各月|按月|月度", text):
        return "月"
    if re.search(r"每天|每日|各日|按日|日度", text):
        return "日"
    if re.search(r"每季度|各季度|按季度", text):
        return "季度"
    if re.search(r"(?:每年|各年|按年)(?!龄)|逐年|年度", text):
        return "年"
    if "年份" in dimensions and len(set(re.findall(r"(?:19|20)\d{2}年", text))) >= 2:
        return "年"
    return None


def condition_text(item):
    field, op, value = item["field"], item["operator"], item["value"]
    if op == "IN":
        return f"{field}属于{'、'.join(map(str, value))}"
    operator = {
        "=": "为",
        ">": "大于",
        ">=": "大于等于",
        "<": "小于",
        "<=": "小于等于",
    }[op]
    return f"{field}{operator}{value}"


def project(row, old):
    sid = special_id(row)
    text = visible_user_text(row)
    dims = [item["field"] for item in old["dimensions"]]
    if sid == "intent_pq_context_utilization_v01_0005":
        dims = ["年龄（每10岁一个区间）"]
    if sid == "intent_pq_context_utilization_v01_0016":
        dims = ["时间"]
    metrics = [item["name"] for item in old["metrics"]]
    if sid == "intent_pq_context_utilization_v01_0021":
        metrics = ["IVF授精周期数量"]
    if sid == "intent_pq_context_utilization_v01_0023":
        metrics = ["胚胎培养成功率（囊胚占比）"]
    if sid == "intent_fc_result_correctness_v01_0028":
        metrics = ["胚胎培养成功率（3PN胚胎占比）"]
    if sid == "intent_fc_result_correctness_v01_0024":
        metrics = ["成功妊娠率"]
    if sid == "intent_fc_result_correctness_v01_0029":
        metrics = ["存活新生儿数量（每名只计一次）"]
    if sid == "intent_fc_result_correctness_v01_0016":
        metrics = ["患者数量（每位患者只计一次）"]

    old_time = old["time_condition"]
    start, end, natural_time = temporal_range(old_time, row)
    conditions = []
    for item in old["filters"]:
        # Old absolute boundaries duplicate the time range and can contradict
        # relative queries. Keep the range, not those legacy date assumptions.
        if (
            old_time
            and item["field"] == old_time["field"]
            and item["operator"] in {">=", ">", "<", "<="}
        ):
            continue
        if sid == "intent_rs_consistency_v01_0004" and item["field"] == "周期类型":
            conditions.append("周期类型为冷冻周期")
        elif (
            sid == "intent_pq_context_utilization_v01_0027"
            and item["field"] == "周期结局"
        ):
            conditions.append("治疗周期失败")
        elif (
            sid == "intent_fc_result_correctness_v01_0021"
            and item["field"] == "分娩孕周"
        ):
            conditions.append("足月分娩")
        elif (
            sid == "intent_fc_result_correctness_v01_0029"
            and item["field"] == "生存状态"
        ):
            continue
        elif (
            sid == "intent_fc_result_correctness_v01_0034"
            and item["field"] == "生存状态"
        ):
            conditions.append("至少有一名存活新生儿")
        else:
            conditions.append(condition_text(item))
    conditions.extend(natural_time)
    if sid == "intent_fc_result_correctness_v01_0003":
        conditions.append("有PGT检测记录")
    if sid == "intent_fc_result_correctness_v01_0008":
        conditions.append("有取卵手术记录")
    if sid in {
        "intent_fc_result_correctness_v01_0020",
        "intent_pq_context_utilization_v01_0003",
        "intent_pq_context_utilization_v01_0008",
    }:
        conditions.append("周期类型为新鲜周期或冷冻周期")
    if sid == "intent_fc_result_correctness_v01_0007":
        conditions.append("每页显示20条（分页要求）")
    if sid == "intent_pq_context_utilization_v01_0025":
        conditions.append("治疗阶段从进周到取卵")

    query_type = "明细查询" if old["analysis_type"] == "明细" else old["analysis_type"]
    if query_type != "明细查询" and re.search(r"排名|前\s*\d+\s*名", text):
        query_type = "排名分析"
    ordering_requested = re.search(
        r"排序|降序|升序|从高到低|从低到高|从早到晚|从近到远|排列|排名|前\s*\d+|最多|最高|最少|最低",
        text,
    )
    sort_by = (
        [
            item["field"] + {"asc": "升序", "desc": "降序"}[item["order"]]
            for item in old["sort"]
        ]
        if ordering_requested
        else []
    )
    fields_by_id = {
        "intent_fc_result_correctness_v01_0003": ["胚胎", "诊断结果"],
        "intent_fc_result_correctness_v01_0010": ["周期号", "获卵总数"],
        "intent_fc_result_correctness_v01_0047": ["主治医生姓名", "取卵周期数"],
        "intent_pq_context_utilization_v01_0019": ["妊娠结局"],
        "intent_pq_context_utilization_v01_0029": ["B超结果"],
        "intent_pq_context_utilization_v01_0030": ["周期最终结局"],
    }
    formats = []
    query = row["input"]["query"]
    if re.search(r"表格|交叉表", query):
        formats.append("数据表格")
    if re.search(r"直接文字|文字告诉|用文字", query):
        formats.append("文字回答")
    for literal, label in [
        ("柱状图", "柱状图"),
        ("折线图", "折线图"),
        ("饼图", "饼图"),
    ]:
        if literal in query:
            formats.append(label)
    limit = None if sid == "intent_fc_result_correctness_v01_0007" else old["limit"]
    title_overrides = {
        "intent_fc_result_correctness_v01_0024": "治疗类型成功妊娠率统计",
        "intent_pq_context_utilization_v01_0001": "治疗类型周期数量统计",
        "intent_pq_context_utilization_v01_0016": "近三年临床妊娠率趋势",
        "intent_pq_context_utilization_v01_0025": "进周到取卵的周期记录查询",
        "intent_rs_consistency_v01_0004": "2023年冷冻周期治疗类型统计",
    }
    return {
        "labels": {
            "query_title": title_overrides.get(sid, old["query_theme"]),
            "query_objects": old["query_object"],
            "query_type": query_type,
            "business_metrics": metrics,
            "analysis_dimensions": dims,
            "filters": {
                "conditions": conditions,
                "time": {
                    "start_date": start,
                    "end_date": end,
                    "time_basis": time_basis(old_time, row),
                    "granularity": time_granularity(row, dims),
                },
                "sort_by": sort_by,
                "limit": limit,
            },
            "presentation": {
                "fields": fields_by_id.get(sid, []),
                "result_formats": formats,
            },
        },
        "next_step": "auto_continue",
    }


def migrate(row):
    updated = copy.deepcopy(row)
    actions = updated["expected_output"]["value"]
    raw_items = updated["metadata"]["task_raw_value"]
    if len(actions) != 1 or len(raw_items) != 1:
        raise ValueError(f"Expected one action and one raw annotation: {row['id']}")
    action, raw = actions[0], raw_items[0]
    if action["target"] == OLD_TOOL and raw["target"] == OLD_TOOL:
        if action["arguments"] != raw["value"]:
            raise ValueError(f"Old action/raw mismatch: {row['id']}")
        legacy, legacy_schema = copy.deepcopy(raw["value"]), raw["tool_schema_version"]
    elif action["target"] == NEW_TOOL and raw["target"] == NEW_TOOL:
        if action["arguments"] != raw["value"]:
            raise ValueError(f"Action/raw mismatch: {row['id']}")
        legacy, legacy_schema = (
            copy.deepcopy(raw["legacy_value"]),
            raw["legacy_tool_schema_version"],
        )
    else:
        raise ValueError(f"Unexpected tool target: {row['id']}")
    if action["mode"] == "must_not":
        if legacy is not None:
            raise ValueError(f"Negative sample has legacy arguments: {row['id']}")
        args = None
    elif action["mode"] == "must" and legacy is not None:
        args = project(updated, legacy)
    else:
        raise ValueError(f"Unexpected action mode/arguments: {row['id']}")
    action["target"] = NEW_TOOL
    action["arguments"] = args
    raw.update(
        target=NEW_TOOL,
        tool_schema_version=NEW_SCHEMA,
        value=copy.deepcopy(args),
        legacy_value=legacy,
        legacy_tool_schema_version=legacy_schema,
    )
    updated["metadata"]["eval_rules"]["next_step_match"] = "schema_only"
    return updated


def verify_pairs(groups):
    masters = groups[DATA_DIR / "intent_master_v01.jsonl"]
    special = {
        r["id"]: r
        for path, rows in groups.items()
        if path.name != "intent_master_v01.jsonl"
        for r in rows
    }
    if len(masters) != 94 or len(special) != 94:
        raise ValueError(
            f"Unexpected dataset sizes: {len(masters)} master, {len(special)} special"
        )
    if len({r["id"] for rows in groups.values() for r in rows}) != 188:
        raise ValueError("Dataset IDs are not globally unique")
    if len({r["metadata"]["source_dataset_item_id"] for r in masters}) != 94:
        raise ValueError("Master links are not one-to-one")
    for master in masters:
        row = special[master["metadata"]["source_dataset_item_id"]]
        for key in ("input", "expected_output"):
            if master[key] != row[key]:
                raise ValueError(f"Master/special {key} differs: {master['id']}")
        metadata = {
            k: v for k, v in master["metadata"].items() if k != "source_dataset_item_id"
        }
        if metadata != row["metadata"]:
            raise ValueError(f"Master/special metadata differs: {master['id']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="write migrated JSONL files")
    mode.add_argument(
        "--check",
        action="store_true",
        help="require files to already match the projection",
    )
    parser.add_argument(
        "--preview", help="print the projection of a special or master item ID"
    )
    args = parser.parse_args()
    files = sorted(DATA_DIR.rglob("*.jsonl"))
    if len(files) != 5:
        raise ValueError(f"Expected five JSONL files, got {len(files)}")
    before = {
        path: [
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        ]
        for path in files
    }
    verify_pairs(before)
    after = {path: [migrate(row) for row in rows] for path, rows in before.items()}
    verify_pairs(after)
    model = tool_args_model()
    counts = Counter()
    for path, rows in after.items():
        for old_row, row in zip(before[path], rows, strict=True):
            if row["id"] != old_row["id"] or row["input"] != old_row["input"]:
                raise ValueError(f"ID or input changed: {row['id']}")
            action = row["expected_output"]["value"][0]
            raw = row["metadata"]["task_raw_value"][0]
            if (
                raw["value"] != action["arguments"]
                or raw["tool_schema_version"] != NEW_SCHEMA
            ):
                raise ValueError(f"Raw/action mismatch: {row['id']}")
            counts[action["mode"]] += 1
            if action["mode"] == "must":
                model.model_validate(action["arguments"])
                bounds = action["arguments"]["labels"]["filters"]["time"]
                for key in ("start_date", "end_date"):
                    if bounds[key]:
                        date.fromisoformat(bounds[key])
                if (
                    bounds["start_date"]
                    and bounds["end_date"]
                    and bounds["start_date"] > bounds["end_date"]
                ):
                    raise ValueError(f"Reversed date range: {row['id']}")
            elif action["arguments"] is not None:
                raise ValueError(f"Negative arguments must be null: {row['id']}")
            if (
                args.preview
                and (row["id"] == args.preview or special_id(row) == args.preview)
                and path.name != "intent_master_v01.jsonl"
            ):
                print(json.dumps(row, ensure_ascii=False, indent=2))
    if counts != {"must": 178, "must_not": 10}:
        raise ValueError(f"Unexpected action counts: {counts}")
    if args.check and before != after:
        raise ValueError("Existing files do not match the migration projection")
    if args.apply:
        for path, rows in after.items():
            path.write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                encoding="utf-8",
                newline="\n",
            )
    print(
        f"Verified {len(after)} files, 94 master/special pairs, {counts['must'] // 2} positives and {counts['must_not'] // 2} negatives; production tool schema valid."
    )
    print("Updated JSONL files." if args.apply else "No files written.")


if __name__ == "__main__":
    main()
