"""Run-admission authorization for system agents.

This is the fail-closed gate for every run entry point (HTTP, IM channels,
scheduler, extension launchers) because all of them call ``start_run``.

Design constraints:

* Authorization reads the **authenticated** principal from the run context
  after ``inject_authenticated_user_context`` has stamped it. It never trusts
  ``body.assistant_id`` alone: ``build_run_config`` lets an explicit
  ``context.agent_name`` override it, so the effective name is re-derived from
  both sections.
* The grant lookup is by the alias. A bare configured name is reserved for the
  operator and rejected, which makes ``data-agent`` (a natural name a user
  might create) harmless.
* RBAC is not used as the gate: a missing policy in DeerFlow's RBAC is
  fail-open, and ``authorization.enabled`` defaults to false. This check is
  unconditional.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import HTTPException

from app.gateway.system_agents.registry import (
    SystemAgentDefinition,
    is_system_agent_access_name,
    resolve_system_agent_definition,
)
from app.gateway.system_agents.store import SystemAgentGrant, SystemAgentGrantStore, get_system_agent_grant_store
from deerflow.authz.principal import build_principal_from_context
from deerflow.config.app_config import AppConfig, get_app_config
from deerflow.runtime.user_context import get_current_user

# Server-owned context keys. They must be listed in
# ``services._SERVER_OWNED_RUNTIME_CONTEXT_KEYS`` so a client cannot pre-seed
# them; this module writes the authoritative values after admission.
SYSTEM_AGENT_NAME_KEY = "system_agent_name"
SYSTEM_AGENT_ACCESS_NAME_KEY = "system_agent_access_name"
SYSTEM_AGENT_GRANT_ID_KEY = "system_agent_grant_id"

# Thread-metadata key binding a thread created without an ``assistant_id`` to
# the system-agent alias of its first run. The web client creates threads
# before choosing a run assistant, so the alias must be persisted server-side
# for later state reads to find — otherwise a revoked user's thread would look
# like an ordinary unbound thread.
SYSTEM_AGENT_THREAD_BINDING_KEY = "system_agent_access_name"

# The default assistant id a web-created thread carries before its first run.
# Such a thread may still move to a service agent; any other stored value is a
# binding that must match exactly.
_DEFAULT_ASSISTANT_ID = "lead_agent"


def _merged_options(config: Mapping[str, Any]) -> dict[str, Any]:
    options = dict(config.get("configurable", {}) or {})
    context = config.get("context", {}) or {}
    if isinstance(context, Mapping):
        options.update(context)
    return options


def effective_agent_name(config: Mapping[str, Any]) -> Any:
    """Return the agent name the assembler will actually see."""
    return _merged_options(config).get("agent_name")


def _forbidden(code: str, message: str, *, agent_name: str | None = None) -> HTTPException:
    detail: dict[str, Any] = {"code": code, "message": message}
    if agent_name:
        detail["agent_name"] = agent_name
    return HTTPException(status_code=403, detail=detail)


def _unavailable(message: str) -> HTTPException:
    return HTTPException(status_code=503, detail={"code": "system_agent_unavailable", "message": message})


def _stamp(config: dict[str, Any], definition: SystemAgentDefinition, access_name: str, grant: SystemAgentGrant) -> None:
    stamp = {
        # The alias is the runnable identity. A request may arrive with the
        # configured canonical name (the user-facing new-chat URL); rewrite it
        # so every later reader sees the access name it was granted.
        "agent_name": access_name,
        SYSTEM_AGENT_NAME_KEY: definition.name,
        SYSTEM_AGENT_ACCESS_NAME_KEY: access_name,
        SYSTEM_AGENT_GRANT_ID_KEY: grant.id,
    }
    for section in ("configurable", "context"):
        values = config.get(section)
        if isinstance(values, dict):
            values.update(stamp)


async def enforce_system_agent_run_access(
    config: dict[str, Any],
    *,
    assistant_id: str | None = None,
    thread_assistant_id: str | None = None,
    app_config: AppConfig | None = None,
    store: SystemAgentGrantStore | None = None,
) -> SystemAgentGrant | None:
    """Authorize a system-agent run, or pass through non-system agents.

    Returns the active grant for a system agent, otherwise ``None``. Raises an
    ``HTTPException`` before any run record is created when the request names a
    system agent without a valid grant.

    The caller must invoke this **after** ``inject_authenticated_user_context``
    and **before** ``run_mgr.create_or_reject``.

    ``thread_assistant_id`` is the thread's persisted binding. When the thread
    already belongs to a system agent, the run must resolve to that same access
    name: otherwise a caller could run another graph on the thread and feed its
    checkpoint history to a different agent. The only exception is the default
    ``lead_agent`` value a web-created thread carries before its first run;
    that thread is bound to the caller's alias after admission.

    A request may use either the granted alias or the configured canonical name
    (``data-agent``). The canonical name is only a selector: admission resolves
    the caller's active grant from the database and rewrites the run to the
    alias before any thread or run record is written.
    """
    requested_name = effective_agent_name(config)
    resolved_app_config = app_config if app_config is not None else get_app_config()
    stored_definition = resolve_system_agent_definition(thread_assistant_id, resolved_app_config) if isinstance(thread_assistant_id, str) and thread_assistant_id else None
    requested_definition = resolve_system_agent_definition(requested_name, resolved_app_config) if isinstance(requested_name, str) and requested_name else None

    # A thread bound to a system agent may only be continued by that agent. A
    # canonical selector is accepted provisionally and checked against the
    # resolved alias below; any other requested name is a different graph.
    if isinstance(thread_assistant_id, str) and thread_assistant_id and thread_assistant_id != _DEFAULT_ASSISTANT_ID:
        if stored_definition is not None:
            if requested_name not in {thread_assistant_id, stored_definition.name}:
                raise _forbidden("system_agent_thread_mismatch", "This conversation is bound to a different agent")
        elif requested_definition is not None:
            raise _forbidden("system_agent_thread_mismatch", "This conversation is bound to a different agent")

    if not isinstance(requested_name, str) or not requested_name:
        return None

    definition = requested_definition
    if definition is None:
        return None

    is_alias = is_system_agent_access_name(requested_name, resolved_app_config)
    is_canonical = requested_name == definition.name
    if not is_alias and not is_canonical:
        raise _forbidden(
            "system_agent_access_name_required",
            f"{definition.name!r} is a system agent; use the access name granted to your account",
            agent_name=definition.name,
        )

    if not definition.enabled:
        raise _unavailable(f"System agent {definition.name!r} is disabled")

    # The run's routing identity must name this agent (alias, canonical name, or
    # the default a web-created thread carries). Admission rewrites it to the
    # alias before the run is created.
    normalized_assistant = (assistant_id or "").strip().lower().replace("_", "-")
    if normalized_assistant not in {requested_name, definition.name}:
        raise _forbidden(
            "system_agent_assistant_id_mismatch",
            "A system-agent run must use its access name as assistant_id",
            agent_name=definition.name,
        )

    options = _merged_options(config)
    default_role = getattr(getattr(resolved_app_config, "authorization", None), "default_role", "user")
    try:
        principal = build_principal_from_context(options, default_role=default_role)
    except TypeError as exc:
        raise _forbidden("system_agent_identity_invalid", "The run identity is not valid") from exc

    if not principal.user_id:
        raise _forbidden(
            "system_agent_identity_required",
            "A signed-in user is required to run a system agent",
            agent_name=definition.name,
        )

    grant_store = store or get_system_agent_grant_store()
    try:
        if is_alias:
            grant = await grant_store.get_by_access_name(requested_name)
        else:
            # The canonical name is only a selector; the alias always comes from
            # the caller's own grant, never from the request or another user.
            grant = await grant_store.get_for_user(str(principal.user_id), definition.name)
    except Exception as exc:  # noqa: BLE001 — fail closed on any store failure
        raise _unavailable("System agent authorization is temporarily unavailable") from exc

    if grant is None or grant.agent_name != definition.name or not grant.is_active() or str(grant.user_id) != str(principal.user_id):
        # The same response for missing, revoked, expired, and another user's
        # alias: the alias is a capability name, so its existence must not be
        # probeable.
        raise _forbidden(
            "system_agent_forbidden",
            "You do not have access to this system agent",
            agent_name=definition.name,
        )

    effective_access_name = grant.access_name
    if effective_access_name != requested_name:
        effective_definition = resolve_system_agent_definition(effective_access_name, resolved_app_config)
        if not is_system_agent_access_name(effective_access_name, resolved_app_config) or effective_definition is None or effective_definition.name != definition.name:
            raise _unavailable("System agent authorization is temporarily unavailable")

    if isinstance(thread_assistant_id, str) and thread_assistant_id and thread_assistant_id != _DEFAULT_ASSISTANT_ID and thread_assistant_id != effective_access_name:
        raise _forbidden("system_agent_thread_mismatch", "This conversation is bound to a different agent")

    _stamp(config, definition, effective_access_name, grant)
    return grant


async def authorize_system_agent_for_user(
    access_name: str,
    user_id: str,
    *,
    app_config: AppConfig | None = None,
    store: SystemAgentGrantStore | None = None,
) -> tuple[SystemAgentDefinition, SystemAgentGrant] | None:
    """User-facing lookup for ``GET /api/agents`` and ``GET /api/agents/{name}``.

    Returns ``None`` when *access_name* is not a system agent or the user has no
    active grant. Unlike run admission, a bare name or another user's alias is
    simply not visible.
    """
    if not is_system_agent_access_name(access_name, app_config):
        return None
    definition = resolve_system_agent_definition(access_name, app_config)
    if definition is None or not definition.enabled:
        return None
    grant_store = store or get_system_agent_grant_store()
    grant = await grant_store.get_by_access_name(access_name)
    if grant is None or grant.agent_name != definition.name or not grant.is_active() or str(grant.user_id) != str(user_id):
        return None
    return definition, grant


def _current_user_id() -> str | None:
    """Read the request-scoped identity established by AuthMiddleware.

    Read paths do not necessarily go through ``start_run``, so they cannot rely
    on a config section having been stamped. They do run inside the request
    task, where ``AuthMiddleware`` binds the authenticated user, and the
    notification worker binds the outbox owner explicitly.
    """
    user = get_current_user()
    user_id = getattr(user, "id", None)
    return str(user_id) if user_id is not None else None


async def enforce_system_agent_thread_access(
    assistant_id: str | None,
    user_id: str | None = None,
    *,
    app_config: AppConfig | None = None,
    store: SystemAgentGrantStore | None = None,
) -> SystemAgentDefinition | None:
    """Reject binding a thread to a system-agent alias the caller does not own.

    Called on thread creation before the metadata row is written. Ordinary
    agent names pass through unchanged. A bare system-agent name is rejected
    because it is never runnable; a granted alias is accepted only for its
    owner, so a user cannot pre-create a thread on another user's routing name.
    """
    if not isinstance(assistant_id, str) or not assistant_id:
        return None
    resolved_app_config = app_config if app_config is not None else get_app_config()
    definition = resolve_system_agent_definition(assistant_id, resolved_app_config)
    if definition is None:
        # Not a system agent: the pre-existing custom-agent rules apply.
        return None
    resolved_user_id = user_id if user_id is not None else _current_user_id()
    if resolved_user_id:
        authorized = await authorize_system_agent_for_user(
            assistant_id,
            resolved_user_id,
            app_config=resolved_app_config,
            store=store,
        )
        if authorized is not None:
            return definition
    raise _forbidden(
        "system_agent_forbidden",
        "You do not have access to this system agent",
        agent_name=definition.name,
    )


async def enforce_system_agent_state_access(
    assistant_id: str | None,
    user_id: str | None = None,
    *,
    app_config: AppConfig | None = None,
    store: SystemAgentGrantStore | None = None,
) -> SystemAgentGrant | None:
    """Authorize a checkpoint-state read for a system-agent thread.

    Reading history is an audit capability, not a run capability. Once a
    conversation was created under a user's alias, that user keeps read access
    after the grant is revoked or the agent is disabled; only new runs (and
    thread creation) require an active grant. Another account still cannot
    read the thread, because the grant row's ``user_id`` must match.

    State endpoints build the agent graph (and, in full mode, fall back to raw
    checkpoint reads when that build fails). Both paths expose the thread's
    messages, so this owner check runs before either one.

    The thread's recorded ``assistant_id`` is the per-user alias. A bare
    configured name is denied: no legitimate thread should carry one. Ordinary
    agents return ``None`` and keep the existing thread-ownership checks.
    """
    if not isinstance(assistant_id, str) or not assistant_id:
        return None
    resolved_app_config = app_config if app_config is not None else get_app_config()
    definition = resolve_system_agent_definition(assistant_id, resolved_app_config)
    if definition is None:
        # Removed from config, or an ordinary agent: fall back to the normal
        # thread-ownership check, which still lets the owner read history.
        return None
    if not is_system_agent_access_name(assistant_id, resolved_app_config):
        raise _forbidden(
            "system_agent_access_name_required",
            f"{definition.name!r} is a system agent; use the access name granted to your account",
            agent_name=definition.name,
        )

    resolved_user_id = user_id if user_id is not None else _current_user_id()
    if not resolved_user_id:
        raise _forbidden(
            "system_agent_identity_required",
            "A signed-in user is required to read this system agent's state",
            agent_name=definition.name,
        )

    grant_store = store or get_system_agent_grant_store()
    try:
        grant = await grant_store.get_by_access_name(assistant_id)
    except Exception as exc:  # noqa: BLE001 — fail closed on any store failure
        raise _unavailable("System agent authorization is temporarily unavailable") from exc

    # Deliberately no ``grant.is_active()`` check: revocation stops runs, not
    # the owner's ability to audit a conversation created under their alias.
    if grant is None or grant.agent_name != definition.name or str(grant.user_id) != str(resolved_user_id):
        raise _forbidden(
            "system_agent_forbidden",
            "You do not have access to this system agent",
            agent_name=definition.name,
        )
    return grant


__all__ = [
    "SYSTEM_AGENT_ACCESS_NAME_KEY",
    "SYSTEM_AGENT_GRANT_ID_KEY",
    "SYSTEM_AGENT_NAME_KEY",
    "SYSTEM_AGENT_THREAD_BINDING_KEY",
    "authorize_system_agent_for_user",
    "effective_agent_name",
    "enforce_system_agent_run_access",
    "enforce_system_agent_state_access",
    "enforce_system_agent_thread_access",
]
