"""SQLAlchemy models for administrator-managed system agents.

The tables live in the Gateway's shared database (the same one as ``users``,
``threads_meta`` and ``runs``), but they are declared on a **private**
MetaData so the DeerFlow Alembic chain and ``deerflow.persistence.models``
never own them. ``ensure_system_agent_schema`` creates them idempotently at
Gateway startup.

Why a private schema: the harness is replaced wholesale during upstream syncs.
A table registered on ``deerflow.persistence.base.Base`` would be picked up by
``create_all`` and Alembic, coupling this local authorization feature to a
harness file the sync rewrites. A private metadata keeps the merge surface at
zero while still storing the definitions and grants in the shared database.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, MetaData, String, Text, UniqueConstraint, false
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SYSTEM_AGENT_METADATA = MetaData()


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp.

    SQLite drops ``tzinfo`` on read, so repositories re-attach UTC before
    comparing; the write path always produces the aware form.
    """
    return datetime.now(UTC)


class SystemAgentBase(DeclarativeBase):
    metadata = SYSTEM_AGENT_METADATA


class SystemAgentDefinitionRow(SystemAgentBase):
    """Startup snapshot of one ``service_agents`` entry.

    ``config.yaml`` remains the operator input; the Gateway upserts every
    definition here at startup so grants can be reasoned about against a
    durable registry. Removed entries are deleted from this table; grants keep
    their historical rows and stop resolving because the definition is gone.
    """

    __tablename__ = "system_agent_definitions"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    provider: Mapped[str] = mapped_column(String(512), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=false())
    settings: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class SystemAgentGrantRow(SystemAgentBase):
    """One administrator grant: a user + a system agent + its unique access name.

    ``access_name`` is the per-user routing name (``data-agent-<8 chars>``).
    It is what the client sends as ``assistant_id``/``agent_name``. The alias is
    unique across all users and stable across revoke/re-grant so existing
    threads and URLs keep resolving.
    """

    __tablename__ = "system_agent_grants"
    __table_args__ = (
        # One grant row per (user, system agent). Re-granting after a revoke
        # reuses the row and the same access_name.
        UniqueConstraint("user_id", "agent_name", name="uq_system_agent_grants_user_agent"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    # Configured system agent name (for example ``data-agent``), never the alias.
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    # Per-user routing name (``data-agent-ab12cd34``). Globally unique.
    access_name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=false())
    granted_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
