"""File des runs (TS-023, ADR-0021 §3). E4 seul écrit ``task_runs``.

Toutes les fonctions travaillent dans la transaction de l'appelant. Ordre des verrous : agent,
tâche, run (ADR-0021 §9).
"""

from contextlib import suppress
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement, Table, and_, exists, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents import (
    AgentNotFoundError,
    AgentRepository,
    AgentStatus,
    InstructionIntegrityError,
    ModelRefusedError,
    StatusSource,
    change_status,
)
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.instructions import InstructionRepository
from aicos.domain.agents.model import MAX_REASON_LENGTH, Agent
from aicos.domain.agents.model_config import usable_model
from aicos.domain.runs.enums import RunPriority, RunStatus, StopOutcome
from aicos.domain.runs.errors import RunNotFinishedError, RunRefusedError, TaskNotAssignedError
from aicos.domain.runs.model import ACTIVE, OPEN, TaskRun
from aicos.domain.tasks.enums import TaskStatus
from aicos.domain.tasks.model import Task
from aicos.logs import current_correlation_id, mask_secrets

# Candidats examinés par prise. Un candidat n'est écarté que si une autre transaction le tient :
# il sera revu au tour suivant.
_CANDIDATES = 20

_runs = cast(Table, TaskRun.__table__)
_agents = cast(Table, Agent.__table__)
# Lecture seule : ``tasks`` appartient à E3.
_tasks = cast(Table, Task.__table__)


class RunRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: UUID
    task_id: UUID
    agent_id: UUID
    instruction_version_id: UUID
    priority: RunPriority
    status: RunStatus
    attempt: int
    worker_id: UUID | None
    correlation_id: UUID
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    stop_requested_at: datetime | None
    stop_requested_by: str | None
    stop_reason: str | None


_columns = [_runs.c[name] for name in RunRecord.model_fields]


async def enqueue(
    session: AsyncSession,
    task_id: UUID,
    agent_id: UUID,
    *,
    priority: RunPriority = RunPriority.NORMAL,
) -> RunRecord:
    """Crée le run d'une tâche qui vient d'être assignée, et épingle la version d'instructions.

    ``TaskNotAssignedError`` si la tâche n'est pas ``assigned`` à cet agent : l'assignation, qui
    contrôle les droits, précède toujours le run.
    ``RunRefusedError`` si l'agent ne peut pas travailler : aucun run n'est créé.
    Répété pour le même agent, l'appel rend le run existant. Un run achevé ne compte pas : une tâche
    réassignée en obtient un nouveau.
    """
    # Le verrou retient aussi un changement de version active ou de modèle.
    await AgentRepository(session).lock_assignable(agent_id)

    # Sérialise aussi deux créations pour la même tâche.
    assigned = await session.scalar(
        select(_tasks.c.id)
        .where(_tasks.c.id == task_id, _assigned_to(agent_id))
        .with_for_update(key_share=True)
    )
    if assigned is None:
        raise TaskNotAssignedError(task_id, agent_id)

    current = await _open_run(session, task_id)
    if current is not None:
        if current.agent_id != agent_id or current.stop_requested_at is not None:
            raise RunNotFinishedError(task_id)
        return current

    try:
        version = await InstructionRepository(session).get_active(agent_id)
    except InstructionIntegrityError as exc:
        raise RunRefusedError(agent_id, "instructions_altered") from exc
    if version is None:
        raise RunRefusedError(agent_id, "no_active_instructions")
    try:
        await usable_model(session, agent_id)
    except ModelRefusedError as exc:
        raise RunRefusedError(agent_id, f"model_{exc.state.value}") from exc

    row = await session.execute(
        insert(_runs)
        .values(
            task_id=task_id,
            agent_id=agent_id,
            instruction_version_id=version.id,
            priority=priority,
            correlation_id=current_correlation_id() or uuid7(),
        )
        .returning(*_columns)
    )
    return _record(row.mappings().one())


async def claim_next(session: AsyncSession, worker_id: UUID) -> RunRecord | None:
    """Passe le premier run disponible à ``running``, au nom de ce worker.

    Réservée à ``aicos.application.run_queue``, qui fait avancer la tâche dans la même transaction.
    Jamais d'attente : ce qu'une autre transaction tient est sauté. Le statut de l'agent ne change
    pas ici : la boucle d'exécution écrit ``thinking`` au premier appel (TS-040).
    """
    busy = _runs.alias("busy")
    agent_ready = and_(
        _agents.c.status == AgentStatus.IDLE,
        _agents.c.disabled_at.is_(None),
        _agents.c.deleted_at.is_(None),
    )
    agent_free = ~exists().where(busy.c.agent_id == _agents.c.id, busy.c.status.in_(ACTIVE))
    candidates = (
        await session.execute(
            select(_runs.c.id, _runs.c.task_id, _runs.c.agent_id)
            .join(_agents, _agents.c.id == _runs.c.agent_id)
            .join(_tasks, _tasks.c.id == _runs.c.task_id)
            .where(
                _runs.c.status == RunStatus.QUEUED,
                agent_ready,
                agent_free,
                _assigned_to(_runs.c.agent_id),
            )
            .order_by(_runs.c.priority.desc(), _runs.c.created_at, _runs.c.id)
            .limit(_CANDIDATES)
        )
    ).all()

    for run_id, task_id, agent_id in candidates:
        # Chaque verrou relit la ligne : les conditions valent donc pour son état actuel.
        if not await _lock(session, _agents, _agents.c.id == agent_id, agent_ready):
            continue
        # Un run ne devient actif que sous le verrou de l'agent : cette lecture est sûre.
        if not await session.scalar(select(agent_free).where(_agents.c.id == agent_id)):
            continue
        if not await _lock(session, _tasks, _tasks.c.id == task_id, _assigned_to(agent_id)):
            continue
        if not await _lock(
            session, _runs, _runs.c.id == run_id, _runs.c.status == RunStatus.QUEUED
        ):
            continue
        row = await session.execute(
            update(_runs)
            .where(_runs.c.id == run_id)
            .values(
                status=RunStatus.RUNNING,
                attempt=_runs.c.attempt + 1,
                worker_id=worker_id,
                started_at=func.coalesce(_runs.c.started_at, func.clock_timestamp()),
            )
            .returning(*_columns)
        )
        return _record(row.mappings().one())
    return None


async def request_stop(
    session: AsyncSession, task_id: UUID, *, actor: str, reason: str
) -> StopOutcome:
    """Arrête le run non terminé de la tâche, ou demande au worker de le faire s'il tourne.

    L'appelant a déjà verrouillé l'agent, puis la tâche. Répété, l'appel garde la première demande.
    Un motif vide lève ``ValueError``.
    """
    if not reason.strip():
        raise ValueError("motif d'arrêt obligatoire")
    run = await _open_run(session, task_id, lock=True)
    if run is None:
        return StopOutcome.NO_RUN
    if run.stop_requested_at is not None:
        return StopOutcome.REQUESTED

    running = run.status is RunStatus.RUNNING
    values: dict[str, Any] = {
        "stop_requested_at": func.clock_timestamp(),
        "stop_requested_by": actor,
        "stop_reason": mask_secrets(reason)[:MAX_REASON_LENGTH],
    }
    if not running:
        values |= {"status": RunStatus.CANCELLED, "finished_at": func.clock_timestamp()}
    await session.execute(update(_runs).where(_runs.c.id == run.id).values(**values))
    if running:
        return StopOutcome.REQUESTED

    if run.status in ACTIVE:
        # Agent supprimé : son run se clôt, son statut ne change plus (ADR-0021 §5).
        with suppress(AgentNotFoundError):
            await change_status(
                session,
                run.agent_id,
                AgentStatus.IDLE,
                source=StatusSource.RUN,
                reason="run_cancelled",
                correlation_id=run.correlation_id,
            )
    return StopOutcome.CANCELLED


async def has_active_run(session: AsyncSession, task_id: UUID) -> bool:
    """Vrai tant que la tâche a un run non terminé, en file compris."""
    return await _open_run(session, task_id) is not None


async def _open_run(
    session: AsyncSession, task_id: UUID, *, lock: bool = False
) -> RunRecord | None:
    statement = select(*_columns).where(_runs.c.task_id == task_id, _runs.c.status.in_(OPEN))
    if lock:
        statement = statement.with_for_update()
    row = (await session.execute(statement)).mappings().one_or_none()
    return None if row is None else _record(row)


async def _lock(session: AsyncSession, table: Table, *conditions: ColumnElement[bool]) -> bool:
    """Verrouille la ligne si elle est libre et remplit encore les conditions.

    ``key_share=True`` sans ``read`` donne ``FOR NO KEY UPDATE`` : un seul détenteur à la fois.
    """
    statement = (
        select(table.c.id).where(*conditions).with_for_update(skip_locked=True, key_share=True)
    )
    return await session.scalar(statement) is not None


def _assigned_to(agent_id: UUID | ColumnElement[UUID]) -> ColumnElement[bool]:
    return and_(_tasks.c.status == TaskStatus.ASSIGNED, _tasks.c.assignee_id == agent_id)


def _record(row: Any) -> RunRecord:
    return RunRecord.model_validate(dict(row))
