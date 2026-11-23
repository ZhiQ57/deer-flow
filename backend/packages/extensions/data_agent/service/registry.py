"""DataAgent service ability 注册表。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from data_agent.service.contracts import ServiceAbilityAdapter, ServiceState, StateMerger
from data_agent.service.service_ability import DataAgentServiceAbility
from data_agent.service.service_config import DataAgentServiceAbilityConfig
from data_agent.service.service_state import merge_data_agent_state

if TYPE_CHECKING:
    from deerflow.config.agents_config import AgentConfig

__all__ = [
    "merge_service_states",
    "resolve_nested_service_ability_safely",
    "resolve_service_ability_safely",
]


@dataclass(frozen=True)
class ServiceAbilitySpec:
    """一个业务能力的配置类、适配器和状态合并器。

    Attributes:
        config_cls: 校验业务配置的 Pydantic 模型。
        adapter_cls: 提供给宿主的业务能力适配器。
        state_merger: 可选的业务状态合并函数。
    """

    config_cls: type[BaseModel]
    adapter_cls: type[ServiceAbilityAdapter]
    state_merger: StateMerger | None = None


# 能力选择名与持久化状态名统一为 data-agent。
_SERVICE_ABILITY_REGISTRY: dict[str, ServiceAbilitySpec] = {
    "data-agent": ServiceAbilitySpec(
        config_cls=DataAgentServiceAbilityConfig,
        adapter_cls=DataAgentServiceAbility,
        state_merger=merge_data_agent_state,
    ),
}


def resolve_nested_service_ability_safely(agent_config: AgentConfig | None) -> ServiceAbilityAdapter | None:
    """只从 ``AgentConfig.service_ability`` 嵌套块解析 service ability。

    该方法专门给 custom agent 的 ``config.yaml`` 使用，不把整份 AgentConfig
    直接喂给业务配置模型，避免 ``name``、``model``、``tool_groups`` 等外层字段
    混入业务配置。

    Args:
        agent_config: 已加载的 Agent 配置；没有嵌套能力块时返回 None。

    Returns:
        已校验的业务能力适配器，或 None。

    Raises:
        ValueError: 能力名缺失、不受支持，或业务配置校验失败。
    """
    if agent_config is None:
        return None

    raw_service_ability = getattr(agent_config, "service_ability", None)
    if raw_service_ability is None:
        return None

    if isinstance(raw_service_ability, BaseModel):
        raw_service_ability = raw_service_ability.model_dump(exclude_none=True)
    elif not isinstance(raw_service_ability, Mapping):
        raise ValueError("AgentConfig.service_ability 必须是字典或 Pydantic 模型")

    service_name = str(raw_service_ability.get("service_name") or raw_service_ability.get("type") or "").strip()
    if not service_name:
        raise ValueError("AgentConfig.service_ability 缺少 service_name 或 type")

    spec = _SERVICE_ABILITY_REGISTRY.get(service_name)
    if spec is None:
        raise ValueError(f"不支持的 service_ability: {service_name}")

    config = spec.config_cls.model_validate(raw_service_ability)
    return spec.adapter_cls(config)


def resolve_service_ability_safely(agent_config: AgentConfig | Mapping[str, Any] | None) -> ServiceAbilityAdapter | None:
    """安全解析 custom-agent 的 service ability。

    Args:
        agent_config: 包含 ``service_name`` 或 ``type`` 的能力配置；也接受
            已加载的 AgentConfig。

    Returns:
        已解析的业务能力适配器；没有能力块或名称不受支持时返回 None。

    Raises:
        ValueError: 业务配置存在但校验失败。
    """
    if agent_config is None:
        return None

    if isinstance(agent_config, Mapping):
        name = agent_config.get("service_name") or agent_config.get("type")
    else:
        name = getattr(agent_config, "service_name", None)

    spec = _SERVICE_ABILITY_REGISTRY.get(name)
    if spec is None:
        return None

    try:
        config = spec.config_cls.model_validate(agent_config)
        return spec.adapter_cls(config)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} 的 service_ability 解析失败: {exc}") from exc


def merge_service_states(
    existing: list[ServiceState] | None,
    updates: list[ServiceState] | None,
) -> list[ServiceState]:
    """合并 ``service_states``，并按业务名保持最近更新顺序。

    Args:
        existing: 当前线程中的业务状态列表。
        updates: 本次更新写入的业务状态列表。

    Returns:
        合并后的业务状态列表；被业务合并器拒绝的更新会被丢弃。

    Raises:
        ValueError: 业务状态缺少 ``service_name``。
    """
    active: dict[str, ServiceState] = {}

    for state in [*(existing or []), *(updates or [])]:
        service_name = state["service_name"].strip()

        if not service_name:
            raise ValueError("service_name 不能为空")

        if state.get("clear"):
            active.pop(service_name, None)
            continue

        incoming = {
            **state,
            "service_name": service_name,
        }
        incoming.pop("clear", None)

        spec = _SERVICE_ABILITY_REGISTRY.get(service_name)
        merger = spec.state_merger if spec is not None else None
        merged = merger(active.get(service_name), incoming) if merger is not None else incoming

        if merged is None:
            continue

        # 重新插入，使最近更新的业务位于末尾。
        active.pop(service_name, None)
        active[service_name] = merged

    return list(active.values())
