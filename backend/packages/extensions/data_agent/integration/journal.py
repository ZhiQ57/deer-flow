"""Persistence policy for hidden DataAgent intent-approval replies.

RunJournal and checkpoint-history seeding currently call a module-level host
predicate, so subclassing RunJournal cannot replace this policy. The host must
provide a generic hidden-response-source or persistence-predicate hook at BOTH
call sites. These helpers implement the policy; importing them changes no run,
checkpoint, event store or pause state machine.
"""

from __future__ import annotations

from collections.abc import Iterable

from langchain_core.messages import BaseMessage, HumanMessage

from .human_input import read_human_input_response

PERSISTED_HIDDEN_HUMAN_INPUT_RESPONSE_SOURCES = frozenset({"ask_clarification", "ask_intent_approval", "sandbox_network"})


def with_intent_approval_source(sources: Iterable[str]) -> frozenset[str]:
    """Add the local source while preserving host-owned response sources."""
    return frozenset(sources) | {"ask_intent_approval"}


def should_persist_human_input_message(
    message: BaseMessage,
    *,
    hidden_response_sources: Iterable[str] = PERSISTED_HIDDEN_HUMAN_INPUT_RESPONSE_SOURCES,
) -> bool:
    """Keep the exact host filtering rule with the extra approval source.

    A legacy summary stays excluded. Visible human input is kept. Hidden human
    input needs valid structured response metadata and an allowed source. The
    policy does not decide whether an approval grants permission to execute.
    """
    if not isinstance(message, HumanMessage):
        return False
    if message.name == "summary":
        return False
    if message.additional_kwargs.get("hide_from_ui") is not True:
        return True
    response = read_human_input_response(message.additional_kwargs)
    return response is not None and response["source"] in hidden_response_sources
