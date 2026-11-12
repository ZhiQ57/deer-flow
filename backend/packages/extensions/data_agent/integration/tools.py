"""Migrated public tool exports and the local builtin candidate contribution.

The baseline's extra builtin is entity_extract only. Labels and intent approval
are contributed per service instance through prepare_service_tools, before
host authorization. Importing these symbols does not mutate BUILTIN_TOOLS.
"""

from __future__ import annotations

from langchain_core.tools import BaseTool

from data_agent.tools.ask_intent_approval_tool import ask_intent_approval_tool
from data_agent.tools.entity_extract_tool import entity_extract_tool
from data_agent.tools.query_labels_tool import publish_query_labels_tool

__all__ = ["ask_intent_approval_tool", "builtin_business_tools", "entity_extract_tool", "publish_query_labels_tool"]


def builtin_business_tools() -> list[BaseTool]:
    """Return local builtin candidates for native tool assembly to consume.

    To reproduce the exact local default tool surface, the host must add these
    candidates at its builtin slot, before sync wrapping and authorization.
    They are not an authorized final tool list. No SQL executor is registered.
    """
    return [entity_extract_tool]
