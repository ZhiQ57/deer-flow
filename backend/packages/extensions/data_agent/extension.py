"""通过扩展服务合同发布 DataAgent 业务构建器。

宿主仍负责准入和装配。注册只激活被 Agent 定义显式选中的业务能力，不会为
默认或私人 Agent 运行添加工具或拦截中间件。官方 harness 尚未实现
``registry.service_ability``，因此本入口当前是合同的合规性表面，不要将包加入
``config.yaml`` 的 ``plugins:``。
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from deerflow_extension_api import ExtensionRegistry, ExtensionService, extension

__all__ = ["DataAgentComponents", "DataAgentServiceAbilityContribution", "install"]

logger = logging.getLogger(__name__)


class DataAgentComponents(ExtensionService):
    """为显式选中的 DataAgent 运行构建业务组件。"""

    @staticmethod
    def parse_config(raw: Mapping[str, Any]):
        """在构建适配器前校验业务配置。"""
        from data_agent.service.service_config import DataAgentServiceAbilityConfig

        return DataAgentServiceAbilityConfig.model_validate(raw)

    def build_ability(self, raw: Mapping[str, Any]):
        """返回迁移后的工具、中间件和公开 metadata 构建器。"""
        from data_agent.service.service_ability import DataAgentServiceAbility

        return DataAgentServiceAbility(self.parse_config(raw))

    def merge_state(self, current: Mapping[str, Any] | None, incoming: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """应用迁移后的 DataAgent 状态转移合同。"""
        from data_agent.service.service_state import merge_data_agent_state

        return merge_data_agent_state(current, incoming)


class DataAgentServiceAbilityContribution:
    """由 Agent 定义按名称选择的宿主侧 service ability 贡献。"""

    name = "data-agent"
    # 持久化状态名与能力选择名统一为 data-agent。
    state_names = ("data-agent",)

    def build(self, raw_config: Mapping[str, Any]):
        """校验业务配置后构建 DataAgent 适配器。"""
        logger.info("DataAgent extension service ability selected (service_name=%s)", raw_config.get("service_name") or raw_config.get("type") or "data-agent")
        return DataAgentComponents().build_ability(raw_config)

    def merge_state(self, current: Mapping[str, Any] | None, incoming: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """通过迁移后的实现合并 DataAgent 状态。"""
        return DataAgentComponents().merge_state(current, incoming)


@extension(api="0.2.11", name="data-agent")
def install(registry: ExtensionRegistry, config: Mapping[str, Any]) -> None:
    """注册构建器；运行时选择和权限仍由宿主负责。"""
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
