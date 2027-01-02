"""File des runs sur PostgreSQL (TS-023, TASK-024, ADR-0021 §3 et §4)."""

import asyncio
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.application.run_queue import claim_next_run
from aicos.db_role import APP_ROLE
from aicos.domain.agents import AgentDisabledError, AgentRepository
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.instructions import InstructionDraft, InstructionRepository
from aicos.domain.runs import (
    RunNotFinishedError,
    RunPriority,
    RunRecord,
    RunRefusedError,
    RunStatus,
    StopOutcome,
    TaskNotAssignedError,
    enqueue,
    has_active_run,
    request_stop,
)
from aicos.domain.tasks import TaskRecord, TaskRepository, TaskStatus
from aicos.logs import correlation_context
from tests.test_model_config import add_model, choose
from tests.test_tasks import events, make_agent, move, task_in

pytestmark = pytest.mark.anyio

CEO = "ceo-local"
LEASE = timedelta(minutes=1)
R = RunStatus


async def activate(session: AsyncSession, agent_id: UUID, content: str = "Coordonne.") -> UUID:
    instructions = InstructionRepository(session)
    version = await instructions.create(agent_id, InstructionDraft(content=content), author=CEO)
    await instructions.activate(agent_id, version.id)
    return version.id


async def ready_agent(session: AsyncSession, name: str = "Ada") -> UUID:
    """Agent ``idle``, avec des instructions actives et un modèle utilisable."""
    agent_id = await make_agent(session, name)
    await activate(session, agent_id)
    await choose(session, agent_id, await add_model(session, f"small-{name}"))
    await session.execute(
        text("UPDATE agents SET status = 'idle' WHERE id = :id"), {"id": agent_id}
    )
    return agent_id


async def queued(
    session: AsyncSession, agent_id: UUID, priority: RunPriority = RunPriority.NORMAL
) -> RunRecord:
    task = await task_in(TaskRepository(session), TaskStatus.ASSIGNED, agent_id)
    return await enqueue(session, task.id, agent_id, priority=priority)


async def make_worker(session: AsyncSession) -> UUID:
    worker_id = uuid7()
    await session.execute(
        text(
            "INSERT INTO workers (id, last_heartbeat_at, offline_after)"
            " VALUES (:id, now(), '1 hour')"
        ),
        {"id": worker_id},
    )
    return worker_id


async def runs(session: AsyncSession) -> list[dict[str, Any]]:
    rows = await session.execute(text("SELECT * FROM task_runs ORDER BY created_at, id"))
    return [dict(row) for row in rows.mappings()]


async def set_status(session: AsyncSession, run: RunRecord, status: RunStatus) -> None:
    """États que TS-024 et TS-040 écriront."""
    await session.execute(
        text(
            "UPDATE task_runs SET status = CAST(:status AS varchar), lease_until ="
            " CASE WHEN CAST(:status AS varchar) = 'running' THEN now() + interval '1 minute' END"
            " WHERE id = :id"
        ),
        {"status": status, "id": run.id},
    )


# --- Création et version épinglée (CA2, CA3)


async def test_run_pins_the_active_version_for_good(session: AsyncSession) -> None:
    agent_id = await ready_agent(session)
    pinned = await activate(session, agent_id, "Version épinglée.")
    correlation_id = uuid7()
    with correlation_context(correlation_id):
        run = await queued(session, agent_id)

    assert (run.status, run.attempt, run.worker_id) == (R.QUEUED, 0, None)
    assert (run.instruction_version_id, run.correlation_id) == (pinned, correlation_id)

    await activate(session, agent_id, "Version suivante.")
    claimed = await claim_next_run(session, await make_worker(session), LEASE)
    assert claimed is not None
    assert (claimed.id, claimed.instruction_version_id) == (run.id, pinned)


@pytest.mark.parametrize(
    ("prepare", "code"),
    [
        ("UPDATE agents SET active_instruction_version_id = NULL", "no_active_instructions"),
        ("UPDATE agents SET model_config_id = NULL", "model_not_configured"),
        ("UPDATE llm_models SET enabled = false", "model_model_disabled"),
        ("UPDATE llm_providers SET cost_class = 'paid'", "model_paid_refused"),
    ],
)
async def test_agent_that_cannot_work_gets_no_run(
    session: AsyncSession, prepare: str, code: str
) -> None:
    agent_id = await ready_agent(session)
    await session.execute(text(prepare))

    with pytest.raises(RunRefusedError) as refused:
        await queued(session, agent_id)

    assert refused.value.code == code
    assert await runs(session) == []


async def test_altered_instructions_are_refused(session: AsyncSession) -> None:
    agent_id = await make_agent(session)
    version_id = uuid7()
    await session.execute(
        text(
            "INSERT INTO agent_instruction_versions"
            " (id, agent_id, number, content, content_sha256, author)"
            " VALUES (:id, :agent, 1, 'Autre texte.', repeat('0', 64), 'x')"
        ),
        {"id": version_id, "agent": agent_id},
    )
    await session.execute(
        text("UPDATE agents SET active_instruction_version_id = :id"), {"id": version_id}
    )
    with pytest.raises(RunRefusedError, match="instructions_altered"):
        await queued(session, agent_id)


async def test_disabled_agent_gets_no_run(session: AsyncSession) -> None:
    agent_id = await ready_agent(session)
    task = await task_in(TaskRepository(session), TaskStatus.ASSIGNED, agent_id)
    await AgentRepository(session).disable(agent_id, actor=CEO, reason="Pause.")
    with pytest.raises(AgentDisabledError):
        await enqueue(session, task.id, agent_id)


# --- Idempotence (CA4)


async def test_enqueue_twice_creates_one_run(session: AsyncSession) -> None:
    ada, bob = await ready_agent(session), await ready_agent(session, "Bob")
    run = await queued(session, ada)

    assert await enqueue(session, run.task_id, ada) == run
    tasks = TaskRepository(session)
    task = await move(tasks, await tasks.get(run.task_id), TaskStatus.PENDING)
    await move(tasks, task, TaskStatus.ASSIGNED, agent_id=bob)
    with pytest.raises(RunNotFinishedError):
        await enqueue(session, run.task_id, bob)
    assert len(await runs(session)) == 1

    # Run clos : la tâche, réassignée, en obtient un nouveau.
    await request_stop(session, run.task_id, actor=CEO, reason="Réassignée.")
    again = await enqueue(session, run.task_id, bob)
    assert (again.agent_id, again.status) == (bob, R.QUEUED)


async def test_only_the_assigned_agent_gets_a_run(session: AsyncSession) -> None:
    ada, bob = await ready_agent(session), await ready_agent(session, "Bob")
    tasks = TaskRepository(session)
    assigned = await task_in(tasks, TaskStatus.ASSIGNED, ada)
    pending = await task_in(tasks, TaskStatus.PENDING, ada)

    for task_id, agent_id in ((assigned.id, bob), (pending.id, ada), (uuid7(), ada)):
        with pytest.raises(TaskNotAssignedError):
            await enqueue(session, task_id, agent_id)
    assert await runs(session) == []


# --- Prise (CA1)


async def test_priority_then_arrival_order(session: AsyncSession) -> None:
    worker_id = await make_worker(session)
    expected = {}
    for name, priority in (
        ("A", RunPriority.NORMAL),
        ("B", RunPriority.LOW),
        ("C", RunPriority.URGENT),
        ("D", RunPriority.NORMAL),
    ):
        expected[(await queued(session, await ready_agent(session, name), priority)).id] = name

    taken = [await claim_next_run(session, worker_id, LEASE) for _ in range(5)]

    assert [expected[run.id] if run else None for run in taken] == ["C", "A", "D", "B", None]


async def test_claim_moves_the_run_and_its_task_together(session: AsyncSession) -> None:
    agent_id, worker_id = await ready_agent(session), await make_worker(session)
    run = await queued(session, agent_id)

    claimed = await claim_next_run(session, worker_id, LEASE)

    assert claimed is not None
    assert (claimed.status, claimed.attempt, claimed.worker_id) == (R.RUNNING, 1, worker_id)
    assert claimed.started_at is not None
    task = await TaskRepository(session).get(run.task_id)
    assert (task.status, task.status_changed_by) == (TaskStatus.IN_PROGRESS, f"worker:{worker_id}")
    last = (await events(session))[-1]
    assert (last["run_id"], last["correlation_id"]) == (run.id, run.correlation_id)


async def test_busy_agent_keeps_its_other_runs_queued(session: AsyncSession) -> None:
    agent_id, worker_id = await ready_agent(session), await make_worker(session)
    first, second = await queued(session, agent_id), await queued(session, agent_id)

    claimed = await claim_next_run(session, worker_id, LEASE)
    assert claimed is not None
    assert claimed.id == first.id
    for status in (R.RUNNING, R.WAITING, R.BLOCKED):
        await set_status(session, first, status)
        assert await claim_next_run(session, worker_id, LEASE) is None
        # La base le refuserait aussi.
        savepoint = await session.begin_nested()
        with pytest.raises(IntegrityError, match="uq_task_runs_active_per_agent"):
            await session.execute(
                text(
                    "UPDATE task_runs SET status = 'running', attempt = 1, started_at = now(),"
                    " lease_until = now(),"
                    " worker_id = :worker WHERE id = :id"
                ),
                {"worker": worker_id, "id": second.id},
            )
        await savepoint.rollback()

    await session.execute(
        text(
            "UPDATE task_runs SET status = 'succeeded', lease_until = NULL,"
            " finished_at = now() WHERE id = :id"
        ),
        {"id": first.id},
    )
    claimed = await claim_next_run(session, worker_id, LEASE)
    assert claimed is not None
    assert claimed.id == second.id


@pytest.mark.parametrize(
    "change",
    [
        "agents SET status = 'error'",
        "agents SET status = 'offline'",
        "agents SET disabled_at = now(), disabled_by = 'x', disabled_reason = 'x'",
        "tasks SET status = 'blocked', status_reason = 'x'",
        "task_runs SET status = 'cancelled', finished_at = now(), stop_requested_at = now(),"
        " stop_requested_by = 'x', stop_reason = 'x'",
    ],
)
async def test_unavailable_run_is_left_alone(session: AsyncSession, change: str) -> None:
    worker_id = await make_worker(session)
    await queued(session, await ready_agent(session))
    await session.execute(text(f"UPDATE {change}"))
    before = await runs(session)

    assert await claim_next_run(session, worker_id, LEASE) is None
    assert await runs(session) == before


async def test_application_role_is_enough_and_cannot_repin(session: AsyncSession) -> None:
    agent_id, worker_id = await ready_agent(session), await make_worker(session)
    await session.execute(text(f"SET LOCAL ROLE {APP_ROLE}"))
    run = await queued(session, agent_id)
    assert await claim_next_run(session, worker_id, LEASE) is not None
    outcome = await request_stop(session, run.task_id, actor=CEO, reason="Stop.")
    assert outcome is StopOutcome.REQUESTED

    for column in ("instruction_version_id", "task_id", "agent_id", "priority"):
        savepoint = await session.begin_nested()
        with pytest.raises(DBAPIError, match="permission denied"):
            await session.execute(text(f"UPDATE task_runs SET {column} = {column}"))  # noqa: S608
        await savepoint.rollback()


# --- Arrêt (ADR-0021 §3 et §4)


async def test_queued_run_is_cancelled_at_once(session: AsyncSession) -> None:
    agent_id = await ready_agent(session)
    run = await queued(session, agent_id)
    assert await has_active_run(session, run.task_id)

    outcome = await request_stop(
        session, run.task_id, actor=CEO, reason="Clé sk-abcdefghijklmnopqrstuvwxyz0123456789."
    )

    assert outcome is StopOutcome.CANCELLED
    (stored,) = await runs(session)
    assert (stored["status"], stored["stop_requested_by"]) == (R.CANCELLED, CEO)
    assert stored["finished_at"] is not None
    assert "sk-abc" not in stored["stop_reason"]
    assert not await has_active_run(session, run.task_id)
    again = await request_stop(session, run.task_id, actor=CEO, reason="Encore.")
    assert again is StopOutcome.NO_RUN


async def test_stop_needs_a_reason(session: AsyncSession) -> None:
    run = await queued(session, await ready_agent(session))
    with pytest.raises(ValueError, match="motif"):
        await request_stop(session, run.task_id, actor=CEO, reason="  ")
    assert await has_active_run(session, run.task_id)


async def test_running_run_keeps_the_first_stop_request(session: AsyncSession) -> None:
    run = await queued(session, await ready_agent(session))
    await claim_next_run(session, await make_worker(session), LEASE)

    for reason in ("Premier motif.", "Second motif."):
        outcome = await request_stop(session, run.task_id, actor=CEO, reason=reason)
        assert outcome is StopOutcome.REQUESTED

    (stored,) = await runs(session)
    assert (stored["status"], stored["stop_reason"]) == (R.RUNNING, "Premier motif.")
    assert await has_active_run(session, run.task_id)
    # En cours d'arrêt : ni nouveau run, ni résultat.
    tasks = TaskRepository(session)
    task = await tasks.get(run.task_id)
    await move(tasks, task, TaskStatus.BLOCKED, TaskStatus.ASSIGNED)
    with pytest.raises(RunNotFinishedError):
        await enqueue(session, run.task_id, run.agent_id)
    with pytest.raises(IntegrityError, match="stop_matches_status"):
        await session.execute(
            text(
                "UPDATE task_runs SET status = 'succeeded', lease_until = NULL, finished_at = now()"
            )
        )


@pytest.mark.parametrize("status", [R.WAITING, R.BLOCKED])
@pytest.mark.parametrize("deleted", [False, True])
async def test_suspended_run_is_cancelled_and_frees_its_agent(
    session: AsyncSession, status: RunStatus, deleted: bool
) -> None:
    run = await queued(session, await ready_agent(session))
    await claim_next_run(session, await make_worker(session), LEASE)
    await set_status(session, run, status)
    await session.execute(text("UPDATE agents SET status = :status"), {"status": status})
    if deleted:
        await AgentRepository(session).soft_delete(run.agent_id, actor=CEO, reason="Fin.")

    outcome = await request_stop(session, run.task_id, actor=CEO, reason="Stop.")

    assert outcome is StopOutcome.CANCELLED
    agent_status = await session.scalar(text("SELECT status FROM agents"))
    assert agent_status == (status if deleted else "idle")


# --- Concurrence (TASK-024)


async def test_workers_never_take_the_same_run(committing_engine: AsyncEngine) -> None:
    """Douze prises simultanées, neuf runs, trois agents : un run par agent, jamais deux fois."""
    async with AsyncSession(committing_engine) as session, session.begin():
        agents = [await ready_agent(session, name) for name in ("A", "B", "C")]
        for _ in range(3):
            for agent_id in agents:
                await queued(session, agent_id)
        workers = [await make_worker(session) for _ in range(12)]

    async def claim(worker_id: UUID) -> RunRecord | None:
        async with AsyncSession(committing_engine) as session, session.begin():
            return await claim_next_run(session, worker_id, LEASE)

    taken = []
    # Une prise peut sauter ce qu'une autre tient : le tour suivant le reprend.
    for _ in range(5):
        taken += [run for run in await asyncio.gather(*map(claim, workers)) if run]

    assert sorted(run.agent_id for run in taken) == sorted(agents)
    async with AsyncSession(committing_engine) as session:
        stored = await runs(session)
        history = await events(session)
    assert sorted(run["id"] for run in stored if run["status"] == R.RUNNING) == sorted(
        run.id for run in taken
    )
    assert {run["attempt"] for run in stored} == {0, 1}
    started = [event for event in history if event["to_status"] == TaskStatus.IN_PROGRESS]
    assert sorted(event["run_id"] for event in started) == sorted(run.id for run in taken)


async def test_held_run_is_skipped_without_waiting(committing_engine: AsyncEngine) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        first = await queued(session, await ready_agent(session, "A"))
        second = await queued(session, await ready_agent(session, "B"))
        workers = [await make_worker(session) for _ in range(2)]

    async with AsyncSession(committing_engine) as one, AsyncSession(committing_engine) as two:
        held = await claim_next_run(one, workers[0], LEASE)
        other = await asyncio.wait_for(claim_next_run(two, workers[1], LEASE), timeout=5)
        assert held is not None
        assert other is not None
        assert (held.id, other.id) == (first.id, second.id)
        # Prise annulée : le run et sa tâche reviennent ensemble en file.
        await one.rollback()
        await two.commit()

    async with AsyncSession(committing_engine) as session:
        assert [run["status"] for run in await runs(session)] == [R.QUEUED, R.RUNNING]
        task: TaskRecord = await TaskRepository(session).get(first.task_id)
        assert task.status is TaskStatus.ASSIGNED


async def test_two_claims_for_the_same_agent_never_collide(committing_engine: AsyncEngine) -> None:
    """Le second worker saute l'agent tenu : ni attente, ni violation de l'index unique."""
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await ready_agent(session)
        for _ in range(2):
            await queued(session, agent_id)
        workers = [await make_worker(session) for _ in range(2)]

    async with AsyncSession(committing_engine) as one, AsyncSession(committing_engine) as two:
        assert await claim_next_run(one, workers[0], LEASE) is not None
        assert await asyncio.wait_for(claim_next_run(two, workers[1], LEASE), timeout=5) is None


@pytest.mark.parametrize("operation", ["disable", "unassign"])
async def test_claim_never_waits_for_a_command(
    committing_engine: AsyncEngine, operation: str
) -> None:
    """Commande du CEO en cours : le run est sauté, puis n'est plus disponible."""
    async with AsyncSession(committing_engine) as session, session.begin():
        run = await queued(session, await ready_agent(session))
        worker_id = await make_worker(session)

    async def claim() -> RunRecord | None:
        async with AsyncSession(committing_engine) as session, session.begin():
            return await asyncio.wait_for(claim_next_run(session, worker_id, LEASE), timeout=5)

    async with AsyncSession(committing_engine) as session, session.begin():
        if operation == "disable":
            await AgentRepository(session).disable(run.agent_id, actor=CEO, reason="Pause.")
        else:
            tasks = TaskRepository(session)
            await move(tasks, await tasks.get(run.task_id), TaskStatus.PENDING)
        assert await claim() is None
    assert await claim() is None
