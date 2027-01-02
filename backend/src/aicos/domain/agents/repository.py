"""Persistance des agents.

L'appelant fournit la session et possède la transaction : le repository ne fait ni ``commit`` ni
``rollback`` global (un ``SAVEPOINT`` protège seulement chaque écriture). Les contrôles entre
transactions concurrentes supposent l'isolation ``READ COMMITTED``, défaut de PostgreSQL.
"""

from collections.abc import Mapping, Sequence
from typing import Any, cast
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Table,
    case,
    exists,
    func,
    insert,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.dml import ReturningInsert, ReturningUpdate

from aicos.domain.agents.enums import AgentLevel, AgentState, AgentStatus
from aicos.domain.agents.errors import (
    AgentDisabledError,
    AgentHasSubordinatesError,
    AgentNameTakenError,
    AgentNotFoundError,
    AgentVersionConflictError,
    InvalidAgentError,
    InvalidSupervisorError,
)
from aicos.domain.agents.model import UNIQUE_ACTIVE_NAME_INDEX, Agent
from aicos.domain.agents.profile import (
    AgentProfile,
    AgentRecord,
    reject_foreign_fields,
    validate_profile,
)
from aicos.domain.workers import agent_worker_alive

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
MAX_SEARCH_LENGTH = 200

# Requêtes sur la table et non sur l'entité ORM : chaque lecture reflète la base, sans passer par
# les objets déjà chargés dans la session.
_agents = cast(Table, Agent.__table__)

# Statut effectif : si son worker ne répond plus, l'agent est ``offline`` quel que soit le dernier
# état écrit (ADR-0020). Utilisé par toute lecture, filtre compris.
effective_status = case((agent_worker_alive(_agents), _agents.c.status), else_=AgentStatus.OFFLINE)
_state = case(
    (_agents.c.deleted_at.is_not(None), AgentState.DELETED),
    (_agents.c.disabled_at.is_not(None), AgentState.DISABLED),
    else_=AgentState.ACTIVE,
)
_record = [
    effective_status.label("status") if column is _agents.c.status else column
    for column in _agents.c
] + [_state.label("state")]

# Verrou consultatif de transaction, pris par toute écriture qui dépend de la hiérarchie. Sans
# lui, « A supervisé par B » et « B supervisé par A » en parallèle formeraient une boucle.
_HIERARCHY_LOCK_KEY = 0x41474E54


class AgentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, data: Mapping[str, object]) -> AgentRecord:
        """Crée un agent ``offline`` en version 1 à partir des champs de ``AgentProfile``."""
        profile = validate_profile(data)
        if profile.supervisor_id is not None:
            await self._lock_hierarchy()
            await self._check_supervisor_is_active(profile.supervisor_id)
        created = await self._write(
            insert(_agents).values(**profile.model_dump()).returning(*_record)
        )
        return cast(AgentRecord, created)  # INSERT … RETURNING renvoie toujours une ligne

    async def get(self, agent_id: UUID, *, include_deleted: bool = False) -> AgentRecord:
        """Lit un agent ; lève ``AgentNotFoundError`` s'il est absent, ou supprimé par défaut."""
        statement = select(*_record).where(_agents.c.id == agent_id)
        if not include_deleted:
            statement = statement.where(_agents.c.deleted_at.is_(None))
        row = (await self._session.execute(statement)).mappings().one_or_none()
        if row is None:
            raise AgentNotFoundError(agent_id)
        return AgentRecord.model_validate(dict(row))

    async def list(
        self,
        *,
        state: AgentState | None = None,
        status: AgentStatus | None = None,
        department: str | None = None,
        level: AgentLevel | None = None,
        supervisor_id: UUID | None = None,
        search: str | None = None,
        include_deleted: bool = False,
        limit: int = DEFAULT_PAGE_SIZE,
        after_id: UUID | None = None,
    ) -> Sequence[AgentRecord]:
        """Liste triée par ``id``. Page suivante : ``after_id`` = dernier ``id`` reçu.

        Ce curseur évite doublons et décalages quand des agents sont créés ou supprimés entre deux
        pages. ``search`` porte sur le nom et la fonction, casse ignorée, ``%`` et ``_`` littéraux.
        ``state`` décide seul des agents supprimés : ``include_deleted`` est alors ignoré.
        """
        if not 1 <= limit <= MAX_PAGE_SIZE:
            raise InvalidAgentError({"limit": f"doit être compris entre 1 et {MAX_PAGE_SIZE}"})
        statement = select(*_record).order_by(_agents.c.id).limit(limit)
        if state is not None:
            statement = statement.where(_state == state)
        elif not include_deleted:
            statement = statement.where(_agents.c.deleted_at.is_(None))
        if after_id is not None:
            statement = statement.where(_agents.c.id > after_id)
        if status is not None:
            statement = statement.where(effective_status == status)
        if department is not None:
            statement = statement.where(_agents.c.department == department)
        if level is not None:
            statement = statement.where(_agents.c.level == level)
        if supervisor_id is not None:
            statement = statement.where(_agents.c.supervisor_id == supervisor_id)
        if search is not None and (needle := search.strip()):
            if len(needle) > MAX_SEARCH_LENGTH or "\x00" in needle:
                raise InvalidAgentError({"search": "texte trop long ou caractère interdit"})
            statement = statement.where(
                or_(
                    _agents.c.name.icontains(needle, autoescape=True),
                    _agents.c.job_title.icontains(needle, autoescape=True),
                )
            )
        rows = (await self._session.execute(statement)).mappings()
        return [AgentRecord.model_validate(dict(row)) for row in rows]

    async def update(
        self, agent_id: UUID, changes: Mapping[str, object], *, expected_version: int
    ) -> AgentRecord:
        """Modifie les seuls champs présents dans ``changes`` (``None`` efface un facultatif).

        ``expected_version`` est toujours vérifiée, même sans changement utile ; dans ce dernier
        cas rien n'est écrit et la version ne bouge pas.
        """
        reject_foreign_fields(changes)
        # Retirer un superviseur ne peut pas créer de boucle : verrou inutile dans ce cas.
        if changes.get("supervisor_id") is not None:
            await self._lock_hierarchy()
        current = await self.get(agent_id)
        if current.version != expected_version:
            raise AgentVersionConflictError(
                agent_id, expected=expected_version, current=current.version
            )

        before = {field: getattr(current, field) for field in AgentProfile.model_fields}
        after = validate_profile({**before, **changes}).model_dump()
        delta = {field: after[field] for field in changes if after[field] != before[field]}
        if not delta:
            return current
        if (supervisor_id := delta.get("supervisor_id")) is not None:
            await self._check_new_supervisor(agent_id, supervisor_id)

        updated = await self._write(
            update(_agents)
            .where(
                _agents.c.id == agent_id,
                _agents.c.version == expected_version,
                _agents.c.deleted_at.is_(None),
            )
            .values(**delta, version=_agents.c.version + 1, updated_at=func.clock_timestamp())
            .returning(*_record)
        )
        if updated is None:
            # Modifié ou supprimé par une autre transaction depuis la lecture ci-dessus.
            latest = await self.get(agent_id)
            raise AgentVersionConflictError(
                agent_id, expected=expected_version, current=latest.version
            )
        return updated

    async def disable(self, agent_id: UUID, *, actor: str, reason: str) -> tuple[AgentRecord, bool]:
        """Désactive un agent ; renvoie aussi si quelque chose a changé.

        Répétée, l'opération conserve l'acteur, la date et le motif d'origine.
        """
        return await self._change_state(
            agent_id,
            _agents.c.disabled_at.is_(None),
            disabled_at=func.clock_timestamp(),
            disabled_by=actor,
            disabled_reason=reason,
        )

    async def enable(self, agent_id: UUID) -> tuple[AgentRecord, bool]:
        """Réactive un agent, sans rien relancer : un run ne repart que par une nouvelle demande."""
        return await self._change_state(
            agent_id,
            _agents.c.disabled_at.is_not(None),
            disabled_at=None,
            disabled_by=None,
            disabled_reason=None,
        )

    async def lock_assignable(self, agent_id: UUID) -> None:
        """À appeler avant de confier une tâche (E3) ou un run (E4) à un agent.

        Lève ``AgentNotFoundError`` ou ``AgentDisabledError``. Le verrou, gardé jusqu'à la fin de la
        transaction, empêche de désactiver ou supprimer l'agent pendant l'assignation.
        """
        row = (
            await self._session.execute(
                select(_agents.c.disabled_at)
                .where(_agents.c.id == agent_id, _agents.c.deleted_at.is_(None))
                .with_for_update(read=True)
            )
        ).one_or_none()
        if row is None:
            raise AgentNotFoundError(agent_id)
        if row.disabled_at is not None:
            raise AgentDisabledError(agent_id)

    async def soft_delete(
        self, agent_id: UUID, *, actor: str, reason: str
    ) -> tuple[AgentRecord, bool]:
        """Supprime logiquement un agent ; renvoie aussi si quelque chose a changé.

        Répétée, l'opération conserve l'acteur, la date et le motif d'origine. Refusée tant que
        l'agent supervise des agents non supprimés. La version du profil ne change pas.
        """
        # Empêche d'affecter ce superviseur pendant sa suppression.
        await self._lock_hierarchy()
        current = await self.get(agent_id, include_deleted=True)
        if current.deleted_at is not None:
            return current, False
        subordinates = exists().where(
            _agents.c.supervisor_id == agent_id, _agents.c.deleted_at.is_(None)
        )
        if await self._session.scalar(select(subordinates)):
            raise AgentHasSubordinatesError(agent_id)
        # Jamais antérieure à created_at, même si l'horloge a reculé.
        now = func.greatest(func.clock_timestamp(), _agents.c.created_at)
        deleted = await self._write(
            update(_agents)
            .where(_agents.c.id == agent_id)
            .values(deleted_at=now, deleted_by=actor, deleted_reason=reason, updated_at=now)
            .returning(*_record)
        )
        return cast(AgentRecord, deleted), True

    async def _change_state(
        self, agent_id: UUID, condition: ColumnElement[bool], **values: object
    ) -> tuple[AgentRecord, bool]:
        """Ni version ni ``updated_at`` : ils décrivent le profil."""
        changed = await self._write(
            update(_agents)
            .where(_agents.c.id == agent_id, _agents.c.deleted_at.is_(None), condition)
            .values(**values)
            .returning(*_record)
        )
        if changed is not None:
            return changed, True
        return await self.get(agent_id), False

    async def _write(
        self, statement: ReturningInsert[Any] | ReturningUpdate[Any]
    ) -> AgentRecord | None:
        """Exécute une écriture dans un ``SAVEPOINT`` : en cas d'échec, la transaction de
        l'appelant reste utilisable."""
        try:
            async with self._session.begin_nested():
                row = (await self._session.execute(statement)).mappings().one_or_none()
        except IntegrityError as exc:
            if _constraint_name(exc) == UNIQUE_ACTIVE_NAME_INDEX:
                raise AgentNameTakenError from exc
            raise
        return None if row is None else AgentRecord.model_validate(dict(row))

    async def _lock_hierarchy(self) -> None:
        await self._session.execute(select(func.pg_advisory_xact_lock(_HIERARCHY_LOCK_KEY)))

    async def _check_supervisor_is_active(self, supervisor_id: UUID) -> None:
        statement = select(
            exists().where(_agents.c.id == supervisor_id, _agents.c.deleted_at.is_(None))
        )
        if not await self._session.scalar(statement):
            raise InvalidSupervisorError("Le superviseur n'existe pas ou est supprimé")

    async def _check_new_supervisor(self, agent_id: UUID, supervisor_id: UUID) -> None:
        if supervisor_id == agent_id:
            raise InvalidSupervisorError("Un agent ne peut pas être son propre superviseur")
        await self._check_supervisor_is_active(supervisor_id)
        # Remonte les superviseurs, supprimés compris. UNION (et non UNION ALL) termine même si
        # une boucle a été écrite hors de l'application.
        ancestors = select(literal(supervisor_id, _agents.c.id.type).label("id")).cte(
            "ancestors", recursive=True
        )
        ancestors = ancestors.union(
            select(_agents.c.supervisor_id).where(
                _agents.c.id == ancestors.c.id, _agents.c.supervisor_id.is_not(None)
            )
        )
        if await self._session.scalar(select(exists().where(ancestors.c.id == agent_id))):
            raise InvalidSupervisorError("Ce superviseur créerait une boucle hiérarchique")


def _constraint_name(exc: IntegrityError) -> str | None:
    """Nom de la contrainte violée, porté par l'exception asyncpg d'origine."""
    cause = exc.orig.__cause__ if exc.orig is not None else None
    return getattr(cause, "constraint_name", None)
