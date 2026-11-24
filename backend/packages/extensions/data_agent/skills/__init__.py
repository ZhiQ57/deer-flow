"""DataAgent service-skill support.

The package is split so importing the settings models does not pull in the
LangChain tool stack:

* :mod:`data_agent.skills.models` — ``service_skill`` and ``skill_config`` models
* :mod:`data_agent.skills.registry` — process-memory private skill registry
* :mod:`data_agent.skills.tool` — on-demand ``load_service_skill`` tool
* :mod:`data_agent.skills.prompt` — capability index rendered into the prompt
* :mod:`data_agent.skills.public_skills` — public allowlist resolution
"""

from __future__ import annotations

__all__ = [
    "models",
    "prompt",
    "public_skills",
    "registry",
    "tool",
]
