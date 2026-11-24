"""Grant storage for administrator-managed system agents.

Two implementations share one interface:

* ``DbSystemAgentGrantStore`` uses the Gateway's shared SQLAlchemy engine and
  the private ``system_agent_grants`` table. This is the production path.
* ``MemorySystemAgentGrantStore`` is the ``database.backend=memory`` fallback
  and the unit-test double. Grants vanish with the process, which matches the
  rest of the memory backend.

The store is intentionally small: read a grant, create/re-enable one, revoke one,
list them. Authorization decisions stay in ``system_agents.access``.
"""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.gateway.system_agents.model import SystemAgentGrantRow, utc_now
from app.gateway.system_agents.registry import generate_access_name

_MAX_ALIAS_ATTEMPTS = 8


def _as_utc(value: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat stored values as UTC."""
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


@dataclass(frozen=True)
class SystemAgentGrant:
    """A stored grant, detached from the ORM session."""

    id: str
    user_id: str
    agent_name: str
    access_name: str
    enabled: bool
    granted_by: str | None
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None = None
    revoked_at: datetime | None = None

    def is_active(self, now: datetime | None = None) -> bool:
        if not self.enabled or self.revoked_at is not None:
            return False
        if self.expires_at is not None:
            current = now or utc_now()
            if self.expires_at <= current:
                return False
        return True


class SystemAgentGrantStore(ABC):
    @abstractmethod
    async def get_by_access_name(self, access_name: str) -> SystemAgentGrant | None: ...

    @abstractmethod
    async def get_for_user(self, user_id: str, agent_name: str) -> SystemAgentGrant | None: ...

    @abstractmethod
    async def list_for_user(self, user_id: str) -> list[SystemAgentGrant]: ...

    @abstractmethod
    async def list_for_agent(self, agent_name: str) -> list[SystemAgentGrant]: ...

    @abstractmethod
    async def grant(self, *, user_id: str, agent_name: str, granted_by: str | None = None, expires_at: datetime | None = None) -> SystemAgentGrant: ...

    @abstractmethod
    async def revoke(self, *, user_id: str, agent_name: str) -> SystemAgentGrant | None: ...


def _row_to_grant(row: SystemAgentGrantRow) -> SystemAgentGrant:
    return SystemAgentGrant(
        id=row.id,
        user_id=row.user_id,
        agent_name=row.agent_name,
        access_name=row.access_name,
        enabled=bool(row.enabled),
        granted_by=row.granted_by,
        created_at=_as_utc(row.created_at) or utc_now(),
        updated_at=_as_utc(row.updated_at) or utc_now(),
        expires_at=_as_utc(row.expires_at),
        revoked_at=_as_utc(row.revoked_at),
    )


class DbSystemAgentGrantStore(SystemAgentGrantStore):
    """SQLAlchemy-backed grants on the Gateway's shared database."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._sf = session_factory

    async def get_by_access_name(self, access_name: str) -> SystemAgentGrant | None:
        async with self._sf() as session:
            row = await session.scalar(select(SystemAgentGrantRow).where(SystemAgentGrantRow.access_name == access_name).limit(1))
            return _row_to_grant(row) if row is not None else None

    async def get_for_user(self, user_id: str, agent_name: str) -> SystemAgentGrant | None:
        async with self._sf() as session:
            row = await session.scalar(select(SystemAgentGrantRow).where(SystemAgentGrantRow.user_id == user_id, SystemAgentGrantRow.agent_name == agent_name).limit(1))
            return _row_to_grant(row) if row is not None else None

    async def list_for_user(self, user_id: str) -> list[SystemAgentGrant]:
        stmt = select(SystemAgentGrantRow).where(SystemAgentGrantRow.user_id == user_id).order_by(SystemAgentGrantRow.created_at, SystemAgentGrantRow.agent_name)
        async with self._sf() as session:
            rows = (await session.scalars(stmt)).all()
            return [_row_to_grant(row) for row in rows]

    async def list_for_agent(self, agent_name: str) -> list[SystemAgentGrant]:
        stmt = select(SystemAgentGrantRow).where(SystemAgentGrantRow.agent_name == agent_name).order_by(SystemAgentGrantRow.created_at, SystemAgentGrantRow.user_id)
        async with self._sf() as session:
            rows = (await session.scalars(stmt)).all()
            return [_row_to_grant(row) for row in rows]

    async def grant(self, *, user_id: str, agent_name: str, granted_by: str | None = None, expires_at: datetime | None = None) -> SystemAgentGrant:
        """Create a grant, or re-enable the existing one with the same alias.

        Reusing the ``access_name`` keeps old threads and bookmarks working
        after a revoke. Two unique constraints can fire (the alias, or a
        concurrent insert of the same user+agent); re-running the read-then-write
        resolves both, and the attempt cap bounds a pathological collision.
        """
        last_error: IntegrityError | None = None
        for _ in range(_MAX_ALIAS_ATTEMPTS):
            async with self._sf() as session:
                row = await session.scalar(select(SystemAgentGrantRow).where(SystemAgentGrantRow.user_id == user_id, SystemAgentGrantRow.agent_name == agent_name).limit(1))
                if row is not None:
                    row.enabled = True
                    row.revoked_at = None
                    row.granted_by = granted_by
                    row.updated_at = utc_now()
                    # Omitted expiry means "permanent", so a re-grant clears a
                    # previous expiry instead of inheriting it.
                    row.expires_at = expires_at
                    await session.commit()
                    return _row_to_grant(row)
                row = SystemAgentGrantRow(
                    id=uuid4().hex,
                    user_id=user_id,
                    agent_name=agent_name,
                    access_name=generate_access_name(agent_name),
                    enabled=True,
                    granted_by=granted_by,
                    created_at=utc_now(),
                    updated_at=utc_now(),
                    expires_at=expires_at,
                    revoked_at=None,
                )
                session.add(row)
                try:
                    await session.commit()
                except IntegrityError as exc:
                    last_error = exc
                    await session.rollback()
                    continue
                return _row_to_grant(row)
        raise RuntimeError(f"Could not allocate a unique access name for {agent_name!r} after {_MAX_ALIAS_ATTEMPTS} attempts") from last_error

    async def revoke(self, *, user_id: str, agent_name: str) -> SystemAgentGrant | None:
        async with self._sf() as session:
            row = await session.scalar(select(SystemAgentGrantRow).where(SystemAgentGrantRow.user_id == user_id, SystemAgentGrantRow.agent_name == agent_name).limit(1))
            if row is None:
                return None
            row.enabled = False
            row.revoked_at = utc_now()
            row.updated_at = utc_now()
            await session.commit()
            return _row_to_grant(row)


class MemorySystemAgentGrantStore(SystemAgentGrantStore):
    """Process-local grants for the memory backend and tests."""

    def __init__(self, grants: Iterable[SystemAgentGrant] | None = None) -> None:
        self._by_id: dict[str, SystemAgentGrant] = {}
        self._by_access: dict[str, str] = {}
        self._by_user_agent: dict[tuple[str, str], str] = {}
        self._lock = threading.Lock()
        for grant in grants or ():
            self._put(grant)

    def _put(self, grant: SystemAgentGrant) -> None:
        self._by_id[grant.id] = grant
        self._by_access[grant.access_name] = grant.id
        self._by_user_agent[(grant.user_id, grant.agent_name)] = grant.id

    async def get_by_access_name(self, access_name: str) -> SystemAgentGrant | None:
        with self._lock:
            grant_id = self._by_access.get(access_name)
            return self._by_id.get(grant_id) if grant_id else None

    async def get_for_user(self, user_id: str, agent_name: str) -> SystemAgentGrant | None:
        with self._lock:
            grant_id = self._by_user_agent.get((user_id, agent_name))
            return self._by_id.get(grant_id) if grant_id else None

    async def list_for_user(self, user_id: str) -> list[SystemAgentGrant]:
        with self._lock:
            grants = [grant for grant in self._by_id.values() if grant.user_id == user_id]
        return sorted(grants, key=lambda grant: (grant.created_at, grant.agent_name))

    async def list_for_agent(self, agent_name: str) -> list[SystemAgentGrant]:
        with self._lock:
            grants = [grant for grant in self._by_id.values() if grant.agent_name == agent_name]
        return sorted(grants, key=lambda grant: (grant.created_at, grant.user_id))

    async def grant(self, *, user_id: str, agent_name: str, granted_by: str | None = None, expires_at: datetime | None = None) -> SystemAgentGrant:
        with self._lock:
            existing_id = self._by_user_agent.get((user_id, agent_name))
            if existing_id is not None:
                existing = self._by_id[existing_id]
                updated = replace(
                    existing,
                    enabled=True,
                    revoked_at=None,
                    granted_by=granted_by,
                    updated_at=utc_now(),
                    expires_at=expires_at,
                )
                self._put(updated)
                return updated
            access_name = generate_access_name(agent_name)
            while access_name in self._by_access:
                access_name = generate_access_name(agent_name)
            now = utc_now()
            grant = SystemAgentGrant(
                id=uuid4().hex,
                user_id=user_id,
                agent_name=agent_name,
                access_name=access_name,
                enabled=True,
                granted_by=granted_by,
                created_at=now,
                updated_at=now,
                expires_at=expires_at,
                revoked_at=None,
            )
            self._put(grant)
            return grant

    async def revoke(self, *, user_id: str, agent_name: str) -> SystemAgentGrant | None:
        with self._lock:
            grant_id = self._by_user_agent.get((user_id, agent_name))
            if grant_id is None:
                return None
            updated = replace(self._by_id[grant_id], enabled=False, revoked_at=utc_now(), updated_at=utc_now())
            self._put(updated)
            return updated


_STORE_LOCK = threading.Lock()
_STORE: SystemAgentGrantStore | None = None


def get_system_agent_grant_store() -> SystemAgentGrantStore:
    """Return the store for the current persistence backend.

    The engine is initialized after config load and can be swapped in tests, so
    the store is rebuilt when the session factory identity changes.
    """
    from deerflow.persistence.engine import get_session_factory

    session_factory = get_session_factory()
    global _STORE
    with _STORE_LOCK:
        if session_factory is None:
            if not isinstance(_STORE, MemorySystemAgentGrantStore):
                _STORE = MemorySystemAgentGrantStore()
            return _STORE
        if not isinstance(_STORE, DbSystemAgentGrantStore) or _STORE._sf is not session_factory:
            _STORE = DbSystemAgentGrantStore(session_factory)
        return _STORE


def set_system_agent_grant_store(store: SystemAgentGrantStore | None) -> None:
    """Install a test double, or ``None`` to restore the backend default."""
    global _STORE
    with _STORE_LOCK:
        _STORE = store
