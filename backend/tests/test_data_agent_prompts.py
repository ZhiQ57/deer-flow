"""DataAgent reads ordered prompt layers as installed package resources."""

import pytest

from data_agent.agents.lead_agent import prompt as prompt_module
from data_agent.agents.lead_agent.prompt import build_data_agent_prompt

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


def test_prompt_layers_are_the_four_ordered_business_layers():
    """Order defines precedence: identity template, labels, clarification, workflow."""
    assert prompt_module.PROMPT_LAYERS == ("default_system.md", "intent_transfer.md", "clarification_system.md", "task_workflow.md")


def test_prompt_is_built_from_all_layers_independent_of_working_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prompt = build_data_agent_prompt()
    assert prompt.startswith("<data_agent_system>")
    assert prompt.rstrip().endswith("</data_agent_system>")
    tags = ["<intent_transfer>", "<clarification_system>", "<task_workflow>"]
    # ``<intent_transfer>`` is also named in the confidentiality notice, so the
    # injected layer is the last occurrence.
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
    start = prompt.index("<clarification_system>")
    end = prompt.index("<task_workflow>")
    section = prompt[start:end]

    assert "## 何时澄清" in section
    assert "## 如何提问" in section
    assert "## 与标签发布的关系" in section
    assert "`ask_clarification`" in section
    assert "next_step=wait_for_user" in section
    assert "next_step=auto_continue" in section
    assert "ask_intent_approval" not in _active_prompt_text(section)
    assert "approval_required" not in _active_prompt_text(section)


def test_intent_route_layer_uses_next_step_instead_of_the_retired_approval_fields():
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
    for retired in ("ask_intent_approval", "approval_required", "approval_reason", "flow_id", "next_tool"):
        assert retired not in _active_prompt_text(section)
    for confirmation_gate in ("等待用户确认", "让用户再次确认", "只有用户明确要求执行真实查询"):
        assert confirmation_gate not in section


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
