"""Business thread-state schema without modifying native thread fields."""

from __future__ import annotations

from functools import cache
from typing import Annotated, TypedDict, get_type_hints

from deerflow.agents.thread_state import ThreadState, get_thread_state_schema
from deerflow.config.database_config import CheckpointChannelMode

from data_agent.service.contracts import ServiceState
from data_agent.service.registry import merge_service_states


class DataAgentThreadState(ThreadState):
    service_states: Annotated[list[ServiceState], merge_service_states]


@cache
def get_data_agent_thread_state_schema(mode: CheckpointChannelMode, snapshot_frequency: int | None = None) -> type:
    """Extend the host's effective schema, including its delta message channel.

    The assembler and CheckpointStateAccessor must both receive this schema.
    Business middleware schemas must declare the same service_states reducer.
    No host reducer registry or global schema is changed by this helper.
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
