"""Build DataAgent's business prompt from ordered package resources."""

from functools import lru_cache
from importlib.resources import files

PROMPT_LAYERS = ("soul.md", "intent_route.md", "clarification.md", "retrieval_guide.md")


@lru_cache(maxsize=1)
def build_data_agent_prompt() -> str:
    """Read every business layer from the installed package, independent of cwd.

    Prompt edits take effect after restarting the Gateway. Missing or empty
    layers fail the DataAgent build so it cannot silently use a partial policy.
    """
    root = files("data_agent.prompts")
    sections: list[str] = []
    for filename in PROMPT_LAYERS:
        content = root.joinpath(filename).read_text(encoding="utf-8-sig").strip()
        if not content:
            raise ValueError(f"DataAgent prompt layer is empty: {filename}")
        sections.append(f"<!-- data_agent/prompts/{filename} -->\n{content}")
    return "\n\n".join(sections)
