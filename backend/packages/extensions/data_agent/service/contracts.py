"""通用业务能力合同：状态类型、合并器和适配器协议。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, TypedDict

from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool

__all__ = ["ServiceAbilityAdapter", "ServiceState", "StateMerger"]


class ServiceState(TypedDict, total=False):
    """通用业务状态。"""

    service_name: str
    version: str | int


type StateMerger = Callable[[ServiceState | None, ServiceState], ServiceState | None]


class ServiceAbilityAdapter(Protocol):
    """业务能力适配器协议。"""

    name: str

    def filter_tools(self, tools: list[BaseTool]) -> list[BaseTool]:
        """过滤业务不允许使用的工具。"""
        ...

    def build_tools(self) -> list[BaseTool]:
        """构建业务工具。"""
        ...

    def build_middlewares(self) -> list[AgentMiddleware]:
        """构建业务中间件。"""
        ...

    def public_metadata(self) -> dict[str, Any]:
        """构建可暴露给前端的脱敏 metadata。"""
        ...
