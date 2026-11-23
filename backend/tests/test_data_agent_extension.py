"""Migration tests for the standalone DataAgent extension package."""

from __future__ import annotations

import ast
import json
import sys
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import ToolMessage

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "packages" / "extensions"
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))


def _config(**overrides):
    """Build a valid DataAgent ability configuration for middleware tests."""
    payload = {
        "type": "data-agent",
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
    from data_agent.service.service_config import DataAgentServiceAbilityConfig

    return DataAgentServiceAbilityConfig.model_validate(payload)


def _tool_call(name: str, args: dict, *, call_id: str = "call-1"):
    """Return the duck-typed request the middleware layer receives."""
    from data_agent.tools.query_labels_tool import publish_query_labels_tool

    return SimpleNamespace(
        tool=publish_query_labels_tool,
        tool_call={"id": call_id, "name": name, "args": args},
        state={},
        runtime=SimpleNamespace(context={}),
    )


def _package_sources() -> list[Path]:
    """Return package sources, excluding generated build and cache trees."""
    package = PACKAGE_ROOT / "data_agent"
    sources = []
    for path in sorted(package.rglob("*.py")):
        relative_parts = path.relative_to(package).parts
        if any(part in {"build", "__pycache__"} or part.endswith(".egg-info") for part in relative_parts):
            continue
        sources.append(path)
    return sources


def test_migrated_modules_import_without_legacy_or_host_app_dependencies() -> None:
    """Every module imports, and none reaches back into the legacy harness path."""
    modules = []
    for path in _package_sources():
        module = ".".join(path.relative_to(PACKAGE_ROOT).with_suffix("").parts).removesuffix(".__init__")
        modules.append(module)
        import_module(module)

    forbidden = ("app.", "deerflow.agents.service_agent", "table_rag")
    for path in _package_sources():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden), f"{path} imports {node.module}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden), f"{path} imports {alias.name}"
    assert "data_agent.extension" in modules
    assert "data_agent.agents.middlewares.runtime_middleware" in modules
    assert "data_agent.service.registry" in modules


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
    assert ability.name == "data-agent"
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


def test_query_labels_middleware_wait_for_user_publishes_the_artifact() -> None:
    """wait_for_user exposes the labels; real graph routing is tested separately."""
    from data_agent.agents.middlewares.query_labels_middleware import QueryLabelsMiddleware

    middleware = QueryLabelsMiddleware()
    request = _tool_call(
        "publish_intent_labels",
        {
            "labels": {"query_title": "治疗周期排名", "query_type": "排名分析"},
            "next_step": "wait_for_user",
            "summary": "按治疗周期数排名",
        },
    )

    message = middleware.wrap_tool_call(request, lambda _: pytest.fail("handler must not run"))

    assert isinstance(message, ToolMessage)
    assert message.name == "publish_intent_labels"
    assert message.status == "success"
    assert message.artifact["intent"] == "治疗周期排名"
    assert message.artifact["summary"] == "按治疗周期数排名"
    assert message.artifact["evidence"] == []
    assert message.artifact["next_step"] == "wait_for_user"
    assert message.artifact["labels"]["query_type"] == "排名分析"
    assert json.loads(message.content) == {"ok": True, "next_step": "wait_for_user", "message": "意图标签已展示，本轮结束，等待用户下一条输入。"}


def test_query_labels_middleware_auto_continue_updates_without_stopping_the_turn() -> None:
    """auto_continue updates the message so the graph keeps running."""
    from data_agent.agents.middlewares.query_labels_middleware import QueryLabelsMiddleware

    middleware = QueryLabelsMiddleware()
    request = _tool_call(
        "publish_intent_labels",
        {"labels": {"query_title": "患者明细", "query_type": "明细查询"}, "next_step": "auto_continue"},
    )

    message = middleware.wrap_tool_call(request, lambda _: pytest.fail("handler must not run"))

    assert isinstance(message, ToolMessage)
    assert message.artifact["next_step"] == "auto_continue"
    assert message.artifact["labels"]["query_title"] == "患者明细"
    assert json.loads(message.content) == {"ok": True, "next_step": "auto_continue", "message": "意图标签已展示，请继续执行当前任务的下一步。"}


def test_gateway_reads_service_ability_through_extension(monkeypatch) -> None:
    """Gateway resolves raw config because upstream AgentConfig drops the field."""
    from app.gateway.service_ability import load_agent_service_ability

    raw = _config().model_dump(mode="python")
    ability = load_agent_service_ability({"name": "data-agent", "service_ability": raw})

    assert ability is not None
    assert ability.name == "data-agent"
    assert ability.config.sql_execution.dsn_env == "DATA_AGENT_SQL_DSN"

    monkeypatch.setattr(
        "app.gateway.service_ability._raw_service_ability",
        lambda name, *, user_id: raw,
    )
    loaded = load_agent_service_ability(SimpleNamespace(name="data-agent"))

    assert loaded is not None
    assert loaded.name == "data-agent"


def test_business_tools_remain_instance_scoped() -> None:
    """Labels are added by the ability, not to the global builtin tool list."""
    from data_agent.agents.middlewares.query_labels_middleware import QueryLabelsMiddleware
    from data_agent.service.service_ability import DataAgentServiceAbility

    ability = DataAgentServiceAbility(_config())
    assert [tool.name for tool in ability.build_tools()] == ["publish_intent_labels"]
    assert [type(middleware) for middleware in ability.build_middlewares()] == [QueryLabelsMiddleware]


def test_gateway_middleware_spec_is_owned_by_the_extension() -> None:
    """Gateway appends exactly one lead-scoped spec without assembling a graph."""
    from data_agent.agents.lead_agent.agent import DATA_AGENT_MIDDLEWARE_CLASS_PATH, build_data_agent_middleware_spec

    spec = build_data_agent_middleware_spec({"type": "data-agent"})

    assert spec.class_path == DATA_AGENT_MIDDLEWARE_CLASS_PATH
    assert spec.class_path == "data_agent.agents.middlewares.runtime_middleware:DataAgentRuntimeMiddleware"
    assert spec.kwargs == {"service_ability": {"type": "data-agent"}}
    assert spec.apply_to == "lead"
