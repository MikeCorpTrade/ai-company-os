"""Persistance des agents.

L'appelant fournit la session et possède la transaction : le repository ne fait ni ``commit`` ni
``rollback`` global (un ``SAVEPOINT`` protège seulement chaque écriture). Les contrôles entre
transactions concurrentes supposent l'isolation ``READ COMMITTED``, défaut de PostgreSQL.
"""

from collections.abc import Mapping, Sequence
from typing import Any, cast
from uuid import UUID

from sqlalchemy import Table, case, exists, func, insert, literal, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.dml import ReturningInsert, ReturningUpdate

from aicos.domain.agents.enums import AgentLevel, AgentStatus
from aicos.domain.agents.errors import (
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
from aicos.domain.workers import any_worker_alive

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
MAX_SEARCH_LENGTH = 200

# Requêtes sur la table et non sur l'entité ORM : chaque lecture reflète la base, sans passer par
# les objets déjà chargés dans la session.
_agents = cast(Table, Agent.__table__)

# Statut effectif : sans worker vivant, l'agent est ``offline`` quel que soit le dernier état écrit
# (ADR-0020). Utilisé par toute lecture, filtre compris.
effective_status = case((any_worker_alive(), _agents.c.status), else_=AgentStatus.OFFLINE)
_record = [
    effective_status.label("status") if column is _agents.c.status else column
    for column in _agents.c
]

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
        """
        if not 1 <= limit <= MAX_PAGE_SIZE:
            raise InvalidAgentError({"limit": f"doit être compris entre 1 et {MAX_PAGE_SIZE}"})
        statement = select(*_record).order_by(_agents.c.id).limit(limit)
        if not include_deleted:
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

    async def soft_delete(self, agent_id: UUID) -> AgentRecord:
        """Supprime logiquement un agent ; répétée, l'opération conserve la première date.

        La version du profil ne change pas et les agents supervisés gardent leur référence
        (leur sort relève de TS-034).
        """
        # Empêche d'affecter ce superviseur pendant sa suppression.
        await self._lock_hierarchy()
        # Jamais antérieure à created_at, même si l'horloge a reculé.
        now = func.greatest(func.clock_timestamp(), _agents.c.created_at)
        deleted = await self._write(
            update(_agents)
            .where(_agents.c.id == agent_id, _agents.c.deleted_at.is_(None))
            .values(deleted_at=now, updated_at=now)
            .returning(*_record)
        )
        return deleted or await self.get(agent_id, include_deleted=True)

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
