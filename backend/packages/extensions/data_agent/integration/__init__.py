"""Explicit adapters for DataAgent behavior formerly embedded in native modules.

Importing this package installs no hooks and changes no harness globals. Host
assemblers, config loaders, ledger capture, journals and run stores must call
these adapters at their documented boundaries. Exports load lazily so reading
one config or metadata helper does not eagerly load the agent/tool graph.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS = {
    "DataAgentConfig": ".config",
    "DataAgentExtensionsConfig": ".config",
    "DataAgentMcpServerConfig": ".config",
    "DataAgentToolProgressConfig": ".config",
    "DataAgentThreadState": ".state",
    "get_data_agent_thread_state_schema": ".state",
    "DataAgentToolProgressMiddleware": ".progress",
    "build_tool_progress_middleware": ".progress",
    "read_human_input_response": ".human_input",
    "read_delegation_result_metadata": ".delegation_ledger",
    "read_legacy_sql_stage_error": ".delegation_ledger",
    "resolve_lead_service_ability": ".assembly",
    "resolve_client_service_ability": ".assembly",
    "resolve_middleware_service_ability": ".assembly",
    "apply_lead_service_context": ".assembly",
    "apply_client_service_context": ".assembly",
    "client_service_cache_key": ".assembly",
    "prepare_service_tools": ".assembly",
    "validate_authorized_service_tools": ".assembly",
    "insert_service_middlewares": ".assembly",
    "prompt_skill_names": ".assembly",
    "effective_subagent_enabled": ".subagents",
    "should_persist_human_input_message": ".journal",
    "with_intent_approval_source": ".journal",
    "TokenUsageAggregation": ".token_usage",
    "aggregate_token_usage_rows": ".token_usage",
    "select_token_usage_runs": ".token_usage",
    "builtin_business_tools": ".tools",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str) -> Any:
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(module, __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
