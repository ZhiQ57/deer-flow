"""DataAgent 业务包。

装配入口是 ``data_agent.agents.lead_agent.agent:build_data_agent``，由 Gateway
按 ``config.yaml`` 的 ``service_agents`` 配置在运行期按函数路径加载。旧
``service_ability`` 与中间件追加实现已删除，不再保留兼容层。
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS = {
    "DataAgentSettings": "data_agent.agents.lead_agent.settings",
    "build_data_agent": "data_agent.agents.lead_agent.agent",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str) -> Any:
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(module), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
