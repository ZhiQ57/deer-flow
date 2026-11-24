"""Tests for DataAgent private service-skill loading and on-demand injection."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from data_agent.agents.lead_agent.settings import DataAgentSettings
from data_agent.skills.models import ServiceSkillSpec, SkillConfig
from data_agent.skills.prompt import build_service_capability_section
from data_agent.skills.public_skills import resolve_public_selection
from data_agent.skills.registry import (
    clear_service_skill_registry_cache,
    load_service_skill_registry,
)
from data_agent.skills.tool import build_service_skill_tool
from deerflow.skills.types import SkillCategory


@pytest.fixture(autouse=True)
def _clear_registry_cache():
    clear_service_skill_registry_cache()
    yield
    clear_service_skill_registry_cache()


def _write_skill(root, name: str, body: str, *, version: str | None = None, description: str = "测试能力") -> None:
    directory = root / "private" / name
    if version:
        directory = directory / version
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n",
        encoding="utf-8",
    )


def test_registry_loads_enabled_skills_and_skips_missing_entries(tmp_path):
    _write_skill(tmp_path, "x-a", "# 规则\n先聚合再对比。")
    registry = load_service_skill_registry(
        tmp_path,
        [ServiceSkillSpec(name="x-a"), ServiceSkillSpec(name="x-b")],
    )

    assert list(registry.skills) == ["x-a"]
    assert registry.skills["x-a"].body == "# 规则\n先聚合再对比。"
    assert registry.skills["x-a"].hint == "测试能力"
    assert registry.skipped["x-b"] == "SKILL.md not found"


def test_registry_skips_disabled_and_duplicate_entries(tmp_path):
    _write_skill(tmp_path, "x-a", "正文")
    registry = load_service_skill_registry(
        tmp_path,
        [
            ServiceSkillSpec(name="x-a"),
            ServiceSkillSpec(name="x-a"),
            ServiceSkillSpec(name="x-b", enable=False),
        ],
    )

    assert list(registry.skills) == ["x-a"]
    assert registry.skipped["x-a"] == "duplicate service_skill entry"
    assert "disabled" in registry.skipped["x-b"]


def test_registry_prefers_version_directory_and_accepts_plain_markdown(tmp_path):
    _write_skill(tmp_path, "x-a", "旧版本", version=None)
    _write_skill(tmp_path, "x-a", "v1 正文", version="v1")
    plain = tmp_path / "private" / "x-b"
    plain.mkdir(parents=True)
    (plain / "SKILL.md").write_text("没有 frontmatter 的正文", encoding="utf-8")

    registry = load_service_skill_registry(
        tmp_path,
        [
            ServiceSkillSpec(name="x-a", version="v1"),
            ServiceSkillSpec(name="x-b", hint="纯文本能力"),
        ],
    )

    assert registry.skills["x-a"].body == "v1 正文"
    assert registry.skills["x-a"].version == "v1"
    assert registry.skills["x-b"].body == "没有 frontmatter 的正文"
    assert registry.skills["x-b"].hint == "纯文本能力"


def test_select_is_lenient_for_unknown_names(tmp_path):
    _write_skill(tmp_path, "x-a", "正文")
    registry = load_service_skill_registry(tmp_path, [ServiceSkillSpec(name="x-a")])

    assert [skill.name for skill in registry.select(["x-a", "missing"])] == ["x-a"]
    assert registry.select([]) == ()
    assert [skill.name for skill in registry.select(None)] == ["x-a"]


def test_tool_injects_only_selected_content_and_reports_unknown_names(tmp_path):
    _write_skill(tmp_path, "x-a", "规范 A")
    _write_skill(tmp_path, "x-b", "规范 B")
    registry = load_service_skill_registry(tmp_path, [ServiceSkillSpec(name="x-a"), ServiceSkillSpec(name="x-b")])
    tool = build_service_skill_tool(registry, allowed={"x-a"})

    result = tool.invoke({"names": ["x-a", "x-b"]})

    assert "规范 A" in result
    assert "规范 B" not in result
    assert "未找到的能力：x-b" in result


def test_tool_enforces_the_injection_budget(tmp_path):
    _write_skill(tmp_path, "x-a", "长" * 200)
    registry = load_service_skill_registry(tmp_path, [ServiceSkillSpec(name="x-a")])
    tool = build_service_skill_tool(registry, allowed={"x-a"}, max_chars=80)

    result = tool.invoke({"names": ["x-a"]})

    assert "已截断" in result
    assert len(result) < 400


def test_capability_section_lists_hints_but_not_bodies(tmp_path):
    _write_skill(tmp_path, "x-a", "绝密正文", description="聚合统计时使用")
    registry = load_service_skill_registry(tmp_path, [ServiceSkillSpec(name="x-a")])

    section = build_service_capability_section(registry.select(["x-a"]))

    assert "x-a" in section
    assert "聚合统计时使用" in section
    assert "绝密正文" not in section
    assert "load_service_skill" in section


def test_settings_keep_service_skill_and_private_selection_together():
    settings = DataAgentSettings.model_validate(
        {
            "service_skill": [{"name": "x-a", "version": "v1"}],
            "skill_config": {"enabled": True, "private": ["x-a"], "max_skills_per_call": 2},
        }
    )

    assert settings.service_skill[0].name == "x-a"
    assert settings.skill_config.private == ["x-a"]
    assert settings.skill_config.max_skills_per_call == 2


def test_public_selection_follows_enabled_null_empty_and_allowlist(monkeypatch):
    app_config = SimpleNamespace()

    assert resolve_public_selection(SkillConfig(enabled=False, public=None), app_config) == (frozenset(), frozenset())
    assert resolve_public_selection(SkillConfig(public=[]), app_config) == (frozenset(), frozenset())
    assert resolve_public_selection(SkillConfig(public=["data-analysis"]), app_config) == (
        frozenset({"data-analysis"}),
        frozenset({"data-analysis"}),
    )

    class FakeStorage:
        def load_skills(self, *, enabled_only):
            assert enabled_only is True
            return [
                SimpleNamespace(name="data-analysis", category=SkillCategory.PUBLIC),
                SimpleNamespace(name="private-one", category=SkillCategory.CUSTOM),
            ]

    monkeypatch.setattr(
        "data_agent.skills.public_skills.get_or_new_skill_storage",
        lambda **kwargs: FakeStorage(),
    )
    assert resolve_public_selection(SkillConfig(public=None), app_config) == (None, frozenset({"data-analysis"}))
