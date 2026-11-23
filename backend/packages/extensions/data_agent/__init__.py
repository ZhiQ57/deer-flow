"""DataAgent 业务组件与扩展入口。"""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS = {
    "DataAgentComponents": "data_agent.extension",
    "DataAgentServiceAbilityContribution": "data_agent.extension",
    "install": "data_agent.extension",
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
