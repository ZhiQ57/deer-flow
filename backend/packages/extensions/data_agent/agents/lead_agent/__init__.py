"""DataAgent lead-agent package.

``build_data_agent`` lives in ``agent.py`` and is imported lazily so a caller
that only needs the prompt resource does not resolve the provider callable.
"""

from __future__ import annotations

from typing import Any

from data_agent.agents.lead_agent.prompt import PROMPT_LAYERS, build_data_agent_prompt

__all__ = ["PROMPT_LAYERS", "build_data_agent", "build_data_agent_prompt"]


def __getattr__(name: str) -> Any:
    if name == "build_data_agent":
        from data_agent.agents.lead_agent.agent import build_data_agent

        return build_data_agent
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
