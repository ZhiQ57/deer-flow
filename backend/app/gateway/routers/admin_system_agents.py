"""Admin surface for system-agent access grants.

Authorization reuses DeerFlow's existing admin check (``require_admin_user``)
and user repository; there is no second authentication system.

A grant is the only way a user gets a runnable alias. Admins never hand out the
bare configured name (``data-agent``), so a user-created agent of that name
cannot collide with the system one, and revoking one user's grant cannot affect
another user's access name.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.gateway.deps import get_user_repository, require_admin_user
from app.gateway.system_agents.registry import (
    SystemAgentDefinition,
    load_system_agent_definitions,
    resolve_system_agent_definition,
)
from app.gateway.system_agents.store import SystemAgentGrant, SystemAgentGrantStore, get_system_agent_grant_store
from deerflow.config.app_config import AppConfig, get_app_config

router = APIRouter(prefix="/api/v1/admin/system-agents", tags=["admin-system-agents"])


class SystemAgentResponse(BaseModel):
    name: str
    display_name: str
    description: str
    provider: str
    enabled: bool
    model: str | None = None


class SystemAgentGrantCreate(BaseModel):
    user_id: str = Field(min_length=1, max_length=64, description="DeerFlow user id")
    expires_at: datetime | None = Field(None, description="Optional expiry; omit for a permanent grant")


class SystemAgentGrantResponse(BaseModel):
    user_id: str
    email: str | None = None
    agent_name: str
    access_name: str
    enabled: bool
    granted_by: str | None = None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    active: bool


class ReservedNamesResponse(BaseModel):
    names: list[str]
    note: str


def _definition(agent_name: str, app_config: AppConfig) -> SystemAgentDefinition:
    definition = resolve_system_agent_definition(agent_name, app_config)
    if definition is None or definition.name != agent_name:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"unknown system agent '{agent_name}'")
    return definition


def _normalize_expiry(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


async def _to_response(grant: SystemAgentGrant, *, email: str | None) -> SystemAgentGrantResponse:
    return SystemAgentGrantResponse(
        user_id=grant.user_id,
        email=email,
        agent_name=grant.agent_name,
        access_name=grant.access_name,
        enabled=grant.enabled,
        granted_by=grant.granted_by,
        created_at=grant.created_at,
        updated_at=grant.updated_at,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        active=grant.is_active(),
    )


def _admin_id(request: Request) -> str | None:
    user = getattr(request.state, "user", None)
    user_id = getattr(user, "id", None)
    return str(user_id) if user_id is not None else None


async def _email_for(repository, user_id: str) -> str | None:
    user = await repository.get_user_by_id(user_id)
    return str(user.email) if user is not None else None


@router.get("")
async def list_system_agents(request: Request) -> list[SystemAgentResponse]:
    """List every configured system agent (admin-only)."""
    await require_admin_user(request, detail="system agent listing requires an admin credential")
    app_config = await asyncio.to_thread(get_app_config)
    return [
        SystemAgentResponse(
            name=definition.name,
            display_name=definition.display_name,
            description=definition.description,
            provider=definition.provider_path,
            enabled=definition.enabled,
            model=definition.model,
        )
        for definition in load_system_agent_definitions(app_config)
    ]


@router.get("/{agent_name}/grants")
async def list_grants(
    request: Request,
    agent_name: str,
    repository: Annotated[object, Depends(get_user_repository)],
) -> list[SystemAgentGrantResponse]:
    """List all grants for one system agent, including revoked rows (admin-only)."""
    await require_admin_user(request, detail="system agent grant listing requires an admin credential")
    app_config = await asyncio.to_thread(get_app_config)
    _definition(agent_name, app_config)
    store = get_system_agent_grant_store()
    grants = await store.list_for_agent(agent_name)
    emails = await asyncio.gather(*(_email_for(repository, grant.user_id) for grant in grants))
    return [await _to_response(grant, email=email) for grant, email in zip(grants, emails, strict=True)]


@router.post("/{agent_name}/grants", status_code=status.HTTP_201_CREATED)
async def create_grant(
    request: Request,
    agent_name: str,
    payload: SystemAgentGrantCreate,
    repository: Annotated[object, Depends(get_user_repository)],
) -> SystemAgentGrantResponse:
    """Grant one user access; re-granting re-enables the same access name."""
    await require_admin_user(request, detail="system agent grants require an admin credential")
    app_config = await asyncio.to_thread(get_app_config)
    definition = _definition(agent_name, app_config)
    if not definition.enabled:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"system agent '{agent_name}' is disabled")
    user = await repository.get_user_by_id(payload.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")
    if getattr(user, "disabled", False):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="cannot grant a disabled user")
    store: SystemAgentGrantStore = get_system_agent_grant_store()
    grant = await store.grant(
        user_id=payload.user_id,
        agent_name=definition.name,
        granted_by=_admin_id(request),
        expires_at=_normalize_expiry(payload.expires_at),
    )
    return await _to_response(grant, email=str(user.email))


@router.delete("/{agent_name}/grants/{user_id}")
async def revoke_grant(
    request: Request,
    agent_name: str,
    user_id: str,
    repository: Annotated[object, Depends(get_user_repository)],
) -> SystemAgentGrantResponse:
    """Revoke a grant. The access name stays reserved and can be re-enabled."""
    await require_admin_user(request, detail="system agent grants require an admin credential")
    app_config = await asyncio.to_thread(get_app_config)
    definition = _definition(agent_name, app_config)
    store = get_system_agent_grant_store()
    grant = await store.revoke(user_id=user_id, agent_name=definition.name)
    if grant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="grant not found")
    return await _to_response(grant, email=await _email_for(repository, user_id))


@router.get("/reserved-names", response_model=ReservedNamesResponse)
async def reserved_names(request: Request) -> ReservedNamesResponse:
    """Names a user-created agent may not take (admin diagnostics)."""
    await require_admin_user(request, detail="system agent listing requires an admin credential")
    app_config = await asyncio.to_thread(get_app_config)
    definitions = load_system_agent_definitions(app_config)
    return ReservedNamesResponse(
        names=[definition.name for definition in definitions],
        note="A bare system-agent name or a matching per-user access alias is reserved; users create ordinary agents under any other name.",
    )
