"""DataAgent 业务提示词：中文主模板整体接管，并按需填入 DeerFlow 原生段落。

``default_system.md`` 是唯一的根模板：身份、防注入与保密声明、思考与回复风格、
工作区、引用和关键提醒全部由本包的中文 Markdown 提供，``<role>`` 就是根结构。
模板中的 ``{{slot}}`` 占位符在装配时填入：

* 业务层槽位 ``{{intent_transfer}}``、``{{clarification_system}}``、
  ``{{task_workflow}}``、``{{skill_workflow}}`` 来自同目录 Markdown，导入时
  登记并在进程内缓存；
* DeerFlow 原生特性槽位（技能、记忆工具、延迟工具、MCP 路由提示、子代理、
  ACP 与自定义挂载、脚本指引、技能优先提醒）调用 harness 的 section builder
  生成；特性未启用时返回空字符串，不占 Token；
* 交互模式槽位随 ``RunInteractionPolicy`` 切换：交互运行使用中文业务澄清层，
  非交互运行改用 harness 的自主假设提示。

``<current_date>``、``<memory>``、``<project>``、``<client_context>`` 和
``<todo_list_system>`` 不写入模板：它们由 DynamicContextMiddleware、
DurableContextMiddleware 与 TodoMiddleware 在请求期注入。静态副本会与运行期
事实冲突（写死的日期）或诱导模型调用未绑定的工具（计划模式关闭时的
``write_todos``）。宿主 ``lead_prompt_overlay`` 在渲染末尾显式执行。

渲染只对已声明的槽位做单次替换，不使用 ``str.format``：提示词正文可能包含
``{title, url, snippet}`` 这类单花括号示例，宿主大写占位符也会原样保留，直到
宿主替换。
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import TYPE_CHECKING

from data_agent.agents.lead_agent.prompts import (
    PROMPT_RESOURCE_PACKAGE,
    clear_prompt_texts,
    ensure_prompt_texts,
)
from deerflow.agents.interaction_policy import RunInteractionPolicy
from deerflow.agents.lead_agent.prompt import (
    _build_acp_section,
    _build_custom_mounts_section,
    _build_memory_tool_section,
    _build_subagent_section,
    get_skills_prompt_section,
)
from deerflow.config.subagents_config import (
    clamp_subagent_concurrency,
    effective_subagent_concurrency,
    effective_total_subagents_per_run,
)
from deerflow.tools.builtins.tool_search import get_deferred_tools_prompt_section

if TYPE_CHECKING:
    from deerflow.config.app_config import AppConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PromptLayer:
    """一个业务提示词层：文件名、根标签与职责。"""

    filename: str
    tag: str
    purpose: str


# 第一层是根模板，其余层按 ``{{<文件名去后缀>}}`` 槽位注入。
# 新增业务槽位层只需在此登记，并在模板中加入同名占位符、在 prompts/ 下放入 Markdown。
PROMPT_LAYER_SPECS: tuple[PromptLayer, ...] = (
    PromptLayer("default_system.md", "role", "身份、边界、输出结构与全部模板槽位"),
    PromptLayer("intent_transfer.md", "intent_transfer", "七类意图标签与 next_step 流程"),
    PromptLayer("clarification_system.md", "clarification_system", "歧义澄清与 ask_clarification 合同"),
    PromptLayer("task_workflow.md", "task_workflow", "发布前业务检索、只读查询与结果说明"),
    PromptLayer("skill_workflow.md", "skill_workflow", "复杂分析的业务技能选择、固定流程与技能边界"),
)

# 兼容既有引用：按注入顺序排列的层文件名。
PROMPT_LAYERS: tuple[str, ...] = tuple(layer.filename for layer in PROMPT_LAYER_SPECS)

_TEMPLATE_LAYER = PROMPT_LAYER_SPECS[0]
_SLOT_LAYERS = PROMPT_LAYER_SPECS[1:]

# 只匹配小写开头的槽位名；宿主大写占位符与正文中的示例花括号因此保持原样。
# 替换一次完成，替换值中的花括号不会被再次解析。
_SLOT_PATTERN = re.compile(r"\{\{([a-z][a-z0-9_]*)\}\}")

_BUSINESS_SLOTS: tuple[str, ...] = tuple(layer.filename.removesuffix(".md") for layer in _SLOT_LAYERS)

# 依赖宿主配置或运行授权的原生特性槽位；未启用时由渲染填入空串。
_NATIVE_SLOTS: tuple[str, ...] = (
    "skills_section",
    "memory_tool_section",
    "deferred_tools_section",
    "mcp_routing_hints_section",
    "subagent_section",
    "subagent_thinking",
    "subagent_reminder",
    "acp_and_mounts_section",
    "workspace_scripts_guidance",
    "skill_first_reminder",
)

# 随交互模式切换的槽位。``clarification_system`` 同时是业务层槽位：
# 交互运行注入业务 Markdown，非交互运行注入 harness 的自主假设提示。
_INTERACTION_SLOTS: tuple[str, ...] = (
    "interaction_thinking_guidance",
    "clarification_reminder",
)

_REQUIRED_TEMPLATE_SLOTS: tuple[str, ...] = (*_BUSINESS_SLOTS, *_NATIVE_SLOTS, *_INTERACTION_SLOTS)

_INTERACTIVE_THINKING_GUIDANCE = "- **交互检查：利用现有上下文，并作出合理且可撤销的假设；只有在缺少必要信息或授权时才提问。**"
_INTERACTIVE_CLARIFICATION_REMINDER = "- **澄清**：当缺少重要决策或授权时，继续开展独立工作，并向用户提问。"

_WORKSPACE_SCRIPTS_GUIDANCE_BASH = (
    "- 编写用于读取或创建工作区文件的脚本或命令时，优先使用相对路径，例如 `hello.txt`、`../uploads/data.csv` 和 `../outputs/report.md`。\n- 如果使用相对工作区路径即可完成操作，就避免在生成的脚本中硬编码 `/mnt/user-data/...`。"
)
_WORKSPACE_SCRIPTS_GUIDANCE_NO_BASH = "- 当前未绑定 `bash` 工具：直接得出结果并用 `write_file` 写入文件，不要保存只能等待执行的辅助脚本。"

_SKILL_FIRST_DEFERRED = "- 技能优先：对于复杂任务，先调用 `describe_skill(name)` 检查是否存在匹配的技能，然后使用 `read_file` 加载该技能。\n"
_SKILL_FIRST_LEGACY = "- 技能优先：开始**复杂**任务前，始终先加载相关技能。\n"


def _validate_prompt_texts(texts: Mapping[str, str]) -> None:
    """确认声明的每一层都已登记、模板槽位完整且没有拼写错误。"""
    missing = [layer.filename for layer in PROMPT_LAYER_SPECS if layer.filename not in texts]
    if missing:
        raise ValueError(f"DataAgent prompt layers are not registered: {', '.join(missing)}")

    base = texts[_TEMPLATE_LAYER.filename]
    declared = set(_SLOT_PATTERN.findall(base))
    missing_slots = sorted(set(_REQUIRED_TEMPLATE_SLOTS) - declared)
    if missing_slots:
        raise ValueError(f"DataAgent prompt template is missing slots: {', '.join(missing_slots)}")
    unknown_slots = sorted(declared - set(_REQUIRED_TEMPLATE_SLOTS))
    if unknown_slots:
        raise ValueError(f"DataAgent prompt template declares unknown slots: {', '.join(unknown_slots)}")


@lru_cache(maxsize=1)
def _cached_prompt_layers() -> tuple[str, dict[str, str]]:
    # 注册表通常已在 prompts 导入时填好；缓存失效后按同一资源解析器重新读取，
    # 使 cache_clear() 能重新加载 Markdown，供测试与开发调试使用。
    texts = ensure_prompt_texts(filenames=PROMPT_LAYERS, root=files(PROMPT_RESOURCE_PACKAGE))
    _validate_prompt_texts(texts)
    layers = {layer.filename: texts[layer.filename] for layer in _SLOT_LAYERS}
    return texts[_TEMPLATE_LAYER.filename], layers


def _render_template(template: str, values: Mapping[str, str]) -> str:
    """单次替换已声明的槽位；未知 ``{{...}}`` 保持原样。"""

    def replace(match: re.Match[str]) -> str:
        return values.get(match.group(1), match.group(0))

    return _SLOT_PATTERN.sub(replace, template)


def _subagent_thinking_guidance(n: int, total: int) -> str:
    """``<thinking_style>`` 中的委派检查提醒，与 subagent 段落的上限保持一致。"""
    if n == 1:
        return f"- **委派检查：默认直接执行；仅复杂度本身不是委派理由。每次 `task` 调用前，要求专业能力或上下文隔离带来明确的正向净收益。单次响应绝不发起超过 {n} 次 `task` 调用，本次运行总计不超过 {total} 次。**\n"
    return (
        "- **委派检查：默认直接执行；仅复杂度本身不是委派理由。每次 `task` 调用前，"
        "要求明确的正向净收益；并发调用前，排除子代理间依赖以及重叠的状态或副作用。"
        f"如确需委派，使用最少的子代理，单次响应绝不发起超过 {n} 次 `task` 调用，"
        f"本次运行总计不超过 {total} 次。**\n"
    )


def _subagent_reminder(n: int, total: int) -> str:
    """``<critical_reminders>`` 中的委派提醒，与 subagent 段落的上限保持一致。"""
    benefits = "专业能力或上下文隔离" if n == 1 else "真实的并行加速、专业能力或上下文隔离"
    return (
        f"- **按收益委派**：默认直接执行。只有当 `task` 在{benefits}上的预期收益明显超过"
        "委派、重复探索、综合、冲突与副作用成本时才使用。用最少的子代理。"
        f"硬性上限不可协商：每次响应最多 {n} 次 `task` 调用，本次运行最多 {total} 次；"
        "超出的调用会被丢弃，其工作会丢失。\n"
    )


def _resolve_overlay_app_config(app_config: AppConfig | None) -> AppConfig | None:
    """宿主 overlay 是唯一需要的全局配置读取；解析失败时跳过而不是阻断渲染。"""
    if app_config is not None:
        return app_config
    try:
        from deerflow.config import get_app_config

        return get_app_config()
    except Exception:
        logger.debug("Could not resolve the app config for lead_prompt_overlay", exc_info=True)
        return None


def build_data_agent_prompt(
    *,
    subagent_enabled: bool = False,
    max_concurrent_subagents: int = 3,
    max_total_subagents: int | None = None,
    available_skills: set[str] | None = None,
    app_config: AppConfig | None = None,
    deferred_names: frozenset[str] = frozenset(),
    mcp_routing_hints_section: str = "",
    user_id: str | None = None,
    skill_names: frozenset[str] | None = None,
    allowed_subagents: list[str] | None = None,
    subagent_execution_capacity: int | None = None,
    interaction_policy: RunInteractionPolicy | None = None,
    memory_enabled: bool = True,
    bash_available: bool = True,
) -> str:
    """从头组装 DataAgent 的系统提示词。

    业务模板与业务层来自安装包资源，导入时登记、进程内缓存；DeerFlow 原生特性
    段落按运行配置调用 harness 的 section builder 生成；宿主
    ``lead_prompt_overlay`` 在末尾执行。

    Args:
        subagent_enabled: 本次运行是否委派子代理；关闭时不渲染子代理段落。
        max_concurrent_subagents: 已解析的每次响应并发上限。
        max_total_subagents: 已解析的每次运行总上限；``None`` 使用配置默认值。
        available_skills: Layer-1 授权后的技能名集合；``None`` 表示不限。
        app_config: 显式应用配置；省略时原生 section builder 自行解析全局配置。
        deferred_names: 被 tool_search 延迟、需要出现在提示词中的工具名。
        mcp_routing_hints_section: 已渲染的 MCP 能力路由提示。
        user_id: 用户范围，用于加载用户级自定义技能。
        skill_names: 延迟技能发现的名字集合；``None`` 表示完整元数据渲染。
        allowed_subagents: 允许的子代理类型；``None`` 表示全部可用类型。
        subagent_execution_capacity: 进程启动时冻结的子代理执行容量。
        interaction_policy: 运行交互策略；省略时按交互模式处理。
        memory_enabled: 本次运行是否允许记忆。
        bash_available: 绑定工具中是否包含 ``bash``。

    Raises:
        FileNotFoundError: ``PROMPT_LAYER_SPECS`` 声明的某一层文件不存在。
        ValueError: 某一层为空、未被登记，或模板缺少必需槽位。
    """
    template, layers = _cached_prompt_layers()
    policy = interaction_policy or RunInteractionPolicy.interactive()

    n = (
        effective_subagent_concurrency(
            max_concurrent_subagents,
            app_config,
            execution_capacity=subagent_execution_capacity,
        )
        if app_config is not None
        else clamp_subagent_concurrency(
            max_concurrent_subagents,
            execution_capacity=subagent_execution_capacity,
        )
    )
    total = effective_total_subagents_per_run(max_total_subagents, app_config)

    if subagent_enabled:
        from deerflow.subagents.batch_runtime import is_subagent_batch_runtime_available

        subagent_section = _build_subagent_section(
            n,
            total,
            app_config=app_config,
            allowed_subagents=allowed_subagents,
            batch_enabled=is_subagent_batch_runtime_available(),
            lead_bash_available=bash_available,
        )
        subagent_thinking = _subagent_thinking_guidance(n, total)
        subagent_reminder = _subagent_reminder(n, total)
    else:
        subagent_section = ""
        subagent_thinking = ""
        subagent_reminder = ""

    if policy.allows_clarification:
        clarification_system = layers["clarification_system.md"]
        interaction_thinking_guidance = _INTERACTIVE_THINKING_GUIDANCE
        clarification_reminder = _INTERACTIVE_CLARIFICATION_REMINDER
    else:
        clarification_system = policy.clarification_system
        interaction_thinking_guidance = policy.thinking_guidance
        clarification_reminder = policy.clarification_reminder

    sections = {
        "intent_transfer": layers["intent_transfer.md"],
        "clarification_system": clarification_system,
        "task_workflow": layers["task_workflow.md"],
        "skill_workflow": layers["skill_workflow.md"],
        "interaction_thinking_guidance": interaction_thinking_guidance,
        "clarification_reminder": clarification_reminder,
        "skills_section": get_skills_prompt_section(
            available_skills,
            app_config=app_config,
            user_id=user_id,
            skill_names=skill_names,
        ),
        "memory_tool_section": _build_memory_tool_section(app_config=app_config, memory_enabled=memory_enabled),
        "deferred_tools_section": get_deferred_tools_prompt_section(deferred_names=deferred_names),
        "mcp_routing_hints_section": mcp_routing_hints_section,
        "subagent_section": subagent_section,
        "subagent_thinking": subagent_thinking,
        "subagent_reminder": subagent_reminder,
        "acp_and_mounts_section": "\n".join(
            section
            for section in (
                _build_acp_section(app_config=app_config, bash_available=bash_available),
                _build_custom_mounts_section(app_config=app_config),
            )
            if section
        ),
        "workspace_scripts_guidance": _WORKSPACE_SCRIPTS_GUIDANCE_BASH if bash_available else _WORKSPACE_SCRIPTS_GUIDANCE_NO_BASH,
        # 延迟发现开启时（skill_names 非 None）引导 describe_skill，否则使用
        # 完整元数据渲染的通用措辞。
        "skill_first_reminder": _SKILL_FIRST_DEFERRED if skill_names is not None else _SKILL_FIRST_LEGACY,
    }

    rendered = _render_template(template, sections)
    resolved_app_config = _resolve_overlay_app_config(app_config)
    overlay = getattr(resolved_app_config, "lead_prompt_overlay", None) if resolved_app_config is not None else None
    return overlay.apply(rendered) if overlay is not None else rendered


def _clear_prompt_cache() -> None:
    _cached_prompt_layers.cache_clear()
    clear_prompt_texts()


# 与 ``lru_cache`` 包装器保持同名接口；现有测试和调试脚本会调用 cache_clear()。
build_data_agent_prompt.cache_clear = _clear_prompt_cache  # type: ignore[attr-defined]


# 导入时完成登记与校验：系统启动后引用提示词不再有文件 IO，缺层在启动期暴露。
_cached_prompt_layers()
