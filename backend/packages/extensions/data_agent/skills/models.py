"""Service-skill configuration models.

``service_skill`` is declared next to ``settings`` in a ``service_agents``
entry, but the Gateway folds it into the settings mapping a provider receives.
The model therefore lives in the business package, not in the Gateway.

The list is a catalog, not an injection list: a skill is loaded into process
memory only when ``enable`` is true, and it is exposed to the model only when
``settings.skill_config.private`` selects it. Unknown or disabled entries are
skipped with a warning instead of failing assembly, so an operator can stage a
skill before shipping its files.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

__all__ = ["ServiceSkillSpec", "SkillConfig"]


def _clean_path_segment(value: Any, *, field: str) -> str:
    """Reject values that could escape the private-skill root."""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field} must not be empty")
    if len(cleaned) > 64:
        raise ValueError(f"{field} is too long (maximum 64 characters)")
    if cleaned in {".", ".."} or any(token in cleaned for token in ("/", "\\", "\x00")):
        raise ValueError(f"{field} must be a single path segment")
    return cleaned


class ServiceSkillSpec(BaseModel):
    """One entry of the operator-managed ``service_skill`` catalog."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(description="Skill directory name under skills/private")
    enable: bool = Field(default=True, description="Load this skill into memory")
    version: str | None = Field(default=None, description="Optional version directory or audit label")
    hint: str | None = Field(
        default=None,
        description="Optional model-facing trigger line; falls back to the SKILL.md description",
    )

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: Any) -> str:
        return _clean_path_segment(value, field="service_skill.name")

    @field_validator("version")
    @classmethod
    def _validate_version(cls, value: Any) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        if not cleaned:
            return None
        return _clean_path_segment(cleaned, field="service_skill.version")

    @field_validator("hint")
    @classmethod
    def _normalize_hint(cls, value: Any) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None


class SkillConfig(BaseModel):
    """Operator selection for public and private skills.

    ``public`` and ``private`` use the same three-state vocabulary:

    * ``null`` (or ``["all"]``) — every enabled candidate
    * ``[]`` — none
    * ``["name", ...]`` — an explicit allowlist

    ``private`` names are resolved against the ``service_skill`` catalog and
    the private registry. Unknown or disabled names are skipped, never fatal.
    """

    model_config = ConfigDict(extra="forbid")

    enabled: bool = Field(default=True, description="Master switch for public and private skills")
    public: list[str] | None = Field(default_factory=list, description="Public skill allowlist; null/['all'] = all")
    private: list[str] | None = Field(default_factory=list, description="Private service-skill selection; null/['all'] = all")
    max_skill_chars: int = Field(default=12000, ge=1000, le=100000, description="Per-call injection budget")
    max_skills_per_call: int = Field(default=3, ge=1, le=10, description="Maximum capabilities in one tool call")

    @field_validator("public", "private", mode="before")
    @classmethod
    def _normalize_selection(cls, value: Any) -> list[str] | None:
        if value is None:
            return None
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, list):
            raise ValueError("skill selection must be a list of names or null")
        cleaned = [str(item).strip() for item in value if str(item).strip()]
        if any(item.lower() == "all" for item in cleaned):
            return None
        # Preserve declaration order while dropping duplicates.
        return list(dict.fromkeys(cleaned))
