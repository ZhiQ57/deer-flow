"""DataAgent through the real Gateway worker, native graph and provider SDK.

Only the provider's HTTP transport is faked. Config, agent ownership, middleware
assembly, tool dispatch, SSE and checkpoint materialization use production code.
"""

from __future__ import annotations

import asyncio
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import httpx
import pytest
import yaml
from starlette.testclient import TestClient

from deerflow.authz.provider import AuthzDecision, AuthzReason
from deerflow.authz.rbac import RbacAuthorizationProvider
from deerflow.models.openai_response import GuardedChatOpenAI

pytestmark = pytest.mark.no_auto_user

_LABEL_TOOL = "publish_intent_labels"
_CLARIFICATION_TOOL = "ask_clarification"
_RETIRED_APPROVAL_TOOL = "ask_intent_approval"
_FINAL_ANSWER = "意图标签已整理。"
_DEFAULT_INPUT = [{"role": "user", "content": "仅展示2026年1月COS统计的意图标签。"}]
_DEFAULT_USER_TEXT = "仅展示2026年1月COS统计的意图标签。"
_OLD_SOUL = "STALE_DATA_AGENT_SOUL_MUST_NOT_REACH_PROVIDER"
_PRIVATE_SOUL = "PRIVATE_AGENT_POLICY_STAYS_ACTIVE"
_HOST_POLICY = "HOST_OPERATOR_POLICY_STAYS_ACTIVE"
_CLARIFICATION_QUESTION = "请选择本次统计使用的业务指标。"
_LABELS = {
    "query_title": "COS统计",
    "query_objects": ["患者", "治疗周期"],
    "query_type": "分组统计",
    "business_metrics": ["移植周期数", "Gn平均天数"],
    "analysis_dimensions": ["治疗类型"],
    "filters": {
        "conditions": ["治疗类型 ∈ [IVF, ICSI-ET]"],
        "time": {"start_date": "2026-01-01", "end_date": "2026-01-31", "time_basis": None, "granularity": None},
        "sort_by": [],
        "limit": None,
    },
    "presentation": {"fields": ["移植周期数", "Gn平均天数"], "result_formats": ["数据表格"]},
}


class RuntimeAuthorizationProvider(RbacAuthorizationProvider):
    """An operator policy with observable declaration and per-call decisions."""

    calls: list[tuple[str, str, Any]] = []

    def __init__(self, *, roles, deny_execution=False):
        super().__init__(roles=roles)
        self.deny_execution = deny_execution

    def filter_resources(self, principal, resource_type, candidates):
        self.calls.append(("filter", resource_type, (principal.user_id, list(candidates))))
        return super().filter_resources(principal, resource_type, candidates)

    def authorize(self, request):
        self.calls.append(("authorize", request.resource, (request.principal.user_id, request.target)))
        if self.deny_execution and request.resource == "tool" and request.target == _LABEL_TOOL:
            return AuthzDecision(allow=False, reasons=[AuthzReason(code="test.labels_denied", message="Intentional denial in the authorization regression test.")])
        return super().authorize(request)


def _tool_content_text(message: dict[str, Any]) -> str | None:
    """Unwrap the Gateway's tool-result envelope around a ToolMessage content."""
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(block.get("text", "") for block in content if isinstance(block, dict))
    if not isinstance(content, str):
        return None
    try:
        envelope = json.loads(content)
    except json.JSONDecodeError:
        return content
    if isinstance(envelope, dict) and isinstance(envelope.get("content"), str):
        return envelope["content"]
    return content


def _label_result_content(message: dict[str, Any]) -> dict[str, Any] | None:
    """Return the middleware's structured label result, if this is one."""
    text = _tool_content_text(message)
    if text is None:
        return None
    try:
        content = json.loads(text)
    except json.JSONDecodeError:
        return None
    if isinstance(content, dict) and content.get("ok") is True and content.get("next_step") in {"wait_for_user", "auto_continue"}:
        return content
    return None


class _ProviderTransport:
    """Fake provider HTTP transport with a configurable tool-call scenario."""

    def __init__(self):
        self.requests: list[dict[str, Any]] = []
        self.force_tool_call = False
        self.next_step = "auto_continue"
        self.clarification_first = False
        self._clarification_served = False

    @staticmethod
    def _tool_call_message(name: str, args: dict[str, Any], call_id: str) -> dict[str, Any]:
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}],
        }

    def _choose_message(self, payload: dict[str, Any], offered: set[str]) -> tuple[dict[str, Any], str]:
        tool_results = [message for message in payload["messages"] if message.get("role") == "tool"]
        label_results = [message for message in tool_results if _label_result_content(message) is not None]
        if self.clarification_first and not self._clarification_served:
            self._clarification_served = True
            message = self._tool_call_message(
                _CLARIFICATION_TOOL,
                {
                    "question": _CLARIFICATION_QUESTION,
                    "clarification_type": "ambiguous_requirement",
                    "context": "需要确认指标口径后再生成标签。",
                    "options": ["移植周期数", "Gn平均天数"],
                },
                "call_clarification_runtime",
            )
            return message, "tool_calls"
        if self.clarification_first and not label_results:
            return self._tool_call_message(_LABEL_TOOL, {"labels": _LABELS, "next_step": self.next_step}, "call_labels_runtime"), "tool_calls"
        if not tool_results and (_LABEL_TOOL in offered or self.force_tool_call):
            return self._tool_call_message(_LABEL_TOOL, {"labels": _LABELS, "next_step": self.next_step}, "call_labels_runtime"), "tool_calls"
        return {"role": "assistant", "content": _FINAL_ANSWER}, "stop"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.url.host == "provider.invalid"
        payload = json.loads(request.content)
        self.requests.append(payload)
        offered = {tool["function"]["name"] for tool in payload.get("tools", [])}
        message, finish_reason = self._choose_message(payload, offered)

        common = {"id": "chatcmpl-data-agent-runtime", "created": 1, "model": "runtime-test-model"}
        if payload.get("stream"):
            delta = dict(message)
            if "tool_calls" in delta:
                delta["tool_calls"] = [{"index": 0, **delta["tool_calls"][0]}]
            frames = [
                {**common, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                {**common, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}]},
            ]
            body = "".join(f"data: {json.dumps(frame, ensure_ascii=False)}\n\n" for frame in frames) + "data: [DONE]\n\n"
            return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json={**common, "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}]})


def _write_agent(home: Path, name: str, *, owner: str | None, soul: str) -> None:
    root = home / "users" / owner / "agents" if owner is not None else home / "agents"
    directory = root / name
    directory.mkdir(parents=True, exist_ok=True)
    document: dict[str, Any] = {"name": name, "description": "Runtime test agent", "skills": [], "allowed_subagents": [], "mcp_plugins": []}
    with (directory / "config.yaml").open("w", encoding="utf-8", newline="\n") as stream:
        yaml.safe_dump(document, stream, allow_unicode=True)
    with (directory / "SOUL.md").open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(soul)


@pytest.fixture
def runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Stage every config and restore caches touched by the real app lifespan."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("DEER_FLOW_HOME", str(home))
    config_path = tmp_path / "config.yaml"
    extensions_path = tmp_path / "extensions_config.json"
    monkeypatch.setenv("DEER_FLOW_CONFIG_PATH", str(config_path))
    monkeypatch.setenv("DEER_FLOW_EXTENSIONS_CONFIG_PATH", str(extensions_path))
    config = {
        "models": [{"name": "runtime-test-model", "use": "deerflow.models.openai_response:GuardedChatOpenAI", "model": "runtime-test-model", "api_key": "unused-test-key"}],
        "sandbox": {"use": "deerflow.sandbox.local:LocalSandboxProvider"},
        "agents_api": {"enabled": True},
        "title": {"enabled": False},
        "memory": {"enabled": False},
        "skills": {"path": str(tmp_path / "skills")},
        "database": {"backend": "sqlite", "sqlite_dir": str(home / "db")},
        "run_events": {"backend": "memory"},
        "lead_prompt_overlay": {"prepend": _HOST_POLICY},
        "service_agents": {
            "data-agent": {
                "provider": "data_agent.agents.lead_agent.agent:build_data_agent",
                "display_name": "Data Agent",
                "description": "Runtime test system agent",
                "settings": {
                    "default_model": "runtime-test-model",
                    "subagent_enabled": False,
                    "memory_enabled": False,
                },
            }
        },
    }
    with config_path.open("w", encoding="utf-8", newline="\n") as stream:
        yaml.safe_dump(config, stream)
    with extensions_path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump({"mcpServers": {}, "skills": {}}, stream)

    reset_values = {
        "deerflow.config.app_config": {"_app_config": None, "_app_config_path": None, "_app_config_mtime": None, "_app_config_is_custom": False},
        "deerflow.config.extensions_config": {"_extensions_config": None},
        "deerflow.config.paths": {"_paths_singleton": None, "_paths": None},
        "deerflow.persistence.engine": {"_engine": None, "_session_factory": None},
        "deerflow.persistence.agents": {"_file_store_singleton": None},
        "app.gateway.deps": {"_cached_local_provider": None, "_cached_repo": None},
    }
    for module_name, attributes in reset_values.items():
        module = importlib.import_module(module_name)
        for attribute, value in attributes.items():
            monkeypatch.setattr(module, attribute, value, raising=False)
    for module_name, attribute in (
        ("acp_config", "_acp_agents"),
        ("agents_api_config", "_agents_api_config"),
        ("authorization_config", "_authorization_config"),
        ("blob_storage_config", "_blob_storage_config"),
        ("checkpointer_config", "_checkpointer_config"),
        ("guardrails_config", "_guardrails_config"),
        ("memory_config", "_memory_config"),
        ("stream_bridge_config", "_stream_bridge_config"),
        ("subagents_config", "_subagents_config"),
        ("summarization_config", "_summarization_config"),
        ("title_config", "_title_config"),
        ("tool_search_config", "_tool_search_config"),
        ("typesafe_config", "_typesafe_config"),
    ):
        module = importlib.import_module(f"deerflow.config.{module_name}")
        monkeypatch.setattr(module, attribute, getattr(module, attribute), raising=False)

    transport = _ProviderTransport()
    sync_client = httpx.Client(transport=httpx.MockTransport(transport), trust_env=False)
    async_client = httpx.AsyncClient(transport=httpx.MockTransport(transport), trust_env=False)
    model = GuardedChatOpenAI(model="runtime-test-model", api_key="unused-test-key", base_url="https://provider.invalid/v1", max_retries=0, http_client=sync_client, http_async_client=async_client)
    monkeypatch.setattr("deerflow.agents.lead_agent.agent.create_chat_model", lambda **kwargs: model)
    # The system-agent provider owns its own assembly module, so it imports the
    # factory by name and needs the same fake transport.
    monkeypatch.setattr("data_agent.agents.lead_agent.agent.create_chat_model", lambda **kwargs: model)
    monkeypatch.setattr(RuntimeAuthorizationProvider, "calls", [])

    from app.gateway.app import create_app
    from deerflow.config.app_config import get_app_config

    app_config = get_app_config()
    try:
        yield SimpleNamespace(home=home, config=app_config, app=create_app(), provider=transport)
    finally:
        sync_client.close()
        asyncio.run(async_client.aclose())


def _authenticate(client: TestClient) -> tuple[str, dict[str, str]]:
    # The first admin is created explicitly; the same account also receives the
    # DataAgent grant so the run mechanics use one authenticated identity.
    initialized = client.post("/api/v1/auth/initialize", json={"email": "data-agent-runtime@example.com", "password": "Runtime-test-only-123!"})
    assert initialized.status_code == 201, initialized.text
    identity = client.get("/api/v1/auth/me")
    assert identity.status_code == 200, identity.text
    return identity.json()["id"], {"X-CSRF-Token": client.cookies["csrf_token"]}


def _grant_data_agent(client: TestClient, headers: dict[str, str], user_id: str) -> str:
    response = client.post(
        "/api/v1/admin/system-agents/data-agent/grants",
        json={"user_id": user_id},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    access_name = response.json()["access_name"]
    assert access_name.startswith("data-agent-")
    return access_name


def _run_request(client: TestClient, headers, *, thread_id, assistant_id="lead_agent", context=None, messages=None):
    body = {
        "assistant_id": assistant_id,
        "input": {"messages": messages if messages is not None else _DEFAULT_INPUT},
        "context": {"thinking_enabled": False, "is_plan_mode": False, "subagent_enabled": False, **(context or {})},
        "config": {"recursion_limit": 100},
        "stream_mode": ["custom", "values"],
    }
    return client.post(f"/api/threads/{thread_id}/runs/stream", json=body, headers=headers)


def _stream_run(client: TestClient, headers, *, assistant_id="lead_agent", context=None, thread_id=None, messages=None):
    if thread_id is None:
        thread_id = str(uuid4())
        # Bind the thread to the same assistant the run uses, as the web client
        # does. State reads resolve this binding before building a graph.
        document = {"thread_id": thread_id}
        if assistant_id != "lead_agent":
            document["assistant_id"] = assistant_id
        created = client.post("/api/threads", json=document, headers=headers)
        assert created.status_code == 200, created.text
    response = _run_request(client, headers, thread_id=thread_id, assistant_id=assistant_id, context=context, messages=messages)
    assert response.status_code == 200, response.text
    events = []
    for frame in response.text.split("\n\n"):
        fields = dict(line.split(": ", 1) for line in frame.splitlines() if ": " in line and not line.startswith(":"))
        if "event" in fields:
            events.append({"event": fields["event"], "data": json.loads(fields["data"]) if "data" in fields else None})
    assert events and events[-1]["event"] == "end", response.text
    errors = [event["data"] for event in events if event["event"] == "error"]
    assert not errors, errors
    run_id = response.headers["content-location"].rstrip("/").split("/")[-1]
    run = client.get(f"/api/threads/{thread_id}/runs/{run_id}")
    assert run.status_code == 200 and run.json()["status"] == "success", run.text
    return thread_id, events


def _system_prompt(payload):
    return "\n\n".join(message["content"] for message in payload["messages"] if message["role"] in {"system", "developer"})


def _tool_names(payload):
    return {tool["function"]["name"] for tool in payload.get("tools", [])}


def _label_events(events):
    return [event["data"] for event in events if event["event"] == "custom" and event["data"].get("type") == "data-agent_labels"]


def _label_results(payload):
    return [content for message in payload["messages"] if message.get("role") == "tool" and (content := _label_result_content(message)) is not None]


def _tool_messages(state: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return [message for message in state["values"]["messages"] if message.get("type") == "tool" and message.get("name") == name]


def _state(client: TestClient, thread_id: str) -> dict[str, Any]:
    response = client.get(f"/api/threads/{thread_id}/state")
    assert response.status_code == 200, response.text
    return response.json()


def _active_prompt_text(prompt: str) -> str:
    """Drop paragraphs that explicitly retire legacy approval fields."""
    return "\n\n".join(paragraph for paragraph in prompt.split("\n\n") if "已被删除" not in paragraph)


def _assert_data_agent_prompt(prompt: str) -> None:
    assert _OLD_SOUL not in prompt
    assert _HOST_POLICY in prompt
    assert "## System-Context Confidentiality (CRITICAL)" in prompt
    # The business template is the root of the system prompt; no native prompt
    # is layered underneath it and no runtime-owned context is frozen into it.
    # The host overlay may prepend text, so only its presence is asserted here.
    assert "<role>" in prompt
    assert "<data_agent_system>" not in prompt
    assert "<todo_list_system>" not in prompt
    # Each business layer is delimited by its XML tag, in precedence order.
    tags = ["<intent_transfer>", "<clarification_system>", "<task_workflow>"]
    assert all(prompt.count(tag) >= 1 for tag in tags)
    assert [prompt.rindex(tag) for tag in tags] == sorted(prompt.rindex(tag) for tag in tags)
    active = _active_prompt_text(prompt)
    assert _RETIRED_APPROVAL_TOOL not in active
    assert "approval_required" not in active


@pytest.mark.parametrize("checkpoint_mode", ["full", "delta"])
def test_data_agent_labels_stream_and_survive_checkpoint_reload(runtime, checkpoint_mode):
    runtime.config.database.checkpoint_channel_mode = checkpoint_mode
    runtime.provider.next_step = "auto_continue"
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        thread_id, events = _stream_run(client, headers, assistant_id=access_name)
        custom = _label_events(events)
        assert len(custom) == 1
        assert custom[0]["labels"]["labels"] == _LABELS
        assert custom[0]["labels"]["next_step"] == "auto_continue"
        assert custom[0]["tool_call_id"] == "call_labels_runtime"
        declared = _tool_names(runtime.provider.requests[0])
        assert {_LABEL_TOOL, _CLARIFICATION_TOOL} <= declared
        assert _RETIRED_APPROVAL_TOOL not in declared
        label_schema = next(tool["function"]["parameters"] for tool in runtime.provider.requests[0]["tools"] if tool["function"]["name"] == _LABEL_TOOL)
        assert label_schema["properties"]["next_step"]["enum"] == ["wait_for_user", "auto_continue"]
        assert "next_step" in label_schema["required"]
        assert len(runtime.provider.requests) == 2
        assert _label_results(runtime.provider.requests[1]) == [{"ok": True, "next_step": "auto_continue", "message": "意图标签已展示，请继续执行当前任务的下一步。"}]
        for payload in runtime.provider.requests:
            prompt = _system_prompt(payload)
            _assert_data_agent_prompt(prompt)
            if any(message["role"] == "tool" for message in payload["messages"]):
                assert "Tool-result JSON envelopes separate reported execution metadata" in prompt

        state = _state(client, thread_id)
        labels = _tool_messages(state, _LABEL_TOOL)
        assert len(labels) == 1
        assert labels[0]["status"] == "success"
        assert labels[0]["artifact"] == custom[0]["labels"]
        assert labels[0]["artifact"]["next_step"] == "auto_continue"
        assert json.loads(labels[0]["content"]) == {"ok": True, "next_step": "auto_continue", "message": "意图标签已展示，请继续执行当前任务的下一步。"}
        assert labels[0]["id"] == custom[0]["message_id"]
        history = client.post(f"/api/threads/{thread_id}/history", json={"limit": 10}, headers=headers)
        assert history.status_code == 200, history.text
        assert any(message.get("id") == labels[0]["id"] and message.get("artifact") == labels[0]["artifact"] for snapshot in history.json() for message in snapshot["values"].get("messages", []))
        _, followup_events = _stream_run(client, headers, thread_id=thread_id, assistant_id=access_name)
        assert not _label_events(followup_events)
        reloaded = _state(client, thread_id)
        assert any(message.get("id") == labels[0]["id"] and message.get("artifact") == labels[0]["artifact"] for message in reloaded["values"]["messages"])
        assert runtime.config.extensions.middlewares == []


@pytest.mark.parametrize("next_step", ["wait_for_user", "stop"])
def test_data_agent_wait_ends_the_turn_before_a_second_model_request(runtime, next_step):
    """Canonical and historical waiting calls end; any next user input starts a turn."""
    from deerflow.config.authorization_config import AuthorizationConfig

    policy = {"tools": {"allow": "*", "deny": []}}
    runtime.config.authorization = AuthorizationConfig.model_validate({"enabled": True, "provider": {"use": f"{__name__}:RuntimeAuthorizationProvider", "config": {"roles": {"user": policy, "admin": policy}}}})
    runtime.provider.next_step = next_step
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        thread_id, events = _stream_run(client, headers, assistant_id=access_name)

        assert any(kind == "authorize" and resource == "tool" and identity == owner and target == _LABEL_TOOL for kind, resource, (identity, target) in RuntimeAuthorizationProvider.calls)
        assert len(runtime.provider.requests) == 1
        custom = _label_events(events)
        assert len(custom) == 1
        assert custom[0]["labels"]["next_step"] == "wait_for_user"
        state = _state(client, thread_id)
        labels = _tool_messages(state, _LABEL_TOOL)
        assert len(labels) == 1
        assert labels[0]["artifact"]["next_step"] == "wait_for_user"
        assert json.loads(labels[0]["content"]) == {"ok": True, "next_step": "wait_for_user", "message": "意图标签已展示，本轮结束，等待用户下一条输入。"}
        assert not any(message.get("type") == "ai" and message.get("content") == _FINAL_ANSWER for message in state["values"]["messages"])

        followup = "换个问题：什么是COS？"
        _, followup_events = _stream_run(client, headers, thread_id=thread_id, assistant_id=access_name, messages=[{"role": "user", "content": followup}])
        assert len(runtime.provider.requests) == 2
        assert any(message.get("role") == "user" and followup in (message.get("content") or "") for message in runtime.provider.requests[1]["messages"])
        assert not _label_events(followup_events)
        assert any(message.get("type") == "ai" and message.get("content") == _FINAL_ANSWER for message in _state(client, thread_id)["values"]["messages"])


@pytest.mark.parametrize("next_step", ["auto_continue", "auto", "auto try again"])
def test_data_agent_auto_continues_with_the_label_tool_message(runtime, next_step):
    """Runtime aliases feed canonical results back to the model without a pause."""
    runtime.provider.next_step = next_step
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        thread_id, events = _stream_run(client, headers, assistant_id=access_name)

        assert len(runtime.provider.requests) == 2
        assert _label_results(runtime.provider.requests[1]) == [{"ok": True, "next_step": "auto_continue", "message": "意图标签已展示，请继续执行当前任务的下一步。"}]
        tool_messages = [message for message in runtime.provider.requests[1]["messages"] if message.get("role") == "tool"]
        assert [message["tool_call_id"] for message in tool_messages] == ["call_labels_runtime"]
        custom = _label_events(events)
        assert len(custom) == 1 and custom[0]["labels"]["next_step"] == "auto_continue"
        state = _state(client, thread_id)
        assert _tool_messages(state, _LABEL_TOOL)[0]["artifact"]["next_step"] == "auto_continue"
        assert any(message.get("type") == "ai" and message.get("content") == _FINAL_ANSWER for message in state["values"]["messages"])


def test_data_agent_native_clarification_interrupts_then_resumes(runtime):
    """The native ask_clarification card pauses the turn and the answer resumes it."""
    runtime.provider.clarification_first = True
    runtime.provider.next_step = "auto_continue"
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        thread_id, events = _stream_run(client, headers, assistant_id=access_name)

        declared = _tool_names(runtime.provider.requests[0])
        assert {_LABEL_TOOL, _CLARIFICATION_TOOL} <= declared
        assert _RETIRED_APPROVAL_TOOL not in declared
        assert not _label_events(events)
        state = _state(client, thread_id)
        assert not _tool_messages(state, _LABEL_TOOL)
        clarification = _tool_messages(state, _CLARIFICATION_TOOL)
        assert len(clarification) == 1
        human_input = clarification[0]["artifact"]["human_input"]
        assert human_input["kind"] == "human_input_request"
        assert human_input["source"] == "ask_clarification"
        assert human_input["question"] == _CLARIFICATION_QUESTION
        assert state["values"]["messages"][-1]["type"] == "tool"
        assert len(runtime.provider.requests) == 1

        response_payload = {
            "version": 1,
            "kind": "human_input_response",
            "source": "ask_clarification",
            "request_id": human_input["request_id"],
            "response_kind": "text",
            "value": "移植周期数",
        }
        resume_messages = [{"role": "user", "content": "移植周期数", "additional_kwargs": {"hide_from_ui": True, "human_input_response": response_payload}}]
        _, resumed_events = _stream_run(client, headers, assistant_id=access_name, thread_id=thread_id, messages=resume_messages)

        assert len(runtime.provider.requests) == 3
        resumed_prompt = runtime.provider.requests[1]
        assert any(message.get("role") == "user" and "移植周期数" in (message.get("content") or "") for message in resumed_prompt["messages"])
        custom = _label_events(resumed_events)
        assert len(custom) == 1 and custom[0]["labels"]["next_step"] == "auto_continue"
        final_state = _state(client, thread_id)
        resumed_labels = _tool_messages(final_state, _LABEL_TOOL)
        assert len(resumed_labels) == 1
        assert resumed_labels[0]["artifact"]["next_step"] == "auto_continue"
        assert _tool_messages(final_state, _CLARIFICATION_TOOL)
        assert any(message.get("type") == "ai" and message.get("content") == _FINAL_ANSWER for message in final_state["values"]["messages"])


def test_default_and_private_agents_keep_native_runtime(runtime):
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        _write_agent(runtime.home, "private-agent", owner=owner, soul=_PRIVATE_SOUL)
        cases = [(None, None), ("private-agent", _PRIVATE_SOUL)]
        for name, expected_soul in cases:
            before = len(runtime.provider.requests)
            _, events = _stream_run(client, headers, context={"agent_name": name} if name else {})
            payload = runtime.provider.requests[before]
            names = _tool_names(payload)
            assert _LABEL_TOOL not in names
            assert _RETIRED_APPROVAL_TOOL not in names
            assert _CLARIFICATION_TOOL in names
            assert "<intent_transfer>" not in _system_prompt(payload)
            assert _HOST_POLICY in _system_prompt(payload)
            if expected_soul:
                assert expected_soul in _system_prompt(payload)
            assert not _label_events(events)
        assert runtime.config.extensions.middlewares == []


@pytest.mark.parametrize(
    "configurable_is_alias,context_name,extra_context,enabled",
    [
        (False, "alias", {}, True),
        (True, "private-agent", {}, False),
        (True, "alias", {"is_bootstrap": True}, False),
    ],
)
def test_factory_dispatches_the_alias_via_context_and_skips_official_flows(runtime, configurable_is_alias, context_name, extra_context, enabled):
    from app.gateway.services import resolve_agent_factory
    from app.gateway.system_agents.registry import generate_access_name

    owner = "isolated-factory-owner"
    alias = generate_access_name("data-agent")
    configurable_name = alias if configurable_is_alias else "private-agent"
    effective_name = alias if context_name == "alias" else context_name
    _write_agent(runtime.home, "private-agent", owner=owner, soul=_PRIVATE_SOUL)
    config = {
        "recursion_limit": 100,
        "configurable": {"thread_id": str(uuid4()), "user_id": owner, "agent_name": configurable_name, "thinking_enabled": False, "subagent_enabled": False},
        "context": {
            "user_id": owner,
            "thinking_enabled": False,
            "subagent_enabled": False,
            "agent_name": effective_name,
            **extra_context,
        },
    }
    assembly = resolve_agent_factory("lead_agent")(config=config, app_config=runtime.config)
    asyncio.run(assembly.graph.ainvoke({"messages": [("user", _DEFAULT_USER_TEXT)]}, config=config, context=config["context"]))
    payload = runtime.provider.requests[0]
    names = _tool_names(payload)
    assert (_LABEL_TOOL in names) is enabled
    assert _RETIRED_APPROVAL_TOOL not in names
    if enabled:
        assert _CLARIFICATION_TOOL in names
    assert ("<intent_transfer>" in _system_prompt(payload)) is enabled
    assert runtime.config.extensions.middlewares == []


def test_guardrail_denies_wait_for_user_before_labels_are_published(runtime):
    from deerflow.config.guardrails_config import GuardrailsConfig

    runtime.config.guardrails = GuardrailsConfig.model_validate({"enabled": True, "provider": {"use": "deerflow.guardrails.builtin:AllowlistProvider", "config": {"denied_tools": [_LABEL_TOOL]}}})
    runtime.provider.next_step = "wait_for_user"
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        thread_id, events = _stream_run(client, headers, assistant_id=access_name)

        assert not _label_events(events)
        messages = _state(client, thread_id)["values"]["messages"]
        denied = [message for message in messages if message["type"] == "tool" and message.get("tool_call_id") == "call_labels_runtime"]
        assert len(denied) == 1 and denied[0]["status"] == "error"
        assert not any(isinstance(message.get("artifact"), dict) and "labels" in message["artifact"] for message in messages)


@pytest.mark.parametrize("denial_layer", ["declaration", "execution"])
@pytest.mark.parametrize("next_step", ["wait_for_user", "auto_continue"])
def test_native_authorization_blocks_data_agent_publication(runtime, denial_layer, next_step):
    from deerflow.config.authorization_config import AuthorizationConfig

    policy = {"tools": {"allow": "*", "deny": [_LABEL_TOOL] if denial_layer == "declaration" else []}}
    runtime.config.authorization = AuthorizationConfig.model_validate(
        {"enabled": True, "provider": {"use": f"{__name__}:RuntimeAuthorizationProvider", "config": {"roles": {"user": policy, "admin": policy}, "deny_execution": denial_layer == "execution"}}}
    )
    runtime.provider.force_tool_call = True
    runtime.provider.next_step = next_step
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        thread_id, events = _stream_run(client, headers, assistant_id=access_name)
        names = _tool_names(runtime.provider.requests[0])
        assert (_LABEL_TOOL in names) is (denial_layer == "execution")
        assert _CLARIFICATION_TOOL in names
        assert _RETIRED_APPROVAL_TOOL not in names
        assert any(kind == "filter" and resource == "tool" and identity == owner and _LABEL_TOOL in candidates for kind, resource, (identity, candidates) in RuntimeAuthorizationProvider.calls)
        if denial_layer == "execution":
            assert any(kind == "authorize" and resource == "tool" and identity == owner and target == _LABEL_TOOL for kind, resource, (identity, target) in RuntimeAuthorizationProvider.calls)
        assert not _label_events(events)
        state = _state(client, thread_id)
        messages = state["values"]["messages"]
        denied = [message for message in messages if message["type"] == "tool" and message.get("tool_call_id") == "call_labels_runtime"]
        assert len(denied) == 1 and denied[0]["status"] == "error", messages
        assert not any(isinstance(message.get("artifact"), dict) and "labels" in message["artifact"] for message in messages)


def _new_thread(client: TestClient, headers) -> str:
    thread_id = str(uuid4())
    response = client.post("/api/threads", json={"thread_id": thread_id}, headers=headers)
    assert response.status_code == 200, response.text
    return thread_id


def _assert_denied(response, code: str) -> None:
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["code"] == code


def test_canonical_name_without_a_grant_and_foreign_aliases_are_rejected(runtime):
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)

        # A second user has no grant, so the canonical selector resolves to no
        # alias. Direct thread creation with the bare configured name is never
        # allowed: new-chat threads are created as ``lead_agent``.
        registered = client.post("/api/v1/auth/register", json={"email": "data-agent-other@example.com", "password": "Runtime-test-only-123!"})
        assert registered.status_code == 201, registered.text
        other_headers = {"X-CSRF-Token": client.cookies["csrf_token"]}
        other_thread = _new_thread(client, other_headers)
        _assert_denied(
            _run_request(client, headers=other_headers, thread_id=other_thread, assistant_id="data-agent"),
            "system_agent_forbidden",
        )
        assert client.post("/api/threads", json={"thread_id": str(uuid4()), "assistant_id": "data-agent"}, headers=other_headers).status_code == 403

        # A second user cannot use the first user's alias either, and cannot
        # pre-bind a thread to it.
        _assert_denied(
            _run_request(client, headers=other_headers, thread_id=other_thread, assistant_id=access_name),
            "system_agent_forbidden",
        )
        denied_binding = client.post("/api/threads", json={"thread_id": str(uuid4()), "assistant_id": access_name}, headers=other_headers)
        _assert_denied(denied_binding, "system_agent_forbidden")


def test_revocation_denies_runs_but_keeps_history_readable_for_audit(runtime):
    runtime.provider.next_step = "auto_continue"
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        thread_id, _ = _stream_run(client, headers, assistant_id=access_name)
        assert _state(client, thread_id)["values"]["messages"]

        revoked = client.delete(f"/api/v1/admin/system-agents/data-agent/grants/{owner}", headers=headers)
        assert revoked.status_code == 200, revoked.text

        # Revocation stops new runs immediately...
        _assert_denied(
            _run_request(client, headers, thread_id=thread_id, assistant_id=access_name),
            "system_agent_forbidden",
        )
        # ...but the owner keeps read access to the conversation for audit.
        assert _state(client, thread_id)["values"]["messages"]
        record = client.get(f"/api/threads/{thread_id}", headers=headers)
        assert record.status_code == 200, record.text
        history = client.post(f"/api/threads/{thread_id}/history", json={"limit": 10}, headers=headers)
        assert history.status_code == 200, history.text


def test_canonical_new_chat_name_resolves_to_the_granted_alias_at_send_time(runtime):
    """The new-chat URL carries ``data-agent``; the run is bound to the alias."""
    runtime.provider.next_step = "auto_continue"
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)

        thread_id = _new_thread(client, headers)
        _stream_run(client, headers, thread_id=thread_id, assistant_id="data-agent")

        record = client.get(f"/api/threads/{thread_id}", headers=headers)
        assert record.status_code == 200, record.text
        assert record.json()["metadata"]["system_agent_access_name"] == access_name
        assert _state(client, thread_id)["values"]["messages"]


def test_frontend_thread_without_assistant_id_is_bound_to_the_alias(runtime):
    runtime.provider.next_step = "auto_continue"
    with TestClient(runtime.app) as client:
        owner, headers = _authenticate(client)
        access_name = _grant_data_agent(client, headers, owner)
        # The web client creates the thread as ``lead_agent`` before the run
        # chooses an assistant, so the alias cannot come from thread creation.
        thread_id = _new_thread(client, headers)
        _stream_run(client, headers, thread_id=thread_id, assistant_id=access_name)

        record = client.get(f"/api/threads/{thread_id}", headers=headers)
        assert record.status_code == 200, record.text
        assert record.json()["metadata"]["system_agent_access_name"] == access_name
        assert _state(client, thread_id)["values"]["messages"]

        revoked = client.delete(f"/api/v1/admin/system-agents/data-agent/grants/{owner}", headers=headers)
        assert revoked.status_code == 200, revoked.text
        # The server-written binding still identifies the thread, so the owner
        # can audit it after revocation even though the thread row says
        # ``lead_agent``. Runs stay denied (covered by the revocation test).
        assert _state(client, thread_id)["values"]["messages"]


def test_client_supplied_binding_metadata_is_discarded(runtime):
    with TestClient(runtime.app) as client:
        _owner, headers = _authenticate(client)
        thread_id = _new_thread(client, headers)
        patched = client.patch(
            f"/api/threads/{thread_id}",
            json={"metadata": {"system_agent_access_name": "data-agent- forged1"}},
            headers=headers,
        )
        assert patched.status_code == 200, patched.text
        record = client.get(f"/api/threads/{thread_id}", headers=headers)
        assert record.status_code == 200, record.text
        assert "system_agent_access_name" not in record.json()["metadata"]
