"""评测脚本的通用工具函数"""

from __future__ import annotations

import re
import unicodedata
from typing import Any


def dataset_item_get(item: Any, key: str) -> Any:
    """读取 Langfuse DatasetItem 或本地字典中的字段。

    Args:
        item: Langfuse DatasetItem 对象或同结构字典。
        key: 字段名，例如 ``input``、``expected_output``、``metadata``。

    Returns:
        字段值；缺失时返回 ``None``。
    """
    if isinstance(item, dict):
        return item.get(key)
    return getattr(item, key, None)


def content_text(content: Any) -> str:
    """把 Gateway 消息内容统一为可读文本。

    Args:
        content: 字符串、内容块列表、带 ``text`` 的字典或其他值。

    Returns:
        拼接后的文本；``None`` 返回空字符串。
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        return "\n".join(parts)
    if isinstance(content, dict):
        for key in ("text", "content"):
            value = content.get(key)
            if isinstance(value, str):
                return value
    return "" if content is None else str(content)


def normalize_slot_text(text: str) -> str:
    """规范化槽位文本，供规则匹配使用。

    统一全角/半角、大小写和常见中英文标点，只用于规则口径；
    业务语义等价仍由 LLM Judge 判断。

    Args:
        text: 原始槽位文本。

    Returns:
        去掉空白和常见标点后的规范化文本。
    """
    normalized = unicodedata.normalize("NFKC", str(text))
    return re.sub(
        r"[\s,，。；;：:、!?！？（）()\[\]【】\"'“”‘’]+", "", normalized
    ).lower()
