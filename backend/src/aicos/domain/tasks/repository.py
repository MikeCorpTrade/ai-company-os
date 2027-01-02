"""Écriture des tâches, de leurs livrables et de leur historique (TS-021, TS-022, ADR-0021 §2).

Seul module qui change le statut d'une tâche. Chaque mutation écrit son ``task_event`` dans la même
transaction. Aucune fonction ne la valide : l'appelant y ajoute le run (E4) et l'audit (TS-072).

Verrous, toujours dans cet ordre (ADR-0021 §9) : agent, puis tâche.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Annotated, Any, Self, cast
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)
from sqlalchemy import Table, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents import AgentRepository
from aicos.domain.agents.model import MAX_REASON_LENGTH, AgentPermission
from aicos.domain.agents.permissions import BusinessUnitCode, authorize
from aicos.domain.agents.profile import bounded_text
from aicos.domain.tasks.enums import (
    DeliverableKind,
    ReviewStatus,
    TaskEventType,
    TaskPriority,
    TaskStatus,
    TransitionSource,
)
from aicos.domain.tasks.errors import (
    AgentNotAuthorizedError,
    BusinessUnitNotFoundError,
    CreationKeyReusedError,
    DeliverablePendingError,
    InvalidTaskTransitionError,
    Requirement,
    TaskNotFoundError,
    TaskRequirementError,
    TaskVersionConflictError,
)
from aicos.domain.tasks.model import (
    HQ,
    MAX_DESCRIPTION_LENGTH,
    MAX_EXPECTED_DELIVERABLE_LENGTH,
    MAX_REFERENCE_LENGTH,
    MAX_SUMMARY_LENGTH,
    MAX_TITLE_LENGTH,
    REFERENCE_PATTERN,
    BusinessUnit,
    Deliverable,
    Task,
    TaskEvent,
)
from aicos.domain.tasks.transitions import is_allowed, needs_reason
from aicos.governance.capabilities import Capability
from aicos.logs import current_correlation_id, mask_secrets

# Motif d'un rejet automatique, quand le CEO réassigne sans commentaire.
ABANDONED = "Exécution précédente abandonnée."

# Type d'événement d'une transition, hors relance.
_OTHER = TaskEventType.STATUS_CHANGED
_EVENTS = {
    TaskStatus.ASSIGNED: TaskEventType.ASSIGNED,
    TaskStatus.CANCELLED: TaskEventType.CANCELLED,
}

_tasks = cast(Table, Task.__table__)
_units = cast(Table, BusinessUnit.__table__)
_deliverables = cast(Table, Deliverable.__table__)
_events = cast(Table, TaskEvent.__table__)
_permissions = cast(Table, AgentPermission.__table__)


def _utc(value: datetime) -> datetime:
    """Même instant, même écriture : l'empreinte d'une demande n'en dépend donc pas."""
    try:
        return value.astimezone(UTC)
    except OverflowError:
        raise ValueError("date hors limites") from None


class _Frozen(BaseModel):
    # Une erreur de validation recopierait sinon le texte refusé.
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class NewTask(_Frozen):
    title: Annotated[str, *bounded_text(MAX_TITLE_LENGTH)]
    description: Annotated[str, *bounded_text(MAX_DESCRIPTION_LENGTH)] | None = None
    expected_deliverable: Annotated[str, *bounded_text(MAX_EXPECTED_DELIVERABLE_LENGTH)] | None = (
        None
    )
    priority: TaskPriority = TaskPriority.NORMAL
    due_at: Annotated[AwareDatetime, AfterValidator(_utc)] | None = None
    business_unit: BusinessUnitCode = HQ


class NewDeliverable(_Frozen):
    kind: DeliverableKind
    summary: Annotated[str, *bounded_text(MAX_SUMMARY_LENGTH)]
    reference: (
        Annotated[str, Field(max_length=MAX_REFERENCE_LENGTH, pattern=REFERENCE_PATTERN)] | None
    ) = None

    @model_validator(mode="after")
    def _reference_matches_kind(self) -> Self:
        if (self.kind is DeliverableKind.DOCUMENT) != (self.reference is not None):
            raise ValueError("référence obligatoire pour un document, interdite pour un résultat")
        return self


class TaskRecord(_Frozen):
    id: UUID
    business_unit_id: UUID
    title: str
    description: str | None
    expected_deliverable: str | None
    priority: TaskPriority
    due_at: datetime | None
    assignee_id: UUID | None
    status: TaskStatus
    status_changed_at: datetime
    status_changed_by: str
    status_source: TransitionSource
    status_reason: str | None
    relaunch_count: int
    version: int
    created_by: str
    created_at: datetime


class DeliverableRecord(_Frozen):
    id: UUID
    task_id: UUID
    number: int
    kind: DeliverableKind
    summary: str
    reference: str | None
    produced_by: UUID
    created_at: datetime
    review_status: ReviewStatus
    reviewed_by: str | None
    reviewed_at: datetime | None
    review_comment: str | None


_task_columns = [_tasks.c[name] for name in TaskRecord.model_fields]
_deliverable_columns = [_deliverables.c[name] for name in DeliverableRecord.model_fields]


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, data: NewTask, *, actor: str) -> TaskRecord:
        """Crée une tâche, toujours en ``backlog``."""
        task = await self._insert(data, actor=actor)
        assert task is not None  # noqa: S101 : sans clé, aucun conflit possible
        return task

    async def create_once(
        self, data: NewTask, *, actor: str, key: UUID, digest: str
    ) -> tuple[TaskRecord, bool]:
        """Crée la tâche, ou rend celle que cet acteur a déjà créée avec cette clé.

        ``digest`` est l'empreinte de la demande : ``CreationKeyReusedError`` si elle diffère.
        """
        task = await self._insert(data, actor=actor, key=key, digest=digest)
        if task is not None:
            return task, True
        # L'insertion a attendu la fin d'une éventuelle demande simultanée : la ligne est visible.
        row = await self._session.execute(
            select(_tasks.c.creation_sha256, *_task_columns).where(
                _tasks.c.created_by == actor, _tasks.c.creation_key == key
            )
        )
        existing = dict(row.mappings().one())
        if existing.pop("creation_sha256") != digest:
            raise CreationKeyReusedError
        return _task(existing), False

    async def _insert(
        self, data: NewTask, *, actor: str, key: UUID | None = None, digest: str | None = None
    ) -> TaskRecord | None:
        """``None`` si cet acteur a déjà utilisé cette clé."""
        unit = await self._session.scalar(
            select(_units.c.id).where(_units.c.code == data.business_unit)
        )
        if unit is None:
            raise BusinessUnitNotFoundError
        row = await self._session.execute(
            insert(_tasks)
            .values(
                business_unit_id=unit,
                **data.model_dump(exclude={"business_unit"}),
                created_by=actor,
                creation_key=key,
                creation_sha256=digest,
                status_changed_by=actor,
                status_source=TransitionSource.CEO,
            )
            .on_conflict_do_nothing(index_elements=["created_by", "creation_key"])
            .returning(*_task_columns)
        )
        inserted = row.mappings().one_or_none()
        if inserted is None:
            return None
        task = _task(inserted)
        await self._record(
            task,
            TaskEventType.CREATED,
            source=TransitionSource.CEO,
            actor=actor,
            to_status=task.status,
        )
        return task

    async def get(self, task_id: UUID) -> TaskRecord:
        return await self._read(task_id)

    async def change_status(
        self,
        task_id: UUID,
        to: TaskStatus,
        *,
        source: TransitionSource,
        actor: str,
        expected_version: int | None = None,
        reason: str | None = None,
        agent_id: UUID | None = None,
        run_id: UUID | None = None,
    ) -> TaskRecord:
        """Applique une transition de la matrice, ou lève une erreur sans rien modifier.

        ``expected_version`` est obligatoire pour le CEO, qui décide d'après ce qu'il a lu.
        ``agent_id`` ne sert qu'à assigner ; absent, l'agent actuel est repris. Compléter approuve
        le dernier livrable ; passer de ``waiting_approval`` à ``assigned`` ou ``blocked`` le
        rejette. ``run_id`` désigne le run à l'origine d'une transition du moteur.
        """
        if source is TransitionSource.AGENT:
            raise ValueError("un agent passe par retry_as_agent, qui contrôle ses droits")
        return await self._change_status(
            task_id,
            to,
            source=source,
            actor=actor,
            expected_version=expected_version,
            reason=reason,
            agent_id=agent_id,
            run_id=run_id,
        )

    async def retry_as_agent(
        self, task_id: UUID, requester_id: UUID, *, expected_version: int, reason: str
    ) -> TaskRecord:
        """Relance une tâche ``failed`` à la demande d'un agent (ADR-0023 §1).

        L'agent doit être en train d'agir et posséder ``tasks.retry`` sur la Business Unit de la
        tâche. Elle revient en ``pending``, sans agent : seul le CEO peut ensuite l'assigner.
        """
        # Agent avant tâche. Le verrou retient aussi une désactivation ou une révocation.
        await AgentRepository(self._session).lock_assignable(requester_id)
        # La Business Unit d'une tâche ne change jamais : la lire sans verrou suffit.
        task = await self._read(task_id)
        unit = await self._session.scalar(
            select(_units.c.code).where(_units.c.id == task.business_unit_id)
        )
        decision = await authorize(
            self._session, requester_id, Capability.TASKS_RETRY, cast(str, unit)
        )
        if not decision.allowed:
            raise AgentNotAuthorizedError(requester_id)
        return await self._change_status(
            task_id,
            TaskStatus.PENDING,
            source=TransitionSource.AGENT,
            actor=f"agent:{requester_id}",
            expected_version=expected_version,
            reason=reason,
        )

    async def _change_status(
        self,
        task_id: UUID,
        to: TaskStatus,
        *,
        source: TransitionSource,
        actor: str,
        expected_version: int | None,
        reason: str | None,
        agent_id: UUID | None = None,
        run_id: UUID | None = None,
    ) -> TaskRecord:
        assigning = to is TaskStatus.ASSIGNED
        assignee = agent_id
        if assigning:
            # Lu sans verrou : l'agent se verrouille avant la tâche. Revérifié plus bas.
            assignee = agent_id or (await self._read(task_id)).assignee_id
            if assignee is not None:
                await AgentRepository(self._session).lock_assignable(assignee)

        task = await self._read(task_id, lock=True)
        # CEO et agent décident d'après ce qu'ils ont lu.
        decided = source in {TransitionSource.CEO, TransitionSource.AGENT}
        if (decided or expected_version is not None) and expected_version != task.version:
            raise TaskVersionConflictError(task_id, expected=expected_version, current=task.version)
        if not is_allowed(task.status, to, source):
            raise InvalidTaskTransitionError(task_id, current=task.status, to=to, source=source)
        reason = (reason or "").strip() or None
        if reason is None and needs_reason(task.status, to):
            raise TaskRequirementError(Requirement.REASON)
        if len(reason or "") > MAX_REASON_LENGTH:
            raise ValueError(f"motif : {MAX_REASON_LENGTH} caractères au maximum")

        if assigning:
            if assignee is None:
                raise TaskRequirementError(Requirement.AGENT)
            if agent_id is None and assignee != task.assignee_id:
                # Réassignée entre les deux lectures : l'agent verrouillé n'est plus le bon.
                raise TaskVersionConflictError(
                    task_id, expected=expected_version, current=task.version
                )
            await self._check_access(assignee, task.business_unit_id)
        elif to is TaskStatus.PENDING:
            assignee = None
        else:
            assignee = task.assignee_id

        reviewed = await self._review(task, to, actor=actor, reason=reason)
        relaunched = task.status is TaskStatus.FAILED and to is TaskStatus.PENDING
        row = await self._session.execute(
            update(_tasks)
            .where(_tasks.c.id == task_id)
            .values(
                status=to,
                assignee_id=assignee,
                status_changed_at=func.clock_timestamp(),
                status_changed_by=actor,
                status_source=source,
                status_reason=reason,
                relaunch_count=task.relaunch_count + relaunched,
                version=task.version + 1,
            )
            .returning(*_task_columns)
        )
        changed = _task(row.mappings().one())
        if reviewed is not None:
            approved = reviewed.review_status is ReviewStatus.APPROVED
            await self._record(
                changed,
                TaskEventType.DELIVERABLE_APPROVED
                if approved
                else TaskEventType.DELIVERABLE_REJECTED,
                source=source,
                actor=actor,
                reason=reviewed.review_comment,
                deliverable_id=reviewed.id,
            )
        await self._record(
            changed,
            TaskEventType.RELAUNCHED if relaunched else _EVENTS.get(to, _OTHER),
            source=source,
            actor=actor,
            reason=reason,
            from_status=task.status,
            to_status=to,
            from_assignee_id=task.assignee_id,
            to_assignee_id=assignee,
            run_id=run_id,
        )
        return changed

    async def add_deliverable(self, task_id: UUID, data: NewDeliverable) -> DeliverableRecord:
        """Dépose un livrable au nom de l'agent de la tâche, pendant son exécution seulement."""
        task = await self._read(task_id, lock=True)
        if task.status is not TaskStatus.IN_PROGRESS:
            raise InvalidTaskTransitionError(
                task_id,
                current=task.status,
                to=TaskStatus.WAITING_APPROVAL,
                source=TransitionSource.RUNTIME,
            )
        last = await self._last_deliverable(task_id)
        if last is not None and last.review_status is ReviewStatus.SUBMITTED:
            raise DeliverablePendingError(task_id)
        row = await self._session.execute(
            insert(_deliverables)
            .values(
                task_id=task_id,
                number=last.number + 1 if last else 1,
                produced_by=task.assignee_id,
                **data.model_dump(),
            )
            .returning(*_deliverable_columns)
        )
        deliverable = _deliverable(row.mappings().one())
        await self._record(
            task,
            TaskEventType.DELIVERABLE_SUBMITTED,
            source=TransitionSource.RUNTIME,
            actor=f"agent:{task.assignee_id}",
            deliverable_id=deliverable.id,
        )
        return deliverable

    async def _record(
        self,
        task: TaskRecord,
        event: TaskEventType,
        *,
        source: TransitionSource,
        actor: str,
        reason: str | None = None,
        **references: Any,
    ) -> None:
        """Ajoute l'événement d'une mutation ; ``task`` est la tâche après celle-ci."""
        await self._session.execute(
            insert(_events).values(
                task_id=task.id,
                type=event,
                source=source,
                actor=actor,
                # Ligne définitive : un secret collé dans un motif ne pourrait plus être effacé.
                reason=mask_secrets(reason)[:MAX_REASON_LENGTH] if reason else None,
                task_version=task.version,
                relaunch_count=task.relaunch_count,
                correlation_id=current_correlation_id(),
                **references,
            )
        )

    async def _read(self, task_id: UUID, *, lock: bool = False) -> TaskRecord:
        statement = select(*_task_columns).where(_tasks.c.id == task_id)
        if lock:
            statement = statement.with_for_update()
        row = (await self._session.execute(statement)).mappings().one_or_none()
        if row is None:
            raise TaskNotFoundError(task_id)
        return _task(row)

    async def _check_access(self, agent_id: UUID, business_unit_id: UUID) -> None:
        """``authorize`` ne convient pas : il exige un agent déjà en train d'agir.

        Le verrou pris sur l'agent empêche aussi une révocation avant la fin de la transaction.
        """
        granted = exists().where(
            _permissions.c.agent_id == agent_id,
            _permissions.c.capability == Capability.TASKS_READ.value,
            _permissions.c.revoked_at.is_(None),
            _permissions.c.business_unit == _units.c.code,
            _units.c.id == business_unit_id,
        )
        if not await self._session.scalar(select(granted)):
            raise AgentNotAuthorizedError(agent_id)

    async def _last_deliverable(self, task_id: UUID) -> DeliverableRecord | None:
        row = await self._session.execute(
            select(*_deliverable_columns)
            .where(_deliverables.c.task_id == task_id)
            .order_by(_deliverables.c.number.desc())
            .limit(1)
        )
        last = row.mappings().one_or_none()
        return _deliverable(last) if last is not None else None

    async def _review(
        self, task: TaskRecord, to: TaskStatus, *, actor: str, reason: str | None
    ) -> DeliverableRecord | None:
        """Exige un livrable à valider, puis enregistre la décision du CEO ou de la règle.

        Rend le livrable approuvé ou rejeté, ou ``None`` si aucun n'a changé.

        Toute nouvelle assignation rejette le livrable encore en attente : celui d'une exécution
        abandonnée ne doit jamais valider la suivante.
        """
        waiting = task.status is TaskStatus.WAITING_APPROVAL
        approving = to is TaskStatus.COMPLETED
        rejecting = to is TaskStatus.ASSIGNED or (waiting and to is TaskStatus.BLOCKED)
        if not (approving or rejecting or to is TaskStatus.WAITING_APPROVAL):
            return None
        last = await self._last_deliverable(task.id)
        if last is None or last.review_status is not ReviewStatus.SUBMITTED:
            if rejecting and not waiting:
                return None
            raise TaskRequirementError(Requirement.DELIVERABLE)
        if not (approving or rejecting):
            return None
        row = await self._session.execute(
            update(_deliverables)
            .where(_deliverables.c.id == last.id)
            .values(
                review_status=ReviewStatus.APPROVED if approving else ReviewStatus.REJECTED,
                reviewed_by=actor,
                reviewed_at=func.clock_timestamp(),
                review_comment=reason if approving or reason else ABANDONED,
            )
            .returning(*_deliverable_columns)
        )
        return _deliverable(row.mappings().one())


def _task(row: Mapping[Any, Any]) -> TaskRecord:
    return TaskRecord.model_validate(dict(row))


def _deliverable(row: Mapping[Any, Any]) -> DeliverableRecord:
    return DeliverableRecord.model_validate(dict(row))
