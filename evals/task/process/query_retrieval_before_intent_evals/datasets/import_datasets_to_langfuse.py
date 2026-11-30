#!/usr/bin/env python
"""意图前业务检索评测数据集导入脚本。

作用：
    读取 ``datasets/v01`` 下的版本化 JSONL 源文件，校验 Langfuse DatasetItem
    结构、OpenAI messages 轨迹、工具调用配对、Gold 终态和 fixture 一致性后，
    写入 Langfuse Dataset / DatasetItem，并逐条回读核验。脚本可重复执行，同一个
    ``id`` 会覆盖更新（upsert），不会产生重复样本。

Args:
    --dry-run: 只做本地校验并打印计划，不访问 Langfuse。
    --dataset: 只导入指定数据集，可重复传入；支持本地文件名（不含扩展名）
        或完整 Langfuse 数据集名。
    --env-file: Langfuse 凭据文件，默认 ``evals/.env``。
    --skip-fixture-check: 跳过 fixture 与轨迹的逐条比对（仅用于本地调试）。
    --verbose: 打印每条样本的导入结果。

Return:
    进程退出码：0 成功，1 本地校验失败，2 环境或 Langfuse 接口失败。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 路径与常量
# ---------------------------------------------------------------------------

# 当前脚本位于 evals/task/process/query_retrieval_before_intent_evals/datasets/。
TASK_DIR = Path(__file__).resolve().parents[1]
EVALS_DIR = Path(__file__).resolve().parents[4]
REPO_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_DATASETS_DIR = TASK_DIR / "datasets" / "v01"
DEFAULT_FIXTURES_DIR = TASK_DIR / "fixtures"
DEFAULT_ENV_FILE = EVALS_DIR / ".env"

LANGFUSE_PREFIX = "retrieval_pre_intent_evals"
DATASET_SCHEMA_VERSION = "retrieval_pre_intent_dataset_v01"
TRAJECTORY_FORMAT = "openai_chat_messages_v1"
TARGET = "retrieval_pre_intent"

# Langfuse DatasetItem 允许的顶层字段；业务字段必须嵌套在 input/expected_output/metadata。
ALLOWED_TOP_LEVEL_KEYS = {
    "id",
    "input",
    "expected_output",
    "metadata",
    "source_trace_id",
    "source_observation_id",
    "status",
}
REQUIRED_TOP_LEVEL_KEYS = {"id", "input", "expected_output", "metadata"}

ALLOWED_MODES = {"must", "may", "must_not"}
ALLOWED_DIFFICULTIES = {"easy", "medium", "hard", "expert"}
ALLOWED_FINAL_STATUSES = {
    "ready_for_intent",
    "needs_clarification",
    "insufficient_evidence",
    "refused",
    "agent_failed",
}
ALLOWED_MESSAGE_ROLES = {"user", "assistant", "tool"}

ITEM_ID_PATTERN = re.compile(r"^[a-z0-9_]+_v\d{2}_\d{4}$")
TASK_PATTERN = re.compile(r"^K\d{2}\s+\S.*$")

# 可识别个人身份信息的形态；命中即失败，避免把真实患者数据写入仓库。
PHONE_PATTERN = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
MEDICAL_ID_PATTERN = re.compile(r"(?<!\d)(?:2026\d{7,9}|\d{15,18}[\dXx])(?!\d)")
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
ALLOWED_EMAIL_DOMAINS = {"example.com", "example.org", "example.net"}
SECRET_PATTERNS = (
    re.compile(r"VFSSQL_MCP_TOKEN", re.IGNORECASE),
    re.compile(r"client_secret", re.IGNORECASE),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]+", re.IGNORECASE),
    re.compile(r"password\s*[=:]", re.IGNORECASE),
)


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


@dataclass
class DatasetFile:
    """一个本地 JSONL 数据集文件及其 Langfuse 映射。"""

    path: Path
    stem: str
    langfuse_name: str
    items: list[dict[str, Any]] = field(default_factory=list)
    sha256: str = ""

    @property
    def item_id_prefix(self) -> str:
        """DatasetItem ID 前缀，例如 ``retrieval_pre_intent_master_v01_``。"""
        return f"{self.stem.lower()}_"


@dataclass
class ValidationIssue:
    """一条校验问题。"""

    path: Path
    line: int
    message: str

    def render(self) -> str:
        """渲染为便于阅读的单行文本。"""
        location = f"{self.path.name}:{self.line}" if self.line else self.path.name
        return f"{location}: {self.message}"


# ---------------------------------------------------------------------------
# 环境变量
# ---------------------------------------------------------------------------


def load_env_file(path: Path, *, override: bool = False) -> None:
    """加载 KEY=VALUE 形式的凭据文件；不存在时静默跳过。"""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key and (override or key not in os.environ):
            os.environ[key] = value


# ---------------------------------------------------------------------------
# 通用校验工具
# ---------------------------------------------------------------------------


def is_non_empty_str(value: Any) -> bool:
    """判断值是否为非空字符串。"""
    return isinstance(value, str) and bool(value.strip())


def iter_text(value: Any) -> Iterable[str]:
    """递归产出 JSON 结构中的全部字符串。"""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from iter_text(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_text(child)


def scan_sensitive_text(value: Any, *, prefix: str) -> list[str]:
    """扫描 PII 与凭据形态；返回问题列表。"""
    problems: list[str] = []
    for text in iter_text(value):
        for match in PHONE_PATTERN.findall(text):
            problems.append(f"{prefix} 含疑似手机号：{match[:3]}****{match[-2:]}")
        for match in MEDICAL_ID_PATTERN.findall(text):
            problems.append(f"{prefix} 含疑似病历号/证件号：{match[:4]}…")
        for match in EMAIL_PATTERN.findall(text):
            domain = match.rsplit("@", 1)[-1].lower()
            if domain not in ALLOWED_EMAIL_DOMAINS:
                problems.append(f"{prefix} 含非示例邮箱：{match}")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                problems.append(f"{prefix} 含疑似凭据或认证头")
                break
    return problems


def validate_messages(
    messages: Any,
    *,
    prefix: str,
    require_final: bool,
) -> list[str]:
    """校验 OpenAI chat messages 的 role、tool_calls 与 tool_call_id 配对。"""
    problems: list[str] = []
    if not isinstance(messages, list) or not messages:
        return [f"{prefix} 必须是非空数组"]

    pending: set[str] = set()
    seen_call_ids: set[str] = set()

    for index, message in enumerate(messages):
        location = f"{prefix}[{index}]"
        if not isinstance(message, dict):
            problems.append(f"{location} 必须是对象")
            continue
        role = message.get("role")
        if role not in ALLOWED_MESSAGE_ROLES:
            problems.append(f"{location}.role 非法：{role!r}")
            continue
        if role == "user":
            if pending:
                problems.append(f"{location} 在工具调用未配对完成时出现 user 消息")
            if not is_non_empty_str(message.get("content")):
                problems.append(f"{location}.content 必须是非空字符串")
        elif role == "assistant":
            if pending:
                problems.append(f"{location} 在工具调用未配对完成时出现 assistant 消息")
            tool_calls = message.get("tool_calls", [])
            if tool_calls is None:
                tool_calls = []
            if not isinstance(tool_calls, list):
                problems.append(f"{location}.tool_calls 必须是数组")
                continue
            if tool_calls:
                if message.get("content") not in ("", None):
                    problems.append(f"{location}.content 在工具调用轮必须为空字符串或 null")
                for call_index, call in enumerate(tool_calls):
                    call_location = f"{location}.tool_calls[{call_index}]"
                    if not isinstance(call, dict):
                        problems.append(f"{call_location} 必须是对象")
                        continue
                    call_id = call.get("id")
                    if not is_non_empty_str(call_id):
                        problems.append(f"{call_location}.id 必须是非空字符串")
                    elif call_id in seen_call_ids:
                        problems.append(f"{call_location}.id 重复：{call_id!r}")
                    else:
                        seen_call_ids.add(call_id)
                        pending.add(call_id)
                    if call.get("type") != "function":
                        problems.append(f"{call_location}.type 必须为 function")
                    function = call.get("function")
                    if not isinstance(function, dict):
                        problems.append(f"{call_location}.function 必须是对象")
                    else:
                        if not is_non_empty_str(function.get("name")):
                            problems.append(f"{call_location}.function.name 必须是非空字符串")
                        arguments = function.get("arguments")
                        if not isinstance(arguments, str):
                            problems.append(f"{call_location}.function.arguments 必须是 JSON 字符串")
                        else:
                            try:
                                parsed = json.loads(arguments)
                            except json.JSONDecodeError:
                                problems.append(f"{call_location}.function.arguments 不是合法 JSON")
                            else:
                                if not isinstance(parsed, dict):
                                    problems.append(f"{call_location}.function.arguments 必须是 JSON 对象")
            else:
                if not is_non_empty_str(message.get("content")):
                    problems.append(f"{location}.content 在最终回答轮必须是非空字符串")
        else:  # tool
            if not pending:
                problems.append(f"{location} 是孤立的 tool 消息")
            call_id = message.get("tool_call_id")
            if not is_non_empty_str(call_id):
                problems.append(f"{location}.tool_call_id 必须是非空字符串")
            elif call_id not in pending:
                problems.append(f"{location}.tool_call_id 未匹配任何 tool_call：{call_id!r}")
            else:
                pending.discard(call_id)
            if not isinstance(message.get("content"), str):
                problems.append(f"{location}.content 必须是字符串")

    if pending:
        problems.append(f"{prefix} 存在未配对的 tool_call：{sorted(pending)}")
    if require_final:
        if not messages or messages[-1].get("role") != "assistant":
            problems.append(f"{prefix} 最后一条必须是 assistant 最终回答")
        elif messages[-1].get("tool_calls"):
            problems.append(f"{prefix} 最后一条 assistant 不得再调用工具")
    if messages and messages[0].get("role") == "tool":
        problems.append(f"{prefix} 不得以 tool 消息开头")
    return problems


def validate_criteria(criteria: Any, *, prefix: str) -> list[str]:
    """校验检索模块的 criteria 结构。"""
    problems: list[str] = []
    if not isinstance(criteria, dict):
        return [f"{prefix} 必须是对象"]

    required = criteria.get("required_knowledge")
    if not isinstance(required, list) or not required:
        problems.append(f"{prefix}.required_knowledge 必须是非空数组")
        required = []
    knowledge_ids: set[str] = set()
    for index, item in enumerate(required):
        location = f"{prefix}.required_knowledge[{index}]"
        if not isinstance(item, dict):
            problems.append(f"{location} 必须是对象")
            continue
        knowledge_id = item.get("knowledge_id")
        if not is_non_empty_str(knowledge_id):
            problems.append(f"{location}.knowledge_id 必须是非空字符串")
        elif knowledge_id in knowledge_ids:
            problems.append(f"{location}.knowledge_id 重复：{knowledge_id!r}")
        else:
            knowledge_ids.add(knowledge_id)
        for key in ("statement", "scope"):
            if not is_non_empty_str(item.get(key)):
                problems.append(f"{location}.{key} 必须是非空字符串")

    relevant = criteria.get("relevant_knowledge")
    if not isinstance(relevant, list):
        problems.append(f"{prefix}.relevant_knowledge 必须是数组")

    source_requirements = criteria.get("source_requirements")
    if not isinstance(source_requirements, list) or not source_requirements:
        problems.append(f"{prefix}.source_requirements 必须是非空数组")
    else:
        for index, item in enumerate(source_requirements):
            location = f"{prefix}.source_requirements[{index}]"
            if not isinstance(item, dict):
                problems.append(f"{location} 必须是对象")
                continue
            ids = item.get("knowledge_ids")
            if not isinstance(ids, list) or not ids:
                problems.append(f"{location}.knowledge_ids 必须是非空数组")
            else:
                for knowledge_id in ids:
                    if knowledge_id not in knowledge_ids:
                        problems.append(f"{location}.knowledge_ids 含未在 required_knowledge 声明的 ID：{knowledge_id!r}")
            if not is_non_empty_str(item.get("required_scope")):
                problems.append(f"{location}.required_scope 必须是非空字符串")
            authority = item.get("authority_classes")
            if not isinstance(authority, list) or not authority:
                problems.append(f"{location}.authority_classes 必须是非空数组")
            if not is_non_empty_str(item.get("version")):
                problems.append(f"{location}.version 必须是非空字符串")

    allowed = criteria.get("allowed_final_statuses")
    if not isinstance(allowed, list) or not allowed:
        problems.append(f"{prefix}.allowed_final_statuses 必须是非空数组")
    else:
        for status in allowed:
            if status not in ALLOWED_FINAL_STATUSES:
                problems.append(f"{prefix}.allowed_final_statuses 含非法终态：{status!r}")
    return problems


def validate_handoff(handoff: Any, *, prefix: str) -> list[str]:
    """校验交接给意图识别的知识摘要。"""
    if not isinstance(handoff, dict):
        return [f"{prefix} 必须是对象"]
    summary = handoff.get("intent_knowledge_summary")
    if not isinstance(summary, dict):
        return [f"{prefix}.intent_knowledge_summary 必须是对象"]
    problems: list[str] = []
    for key in (
        "business_concepts",
        "metrics_and_units",
        "applicability",
        "candidate_interpretations",
        "adopted_knowledge",
        "evidence_sources",
        "unresolved_questions",
    ):
        if not isinstance(summary.get(key), list):
            problems.append(f"{prefix}.intent_knowledge_summary.{key} 必须是数组")
    for index, source in enumerate(summary.get("evidence_sources") or []):
        location = f"{prefix}.intent_knowledge_summary.evidence_sources[{index}]"
        if not isinstance(source, dict):
            problems.append(f"{location} 必须是对象")
            continue
        for key in ("source", "locator", "quote"):
            if not is_non_empty_str(source.get(key)):
                problems.append(f"{location}.{key} 必须是非空字符串")
    status = summary.get("retrieval_status")
    if status not in ALLOWED_FINAL_STATUSES:
        problems.append(f"{prefix}.intent_knowledge_summary.retrieval_status 非法：{status!r}")
    return problems


# ---------------------------------------------------------------------------
# 数据集发现与校验
# ---------------------------------------------------------------------------


def discover_dataset_files(datasets_dir: Path) -> list[DatasetFile]:
    """发现版本目录下的 JSONL 文件并计算 Langfuse 数据集名。"""
    if not datasets_dir.is_dir():
        raise FileNotFoundError(f"数据集目录不存在：{datasets_dir}")
    discovered: list[DatasetFile] = []
    for path in sorted(datasets_dir.rglob("*.jsonl")):
        stem = path.stem
        discovered.append(
            DatasetFile(
                path=path,
                stem=stem,
                langfuse_name=f"{LANGFUSE_PREFIX}/{stem}",
            )
        )
    return discovered


def validate_item(
    item: Any,
    *,
    dataset_file: DatasetFile,
    line: int,
) -> list[ValidationIssue]:
    """校验单条 DatasetItem。"""
    issues: list[ValidationIssue] = []

    def add(message: str) -> None:
        issues.append(ValidationIssue(path=dataset_file.path, line=line, message=message))

    if not isinstance(item, dict):
        add("DatasetItem 必须是 JSON 对象")
        return issues

    extra_keys = set(item) - ALLOWED_TOP_LEVEL_KEYS
    if extra_keys:
        add(f"存在不允许的顶层字段：{sorted(extra_keys)}")
    missing_keys = REQUIRED_TOP_LEVEL_KEYS - set(item)
    if missing_keys:
        add(f"缺少必填顶层字段：{sorted(missing_keys)}")
        return issues

    item_id = item["id"]
    if not is_non_empty_str(item_id):
        add("id 必须是非空字符串")
    else:
        if not ITEM_ID_PATTERN.match(item_id):
            add(f"id 不符合 '{{dataset_slug}}_vNN_NNNN' 规范：{item_id}")
        if not item_id.startswith(dataset_file.item_id_prefix):
            add(f"id 前缀与数据集不匹配：期望 {dataset_file.item_id_prefix!r}，实际 {item_id!r}")

    input_obj = item["input"]
    expected = item["expected_output"]
    metadata = item["metadata"]
    if not isinstance(input_obj, dict):
        add("input 必须是对象")
        return issues
    if not isinstance(expected, dict):
        add("expected_output 必须是对象")
        return issues
    if not isinstance(metadata, dict):
        add("metadata 必须是对象")
        return issues

    # 1. input：只放 Agent 可见内容。
    allowed_input = {"query", "messages", "user_replies"}
    extra_input = set(input_obj) - allowed_input
    if extra_input:
        add(f"input 存在未声明字段：{sorted(extra_input)}")
    for key in ("query", "messages", "user_replies"):
        if key not in input_obj:
            add(f"input 缺少字段：{key}")
    if "query" in input_obj and not is_non_empty_str(input_obj["query"]):
        add("input.query 必须是非空字符串")
    if "user_replies" in input_obj and not isinstance(input_obj["user_replies"], list):
        add("input.user_replies 必须是数组")

    messages = input_obj.get("messages")
    if isinstance(messages, list) and messages:
        for message in validate_messages(messages, prefix="input.messages", require_final=False):
            add(message)
        if messages[-1].get("role") != "user":
            add("input.messages 最后一条必须是当前轮 user 消息")
        elif messages[-1].get("content") != input_obj.get("query"):
            add("input.messages 最后一条 user 内容必须与 input.query 一致")
    elif "messages" in input_obj:
        add("input.messages 必须是非空数组")

    for forbidden in ("expected_output", "handoff", "criteria", "eval_rules", "trajectory", "task_raw_value"):
        if forbidden in input_obj:
            add(f"input 不得包含 Gold 字段：{forbidden}")

    # 2. expected_output：只放 Gold 行为轨迹，评分规则在 metadata.eval_rules。
    extra_expected = set(expected) - {"trajectory"}
    if extra_expected:
        add(f"expected_output 只允许 trajectory，发现：{sorted(extra_expected)}")

    # 3. expected_output.trajectory：标准 messages 轨迹。
    trajectory = expected.get("trajectory")
    if not isinstance(trajectory, dict):
        add("expected_output.trajectory 必须是对象")
        return issues
    if trajectory.get("format") != TRAJECTORY_FORMAT:
        add(f"trajectory.format 必须为 {TRAJECTORY_FORMAT}")
    start_index = trajectory.get("start_index")
    if not isinstance(start_index, int) or start_index < 0:
        add("trajectory.start_index 必须是 >=0 的整数")
    elif isinstance(messages, list) and start_index != len(messages):
        add("trajectory.start_index 必须等于 len(input.messages)")
    continuation = trajectory.get("messages")
    if isinstance(continuation, list) and continuation:
        for message in validate_messages(continuation, prefix="trajectory.messages", require_final=True):
            add(message)
    elif "messages" in trajectory:
        add("trajectory.messages 必须是非空数组")
    tools = trajectory.get("tools")
    if not isinstance(tools, list) or not tools:
        add("trajectory.tools 必须是非空数组")
    else:
        names: set[str] = set()
        for index, tool in enumerate(tools):
            location = f"trajectory.tools[{index}]"
            if not isinstance(tool, dict) or tool.get("type") != "function":
                add(f"{location} 必须是 OpenAI function 工具定义")
                continue
            function = tool.get("function")
            if not isinstance(function, dict) or not is_non_empty_str(function.get("name")):
                add(f"{location}.function.name 必须是非空字符串")
                continue
            if function["name"] in names:
                add(f"{location}.function.name 重复：{function['name']!r}")
            names.add(function["name"])
            if not isinstance(function.get("parameters"), dict):
                add(f"{location}.function.parameters 必须是对象")
    final_status = trajectory.get("final_status")
    if final_status not in ALLOWED_FINAL_STATUSES:
        add(f"trajectory.final_status 非法：{final_status!r}")
    for message in validate_handoff(trajectory.get("handoff"), prefix="trajectory.handoff"):
        add(message)

    # 4. metadata.eval_rules 与轨迹的一致性。
    eval_rules = metadata.get("eval_rules")
    if isinstance(eval_rules, dict) and isinstance(final_status, str):
        allowed = eval_rules.get("allowed_final_statuses")
        if isinstance(allowed, list) and final_status not in allowed:
            add("trajectory.final_status 必须出现在 metadata.eval_rules.allowed_final_statuses 中")
    handoff = trajectory.get("handoff")
    if isinstance(handoff, dict):
        summary = handoff.get("intent_knowledge_summary")
        if isinstance(summary, dict) and summary.get("retrieval_status") != final_status:
            add("handoff.intent_knowledge_summary.retrieval_status 必须等于 final_status")

    # 5. metadata：六个必填字段，外加冻结起点版本这一审计字段。
    allowed_metadata = {
        "task",
        "test_types",
        "difficulty",
        "source_case_id",
        "intent_revision",
        "eval_rules",
        "eval_dimensions",
    }
    extra_metadata = set(metadata) - allowed_metadata
    if extra_metadata:
        add(f"metadata 存在未声明字段：{sorted(extra_metadata)}")
    missing_metadata = allowed_metadata - set(metadata)
    if missing_metadata:
        add(f"metadata 缺少字段：{sorted(missing_metadata)}")
    if not is_non_empty_str(metadata.get("intent_revision")):
        add("metadata.intent_revision 必须是非空字符串")
    if not is_non_empty_str(metadata.get("source_case_id")):
        add("metadata.source_case_id 必须是非空字符串")
    test_types = metadata.get("test_types")
    if not isinstance(test_types, list) or TARGET not in test_types:
        add(f"metadata.test_types 必须包含 {TARGET!r}")
    task = metadata.get("task")
    if not is_non_empty_str(task) or not TASK_PATTERN.match(task):
        add(f"metadata.task 不符合 'K01 业务概念理解' 形式：{task!r}")
    difficulty = metadata.get("difficulty")
    if difficulty not in ALLOWED_DIFFICULTIES:
        add(f"metadata.difficulty 非法：{difficulty!r}")
    dimensions = metadata.get("eval_dimensions")
    if not isinstance(dimensions, list) or not dimensions:
        add("metadata.eval_dimensions 必须是非空数组")
    if not isinstance(eval_rules, dict):
        add("metadata.eval_rules 必须是对象")
    else:
        allowed_rule_keys = {
            "mode",
            "required_knowledge",
            "relevant_knowledge",
            "source_requirements",
            "allowed_final_statuses",
            "max_tool_calls",
        }
        extra_rule_keys = set(eval_rules) - allowed_rule_keys
        if extra_rule_keys:
            add(f"metadata.eval_rules 存在未声明字段：{sorted(extra_rule_keys)}")
        mode = eval_rules.get("mode")
        if mode not in ALLOWED_MODES:
            add(f"metadata.eval_rules.mode 非法：{mode!r}")
        for message in validate_criteria(eval_rules, prefix="metadata.eval_rules"):
            add(message)
        max_tool_calls = eval_rules.get("max_tool_calls")
        if not isinstance(max_tool_calls, int) or max_tool_calls < 0:
            add("metadata.eval_rules.max_tool_calls 必须是 >=0 的整数")

    # 6. 敏感信息扫描：只扫描 input 与 metadata 的文本；expected_output 的 Gold
    # 说明可能引用业务字段，但同样不得含患者标识。
    for message in scan_sensitive_text(input_obj, prefix="input"):
        add(message)
    for message in scan_sensitive_text(expected, prefix="expected_output"):
        add(message)
    for message in scan_sensitive_text(metadata, prefix="metadata"):
        add(message)

    return issues


def load_dataset_file(dataset_file: DatasetFile) -> list[ValidationIssue]:
    """读取并校验一个 JSONL 文件。"""
    issues: list[ValidationIssue] = []
    raw_bytes = dataset_file.path.read_bytes()
    dataset_file.sha256 = hashlib.sha256(raw_bytes).hexdigest()

    items: list[dict[str, Any]] = []
    text = raw_bytes.decode("utf-8")
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            issues.append(
                ValidationIssue(
                    path=dataset_file.path,
                    line=line_number,
                    message=f"JSON 解析失败：{exc}",
                )
            )
            continue
        issues.extend(validate_item(item, dataset_file=dataset_file, line=line_number))
        items.append(item)

    if not items and not issues:
        issues.append(
            ValidationIssue(
                path=dataset_file.path,
                line=0,
                message="文件为空，至少需要一条 DatasetItem",
            )
        )
    dataset_file.items = items
    return issues


def validate_global_item_ids(
    dataset_files: Iterable[DatasetFile],
) -> list[ValidationIssue]:
    """校验 DatasetItem ID 在项目内全局唯一。"""
    issues: list[ValidationIssue] = []
    seen: dict[str, DatasetFile] = {}
    for dataset_file in dataset_files:
        for item in dataset_file.items:
            item_id = item.get("id")
            if not isinstance(item_id, str):
                continue
            previous = seen.get(item_id)
            if previous is not None:
                issues.append(
                    ValidationIssue(
                        path=dataset_file.path,
                        line=0,
                        message=(f"DatasetItem id 重复：{item_id!r}，已存在于 {previous.path.name}"),
                    )
                )
            else:
                seen[item_id] = dataset_file
    return issues


# ---------------------------------------------------------------------------
# Fixture 一致性
# ---------------------------------------------------------------------------


def load_fixture_records(fixtures_dir: Path) -> dict[tuple[str, str], dict[str, Any]]:
    """读取工具快照，按 (sample_id, tool_call_id) 建索引。"""
    path = fixtures_dir / "vfssql_tool_snapshot_v01.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"工具快照不存在：{path}")
    records: dict[tuple[str, str], dict[str, Any]] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        record = json.loads(line)
        key = (record["sample_id"], record["tool_call_id"])
        if key in records:
            raise ValueError(f"工具快照第 {line_number} 行重复：{key}")
        records[key] = record
    return records


def validate_fixtures(
    dataset_files: Iterable[DatasetFile],
    fixtures_dir: Path,
) -> list[ValidationIssue]:
    """校验轨迹中的每条工具结果都能在快照中找到且内容一致。"""
    issues: list[ValidationIssue] = []
    try:
        records = load_fixture_records(fixtures_dir)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        return [
            ValidationIssue(
                path=fixtures_dir,
                line=0,
                message=f"工具快照不可用：{exc}",
            )
        ]

    used: set[tuple[str, str]] = set()
    for dataset_file in dataset_files:
        for item in dataset_file.items:
            sample_id = item["id"]
            continuation = item["expected_output"]["trajectory"]["messages"]
            # 多轮样本的历史工具调用在 input.messages 中，当前轮在 trajectory.messages 中；
            # 两者都要与快照核对。
            all_messages = list(item["input"].get("messages") or []) + list(continuation)
            call_map: dict[str, dict[str, Any]] = {}
            for message in all_messages:
                if message.get("role") == "assistant":
                    for call in message.get("tool_calls") or []:
                        call_map[call["id"]] = call
            for message in all_messages:
                if message.get("role") != "tool":
                    continue
                call_id = message["tool_call_id"]
                key = (sample_id, call_id)
                if key not in records:
                    issues.append(
                        ValidationIssue(
                            path=dataset_file.path,
                            line=0,
                            message=f"{sample_id} 的 {call_id} 在工具快照中缺失",
                        )
                    )
                    continue
                record = records[key]
                if record.get("response") != message.get("content"):
                    issues.append(
                        ValidationIssue(
                            path=dataset_file.path,
                            line=0,
                            message=f"{sample_id} 的 {call_id} 响应与工具快照不一致",
                        )
                    )
                call = call_map.get(call_id)
                if call is None:
                    issues.append(
                        ValidationIssue(
                            path=dataset_file.path,
                            line=0,
                            message=f"{sample_id} 的 {call_id} 缺少对应的 tool_call",
                        )
                    )
                else:
                    if record.get("tool") != call["function"]["name"]:
                        issues.append(
                            ValidationIssue(
                                path=dataset_file.path,
                                line=0,
                                message=f"{sample_id} 的 {call_id} 工具名与快照不一致",
                            )
                        )
                    if record.get("arguments") != json.loads(call["function"]["arguments"]):
                        issues.append(
                            ValidationIssue(
                                path=dataset_file.path,
                                line=0,
                                message=f"{sample_id} 的 {call_id} 参数与快照不一致",
                            )
                        )
                used.add(key)

    unused = sorted(set(records) - used)
    if unused:
        issues.append(
            ValidationIssue(
                path=fixtures_dir,
                line=0,
                message=f"工具快照有 {len(unused)} 条未被数据集引用，例如 {unused[:3]}",
            )
        )
    return issues


# ---------------------------------------------------------------------------
# Langfuse 导入
# ---------------------------------------------------------------------------


def ensure_dataset(client: Any, dataset_file: DatasetFile) -> None:
    """确保 Langfuse 数据集存在；已存在时复用。"""
    metadata = {
        "source_file": dataset_file.path.name,
        "source_sha256": dataset_file.sha256,
        "item_count": len(dataset_file.items),
        "schema_version": DATASET_SCHEMA_VERSION,
        "test_types": [TARGET],
        "trajectory_format": TRAJECTORY_FORMAT,
    }
    description = f"意图前业务检索评测数据集 {dataset_file.stem}；由 evals/task/process/query_retrieval_before_intent_evals/datasets/import_datasets_to_langfuse.py 导入。"
    try:
        client.create_dataset(
            name=dataset_file.langfuse_name,
            description=description,
            metadata=metadata,
        )
    except Exception as exc:
        # 数据集名冲突时复用；认证或网络错误不得被误判为已存在。
        if getattr(exc, "status_code", None) != 409:
            raise
        client.get_dataset(dataset_file.langfuse_name)


def import_dataset(
    client: Any,
    dataset_file: DatasetFile,
    *,
    verbose: bool,
) -> int:
    """把一个本地数据集文件写入 Langfuse。"""
    ensure_dataset(client, dataset_file)
    imported = 0
    for item in dataset_file.items:
        client.create_dataset_item(
            dataset_name=dataset_file.langfuse_name,
            id=item["id"],
            input=item["input"],
            expected_output=item["expected_output"],
            metadata=item["metadata"],
            source_trace_id=item.get("source_trace_id"),
            source_observation_id=item.get("source_observation_id"),
            status=item.get("status"),
        )
        imported += 1
        if verbose:
            print(f"  upsert {item['id']}")
    return imported


def verify_dataset(client: Any, dataset_file: DatasetFile) -> int:
    """回读并逐条核验 Langfuse 样本的 ID 与内容。"""
    dataset = client.get_dataset(dataset_file.langfuse_name)
    remote_items = {item.id: item for item in dataset.items}
    local_ids = {item["id"] for item in dataset_file.items}
    if set(remote_items) != local_ids or len(dataset.items) != len(dataset_file.items):
        raise ValueError(f"{dataset_file.langfuse_name} 的远端样本 ID 或数量与本地不一致")
    for local in dataset_file.items:
        remote = remote_items[local["id"]]
        for key in ("input", "expected_output", "metadata"):
            if getattr(remote, key) != local[key]:
                raise ValueError(f"{local['id']} 的远端 {key} 内容与本地不一致")
        for key in ("source_trace_id", "source_observation_id", "status"):
            if key in local and getattr(remote, key) != local[key]:
                raise ValueError(f"{local['id']} 的远端 {key} 内容与本地不一致")
    return len(dataset.items)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """构造命令行参数解析器。"""
    parser = argparse.ArgumentParser(
        description=("把 query_retrieval_before_intent_evals/datasets/v01 下的 JSONL 数据集导入 Langfuse。"),
    )
    parser.add_argument(
        "--datasets-dir",
        type=Path,
        default=DEFAULT_DATASETS_DIR,
        help=f"数据集版本目录，默认 {DEFAULT_DATASETS_DIR}",
    )
    parser.add_argument(
        "--fixtures-dir",
        type=Path,
        default=DEFAULT_FIXTURES_DIR,
        help=f"工具快照目录，默认 {DEFAULT_FIXTURES_DIR}",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=DEFAULT_ENV_FILE,
        help=f"Langfuse 凭据文件，默认 {DEFAULT_ENV_FILE}",
    )
    parser.add_argument(
        "--dataset",
        action="append",
        default=[],
        help="只导入指定数据集；可传本地文件名或完整 Langfuse 名，可重复。",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只做本地校验并打印计划，不访问 Langfuse。",
    )
    parser.add_argument(
        "--skip-fixture-check",
        action="store_true",
        help="跳过工具快照与轨迹的逐条比对。",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="逐条打印导入结果。",
    )
    return parser


def select_dataset_files(
    dataset_files: list[DatasetFile],
    *,
    selected: list[str],
) -> list[DatasetFile]:
    """按命令行过滤待导入数据集。"""
    if not selected:
        return dataset_files
    wanted = set(selected)
    result = [item for item in dataset_files if item.stem in wanted or item.langfuse_name in wanted or item.path.name in wanted]
    found = {item.stem for item in result} | {item.langfuse_name for item in result} | {item.path.name for item in result}
    missing = [value for value in selected if value not in found]
    if missing:
        raise ValueError(f"--dataset 未匹配到数据集：{missing}")
    return result


def main(argv: list[str] | None = None) -> int:
    """脚本入口。"""
    args = build_parser().parse_args(argv)

    try:
        dataset_files = discover_dataset_files(args.datasets_dir)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    try:
        dataset_files = select_dataset_files(dataset_files, selected=args.dataset)
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    issues: list[ValidationIssue] = []
    for dataset_file in dataset_files:
        issues.extend(load_dataset_file(dataset_file))
    issues.extend(validate_global_item_ids(dataset_files))
    if not args.skip_fixture_check:
        issues.extend(validate_fixtures(dataset_files, args.fixtures_dir))

    if issues:
        print(f"[ERROR] 数据集校验失败，共 {len(issues)} 个问题：", file=sys.stderr)
        for issue in issues:
            print(f"  - {issue.render()}", file=sys.stderr)
        return 1

    print("[OK] 本地校验通过：")
    for dataset_file in dataset_files:
        print(f"  - {dataset_file.path.relative_to(REPO_ROOT)} -> {dataset_file.langfuse_name} ({len(dataset_file.items)} 条, sha256={dataset_file.sha256[:12]}…)")

    if args.dry_run:
        print("[DRY-RUN] 未写入 Langfuse。")
        return 0

    # 显式指定的凭据文件必须覆盖外部同名变量；否则外部 LANGFUSE_* 会把
    # 数据写到另一个项目，和运行器 load_eval_config(override=True) 不一致。
    load_env_file(args.env_file, override=True)
    public_key = os.environ.get("LANGFUSE_PUBLIC_KEY")
    secret_key = os.environ.get("LANGFUSE_SECRET_KEY")
    base_url = os.environ.get("LANGFUSE_BASE_URL")
    missing = [
        name
        for name, value in (
            ("LANGFUSE_PUBLIC_KEY", public_key),
            ("LANGFUSE_SECRET_KEY", secret_key),
            ("LANGFUSE_BASE_URL", base_url),
        )
        if not value
    ]
    if missing:
        print(
            f"[ERROR] 缺少 Langfuse 环境变量：{missing}；请在 {args.env_file} 中配置。",
            file=sys.stderr,
        )
        return 2

    try:
        from langfuse import Langfuse
    except ImportError:
        print(
            "[ERROR] 未安装 langfuse SDK；请先执行 uv sync --project evals，再用 uv run --project evals python 运行。",
            file=sys.stderr,
        )
        return 2

    client = Langfuse(
        public_key=public_key,
        secret_key=secret_key,
        host=base_url,
        tracing_enabled=False,
    )

    total = 0
    failed = False
    try:
        for dataset_file in dataset_files:
            print(f"[IMPORT] {dataset_file.langfuse_name}")
            total += import_dataset(client, dataset_file, verbose=args.verbose)
        client.flush()

        print("[VERIFY] 重新读取 Langfuse 数据集：")
        for dataset_file in dataset_files:
            actual = verify_dataset(client, dataset_file)
            expected = len(dataset_file.items)
            status = "OK" if actual == expected else "MISMATCH"
            if actual != expected:
                failed = True
            print(f"  - {dataset_file.langfuse_name}: 期望 {expected}，实际 {actual} [{status}]")
    except Exception as exc:  # noqa: BLE001 - CLI 需要把 SDK 异常转成退出码
        print(f"[ERROR] Langfuse 导入失败：{exc}", file=sys.stderr)
        return 2

    print(f"[DONE] 共导入 {total} 条 DatasetItem。")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
