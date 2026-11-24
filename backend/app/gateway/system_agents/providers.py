"""Resolve a system agent's assembly provider.

The provider is operator-controlled code named in ``config.yaml``. It is a
plain callable (``module:function``) that receives the entry's settings mapping
and the resolved app config; the Gateway never imports a business package. This
keeps adding a second service agent a config-only change.

No cache: resolving a module attribute is cheap, and a fresh call per
assembly means a ``config.yaml`` edit can never serve stale settings.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.gateway.system_agents.registry import (
    SystemAgentConfigurationError,
    SystemAgentDefinition,
)
from deerflow.reflection.resolvers import resolve_variable


def load_system_agent_provider(definition: SystemAgentDefinition) -> Callable[..., Any]:
    """Return the callable named by *definition.provider_path*.

    Raises:
        SystemAgentConfigurationError: the path is wrong or does not resolve to
            a callable.
    """
    try:
        provider = resolve_variable(definition.provider_path)
    except (ImportError, ValueError) as exc:
        raise SystemAgentConfigurationError(f"System agent {definition.name!r} provider {definition.provider_path!r} could not be loaded: {exc}") from exc
    if not callable(provider):
        raise SystemAgentConfigurationError(f"System agent {definition.name!r} provider {definition.provider_path!r} is not callable")
    return provider
