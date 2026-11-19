"""LOCAL COMPAT PATCH: expose LangChain reasoning as a Langfuse Thinking block.

Why this file exists
--------------------
DeerFlow's OpenAI-compatible model adapters (``PatchedChatDeepSeek``,
``VllmChatModel``, ``PatchedChatMiMo``, ``PatchedChatStepFun``,
``PatchedChatMiniMax``, the Codex adapter, and the DataAgent
``QwenChatModel``) keep model reasoning in

    AIMessage.additional_kwargs["reasoning_content"]  (or ["reasoning"])

Langfuse's LangChain ``CallbackHandler`` copies ``additional_kwargs`` into the
generation output as-is, but Langfuse's Formatted view only renders a
message-level ``thinking`` array:

    "thinking": [{"type": "thinking", "content": "..."}]

So the reasoning is recorded (visible in the raw JSON view) yet invisible in
the Formatted view. See https://github.com/langfuse/langfuse/issues/20099.

This module decorates the stock handler instance created by
``tracing/factory.py``: it wraps ``_convert_message_to_dict`` and lifts the
reasoning string into that ``thinking`` field without touching
``additional_kwargs``, so the raw view keeps its original data.

Removal / merge policy
----------------------
This is intentionally a NEW file plus a marked block in ``tracing/factory.py``;
no existing upstream line is replaced. When DeerFlow or Langfuse renders
``reasoning_content`` natively:

1. Delete this file.
2. Delete the block between ``LOCAL PATCH: langfuse-reasoning-compat`` markers
   in ``tracing/factory.py``.
3. Delete ``backend/tests/test_tracing_langfuse_reasoning_compat.py``.

The factory block is import-guarded, so deleting this module alone is already
safe during a merge. Set ``DEERFLOW_LANGFUSE_REASONING_COMPAT=0`` to disable the
patch at runtime without editing code.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage

logger = logging.getLogger(__name__)

#: Runtime kill switch. Any of 0/false/no/off disables the local patch.
COMPAT_ENV_VAR = "DEERFLOW_LANGFUSE_REASONING_COMPAT"

_FALSY_VALUES = frozenset({"0", "false", "no", "off"})

#: Instance marker so a second apply does not double-wrap the method.
_APPLIED_ATTR = "_deerflow_langfuse_reasoning_compat_applied"


def _is_enabled() -> bool:
    return os.environ.get(COMPAT_ENV_VAR, "1").strip().lower() not in _FALSY_VALUES


def _reasoning_to_text(value: Any) -> str:
    """Best-effort conversion of a provider reasoning value to plain text.

    Mirrors ``deerflow.models.vllm_provider._reasoning_to_text`` without
    importing that module: ``tracing`` sits below ``models`` in the import
    graph, and a module-level import would create a package cycle. vLLM may
    send a string, a list of text parts, or a dict; the other adapters send a
    string.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_reasoning_to_text(item) for item in value)
    if isinstance(value, dict):
        for key in ("text", "content", "reasoning", "thinking"):
            if key in value:
                text = _reasoning_to_text(value[key])
                if text:
                    return text
        try:
            return json.dumps(value, ensure_ascii=False)
        except TypeError:
            return str(value)
    return str(value)


def _extract_reasoning(message: AIMessage) -> str:
    """Return the first non-empty reasoning value carried by *message*."""
    additional_kwargs = getattr(message, "additional_kwargs", None) or {}
    # ``reasoning_content`` is what ChatDeepSeek/MiMo/StepFun/MiniMax/Codex and
    # the DataAgent Qwen adapter set; ``reasoning`` is vLLM's wire field.
    for key in ("reasoning_content", "reasoning"):
        if key not in additional_kwargs:
            continue
        text = _reasoning_to_text(additional_kwargs[key])
        if text.strip():
            return text
    return ""


def _add_thinking(message: Any, data: Any) -> Any:
    """Add a top-level ``thinking`` part to a serialized AIMessage."""
    if not isinstance(message, AIMessage) or not isinstance(data, dict):
        return data
    reasoning = _extract_reasoning(message)
    if reasoning:
        # ``setdefault`` keeps a future handler version's own thinking output
        # intact; this patch only fills the gap.
        data.setdefault("thinking", [{"type": "thinking", "content": reasoning}])
    return data


def apply_reasoning_compat(handler: Any) -> Any:
    """Decorate a Langfuse LangChain handler instance in place.

    The stock handler is created exactly as upstream does; this only wraps its
    ``_convert_message_to_dict``. Handlers without that method (e.g. test
    doubles or a future handler rewrite) are returned unchanged.
    """
    if not _is_enabled():
        logger.debug("Langfuse reasoning compatibility patch disabled via %s", COMPAT_ENV_VAR)
        return handler

    original: Callable[[Any], Any] | None = getattr(handler, "_convert_message_to_dict", None)
    if original is None or getattr(handler, _APPLIED_ATTR, False):
        return handler

    def _convert_message_to_dict(message: Any) -> Any:
        return _add_thinking(message, original(message))

    # Instance-level replacement: the closure already captures the bound
    # original, so no descriptor binding is needed on the replacement.
    setattr(handler, "_convert_message_to_dict", _convert_message_to_dict)
    setattr(handler, _APPLIED_ATTR, True)
    return handler
