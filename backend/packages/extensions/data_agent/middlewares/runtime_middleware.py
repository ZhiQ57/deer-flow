"""DataAgent's active middleware for the native configured-middleware seam."""

from __future__ import annotations

import logging
import re
from hashlib import sha256
from typing import Any

from langchain.agents.middleware.types import ModelRequest
from langchain_core.messages import SystemMessage

from data_agent.middlewares.query_labels_middleware import QueryLabelsMiddleware
from data_agent.prompts import build_data_agent_prompt
from data_agent.service.data_query.service_config import DataAgentServiceAbilityConfig
from data_agent.tools.query_labels_tool import publish_query_labels_tool

logger = logging.getLogger(__name__)

# Match only the native standalone SOUL block; '<soul>' also occurs in prose.
_SOUL_BLOCK = re.compile(r"^<soul>\r?\n.*?^</soul>[ \t]*(?:\r?\n|$)", re.MULTILINE | re.DOTALL)


class DataAgentRuntimeMiddleware(QueryLabelsMiddleware):
    """Declare the labels tool for host authorization and inject package prompts.

    This is loaded only for the selected DataAgent lead graph. Native host
    middleware still owns tool authorization, model policy, clarification and
    checkpoint state.
    """

    def __init__(self, service_ability: dict[str, Any]) -> None:
        config = DataAgentServiceAbilityConfig.model_validate(service_ability)
        super().__init__()
        self._service_ability = config
        self.tools = [publish_query_labels_tool]
        self._business_prompt = build_data_agent_prompt()
        self._prompt_sha256 = sha256(self._business_prompt.encode("utf-8")).hexdigest()
        logger.info("DataAgent extension runtime active (prompt_sha256=%s, layers=soul,intent_route,clarification,retrieval_guide)", self._prompt_sha256)

    def release_policy_parameters(self) -> dict[str, object]:
        return {"prompt_sha256": self._prompt_sha256, "prompt_transform": "replace-native-soul-v1"}

    def _with_business_prompt(self, request: ModelRequest) -> ModelRequest:
        original = request.system_message
        content = original.content if original is not None else ""
        if isinstance(content, str):
            transformed = _SOUL_BLOCK.sub("", content, count=1).rstrip()
            content = f"{transformed}\n\n{self._business_prompt}".lstrip()
        else:
            # Keep structured/nontext blocks and provider-specific metadata intact.
            blocks = []
            removed = False
            for block in content:
                if isinstance(block, str):
                    text, count = _SOUL_BLOCK.subn("", block, count=1) if not removed else (block, 0)
                    blocks.append(text)
                    removed = removed or bool(count)
                elif isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                    text, count = _SOUL_BLOCK.subn("", block["text"], count=1) if not removed else (block["text"], 0)
                    blocks.append({**block, "text": text})
                    removed = removed or bool(count)
                else:
                    blocks.append(block)
            content = [*blocks, {"type": "text", "text": self._business_prompt}]
        system_message = original.model_copy(update={"content": content}) if original is not None else SystemMessage(content=content)
        return request.override(system_message=system_message)

    def wrap_model_call(self, request, handler):
        return handler(self._with_business_prompt(request))

    async def awrap_model_call(self, request, handler):
        return await handler(self._with_business_prompt(request))
