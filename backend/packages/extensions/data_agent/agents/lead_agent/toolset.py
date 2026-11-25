"""Business tool declarations for DataAgent.

MCP tools are configured by the operator in ``extensions_config.json`` and
reached through the Gateway's normal MCP loading and authorization path.
DataAgent declares no MCP tool allowlist, name prefix rule or retrieval-tool
requirement here: the authorized MCP servers own the run's tool surface.

The only business tool is ``publish_intent_labels``, which is bound by
``QueryLabelsMiddleware`` rather than the explicit ``create_agent`` tool list.
"""

from __future__ import annotations

from langchain_core.tools import BaseTool

from data_agent.tools.query_labels_tool import publish_query_labels_tool


def declared_business_tools() -> list[BaseTool]:
    """Tools bound by middleware rather than the explicit tool list.

    ``publish_intent_labels`` must be in the Layer-1 authorization candidates
    even though LangChain folds it in from the middleware ``tools`` list.
    """
    return [publish_query_labels_tool]
