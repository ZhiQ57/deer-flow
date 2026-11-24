"""Administrator-managed system agents: registry, grants, admission, routing.

The tests drive the production functions. The only doubles are the provider
(an in-test class loaded through the real class-path resolver) and the grant
store (the real memory implementation, or a real sqlite file). No test mocks
an authorization decision it then asserts.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Mapping
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from _router_auth_helpers import call_unwrapped, make_authed_test_app
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.gateway.agent_factory as agent_factory
import app.gateway.routers.admin_system_agents as admin_router
import app.gateway.routers.agents as agents_router
from app.gateway.auth.models import User
from app.gateway.system_agents.access import (
    SYSTEM_AGENT_ACCESS_NAME_KEY,
    SYSTEM_AGENT_GRANT_ID_KEY,
    SYSTEM_AGENT_NAME_KEY,
    authorize_system_agent_for_user,
    enforce_system_agent_run_access,
    enforce_system_agent_state_access,
    enforce_system_agent_thread_access,
)
from app.gateway.system_agents.model import SYSTEM_AGENT_METADATA, SystemAgentDefinitionRow, utc_now
from app.gateway.system_agents.providers import load_system_agent_provider
from app.gateway.system_agents.registry import (
    SystemAgentConfigurationError,
    SystemAgentDefinition,
    generate_access_name,
    get_system_agent_definition,
    is_reserved_system_agent_name,
    is_system_agent_access_name,
    load_system_agent_definitions,
    resolve_system_agent_definition,
)
from app.gateway.system_agents.schema import ensure_system_agent_schema, sync_system_agent_definitions
from app.gateway.system_agents.store import (
    DbSystemAgentGrantStore,
    MemorySystemAgentGrantStore,
    SystemAgentGrant,
    SystemAgentGrantStore,
)
from deerflow.runtime.user_context import reset_current_user, set_current_user

pytestmark = pytest.mark.no_auto_user

_AGENT = "data-agent"
_ALIAS_RE = re.compile(r"^data-agent-[a-z0-9]{8}$")


_PROVIDER_CALLS: list[dict[str, Any]] = []


def fake_system_agent_provider(config, *, settings, app_config=None):
    """A provider the registry can import by function path."""
    _PROVIDER_CALLS.append({"config": config, "settings": dict(settings), "app_config": app_config})
    return f"system-agent:{settings.get('label', '')}"


def broken_system_agent_provider(config, *, settings, app_config=None):
    raise RuntimeError("provider rejected settings")


NOT_CALLABLE = object()


@pytest.fixture(autouse=True)
def _clear_provider_calls():
    _PROVIDER_CALLS.clear()
    yield
    _PROVIDER_CALLS.clear()


def _definition(
    name: str = _AGENT,
    *,
    enabled: bool = True,
    settings: Mapping[str, Any] | None = None,
    provider_path: str | None = None,
) -> SystemAgentDefinition:
    return SystemAgentDefinition(
        name=name,
        provider_path=provider_path or f"{__name__}:fake_system_agent_provider",
        settings=dict(settings or {}),
        enabled=enabled,
    )


def _app_config(
    entries: Mapping[str, Mapping[str, Any]] | None = None,
    *,
    default_role: str = "user",
) -> SimpleNamespace:
    if entries is None:
        entries = {
            _AGENT: {
                "provider": f"{__name__}:fake_system_agent_provider",
                "display_name": "Data Agent",
                "description": "Retrieval and intent labels.",
                "default_model": "test-model",
                "settings": {"label": "primary"},
            },
            "report-agent": {
                "provider": f"{__name__}:fake_system_agent_provider",
                "enabled": False,
            },
        }
    return SimpleNamespace(
        service_agents=dict(entries),
        authorization=SimpleNamespace(default_role=default_role),
    )


def _typed_app_config(entries: Mapping[str, Mapping[str, Any]] | None = None):
    """Build the production ``AppConfig`` (extra fields are allowed)."""
    from deerflow.config.app_config import AppConfig

    resolved = entries if entries is not None else _app_config().service_agents
    return AppConfig.model_validate(
        {
            "sandbox": {"use": "deerflow.sandbox.local:LocalSandboxProvider"},
            "service_agents": dict(resolved),
        }
    )


def _config(alias: str, *, user_id: str | None = "u1", role: str | None = "user") -> dict[str, Any]:
    context: dict[str, Any] = {"agent_name": alias}
    if user_id is not None:
        context["user_id"] = user_id
    if role is not None:
        context["user_role"] = role
    return {"configurable": {"agent_name": alias}, "context": context}


def _memory_store(*grants: SystemAgentGrant) -> MemorySystemAgentGrantStore:
    return MemorySystemAgentGrantStore(grants)


def _grant(user_id: str = "u1", agent_name: str = _AGENT, **overrides: Any) -> SystemAgentGrant:
    now = utc_now()
    values = {
        "id": uuid4().hex,
        "user_id": user_id,
        "agent_name": agent_name,
        "access_name": generate_access_name(agent_name),
        "enabled": True,
        "granted_by": "admin",
        "created_at": now,
        "updated_at": now,
        "expires_at": None,
        "revoked_at": None,
    }
    values.update(overrides)
    return SystemAgentGrant(**values)


# ---------------------------------------------------------------------------
# Registry and access-name reservation
# ---------------------------------------------------------------------------


def test_registry_parses_mapping_and_folds_display_metadata():
    definitions = load_system_agent_definitions(_app_config())
    by_name = {definition.name: definition for definition in definitions}

    assert list(by_name) == [_AGENT, "report-agent"]
    primary = by_name[_AGENT]
    assert primary.enabled is True
    assert primary.display_name == "Data Agent"
    assert primary.description == "Retrieval and intent labels."
    assert primary.model == "test-model"
    # Entry-level metadata is folded into the settings a provider receives.
    assert primary.settings["display_name"] == "Data Agent"
    assert primary.settings["label"] == "primary"
    assert by_name["report-agent"].enabled is False


def test_registry_folds_service_skill_catalog_into_settings():
    entries = {
        _AGENT: {
            "provider": f"{__name__}:fake_system_agent_provider",
            "service_skill": [{"name": "x-a", "enable": True, "version": "v1"}],
            "settings": {"label": "primary"},
        }
    }
    definitions = load_system_agent_definitions(_app_config(entries))
    # The catalog is written next to ``settings`` but providers receive one
    # merged mapping, so the business package does not import Gateway modules.
    assert definitions[0].settings["service_skill"] == [{"name": "x-a", "enable": True, "version": "v1"}]
    assert definitions[0].settings["label"] == "primary"


def test_registry_accepts_list_form_and_skips_only_broken_entries():
    config = SimpleNamespace(
        service_agents=[
            {"name": _AGENT, "provider": f"{__name__}:fake_system_agent_provider"},
            {"name": "Bad Name", "provider": "x:Y"},
            {"name": "no-provider"},
            {"name": "bad-settings", "provider": "x:Y", "settings": "not-a-mapping"},
            {"name": _AGENT, "provider": "other:Provider"},
        ]
    )

    definitions = load_system_agent_definitions(config)

    assert [definition.name for definition in definitions] == [_AGENT]


def test_access_names_are_alias_shaped_and_reserve_both_forms():
    alias = generate_access_name(_AGENT)
    config = _app_config()

    assert _ALIAS_RE.match(alias)
    assert is_system_agent_access_name(alias, config)
    assert not is_system_agent_access_name(_AGENT, config)
    assert is_reserved_system_agent_name(_AGENT, config)
    assert is_reserved_system_agent_name(alias, config)
    assert not is_reserved_system_agent_name("data-agent-abcdefg", config)  # 7 chars
    assert not is_reserved_system_agent_name("data-agent-abcdefghi", config)  # 9 chars
    assert not is_reserved_system_agent_name("my-data-agent-abcdefgh", config)
    assert resolve_system_agent_definition(alias, config).name == _AGENT
    assert resolve_system_agent_definition(_AGENT, config).name == _AGENT
    assert resolve_system_agent_definition("other-agent-abcdefgh", config) is None
    # Access names are case-sensitive routing names.
    assert resolve_system_agent_definition(alias.upper(), config) is None


def test_disabled_and_unknown_definitions_raise_configuration_errors():
    config = _app_config()

    with pytest.raises(SystemAgentConfigurationError, match="Unknown"):
        get_system_agent_definition("missing", config)
    with pytest.raises(SystemAgentConfigurationError, match="disabled"):
        get_system_agent_definition("report-agent", config)


# ---------------------------------------------------------------------------
# Provider loading and the assembly dispatcher
# ---------------------------------------------------------------------------


def test_provider_resolves_to_the_named_callable_without_caching():
    first = _definition(settings={"label": "one"})
    provider = load_system_agent_provider(first)

    assert provider is fake_system_agent_provider
    assert load_system_agent_provider(_definition(settings={"label": "two"})) is provider


@pytest.mark.parametrize(
    "provider_path",
    [
        "does.not.exist:Provider",
        f"{__name__}:MissingProvider",
        f"{__name__}:NOT_CALLABLE",
    ],
)
def test_provider_loading_failures_become_configuration_errors(provider_path):
    with pytest.raises(SystemAgentConfigurationError):
        load_system_agent_provider(_definition(provider_path=provider_path))


def test_dispatcher_routes_alias_to_provider_and_stamps_nothing_else(monkeypatch):
    config = _config("data-agent-abcdefgh")
    app_config = _typed_app_config()
    monkeypatch.setattr(agent_factory, "load_system_agent_provider", lambda definition: fake_system_agent_provider)
    monkeypatch.setattr(agent_factory, "assemble_lead_agent", lambda *args, **kwargs: pytest.fail("lead assembly must not run"))

    assembly = agent_factory.assemble_gateway_agent(config, app_config=app_config)

    assert assembly == "system-agent:primary"
    assert len(_PROVIDER_CALLS) == 1
    assert _PROVIDER_CALLS[0]["config"] is config
    assert _PROVIDER_CALLS[0]["app_config"] is app_config
    assert _PROVIDER_CALLS[0]["settings"]["label"] == "primary"


def test_dispatcher_wraps_provider_build_failures(monkeypatch):
    monkeypatch.setattr(agent_factory, "load_system_agent_provider", lambda definition: broken_system_agent_provider)
    with pytest.raises(SystemAgentConfigurationError, match="failed to build"):
        agent_factory.assemble_gateway_agent(_config("data-agent-abcdefgh"), app_config=_typed_app_config())


def test_dispatcher_rejects_bare_names_and_disabled_agents():
    with pytest.raises(SystemAgentConfigurationError, match="access name"):
        agent_factory.assemble_gateway_agent(_config(_AGENT), app_config=_typed_app_config())

    disabled = _typed_app_config(
        {
            "report-agent": {"provider": f"{__name__}:fake_system_agent_provider", "enabled": False},
        }
    )
    with pytest.raises(SystemAgentConfigurationError, match="disabled"):
        agent_factory.assemble_gateway_agent(_config(generate_access_name("report-agent")), app_config=disabled)


@pytest.mark.parametrize(
    "config",
    [
        _config("private-agent"),
        _config("data-agent-abcdefgh", user_id="u1") | {"context": {"agent_name": "data-agent-abcdefgh", "is_bootstrap": True}},
        _config("data-agent-abcdefgh", user_id="u1") | {"context": {"agent_name": "data-agent-abcdefgh", "is_subagent": True}},
        {"configurable": {}},
    ],
)
def test_dispatcher_falls_through_to_the_lead_assembler(monkeypatch, config):
    sentinel = object()
    monkeypatch.setattr(agent_factory, "assemble_lead_agent", lambda *args, **kwargs: sentinel)
    monkeypatch.setattr(agent_factory, "load_system_agent_provider", lambda definition: fake_system_agent_provider)

    assert agent_factory.assemble_gateway_agent(config, app_config=_typed_app_config()) is sentinel
    assert _PROVIDER_CALLS == []


# ---------------------------------------------------------------------------
# Grant store lifecycle (memory and sqlite)
# ---------------------------------------------------------------------------


async def _db_store(tmp_path) -> tuple[DbSystemAgentGrantStore, Any]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'grants.db'}")
    async with engine.begin() as connection:
        await connection.run_sync(SYSTEM_AGENT_METADATA.create_all)
    return DbSystemAgentGrantStore(async_sessionmaker(engine, expire_on_commit=False)), engine


@pytest.mark.asyncio
@pytest.mark.parametrize("backend", ["memory", "db"])
async def test_grant_lifecycle_keeps_the_alias_across_revoke_and_clears_expiry(tmp_path, backend):
    engine = None
    if backend == "memory":
        store: SystemAgentGrantStore = MemorySystemAgentGrantStore()
    else:
        store, engine = await _db_store(tmp_path)
    try:
        grant = await store.grant(user_id="u1", agent_name=_AGENT, granted_by="admin")
        assert _ALIAS_RE.match(grant.access_name)
        assert (await store.get_by_access_name(grant.access_name)).id == grant.id
        assert (await store.get_for_user("u1", _AGENT)).access_name == grant.access_name
        assert [item.id for item in await store.list_for_user("u1")] == [grant.id]
        assert [item.id for item in await store.list_for_agent(_AGENT)] == [grant.id]

        revoked = await store.revoke(user_id="u1", agent_name=_AGENT)
        assert revoked is not None and revoked.access_name == grant.access_name
        assert revoked.is_active() is False
        assert (await store.get_by_access_name(grant.access_name)).is_active() is False

        regranted = await store.grant(user_id="u1", agent_name=_AGENT, granted_by="admin-2", expires_at=None)
        assert regranted.access_name == grant.access_name
        assert regranted.granted_by == "admin-2"
        assert regranted.expires_at is None
        assert regranted.is_active() is True

        expiring = await store.grant(user_id="u1", agent_name=_AGENT, expires_at=utc_now() - timedelta(seconds=1))
        assert expiring.access_name == grant.access_name
        assert expiring.is_active() is False
        renewed = await store.grant(user_id="u1", agent_name=_AGENT)
        assert renewed.expires_at is None
        assert renewed.is_active() is True

        assert await store.revoke(user_id="missing", agent_name=_AGENT) is None
    finally:
        if engine is not None:
            await engine.dispose()


@pytest.mark.asyncio
async def test_db_grants_are_shared_between_store_instances(tmp_path):
    store, engine = await _db_store(tmp_path)
    try:
        grant = await store.grant(user_id="u1", agent_name=_AGENT)
        other = DbSystemAgentGrantStore(store._sf)
        assert (await other.get_by_access_name(grant.access_name)).user_id == "u1"
        assert (await other.get_for_user("u1", _AGENT)).id == grant.id
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_schema_creation_is_idempotent_and_a_noop_without_an_engine(tmp_path, monkeypatch):
    from deerflow.persistence import engine as engine_module

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'schema.db'}")
    monkeypatch.setattr(engine_module, "get_engine", lambda: engine)
    try:
        await ensure_system_agent_schema()
        await ensure_system_agent_schema()
        async with engine.connect() as connection:
            tables = await connection.run_sync(lambda sync_connection: inspect(sync_connection).get_table_names())
        assert "system_agent_grants" in tables
        assert "system_agent_definitions" in tables
    finally:
        await engine.dispose()

    monkeypatch.setattr(engine_module, "get_engine", lambda: None)
    await ensure_system_agent_schema()


@pytest.mark.asyncio
async def test_definition_sync_upserts_configured_agents_and_removes_missing_ones(tmp_path, monkeypatch):
    from deerflow.persistence import engine as engine_module

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'definitions.db'}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(engine_module, "get_engine", lambda: engine)
    monkeypatch.setattr(engine_module, "get_session_factory", lambda: session_factory)
    try:
        await ensure_system_agent_schema()
        await sync_system_agent_definitions(_typed_app_config())

        async with session_factory() as session:
            rows = {row.name: row for row in (await session.scalars(select(SystemAgentDefinitionRow))).all()}
        assert set(rows) == {_AGENT, "report-agent"}
        assert rows[_AGENT].provider.endswith(":fake_system_agent_provider")
        assert rows[_AGENT].display_name == "Data Agent"
        assert rows[_AGENT].settings["label"] == "primary"
        assert rows["report-agent"].enabled is False

        # A removed config entry disappears from the snapshot; grants stay.
        only_primary = _typed_app_config({_AGENT: {"provider": f"{__name__}:fake_system_agent_provider"}})
        await sync_system_agent_definitions(only_primary)
        async with session_factory() as session:
            names = set((await session.scalars(select(SystemAgentDefinitionRow.name))).all())
        assert names == {_AGENT}
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# Run admission
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_admission_allows_the_owner_and_stamps_server_owned_keys():
    grant = _grant()
    config = _config(grant.access_name)
    config["configurable"]["client_value"] = "kept"

    resolved = await enforce_system_agent_run_access(
        config,
        assistant_id=grant.access_name,
        app_config=_app_config(),
        store=_memory_store(grant),
    )

    assert resolved is grant
    for section in ("configurable", "context"):
        assert config[section][SYSTEM_AGENT_NAME_KEY] == _AGENT
        assert config[section][SYSTEM_AGENT_ACCESS_NAME_KEY] == grant.access_name
        assert config[section][SYSTEM_AGENT_GRANT_ID_KEY] == grant.id
    assert config["configurable"]["client_value"] == "kept"


@pytest.mark.asyncio
async def test_admission_passes_ordinary_and_missing_agents_through():
    store = _memory_store()
    assert await enforce_system_agent_run_access(_config("private-agent"), assistant_id="private-agent", app_config=_app_config(), store=store) is None
    assert await enforce_system_agent_run_access({"configurable": {}, "context": {"user_id": "u1"}}, app_config=_app_config(), store=store) is None


@pytest.mark.asyncio
async def test_admission_resolves_the_canonical_name_to_the_callers_alias():
    grant = _grant()
    config = _config(_AGENT)

    resolved = await enforce_system_agent_run_access(
        config,
        assistant_id=_AGENT,
        app_config=_app_config(),
        store=_memory_store(grant),
    )

    assert resolved is grant
    assert config["configurable"]["agent_name"] == grant.access_name
    assert config["context"]["agent_name"] == grant.access_name
    assert config["context"][SYSTEM_AGENT_ACCESS_NAME_KEY] == grant.access_name
    assert config["context"][SYSTEM_AGENT_NAME_KEY] == _AGENT


@pytest.mark.asyncio
async def test_admission_rejects_the_canonical_name_without_an_active_grant():
    grant = _grant(revoked_at=utc_now(), enabled=False)

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(
            _config(_AGENT),
            assistant_id=_AGENT,
            app_config=_app_config(),
            store=_memory_store(grant),
        )

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_forbidden"


@pytest.mark.asyncio
async def test_admission_rejects_a_disabled_definition():
    alias = generate_access_name("report-agent")

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(_config(alias), assistant_id=alias, app_config=_app_config(), store=_memory_store())

    assert raised.value.status_code == 503
    assert raised.value.detail["code"] == "system_agent_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize("assistant_id", [None, "lead_agent", "private-agent"])
async def test_admission_binds_the_thread_to_the_alias(assistant_id):
    grant = _grant()

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(
            _config(grant.access_name),
            assistant_id=assistant_id,
            app_config=_app_config(),
            store=_memory_store(grant),
        )

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_assistant_id_mismatch"


@pytest.mark.asyncio
async def test_admission_rejects_a_different_alias_of_the_same_system_agent_on_a_bound_thread():
    grant = _grant()
    other_alias = generate_access_name(_AGENT)

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(
            _config(grant.access_name),
            assistant_id=grant.access_name,
            thread_assistant_id=other_alias,
            app_config=_app_config(),
            store=_memory_store(grant),
        )

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_thread_mismatch"


@pytest.mark.asyncio
async def test_admission_rejects_another_system_agent_on_a_bound_thread():
    entries = {
        _AGENT: {"provider": f"{__name__}:fake_system_agent_provider"},
        "report-agent": {"provider": f"{__name__}:fake_system_agent_provider", "enabled": True},
    }
    grant = _grant()
    bound_alias = generate_access_name("report-agent")

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(
            _config(grant.access_name),
            assistant_id=grant.access_name,
            thread_assistant_id=bound_alias,
            app_config=_app_config(entries),
            store=_memory_store(grant),
        )

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_thread_mismatch"


@pytest.mark.asyncio
async def test_admission_requires_an_authenticated_user():
    grant = _grant()
    config = _config(grant.access_name, user_id=None, role=None)

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(config, assistant_id=grant.access_name, app_config=_app_config(), store=_memory_store(grant))

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_identity_required"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "grant",
    [
        _grant(user_id="someone-else"),
        _grant(enabled=False, revoked_at=utc_now()),
        _grant(expires_at=utc_now() - timedelta(seconds=1)),
    ],
    ids=["foreign-user", "revoked", "expired"],
)
async def test_admission_rejects_any_non_matching_grant(grant):
    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(
            _config(grant.access_name),
            assistant_id=grant.access_name,
            app_config=_app_config(),
            store=_memory_store(grant),
        )

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_forbidden"


@pytest.mark.asyncio
async def test_admission_rejects_a_grant_recorded_for_another_agent():
    alias = generate_access_name(_AGENT)
    grant = _grant(agent_name="report-agent", access_name=alias)

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(
            _config(alias),
            assistant_id=alias,
            app_config=_app_config(),
            store=_memory_store(grant),
        )

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_forbidden"


@pytest.mark.asyncio
async def test_admission_fails_closed_when_the_store_is_unavailable():
    class BrokenStore(MemorySystemAgentGrantStore):
        async def get_by_access_name(self, access_name: str):
            raise RuntimeError("database unavailable")

    grant = _grant()
    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_run_access(
            _config(grant.access_name),
            assistant_id=grant.access_name,
            app_config=_app_config(),
            store=BrokenStore(),
        )

    assert raised.value.status_code == 503
    assert raised.value.detail["code"] == "system_agent_unavailable"


# ---------------------------------------------------------------------------
# State reads and thread binding
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_state_access_allows_the_owner_and_uses_the_request_identity():
    grant = _grant()
    token = set_current_user(SimpleNamespace(id="u1"))
    try:
        resolved = await enforce_system_agent_state_access(grant.access_name, app_config=_app_config(), store=_memory_store(grant))
    finally:
        reset_current_user(token)

    assert resolved is grant


@pytest.mark.asyncio
async def test_state_access_requires_the_exact_alias_bound_to_the_thread():
    grant = _grant()
    other_alias = generate_access_name(_AGENT)

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_state_access(other_alias, "u1", app_config=_app_config(), store=_memory_store(grant))

    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_forbidden"


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["bare", "missing", "foreign"])
async def test_state_access_denies_unusable_aliases(case):
    alias = generate_access_name(_AGENT)
    grants: list[SystemAgentGrant] = []
    expected_code = "system_agent_forbidden"
    expected_status = 403
    if case == "bare":
        alias = _AGENT
        expected_code = "system_agent_access_name_required"
    elif case == "foreign":
        grants.append(_grant(user_id="someone-else", access_name=alias))

    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_state_access(alias, "u1", app_config=_app_config(), store=_memory_store(*grants))

    assert raised.value.status_code == expected_status
    assert raised.value.detail["code"] == expected_code


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["revoked", "disabled"])
async def test_state_access_keeps_history_readable_after_revocation_or_disable(state):
    """Audit requirement: losing run access must not hide old conversations."""
    if state == "revoked":
        grant = _grant(revoked_at=utc_now(), enabled=False)
        app_config = _app_config()
    else:
        grant = _grant(agent_name="report-agent")
        app_config = _app_config(
            {
                "report-agent": {
                    "provider": f"{__name__}:fake_system_agent_provider",
                    "enabled": False,
                }
            }
        )

    resolved = await enforce_system_agent_state_access(grant.access_name, "u1", app_config=app_config, store=_memory_store(grant))

    assert resolved is grant


@pytest.mark.asyncio
async def test_state_access_passes_ordinary_agents_and_requires_identity():
    store = _memory_store()
    assert await enforce_system_agent_state_access("private-agent", "u1", app_config=_app_config(), store=store) is None
    assert await enforce_system_agent_state_access(None, "u1", app_config=_app_config(), store=store) is None

    alias = generate_access_name(_AGENT)
    with pytest.raises(HTTPException) as raised:
        await enforce_system_agent_state_access(alias, app_config=_app_config(), store=_memory_store(_grant()))
    assert raised.value.status_code == 403
    assert raised.value.detail["code"] == "system_agent_identity_required"


@pytest.mark.asyncio
async def test_thread_binding_only_accepts_the_owner_of_the_alias():
    grant = _grant()
    config = _app_config()

    definition = await enforce_system_agent_thread_access(grant.access_name, "u1", app_config=config, store=_memory_store(grant))
    assert definition is not None and definition.name == _AGENT
    assert await enforce_system_agent_thread_access("private-agent", "u1", app_config=config, store=_memory_store(grant)) is None

    for rejected in (_AGENT, generate_access_name(_AGENT), grant.access_name):
        user_id = "someone-else" if rejected == grant.access_name else "u1"
        with pytest.raises(HTTPException) as raised:
            await enforce_system_agent_thread_access(rejected, user_id, app_config=config, store=_memory_store(grant))
        assert raised.value.status_code == 403
        assert raised.value.detail["code"] == "system_agent_forbidden"


# ---------------------------------------------------------------------------
# Admin router
# ---------------------------------------------------------------------------


class _UserRepo:
    def __init__(self, users: list[Any]) -> None:
        self.users = {str(user.id): user for user in users}

    async def get_user_by_id(self, user_id: str):
        return self.users.get(str(user_id))


def _user(*, role: str = "user", disabled: bool = False) -> User:
    user_id = uuid4()
    return User(id=user_id, email=f"{user_id.hex}@example.com", system_role=role, disabled=disabled)


def _admin_client(monkeypatch, *, caller: User, users: list[Any]):
    definitions = {
        _AGENT: _definition(settings={"display_name": "Data Agent"}),
        "report-agent": _definition("report-agent", enabled=False),
    }
    store = MemorySystemAgentGrantStore()
    monkeypatch.setattr(admin_router, "resolve_system_agent_definition", lambda name, app_config=None: definitions.get(name))
    monkeypatch.setattr(admin_router, "load_system_agent_definitions", lambda app_config=None: tuple(definitions.values()))
    monkeypatch.setattr(admin_router, "get_system_agent_grant_store", lambda: store)

    app = make_authed_test_app(user_factory=lambda: caller)
    app.include_router(admin_router.router)
    app.dependency_overrides[admin_router.get_user_repository] = lambda: _UserRepo(users)
    return TestClient(app), store


def test_admin_surface_requires_an_admin(monkeypatch):
    caller = _user(role="user")
    client, _ = _admin_client(monkeypatch, caller=caller, users=[caller])
    target = _user()

    assert client.get("/api/v1/admin/system-agents").status_code == 403
    assert client.post(f"/api/v1/admin/system-agents/{_AGENT}/grants", json={"user_id": str(target.id)}).status_code == 403
    assert client.get(f"/api/v1/admin/system-agents/{_AGENT}/grants").status_code == 403


def test_admin_lists_definitions_and_reserved_names(monkeypatch):
    admin = _user(role="admin")
    client, _ = _admin_client(monkeypatch, caller=admin, users=[admin])

    listed = client.get("/api/v1/admin/system-agents")
    assert listed.status_code == 200
    rows = {row["name"]: row for row in listed.json()}
    assert rows[_AGENT]["enabled"] is True
    assert rows[_AGENT]["display_name"] == "Data Agent"
    assert rows["report-agent"]["enabled"] is False

    reserved = client.get("/api/v1/admin/system-agents/reserved-names")
    assert reserved.status_code == 200
    assert reserved.json()["names"] == [_AGENT, "report-agent"]


def test_admin_grant_revoke_and_regrant_reuses_the_alias(monkeypatch):
    admin = _user(role="admin")
    target = _user()
    client, store = _admin_client(monkeypatch, caller=admin, users=[admin, target])

    created = client.post(f"/api/v1/admin/system-agents/{_AGENT}/grants", json={"user_id": str(target.id)})
    assert created.status_code == 201, created.text
    grant = created.json()
    assert _ALIAS_RE.match(grant["access_name"])
    assert grant["active"] is True and grant["agent_name"] == _AGENT

    regranted = client.post(f"/api/v1/admin/system-agents/{_AGENT}/grants", json={"user_id": str(target.id)})
    assert regranted.status_code == 201
    assert regranted.json()["access_name"] == grant["access_name"]

    listed = client.get(f"/api/v1/admin/system-agents/{_AGENT}/grants")
    assert listed.status_code == 200
    assert [(row["user_id"], row["active"]) for row in listed.json()] == [(str(target.id), True)]

    revoked = client.delete(f"/api/v1/admin/system-agents/{_AGENT}/grants/{target.id}")
    assert revoked.status_code == 200
    assert revoked.json()["active"] is False
    assert revoked.json()["access_name"] == grant["access_name"]

    listed = client.get(f"/api/v1/admin/system-agents/{_AGENT}/grants")
    assert len(listed.json()) == 1 and listed.json()[0]["active"] is False


def test_admin_rejects_unknown_targets_and_disabled_agents(monkeypatch):
    admin = _user(role="admin")
    target = _user()
    disabled = _user(disabled=True)
    client, _ = _admin_client(monkeypatch, caller=admin, users=[admin, target, disabled])

    assert client.post(f"/api/v1/admin/system-agents/{_AGENT}/grants", json={"user_id": "missing"}).status_code == 404
    assert client.post(f"/api/v1/admin/system-agents/{_AGENT}/grants", json={"user_id": str(disabled.id)}).status_code == 409
    assert client.post("/api/v1/admin/system-agents/missing/grants", json={"user_id": str(target.id)}).status_code == 404
    assert client.post("/api/v1/admin/system-agents/report-agent/grants", json={"user_id": str(target.id)}).status_code == 409
    assert client.delete(f"/api/v1/admin/system-agents/{_AGENT}/grants/missing").status_code == 404


# ---------------------------------------------------------------------------
# Agent listing and reserved-name writing
# ---------------------------------------------------------------------------


def _bound_user(user_id: str):
    return SimpleNamespace(id=user_id, email=f"{user_id}@example.com", system_role="user")


def test_agents_list_prepends_only_active_granted_system_agents(monkeypatch):
    user = _bound_user("u1")
    grant = _grant()
    store = _memory_store(grant)
    definitions = {_AGENT: _definition(settings={"display_name": "Data Agent"})}
    monkeypatch.setattr(agents_router, "_require_agents_api_enabled", lambda: None)
    monkeypatch.setattr(agents_router, "get_system_agent_grant_store", lambda: store)
    monkeypatch.setattr(agents_router, "resolve_system_agent_definition", lambda name, app_config=None: definitions.get(_AGENT) if name.startswith(f"{_AGENT}-") else None)
    monkeypatch.setattr(agents_router, "list_custom_agents", lambda user_id=None: [])
    monkeypatch.setattr(agents_router, "is_reserved_system_agent_name", lambda name, app_config=None: name == _AGENT)

    token = set_current_user(user)
    try:
        response = asyncio.run(call_unwrapped(agents_router.list_agents, SimpleNamespace()))
    finally:
        reset_current_user(token)

    assert [agent.name for agent in response.agents] == [grant.access_name]
    assert response.agents[0].system_agent is True
    assert response.agents[0].display_name == "Data Agent"


def test_agents_list_hides_reserved_custom_agents(monkeypatch):
    user = _bound_user("u1")
    custom = SimpleNamespace(
        name=_AGENT,
        display_name=None,
        description="shadow",
        model=None,
        tool_groups=None,
        mcp_plugins=None,
        knowledge_scope=None,
        skills=None,
        allowed_subagents=None,
        model_settings=None,
        thinking_enabled=None,
        reasoning_effort=None,
        memory_enabled=True,
    )
    monkeypatch.setattr(agents_router, "_require_agents_api_enabled", lambda: None)
    monkeypatch.setattr(agents_router, "get_system_agent_grant_store", lambda: _memory_store())
    monkeypatch.setattr(agents_router, "is_reserved_system_agent_name", lambda name, app_config=None: name == _AGENT)
    monkeypatch.setattr(agents_router, "list_custom_agents", lambda user_id=None: [custom])
    monkeypatch.setattr(agents_router, "_agent_config_to_response", lambda *args, **kwargs: agents_router.AgentResponse(name=custom.name))

    token = set_current_user(user)
    try:
        response = asyncio.run(call_unwrapped(agents_router.list_agents, SimpleNamespace()))
    finally:
        reset_current_user(token)

    assert response.agents == []


def test_agents_get_returns_a_synthetic_readonly_entry(monkeypatch):
    user = _bound_user("u1")
    grant = _grant()
    definition = _definition()
    monkeypatch.setattr(agents_router, "_require_agents_api_enabled", lambda: None)
    monkeypatch.setattr(agents_router, "authorize_system_agent_for_user", _async_return((definition, grant)))

    token = set_current_user(user)
    try:
        response = asyncio.run(call_unwrapped(agents_router.get_agent, grant.access_name, SimpleNamespace()))
    finally:
        reset_current_user(token)

    assert response.name == grant.access_name
    assert response.system_agent is True
    assert response.soul == ""


def _async_return(value):
    async def _call(*args, **kwargs):
        return value

    return _call


def test_reserved_names_cannot_be_created_or_checked_available(monkeypatch):
    monkeypatch.setattr(agents_router, "is_reserved_system_agent_name", lambda name, app_config=None: name == _AGENT)
    monkeypatch.setattr(agents_router, "_require_agents_api_enabled", lambda: None)

    checked = asyncio.run(call_unwrapped(agents_router.check_agent_name, _AGENT, SimpleNamespace()))
    assert checked == {"available": False, "name": _AGENT, "reason": "reserved by a system agent"}

    body = agents_router.AgentCreateRequest(name=_AGENT)
    with pytest.raises(HTTPException) as raised:
        asyncio.run(call_unwrapped(agents_router.create_agent_endpoint, body, SimpleNamespace()))
    assert raised.value.status_code == 409


@pytest.mark.asyncio
async def test_authorize_system_agent_for_user_hides_foreign_grants():
    grant = _grant()
    config = _app_config()
    assert await authorize_system_agent_for_user(grant.access_name, "u1", app_config=config, store=_memory_store(grant)) is not None
    assert await authorize_system_agent_for_user(grant.access_name, "u2", app_config=config, store=_memory_store(grant)) is None
    assert await authorize_system_agent_for_user(_AGENT, "u1", app_config=config, store=_memory_store(grant)) is None
    assert await authorize_system_agent_for_user("private-agent", "u1", app_config=config, store=_memory_store(grant)) is None
