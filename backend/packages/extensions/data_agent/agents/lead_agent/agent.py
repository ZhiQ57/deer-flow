"""DataAgent graph assembly, owned by the business package.

This is a deliberate reimplementation of the DeerFlow lead-agent recipe, not a
fork of the harness. It calls the official model factory, tool loader,
authorization filter, middleware builder, HITL insertion, state-schema
normalizer and ``create_agent`` in the same order as ``assemble_lead_agent``.
The differences are the business surface:

* the model/tool/memory settings come from ``service_agents.data-agent``;
* skills and ``update_agent`` are absent (a system agent is not user-editable);
* ``QueryLabelsMiddleware`` is part of the chain and declares
  ``publish_intent_labels`` as a middleware tool;
* the DataAgent prompt layers are appended after the native prompt.

``build_data_agent`` is the only entry point the Gateway resolves. It follows
DeerFlow's ``build_*_agent`` naming so an operator can point a
``service_agents`` entry at this module without a Gateway import:

    provider: data_agent.agents.lead_agent.agent:build_data_agent

Direct SQL execution is not part of this graph. SQL retrieval and execution
arrive as MCP tools configured by the operator.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import Any

from langchain.agents import create_agent
from langchain_core.runnables import RunnableConfig

from data_agent.agents.lead_agent.harness_compat import (
    LeadAgentAssembly,
    _append_named_tools_without_conflicts,
    _append_project_document_tools_if_pinned,
    _authorize_model_name,
    _complete_assembly,
    _get_runtime_config,
    _insert_hitl_approval_middleware,
    _resolve_model_name,
    _resolve_runtime_option,
    _subagent_release_policy,
    build_middlewares,
)
from data_agent.agents.lead_agent.prompt import build_data_agent_prompt
from data_agent.agents.lead_agent.settings import DataAgentSettings
from data_agent.agents.lead_agent.toolset import apply_tool_policy, declared_business_tools
from data_agent.agents.middlewares.query_labels_middleware import QueryLabelsMiddleware
from data_agent.skills.prompt import build_service_capability_section
from data_agent.skills.public_skills import resolve_public_selection
from data_agent.skills.registry import load_service_skill_registry
from data_agent.skills.tool import build_service_skill_tool
from deerflow.agents.interaction_policy import resolve_run_interaction_policy
from deerflow.agents.lead_agent.prompt import apply_prompt_template, has_bash_tool
from deerflow.agents.middlewares.tool_declarations import (
    layer_one_outcome,
    narrow_declared_tools,
    verify_declared_tool_view,
)
from deerflow.agents.task_continuity.tools import append_task_continuity_tools
from deerflow.agents.thread_state import get_thread_state_schema, normalize_middleware_state_schemas
from deerflow.authz.tool_filter import apply_tool_authorization
from deerflow.config.app_config import AppConfig, get_app_config
from deerflow.config.memory_config import should_use_memory_tools
from deerflow.config.subagents_config import effective_subagent_concurrency, effective_total_subagents_per_run
from deerflow.models import create_chat_model
from deerflow.models.reasoning import resolve_reasoning_contract, resolve_reasoning_request
from deerflow.runtime.checkpoint_mode import (
    INTERNAL_CHECKPOINT_MODE_KEY,
    freeze_checkpoint_channel_mode,
    freeze_checkpoint_snapshot_frequency,
    frozen_checkpoint_channel_mode,
    inject_checkpoint_mode,
)
from deerflow.runtime.user_context import resolve_config_user_id
from deerflow.scheduler.runtime import SCHEDULER_CAPABILITY_CONTEXT_KEY, is_scheduler_capability
from deerflow.subagents.capacity import configured_subagent_max_running
from deerflow.tools.conversation import CONVERSATION_READER_CONTEXT_KEY
from deerflow.tracing import build_tracing_callbacks

logger = logging.getLogger(__name__)

# Match only the native standalone SOUL block; '<soul>' also occurs in prose.
_SOUL_BLOCK = re.compile(r"^<soul>\r?\n.*?^</soul>[ \t]*(?:\r?\n|$)", re.MULTILINE | re.DOTALL)


def _freeze_checkpoint_mode(config: RunnableConfig, app_config: AppConfig) -> str:
    """Apply the official process-wide checkpoint-mode rules.

    A client-supplied key is ignored until the mode is frozen; afterwards it
    must match, and ``freeze_checkpoint_channel_mode`` fails closed on mismatch.
    """
    frozen_mode = frozen_checkpoint_channel_mode()
    if frozen_mode is None:
        requested_mode = app_config.database.checkpoint_channel_mode
    else:
        requested_mode = (config.get("configurable", {}) or {}).get(
            INTERNAL_CHECKPOINT_MODE_KEY,
            app_config.database.checkpoint_channel_mode,
        )
    resolved = freeze_checkpoint_channel_mode(requested_mode)
    freeze_checkpoint_snapshot_frequency(app_config.database.checkpoint_delta.snapshot_frequency)
    inject_checkpoint_mode(config, resolved)
    return resolved


def _resolve_subagent_options(
    cfg: dict[str, Any],
    settings: DataAgentSettings,
    app_config: AppConfig,
) -> tuple[bool, int, int | None, int | None]:
    """Resolve delegation settings with the business switch as the ceiling.

    A request may turn delegation off but cannot turn it on when the operator
    disabled it in ``service_agents.data-agent.settings``.
    """
    execution_capacity = configured_subagent_max_running()
    requested_enabled = bool(cfg.get("subagent_enabled", False))
    enabled = bool(settings.subagent_enabled and requested_enabled)

    configured_concurrency = settings.max_concurrent_subagents if settings.max_concurrent_subagents is not None else cfg.get("max_concurrent_subagents")
    max_concurrent = effective_subagent_concurrency(
        configured_concurrency,
        app_config,
        execution_capacity=execution_capacity,
    )
    configured_total = settings.max_total_subagents if settings.max_total_subagents is not None else cfg.get("max_total_subagents")
    max_total = effective_total_subagents_per_run(configured_total, app_config)
    return enabled, max_concurrent, max_total, execution_capacity


def _resolve_scheduler_capability(config: RunnableConfig, cfg: dict[str, Any], interaction_policy: Any) -> Any:
    """Keep the live scheduler capability only when the mode still matches."""
    runtime_context = config.get("context")
    capability = runtime_context.get(SCHEDULER_CAPABILITY_CONTEXT_KEY) if isinstance(runtime_context, dict) else None
    if cfg.get("is_bootstrap") or cfg.get("is_subagent") or not is_scheduler_capability(capability) or capability.mode != interaction_policy.mode.value:
        return None
    return capability


def _append_memory_tools(tools: list[Any]) -> None:
    # Lazy import: the memory package imports config and storage on first use.
    from deerflow.agents.memory.tools import get_memory_tools

    _append_named_tools_without_conflicts(tools, get_memory_tools(), kind="Memory")


def build_data_agent(
    config: RunnableConfig,
    *,
    settings: Mapping[str, Any] | DataAgentSettings,
    app_config: AppConfig | None = None,
) -> LeadAgentAssembly:
    """Build the DataAgent graph from one ``service_agents`` entry.

    This is the provider entry named in ``config.yaml``. The Gateway passes the
    entry's raw ``settings`` mapping; validation happens here so the Gateway
    stays independent of business settings.

    Runs synchronously inside the Gateway assembly worker thread. The caller
    (the run worker or the checkpoint state accessor) unwraps ``.graph``.
    """
    resolved_settings = settings if isinstance(settings, DataAgentSettings) else DataAgentSettings.model_validate(dict(settings))
    return _assemble_data_agent(config, settings=resolved_settings, app_config=app_config)


def _assemble_data_agent(config: RunnableConfig, *, settings: DataAgentSettings, app_config: AppConfig | None = None) -> LeadAgentAssembly:
    """Assemble the graph after settings validation."""
    resolved_app_config = app_config if isinstance(app_config, AppConfig) else get_app_config()
    cfg = _get_runtime_config(config)
    resolved_user_id = resolve_config_user_id(config)
    interaction_policy = resolve_run_interaction_policy(config)
    mode = _freeze_checkpoint_mode(config, resolved_app_config)

    # Skills: public skills keep the stock discoverable surface; private
    # service skills live in process memory and reach the conversation only
    # through ``load_service_skill``. The capability index below carries names
    # and trigger hints, never private bodies.
    skill_config = settings.skill_config
    public_available, public_names = resolve_public_selection(skill_config, resolved_app_config)
    service_registry = load_service_skill_registry(
        resolved_app_config.skills.get_skills_path(),
        settings.service_skill,
    )
    selected_service_skills = service_registry.select(skill_config.private) if skill_config.enabled else ()
    service_skill_tool = (
        build_service_skill_tool(
            service_registry,
            allowed={skill.name for skill in selected_service_skills},
            max_chars=skill_config.max_skill_chars,
            max_skills=skill_config.max_skills_per_call,
        )
        if selected_service_skills
        else None
    )

    # Model policy: a request model wins over the configured default, and
    # ``default_model: all`` means "no per-agent pin — use the global default".
    # An explicit selection must be honored exactly (official parity): silently
    # substituting a different model would run a model the user did not choose.
    requested_model_name: str | None = cfg.get("model_name") or cfg.get("model") or settings.default_model
    explicit_selection = cfg.get("model_selection_requested")
    if explicit_selection is not None:
        from deerflow.models.selection import authorize_selected_model

        if not isinstance(explicit_selection, str) or explicit_selection != requested_model_name:
            raise ValueError("An explicit model selection must carry the same model_name.")
        model_name = _resolve_model_name(explicit_selection, app_config=resolved_app_config)
        if explicit_selection != model_name:
            raise ValueError("The explicitly selected model is not configured.")
        authorize_selected_model(model_name, context=cfg, app_config=resolved_app_config)
    else:
        model_name = _resolve_model_name(requested_model_name, app_config=resolved_app_config)
        model_name = _authorize_model_name(model_name, context=cfg, app_config=resolved_app_config)
    model_config = resolved_app_config.get_model_config(model_name)
    if model_config is None:
        raise ValueError(f"DataAgent model {model_name!r} is not configured")

    thinking_enabled = bool(_resolve_runtime_option(cfg, "thinking_enabled", settings.thinking_enabled, True))
    reasoning_effort = _resolve_runtime_option(cfg, "reasoning_effort", settings.reasoning_effort, None)
    reasoning_contract = resolve_reasoning_contract(model_config)
    resolved_reasoning = resolve_reasoning_request(reasoning_contract, thinking_enabled=thinking_enabled, reasoning_effort=reasoning_effort)
    thinking_enabled = resolved_reasoning.thinking_enabled
    if reasoning_contract.source == "contract":
        reasoning_effort = resolved_reasoning.reasoning_effort

    subagent_enabled, max_concurrent_subagents, max_total_subagents, subagent_execution_capacity = _resolve_subagent_options(cfg, settings, resolved_app_config)
    config.setdefault("configurable", {})["subagent_enabled"] = subagent_enabled
    if isinstance(config.get("context"), dict):
        config["context"]["subagent_enabled"] = subagent_enabled

    memory_enabled = settings.memory_enabled
    scheduler_capability = _resolve_scheduler_capability(config, cfg, interaction_policy)

    logger.info(
        "Create DataAgent -> model=%s thinking=%s reasoning=%s subagents=%s memory=%s access=%s",
        model_name,
        thinking_enabled,
        reasoning_effort,
        subagent_enabled,
        memory_enabled,
        cfg.get("system_agent_access_name"),
    )

    config.setdefault("metadata", {}).update(
        {
            "agent_name": "data-agent",
            "system_agent_access_name": cfg.get("system_agent_access_name"),
            "model_name": model_name,
            "thinking_enabled": thinking_enabled,
            "reasoning_effort": reasoning_effort,
            "is_plan_mode": cfg.get("is_plan_mode", False),
            "subagent_enabled": subagent_enabled,
            "tool_groups": settings.tool_groups,
            "mcp_plugins": settings.mcp_plugins,
            "available_skills": sorted(public_names) if public_names else None,
            "service_skills": [{"name": skill.name, "version": skill.version} for skill in selected_service_skills],
            "allowed_subagents": None,
            "memory_enabled": memory_enabled,
        }
    )

    # Root-level tracing, exactly as the official assembler does: nested model
    # attachments would duplicate spans and drop langfuse session/user keys.
    tracing_callbacks = build_tracing_callbacks()
    if tracing_callbacks:
        existing = config.get("callbacks") or []
        if not isinstance(existing, list):
            existing = list(existing)
        config["callbacks"] = [*existing, *tracing_callbacks]

    chat_model = create_chat_model(
        name=model_name,
        thinking_enabled=thinking_enabled,
        reasoning_effort=reasoning_effort,
        app_config=resolved_app_config,
        attach_tracing=False,
        model_overrides=settings.model_settings,
    )

    from deerflow.tools import get_available_tools

    raw_tools = get_available_tools(
        model_name=model_name,
        groups=settings.tool_groups,
        mcp_plugins=settings.mcp_plugins,
        subagent_enabled=subagent_enabled,
        include_conversation_reader=callable(cfg.get(CONVERSATION_READER_CONTEXT_KEY)) and not bool(cfg.get("is_subagent")),
        **({"scheduler_capability": scheduler_capability} if scheduler_capability is not None else {}),
        app_config=resolved_app_config,
        chat_model=chat_model,
    )
    # The business tool policy validates the exact sqlrag_retrieve contract.
    raw_tools = apply_tool_policy(raw_tools, settings)
    if service_skill_tool is not None:
        if any(getattr(tool, "name", None) == service_skill_tool.name for tool in raw_tools):
            raise ValueError(
                f"DataAgent tool name {service_skill_tool.name!r} is already registered. "
                "Rename the conflicting MCP tool or disable this private skill."
            )
        raw_tools.append(service_skill_tool)
    # A stray MCP tool with our reserved name must not shadow the declared one.
    business_tools = declared_business_tools()
    business_names = {tool.name for tool in business_tools}
    configured_tools = [tool for tool in raw_tools if tool.name not in interaction_policy.disabled_tool_names and tool.name not in business_names]

    authorization_candidates = [*configured_tools]
    _append_named_tools_without_conflicts(authorization_candidates, business_tools, kind="DataAgent")
    if memory_enabled and should_use_memory_tools(resolved_app_config.memory):
        _append_memory_tools(authorization_candidates)
    _append_project_document_tools_if_pinned(authorization_candidates, cfg)
    append_task_continuity_tools(authorization_candidates, resolved_app_config)

    configured_tool_ids = {id(tool) for tool in configured_tools}
    business_tool_ids = {id(tool) for tool in business_tools}
    authorized_tools, authz_provider = apply_tool_authorization(
        authorization_candidates,
        context=cfg,
        app_config=resolved_app_config,
    )
    layer_one = layer_one_outcome(authorization_candidates, authorized_tools)
    configured_tools = [tool for tool in authorized_tools if id(tool) in configured_tool_ids]
    # Middleware-declared tools are bound by QueryLabelsMiddleware, never by
    # create_agent's explicit list, or they would be registered twice.
    late_tools = [tool for tool in authorized_tools if id(tool) not in configured_tool_ids and id(tool) not in business_tool_ids]

    from deerflow.tools.builtins.tool_search import assemble_deferred_tools, build_mcp_routing_middleware, get_mcp_routing_hints_prompt_section

    final_tools, setup = assemble_deferred_tools(configured_tools, enabled=resolved_app_config.tool_search.enabled)
    final_tools.extend(late_tools)
    mcp_routing_middleware = build_mcp_routing_middleware(
        final_tools,
        setup,
        top_k=resolved_app_config.tool_search.auto_promote_top_k,
    )
    mcp_routing_hints_section = get_mcp_routing_hints_prompt_section(authorized_tools, deferred_names=setup.deferred_names)

    middlewares = build_middlewares(
        config,
        model_name=model_name,
        agent_name="data-agent",
        custom_middlewares=[QueryLabelsMiddleware()],
        available_skills=public_available,
        memory_enabled=memory_enabled,
        # Never replace the thread's skill projection with an empty set.
        owns_agent_skill_projection=False,
        app_config=resolved_app_config,
        deferred_setup=setup,
        mcp_routing_middleware=mcp_routing_middleware,
        user_id=resolved_user_id,
        authorization_provider=authz_provider,
        subagent_execution_capacity=subagent_execution_capacity,
    )
    middlewares, declared_authorized = narrow_declared_tools(
        middlewares,
        outcome=layer_one,
        context=cfg,
        app_config=resolved_app_config,
        authorization_provider=authz_provider,
    )
    _insert_hitl_approval_middleware(
        middlewares,
        final_tools,
        resolved_app_config,
        supports_resume=not (config.get("context") or {}).get("_hitl_disabled_resume_escape", False),
        model_name=model_name,
    )

    system_prompt = apply_prompt_template(
        subagent_enabled=subagent_enabled,
        max_concurrent_subagents=max_concurrent_subagents,
        max_total_subagents=max_total_subagents,
        agent_name=None,
        available_skills=public_available,
        app_config=resolved_app_config,
        deferred_names=setup.deferred_names,
        mcp_routing_hints_section=mcp_routing_hints_section,
        user_id=resolved_user_id,
        skill_names=public_names,
        allowed_subagents=None,
        subagent_execution_capacity=subagent_execution_capacity,
        interaction_policy=interaction_policy,
        memory_enabled=memory_enabled,
        bash_available=has_bash_tool(authorized_tools),
    )
    # The default agent may have a global SOUL.md; DataAgent owns its persona.
    native_prompt = _SOUL_BLOCK.sub("", system_prompt, count=1).rstrip()
    system_prompt = f"{native_prompt}\n\n{build_data_agent_prompt()}"
    capability_section = build_service_capability_section(selected_service_skills)
    if capability_section:
        system_prompt = f"{system_prompt}\n\n{capability_section}"

    bound_middlewares = normalize_middleware_state_schemas(middlewares, mode)
    verify_declared_tool_view(bound_middlewares, authorized_names=declared_authorized)
    graph = create_agent(
        model=chat_model,
        tools=final_tools,
        middleware=bound_middlewares,
        system_prompt=system_prompt,
        state_schema=get_thread_state_schema(mode),
        context_schema=dict,
    )

    return _complete_assembly(
        config=config,
        graph=graph,
        namespace="deerflow",
        agent_name="data-agent",
        requested_model=requested_model_name,
        effective_model=model_name,
        model_config=model_config,
        model_overrides=settings.model_settings,
        thinking_enabled=thinking_enabled,
        reasoning_effort=reasoning_effort,
        rendered_base_prompt=system_prompt,
        tools=final_tools,
        middlewares=middlewares,
        deferred_names=setup.deferred_names,
        enabled_skills=list(public_names),
        effective_policies={
            "bootstrap": False,
            "non_interactive": not interaction_policy.allows_clarification,
            "plan_mode": cfg.get("is_plan_mode", False),
            "subagents": _subagent_release_policy(
                resolved_app_config,
                enabled=subagent_enabled,
                max_concurrent=max_concurrent_subagents,
                max_total=max_total_subagents,
                allowed_subagents=None,
            ),
            "deferred_tools": {
                "enabled": resolved_app_config.tool_search.enabled,
                "catalog_hash": setup.catalog_hash,
            },
            "deferred_skills": bool(public_names),
        },
    )
