"""Unit tests for the DataAgent service-agent settings block.

The operator-facing contract is ``service_agents[].settings`` in
``config.yaml``; these tests pin the normalization that keeps the documented
``default_model: all`` and ``mcp_plugins: ["all", ...]`` examples valid.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pydantic import ValidationError

from app.gateway.system_agents.registry import load_system_agent_definitions
from data_agent.config.data_agent_config import DataAgentConfig

_REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("value", ["all", "ALL", "*", "", "   ", None])
def test_default_model_unrestricted_values_disable_the_pin(value):
    settings = DataAgentConfig.model_validate({"default_model": value})
    assert settings.default_model is None


def test_default_model_concrete_name_is_kept_as_a_default():
    settings = DataAgentConfig.model_validate({"default_model": "  qwen3.6-plus  "})
    assert settings.default_model == "qwen3.6-plus"


def test_default_model_rejects_non_string_values():
    with pytest.raises(ValidationError):
        DataAgentConfig.model_validate({"default_model": 42})


def test_mcp_all_group_disables_filtering_even_with_extra_names():
    settings = DataAgentConfig.model_validate({"mcp_plugins": ["all", "vfssql-mcp"]})
    # ``filter_mcp_plugins`` matches installation ids, so passing the literal
    # "all" through would select no tools at all.
    assert settings.mcp_plugins is None


def test_concrete_mcp_plugins_are_kept_and_stripped():
    settings = DataAgentConfig.model_validate({"mcp_plugins": [" vfssql-mcp ", ""]})
    assert settings.mcp_plugins == ["vfssql-mcp"]
    assert DataAgentConfig.model_validate({"mcp_plugins": []}).mcp_plugins == []


def test_unknown_settings_key_is_rejected():
    with pytest.raises(ValidationError):
        DataAgentConfig.model_validate({"unexpected": True})


@pytest.mark.parametrize(
    ("key", "value"),
    [("sqlrag_tool_name", "sqlrag_retrieve"), ("require_sqlrag_retrieve", True)],
)
def test_retired_mcp_tool_requirement_is_rejected(key, value):
    """MCP tools are configured in extensions_config.json, not per system agent."""
    with pytest.raises(ValidationError):
        DataAgentConfig.model_validate({key: value})


def test_example_config_data_agent_entry_validates_after_registry_folding():
    raw = yaml.safe_load((_REPO_ROOT / "config.example.yaml").read_text(encoding="utf-8"))
    entry = next(item for item in raw["service_agents"] if item["name"] == "data-agent")
    definitions = load_system_agent_definitions(SimpleNamespace(service_agents=[entry]))
    assert [definition.name for definition in definitions] == ["data-agent"]

    payload = dict(definitions[0].settings)
    settings = DataAgentConfig.model_validate(payload)
    assert settings.default_model is None
    assert settings.mcp_plugins is None
    assert settings.subagent_enabled is True
    assert settings.memory_enabled is True


def test_dev_config_data_agent_entry_keeps_mcp_tools_enabled():
    """The shipped dev config must not select an empty MCP plugin set.

    ``mcp_plugins: []`` is a hard deny in ``filter_mcp_plugins``. DataAgent
    reaches SQL only through MCP, so an empty list leaves it without its data
    tools while the default lead agent still sees them.
    """
    raw = yaml.safe_load((_REPO_ROOT / "config.dev.yaml").read_text(encoding="utf-8"))
    entry = next(item for item in raw["service_agents"] if item["name"] == "data-agent")
    definitions = load_system_agent_definitions(SimpleNamespace(service_agents=[entry]))
    settings = DataAgentConfig.model_validate(dict(definitions[0].settings))
    assert settings.mcp_plugins is None
