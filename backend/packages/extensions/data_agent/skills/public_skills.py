"""Resolve ``skill_config.public`` against the DeerFlow skill catalog.

Public skills keep the stock DeerFlow behavior: they are discoverable in the
prompt and projected into the sandbox. This module only decides which names the
DataAgent exposes; it never reads private content.
"""

from __future__ import annotations

import logging

from data_agent.skills.models import SkillConfig
from deerflow.config.app_config import AppConfig
from deerflow.skills.storage import get_or_new_skill_storage
from deerflow.skills.types import SkillCategory

logger = logging.getLogger(__name__)

__all__ = ["resolve_public_selection"]


def resolve_public_selection(skill_config: SkillConfig, app_config: AppConfig) -> tuple[set[str] | None, frozenset[str]]:
    """Return ``(available_skills, skill_names)`` for the lead-agent hooks.

    ``available_skills=None`` means "no agent-level allowlist" (all public
    skills), matching DeerFlow's own convention. ``skill_names`` is always a
    concrete set so the prompt uses the compact ``<skill_index>`` rendering
    instead of embedding every skill description.
    """
    if not skill_config.enabled:
        return frozenset(), frozenset()

    public = skill_config.public
    if public is None:
        names = _enabled_public_skill_names(app_config)
        return None, names
    if not public:
        return frozenset(), frozenset()

    names = frozenset(public)
    return names, names


def _enabled_public_skill_names(app_config: AppConfig) -> frozenset[str]:
    try:
        storage = get_or_new_skill_storage(app_config=app_config)
        skills = storage.load_skills(enabled_only=True)
    except Exception:  # noqa: BLE001 — a broken catalog must not fail assembly
        logger.warning("Could not enumerate public skills for DataAgent; exposing none", exc_info=True)
        return frozenset()
    return frozenset(skill.name for skill in skills if skill.category == SkillCategory.PUBLIC)
