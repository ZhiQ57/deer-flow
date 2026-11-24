"""Gateway assembly dispatcher with a single local business seam.

┌──────────────────────────────────────────────────────────────────────────┐
│ LOCAL BUSINESS SEAM — service agents                                    │
│                                                                          │
│ Upstream DeerFlow has no ``service_agents`` concept. This file and        │
│ ``app/gateway/system_agents/`` are local. When syncing from upstream,     │
│ keep this dispatcher (or re-apply this file verbatim) and keep the two    │
│ marked blocks below. Business logic belongs in the provider named by      │
│ ``service_agents`` in ``config.yaml``. The provider is a plain callable   │
│ resolved at runtime, so adding another service agent is a config-only     │
│ change and the Gateway holds no static import of a business package.      │
│                                                                          │
│ Every other caller — default lead agent, private agents, bootstrap,      │
│ subagents — falls through to the untouched ``assemble_lead_agent``.       │
└──────────────────────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.gateway.system_agents.providers import load_system_agent_provider
from app.gateway.system_agents.registry import (
    SystemAgentConfigurationError,
    is_system_agent_access_name,
    resolve_system_agent_definition,
)
from deerflow.agents.lead_agent.agent import LeadAgentAssembly, assemble_lead_agent
from deerflow.config.app_config import AppConfig, get_app_config

logger = logging.getLogger(__name__)


def _merged_options(config: Mapping[str, Any]) -> dict[str, Any]:
    """Match the lead assembler: runtime context overrides configurable."""
    options = dict(config.get("configurable", {}) or {})
    context = config.get("context", {}) or {}
    if isinstance(context, Mapping):
        options.update(context)
    return options


def assemble_gateway_agent(config: RunnableConfig, *, app_config: AppConfig | None = None) -> LeadAgentAssembly:
    """Route a system-agent alias to its provider, else use the lead assembler.

    Called off the event loop by the run worker and on the request path by the
    checkpoint state accessor. It must stay cheap for ordinary agents: the
    registry parse happens only when an agent name is present.

    Raises:
        SystemAgentConfigurationError: the alias names an enabled system agent
            whose provider or settings are broken. Failing the build is
            intentional; silently falling back would run the wrong agent.
    """
    options = _merged_options(config)

    # ─── LOCAL BUSINESS SEAM: system-agent dispatch (start) ────────────────
    # Bootstrap and subagent runs are official harness flows and never a
    # system agent, even if they inherit an agent_name.
    if not options.get("is_bootstrap") and not options.get("is_subagent"):
        access_name = options.get("agent_name")
        if isinstance(access_name, str) and access_name:
            resolved_app_config = app_config
            if not isinstance(resolved_app_config, AppConfig):
                candidate = options.get("app_config")
                resolved_app_config = candidate if isinstance(candidate, AppConfig) else get_app_config()
            definition = resolve_system_agent_definition(access_name, resolved_app_config)
            if definition is not None:
                if not is_system_agent_access_name(access_name, resolved_app_config):
                    # A bare configured name is reserved for the administrator.
                    # Admission rejects it; this guards internal paths that
                    # skip admission.
                    raise SystemAgentConfigurationError(f"System agent {definition.name!r} must be addressed by a granted access name")
                if not definition.enabled:
                    raise SystemAgentConfigurationError(f"System agent {definition.name!r} is disabled")
                provider = load_system_agent_provider(definition)
                try:
                    return provider(config, settings=dict(definition.settings), app_config=resolved_app_config)
                except SystemAgentConfigurationError:
                    raise
                except Exception as exc:  # noqa: BLE001 — operator code, report the build failure
                    raise SystemAgentConfigurationError(f"System agent {definition.name!r} provider {definition.provider_path!r} failed to build: {exc}") from exc
    # ─── LOCAL BUSINESS SEAM: system-agent dispatch (end) ──────────────────

    return assemble_lead_agent(config, app_config=app_config)
