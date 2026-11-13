"""Seven-category tool schema, next_step routing and real graph streaming."""

import json
from copy import deepcopy
from types import SimpleNamespace

import pytest
from data_agent.middlewares import query_labels_middleware as labels_module
from data_agent.middlewares.query_labels_middleware import QueryLabelsMiddleware
from data_agent.tools.query_labels_tool import QueryIntentLabels, publish_query_labels_tool
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import Field, ValidationError


@pytest.fixture
def report_labels():
    return {
        "query_title": "COS统计",
        "query_objects": ["患者", "治疗周期"],
        "query_type": "分组统计",
        "business_metrics": ["可移植冷冻", "可移植新鲜", "移植周期数", "Gn平均天数", "AIH数"],
        "analysis_dimensions": ["治疗类型"],
        "filters": {
            "conditions": ["治疗类型 ∈ [IVF, ICSI-ET]"],
            "time": {"start_date": "2026-01-01", "end_date": "2026-01-31", "time_basis": None, "granularity": None},
            "sort_by": [],
            "limit": None,
        },
        "presentation": {"fields": ["移植周期数", "Gn平均天数", "AIH数"], "result_formats": ["数据表格"]},
    }


def request_for(labels, *, next_step="stop", **extra):
    return SimpleNamespace(tool=publish_query_labels_tool, tool_call={"id": "labels-call-1", "name": "publish_intent_labels", "args": {"labels": labels, "next_step": next_step, **extra}})


def no_handler(_):
    pytest.fail("The declaration tool must be intercepted by DataAgent middleware")


def test_tool_accepts_one_seven_category_object(report_labels):
    args = publish_query_labels_tool.args_schema.model_validate({"labels": report_labels, "next_step": "auto"})
    assert isinstance(args.labels, QueryIntentLabels)
    assert args.labels.filters.time.start_date.isoformat() == "2026-01-01"
    assert args.next_step == "auto"
    with pytest.raises(ValidationError):
        publish_query_labels_tool.args_schema.model_validate({"labels": [report_labels], "next_step": "auto"})


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"next_step": "sometimes"},
        {"next_step": None},
    ],
)
def test_tool_requires_a_valid_next_step(report_labels, arguments):
    payload = {"labels": report_labels, **arguments}
    with pytest.raises(ValidationError):
        publish_query_labels_tool.args_schema.model_validate(payload)


def test_dates_and_seven_categories_survive_in_stop_artifact_and_custom_event(monkeypatch, report_labels):
    events = []
    monkeypatch.setattr(labels_module, "get_stream_writer", lambda: events.append)
    message = QueryLabelsMiddleware().wrap_tool_call(request_for(report_labels, next_step="stop", summary="统计指定月份的COS指标"), no_handler)

    assert isinstance(message, ToolMessage)
    assert message.artifact["labels"] == report_labels
    assert message.artifact["intent"] == "COS统计"
    assert message.artifact["summary"] == "统计指定月份的COS指标"
    assert message.artifact["evidence"] == []
    assert message.artifact["next_step"] == "stop"
    assert json.loads(message.content) == {"ok": True, "next_step": "stop"}
    assert message.id == "query-labels:labels-call-1"
    assert events == [{"type": "data_query_labels", "tool_call_id": "labels-call-1", "message_id": message.id, "labels": message.artifact}]


@pytest.mark.parametrize("summary", ["", "   ", None])
def test_blank_summary_is_normalized_to_null(report_labels, summary):
    """The frontend rejects blank summaries, so the artifact must carry null."""
    message = QueryLabelsMiddleware().wrap_tool_call(request_for(report_labels, summary=summary), no_handler)
    assert message.artifact["summary"] is None


def test_overlong_summary_is_rejected_with_a_repairable_error(report_labels):
    message = QueryLabelsMiddleware().wrap_tool_call(request_for(report_labels, summary="x" * 501), no_handler)
    assert message.status == "error"
    assert "500" in json.loads(message.content)["error"]


def test_stop_ends_only_after_a_matching_successful_tool_result(report_labels):
    middleware = QueryLabelsMiddleware()
    ai_message = _tool_call_message(report_labels, "stop")
    message = middleware.wrap_tool_call(request_for(report_labels, next_step="stop"), no_handler)

    assert middleware.before_model({"messages": [ai_message, message]}, None) == {"jump_to": "end"}
    assert middleware.before_model({"messages": [ai_message]}, None) is None
    assert middleware.before_model({"messages": [ai_message, message.model_copy(update={"status": "error"})]}, None) is None
    assert middleware.before_model({"messages": [ai_message, message.model_copy(update={"tool_call_id": "other"})]}, None) is None


def test_unregistered_tool_is_forwarded_without_publishing(monkeypatch, report_labels):
    events = []
    monkeypatch.setattr(labels_module, "get_stream_writer", lambda: events.append)
    request = request_for(report_labels)
    request.tool = None
    marker = object()

    assert QueryLabelsMiddleware().wrap_tool_call(request, lambda received: marker) is marker
    assert not events


def test_auto_updates_the_message_without_ending_the_turn(monkeypatch, report_labels):
    events = []
    monkeypatch.setattr(labels_module, "get_stream_writer", lambda: events.append)
    message = QueryLabelsMiddleware().wrap_tool_call(request_for(report_labels, next_step="auto"), no_handler)

    assert isinstance(message, ToolMessage)
    assert message.artifact["next_step"] == "auto"
    assert json.loads(message.content) == {"ok": True, "next_step": "auto"}
    assert len(events) == 1


@pytest.mark.parametrize("alias", ["auto try again", "auto_try_again", " AUTO TRY AGAIN ", " AUTO "])
def test_auto_aliases_are_normalized(report_labels, alias):
    message = QueryLabelsMiddleware().wrap_tool_call(request_for(report_labels, next_step=alias), no_handler)

    assert isinstance(message, ToolMessage)
    assert message.artifact["next_step"] == "auto"
    assert json.loads(message.content) == {"ok": True, "next_step": "auto"}


@pytest.mark.parametrize(
    "patch",
    [
        {"query_title": "   "},
        {"query_type": []},
        {"query_objects": [""]},
        {"filters": {"time": {"start_date": "2026-02-30"}}},
        {"filters": {"time": {"start_date": "2026-02-01", "end_date": "2026-01-31"}}},
        {"filters": {"time": {"granularity": []}}},
        {"filters": {"limit": True}},
        {"presentation": {"result_formats": ["虚构格式"]}},
        {"not_a_category": "unknown"},
    ],
)
def test_invalid_labels_return_a_repairable_error_without_an_event(monkeypatch, report_labels, patch):
    events = []
    monkeypatch.setattr(labels_module, "get_stream_writer", lambda: events.append)
    invalid = {**deepcopy(report_labels), **patch}
    result = QueryLabelsMiddleware().wrap_tool_call(request_for(invalid), no_handler)
    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert not events


@pytest.mark.parametrize("next_step", [None, "sometimes", 1])
def test_missing_or_invalid_next_step_returns_a_repairable_error(monkeypatch, report_labels, next_step):
    events = []
    monkeypatch.setattr(labels_module, "get_stream_writer", lambda: events.append)
    arguments = {"labels": report_labels}
    if next_step is not None:
        arguments["next_step"] = next_step
    request = SimpleNamespace(tool=publish_query_labels_tool, tool_call={"id": "labels-call-1", "name": "publish_intent_labels", "args": arguments})

    result = QueryLabelsMiddleware().wrap_tool_call(request, no_handler)

    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert "next_step" in json.loads(result.content)["error"]
    assert not events


class RecordingModel(FakeMessagesListChatModel):
    """Record every model call so routing can be asserted precisely."""

    calls_seen: list[list] = Field(default_factory=list)

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls_seen.append(list(messages))
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def _tool_call_message(report_labels, next_step):
    return AIMessage(
        content="",
        tool_calls=[{"id": "labels-call-1", "name": "publish_intent_labels", "args": {"labels": report_labels, "next_step": next_step}}],
    )


@pytest.mark.asyncio
async def test_real_graph_auto_continues_and_persists_same_labels(monkeypatch, report_labels):
    model = RecordingModel(responses=[_tool_call_message(report_labels, "auto"), AIMessage(content="意图标签已整理。")])
    graph = create_agent(model, tools=[publish_query_labels_tool], middleware=[QueryLabelsMiddleware()])
    monkeypatch.setattr(publish_query_labels_tool, "func", no_handler)
    events = [event async for event in graph.astream({"messages": [("user", "展示2026年1月COS统计的意图标签并继续查询")]}, stream_mode=["custom", "values"])]

    custom = [data for mode, data in events if mode == "custom"]
    assert len(custom) == 1
    final = [data for mode, data in events if mode == "values"][-1]
    messages = [message for message in final["messages"] if isinstance(message, ToolMessage)]
    assert len(messages) == 1
    assert messages[0].artifact["labels"] == report_labels
    assert messages[0].artifact["next_step"] == "auto"
    assert custom[0]["labels"] == messages[0].artifact
    assert custom[0]["message_id"] == messages[0].id
    assert final["messages"][-1].content == "意图标签已整理。"

    assert len(model.calls_seen) == 2
    second_call_tool_messages = [message for message in model.calls_seen[1] if isinstance(message, ToolMessage)]
    assert len(second_call_tool_messages) == 1
    assert second_call_tool_messages[0].artifact["next_step"] == "auto"


@pytest.mark.asyncio
async def test_real_graph_stop_does_not_call_the_model_again(monkeypatch, report_labels):
    model = RecordingModel(responses=[_tool_call_message(report_labels, "stop"), AIMessage(content="MUST_NOT_BE_REQUESTED")])
    graph = create_agent(model, tools=[publish_query_labels_tool], middleware=[QueryLabelsMiddleware()])
    monkeypatch.setattr(publish_query_labels_tool, "func", no_handler)
    events = [event async for event in graph.astream({"messages": [("user", "仅展示2026年1月COS统计的意图标签")]}, stream_mode=["custom", "values"])]

    custom = [data for mode, data in events if mode == "custom"]
    assert len(custom) == 1
    final = [data for mode, data in events if mode == "values"][-1]
    messages = [message for message in final["messages"] if isinstance(message, ToolMessage)]
    assert len(messages) == 1
    assert messages[0].artifact["next_step"] == "stop"
    assert custom[0]["labels"] == messages[0].artifact
    assert len(model.calls_seen) == 1
    assert all("MUST_NOT_BE_REQUESTED" not in str(getattr(message, "content", "")) for message in final["messages"])
