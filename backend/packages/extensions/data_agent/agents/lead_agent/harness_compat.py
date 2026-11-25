"""The one place that reaches into official harness private symbols.

``data_agent`` reuses DeerFlow's assembly recipe instead of copying it. Some
of that recipe is private (leading underscore). Keeping every such import in
this module means an upstream rename breaks one small file with a clear test
failure, instead of scattering private coupling across the business code.

Public symbols are imported directly where they are used; this layer is only
for symbols the harness does not expose as API yet.
"""

from __future__ import annotations

from deerflow.agents.lead_agent.agent import (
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

# Native prompt sections are rendered in ``prompt.py``. The builders are private
# in the harness, so every one of them is imported here as well: an upstream
# rename breaks this file instead of the business prompt template.
from deerflow.agents.lead_agent.prompt import (
    _build_acp_section,
    _build_custom_mounts_section,
    _build_memory_tool_section,
    _build_subagent_section,
)

__all__ = [
    "LeadAgentAssembly",
    "_append_named_tools_without_conflicts",
    "_append_project_document_tools_if_pinned",
    "_authorize_model_name",
    "_build_acp_section",
    "_build_custom_mounts_section",
    "_build_memory_tool_section",
    "_build_subagent_section",
    "_complete_assembly",
    "_get_runtime_config",
    "_insert_hitl_approval_middleware",
    "_resolve_model_name",
    "_resolve_runtime_option",
    "_subagent_release_policy",
    "build_middlewares",
]
