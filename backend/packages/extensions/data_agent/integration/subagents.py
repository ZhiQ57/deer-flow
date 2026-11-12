"""Local delegation defaults and native registry reuse.

The exact local registry diff only reformatted the native allowlist logic;
there is no DataAgent subagent registration to replay. Definitions continue to
come from the host registry and operator custom_agents configuration.
"""

from __future__ import annotations

from deerflow.subagents.registry import get_available_subagent_names, get_subagent_names

__all__ = ["effective_subagent_enabled", "get_available_subagent_names", "get_subagent_names"]


def effective_subagent_enabled(requested: object, allowed_subagents: list[str] | None) -> bool:
    """Preserve the local Lead/client rule, including its forced-on allowlist.

    None defers to the request. An explicit empty list disables delegation.
    A nonempty list enables delegation even when the request flag is false.
    This value controls assembly; native execution must still receive and
    enforce the same server-resolved allowlist.
    """
    if allowed_subagents is not None:
        requested = bool(allowed_subagents)
    return bool(requested and allowed_subagents != [])
