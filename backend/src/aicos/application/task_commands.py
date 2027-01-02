"""Commandes du CEO sur les tâches (US-020, ADR-0021 §2 et §3).

Tâche, run, historique et audit changent dans la transaction de l'appelant, ou rien ne change.
"""

import hashlib
import json
from enum import StrEnum
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents import AgentDisabledError, AgentNotFoundError
from aicos.domain.runs import RunPriority, RunRefusedError, enqueue
from aicos.domain.tasks import (
    AgentNotAuthorizedError,
    NewTask,
    TaskRecord,
    TaskRepository,
    TaskStatus,
    TransitionSource,
)
from aicos.governance import audit


class TaskDraft(NewTask):
    """Tâche à créer, confiée aussitôt à un agent si ``assignee_id`` est fourni."""

    assignee_id: UUID | None = None


class AssigneeProblem(StrEnum):
    NOT_FOUND = "not_found"
    DISABLED = "disabled"
    NOT_AUTHORIZED = "not_authorized"


class InvalidAssigneeError(Exception):
    """Cet agent ne peut pas recevoir la tâche : rien n'est enregistré."""

    def __init__(self, problem: AssigneeProblem) -> None:
        self.problem = problem
        super().__init__(f"Agent non assignable : {problem}")


async def create_task(
    session: AsyncSession, draft: TaskDraft, *, actor: str, key: UUID
) -> tuple[TaskRecord, bool]:
    """Crée une tâche, une seule fois par ``key`` ; renvoie aussi si elle vient d'être créée.

    Répétée avec le même contenu, la demande rend la tâche dans son état actuel, sans rien écrire.
    ``CreationKeyReusedError`` si le contenu diffère.
    """
    data = NewTask.model_validate(draft.model_dump(exclude={"assignee_id"}))
    task, created = await TaskRepository(session).create_once(
        data, actor=actor, key=key, digest=_digest(draft)
    )
    if not created:
        return task, False
    if draft.assignee_id is not None:
        # L'agent se verrouille ici après l'insertion. Sans risque : aucune autre transaction ne
        # voit cette tâche, et une demande qui attend la même clé ne tient encore aucun verrou.
        task = await TaskRepository(session).change_status(
            task.id,
            TaskStatus.PENDING,
            source=TransitionSource.CEO,
            actor=actor,
            expected_version=task.version,
        )
        task = await _assign(session, task, draft.assignee_id, actor=actor)
    await audit.append(
        session,
        audit.AuditEvent(
            actor=actor,
            action="task.created",
            target=audit.AuditTarget(type="task", id=task.id),
            version=task.version,
            context={"business_unit": draft.business_unit}
            | ({} if task.assignee_id is None else {"agent_id": str(task.assignee_id)}),
            delta=audit.field_changes(
                None,
                {"state": task.status} | data.model_dump(mode="json", exclude={"business_unit"}),
            ),
        ),
    )
    return task, True


async def _assign(
    session: AsyncSession, task: TaskRecord, agent_id: UUID, *, actor: str
) -> TaskRecord:
    """Assigne la tâche et crée son run ; elle passe à ``blocked`` si le run est refusé."""
    tasks = TaskRepository(session)
    try:
        task = await tasks.change_status(
            task.id,
            TaskStatus.ASSIGNED,
            source=TransitionSource.CEO,
            actor=actor,
            expected_version=task.version,
            agent_id=agent_id,
        )
    except AgentNotFoundError as exc:
        raise InvalidAssigneeError(AssigneeProblem.NOT_FOUND) from exc
    except AgentDisabledError as exc:
        raise InvalidAssigneeError(AssigneeProblem.DISABLED) from exc
    except AgentNotAuthorizedError as exc:
        raise InvalidAssigneeError(AssigneeProblem.NOT_AUTHORIZED) from exc
    try:
        await enqueue(session, task.id, agent_id, priority=RunPriority[task.priority.name])
    except RunRefusedError as exc:
        return await tasks.change_status(
            task.id,
            TaskStatus.BLOCKED,
            source=TransitionSource.RULE,
            actor="rule:run_refused",
            reason=f"Run refusé : {exc.code}",
        )
    return task


def _digest(draft: TaskDraft) -> str:
    """Empreinte de la demande. Un champ omis et sa valeur par défaut donnent la même, ce qui
    permet aussi d'ajouter un champ facultatif sans invalider les anciennes clés."""
    content = draft.model_dump(mode="json", exclude_defaults=True)
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, ensure_ascii=True).encode()
    ).hexdigest()
