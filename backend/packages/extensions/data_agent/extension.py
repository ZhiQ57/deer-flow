"""Publish explicit DataAgent builders through the extension service contract.

The host still owns admission and application assembly. Registration only
activates the business capability for an Agent definition that selects it; it
does not add tools or interception middleware to default or private Agent runs.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from deerflow_extension_api import ExtensionRegistry, ExtensionService, extension

logger = logging.getLogger(__name__)


class DataAgentComponents(ExtensionService):
    """Construct business components for an explicitly selected DataAgent run."""

    @staticmethod
    def parse_config(raw: Mapping[str, Any]):
        """Validate a business configuration before constructing its adapter."""
        from data_agent.service.data_query.service_config import DataAgentServiceAbilityConfig

        return DataAgentServiceAbilityConfig.model_validate(raw)

    def build_ability(self, raw: Mapping[str, Any]):
        """Return the migrated tool, middleware and public-metadata builder."""
        from data_agent.service.data_query.service_ability import DataAgentServiceAbility

        return DataAgentServiceAbility(self.parse_config(raw))

    def merge_state(self, current: Mapping[str, Any] | None, incoming: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """Apply the migrated DataAgent state-transition contract."""
        from data_agent.service.data_query.service_state import merge_data_query_state

        return merge_data_query_state(current, incoming)


class DataAgentServiceAbilityContribution:
    """Host-facing service ability contribution named by Agent definitions."""

    name = "data-agent"
    # 持久化的业务状态使用 service_name=data_query，与 Agent 选择名不同。
    state_names = ("data_query",)

    def build(self, raw_config: Mapping[str, Any]):
        """Build the DataAgent adapter after validating its business config."""
        logger.info("DataAgent extension service ability selected (service_name=%s)", raw_config.get("service_name") or raw_config.get("type") or "data-query")
        return DataAgentComponents().build_ability(raw_config)

    def merge_state(self, current: Mapping[str, Any] | None, incoming: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """Merge DataAgent state through the migrated implementation."""
        return DataAgentComponents().merge_state(current, incoming)


@extension(api="0.2.11", name="data-agent")
def install(registry: ExtensionRegistry, config: Mapping[str, Any]) -> None:
    """Register builders; runtime selection and permissions remain host-owned."""
    if config:
        raise ValueError("DataAgent package settings are not supported during source migration; pass business configuration to DataAgentComponents explicitly.")
    registry.service(DataAgentComponents())
    try:
        supported = registry.service_ability(DataAgentServiceAbilityContribution())
    except AttributeError:
        supported = False
    if supported is not True:
        raise ValueError("DataAgent requires a host that supports service_ability contributions")
    logger.info("DataAgent extension installed: service_ability contribution 'data-agent' active")
