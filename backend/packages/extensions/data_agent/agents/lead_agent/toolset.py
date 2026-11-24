"""Business tool policy for DataAgent.

The model reaches SQL only through the MCP server:

* ``sqlrag_retrieve`` for retrieval;
* the MCP server's SQL execution tool for running queries.

Nothing here connects to a database. The policy keeps the retrieval tool
unprefixed and unique, because the prompt and the evaluation harness refer to
it by exact name, while leaving unrelated MCP tools and built-in tools intact.
"""

from __future__ import annotations

from langchain_core.tools import BaseTool

from data_agent.agents.lead_agent.settings import DataAgentSettings
from data_agent.tools.query_labels_tool import publish_query_labels_tool
from deerflow.tools.mcp_metadata import is_mcp_tool


class DataAgentToolConfigurationError(RuntimeError):
    """The configured MCP tool surface cannot build a usable DataAgent."""


def apply_tool_policy(tools: list[BaseTool], settings: DataAgentSettings) -> list[BaseTool]:
    """Keep the exact retrieval tool and drop prefixed duplicates.

    Raises:
        DataAgentToolConfigurationError: the required retrieval tool is missing
            or ambiguous. Failing the build is intentional: a DataAgent without
            retrieval would answer from the model instead of the data.
    """
    filtered: list[BaseTool] = []
    sqlrag_count = 0
    for tool in tools:
        if not is_mcp_tool(tool):
            filtered.append(tool)
            continue
        name = getattr(tool, "name", None)
        if isinstance(name, str) and name == settings.sqlrag_tool_name:
            sqlrag_count += 1
            filtered.append(tool)
            continue
        if isinstance(name, str) and name.endswith(f"_{settings.sqlrag_tool_name}"):
            continue
        filtered.append(tool)

    if settings.require_sqlrag_retrieve:
        if sqlrag_count == 0:
            raise DataAgentToolConfigurationError(f"DataAgent requires the exact MCP tool name {settings.sqlrag_tool_name!r}. Set tool_name_prefix=false on the MCP server exposing it and refresh the MCP tool cache.")
        if sqlrag_count > 1:
            raise DataAgentToolConfigurationError(f"DataAgent requires exactly one MCP tool named {settings.sqlrag_tool_name!r}. Disable duplicate unprefixed MCP servers before building the agent.")
    return filtered


def declared_business_tools() -> list[BaseTool]:
    """Tools bound by middleware rather than the explicit tool list.

    ``publish_intent_labels`` must be in the Layer-1 authorization candidates
    even though LangChain folds it in from ``QueryLabelsMiddleware.tools``.
    """
    return [publish_query_labels_tool]
