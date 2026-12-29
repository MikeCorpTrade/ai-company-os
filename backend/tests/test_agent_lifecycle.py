"""Cycle de vie d'un agent : désactiver, réactiver, supprimer (TS-034, TASK-076 et TASK-044)."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.domain.agents import (
    AgentDisabledError,
    AgentNotFoundError,
    AgentRepository,
    AgentState,
)
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.permission_admin import grant_permission
from aicos.domain.agents.permissions import DecisionReason, authorize
from aicos.governance.capabilities import Capability
from tests.api_client import DELETION, Api, payload, running_api
from tests.postgres import LIVE_WORKER

pytestmark = pytest.mark.anyio

REASON = {"reason": "En pause."}
CONFIRMED = {"reason": "Plus utile.", "confirm": True}


@pytest.fixture
async def api(committing_engine: AsyncEngine, migrated_url: str) -> AsyncIterator[Api]:
    async with running_api(migrated_url) as running:
        yield running


# --- Domaine


async def test_disabled_agent_is_not_assignable_and_can_do_nothing(
    repo: AgentRepository, session: AsyncSession
) -> None:
    agent_id = (await repo.create(payload())).id
    await session.execute(LIVE_WORKER)
    await session.execute(text("UPDATE agents SET status = 'working'"))
    await grant_permission(
        session, agent_id, Capability.TASKS_READ, "sales", actor="ceo-local", reason="Besoin."
    )

    async def decision() -> DecisionReason:
        return (await authorize(session, agent_id, "tasks.read", "sales")).reason

    await repo.lock_assignable(agent_id)
    assert await decision() is DecisionReason.GRANTED

    await repo.disable(agent_id, actor="ceo-local", reason="En pause.")
    with pytest.raises(AgentDisabledError):
        await repo.lock_assignable(agent_id)
    assert await decision() is DecisionReason.AGENT_DISABLED

    await repo.enable(agent_id)
    await repo.lock_assignable(agent_id)
    assert await decision() is DecisionReason.GRANTED

    await repo.soft_delete(agent_id, **DELETION)
    for unknown in (agent_id, uuid7()):
        with pytest.raises(AgentNotFoundError):
            await repo.lock_assignable(unknown)
        with pytest.raises(AgentNotFoundError):
            await repo.disable(unknown, actor="ceo-local", reason="Non.")
        with pytest.raises(AgentNotFoundError):
            await repo.enable(unknown)


async def test_disable_then_enable_restores_the_same_agent(repo: AgentRepository) -> None:
    before = await repo.create(payload())

    disabled, changed = await repo.disable(before.id, actor="ceo-local", reason="En pause.")
    again, changed_again = await repo.disable(before.id, actor="autre", reason="Autre.")
    enabled, _ = await repo.enable(before.id)

    assert (changed, changed_again) == (True, False)
    assert again == disabled
    assert disabled.state is AgentState.DISABLED
    assert (disabled.disabled_by, disabled.disabled_reason) == ("ceo-local", "En pause.")
    assert enabled == before
    assert await repo.enable(before.id) == (before, False)


async def test_agent_cannot_be_disabled_during_an_assignment(
    committing_engine: AsyncEngine,
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = (await AgentRepository(session).create(payload())).id

    async with AsyncSession(committing_engine) as assigning, AsyncSession(committing_engine) as ceo:
        await AgentRepository(assigning).lock_assignable(agent_id)
        disabling = asyncio.create_task(
            AgentRepository(ceo).disable(agent_id, actor="ceo-local", reason="En pause.")
        )
        done, _ = await asyncio.wait({disabling}, timeout=0.3)
        assert not done
        await assigning.commit()
        assert (await disabling)[1]
        await ceo.commit()


async def test_state_filter(repo: AgentRepository) -> None:
    ids: dict[AgentState, UUID] = {}
    for state in AgentState:
        ids[state] = (await repo.create(payload(state.value))).id
    await repo.disable(ids[AgentState.DISABLED], actor="ceo-local", reason="En pause.")
    # Désactivé puis supprimé : l'état est « supprimé ».
    await repo.disable(ids[AgentState.DELETED], actor="ceo-local", reason="En pause.")
    await repo.soft_delete(ids[AgentState.DELETED], **DELETION)

    for state, agent_id in ids.items():
        [found] = await repo.list(state=state)
        assert (found.id, found.state) == (agent_id, state)
    assert len(await repo.list()) == 2


# --- API et audit


async def test_lifecycle_through_the_api(api: Api) -> None:
    agent = await api.create()
    assert agent["state"] == "active"
    url = f"/agents/{agent['id']}"
    api.audit.events.clear()

    async def post(action: str, body: dict[str, Any]) -> dict[str, Any]:
        response = await api.client.post(f"{url}/{action}", json=body)
        assert response.status_code == 200, response.text
        result: dict[str, Any] = response.json()
        return result

    disabled = await post("disable", REASON)
    assert await post("disable", {"reason": "Encore."}) == disabled
    assert (disabled["state"], disabled["disabled_reason"]) == ("disabled", "En pause.")
    # Toujours visible et modifiable.
    assert (await api.client.get("/agents", params={"state": "disabled"})).json()["items"] == [
        disabled
    ]
    assert await post("enable", {"reason": "Reprise."}) == agent
    assert await post("enable", {"reason": "Encore."}) == agent
    await post("disable", REASON)

    deleted = await post("delete", CONFIRMED)
    assert await post("delete", {"reason": "Encore.", "confirm": True}) == deleted
    assert (deleted["state"], deleted["deleted_by"], deleted["deleted_reason"]) == (
        "deleted",
        "ceo-local",
        "Plus utile.",
    )
    assert (await api.client.get(url)).status_code == 404
    assert (await api.client.post(f"{url}/disable", json=REASON)).status_code == 404
    listed = await api.client.get("/agents", params={"state": "deleted"})
    assert listed.json()["items"] == [deleted]

    # Une ligne d'audit par changement réel, aucune pour les répétitions.
    trail = [
        (event.action, event.delta["state"].before, event.delta["state"].after, event.context)
        for event in api.audit.events
    ]
    assert trail == [
        ("agent.disabled", "active", "disabled", REASON),
        ("agent.enabled", "disabled", "active", {"reason": "Reprise."}),
        ("agent.disabled", "active", "disabled", REASON),
        ("agent.deleted", "disabled", "deleted", {"reason": "Plus utile."}),
    ]


async def test_supervisor_deletion_is_refused_through_the_api(api: Api) -> None:
    boss = await api.create("Boss")
    await api.create("Ada", supervisor_id=boss["id"])
    api.audit.events.clear()

    response = await api.client.post(f"/agents/{boss['id']}/delete", json=CONFIRMED)

    assert (response.status_code, response.json()["code"]) == (409, "agent_has_subordinates")
    assert (await api.client.get(f"/agents/{boss['id']}")).json() == boss
    assert api.audit.events == []


@pytest.mark.parametrize("action", ["disable", "enable", "delete"])
async def test_unknown_agent(api: Api, action: str) -> None:
    body = CONFIRMED if action == "delete" else REASON
    response = await api.client.post(f"/agents/{uuid7()}/{action}", json=body)
    assert (response.status_code, response.json()["code"]) == (404, "agent_not_found")


@pytest.mark.parametrize(
    ("action", "body", "field"),
    [
        ("disable", {}, "reason"),
        ("disable", {"reason": " "}, "reason"),
        ("enable", {"reason": "x" * 501}, "reason"),
        ("delete", {"reason": "Plus utile."}, "confirm"),
        ("delete", {**CONFIRMED, "confirm": False}, "confirm"),
        ("delete", {**CONFIRMED, "confirm": 1}, "confirm"),
        ("delete", {**CONFIRMED, "confirm": "true"}, "confirm"),
        ("delete", {"confirm": True}, "reason"),
        ("delete", {**CONFIRMED, "deleted_by": "x"}, "deleted_by"),
    ],
)
async def test_reason_and_confirmation_are_required(
    api: Api, action: str, body: dict[str, Any], field: str
) -> None:
    agent = await api.create()

    response = await api.client.post(f"/agents/{agent['id']}/{action}", json=body)

    assert (response.status_code, response.json()["code"]) == (422, "validation_error")
    assert [error["field"] for error in response.json()["fields"]] == [field]
    assert (await api.client.get(f"/agents/{agent['id']}")).json() == agent
