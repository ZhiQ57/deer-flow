"""Create and populate the system-agent tables at Gateway startup.

The private models are intentionally outside ``deerflow.persistence.models``,
so ``bootstrap_schema`` does not create them. This hook is idempotent and runs
after ``init_engine_from_config`` in the Gateway lifespan.

``config.yaml`` stays the operator input. ``sync_system_agent_definitions``
snapshots the configured ``service_agents`` entries into the database so the
admin grant surface has a durable registry to authorize against; removed
entries are deleted, which leaves their historical grants inert.
"""

from __future__ import annotations

import json
import logging

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.gateway.system_agents.model import SYSTEM_AGENT_METADATA, SystemAgentDefinitionRow, utc_now
from app.gateway.system_agents.registry import load_system_agent_definitions
from deerflow.config.app_config import AppConfig

logger = logging.getLogger(__name__)


def _is_already_exists(exc: DBAPIError) -> bool:
    message = str(getattr(exc, "orig", exc)).lower()
    return "already exists" in message or "duplicate table" in message


async def ensure_system_agent_schema() -> None:
    """Create the definition and grant tables when a durable database is configured.

    Two Gateways can race at boot. ``checkfirst=True`` closes the common case;
    the ``already exists`` catch closes the remaining create-vs-create window
    without turning a peer's success into a failed boot.
    """
    from deerflow.persistence.engine import get_engine

    engine = get_engine()
    if engine is None:
        # Memory backend: the in-memory grant store is used instead.
        return
    try:
        async with engine.begin() as conn:
            await conn.run_sync(SYSTEM_AGENT_METADATA.create_all)
    except DBAPIError as exc:
        if _is_already_exists(exc):
            logger.debug("system-agent tables already exist; continuing")
            return
        raise
    logger.info("system-agent schema ready")


def _json_settings(settings: object) -> dict:
    """Make a YAML mapping safe for the JSON column (dates become strings)."""
    return json.loads(json.dumps(dict(settings), default=str))


async def sync_system_agent_definitions(app_config: AppConfig | None = None) -> None:
    """Upsert every configured service agent and delete removed entries.

    Memory backend: no-op. The operation is idempotent, so a restart simply
    refreshes the snapshot.
    """
    from deerflow.persistence.engine import get_session_factory

    session_factory = get_session_factory()
    if session_factory is None:
        return
    if app_config is None:
        # Startup normally passes the config it already loaded. The fallback is
        # for tooling and tests; keep the blocking read off the event loop.
        import asyncio

        from deerflow.config.app_config import get_app_config

        app_config = await asyncio.to_thread(get_app_config)
    definitions = load_system_agent_definitions(app_config)

    async with session_factory() as session:
        rows = {row.name: row for row in (await session.scalars(select(SystemAgentDefinitionRow))).all()}
        configured: set[str] = set()
        for definition in definitions:
            configured.add(definition.name)
            settings = _json_settings(definition.settings)
            row = rows.get(definition.name)
            if row is None:
                session.add(
                    SystemAgentDefinitionRow(
                        name=definition.name,
                        display_name=definition.display_name,
                        description=definition.description,
                        provider=definition.provider_path,
                        enabled=definition.enabled,
                        settings=settings,
                        updated_at=utc_now(),
                    )
                )
                continue
            row.display_name = definition.display_name
            row.description = definition.description
            row.provider = definition.provider_path
            row.enabled = definition.enabled
            row.settings = settings
            row.updated_at = utc_now()
        for name, row in rows.items():
            if name not in configured:
                await session.delete(row)
        await session.commit()
    logger.info("Synced %d service agent definition(s)", len(definitions))
