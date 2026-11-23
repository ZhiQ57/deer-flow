"""业务线程状态 schema；不修改官方线程字段。"""

from __future__ import annotations

from functools import cache
from typing import Annotated, TypedDict, get_type_hints

from data_agent.service.contracts import ServiceState
from data_agent.service.registry import merge_service_states
from deerflow.agents.thread_state import ThreadState, get_thread_state_schema
from deerflow.config.database_config import CheckpointChannelMode


class DataAgentThreadState(ThreadState):
    """在官方线程状态上增加业务服务状态。"""

    service_states: Annotated[list[ServiceState], merge_service_states]


@cache
def get_data_agent_thread_state_schema(mode: CheckpointChannelMode, snapshot_frequency: int | None = None) -> type:
    """扩展官方有效 schema，并保留 delta 模式的消息通道。

    装配器和 ``CheckpointStateAccessor`` 必须接收同一份 schema；业务中间件
    也必须声明相同的 ``service_states`` reducer。该函数不修改官方 reducer
    注册表或全局 schema。
    """
    if mode != "delta":
        return DataAgentThreadState
    native_schema = get_thread_state_schema(mode, snapshot_frequency)
    annotations = get_type_hints(native_schema, include_extras=True)
    annotations["service_states"] = Annotated[list[ServiceState], merge_service_states]
    return TypedDict(
        f"DataAgent{native_schema.__name__}",
        annotations,
        total=getattr(native_schema, "__total__", True),
    )
