"""Tests for the local Langfuse reasoning compatibility patch."""

from __future__ import annotations

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage

from deerflow.tracing import langfuse_reasoning_compat as compat


class _FakeHandler:
    """Minimal stand-in for langfuse.langchain.CallbackHandler."""

    def __init__(self, **kwargs):
        pass

    def _convert_message_to_dict(self, message):
        return {
            "role": "user" if isinstance(message, HumanMessage) else "assistant",
            "content": message.content,
            "additional_kwargs": dict(message.additional_kwargs),
        }


def _patched_handler() -> _FakeHandler:
    return compat.apply_reasoning_compat(_FakeHandler())


def test_reasoning_content_is_lifted_to_thinking() -> None:
    message = AIMessage(
        content="final answer",
        additional_kwargs={"reasoning_content": "step 1 ... step 2"},
    )

    data = _patched_handler()._convert_message_to_dict(message)

    assert data["thinking"] == [{"type": "thinking", "content": "step 1 ... step 2"}]
    # The raw field stays available in the JSON view.
    assert data["additional_kwargs"]["reasoning_content"] == "step 1 ... step 2"


def test_streaming_chunk_reasoning_is_lifted() -> None:
    chunk = AIMessageChunk(
        content="",
        additional_kwargs={"reasoning_content": "streamed thought"},
    )

    data = _patched_handler()._convert_message_to_dict(chunk)

    assert data["thinking"] == [{"type": "thinking", "content": "streamed thought"}]


def test_vllm_reasoning_list_is_normalized() -> None:
    message = AIMessage(
        content="answer",
        additional_kwargs={
            "reasoning": [
                {"type": "text", "text": "step one. "},
                {"type": "text", "text": "step two."},
            ]
        },
    )

    data = _patched_handler()._convert_message_to_dict(message)

    assert data["thinking"] == [{"type": "thinking", "content": "step one. step two."}]


def test_vllm_reasoning_mapping_is_normalized() -> None:
    message = AIMessage(
        content="answer",
        additional_kwargs={"reasoning": {"content": "mapped thought"}},
    )

    data = _patched_handler()._convert_message_to_dict(message)

    assert data["thinking"] == [{"type": "thinking", "content": "mapped thought"}]


def test_reasoning_content_wins_over_reasoning() -> None:
    message = AIMessage(
        content="answer",
        additional_kwargs={
            "reasoning_content": "preferred",
            "reasoning": "fallback",
        },
    )

    data = _patched_handler()._convert_message_to_dict(message)

    assert data["thinking"] == [{"type": "thinking", "content": "preferred"}]


def test_empty_reasoning_does_not_add_thinking() -> None:
    message = AIMessage(content="answer", additional_kwargs={"reasoning_content": ""})

    data = _patched_handler()._convert_message_to_dict(message)

    assert "thinking" not in data


def test_non_ai_message_is_unchanged() -> None:
    message = HumanMessage(content="question")

    data = _patched_handler()._convert_message_to_dict(message)

    assert "thinking" not in data
    assert data["role"] == "user"


def test_disabled_flag_leaves_handler_untouched(monkeypatch) -> None:
    monkeypatch.setenv(compat.COMPAT_ENV_VAR, "0")
    handler = _FakeHandler()
    original = handler._convert_message_to_dict

    compat.apply_reasoning_compat(handler)

    assert handler._convert_message_to_dict == original


def test_double_apply_does_not_double_wrap() -> None:
    handler = compat.apply_reasoning_compat(_FakeHandler())
    original = handler._convert_message_to_dict
    compat.apply_reasoning_compat(handler)

    assert handler._convert_message_to_dict == original


def test_factory_decorates_the_stock_handler(monkeypatch) -> None:
    from deerflow.tracing import factory

    class FakeLangfuse:
        def __init__(self, **kwargs):
            pass

    monkeypatch.setattr("langfuse.Langfuse", FakeLangfuse)
    monkeypatch.setattr("langfuse.langchain.CallbackHandler", _FakeHandler)

    config = type(
        "LangfuseCfg",
        (),
        {
            "secret_key": "sk-lf-test",
            "public_key": "pk-lf-test",
            "host": "http://langfuse.test",
        },
    )()

    handler = factory._create_langfuse_handler(config)
    data = handler._convert_message_to_dict(AIMessage(content="answer", additional_kwargs={"reasoning_content": "thought"}))

    assert data["thinking"] == [{"type": "thinking", "content": "thought"}]
