"""DataAgent config schemas layered on the native validation contracts.

These classes do not replace the host's config loaders. A caller must select
these schemas while parsing the original mapping, before a base AgentConfig
can discard the service_ability field.
"""

from __future__ import annotations

from typing import Any

from deerflow.config.agents_config import AgentConfig
from deerflow.config.extensions_config import ExtensionsConfig, McpServerConfig
from deerflow.config.tool_progress_config import ToolProgressConfig
from pydantic import Field

DEFAULT_PROGRESS_EXEMPT_TOOLS = frozenset({"ask_clarification", "ask_intent_approval", "write_todos", "present_files", "task"})


class DataAgentConfig(AgentConfig):
    """Native AgentConfig with the existing optional business capability block."""

    service_ability: dict[str, Any] | None = None


class DataAgentMcpServerConfig(McpServerConfig):
    """Preserve the local field description and the native prefixing policy.

    The official baseline already has this field with the same True default.
    The local change redeclared it; it introduced no second naming mechanism.
    """

    tool_name_prefix: bool = Field(
        default=True,
        description="Whether exposed MCP tool names are prefixed with the server name. Disable only when the server guarantees globally unique tool names.",
    )


class DataAgentExtensionsConfig(ExtensionsConfig):
    mcp_servers: dict[str, DataAgentMcpServerConfig] = Field(
        default_factory=dict,
        description="Map of MCP server name to configuration",
        alias="mcpServers",
    )


class DataAgentToolProgressConfig(ToolProgressConfig):
    """Use approval-aware defaults, preserving every explicit operator value."""

    exempt_tools: set[str] = Field(
        default_factory=lambda: set(DEFAULT_PROGRESS_EXEMPT_TOOLS),
        description="Tool names excluded from progress tracking",
    )
