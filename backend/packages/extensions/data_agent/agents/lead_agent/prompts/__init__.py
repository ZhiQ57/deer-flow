"""分层业务提示词资源。

模块导入时一次性读取目录内全部 Markdown 提示词并登记到 ``PROMPT_TEXTS``；
运行期引用只读内存，不再触发文件 IO。提示词修改在 Gateway 重启后生效。

缺文件或空层会让登记失败，避免静默使用不完整的业务规则。
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from importlib.resources import files
from importlib.resources.abc import Traversable
from types import MappingProxyType
from typing import Final

PROMPT_RESOURCE_PACKAGE: Final = __name__
PROMPT_SUFFIX: Final = ".md"

# 注册表本体保持可变，``PROMPT_TEXTS`` 是它的实时只读视图；重新登记只替换内容，
# 已导入 ``PROMPT_TEXTS`` 的模块仍能看到最新提示词。
_PROMPT_TEXTS: dict[str, str] = {}
PROMPT_TEXTS: Final[Mapping[str, str]] = MappingProxyType(_PROMPT_TEXTS)


def _discover_prompt_files(root: Traversable) -> tuple[str, ...]:
    """列出目录内全部 Markdown 文件，按文件名排序以保证错误信息稳定。"""
    return tuple(sorted(entry.name for entry in root.iterdir() if entry.is_file() and entry.name.endswith(PROMPT_SUFFIX)))


def read_prompt_texts(
    *,
    filenames: Iterable[str] | None = None,
    root: Traversable | None = None,
) -> dict[str, str]:
    """读取提示词正文，返回以文件名为键的可变映射。

    Args:
        filenames: 要读取的文件名及顺序；省略时读取目录内全部 ``.md``。
        root: 提示词目录；省略时读取安装包资源。测试可传入临时目录。

    Returns:
        去掉 BOM 和首尾空白的正文，键为文件名。

    Raises:
        FileNotFoundError: 指定的层文件不存在。
        ValueError: 目录内没有提示词，或某一层为空。
    """
    prompt_root = files(PROMPT_RESOURCE_PACKAGE) if root is None else root
    ordered = tuple(filenames) if filenames is not None else _discover_prompt_files(prompt_root)
    if not ordered:
        raise ValueError(f"No DataAgent prompt layers found in {PROMPT_RESOURCE_PACKAGE}")

    texts: dict[str, str] = {}
    for filename in ordered:
        content = prompt_root.joinpath(filename).read_text(encoding="utf-8-sig").strip()
        if not content:
            raise ValueError(f"DataAgent prompt layer is empty: {filename}")
        texts[filename] = content
    return texts


def register_prompt_texts(
    *,
    filenames: Iterable[str] | None = None,
    root: Traversable | None = None,
) -> Mapping[str, str]:
    """读取并登记提示词；返回实时只读视图。

    先完成读取再替换注册表，读取失败时保留上一份可用内容。
    """
    texts = read_prompt_texts(filenames=filenames, root=root)
    _PROMPT_TEXTS.clear()
    _PROMPT_TEXTS.update(texts)
    return PROMPT_TEXTS


def ensure_prompt_texts(
    *,
    filenames: Iterable[str] | None = None,
    root: Traversable | None = None,
) -> Mapping[str, str]:
    """返回已登记文本；注册表为空时按 ``filenames`` / ``root`` 重新登记。"""
    if not _PROMPT_TEXTS:
        return register_prompt_texts(filenames=filenames, root=root)
    return PROMPT_TEXTS


def clear_prompt_texts() -> None:
    """清空注册表，下一次引用会重新读取资源。"""
    _PROMPT_TEXTS.clear()


# 导入时完成登记：Gateway 启动后引用提示词只读内存。
register_prompt_texts()

__all__ = [
    "PROMPT_RESOURCE_PACKAGE",
    "PROMPT_TEXTS",
    "clear_prompt_texts",
    "ensure_prompt_texts",
    "read_prompt_texts",
    "register_prompt_texts",
]
