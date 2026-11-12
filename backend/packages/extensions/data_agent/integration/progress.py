"""Approval-aware construction of the native progress guard."""

from __future__ import annotations

from typing import Any

from deerflow.agents.middlewares.tool_progress_middleware import ToolProgressMiddleware
from deerflow.config.tool_progress_config import ToolProgressConfig

from .config import DEFAULT_PROGRESS_EXEMPT_TOOLS, DataAgentToolProgressConfig


class DataAgentToolProgressMiddleware(ToolProgressMiddleware):
    """Keep native guard behavior with DataAgent's direct-constructor default."""

    def __init__(self, *, exempt_tools: set[str] | None = None, **kwargs: Any) -> None:
        super().__init__(
            exempt_tools=set(DEFAULT_PROGRESS_EXEMPT_TOOLS) if exempt_tools is None else exempt_tools,
            **kwargs,
        )


def build_tool_progress_middleware(config: ToolProgressConfig | None = None) -> DataAgentToolProgressMiddleware:
    """Build using business defaults only when the field was omitted.

    On an unmodified host, ToolProgressConfig has already materialized the
    official default. Pydantic's field-set record distinguishes that from an
    explicit set (including an empty set). The host assembler must choose this
    builder for its existing progress slot instead of adding a second guard.
    """
    if config is None:
        effective = DataAgentToolProgressConfig()
    else:
        values = config.model_dump(exclude_unset=True)
        effective = DataAgentToolProgressConfig.model_validate(values)
    return DataAgentToolProgressMiddleware.from_config(effective)
