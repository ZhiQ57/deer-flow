"""Select DataAgent business middleware while retaining the upstream assembler."""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig

from app.gateway.service_ability import load_agent_service_ability
from deerflow.agents.lead_agent.agent import LeadAgentAssembly, assemble_lead_agent
from deerflow.config.agents_config import load_agent_config, validate_agent_name
from deerflow.config.app_config import AppConfig, get_app_config
from deerflow.config.extensions_config import ConfiguredMiddlewareSpec
from deerflow.runtime.user_context import resolve_config_user_id

_DATA_AGENT_MIDDLEWARE = "data_agent.middlewares.runtime_middleware:DataAgentRuntimeMiddleware"


def assemble_gateway_agent(config: RunnableConfig, *, app_config: AppConfig | None = None) -> LeadAgentAssembly:
    """Add business behavior only when the selected agent definition enables it.

    The runtime worker calls factories off the event loop. Agent/config reads
    and package-resource loading stay within that synchronous build boundary.
    A per-build config copy keeps other agents and concurrent runs unaffected.
    """
    options = dict(config.get("configurable", {}) or {})
    context = config.get("context", {}) or {}
    if isinstance(context, dict):
        options.update(context)
    agent_name = validate_agent_name(options.get("agent_name"))
    if agent_name != "data-agent" or options.get("is_bootstrap") or options.get("is_subagent"):
        return assemble_lead_agent(config, app_config=app_config)

    user_id = resolve_config_user_id(config)
    agent_config = load_agent_config(agent_name, user_id=user_id)
    ability = load_agent_service_ability(agent_config, user_id=user_id)
    if ability is None:
        # An ordinary private agent may shadow the legacy shared definition.
        return assemble_lead_agent(config, app_config=app_config)

    resolved_app_config = app_config or options.get("app_config")
    if not isinstance(resolved_app_config, AppConfig):
        resolved_app_config = get_app_config()
    middleware = ConfiguredMiddlewareSpec(
        class_path=_DATA_AGENT_MIDDLEWARE,
        kwargs={"service_ability": ability.config.model_dump(mode="json")},
        apply_to="lead",
    )
    extensions = resolved_app_config.extensions.model_copy(
        update={"middlewares": [*resolved_app_config.extensions.middlewares, middleware]},
    )
    scoped_config = resolved_app_config.model_copy(update={"extensions": extensions})
    return assemble_lead_agent(config, app_config=scoped_config)
