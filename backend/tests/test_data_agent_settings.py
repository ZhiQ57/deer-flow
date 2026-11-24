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
from data_agent.agents.lead_agent.settings import DataAgentSettings

_REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("value", ["all", "ALL", "*", "", "   ", None])
def test_default_model_unrestricted_values_disable_the_pin(value):
    settings = DataAgentSettings.model_validate({"default_model": value})
    assert settings.default_model is None


def test_default_model_concrete_name_is_kept_as_a_default():
    settings = DataAgentSettings.model_validate({"default_model": "  qwen3.6-plus  "})
    assert settings.default_model == "qwen3.6-plus"


def test_default_model_rejects_non_string_values():
    with pytest.raises(ValidationError):
        DataAgentSettings.model_validate({"default_model": 42})


def test_mcp_all_group_disables_filtering_even_with_extra_names():
    settings = DataAgentSettings.model_validate({"mcp_plugins": ["all", "vfssql-mcp"]})
    # ``filter_mcp_plugins`` matches installation ids, so passing the literal
    # "all" through would select no tools at all.
    assert settings.mcp_plugins is None


def test_concrete_mcp_plugins_are_kept_and_stripped():
    settings = DataAgentSettings.model_validate({"mcp_plugins": [" vfssql-mcp ", ""]})
    assert settings.mcp_plugins == ["vfssql-mcp"]
    assert DataAgentSettings.model_validate({"mcp_plugins": []}).mcp_plugins == []


def test_unknown_settings_key_is_rejected():
    with pytest.raises(ValidationError):
        DataAgentSettings.model_validate({"unexpected": True})


def test_example_config_data_agent_entry_validates_after_registry_folding():
    raw = yaml.safe_load((_REPO_ROOT / "config.example.yaml").read_text(encoding="utf-8"))
    entry = next(item for item in raw["service_agents"] if item["name"] == "data-agent")
    definitions = load_system_agent_definitions(SimpleNamespace(service_agents=[entry]))
    assert [definition.name for definition in definitions] == ["data-agent"]

    payload = dict(definitions[0].settings)
    settings = DataAgentSettings.model_validate(payload)
    assert settings.default_model is None
    assert settings.mcp_plugins is None
    assert settings.subagent_enabled is True
    assert settings.memory_enabled is True
    # ``["all"]`` is normalized to None (no agent-level allowlist).
    assert settings.skill_config.enabled is True
    assert settings.skill_config.public is None
    assert settings.skill_config.private == []


def test_skill_selection_uses_null_all_empty_none_and_name_allowlists():
    all_public = DataAgentSettings.model_validate({"skill_config": {"public": ["all"], "private": ["ALL"]}})
    assert all_public.skill_config.public is None
    assert all_public.skill_config.private is None

    none = DataAgentSettings.model_validate({"skill_config": {"public": [], "private": []}})
    assert none.skill_config.public == []
    assert none.skill_config.private == []

    named = DataAgentSettings.model_validate({"skill_config": {"public": [" data-analysis ", "data-analysis"], "private": ["x-a"]}})
    assert named.skill_config.public == ["data-analysis"]
    assert named.skill_config.private == ["x-a"]


def test_service_skill_catalog_entries_validate_and_allow_disabled_entries():
    settings = DataAgentSettings.model_validate(
        {
            "service_skill": [
                {"name": "x-a", "enable": True, "version": "v1", "hint": "聚合时使用"},
                {"name": "x-b", "enable": False},
            ]
        }
    )
    assert [item.name for item in settings.service_skill] == ["x-a", "x-b"]
    assert settings.service_skill[1].enable is False


@pytest.mark.parametrize("name", ["../escape", "a/b", "a\\b", "", "."])
def test_service_skill_names_reject_path_segments(name):
    with pytest.raises(ValidationError):
        DataAgentSettings.model_validate({"service_skill": [{"name": name}]})
