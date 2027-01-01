"""Machine à états des tâches (TS-021, ADR-0021 §2)."""

import asyncio
import itertools
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.db_role import APP_ROLE
from aicos.domain.agents import AgentDisabledError, AgentNotFoundError, AgentRepository
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.permission_admin import grant_permission, revoke_permission
from aicos.domain.tasks import (
    AgentNotAuthorizedError,
    BusinessUnitNotFoundError,
    DeliverableKind,
    DeliverablePendingError,
    InvalidTaskTransitionError,
    NewDeliverable,
    NewTask,
    Requirement,
    TaskNotFoundError,
    TaskRecord,
    TaskRepository,
    TaskRequirementError,
    TaskStatus,
    TaskVersionConflictError,
    TransitionSource,
)
from aicos.domain.tasks.transitions import TRANSITIONS, is_allowed
from aicos.governance.capabilities import Capability
from tests.api_client import payload
from tests.postgres import LIVE_WORKER

S = TaskStatus
CEO, AGENT, RULE, RUNTIME = TransitionSource
ADR = Path(__file__).resolve().parents[2] / "docs/adr/0021-task-run-llm-audit-contracts.md"
RESULT = NewDeliverable(kind=DeliverableKind.RESULT, summary="Trois prospects qualifiés.")


@pytest.fixture
async def session(session: AsyncSession) -> AsyncSession:
    """Mêmes droits que l'API et le worker : aucune route n'écrit encore les tâches (TASK-141)."""
    await session.execute(text(f"SET LOCAL ROLE {APP_ROLE}"))
    return session


@pytest.fixture
def tasks(session: AsyncSession) -> TaskRepository:
    return TaskRepository(session)


async def make_agent(session: AsyncSession, name: str = "Ada", unit: str | None = "hq") -> UUID:
    agent_id = (await AgentRepository(session).create(payload(name=name))).id
    if unit is not None:
        await grant_permission(
            session, agent_id, Capability.TASKS_READ, unit, actor="ceo-local", reason="Besoin."
        )
    return agent_id


async def move(
    tasks: TaskRepository,
    task: TaskRecord,
    *steps: TaskStatus,
    source: TransitionSource | None = None,
    **options: Any,
) -> TaskRecord:
    """Enchaîne des transitions, au nom du premier demandeur permis par la matrice."""
    for to in steps:
        allowed = TRANSITIONS.get((task.status, to), frozenset())
        who = source or next((s for s in TransitionSource if s in allowed), CEO)
        task = await tasks.change_status(
            task.id,
            to,
            **{
                "source": who,
                "actor": "ceo-local",
                "expected_version": task.version,
                "reason": "Motif.",
                **options,
            },
        )
    return task


async def task_in(tasks: TaskRepository, status: TaskStatus, agent_id: UUID) -> TaskRecord:
    """Mène une nouvelle tâche à ``status`` par le chemin réel."""
    task = await tasks.create(NewTask(title="Prospecter"), actor="ceo-local")
    if status is S.BACKLOG:
        return task
    if status is S.CANCELLED:
        return await move(tasks, task, S.CANCELLED)
    task = await move(tasks, task, S.PENDING)
    if status is S.PENDING:
        return task
    task = await move(tasks, task, S.ASSIGNED, agent_id=agent_id)
    if status is S.ASSIGNED:
        return task
    task = await move(tasks, task, S.IN_PROGRESS)
    if status in {S.IN_PROGRESS, S.BLOCKED, S.FAILED}:
        return task if status is S.IN_PROGRESS else await move(tasks, task, status)
    await tasks.add_deliverable(task.id, RESULT)
    task = await move(tasks, task, S.WAITING_APPROVAL)
    return task if status is S.WAITING_APPROVAL else await move(tasks, task, S.COMPLETED)


async def reviews(session: AsyncSession) -> list[tuple[Any, ...]]:
    rows = await session.execute(
        text("SELECT number, review_status, review_comment FROM deliverables ORDER BY number")
    )
    return [tuple(row) for row in rows]


# --- Matrice


def test_matrix_is_the_one_of_the_adr() -> None:
    names = {"CEO": CEO, "E3": RULE, "E4": RUNTIME}
    lines = ADR.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("| De \\ vers |"))
    targets = [TaskStatus(cell.strip()) for cell in lines[start].split("|")[2:-1]]
    documented = {}
    for line in itertools.takewhile(lambda row: row.startswith("|"), lines[start + 2 :]):
        current, *cells = (cell.strip().strip("*") for cell in line.split("|")[1:-1])
        for to, cell in zip(targets, cells, strict=True):
            if cell not in {"—", "✘"}:
                documented[TaskStatus(current), to] = frozenset(
                    names[name] for name in cell.split(", ")
                )

    # Seul ajout de l'ADR-0023 §1 : la relance par un agent.
    documented[S.FAILED, S.PENDING] |= {AGENT}

    assert set(targets) == set(TaskStatus)
    assert documented == TRANSITIONS


@pytest.mark.anyio
@pytest.mark.parametrize("current", list(TaskStatus))
async def test_every_pair_and_every_source(
    tasks: TaskRepository, session: AsyncSession, current: TaskStatus
) -> None:
    agent_id = await make_agent(session)
    task = await task_in(tasks, current, agent_id)
    if current is S.IN_PROGRESS:
        await tasks.add_deliverable(task.id, RESULT)
    before = await reviews(session)

    # La source ``agent`` a sa propre méthode, testée plus bas.
    for to, source in itertools.product(TaskStatus, (CEO, RULE, RUNTIME)):
        agent = agent_id if to is S.ASSIGNED else None
        savepoint = await session.begin_nested()
        if is_allowed(current, to, source):
            moved = await move(tasks, task, to, source=source, agent_id=agent)
            assert (moved.status, moved.status_source) == (to, source)
            assert moved.version == task.version + 1
        else:
            with pytest.raises(InvalidTaskTransitionError):
                await move(tasks, task, to, source=source, agent_id=agent)
            assert await tasks.get(task.id) == task
            assert await reviews(session) == before
        await savepoint.rollback()


# --- Version, motif, agent


@pytest.mark.anyio
async def test_creation_and_unknown_targets(tasks: TaskRepository) -> None:
    task = await tasks.create(NewTask(title="  Prospecter ", description="Dix."), actor="ceo-local")
    assert (task.title, task.status, task.version) == ("Prospecter", S.BACKLOG, 1)
    assert (task.assignee_id, task.relaunch_count) == (None, 0)

    with pytest.raises(BusinessUnitNotFoundError):
        await tasks.create(NewTask(title="T", business_unit="inconnue"), actor="ceo-local")
    with pytest.raises(TaskNotFoundError):
        await tasks.change_status(uuid7(), S.PENDING, source=CEO, actor="x", expected_version=1)


@pytest.mark.anyio
@pytest.mark.parametrize("version", [None, 0, 2])
async def test_ceo_must_give_the_current_version(
    tasks: TaskRepository, version: int | None
) -> None:
    task = await tasks.create(NewTask(title="T"), actor="ceo-local")
    with pytest.raises(TaskVersionConflictError):
        await move(tasks, task, S.PENDING, expected_version=version)
    assert await tasks.get(task.id) == task


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("current", "to"),
    [
        (S.BACKLOG, S.CANCELLED),
        (S.IN_PROGRESS, S.BLOCKED),
        (S.IN_PROGRESS, S.FAILED),
        (S.WAITING_APPROVAL, S.ASSIGNED),
        (S.FAILED, S.PENDING),
    ],
)
async def test_reason_is_required(
    tasks: TaskRepository, session: AsyncSession, current: TaskStatus, to: TaskStatus
) -> None:
    task = await task_in(tasks, current, await make_agent(session))
    for reason in (None, "  "):
        with pytest.raises(TaskRequirementError) as error:
            await move(tasks, task, to, reason=reason)
        assert error.value.requirement is Requirement.REASON
    assert await tasks.get(task.id) == task


@pytest.mark.anyio
async def test_only_an_active_agent_with_access_is_assigned(
    tasks: TaskRepository, session: AsyncSession
) -> None:
    task = await move(tasks, await tasks.create(NewTask(title="T"), actor="ceo-local"), S.PENDING)
    disabled = await make_agent(session, "Bob")
    await AgentRepository(session).disable(disabled, actor="ceo-local", reason="Pause.")

    with pytest.raises(TaskRequirementError) as error:
        await move(tasks, task, S.ASSIGNED)
    assert error.value.requirement is Requirement.AGENT
    for agent_id, expected in (
        (uuid7(), AgentNotFoundError),
        (disabled, AgentDisabledError),
        (await make_agent(session, "Cleo", unit=None), AgentNotAuthorizedError),
        (await make_agent(session, "Dan", unit="sales"), AgentNotAuthorizedError),
    ):
        with pytest.raises(expected):
            await move(tasks, task, S.ASSIGNED, agent_id=agent_id)
    assert await tasks.get(task.id) == task


@pytest.mark.anyio
async def test_blocked_task_returns_to_its_agent(
    tasks: TaskRepository, session: AsyncSession
) -> None:
    agent_id = await make_agent(session)
    task = await task_in(tasks, S.BLOCKED, agent_id)
    assert (await move(tasks, task, S.ASSIGNED)).assignee_id == agent_id


# --- Livrable, rejet, relance


@pytest.mark.anyio
async def test_completion_requires_an_approved_deliverable(
    tasks: TaskRepository, session: AsyncSession
) -> None:
    agent_id = await make_agent(session)
    task = await task_in(tasks, S.IN_PROGRESS, agent_id)
    with pytest.raises(TaskRequirementError) as error:
        await move(tasks, task, S.WAITING_APPROVAL)
    assert error.value.requirement is Requirement.DELIVERABLE

    first = await tasks.add_deliverable(task.id, RESULT)
    assert (first.number, first.produced_by) == (1, agent_id)
    with pytest.raises(DeliverablePendingError):
        await tasks.add_deliverable(task.id, RESULT)

    task = await move(tasks, task, S.WAITING_APPROVAL)
    with pytest.raises(InvalidTaskTransitionError):
        await tasks.add_deliverable(task.id, RESULT)
    task = await move(tasks, task, S.ASSIGNED, S.IN_PROGRESS, reason="Trop court.")
    with pytest.raises(TaskRequirementError):  # le livrable rejeté ne compte plus
        await move(tasks, task, S.WAITING_APPROVAL)

    await tasks.add_deliverable(task.id, RESULT)
    await move(tasks, task, S.WAITING_APPROVAL, S.COMPLETED, reason=None)
    assert await reviews(session) == [(1, "rejected", "Trop court."), (2, "approved", None)]


@pytest.mark.anyio
async def test_relaunch_is_traced_and_forgets_the_failed_execution(
    tasks: TaskRepository, session: AsyncSession
) -> None:
    agent_id = await make_agent(session)
    task = await task_in(tasks, S.IN_PROGRESS, agent_id)
    await tasks.add_deliverable(task.id, RESULT)
    failed = await move(tasks, task, S.FAILED)

    task = await move(tasks, failed, S.PENDING, reason="Nouvel essai.", actor="ceo-local")
    assert (task.relaunch_count, task.assignee_id) == (1, None)
    assert (task.status_changed_by, task.status_reason) == ("ceo-local", "Nouvel essai.")
    assert task.status_changed_at > failed.status_changed_at

    task = await move(tasks, task, S.ASSIGNED, agent_id=agent_id, reason=None)
    task = await move(tasks, task, S.IN_PROGRESS)
    with pytest.raises(TaskRequirementError):
        await move(tasks, task, S.WAITING_APPROVAL)
    assert await reviews(session) == [(1, "rejected", "Exécution précédente abandonnée.")]


async def make_retrier(session: AsyncSession, unit: str | None = "hq") -> UUID:
    """Agent en train d'agir, avec ``tasks.retry`` dans ``unit``."""
    agent_id = await make_agent(session, "Rita")
    if unit is not None:
        await grant_permission(
            session, agent_id, Capability.TASKS_RETRY, unit, actor="ceo-local", reason="Besoin."
        )
    await session.execute(LIVE_WORKER)
    await session.execute(
        text("UPDATE agents SET status = 'working' WHERE id = :id"), {"id": agent_id}
    )
    return agent_id


async def retry(tasks: TaskRepository, task: TaskRecord, requester: UUID) -> TaskRecord:
    return await tasks.retry_as_agent(
        task.id, requester, expected_version=task.version, reason="Panne passée."
    )


@pytest.mark.anyio
async def test_authorized_agent_relaunches_the_same_task(
    tasks: TaskRepository, session: AsyncSession
) -> None:
    failed = await task_in(tasks, S.FAILED, await make_agent(session))
    requester = await make_retrier(session)

    task = await retry(tasks, failed, requester)

    assert (task.id, task.status, task.assignee_id) == (failed.id, S.PENDING, None)
    assert (task.relaunch_count, task.version) == (1, failed.version + 1)
    assert (task.status_source, task.status_changed_by) == (AGENT, f"agent:{requester}")
    assert task.status_reason == "Panne passée."
    assert task.status_changed_at > failed.status_changed_at


@pytest.mark.anyio
@pytest.mark.parametrize("case", ["none", "other_unit", "revoked", "idle", "disabled", "unknown"])
async def test_agent_without_the_right_cannot_relaunch(
    tasks: TaskRepository, session: AsyncSession, case: str
) -> None:
    failed = await task_in(tasks, S.FAILED, await make_agent(session))
    unit = {"none": None, "other_unit": "sales"}.get(case, "hq")
    requester = await make_retrier(session, unit)
    expected: type[Exception] = AgentNotAuthorizedError
    if case == "revoked":
        permission_id = await session.scalar(
            text("SELECT id FROM agent_permissions WHERE capability = 'tasks.retry'")
        )
        assert permission_id is not None
        await revoke_permission(session, requester, permission_id, actor="x", reason="Fin.")
    elif case == "idle":
        await session.execute(text("UPDATE agents SET status = 'idle'"))
    elif case == "disabled":
        await AgentRepository(session).disable(requester, actor="x", reason="Pause.")
        expected = AgentDisabledError
    elif case == "unknown":
        requester, expected = uuid7(), AgentNotFoundError

    with pytest.raises(expected):
        await retry(tasks, failed, requester)
    assert await tasks.get(failed.id) == failed


@pytest.mark.anyio
@pytest.mark.parametrize("current", [s for s in TaskStatus if s is not S.FAILED])
async def test_agent_relaunches_only_a_failed_task(
    tasks: TaskRepository, session: AsyncSession, current: TaskStatus
) -> None:
    task = await task_in(tasks, current, await make_agent(session))
    requester = await make_retrier(session)
    with pytest.raises(InvalidTaskTransitionError):
        await retry(tasks, task, requester)
    assert await tasks.get(task.id) == task


@pytest.mark.anyio
async def test_agent_relaunch_needs_version_reason_and_its_own_method(
    tasks: TaskRepository, session: AsyncSession
) -> None:
    failed = await task_in(tasks, S.FAILED, await make_agent(session))
    requester = await make_retrier(session)
    with pytest.raises(TaskVersionConflictError):
        await tasks.retry_as_agent(
            failed.id, requester, expected_version=failed.version - 1, reason="Motif."
        )
    with pytest.raises(TaskRequirementError):
        await tasks.retry_as_agent(
            failed.id, requester, expected_version=failed.version, reason=" "
        )
    with pytest.raises(ValueError, match="retry_as_agent"):
        await move(tasks, failed, S.PENDING, source=AGENT)
    assert await tasks.get(failed.id) == failed


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "result", "summary": " "},
        {"kind": "result", "summary": "S", "reference": "a.md"},
        {"kind": "document", "summary": "S"},
        {"kind": "document", "summary": "S", "metadata": {}},
        *(
            {"kind": "document", "summary": "S", "reference": reference}
            for reference in (
                "javascript:alert(1)",
                "http://exemple.fr",
                "https://moi:secret@exemple.fr/a",
                "/etc/passwd",
                "../a.md",
                "a/../b",
            )
        ),
    ],
)
def test_invalid_deliverable_is_refused(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError) as error:
        NewDeliverable.model_validate(fields)
    assert "secret" not in str(error.value)


@pytest.mark.anyio
@pytest.mark.parametrize("reference", ["rapports/2026-12.md", "https://exemple.fr/a?b=c"])
async def test_document_reference_is_stored(
    tasks: TaskRepository, session: AsyncSession, reference: str
) -> None:
    task = await task_in(tasks, S.IN_PROGRESS, await make_agent(session))
    document = NewDeliverable(kind=DeliverableKind.DOCUMENT, summary="S", reference=reference)
    assert (await tasks.add_deliverable(task.id, document)).reference == reference


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("change", "constraint"),
    [
        ("tasks SET status = 'assigned'", "assignee_matches_status"),
        ("tasks SET status = 'cancelled'", "stop_has_reason"),
        ("tasks SET business_unit_id = NULL", "business_unit_id"),
        ("tasks SET title = ' '", "title_not_blank"),
    ],
)
async def test_database_refuses_incoherent_tasks(
    tasks: TaskRepository, session: AsyncSession, change: str, constraint: str
) -> None:
    await tasks.create(NewTask(title="T"), actor="ceo-local")
    with pytest.raises(IntegrityError, match=constraint):
        await session.execute(text(f"UPDATE {change}"))


# --- Concurrence


@pytest.mark.anyio
async def test_two_commands_on_the_same_version(committing_engine: AsyncEngine) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        task = await TaskRepository(session).create(NewTask(title="T"), actor="ceo-local")

    async def command(to: TaskStatus) -> TaskStatus | None:
        async with AsyncSession(committing_engine) as session, session.begin():
            try:
                return (await move(TaskRepository(session), task, to)).status
            except TaskVersionConflictError:
                return None

    results = await asyncio.gather(command(S.PENDING), command(S.CANCELLED))

    assert results.count(None) == 1
    async with AsyncSession(committing_engine) as session:
        final = await TaskRepository(session).get(task.id)
    assert (final.version, final.status in results) == (2, True)


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["disable", "revoke"])
async def test_agent_cannot_lose_its_access_during_an_assignment(
    committing_engine: AsyncEngine, operation: str
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        agent_id = await make_agent(session)
        permission_id = await session.scalar(text("SELECT id FROM agent_permissions"))
        tasks = TaskRepository(session)
        task = await move(tasks, await tasks.create(NewTask(title="T"), actor="x"), S.PENDING)

    async def withdraw() -> None:
        async with AsyncSession(committing_engine) as session, session.begin():
            if operation == "disable":
                await AgentRepository(session).disable(agent_id, actor="x", reason="Pause.")
            else:
                assert permission_id is not None
                await revoke_permission(
                    session, agent_id, permission_id, actor="ceo-local", reason="Fin."
                )

    async with AsyncSession(committing_engine) as session, session.begin():
        await move(TaskRepository(session), task, S.ASSIGNED, agent_id=agent_id)
        waiting = asyncio.create_task(withdraw())
        done, _ = await asyncio.wait({waiting}, timeout=0.3)
        assert not done
    await asyncio.wait_for(waiting, timeout=5)

    # Une fois l'accès retiré, la même tâche ne peut plus être confiée à cet agent.
    async with AsyncSession(committing_engine) as session, session.begin():
        tasks = TaskRepository(session)
        task = await move(tasks, await tasks.get(task.id), S.PENDING)
        with pytest.raises((AgentDisabledError, AgentNotAuthorizedError)):
            await move(tasks, task, S.ASSIGNED, agent_id=agent_id)


@pytest.mark.anyio
async def test_right_cannot_be_revoked_during_an_agent_relaunch(
    committing_engine: AsyncEngine,
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        failed = await task_in(TaskRepository(session), S.FAILED, await make_agent(session))
        requester = await make_retrier(session)
        permission_id = await session.scalar(
            text("SELECT id FROM agent_permissions WHERE capability = 'tasks.retry'")
        )
        assert permission_id is not None

    async def revoke() -> None:
        async with AsyncSession(committing_engine) as session, session.begin():
            await revoke_permission(session, requester, permission_id, actor="x", reason="Fin.")

    async with AsyncSession(committing_engine) as session, session.begin():
        assert (await retry(TaskRepository(session), failed, requester)).status is S.PENDING
        waiting = asyncio.create_task(revoke())
        done, _ = await asyncio.wait({waiting}, timeout=0.3)
        assert not done
    await asyncio.wait_for(waiting, timeout=5)
