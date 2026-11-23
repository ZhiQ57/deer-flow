"""DataAgent 业务能力适配器。"""

from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool

from data_agent.service.service_config import DataAgentServiceAbilityConfig
from deerflow.tools.mcp_metadata import is_mcp_tool

__all__ = ["DataAgentServiceAbility"]

# DataAgent 只接受名称严格等于该值的 MCP 检索工具；服务端配置需关闭名前缀。
SQLRAG_RETRIEVE_TOOL_NAME = "sqlrag_retrieve"


class DataAgentServiceAbility:
    """DataAgent 查询闭环的正式 service ability 实现。"""

    name = "data-agent"

    def __init__(self, config: DataAgentServiceAbilityConfig) -> None:
        """初始化 DataAgent 能力适配器。

        Args:
            config: 已通过 Pydantic 合同校验的能力配置。
        """
        self.config = config

    def build_tools(self) -> list[BaseTool]:
        """返回 DataAgent 当前阶段允许的业务工具。"""
        # 延迟导入：避免 service 包初始化时加载 agent/tool 层。
        from data_agent.tools.query_labels_tool import publish_query_labels_tool

        return [publish_query_labels_tool]

    def filter_tools(self, tools: list[BaseTool]) -> list[BaseTool]:
        """收敛 DataAgent 的 SQLRAG MCP 工具面。

        Args:
            tools: DeerFlow 已加载的基础、MCP 和社区工具。

        Returns:
            保留唯一的 ``sqlrag_retrieve`` 和其他可用工具。

        Raises:
            RuntimeError: 名称严格等于 ``sqlrag_retrieve`` 的 MCP 工具不是唯一一个。
        """
        filtered: list[BaseTool] = []
        sqlrag_count = 0
        for tool in tools:
            if not is_mcp_tool(tool):
                filtered.append(tool)
                continue
            if isinstance(tool.name, str) and tool.name == SQLRAG_RETRIEVE_TOOL_NAME:
                sqlrag_count += 1
                filtered.append(tool)
                continue
            if tool.name.endswith(f"_{SQLRAG_RETRIEVE_TOOL_NAME}"):
                continue
            filtered.append(tool)
        if sqlrag_count == 0:
            raise RuntimeError("DataAgent requires the exact MCP tool name 'sqlrag_retrieve'. Set tool_name_prefix=false for the MCP server exposing this tool and refresh the MCP tool cache.")
        if sqlrag_count > 1:
            raise RuntimeError("DataAgent requires exactly one MCP tool named 'sqlrag_retrieve'. Disable duplicate unprefixed MCP servers before building the agent.")
        return filtered

    def build_middlewares(self) -> list[AgentMiddleware]:
        """返回 DataAgent 当前阶段的业务 middleware。"""
        # 延迟导入：避免 service 包初始化时加载中间件层。
        from data_agent.agents.middlewares.query_labels_middleware import QueryLabelsMiddleware

        # 业务 middleware 只挂在 DataAgent 适配器，默认 lead-agent 不受影响。
        return [QueryLabelsMiddleware()]

    def public_metadata(self) -> dict[str, Any]:
        """返回能力的脱敏前端/运行 metadata。"""
        return self.config.public_metadata()
