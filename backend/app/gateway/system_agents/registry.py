"""Configuration registry for administrator-managed system agents.

An operator declares system agents under ``service_agents`` in ``config.yaml``
(an AppConfig extra field). Each definition names a provider callable that owns
graph assembly. The Gateway never imports ``data_agent`` statically: the
provider path is resolved at runtime, so adding a business agent stays a
config-only change.

Access names are per-user aliases (``data-agent-ab12cd34``) so a user-created
agent named ``data-agent`` cannot collide with the system one, and a request
for another user's alias cannot hit a shared name.
"""

from __future__ import annotations

import logging
import re
import secrets
import string
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from deerflow.config.app_config import AppConfig, get_app_config

logger = logging.getLogger(__name__)

SYSTEM_AGENTS_CONFIG_KEY = "service_agents"

# 8 characters over 36 symbols is ~41 bits: collision probability stays
# negligible at any realistic user count, and the DB unique constraint catches
# the remainder. Lowercase-only keeps the name safe in URLs and file paths.
ACCESS_NAME_RANDOM_LENGTH = 8
_ACCESS_NAME_ALPHABET = string.ascii_lowercase + string.digits

# System agent names double as URL path segments and directory names. Only
# hyphens are allowed: ``build_run_config`` normalizes underscores to hyphens,
# so an underscore in a configured name would make its aliases unresolvable.
_VALID_AGENT_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
_VALID_ACCESS_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,127}$")


class SystemAgentConfigurationError(RuntimeError):
    """The configured system agent cannot be used as-is.

    Raised for a malformed provider path, a provider that is not callable, or a
    definition that is referenced but absent. The Gateway converts it into a
    503 at admission and a failed run at assembly.
    """


@dataclass(frozen=True)
class SystemAgentDefinition:
    """One ``service_agents`` entry, validated but not instantiated."""

    name: str
    provider_path: str
    settings: Mapping[str, Any]
    enabled: bool = True

    @property
    def display_name(self) -> str:
        value = self.settings.get("display_name")
        return str(value) if value else self.name

    @property
    def description(self) -> str:
        value = self.settings.get("description")
        return str(value) if value else ""

    @property
    def model(self) -> str | None:
        value = self.settings.get("default_model")
        if not isinstance(value, str) or value.strip().lower() in {"", "all", "*"}:
            return None
        return value.strip()

    @property
    def tool_groups(self) -> tuple[str, ...] | None:
        value = self.settings.get("tool_groups")
        if not isinstance(value, list):
            return None
        groups = tuple(str(item) for item in value if item)
        return groups or None


def _raw_system_agents(app_config: AppConfig | None) -> Any:
    config = app_config
    if config is None:
        try:
            config = get_app_config()
        except FileNotFoundError:
            # No config file means no configured system agents. Route-level
            # lookups (name reservation, agent listings) still answer instead
            # of failing; an actual run or assembly needs the config anyway
            # and reports its own error.
            return None
    raw = getattr(config, SYSTEM_AGENTS_CONFIG_KEY, None)
    if raw is None:
        extra = getattr(config, "model_extra", None) or {}
        raw = extra.get(SYSTEM_AGENTS_CONFIG_KEY)
    return raw


def _iter_raw_entries(raw: Any) -> list[tuple[str | None, Mapping[str, Any]]]:
    """Accept both the mapping form and the list form.

    Mapping is canonical::

        service_agents:
          data-agent:
            provider: data_agent.agents.lead_agent.agent:build_data_agent

    The list form keeps declaration order explicit and is accepted because it
    reads better when entries are copied between environments.
    """
    if isinstance(raw, Mapping):
        entries: list[tuple[str | None, Mapping[str, Any]]] = []
        for name, value in raw.items():
            if isinstance(value, Mapping):
                entries.append((str(name), value))
            else:
                logger.warning("Ignoring service_agents.%s: expected a mapping, got %s", name, type(value).__name__)
        return entries
    if isinstance(raw, list):
        entries = []
        for item in raw:
            if isinstance(item, Mapping):
                name = item.get("name")
                entries.append((str(name) if name else None, item))
            else:
                logger.warning("Ignoring service_agents entry: expected a mapping, got %s", type(item).__name__)
        return entries
    if raw is not None:
        logger.warning("Ignoring service_agents: expected a mapping or a list, got %s", type(raw).__name__)
    return []


def load_system_agent_definitions(app_config: AppConfig | None = None) -> tuple[SystemAgentDefinition, ...]:
    """Parse the configured system agents, skipping malformed entries.

    A single broken entry must not hide every other system agent in
    ``GET /api/agents``, so each entry is validated independently and logged.
    A valid definition whose provider fails to import still appears; the
    failure surfaces when it is used (503 at admission), which lets an operator
    fix the plugin without restarting the Gateway.
    """
    definitions: list[SystemAgentDefinition] = []
    seen: set[str] = set()
    for name, entry in _iter_raw_entries(_raw_system_agents(app_config)):
        resolved_name = name or entry.get("name")
        if not isinstance(resolved_name, str) or not _VALID_AGENT_NAME.match(resolved_name):
            logger.warning("Ignoring service_agents entry with invalid name: %r", resolved_name)
            continue
        if resolved_name in seen:
            logger.warning("Ignoring duplicate service_agents entry: %s", resolved_name)
            continue
        provider_path = entry.get("provider") or entry.get("provider_path")
        if not isinstance(provider_path, str) or ":" not in provider_path:
            logger.warning("Ignoring service_agents.%s: provider must be a 'module:callable' path", resolved_name)
            continue
        settings = entry.get("settings", {})
        if not isinstance(settings, Mapping):
            logger.warning("Ignoring service_agents.%s: settings must be a mapping", resolved_name)
            continue
        enabled = entry.get("enabled", True)
        # Copy the settings so a provider cannot mutate the cached AppConfig.
        merged_settings = dict(settings)
        # Display metadata may be written at the entry level; fold it into
        # settings so callers have one place to read metadata and the provider
        # receives the same shape.
        for key in ("display_name", "description", "model", "default_model", "tool_groups", "service_skill"):
            if key in entry and key not in merged_settings:
                merged_settings[key] = entry[key]
        seen.add(resolved_name)
        definitions.append(
            SystemAgentDefinition(
                name=resolved_name,
                provider_path=provider_path,
                settings=merged_settings,
                enabled=bool(enabled),
            )
        )
    return tuple(definitions)


def _alias_pattern(agent_name: str) -> re.Pattern[str]:
    return re.compile(rf"^{re.escape(agent_name)}-([a-z0-9]{{{ACCESS_NAME_RANDOM_LENGTH}}})$")


def generate_access_name(agent_name: str) -> str:
    """Create a fresh per-user routing name for *agent_name*."""
    suffix = "".join(secrets.choice(_ACCESS_NAME_ALPHABET) for _ in range(ACCESS_NAME_RANDOM_LENGTH))
    return f"{agent_name}-{suffix}"


def is_system_agent_access_name(access_name: str, app_config: AppConfig | None = None) -> bool:
    """True when *access_name* has the alias shape of a configured system agent.

    A bare configured name is deliberately **not** an access name: it is
    reserved for the operator and must never run without a grant.
    """
    if not isinstance(access_name, str) or not _VALID_ACCESS_NAME.match(access_name):
        return False
    return any(_alias_pattern(definition.name).match(access_name) for definition in load_system_agent_definitions(app_config))


def is_reserved_system_agent_name(agent_name: str, app_config: AppConfig | None = None) -> bool:
    """True when a user-created agent may not take *agent_name*.

    Reserves the bare configured name (so ``data-agent`` cannot be shadowed by
    a user agent) and the alias shape (so a user cannot squat on a future
    grant's routing name).
    """
    if not isinstance(agent_name, str):
        return False
    for definition in load_system_agent_definitions(app_config):
        if agent_name == definition.name or _alias_pattern(definition.name).match(agent_name):
            return True
    return False


def resolve_system_agent_definition(access_name: str, app_config: AppConfig | None = None) -> SystemAgentDefinition | None:
    """Resolve a bare name or a per-user alias to its system agent definition.

    This is a pure prefix/name match and performs **no** authorization. The
    admission check (``system_agents.access``) owns the DB grant lookup; the
    assembly dispatcher uses this to pick the provider on a sync path where the
    authenticated principal is not available.
    """
    if not isinstance(access_name, str) or not _VALID_ACCESS_NAME.match(access_name):
        return None
    for definition in load_system_agent_definitions(app_config):
        if access_name == definition.name or _alias_pattern(definition.name).match(access_name):
            return definition
    return None


def get_system_agent_definition(agent_name: str, app_config: AppConfig | None = None) -> SystemAgentDefinition:
    """Return the definition or raise a descriptive configuration error."""
    definition = resolve_system_agent_definition(agent_name, app_config)
    if definition is None:
        raise SystemAgentConfigurationError(f"Unknown system agent: {agent_name}")
    if not definition.enabled:
        raise SystemAgentConfigurationError(f"System agent is disabled: {definition.name}")
    return definition
