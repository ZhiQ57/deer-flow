"""用户意图标签的展示中间件.
暂时供 DeerFlow DataAgent 使用，后续可默认设置 Lead-Agent .

结合工具的最终呈现意图标签的结果示例:
{
  "intent": "COS统计",
  "summary": "统计2026年1月IVF/ICSI-ET相关COS业务指标",
  "labels": {
    "query_title": "COS统计",
    "query_objects": ["患者", "治疗周期"],
    "query_type": "分组统计",
    "business_metrics": ["可移植冷冻", "可移植新鲜", "移植周期数"],
    "analysis_dimensions": ["月份", "手术类型"],
    "filters": {
      "conditions": ["治疗类型=IVF", "治疗类型=ICSI-ET"],
      "time": {
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "time_basis": null,
        "granularity": "月"
      },
      "sort_by": [],
      "limit": null
    },
    "presentation": {
      "fields": ["可移植冷冻", "可移植新鲜", "移植周期数"],
      "result_formats": ["数据表格"]
    }
  },
  "evidence": [],
  "approval": {
    "flow_id": "ABCDEFGH",
    "required": false,
    "reason": "当前意图和标签无需人工审批，可以继续下一步。",
    "next_tool": null
  }
}
"""

from __future__ import annotations

import json
import logging
import secrets
from collections.abc import Awaitable, Callable, Mapping
from hashlib import sha256
from typing import Any, override

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage
from langgraph.config import get_stream_writer
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command

from data_agent.service.data_query.service_config import DataAgentServiceAbilityConfig

logger = logging.getLogger(__name__)

_PUBLISH_QUERY_LABELS_TOOL_NAME = "publish_intent_labels"  # 标签发布工具名称

_QUERY_TYPES = frozenset({
    "明细查询",
    "单值统计",
    "分组统计",
    "趋势分析",
    "对比分析",
    "排名分析",
    "分布分析",
    "交叉分析",
})

_TIME_GRANULARITIES = frozenset({
    "日", "周", "月", "季度", "年",
})

_RESULT_FORMATS = frozenset({
    "文字回答",
    "数据表格",
    "柱状图",
    "折线图",
    "饼图",
})

_FLOW_ID_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class QueryLabelsMiddleware(AgentMiddleware):
    """拦截标签声明工具并把结构化标签写入 runtime 状态。"""

    def __init__(
        self,
        *,
        service_ability: object | None = None,
    ) -> None:
        """初始化查询标签 middleware

        Args:
            service_ability: 当前 DataAgent service ability 配置，用于绑定数据源和合同版本

        Return:
            None
        """
        super().__init__()
        # ADD: 保存当前 service ability，后续标签快照必须绑定同一能力版本和数据源。
        self._service_ability = service_ability

    @override
    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        """同步拦截标签工具调用

        Args:
            request: 工具调用请求
            handler: 原工具执行器

        Return:
            标签状态更新，或其他工具的原执行结果
        """
        if request.tool_call.get("name") != _PUBLISH_QUERY_LABELS_TOOL_NAME:
            return handler(request)
        return self._handle_query_labels(request)

    @override
    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command]],
    ) -> ToolMessage | Command:
        """异步拦截标签工具调用

        Args:
            request: 工具调用请求
            handler: 原异步工具执行器

        Return:
            标签状态更新，或其他工具的原执行结果
        """
        if request.tool_call.get("name") != _PUBLISH_QUERY_LABELS_TOOL_NAME:
            return await handler(request)
        return self._handle_query_labels(request)

    # 主入口
    def _handle_query_labels(self, request: ToolCallRequest) -> ToolMessage | Command:
        """处理 `publish_intent_labels` 标签工具调用结果, 结构化装配.
        注意: 模型使用`publish_intent_labels`工具的参数包含了 意图标签|意图摘要 等.
        Args:
            request: `publish_intent_labels`工具调用请求.

        Return:
            装配结构化标签的 ToolMessage
        """
        # 获取工具ID
        tool_call_id = str(request.tool_call.get("id") or "")

        try:
            # 整理为结构化字段
            payload = self._extract_query_labels(request)
        except ValueError as exc:
            return self._error(request, str(exc))

        # 获取审批决策
        approval = payload.get("approval") if isinstance(payload.get("approval"), Mapping) else {}

        # 构造 publish_intent_labels 工具结果(ToolMessgae.content)
        content = {
            "ok": True,
            "flow_id": approval.get("flow_id", f"miss-flow-id-{self._build_flow_id()}"),  # TODO: 未来可绑定当前会话的 flow_id
            "approval_required": approval.get("required", False),
            "approval_reason": approval.get("reason", {}),
            "next_tool": approval.get("next_tool", None),
        }

        message = ToolMessage(
            id=self._message_id(tool_call_id, payload),
            tool_call_id=tool_call_id or "missing-tool-call-id",
            name=_PUBLISH_QUERY_LABELS_TOOL_NAME,
            status="success",
            content=json.dumps(content, ensure_ascii=False),
            artifact=payload,
        )

        self._emit_stream_event(payload)
        update: dict[str, Any] = {"messages": [message]}
        return Command(update=update)

    # ADD: 提取标签
    def _extract_query_labels(self, request: ToolCallRequest) -> dict[str, Any]:
        """提取并规范化新版七类报表意图标签。"""

        args = request.tool_call.get("args") or {}

        if not isinstance(args, Mapping):
            raise ValueError("标签工具参数必须是对象。")

        raw_labels = self._as_mapping(args.get("labels"), "labels")

        # 1. 校验七类标签的顶层结构
        self._check_keys(
            raw_labels,
            {
                "query_title",
                "query_objects",
                "query_type",
                "business_metrics",
                "analysis_dimensions",
                "filters",
                "presentation",
            },
            "labels",
        )

        query_title = raw_labels.get("query_title")
        if not isinstance(query_title, str) or not query_title.strip():
            raise ValueError("labels.query_title 不能为空。")

        if len(query_title.strip()) > 100:
            raise ValueError("labels.query_title 不能超过 100 个字符。")

        query_objects = self._normalize_string_list(
            raw_labels.get("query_objects", []), "labels.query_objects"
        )

        query_type = raw_labels.get("query_type")
        if query_type is not None and query_type not in _QUERY_TYPES:
            raise ValueError(
                f"labels.query_type 必须是以下类型之一：{', '.join(sorted(_QUERY_TYPES))}"
            )

        business_metrics = self._normalize_string_list(
            raw_labels.get("business_metrics", []),
            "labels.business_metrics",
        )

        analysis_dimensions = self._normalize_string_list(
            raw_labels.get("analysis_dimensions", []),
            "labels.analysis_dimensions",
        )

        # 2. 筛选条件
        raw_filters = self._as_mapping(
            raw_labels.get("filters") or {},
            "labels.filters",
        )

        self._check_keys(
            raw_filters,
            {"conditions", "time", "sort_by", "limit"},
            "labels.filters",
        )

        conditions = self._normalize_string_list(
            raw_filters.get("conditions", []),
            "labels.filters.conditions",
        )

        sort_by = self._normalize_string_list(
            raw_filters.get("sort_by", []),
            "labels.filters.sort_by",
        )

        # 3. 时间条件
        raw_time = self._as_mapping(
            raw_filters.get("time") or {},
            "labels.filters.time",
        )

        self._check_keys(
            raw_time,
            {"start_date", "end_date", "time_basis", "granularity"},
            "labels.filters.time",
        )

        start_date = self._normalize_date(
            raw_time.get("start_date"),
            "labels.filters.time.start_date",
        )

        end_date = self._normalize_date(
            raw_time.get("end_date"),
            "labels.filters.time.end_date",
        )

        if start_date and end_date and start_date > end_date:
            raise ValueError("开始日期不能晚于结束日期。")

        time_basis = self._normalize_optional_string(
            raw_time.get("time_basis"),
            "labels.filters.time.time_basis",
            max_length=200,
        )

        granularity = raw_time.get("granularity")
        if granularity is not None and granularity not in _TIME_GRANULARITIES:
            raise ValueError("不支持的时间统计粒度。")

        # 4. 排序与数量限制
        limit = raw_filters.get("limit")

        if limit is not None:
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise ValueError("labels.filters.limit 必须是大于等于 1 的整数。")

        # 5. 预期呈现
        raw_presentation = self._as_mapping(
            raw_labels.get("presentation") or {},
            "labels.presentation",
        )

        self._check_keys(
            raw_presentation,
            {"fields", "result_formats"},
            "labels.presentation",
        )

        fields = self._normalize_string_list(
            raw_presentation.get("fields", []),
            "labels.presentation.fields",
        )

        result_formats = self._normalize_string_list(
            raw_presentation.get("result_formats", []),
            "labels.presentation.result_formats",
        )

        invalid_formats = set(result_formats) - _RESULT_FORMATS
        if invalid_formats:
            raise ValueError(
                f"不支持的结果展示形式：{', '.join(sorted(invalid_formats))}"
            )

        # 6. 装配统一标签对象
        normalized_labels = {
            "query_title": query_title.strip(),
            "query_objects": query_objects,
            "query_type": query_type,
            "business_metrics": business_metrics,
            "analysis_dimensions": analysis_dimensions,
            "filters": {
                "conditions": conditions,
                "time": {
                    "start_date": start_date,
                    "end_date": end_date,
                    "time_basis": time_basis,
                    "granularity": granularity,
                },
                "sort_by": sort_by,
                "limit": limit,
            },
            "presentation": {
                "fields": fields,
                "result_formats": result_formats,
            },
        }

        # 7. 审批决策
        approval_required = args.get("approval_required", False)

        if not isinstance(approval_required, bool):
            raise ValueError("approval_required 必须是布尔值。")

        approval_args = {
            **args,
            "approval_required": approval_required,
        }

        approval = self._decide_query_approval(
            self._service_ability,
            approval_args,
        )

        # 8. 组装最终 Artifact
        summary = args.get("summary")

        if summary is not None and not isinstance(summary, str):
            raise ValueError("summary 必须是字符串或 null。")

        return {
            # 保留 intent，兼容可能仍读取该字段的下游逻辑
            "intent": normalized_labels["query_title"],
            "summary": summary,
            "labels": normalized_labels,
            "evidence": [],
            "approval": approval,
        }


    @staticmethod
    def _as_mapping(value: Any, field_name: str) -> Mapping[str, Any]:
        """将字典、Pydantic 模型或 JSON 字符串转换为 Mapping。"""

        if hasattr(value, "model_dump"):
            value = value.model_dump(mode="json")

        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{field_name} 必须是合法 JSON。") from exc

        if not isinstance(value, Mapping):
            raise ValueError(f"{field_name} 必须是对象。")

        return value


    @staticmethod
    def _check_keys(
        data: Mapping[str, Any],
        allowed: set[str],
        field_name: str,
    ) -> None:
        """禁止出现未定义字段。"""

        extra_keys = set(data.keys()) - allowed

        if extra_keys:
            raise ValueError(
                f"{field_name} 存在不支持的字段：{', '.join(sorted(extra_keys))}"
            )


    @staticmethod
    def _normalize_string_list(
        value: Any,
        field_name: str,
    ) -> list[str]:
        """规范化字符串列表。"""

        if value is None:
            return []

        if not isinstance(value, list):
            raise ValueError(f"{field_name} 必须是字符串数组。")

        if len(value) > 100:
            raise ValueError(f"{field_name} 不能超过 100 项。")

        result = []

        for index, item in enumerate(value):
            if not isinstance(item, str) or not item.strip():
                raise ValueError(f"{field_name}[{index}] 必须是非空字符串。")

            item = item.strip()

            if len(item) > 200:
                raise ValueError(f"{field_name}[{index}] 不能超过 200 个字符。")

            result.append(item)

        return result


    @staticmethod
    def _normalize_optional_string(
        value: Any,
        field_name: str,
        *,
        max_length: int = 200,
    ) -> str | None:
        """规范化可选字符串。"""

        if value is None:
            return None

        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} 必须是非空字符串或 null。")

        value = value.strip()

        if len(value) > max_length:
            raise ValueError(f"{field_name} 不能超过 {max_length} 个字符。")

        return value


    @staticmethod
    def _normalize_date(value: Any, field_name: str) -> str | None:
        """将日期规范化为 YYYY-MM-DD。"""

        if value is None:
            return None

        if isinstance(value, date):
            return value.isoformat()

        if not isinstance(value, str):
            raise ValueError(f"{field_name} 必须是 YYYY-MM-DD 格式。")

        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"{field_name} 日期格式错误，必须是 YYYY-MM-DD。") from exc

        if parsed.isoformat() != value:
            raise ValueError(f"{field_name} 日期格式必须是 YYYY-MM-DD。")

        return parsed.isoformat()


    @staticmethod
    def _message_id(tool_call_id: str, payload: Mapping[str, Any] | str) -> str:
        """生成可重试覆盖的稳定 ToolMessage ID。

        Args:
            tool_call_id: 模型生成的工具调用 ID。
            payload: 标签快照或错误文本。

        Return:
            稳定消息 ID。
        """
        if tool_call_id:
            return f"query-labels:{tool_call_id}"
        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str) if isinstance(payload, Mapping) else payload
        digest = sha256(serialized.encode("utf-8")).hexdigest()[:16]
        return f"query-labels:{digest}"

    @staticmethod
    def _error(request: ToolCallRequest, message: str) -> ToolMessage:
        """构造标签参数错误消息。

        Args:
            request: 工具调用请求。
            message: 给 lead-agent 的修复提示。

        Return:
            不更新标签状态的错误 ToolMessage。
        """
        tool_call_id = str(request.tool_call.get("id") or "")
        return ToolMessage(
            id=QueryLabelsMiddleware._message_id(tool_call_id, message),
            content=json.dumps({"ok": False, "error": message}, ensure_ascii=False),
            tool_call_id=tool_call_id or "missing-tool-call-id",
            name=_PUBLISH_QUERY_LABELS_TOOL_NAME,
            status="error",
        )

    @staticmethod
    def _emit_stream_event(payload: dict[str, Any]) -> None:
        """向 custom stream 发布用户侧标签事件。

        Args:
            payload: 当前完整标签快照。

        Return:
            None。
        """
        try:
            get_stream_writer()(
                {
                    "type": "data_query_labels",
                    "labels": payload,
                }
            )
        except Exception:
            logger.debug("查询标签 custom stream 输出失败。", exc_info=True)

    # ADD: 判断意图是否需要人工审批
    def _decide_query_approval(
        self,
        config: DataAgentServiceAbilityConfig | None,
        args: Any,
    ) -> dict[str, Any]:
        """根据审批配置和模型判断，生成本轮标签发布后的审批决策。"""
        model_requested_approval = bool(args.get("approval_required"))

        flow_id = self._build_flow_id()  # 生成新的 flow_id

        if config is not None and config.confirmation_mode == "always":
            return {
                "flow_id": flow_id,
                "required": True,
                "reason": "当前审批配置要求必须进行人工审批,调用 ask_intent_approval 工具",
                "next_tool": "ask_intent_approval",
            }

        if (config is None or config.confirmation_mode == "on_ambiguity") and model_requested_approval:
            return {
                "flow_id": flow_id,
                "required": True,
                "reason": "存在未消解歧义，需要人类审批,请调用 ask_intent_approval 工具",
                "next_tool": "ask_intent_approval",
            }

        return {
            "flow_id": flow_id,
            "required": False,
            "reason": "当前意图和标签无需人工审批，可以继续下一步。",
            "next_tool": None,
        }

    def _build_flow_id(self) -> str:
        """生成一个新的 flow_id，用于标识当前意图标签发布的审批流程。
        Return:
            新的 flow_id 字符串。
        """

        value = int.from_bytes(secrets.token_bytes(5), "big")
        chars = []
        for _ in range(8):
            chars.append(_FLOW_ID_ALPHABET[value & 31])
            value >>= 5
        return "".join(reversed(chars))
