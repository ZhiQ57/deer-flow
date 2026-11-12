"""Migration tests for the standalone DataAgent extension package."""

from __future__ import annotations

import ast
import json
import sys
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import tool

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "packages" / "extensions"
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))


def _config(**overrides):
    """Build a valid DataAgent ability configuration for middleware tests."""
    payload = {
        "type": "data_query",
        "version": 1,
        "enable_sql_rag": True,
        "data_source_id": "sales-pg",
        "source_binding_mode": "logical_data_source",
        "confirmation_mode": "on_ambiguity",
        "min_auto_confidence": 0.85,
        "sql_subagent_name": "sql-subagent",
        "sql_execution": {
            "enabled": True,
            "database_type": "postgresql",
            "dsn_env": "DATA_AGENT_SQL_DSN",
            "readonly": True,
            "allowed_schemas": ["public"],
        },
    }
    payload.update(overrides)
    from data_agent.service.data_query.service_config import DataAgentServiceAbilityConfig

    return DataAgentServiceAbilityConfig.model_validate(payload)


def _tool_call(name: str, args: dict, *, call_id: str = "call-1"):
    """Return the duck-typed request the middleware layer receives."""
    return SimpleNamespace(
        tool_call={"id": call_id, "name": name, "args": args},
        state={},
        runtime=SimpleNamespace(context={}),
    )


def test_migrated_modules_import_without_legacy_or_host_app_dependencies() -> None:
    """Every module imports, and none reaches back into the legacy harness path."""
    modules = []
    package = PACKAGE_ROOT / "data_agent"
    for path in sorted(package.rglob("*.py")):
        module = ".".join(path.relative_to(PACKAGE_ROOT).with_suffix("").parts).removesuffix(".__init__")
        modules.append(module)
        import_module(module)

    forbidden = ("app.", "deerflow.agents.service_agent", "table_rag")
    for path in sorted(package.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden), f"{path} imports {node.module}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden), f"{path} imports {alias.name}"
    assert len(modules) >= 30


def test_install_registers_a_service_and_no_global_tool_or_middleware_hooks() -> None:
    """Installing the package publishes builders without changing default runs."""
    from data_agent.extension import DataAgentComponents, DataAgentServiceAbilityContribution, install

    class Registry:
        def __init__(self) -> None:
            self.services = []
            self.service_abilities = []

        def service(self, service) -> None:
            self.services.append(service)

        def service_ability(self, contribution) -> bool:
            self.service_abilities.append(contribution)
            return True

        def middlewares(self, contributor) -> None:
            raise AssertionError("DataAgent must not contribute global middleware")

        def plugin(self, contribution) -> bool:
            raise AssertionError("DataAgent must not contribute a plugin")

    registry = Registry()
    install(registry, {})

    assert len(registry.services) == 1
    assert isinstance(registry.services[0], DataAgentComponents)
    ability = registry.services[0].build_ability(_config().model_dump(mode="python"))
    assert ability.name == "data_query"
    assert len(registry.service_abilities) == 1
    assert isinstance(registry.service_abilities[0], DataAgentServiceAbilityContribution)
    assert registry.service_abilities[0].name == "data-agent"
    assert type(registry.service_abilities[0].build(_config().model_dump(mode="python"))).__module__.startswith("data_agent.")


def test_install_fails_loudly_when_host_lacks_service_ability_support() -> None:
    """An old host must not silently drop the DataAgent runtime."""
    from data_agent.extension import install

    class Registry:
        def service(self, service) -> None:
            pass

    with pytest.raises(ValueError, match="service_ability"):
        install(Registry(), {})


def test_host_resolves_installed_extension_ability_before_legacy_registry(monkeypatch) -> None:
    """The host selects the extension contribution and its state merger."""
    from data_agent.extension import install
    from data_agent.service.data_query import service_state as extension_state

    from deerflow.agents.service_agent import registry as host_registry
    from deerflow.config.agents_config import AgentConfig
    from deerflow.extensions import bind_agent_build_extensions
    from deerflow.extensions.registry import ExtensionRegistry

    registry = ExtensionRegistry()
    with registry.attributed_to("data-agent-test"):
        install(registry, {})
    loaded = registry.build()

    def _legacy_must_not_run(*args, **kwargs):
        raise AssertionError("legacy harness DataAgent implementation must not be selected")

    monkeypatch.setattr(host_registry.DataAgentServiceAbility, "build_middlewares", _legacy_must_not_run)
    merged = object()
    monkeypatch.setattr(extension_state, "merge_data_query_state", lambda current, incoming: merged)

    agent_config = AgentConfig(name="data-agent", service_ability=_config().model_dump(mode="python"))
    with bind_agent_build_extensions(loaded):
        ability = host_registry.resolve_nested_service_ability_safely(agent_config)
        assert type(ability).__module__ == "data_agent.service.data_query.service_ability"
        assert ability.build_middlewares()
        assert host_registry.merge_service_states(None, [{"service_name": "data_query", "version": 1}]) == [merged]

    assert loaded.service_abilities[0][1].name == "data-agent"


def test_qwen_provider_marks_only_the_last_system_text_block() -> None:
    """The migrated provider preserves explicit prompt-caching behavior."""
    from data_agent.models.qwen_provider import QwenChatModel

    model = QwenChatModel(
        model="qwen3.6-plus",
        api_key="test-key",
        api_base="https://dashscope.aliyuncs.com/compatible-mode/v1",
        enable_prompt_caching=True,
    )
    payload = {"messages": [{"role": "system", "content": "稳定系统提示词"}, {"role": "user", "content": "问题"}]}

    model._apply_prompt_caching(payload)

    assert payload["messages"][0]["content"] == [{"type": "text", "text": "稳定系统提示词", "cache_control": {"type": "ephemeral"}}]
    assert "cache_control" not in payload["messages"][1]


def test_query_labels_middleware_returns_approval_decision_and_artifact() -> None:
    """The labels middleware intercepts the tool call and emits a flow-bound result."""
    from data_agent.middlewares.query_labels_middleware import QueryLabelsMiddleware

    middleware = QueryLabelsMiddleware(service_ability=_config(confirmation_mode="on_ambiguity"))
    request = _tool_call(
        "publish_query_labels",
        {
            "intent": "ranking",
            "labels": [{"label": "意图", "value": "ranking", "source": "derived"}],
            "approval_required": False,
        },
    )

    result = middleware.wrap_tool_call(request, lambda _: pytest.fail("handler must not run"))

    message = result.update["messages"][0]
    assert message.name == "publish_query_labels"
    assert message.artifact["labels"][0]["label"] == "意图"
    content = json.loads(message.content)
    assert content["ok"] is True
    assert content["approval_required"] is False
    assert content["flow_id"].startswith("miss-flow-id-") is False


def test_query_labels_middleware_requires_approval_when_configured() -> None:
    """confirmation_mode=always forces the approval tool even without ambiguity."""
    from data_agent.middlewares.query_labels_middleware import QueryLabelsMiddleware

    middleware = QueryLabelsMiddleware(service_ability=_config(confirmation_mode="always"))
    request = _tool_call(
        "publish_query_labels",
        {"intent": "detail", "labels": [{"label": "意图", "value": "detail", "source": "user"}]},
    )

    result = middleware.wrap_tool_call(request, lambda _: pytest.fail("handler must not run"))
    content = json.loads(result.update["messages"][0].content)

    assert content["approval_required"] is True
    assert content["next_tool"] == "ask_intent_approval"


def test_intent_approval_middleware_pauses_with_a_human_input_request() -> None:
    """A valid approval tool call becomes a structured request routed to END."""
    from data_agent.middlewares.query_intent_approval_middleware import QueryIntentApprovalMiddleware

    middleware = QueryIntentApprovalMiddleware(_config())
    request = _tool_call(
        "ask_intent_approval",
        {
            "flow_id": "FLOW1234",
            "context": "请确认指标口径",
            "asklist": [{"question": "使用哪个口径?", "options": ["成交总额", "订单金额"]}],
        },
    )

    result = middleware.wrap_tool_call(request, lambda _: pytest.fail("handler must not run"))

    message = result.update["messages"][0]
    assert result.goto == "__end__"
    assert message.artifact["kind"] == "data_query_intent_approval"
    assert message.artifact["human_input"]["flow_id"] == "FLOW1234"
    assert message.artifact["approval"]["status"] == "awaiting_confirmation"
    assert message.artifact["human_input"]["questions"][0]["options"][1]["value"] == "订单金额"


def test_intent_approval_middleware_rejects_missing_flow_id() -> None:
    """The approval tool contract is enforced before a pause is created."""
    from data_agent.middlewares.query_intent_approval_middleware import QueryIntentApprovalMiddleware

    result = QueryIntentApprovalMiddleware(_config()).wrap_tool_call(
        _tool_call("ask_intent_approval", {"asklist": [{"question": "确认?"}]}),
        lambda _: pytest.fail("handler must not run"),
    )

    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert "flow_id" in json.loads(result.content)["error"]


def test_sql_stage_middleware_blocks_unapproved_delegation() -> None:
    """A task call for the SQL subagent without an approved snapshot is rejected."""
    from data_agent.middlewares.sql_stage_middleware import SqlStageMiddleware

    middleware = SqlStageMiddleware(_config(), validator=SimpleNamespace(validate=lambda request: {}))
    request = _tool_call("task", {"subagent_type": "sql-subagent", "prompt": "find sql"})

    result = middleware.wrap_tool_call(request, lambda _: pytest.fail("handler must not run"))

    message = result.update["messages"][0]
    assert message.status == "error"
    assert json.loads(message.content)["error_code"] == "SQL_STAGE_NOT_APPROVED"


def test_sql_stage_middleware_revalidates_and_projects_approved_result() -> None:
    """An approved envelope reaches the child and the result advances the stage."""
    from data_agent.middlewares.sql_stage_middleware import SqlStageMiddleware

    class Validator:
        def validate(self, request):
            assert request.snapshot_id == "snap-1"
            return {"valid": True, "sql_sha256": "sha256:sql", "validation_digest": "sha256:validation"}

    contract = {
        "version": 1,
        "kind": "data_query_sql_result",
        "snapshot_id": "snap-1",
        "data_source_id": "sales-pg",
        "validation": {
            "valid": True,
            "snapshot_id": "snap-1",
            "validation_digest": "sha256:validation",
            "executable_sql": "SELECT region FROM public.orders LIMIT 10",
            "sql_sha256": "sha256:sql",
        },
        "execution": {
            "version": 1,
            "ok": True,
            "snapshot_id": "snap-1",
            "validation_digest": "sha256:validation",
            "rows": [{"region": "华东"}],
        },
    }
    active = {
        "service_name": "data_query",
        "version": 1,
        "turn_id": "turn-1",
        "stage": "approved",
        "snapshot_id": "snap-1",
        "payload": {
            "approval": {"status": "approved", "action": "execute"},
            "retrieval": {"retrieval_digest": "rd", "evidences": [], "tables": [], "columns": [], "values": [], "join_graphs": []},
            "labels": {"intent": "ranking", "labels": []},
        },
    }

    @dataclass
    class Request:
        tool_call: dict
        state: dict
        runtime: object

    request = Request(
        tool_call={"id": "call-1", "name": "task", "args": {"subagent_type": "sql-subagent", "prompt": "find sql"}},
        state={"service_states": [active]},
        runtime=SimpleNamespace(
            context={
                "data_query_service_ability": {},
                "data_query_sql_subagent_allowed": True,
                "thread_id": "thread-1",
                "run_id": "run-1",
            }
        ),
    )

    def handler(modified):
        envelope = json.loads(modified.tool_call["args"]["prompt"])
        assert envelope["kind"] == "data_query_sql_request"
        assert envelope["snapshot_id"] == "snap-1"
        assert envelope["thread_id"] == "thread-1"
        return ToolMessage(
            content="Result: done",
            tool_call_id="call-1",
            name="task",
            artifact=contract,
        )

    result = SqlStageMiddleware(_config(), validator=Validator()).wrap_tool_call(request, handler)

    assert result.update["service_states"][0]["stage"] == "succeeded"
    assert result.update["messages"][0].artifact["kind"] == "data_query_sql_result"


def test_sql_stage_keeps_only_the_first_sql_delegation() -> None:
    """Parallel SQL delegations are limited without dropping unrelated calls."""
    from data_agent.middlewares.sql_stage_middleware import SqlStageMiddleware

    calls = [
        {"id": "sql-1", "name": "task", "args": {"subagent_type": "sql-subagent"}},
        {"id": "web-1", "name": "task", "args": {"subagent_type": "general-purpose"}},
        {"id": "sql-2", "name": "task", "args": {"subagent_type": "sql-subagent"}},
    ]
    message = AIMessage(content="", tool_calls=calls)
    middleware = SqlStageMiddleware(_config(), validator=SimpleNamespace(validate=lambda request: {}))

    update = middleware.after_model({"messages": [message]}, SimpleNamespace())

    retained = update["messages"][0].tool_calls
    assert [call["id"] for call in retained] == ["sql-1", "web-1"]


def test_integration_human_input_and_journal_keep_approval_replies() -> None:
    """The migrated readers accept the extra flow id and persist the hidden reply."""
    from data_agent.integration.human_input import read_human_input_response
    from data_agent.integration.journal import should_persist_human_input_message

    kwargs = {
        "human_input_response": {
            "version": 1,
            "kind": "human_input_response",
            "source": "ask_intent_approval",
            "request_id": "req-1",
            "flow_id": "FLOW1234",
            "response_kind": "text",
            "value": "确认",
        },
        "hide_from_ui": True,
    }

    response = read_human_input_response(kwargs)
    assert response["flow_id"] == "FLOW1234"
    assert should_persist_human_input_message(HumanMessage(content="确认", additional_kwargs=kwargs)) is True
    assert should_persist_human_input_message(HumanMessage(content="普通消息")) is True
    assert should_persist_human_input_message(HumanMessage(name="summary", content="摘要")) is False


def test_integration_reads_legacy_sql_error_only_without_native_metadata() -> None:
    """Native subagent metadata stays authoritative over the legacy envelope."""
    from data_agent.integration.delegation_ledger import read_delegation_result_metadata

    legacy = ToolMessage(
        content=json.dumps({"version": 1, "ok": False, "error_code": "SQL_TIMEOUT"}),
        tool_call_id="call-1",
        name="task",
    )
    assert read_delegation_result_metadata(legacy) == {"status": "failed", "error": "SQL_TIMEOUT"}

    native = ToolMessage(
        content=json.dumps({"version": 1, "ok": False, "error_code": "SQL_TIMEOUT"}),
        tool_call_id="call-1",
        name="task",
        additional_kwargs={"subagent_status": "completed"},
    )
    assert read_delegation_result_metadata(native)["status"] == "completed"


def test_integration_aggregates_cache_reads_without_inflating_totals() -> None:
    """Cache reads are added to the per-model view only."""
    from data_agent.integration.token_usage import aggregate_token_usage_rows

    result = aggregate_token_usage_rows(
        [
            {
                "total_tokens": 10,
                "total_input_tokens": 6,
                "total_output_tokens": 4,
                "lead_agent_tokens": 10,
                "subagent_tokens": 0,
                "middleware_tokens": 0,
                "token_usage_by_model": {"qwen": {"total_tokens": 10, "cache_read_tokens": 7}},
            }
        ]
    )

    assert result["total_tokens"] == 10
    assert result["total_cache_read_tokens"] == 7
    assert result["by_model"]["qwen"]["tokens"] == 10


def test_integration_assembly_forces_enablement_for_a_nonempty_allowlist() -> None:
    """An explicit allowlist enables delegation even when the request says false."""
    from data_agent.integration.assembly import apply_client_service_context, client_service_cache_key
    from data_agent.integration.subagents import effective_subagent_enabled
    from data_agent.service.registry import resolve_nested_service_ability_safely

    from deerflow.config.agents_config import AgentConfig

    agent_config = AgentConfig(name="data-agent", service_ability=_config().model_dump(mode="python"))
    ability = resolve_nested_service_ability_safely(agent_config)
    assert ability is not None

    config = {}
    runtime_options = {"subagent_enabled": False}
    enabled = apply_client_service_context(
        config,
        runtime_options,
        service_ability=ability,
        allowed_subagents=["sql-subagent"],
    )
    assert enabled is True
    assert runtime_options["subagent_enabled"] is True
    assert config["metadata"]["allowed_subagents"] == ["sql-subagent"]
    assert config["context"]["data_query_service_ability"]["type"] == "data_query"
    assert config["context"]["data_query_sql_subagent_allowed"] is True
    assert effective_subagent_enabled(False, []) is False

    private_config, allowlist = client_service_cache_key(ability, ["sql-subagent"])
    assert "DATA_AGENT_SQL_DSN" in private_config
    assert allowlist == frozenset({"sql-subagent"})


def test_extract_builtin_candidate_does_not_mutate_the_global_tool_list() -> None:
    """Only entity extraction is a builtin candidate; labels stay instance-scoped."""
    from data_agent.integration.tools import builtin_business_tools

    tools = builtin_business_tools()

    assert [tool.name for tool in tools] == ["entity_extract_tool"]


def test_entity_extract_alias_map_normalization_is_preserved() -> None:
    """The migrated entity tool keeps its input validation."""
    from data_agent.tools.entity_extract_tool import normalize_alias_map

    assert normalize_alias_map({" 黑金 ": " 高价值会员 "}) == {"黑金": "高价值会员"}


def test_data_agent_request_uses_extension_assembly_and_intercepts_labels(monkeypatch) -> None:
    """An agent_name=data-agent build selects extension components and runs the labels tool."""
    from data_agent.extension import install
    from data_agent.tools.query_labels_tool import publish_query_labels_tool

    import deerflow.tools as tools_module
    from deerflow.agents.lead_agent import agent as lead_agent_module
    from deerflow.config.agents_config import AgentConfig
    from deerflow.config.app_config import AppConfig
    from deerflow.config.loop_detection_config import LoopDetectionConfig
    from deerflow.config.model_config import ModelConfig
    from deerflow.config.sandbox_config import SandboxConfig
    from deerflow.extensions import bind_agent_build_extensions
    from deerflow.extensions.registry import ExtensionRegistry
    from deerflow.tools.mcp_metadata import tag_mcp_tool

    class ToolCallingModel(FakeMessagesListChatModel):
        def bind_tools(self, tools: object, *, tool_choice: object = None, **kwargs: object) -> Runnable:
            return self

    model = ToolCallingModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "publish_query_labels",
                        "id": "labels-call-1",
                        "args": {
                            "intent": "ranking",
                            "summary": "查询成交总额排名",
                            "labels": [{"label": "指标", "value": "成交总额", "source": "user"}],
                        },
                    }
                ],
            ),
            AIMessage(content="标签已展示，继续完成最终回答。"),
        ]
    )

    @tool("sqlrag_retrieve")
    def sqlrag_retrieve(query: str) -> str:
        """检索 SQLRAG 证据。"""
        return "retrieved"

    tag_mcp_tool(sqlrag_retrieve)

    raw_config = _config(confirmation_mode="on_ambiguity").model_dump(mode="python")
    agent_config = AgentConfig(name="data-agent", service_ability=raw_config, allowed_subagents=["general-purpose"])
    monkeypatch.setattr(lead_agent_module, "load_agent_config", lambda *args, **kwargs: agent_config)
    monkeypatch.setattr(lead_agent_module, "_load_enabled_available_skills", lambda *args, **kwargs: [])
    monkeypatch.setattr(lead_agent_module, "_resolve_model_name", lambda *args, **kwargs: "test-model")
    monkeypatch.setattr(lead_agent_module, "create_chat_model", lambda **kwargs: model)
    monkeypatch.setattr(lead_agent_module, "apply_prompt_template", lambda **kwargs: "system prompt")
    monkeypatch.setattr(lead_agent_module, "build_tracing_callbacks", lambda: [])
    monkeypatch.setattr(tools_module, "get_available_tools", lambda **kwargs: [sqlrag_retrieve])
    monkeypatch.setattr(
        "deerflow.skills.describe.build_skill_search_setup",
        lambda *args, **kwargs: SimpleNamespace(describe_skill_tool=None, skill_names=frozenset(), catalog_hash=None),
    )

    captured: dict[str, object] = {}

    def assemble_business_middlewares(*args, **kwargs):
        ability = kwargs["service_ability"]
        captured["ability"] = ability
        return ability.build_middlewares()

    monkeypatch.setattr(lead_agent_module, "build_middlewares", assemble_business_middlewares)

    real_create_agent = lead_agent_module.create_agent

    def capture_graph(**kwargs):
        captured["tools"] = kwargs["tools"]
        captured["middlewares"] = kwargs["middleware"]
        return real_create_agent(**kwargs)

    monkeypatch.setattr(lead_agent_module, "create_agent", capture_graph)

    app_config = AppConfig(
        models=[ModelConfig(name="test-model", display_name="test", use="langchain_openai:ChatOpenAI", model="test-model")],
        sandbox=SandboxConfig(use="deerflow.sandbox.local:LocalSandboxProvider"),
        loop_detection=LoopDetectionConfig(),
    )

    registry = ExtensionRegistry()
    with registry.attributed_to("data-agent-test"):
        install(registry, {})
    loaded = registry.build()

    with bind_agent_build_extensions(loaded):
        graph = lead_agent_module._make_lead_agent({"context": {"agent_name": "data-agent"}}, app_config=app_config)
        # 图构建完成后再替换占位函数：ToolNode 会在构图时检查真实函数签名。
        placeholder = MagicMock(side_effect=AssertionError("标签工具占位函数不应执行"))
        monkeypatch.setattr(publish_query_labels_tool, "func", placeholder)
        events = list(
            graph.stream(
                {"messages": [("user", "查询成交总额最高的商品")]},
                stream_mode=["values", "custom"],
            )
        )

    ability = captured["ability"]
    assert type(ability).__module__ == "data_agent.service.data_query.service_ability"
    assert [type(middleware).__module__ for middleware in captured["middlewares"]] == ["data_agent.middlewares.query_labels_middleware", "data_agent.middlewares.query_intent_approval_middleware"]
    assert {"sqlrag_retrieve", "publish_query_labels", "ask_intent_approval"} <= {tool.name for tool in captured["tools"]}
    assert next(tool for tool in captured["tools"] if tool.name == "publish_query_labels") is publish_query_labels_tool

    placeholder.assert_not_called()
    custom_events = [chunk for mode, chunk in events if mode == "custom"]
    assert len(custom_events) == 1
    labels_event = custom_events[0]
    assert labels_event["type"] == "data_query_labels"
    assert labels_event["labels"]["intent"] == "ranking"
    assert labels_event["labels"]["labels"] == [{"label": "指标", "value": "成交总额", "source": "user"}]

    final_state = [chunk for mode, chunk in events if mode == "values"][-1]
    assert final_state["messages"][-1].content == "标签已展示，继续完成最终回答。"
    tool_messages = [message for message in final_state["messages"] if isinstance(message, ToolMessage)]
    assert len(tool_messages) == 1
    assert tool_messages[0].artifact == labels_event["labels"]
