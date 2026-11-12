"""Callable extraction of DataAgent's Lead/client assembly differences.

These helpers describe explicit composition steps. They do not replace the
LeadAgent or DeerFlowClient, and the native extension observer API does not
currently expose all of these steps. The host must invoke them at the lifecycle
boundaries named in their docstrings, before graph/deferred-tool construction.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from deerflow.config.agents_config import validate_agent_name
from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool

from data_agent.service.contracts import ServiceAbilityAdapter
from data_agent.service.registry import resolve_nested_service_ability_safely, resolve_service_ability_safely

from .subagents import effective_subagent_enabled


def resolve_lead_service_ability(agent_config: Any | None) -> ServiceAbilityAdapter | None:
    """Resolve the already-loaded nested capability once for Lead assembly."""
    return resolve_nested_service_ability_safely(agent_config)


def resolve_client_service_ability(agent_config: Any | None) -> ServiceAbilityAdapter | None:
    """Preserve the embedded client's legacy resolver and unknown-name behavior."""
    raw = getattr(agent_config, "service_ability", None) if agent_config is not None else None
    return resolve_service_ability_safely(raw)


def resolve_middleware_service_ability(
    runtime_options: Mapping[str, Any],
    *,
    service_ability: ServiceAbilityAdapter | None = None,
    user_id: str | None = None,
    load_agent_config: Callable[..., Any],
) -> ServiceAbilityAdapter | None:
    """Preserve build_middlewares' fallback, using a host-supplied config loader.

    Pass merged runtime options and a loader that preserves service_ability.
    With an adapter already resolved, no second config read occurs. Bootstrap
    and unnamed runs do not load a named business definition.
    """
    agent_name = validate_agent_name(runtime_options.get("agent_name"))
    if service_ability is None and not runtime_options.get("is_bootstrap", False) and agent_name:
        agent_config = load_agent_config(agent_name, user_id=user_id) if user_id is not None else load_agent_config(agent_name)
        return resolve_nested_service_ability_safely(agent_config if agent_config else None)
    return service_ability


def _sql_subagent_allowed(service_ability: ServiceAbilityAdapter | None, allowed_subagents: list[str] | None) -> bool:
    return bool(service_ability is not None and allowed_subagents is not None and service_ability.config.sql_subagent_name in allowed_subagents)


def _publish_service_context(
    config: dict[str, Any],
    service_ability: ServiceAbilityAdapter,
    allowed_subagents: list[str] | None,
) -> None:
    context = config.setdefault("context", {})
    if isinstance(context, dict):
        context["data_query_service_ability"] = service_ability.public_metadata()
        context["data_query_sql_subagent_allowed"] = _sql_subagent_allowed(service_ability, allowed_subagents)


def apply_lead_service_context(
    config: dict[str, Any],
    *,
    service_ability: ServiceAbilityAdapter | None,
    allowed_subagents: list[str] | None,
    requested_subagent_enabled: object,
) -> bool:
    """Apply the local runtime/trace delta before Lead assembles its tool list.

    The caller supplies the server-resolved allowlist, and still writes native
    metadata such as allowed_subagents itself. Only public_metadata enters the
    run context; capability configuration and DSN references stay server-side.
    """
    enabled = effective_subagent_enabled(requested_subagent_enabled, allowed_subagents)
    config.setdefault("configurable", {})["subagent_enabled"] = enabled
    context = config.get("context")
    if isinstance(context, dict):
        context["subagent_enabled"] = enabled
    config.setdefault("metadata", {})["service_ability"] = service_ability.public_metadata() if service_ability is not None else None
    if service_ability is not None:
        _publish_service_context(config, service_ability, allowed_subagents)
    return enabled


def apply_client_service_context(
    config: dict[str, Any],
    runtime_options: dict[str, Any],
    *,
    service_ability: ServiceAbilityAdapter | None,
    allowed_subagents: list[str] | None,
) -> bool:
    """Publish client metadata on every call, including cached-graph reuse.

    runtime_options is the client's merged cfg, before it calculates the graph
    cache key. None keeps the native unrestricted metadata key absent on a new
    config. The host still passes allowed_subagents to its prompt renderer.
    """
    metadata = config.setdefault("metadata", {})
    if allowed_subagents is not None:
        metadata["allowed_subagents"] = list(allowed_subagents)
    enabled = effective_subagent_enabled(runtime_options.get("subagent_enabled", False), allowed_subagents)
    runtime_options["subagent_enabled"] = enabled
    context = config.setdefault("context", {})
    if isinstance(context, dict):
        context["subagent_enabled"] = enabled
        if service_ability is not None:
            _publish_service_context(config, service_ability, allowed_subagents)
    return enabled


def client_service_cache_key(
    service_ability: ServiceAbilityAdapter | None,
    allowed_subagents: list[str] | None,
) -> tuple[str | None, frozenset[str] | None]:
    """Return the two local additions to the native client's graph cache key.

    Keep this server-side: the serialized effective config includes secret
    references that are deliberately absent from public_metadata. Retain the
    host's user, auth identity, skills and checkpoint cache dimensions as well.
    """
    capability_config = service_ability.config.model_dump(mode="json") if service_ability is not None else None
    return (
        json.dumps(capability_config, ensure_ascii=False, sort_keys=True, default=str) if capability_config is not None else None,
        frozenset(allowed_subagents) if allowed_subagents is not None else None,
    )


def prepare_service_tools(tools: list[BaseTool], service_ability: ServiceAbilityAdapter | None) -> list[BaseTool]:
    """Filter raw tools and append business tools BEFORE host authorization."""
    if service_ability is None:
        return list(tools)
    return [*service_ability.filter_tools(tools), *service_ability.build_tools()]


def validate_authorized_service_tools(tools: list[BaseTool], service_ability: ServiceAbilityAdapter | None) -> list[BaseTool]:
    """Revalidate configured tools AFTER authorization and BEFORE deferral.

    Call on the configured subset, before the host reattaches its late tools.
    If the sole sqlrag_retrieve MCP tool was denied, the service adapter raises
    rather than silently building a retrieval-free DataAgent graph.
    """
    return service_ability.filter_tools(tools) if service_ability is not None else list(tools)


def insert_service_middlewares(
    middlewares: Sequence[AgentMiddleware],
    service_ability: ServiceAbilityAdapter | None,
) -> list[AgentMiddleware]:
    """Insert after custom/configured middleware and before terminal guards.

    Invoke before compose_with_extensions, schema normalization and assembly
    descriptor capture, so the descriptor and graph use identical instances.
    Ordinary isolated extension contributions cannot replace this fail-closed
    business path: on failure those wrappers may continue the tool handler.
    """
    result = list(middlewares)
    if service_ability is None:
        return result
    from deerflow.agents.middlewares.terminal_response_middleware import TerminalResponseMiddleware

    index = next((index for index, item in enumerate(result) if isinstance(item, TerminalResponseMiddleware)), None)
    if index is None:
        raise ValueError("DataAgent middleware insertion requires the native terminal-response guard slot")
    result[index:index] = service_ability.build_middlewares()
    return result


def prompt_skill_names(skill_names: list[str], *, skill_search_enabled: bool) -> list[str] | None:
    """Retain an empty deferred discovery index instead of expanding all skills."""
    return skill_names if skill_search_enabled else None
