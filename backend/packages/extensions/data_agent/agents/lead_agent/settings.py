"""Business settings for the system-owned DataAgent.

These settings come from one entry under ``service_agents`` in ``config.yaml``.
Direct SQL credentials are deliberately absent: SQL execution is an MCP tool
owned by the MCP server, not a Gateway capability. The Gateway only assembles
the graph and authorizes access.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from data_agent.skills.models import ServiceSkillSpec, SkillConfig

ReasoningEffort = Literal["low", "medium", "high"]


class DataAgentSettings(BaseModel):
    """Validated ``service_agents[].settings`` block."""

    model_config = ConfigDict(extra="forbid")

    # Display metadata is also folded in by the Gateway registry; declared here
    # so a provider constructed directly from settings validates the same shape.
    display_name: str = "Data Agent"
    description: str = "Data analysis agent with SQL retrieval and intent labeling."

    # Default model for runs that do not name one. ``all`` (or ``*``) means
    # "no per-agent pin": the global default model is used and the user may
    # choose any configured model. A concrete name is only a default; the user
    # can still override it, and deployment-level model authorization still
    # applies. The Gateway never enforces an agent-specific model allowlist.
    default_model: str | None = None
    # None = keep the model profile's own default.
    thinking_enabled: bool | None = None
    reasoning_effort: ReasoningEffort | None = None
    # Per-agent sampling overrides layered on the model profile.
    model_settings: dict[str, Any] | None = None

    # Tool surface. None for tool_groups means all configured groups.
    # None for mcp_plugins means every enabled MCP server. The special value
    # ``all`` (for example ``["all", "vfssql-mcp"]``) also means "no filter";
    # a list without it selects only the named MCP installations.
    tool_groups: list[str] | None = None
    mcp_plugins: list[str] | None = None

    # The retrieval tool must be exposed without a name prefix. Direct SQL
    # execution is expected to arrive through the same MCP server.
    sqlrag_tool_name: str = "sqlrag_retrieve"
    require_sqlrag_retrieve: bool = True

    # Delegation is off by default: the DataAgent loop is the supported flow.
    subagent_enabled: bool = False
    max_concurrent_subagents: int | None = None
    max_total_subagents: int | None = None

    # Memory uses the DataAgent namespace, keeping its facts separate from the
    # default lead agent and from user-created agents.
    memory_enabled: bool = True

    # Private service skills. The catalog is declared next to ``settings`` in
    # config.yaml and folded in by the Gateway registry; the selection lives
    # under ``skill_config.private``. Unknown or disabled names are skipped.
    service_skill: list[ServiceSkillSpec] = Field(default_factory=list)
    skill_config: SkillConfig = Field(default_factory=SkillConfig)

    @field_validator("service_skill", mode="before")
    @classmethod
    def _normalize_service_skill(cls, value: object) -> object:
        # A catalog block whose entries are all commented out parses as null;
        # treat it as an empty catalog instead of failing assembly.
        return [] if value is None else value

    @field_validator("default_model", mode="before")
    @classmethod
    def _normalize_default_model(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("default_model must be a model name or 'all'")
        value = value.strip()
        if not value or value.lower() in {"all", "*"}:
            return None
        return value

    @field_validator("mcp_plugins", mode="before")
    @classmethod
    def _normalize_all_mcp_plugins(cls, value: object) -> object:
        # ``all`` is an operator-facing group selector, not an installation id.
        # Passing it through would make filter_mcp_plugins match nothing.
        if isinstance(value, list) and any(isinstance(item, str) and item.strip().lower() == "all" for item in value):
            return None
        return value

    @field_validator("tool_groups", "mcp_plugins")
    @classmethod
    def _strip_string_lists(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        stripped = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        return stripped

    @field_validator("sqlrag_tool_name")
    @classmethod
    def _validate_tool_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("sqlrag_tool_name must not be empty")
        return value

    @field_validator("max_concurrent_subagents", "max_total_subagents", mode="before")
    @classmethod
    def _reject_boolean_limits(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("subagent limits must be integers, not booleans")
        return value
