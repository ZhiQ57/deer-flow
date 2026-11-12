"""Business tool-call restrictions using the host's provider-safe cloning."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from deerflow.agents.middlewares.tool_call_metadata import clone_ai_message_with_tool_calls
from langchain_core.messages import AIMessage


def keep_first_matching_tool_call(
    state: Mapping[str, Any],
    matches: Callable[[Mapping[str, Any]], bool],
) -> dict[str, Any] | None:
    """Keep one matching call on the latest response, preserving other tools."""
    messages = state.get("messages")
    if not isinstance(messages, list) or not messages or not isinstance(messages[-1], AIMessage):
        return None
    message = messages[-1]
    retained = []
    matched = False
    for call in message.tool_calls:
        if matches(call):
            if matched:
                continue
            matched = True
        retained.append(call)
    if len(retained) == len(message.tool_calls):
        return None
    return {"messages": [clone_ai_message_with_tool_calls(message, retained)]}
