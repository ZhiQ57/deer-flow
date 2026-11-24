"""System-owned agents: DB grants, per-user access names, and provider dispatch.

Local business infrastructure. The upstream harness knows nothing about this
package; ``app.gateway.agent_factory`` is the only production entry point.

The table is declared on a private ``MetaData`` and created by the Gateway at
startup (``ensure_system_agent_schema``), matching the persistence guide's
"an extension owns its schema" rule. Keeping it out of
``deerflow.persistence.models`` means Alembic never sees the table and an
upstream sync never has to merge a harness model for it.
"""

from app.gateway.system_agents.registry import (
    SystemAgentConfigurationError,
    SystemAgentDefinition,
    generate_access_name,
    is_reserved_system_agent_name,
    is_system_agent_access_name,
    load_system_agent_definitions,
    resolve_system_agent_definition,
)

__all__ = [
    "SystemAgentConfigurationError",
    "SystemAgentDefinition",
    "generate_access_name",
    "is_reserved_system_agent_name",
    "is_system_agent_access_name",
    "load_system_agent_definitions",
    "resolve_system_agent_definition",
]
