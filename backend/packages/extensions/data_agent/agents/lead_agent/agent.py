"""DataAgent lead 运行的 Gateway 装配桥。

官方 ``assemble_lead_agent`` 仍是唯一装配器。本模块只构造 Gateway 在
``agent_name="data-agent"`` 请求中追加的配置式中间件描述：不创建图、不判断
请求准入，也不影响默认、bootstrap、子代理或私人 Agent 的运行路径。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from deerflow.config.extensions_config import ConfiguredMiddlewareSpec

#: 唯一持有 DataAgent 中间件类路径的位置。修改时必须与包内模块移动同步。
DATA_AGENT_MIDDLEWARE_CLASS_PATH = "data_agent.agents.middlewares.runtime_middleware:DataAgentRuntimeMiddleware"


def build_data_agent_middleware_spec(service_ability: Mapping[str, Any]) -> ConfiguredMiddlewareSpec:
    """构造只应用于 DataAgent lead 运行的中间件描述。

    Args:
        service_ability: 已通过 ``DataAgentServiceAbilityConfig`` 校验的能力配置，
            以 JSON 兼容字典传入，写入本次装配配置的副本。

    Returns:
        追加到本次 ``AppConfig`` 副本的 ``ConfiguredMiddlewareSpec``。
    """
    return ConfiguredMiddlewareSpec(
        class_path=DATA_AGENT_MIDDLEWARE_CLASS_PATH,
        kwargs={"service_ability": dict(service_ability)},
        apply_to="lead",
    )
