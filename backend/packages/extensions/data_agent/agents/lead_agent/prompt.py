"""按固定顺序从安装包资源构建 DataAgent 业务提示词。"""

from functools import lru_cache
from importlib.resources import files

PROMPT_LAYERS = ("soul.md", "intent_route.md", "clarification.md", "retrieval_guide.md")


@lru_cache(maxsize=1)
def build_data_agent_prompt() -> str:
    """读取四层业务提示词，路径不依赖当前工作目录。

    提示词修改在 Gateway 重启后生效。缺失或空层会使 DataAgent 装配失败，
    避免静默使用不完整的业务规则。
    """
    root = files("data_agent.prompts")
    sections: list[str] = []
    for filename in PROMPT_LAYERS:
        content = root.joinpath(filename).read_text(encoding="utf-8-sig").strip()
        if not content:
            raise ValueError(f"DataAgent prompt layer is empty: {filename}")
        sections.append(f"<!-- data_agent/prompts/{filename} -->\n{content}")
    return "\n\n".join(sections)
