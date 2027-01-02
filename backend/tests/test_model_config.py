"""Modèle LLM par agent et budget externe sur PostgreSQL (TS-037, TASK-054 à TASK-056)."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.domain.agents import (
    AgentNotFoundError,
    AgentRepository,
    InvalidAgentError,
    ModelRefusedError,
)
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.model_config import (
    ModelChoice,
    choose_model,
    get_agent_model,
    list_model_configs,
    usable_model,
)
from aicos.domain.llm_catalog import ModelState, list_models
from aicos.governance import cost_guard
from aicos.governance.cost_guard import CostClass, cost_allowed
from tests.api_client import DELETION, Api, payload, running_api

pytestmark = pytest.mark.anyio

CEO = "ceo-local"


@pytest.fixture
async def agent_id(repo: AgentRepository) -> UUID:
    return (await repo.create(payload())).id


@pytest.fixture
async def api(committing_engine: AsyncEngine, app_url: str) -> AsyncIterator[Api]:
    async with running_api(app_url) as running:
        yield running


async def add_model(
    session: AsyncSession,
    code: str = "small",
    *,
    provider: str = "local",
    provider_cost: str = "free",
    cost: str = "free",
    provider_enabled: bool = True,
    enabled: bool = True,
) -> UUID:
    """Catalogue écrit en SQL : aucune fonction de l'application ne le fait."""
    await session.execute(
        text(
            "INSERT INTO llm_providers (id, code, cost_class, enabled)"
            " VALUES (gen_random_uuid(), :code, :cost, :enabled) ON CONFLICT (code) DO NOTHING"
        ),
        {"code": provider, "cost": provider_cost, "enabled": provider_enabled},
    )
    model_id = uuid7()
    await session.execute(
        text(
            "INSERT INTO llm_models"
            " (id, provider_id, code, cost_class, enabled, max_output_tokens)"
            " SELECT :id, id, :code, :cost, :enabled, 4096"
            " FROM llm_providers WHERE code = :provider"
        ),
        {"id": model_id, "code": code, "cost": cost, "enabled": enabled, "provider": provider},
    )
    return model_id


async def committed_model(engine: AsyncEngine, code: str = "small", **options: Any) -> str:
    async with AsyncSession(engine) as session, session.begin():
        return str(await add_model(session, code, **options))


async def choose(session: AsyncSession, agent_id: UUID, model_id: UUID, **params: Any) -> UUID:
    _, config = await choose_model(
        session, agent_id, ModelChoice(model_id=model_id, **params), author=CEO
    )
    return config.id


# --- Garde de coût (CA3)


def test_paid_is_refused_without_any_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AICOS_PAID_PROVIDERS", "true")

    assert cost_guard.PAID_PROVIDERS is False
    assert cost_allowed(CostClass.FREE, CostClass.FREE)
    assert not cost_allowed(CostClass.PAID)
    assert not cost_allowed(CostClass.FREE, CostClass.PAID)


# --- Catalogue et choix (CA1, CA2, CA3, CA5)


async def test_catalog_is_empty_and_agent_has_no_model(
    session: AsyncSession, agent_id: UUID
) -> None:
    assert await list_models(session) == []
    current = await get_agent_model(session, agent_id)
    assert (current.config, current.state) == (None, ModelState.NOT_CONFIGURED)
    with pytest.raises(ModelRefusedError) as refused:
        await usable_model(session, agent_id)
    assert refused.value.state is ModelState.NOT_CONFIGURED


async def test_choice_is_referenced_by_the_agent(
    session: AsyncSession, repo: AgentRepository, agent_id: UUID
) -> None:
    model_id = await add_model(session)
    before = await repo.get(agent_id)

    config_id = await choose(session, agent_id, model_id, temperature=0.2, max_output_tokens=4096)

    after = await repo.get(agent_id)
    assert after == before.model_copy(update={"model_config_id": config_id})
    config = await usable_model(session, agent_id)
    assert (config.id, config.number, config.author) == (config_id, 1, CEO)
    assert (config.provider, config.model) == ("local", "small")
    assert (config.temperature, config.max_output_tokens) == (0.2, 4096)


REFUSED = [
    ({"provider_cost": "paid"}, ModelState.PAID_REFUSED),
    ({"cost": "paid"}, ModelState.PAID_REFUSED),
    ({"provider_cost": "paid", "provider_enabled": False}, ModelState.PAID_REFUSED),
    ({"provider_enabled": False}, ModelState.PROVIDER_DISABLED),
    ({"enabled": False}, ModelState.MODEL_DISABLED),
]


@pytest.mark.parametrize(("options", "state"), REFUSED, ids=str)
async def test_refused_model_cannot_be_chosen(
    session: AsyncSession, repo: AgentRepository, agent_id: UUID, options: Any, state: ModelState
) -> None:
    model_id = await add_model(session, **options)

    with pytest.raises(ModelRefusedError) as refused:
        await choose(session, agent_id, model_id)

    assert refused.value.state is state
    assert (await repo.get(agent_id)).model_config_id is None
    assert [model.state for model in await list_models(session)] == [state]


@pytest.mark.parametrize(
    ("statement", "state"),
    [
        ("UPDATE llm_models SET cost_class = 'paid' WHERE code = 'small'", "paid_refused"),
        ("UPDATE llm_providers SET cost_class = 'paid' WHERE code = 'local'", "paid_refused"),
        ("UPDATE llm_providers SET enabled = false WHERE code = 'local'", "provider_disabled"),
        ("UPDATE llm_models SET enabled = false WHERE code = 'small'", "model_disabled"),
    ],
)
async def test_model_already_chosen_is_refused_without_fallback(
    session: AsyncSession, agent_id: UUID, statement: str, state: str
) -> None:
    """Un autre modèle gratuit est disponible : il n'est jamais pris à la place."""
    config_id = await choose(session, agent_id, await add_model(session))
    await add_model(session, "other", provider="other")

    await session.execute(text(statement))

    with pytest.raises(ModelRefusedError) as refused:
        await usable_model(session, agent_id)
    assert refused.value.state == state
    current = await get_agent_model(session, agent_id)
    assert current.config is not None
    assert (current.config.id, current.state) == (config_id, state)


async def test_unknown_model_agent_or_limit(
    session: AsyncSession, repo: AgentRepository, agent_id: UUID
) -> None:
    model_id = await add_model(session)
    with pytest.raises(ModelRefusedError) as refused:
        await choose(session, agent_id, uuid7())
    assert refused.value.state is ModelState.UNKNOWN_MODEL
    with pytest.raises(InvalidAgentError) as invalid:
        await choose(session, agent_id, model_id, max_output_tokens=4097)
    assert set(invalid.value.errors) == {"max_output_tokens"}

    await repo.soft_delete(agent_id, **DELETION)
    for unknown in (agent_id, uuid7()):
        with pytest.raises(AgentNotFoundError):
            await choose(session, unknown, model_id)
        with pytest.raises(AgentNotFoundError):
            await usable_model(session, unknown)
        with pytest.raises(AgentNotFoundError):
            await list_model_configs(session, unknown, limit=1)


# --- Historique (CA6)


async def test_a_change_leaves_previous_configs_untouched(
    session: AsyncSession, agent_id: UUID
) -> None:
    model_id = await add_model(session)
    first = await choose(session, agent_id, model_id, temperature=0)
    [before] = await list_model_configs(session, agent_id, limit=10)

    assert await choose(session, agent_id, model_id, temperature=0) == first
    second = await choose(session, agent_id, model_id, temperature=1)
    back = await choose(session, agent_id, model_id, temperature=0)

    history = await list_model_configs(session, agent_id, limit=10)
    assert [(item.id, item.number) for item in history] == [(back, 3), (second, 2), (first, 1)]
    assert history[-1] == before


async def test_concurrent_choices_lose_nothing(committing_engine: AsyncEngine) -> None:
    model_id = UUID(await committed_model(committing_engine))
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = (await AgentRepository(session).create(payload())).id

    async def change(index: int) -> None:
        async with AsyncSession(committing_engine) as session, session.begin():
            await choose(session, agent_id, model_id, max_output_tokens=index + 1)

    await asyncio.gather(*(change(index) for index in range(6)))

    async with AsyncSession(committing_engine) as session:
        history = await list_model_configs(session, agent_id, limit=10)
        assert [item.number for item in history] == [6, 5, 4, 3, 2, 1]
        assert (await usable_model(session, agent_id)).id == history[0].id


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE agent_model_configs SET temperature = 1",
        "DELETE FROM agent_model_configs",
        "UPDATE llm_models SET code = 'renamed'",
        "UPDATE llm_providers SET code = 'renamed'",
        "DELETE FROM llm_models",
        "UPDATE agents SET external_budget_cents = -1",
        "UPDATE agents SET external_budget_cents = NULL",
        "INSERT INTO llm_providers (id, code, cost_class)"
        " VALUES (gen_random_uuid(), 'x', 'unknown')",
    ],
)
async def test_database_refuses_tampering(
    session: AsyncSession, agent_id: UUID, statement: str
) -> None:
    await choose(session, agent_id, await add_model(session))
    with pytest.raises(IntegrityError):
        await session.execute(text(statement))


async def test_config_of_another_agent_cannot_be_active(
    session: AsyncSession, repo: AgentRepository, agent_id: UUID
) -> None:
    config_id = await choose(session, agent_id, await add_model(session))
    other = (await repo.create(payload("Bob"))).id
    with pytest.raises(DBAPIError):
        await session.execute(
            text("UPDATE agents SET model_config_id = :config WHERE id = :id"),
            {"config": config_id, "id": other},
        )


# --- API, budget et audit (CA4, CA6, CA7)


async def test_budget_is_zero_and_not_writable(api: Api) -> None:
    agent = await api.create()
    assert agent["external_budget_cents"] == 0

    created = await api.client.post("/agents", json=payload("Bob", external_budget_cents=100))
    patched = await api.patch(agent["id"], 1, external_budget_cents=100)

    assert (created.status_code, patched.status_code) == (422, 422)
    read = (await api.client.get(f"/agents/{agent['id']}")).json()
    assert read["external_budget_cents"] == 0


async def test_choose_read_and_audit_through_the_api(
    api: Api, committing_engine: AsyncEngine
) -> None:
    assert (await api.client.get("/models")).json() == []
    model_id = await committed_model(committing_engine)
    agent = await api.create()
    url = f"/agents/{agent['id']}/model"
    assert (await api.client.get(url)).json() == {"config": None, "state": "not_configured"}
    api.audit.events.clear()

    chosen = await api.client.put(url, json={"model_id": model_id, "temperature": 1})
    same = await api.client.put(url, json={"model_id": model_id, "temperature": 1.0})
    changed = await api.client.put(url, json={"model_id": model_id, "max_output_tokens": 10})

    assert [item.status_code for item in (chosen, same, changed)] == [200, 200, 200]
    assert same.json() == chosen.json()
    assert (await api.client.get(url)).json() == changed.json()
    first, second = api.audit.events
    assert {first.action, second.action} == {"agent.model_changed"}
    assert (str(first.target.id), first.actor, first.version) == (agent["id"], CEO, 1)
    assert (first.delta["model"].before, first.delta["model"].after) == (None, "small")
    assert set(second.delta) == {"model_config_id", "temperature", "max_output_tokens"}
    assert (second.delta["temperature"].before, second.delta["temperature"].after) == (1.0, None)

    page = (await api.client.get(f"{url}/history", params={"limit": 1})).json()
    assert page == {"items": [changed.json()["config"]], "next_cursor": 2}
    rest = (await api.client.get(f"{url}/history", params={"cursor": 2})).json()
    assert rest == {"items": [chosen.json()["config"]], "next_cursor": None}


async def test_no_secret_is_accepted_nor_returned(api: Api, committing_engine: AsyncEngine) -> None:
    model_id = await committed_model(committing_engine)
    agent = await api.create()
    url = f"/agents/{agent['id']}/model"

    refused = await api.client.put(url, json={"model_id": model_id, "api_key": "sk-s3cr3t"})
    assert refused.status_code == 422
    assert "sk-s3cr3t" not in refused.text

    config = (await api.client.put(url, json={"model_id": model_id})).json()["config"]
    assert set(config) == {
        "id",
        "agent_id",
        "number",
        "model_id",
        "provider",
        "model",
        "temperature",
        "max_output_tokens",
        "author",
        "created_at",
    }
    [model] = (await api.client.get("/models")).json()
    assert set(model) == {"id", "provider", "code", "cost_class", "max_output_tokens", "state"}


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"cost": "paid"}, "paid_model_refused"),
        ({"enabled": False}, "model_disabled"),
        ({"provider_enabled": False}, "model_disabled"),
        (None, "unknown_model"),
    ],
    ids=str,
)
async def test_refusals_through_the_api(
    api: Api, committing_engine: AsyncEngine, options: Any, code: str
) -> None:
    model_id = str(uuid7())
    if options is not None:
        model_id = await committed_model(committing_engine, **options)
    agent = await api.create()
    api.audit.events.clear()

    response = await api.client.put(f"/agents/{agent['id']}/model", json={"model_id": model_id})

    assert (response.status_code, response.json()["code"]) == (422, code)
    assert response.json()["fields"][0]["field"] == "model_id"
    assert api.audit.events == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("temperature", -0.1),
        ("temperature", 2.1),
        ("temperature", "1"),
        ("temperature", True),
        ("max_output_tokens", 0),
        ("max_output_tokens", 4097),
        ("max_output_tokens", 2**31),
        ("max_output_tokens", 1.5),
        ("model_id", "x"),
        ("author", "x"),
    ],
)
async def test_parameters_are_bounded(
    api: Api, committing_engine: AsyncEngine, field: str, value: object
) -> None:
    model_id = await committed_model(committing_engine)
    agent = await api.create()

    response = await api.client.put(
        f"/agents/{agent['id']}/model", json={"model_id": model_id, field: value}
    )

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")
    assert [error["field"] for error in response.json()["fields"]] == [field]
