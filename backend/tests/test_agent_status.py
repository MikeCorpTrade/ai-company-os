"""Statuts runtime sur PostgreSQL : matrice, historique, heartbeat et ``offline`` (TS-020)."""

import asyncio
from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.domain.agents import (
    Agent,
    AgentNotFoundError,
    AgentRepository,
    AgentStatus,
    AgentStatusEvent,
    InvalidStatusTransitionError,
    StatusSource,
    change_status,
    record_heartbeat,
)
from aicos.domain.agents.ids import uuid7
from aicos.domain.workers import WorkerProcess
from tests.api_client import DELETION, payload, running_api

pytestmark = pytest.mark.anyio

OFFLINE_AFTER = timedelta(seconds=30)
STATUSES = list(AgentStatus)

# ADR-0020, recopiée ligne par ligne : dans l'ordre de STATUSES, « x » = transition permise.
MATRIX = {
    #            idle thinking working waiting blocked error offline
    "idle": "    .    x        .       x       .       x     x",
    "thinking": "x    .        x       x       x       x     x",
    "working": " x    x        .       x       x       x     x",
    "waiting": " x    x        x       .       x       x     x",
    "blocked": " x    x        .       .       .       .     x",
    "error": "   x    .        .       .       .       .     x",
    "offline": " x    .        .       x       x       .     .",
}
PAIRS = [
    (AgentStatus(source), target, mark == "x")
    for source, row in MATRIX.items()
    for target, mark in zip(STATUSES, row.split(), strict=True)
    if source != target
]


async def new_agent(session: AsyncSession, name: str = "Ada") -> UUID:
    return (await AgentRepository(session).create(payload(name))).id


async def write_status(session: AsyncSession, agent_id: UUID, status: AgentStatus) -> None:
    """Pose un état de départ sans passer par la matrice."""
    await session.execute(update(Agent).where(Agent.id == agent_id).values(status=status))


async def written_status(session: AsyncSession, agent_id: UUID) -> AgentStatus | None:
    return await session.scalar(select(Agent.status).where(Agent.id == agent_id))


async def move(session: AsyncSession, agent_id: UUID, to: AgentStatus) -> bool:
    return await change_status(
        session, agent_id, to, source=StatusSource.RUN, reason="test", correlation_id=uuid7()
    )


async def beat(session: AsyncSession, worker_id: UUID) -> None:
    await record_heartbeat(session, worker_id, offline_after=OFFLINE_AFTER)


async def silence(session: AsyncSession, worker_id: UUID, seconds: float) -> datetime:
    """Recule le dernier heartbeat : horloge contrôlée, sans attente réelle."""
    await session.execute(
        update(WorkerProcess)
        .where(WorkerProcess.id == worker_id)
        .values(last_heartbeat_at=func.clock_timestamp() - timedelta(seconds=seconds))
    )
    last = await session.scalar(
        select(WorkerProcess.last_heartbeat_at).where(WorkerProcess.id == worker_id)
    )
    assert last is not None
    return last


async def events(session: AsyncSession, agent_id: UUID) -> Sequence[AgentStatusEvent]:
    statement = select(AgentStatusEvent).where(AgentStatusEvent.agent_id == agent_id)
    return (await session.scalars(statement.order_by(AgentStatusEvent.id))).all()


def steps(history: Sequence[AgentStatusEvent]) -> list[tuple[str, str, str]]:
    return [(event.from_status, event.to_status, event.reason) for event in history]


# --- Matrice (CA1, CA2) et historique (CA4)


@pytest.mark.parametrize(("source", "target", "allowed"), PAIRS)
async def test_matrix(
    session: AsyncSession, source: AgentStatus, target: AgentStatus, allowed: bool
) -> None:
    agent_id = await new_agent(session)
    await write_status(session, agent_id, source)

    if allowed:
        assert await move(session, agent_id, target)
        assert await written_status(session, agent_id) is target
        assert len(await events(session, agent_id)) == 1
    else:
        with pytest.raises(InvalidStatusTransitionError) as error:
            await move(session, agent_id, target)
        assert (error.value.current, error.value.to) == (source, target)
        assert await written_status(session, agent_id) is source
        assert await events(session, agent_id) == []


async def test_event_keeps_every_detail_and_profile_is_untouched(session: AsyncSession) -> None:
    agent_id, correlation_id = await new_agent(session), uuid7()
    before = await session.get_one(Agent, agent_id)
    version, updated_at = before.version, before.updated_at

    await change_status(
        session,
        agent_id,
        AgentStatus.IDLE,
        source=StatusSource.HEARTBEAT,
        reason="worker_available",
        correlation_id=correlation_id,
    )

    [event] = await events(session, agent_id)
    assert (event.from_status, event.to_status) == (AgentStatus.OFFLINE, AgentStatus.IDLE)
    assert (event.source, event.reason) == (StatusSource.HEARTBEAT, "worker_available")
    assert event.correlation_id == correlation_id
    assert event.occurred_at <= event.recorded_at
    await session.refresh(before)
    assert (before.version, before.updated_at) == (version, updated_at)


async def test_same_status_is_not_a_transition(session: AsyncSession) -> None:
    agent_id = await new_agent(session)

    assert not await move(session, agent_id, AgentStatus.OFFLINE)
    assert await events(session, agent_id) == []


async def test_unknown_or_deleted_agent_is_refused(session: AsyncSession) -> None:
    deleted = await new_agent(session)
    await AgentRepository(session).soft_delete(deleted, **DELETION)

    for agent_id in (deleted, uuid7()):
        with pytest.raises(AgentNotFoundError):
            await move(session, agent_id, AgentStatus.IDLE)


@pytest.mark.parametrize(
    "statement",
    ["UPDATE agent_status_events SET reason = 'autre'", "DELETE FROM agent_status_events"],
)
async def test_history_is_append_only(session: AsyncSession, statement: str) -> None:
    await move(session, await new_agent(session), AgentStatus.IDLE)

    with pytest.raises(IntegrityError, match="ajout seul"):
        await session.execute(text(statement))


async def test_concurrent_transitions_are_checked_one_after_the_other(
    committing_engine: AsyncEngine,
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await new_agent(session)
        await write_status(session, agent_id, AgentStatus.IDLE)

    async def fail_run() -> None:
        async with AsyncSession(committing_engine) as session, session.begin():
            await move(session, agent_id, AgentStatus.ERROR)

    async with AsyncSession(committing_engine) as first, first.begin():
        await move(first, agent_id, AgentStatus.THINKING)
        second = asyncio.create_task(fail_run())
        await asyncio.sleep(0.2)
        assert not second.done()  # attend le verrou de la ligne
        await move(first, agent_id, AgentStatus.BLOCKED)

    # idle → error était permis, blocked → error ne l'est pas : l'état relu est bien le dernier.
    with pytest.raises(InvalidStatusTransitionError):
        await second


# --- Heartbeat et calcul d'offline (CA5, CA6)


async def test_new_agent_is_offline_until_a_worker_takes_it(
    session: AsyncSession, repo: AgentRepository
) -> None:
    agent_id = await new_agent(session)
    assert (await repo.get(agent_id)).status is AgentStatus.OFFLINE

    await beat(session, uuid7())

    assert (await repo.get(agent_id)).status is AgentStatus.IDLE
    assert steps(await events(session, agent_id)) == [("offline", "idle", "worker_available")]


async def test_silent_worker_makes_agents_offline_without_any_write(
    session: AsyncSession, repo: AgentRepository
) -> None:
    agent_id, worker_id = await new_agent(session), uuid7()
    await beat(session, worker_id)

    await silence(session, worker_id, 29)
    assert (await repo.get(agent_id)).status is AgentStatus.IDLE

    await silence(session, worker_id, 31)
    assert (await repo.get(agent_id)).status is AgentStatus.OFFLINE
    # Le filtre de la liste suit l'état effectif, et non le dernier état écrit.
    assert [a.id for a in await repo.list(status=AgentStatus.OFFLINE)] == [agent_id]
    assert await repo.list(status=AgentStatus.IDLE) == []
    updated = await repo.update(agent_id, {"job_title": "CFO"}, expected_version=1)
    assert updated.status is AgentStatus.OFFLINE

    assert await written_status(session, agent_id) is AgentStatus.IDLE
    assert len(await events(session, agent_id)) == 1


@pytest.mark.parametrize("same_worker", [True, False], ids=["même worker", "worker relancé"])
async def test_returning_worker_records_the_outage_then_restores(
    session: AsyncSession, repo: AgentRepository, same_worker: bool
) -> None:
    agent_id, worker_id = await new_agent(session), uuid7()
    await beat(session, worker_id)
    await write_status(session, agent_id, AgentStatus.THINKING)
    last_heartbeat = await silence(session, worker_id, 120)

    await beat(session, worker_id if same_worker else uuid7())

    assert (await repo.get(agent_id)).status is AgentStatus.IDLE
    history = (await events(session, agent_id))[1:]
    assert steps(history) == [
        ("thinking", "offline", "heartbeat_lost"),
        ("offline", "idle", "worker_available"),
    ]
    assert history[0].occurred_at == last_heartbeat + OFFLINE_AFTER
    assert history[0].correlation_id == history[1].correlation_id


async def test_one_live_worker_is_enough(session: AsyncSession, repo: AgentRepository) -> None:
    agent_id, lost, alive = await new_agent(session), uuid7(), uuid7()
    await beat(session, lost)
    await beat(session, alive)
    await silence(session, lost, 3600)

    assert (await repo.get(agent_id)).status is AgentStatus.IDLE
    await beat(session, lost)
    assert len(await events(session, agent_id)) == 1


async def test_regular_heartbeats_change_no_status(
    session: AsyncSession, repo: AgentRepository
) -> None:
    """CA6, CA7 : tant que le worker bat, attente et erreur restent telles quelles."""
    agent_id, worker_id = await new_agent(session), uuid7()
    await beat(session, worker_id)
    # Panne du fournisseur : nouvel essai prévu, puis échec terminal, puis échec traité.
    for status in (AgentStatus.WAITING, AgentStatus.ERROR, AgentStatus.IDLE):
        await move(session, agent_id, status)
        await silence(session, worker_id, 10)
        await beat(session, worker_id)
        assert (await repo.get(agent_id)).status is status

    assert "offline" not in [event.to_status for event in await events(session, agent_id)]


async def test_deleted_agent_is_not_taken_over(session: AsyncSession) -> None:
    agent_id = await new_agent(session)
    await AgentRepository(session).soft_delete(agent_id, **DELETION)

    await beat(session, uuid7())

    assert await written_status(session, agent_id) is AgentStatus.OFFLINE
    assert await events(session, agent_id) == []


async def test_two_returning_workers_record_the_outage_once(
    committing_engine: AsyncEngine,
) -> None:
    lost = uuid7()
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await new_agent(session)
        await beat(session, lost)
        await silence(session, lost, 60)

    async def come_back() -> None:
        async with AsyncSession(committing_engine) as session, session.begin():
            await beat(session, uuid7())

    await asyncio.gather(*(come_back() for _ in range(4)))

    async with AsyncSession(committing_engine) as session:
        assert [reason for *_, reason in steps(await events(session, agent_id))] == [
            "worker_available",
            "heartbeat_lost",
            "worker_available",
        ]


async def test_threshold_must_be_positive(session: AsyncSession) -> None:
    with pytest.raises(IntegrityError, match="offline_after_positive"):
        await session.execute(
            insert(WorkerProcess).values(
                id=uuid7(), last_heartbeat_at=func.now(), offline_after=timedelta(0)
            )
        )


# --- API (CA3)


async def test_api_shows_the_effective_status_and_never_sets_it(
    committing_engine: AsyncEngine, migrated_url: str
) -> None:
    worker_id = uuid7()
    async with running_api(migrated_url) as api:
        agent = await api.create()
        assert agent["status"] == "offline"
        async with AsyncSession(committing_engine) as session, session.begin():
            await beat(session, worker_id)
        assert (await api.client.get(f"/agents/{agent['id']}")).json()["status"] == "idle"

        refused = await api.patch(agent["id"], 1, status="working")
        assert refused.status_code == 422
        schema = (await api.client.get("/openapi.json")).json()
        assert "status" not in schema["components"]["schemas"]["AgentUpdate"]["properties"]
        assert "status" not in schema["components"]["schemas"]["AgentCreate"]["properties"]

        async with AsyncSession(committing_engine) as session, session.begin():
            await silence(session, worker_id, 31)
        page = (await api.client.get("/agents", params={"status": "offline"})).json()
        assert [item["status"] for item in page["items"]] == ["offline"]
