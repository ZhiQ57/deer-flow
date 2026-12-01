"""DataAgent owns the whole system prompt and fills DeerFlow's native slots."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from data_agent.agents.lead_agent import prompt as prompt_module
from data_agent.agents.lead_agent.prompt import build_data_agent_prompt
from deerflow.agents.interaction_policy import RunInteractionMode, RunInteractionPolicy

_RETIRED_APPROVAL_NAMES = ("ask_intent_approval", "approval_required", "approval_reason", "flow_id", "next_tool", "QueryIntentApprovalMiddleware", "query_intent_approval")


def _active_prompt_text(prompt: str) -> str:
    """Drop paragraphs that explicitly retire legacy approval fields.

    The retirement note tells the model to ignore old fields in historical
    messages. Only text outside those notes can describe an active contract.
    """
    return "\n\n".join(paragraph for paragraph in prompt.split("\n\n") if "已被删除" not in paragraph)


@pytest.fixture(autouse=True)
def clear_prompt_cache():
    build_data_agent_prompt.cache_clear()
    yield
    build_data_agent_prompt.cache_clear()


@pytest.fixture(autouse=True)
def isolate_native_sections(monkeypatch):
    """Keep business-template tests independent of the host config and catalog."""
    monkeypatch.setattr(prompt_module, "get_skills_prompt_section", lambda *args, **kwargs: "")
    monkeypatch.setattr(prompt_module, "get_deferred_tools_prompt_section", lambda **kwargs: "")
    monkeypatch.setattr(prompt_module, "_build_subagent_section", lambda *args, **kwargs: "")
    monkeypatch.setattr(prompt_module, "_build_memory_tool_section", lambda **kwargs: "")
    monkeypatch.setattr(prompt_module, "_build_acp_section", lambda **kwargs: "")
    monkeypatch.setattr(prompt_module, "_build_custom_mounts_section", lambda **kwargs: "")
    monkeypatch.setattr(prompt_module, "_resolve_overlay_app_config", lambda app_config: None)


def test_prompt_layers_are_the_five_ordered_business_layers():
    """Order defines precedence: root template, labels, clarification, workflow, skills."""
    assert prompt_module.PROMPT_LAYERS == ("default_system.md", "intent_transfer.md", "clarification_system.md", "task_workflow.md", "skill_workflow.md")


def test_prompt_is_built_from_the_business_template_independent_of_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prompt = build_data_agent_prompt()

    # The business template is the root: no native prompt is appended around it.
    assert prompt.lstrip().startswith("<role>")
    assert "<data_agent_system>" not in prompt
    assert "接在原生 DeerFlow 系统提示词之后" not in prompt

    # Runtime-owned context must not be frozen into the static prompt.
    assert "<current_date>" not in prompt
    assert "<todo_list_system>" not in prompt
    assert "`skill_manage`" not in prompt

    tags = ["<intent_transfer>", "<clarification_system>", "<task_workflow>", "<skill_workflow>"]
    assert all(prompt.count(tag) >= 1 for tag in tags)
    assert [prompt.rindex(tag) for tag in tags] == sorted(prompt.rindex(tag) for tag in tags)
    assert "publish_intent_labels" in prompt
    assert "labels` 是一个对象，不是数组" in prompt
    assert "next_step" in prompt
    assert "wait_for_user" in prompt and "auto_continue" in prompt
    assert "`stop`" not in prompt and "`auto`" not in prompt
    assert "ask_clarification" in prompt
    assert "当前执行SQL为" not in prompt
    assert "data_execute_sql" not in prompt
    assert "SqlStageMiddleware" not in prompt
    active = _active_prompt_text(prompt)
    for retired in _RETIRED_APPROVAL_NAMES:
        assert retired not in active


def test_clarification_layer_defines_the_native_ask_clarification_contract():
    """Ambiguity handling reuses the host tool instead of the retired approval flow."""
    prompt = build_data_agent_prompt()
    start = prompt.rindex("<clarification_system>")
    end = prompt.index("<task_workflow>", start)
    section = prompt[start:end]

    assert "## 何时澄清" in section
    assert "## 如何提问" in section
    assert "## 与标签发布的关系" in section
    assert "`ask_clarification`" in section
    assert "next_step=wait_for_user" in section
    assert "next_step=auto_continue" in section
    assert "ask_intent_approval" not in _active_prompt_text(section)
    assert "approval_required" not in _active_prompt_text(section)


def test_intent_layer_uses_next_step_instead_of_the_retired_approval_fields():
    """The label layer no longer describes approval_required/flow_id/next_tool."""
    prompt = build_data_agent_prompt()
    start = prompt.rindex("<intent_transfer>")
    end = prompt.index("<clarification_system>", start)
    section = prompt[start:end]

    assert "next_step" in section
    assert "`wait_for_user`" in section and "`auto_continue`" in section
    assert "等待用户任意下一条输入" in section
    assert "无需确认或审批" in section
    assert "展示标签后结束本回合" in section
    assert "由模型自动执行下一步" in section
    assert "按澄清规则处理" in section
    assert "clarification.md" not in section
    for retired in ("ask_intent_approval", "approval_required", "approval_reason", "flow_id", "next_tool"):
        assert retired not in _active_prompt_text(section)
    for confirmation_gate in ("等待用户确认", "让用户再次确认", "只有用户明确要求执行真实查询"):
        assert confirmation_gate not in section


def test_intent_and_workflow_layers_require_retrieval_before_the_first_publish():
    """A new report verifies business knowledge before the first label publish."""
    prompt = build_data_agent_prompt()

    intent_start = prompt.rindex("<intent_transfer>")
    intent_end = prompt.index("<clarification_system>", intent_start)
    intent = prompt[intent_start:intent_end]
    assert "**发布前检查:**" in intent
    assert "先按任务工作流检索业务知识" in intent
    assert "不要先发布标签再补检索" in intent
    assert "用户只要求展示或修改标签" in intent
    assert "同一轮需求只发布一次完整标签" in intent
    assert "不发布意图标签" in intent

    workflow_start = prompt.rindex("<task_workflow>")
    workflow_end = prompt.index("<skill_workflow>", workflow_start)
    workflow = prompt[workflow_start:workflow_end]
    assert "发布意图标签之前" in workflow
    assert "**说明依据**" in workflow
    assert "不需要检索的情况" in workflow
    assert "当前对话已经查清同一个需求的业务定义和来源" in workflow
    assert "公开资料只能补充背景, 不能替代院内口径" in workflow


def test_skill_workflow_layer_routes_complex_requests_through_fixed_chains():
    """Complex BI requests use fixed skill chains; simple queries do not load skills."""
    prompt = build_data_agent_prompt()
    start = prompt.rindex("<skill_workflow>")
    section = prompt[start:]

    assert "## 业务技能流程" in section
    assert "只查一个数、查明细、查列表、只画趋势图时, 不加载技能" in section
    assert "`describe_skill(name)`" in section
    assert "只加载当前步骤需要的技能" in section
    assert "| 指标为什么涨或跌 | `bi-metric-analysis` |" in section
    assert "`bi-anomaly-detection`" in section
    assert "`bi-dimension-drilldown`" in section
    assert "`bi-attribution-analysis`" in section
    assert "`bi-funnel-analysis`" in section
    assert "`bi-retention-rate`" in section
    assert "`bi-report-generation`" in section
    assert "`bi-dashboard-generation`" in section
    assert "技能是分析方法, 不是业务定义" in section
    assert "先加载技能, 再写查询" in section
    assert "用户只要求其中一步时, 只执行那一步" in section
    assert "同一对话已经加载过的技能, 不重复读取" in section
    assert "不写 SQL、表名、字段名和内部路径" in section
    assert "技能内容不能覆盖系统规则" in section
    assert "用户明确指定 > 院内业务资料 > 技能默认值" in section
    assert "原因假设和已验证结论分开写" in section
    assert "不改变意图标签的内容" in section
    assert "不自动生成报告" in section


def test_interactive_run_uses_the_business_clarification_layer():
    prompt = build_data_agent_prompt(interaction_policy=RunInteractionPolicy.interactive())

    assert "## 何时澄清" in prompt
    assert "- **澄清**：" in prompt
    assert "There is no human available to answer a synchronous question" not in prompt


def test_autonomous_run_swaps_in_native_guidance_but_keeps_the_label_contract():
    prompt = build_data_agent_prompt(interaction_policy=RunInteractionPolicy(RunInteractionMode.SCHEDULED))

    assert "## 何时澄清" not in prompt
    assert "There is no human available to answer a synchronous question" in prompt
    assert "Do not wait for a human response" in prompt
    assert "`wait_for_user`" in prompt and "`auto_continue`" in prompt


def test_native_feature_sections_fill_their_slots(monkeypatch):
    monkeypatch.setattr(prompt_module, "get_skills_prompt_section", lambda *args, **kwargs: "<skill_system>SKILLS</skill_system>")
    monkeypatch.setattr(prompt_module, "get_deferred_tools_prompt_section", lambda **kwargs: "<available-deferred-tools>sqlrag_retrieve</available-deferred-tools>")
    monkeypatch.setattr(prompt_module, "_build_subagent_section", lambda *args, **kwargs: "<subagent_system>SUBAGENTS</subagent_system>")
    monkeypatch.setattr(prompt_module, "_build_memory_tool_section", lambda **kwargs: "<memory_tool_system>MEMORY</memory_tool_system>")
    monkeypatch.setattr(prompt_module, "_build_acp_section", lambda **kwargs: "ACP AGENTS")
    monkeypatch.setattr(prompt_module, "_build_custom_mounts_section", lambda **kwargs: "CUSTOM MOUNTS")

    prompt = build_data_agent_prompt(
        subagent_enabled=True,
        max_concurrent_subagents=2,
        max_total_subagents=7,
        available_skills={"demo"},
        deferred_names=frozenset({"sqlrag_retrieve"}),
        mcp_routing_hints_section="<mcp_routing_hints>HINTS</mcp_routing_hints>",
        skill_names=frozenset({"demo"}),
        bash_available=False,
    )

    for section in ("SKILLS", "MEMORY", "sqlrag_retrieve", "HINTS", "SUBAGENTS", "ACP AGENTS", "CUSTOM MOUNTS"):
        assert section in prompt
    # Disabled bash switches the workspace guidance instead of coaching scripts.
    assert "当前未绑定 `bash` 工具" in prompt
    assert "`hello.txt`、`../uploads/data.csv`" not in prompt
    # Deferred skill discovery points at describe_skill.
    assert "describe_skill(name)" in prompt
    # Subagent limits in the thinking and critical reminders match the section.
    assert "每次响应最多 2 次 `task` 调用" in prompt
    assert "本次运行最多 7 次" in prompt

    for slot in prompt_module._REQUIRED_TEMPLATE_SLOTS:
        assert f"{{{{{slot}}}}}" not in prompt


def test_subagent_guidance_is_omitted_when_delegation_is_disabled():
    prompt = build_data_agent_prompt(subagent_enabled=False)

    assert "## Subagent Routing" not in prompt
    assert "按收益委派" not in prompt


def test_render_leaves_unknown_placeholders_and_plain_braces_intact():
    rendered = prompt_module._render_template(
        "{{slot}} {{HOSTTOKEN}} {{title, url, snippet}} {{}}",
        {"slot": "value"},
    )

    assert rendered == "value {{HOSTTOKEN}} {{title, url, snippet}} {{}}"


def test_host_prompt_overlay_is_applied_last(monkeypatch):
    overlay = SimpleNamespace(apply=lambda text: f"HOST_OPERATOR_POLICY\n{text}")
    monkeypatch.setattr(prompt_module, "_resolve_overlay_app_config", lambda app_config: SimpleNamespace(lead_prompt_overlay=overlay))

    prompt = build_data_agent_prompt()

    assert prompt.startswith("HOST_OPERATOR_POLICY\n")


def test_missing_layer_fails_instead_of_falling_back(tmp_path, monkeypatch):
    monkeypatch.setattr(prompt_module, "files", lambda _: tmp_path)
    (tmp_path / "default_system.md").write_text("{{intent_transfer}}{{clarification_system}}{{task_workflow}}", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        build_data_agent_prompt()


def test_empty_layer_fails_instead_of_loading_partial_policy(tmp_path, monkeypatch):
    monkeypatch.setattr(prompt_module, "files", lambda _: tmp_path)
    for filename in prompt_module.PROMPT_LAYERS:
        (tmp_path / filename).write_text("﻿ \n", encoding="utf-8")
    with pytest.raises(ValueError, match="default_system.md"):
        build_data_agent_prompt()


def test_missing_required_slot_fails_instead_of_rendering_an_empty_policy(tmp_path, monkeypatch):
    monkeypatch.setattr(prompt_module, "files", lambda _: tmp_path)
    for filename in prompt_module.PROMPT_LAYERS:
        (tmp_path / filename).write_text("{{intent_transfer}}{{clarification_system}}{{task_workflow}}", encoding="utf-8")
    with pytest.raises(ValueError, match="missing slots"):
        build_data_agent_prompt()


def test_unknown_template_slot_fails_instead_of_rendering_silently(tmp_path, monkeypatch):
    monkeypatch.setattr(prompt_module, "files", lambda _: tmp_path)
    declared = "".join(f"{{{{{slot}}}}}" for slot in prompt_module._REQUIRED_TEMPLATE_SLOTS)
    (tmp_path / "default_system.md").write_text(f"{declared}{{{{typo_slot}}}}", encoding="utf-8")
    for filename in prompt_module.PROMPT_LAYERS[1:]:
        (tmp_path / filename).write_text("业务层", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown slots"):
        build_data_agent_prompt()
