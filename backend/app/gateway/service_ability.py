"""Resolve DataAgent service abilities from the local extension package.

Upstream DeerFlow has no service-ability concept in the harness, and its
``AgentConfig`` drops unknown YAML fields. The Gateway therefore reads the raw
agent document itself and validates the ``service_ability`` block against the
extension's schema.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import yaml

from data_agent.service.contracts import ServiceAbilityAdapter
from data_agent.service.registry import resolve_service_ability_safely
from deerflow.config.agents_config import AgentConfig, resolve_agent_dir
from deerflow.persistence.agents import get_agent_store
from deerflow.persistence.agents.file import FileAgentStore

logger = logging.getLogger(__name__)


def load_agent_service_ability(
    agent_config: AgentConfig | Mapping[str, Any] | None,
    *,
    user_id: str | None = None,
) -> ServiceAbilityAdapter | None:
    """Resolve the extension-provided ability selected by an agent definition.

    Args:
        agent_config: Loaded AgentConfig, or a raw service-ability mapping.
        user_id: Owner of the agent; used to locate the raw ``config.yaml``.

    Returns:
        The validated DataAgent adapter, or None when the agent does not select
        a service ability.
    """
    if agent_config is None:
        return None
    if isinstance(agent_config, Mapping):
        return resolve_service_ability_safely(agent_config.get("service_ability"))

    raw = getattr(agent_config, "service_ability", None)
    agent_name = getattr(agent_config, "name", None)
    if raw is None and isinstance(agent_name, str):
        raw = _raw_service_ability(agent_name, user_id=user_id)
    return resolve_service_ability_safely(raw)


def _raw_service_ability(agent_name: str, *, user_id: str | None) -> dict[str, Any] | None:
    """Read the ``service_ability`` block before ``AgentConfig`` discards it."""
    store = get_agent_store()
    if not isinstance(store, FileAgentStore):
        # DB-backed stores do not expose the raw document through AgentStore;
        # upstream's parse_agent_config drops the field before it reaches us.
        logger.debug("Agent store %s cannot expose raw service_ability for %s", type(store).__name__, agent_name)
        return None

    config_path = resolve_agent_dir(agent_name, user_id=user_id) / "config.yaml"
    try:
        with config_path.open(encoding="utf-8") as stream:
            document = yaml.safe_load(stream) or {}
    except FileNotFoundError:
        return None
    except yaml.YAMLError:
        logger.warning("Failed to parse %s while resolving service ability", config_path, exc_info=True)
        return None
    if not isinstance(document, dict):
        return None
    raw = document.get("service_ability")
    return raw if isinstance(raw, dict) else None
