"""Contract tests for the QwenPaw-derived public BI skills.

The skills are copied into ``skills/public/`` with their scripts and support
files intact where present. These tests catch the two mistakes that would make
the copy unusable at runtime: invalid frontmatter (the skill silently
disappears from the index) and a stale QwenPaw host path/tool name that the
sandbox cannot resolve.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from deerflow.skills.validation import validate_skill_frontmatter_text

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PUBLIC = _REPO_ROOT / "skills" / "public"

_PUBLIC_SKILLS = (
    "bi-adaptive-threshold",
    "bi-anomaly-detection",
    "bi-attribution-analysis",
    "bi-causal-attribution",
    "bi-clustering",
    "bi-comparison-analysis",
    "bi-conversion-rate",
    "bi-dashboard-generation",
    "bi-dimension-drilldown",
    "bi-distribution-analysis",
    "bi-funnel-analysis",
    "bi-ltv-analysis",
    "bi-metric-analysis",
    "bi-metric-observation",
    "bi-new-dimension-analysis",
    "bi-report-generation",
    "bi-retention-rate",
    "bi-time-impact-attribution",
    "data-science-analysis",
)

_FORBIDDEN_HOST_TOKENS = ("<skill-dir>", "ask_user_question", "execute_read", "PlanCreate", "PlanUpdate")


@pytest.mark.parametrize("name", _PUBLIC_SKILLS)
def test_public_skill_frontmatter_is_valid_and_matches_its_directory(name):
    skill_file = _PUBLIC / name / "SKILL.md"
    assert skill_file.is_file(), f"{name} must ship a SKILL.md"

    valid, message, parsed_name = validate_skill_frontmatter_text(skill_file.read_text(encoding="utf-8-sig"))

    assert valid, message
    assert parsed_name == name


@pytest.mark.parametrize("name", _PUBLIC_SKILLS)
def test_public_skill_has_no_qwenpaw_host_placeholders(name):
    root = _PUBLIC / name
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".md", ".py"}:
            continue
        text = path.read_text(encoding="utf-8-sig")
        for token in _FORBIDDEN_HOST_TOKENS:
            assert token not in text, f"{path.relative_to(_REPO_ROOT)} still uses {token}"


@pytest.mark.parametrize("name", _PUBLIC_SKILLS)
def test_public_skill_scripts_compile_and_referenced_scripts_exist(name):
    root = _PUBLIC / name
    scripts = sorted((root / "scripts").glob("*.py"))
    for script in scripts:
        # Parse only: importing would require pandas/sklearn/jinja2 and could
        # leave __pycache__ inside the committed skill tree.
        compile(script.read_text(encoding="utf-8-sig"), str(script), "exec")

    text = (root / "SKILL.md").read_text(encoding="utf-8")
    for relative in re.findall(rf"/mnt/skills/public/{re.escape(name)}/(scripts/[^\s`\"')]+)", text):
        assert (root / relative).is_file(), f"{name}/SKILL.md references missing {relative}"


def test_example_config_has_no_private_skill_settings():
    raw = yaml.safe_load((_REPO_ROOT / "config.example.yaml").read_text(encoding="utf-8"))
    entry = next(item for item in raw["service_agents"] if item["name"] == "data-agent")

    assert "service_skill" not in entry
    assert "skill_config" not in entry.get("settings", {})


def test_private_skill_directory_is_gone():
    assert not (_REPO_ROOT / "skills" / "private").exists()
