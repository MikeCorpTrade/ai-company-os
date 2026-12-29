"""Statuts runtime : matrice des transitions et unique fonction d'écriture (TS-020, ADR-0020)."""

from collections.abc import Mapping
from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import Table, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.enums import AgentStatus, StatusSource
from aicos.domain.agents.errors import AgentNotFoundError, InvalidStatusTransitionError
from aicos.domain.agents.model import Agent, AgentStatusEvent

_S = AgentStatus

ALLOWED_TRANSITIONS: Mapping[AgentStatus, frozenset[AgentStatus]] = {
    _S.IDLE: frozenset({_S.THINKING, _S.WAITING, _S.ERROR, _S.OFFLINE}),
    _S.THINKING: frozenset({_S.IDLE, _S.WORKING, _S.WAITING, _S.BLOCKED, _S.ERROR, _S.OFFLINE}),
    _S.WORKING: frozenset({_S.IDLE, _S.THINKING, _S.WAITING, _S.BLOCKED, _S.ERROR, _S.OFFLINE}),
    _S.WAITING: frozenset({_S.IDLE, _S.THINKING, _S.WORKING, _S.BLOCKED, _S.ERROR, _S.OFFLINE}),
    _S.BLOCKED: frozenset({_S.IDLE, _S.THINKING, _S.OFFLINE}),
    _S.ERROR: frozenset({_S.IDLE, _S.OFFLINE}),
    _S.OFFLINE: frozenset({_S.IDLE, _S.WAITING, _S.BLOCKED}),
}

_agents = cast(Table, Agent.__table__)
_events = cast(Table, AgentStatusEvent.__table__)


async def change_status(
    session: AsyncSession,
    agent_id: UUID,
    to: AgentStatus,
    *,
    source: StatusSource,
    reason: str,
    correlation_id: UUID,
    occurred_at: datetime | None = None,
) -> bool:
    """Change le statut écrit d'un agent et ajoute l'événement, dans la transaction de l'appelant.

    Réservée au runtime : aucun endpoint ne l'appelle. Renvoie ``False``, sans événement, si
    l'agent est déjà dans cet état. ``occurred_at`` sert aux faits constatés après coup ; par
    défaut, l'heure de PostgreSQL.
    """
    # La ligne est verrouillée jusqu'à la fin de la transaction : deux transitions concurrentes
    # sont vérifiées l'une après l'autre. FOR NO KEY UPDATE ne bloque pas les clés étrangères.
    current = await session.scalar(
        select(_agents.c.status)
        .where(_agents.c.id == agent_id, _agents.c.deleted_at.is_(None))
        .with_for_update(key_share=True)
    )
    if current is None:
        raise AgentNotFoundError(agent_id)
    if current == to:
        return False
    if to not in ALLOWED_TRANSITIONS[current]:
        raise InvalidStatusTransitionError(agent_id, current=current, to=to)

    # Ni version ni updated_at : ils décrivent le profil, pas l'activité.
    await session.execute(update(_agents).where(_agents.c.id == agent_id).values(status=to))
    await session.execute(
        insert(_events).values(
            agent_id=agent_id,
            from_status=current,
            to_status=to,
            source=source,
            reason=reason,
            correlation_id=correlation_id,
            occurred_at=func.clock_timestamp() if occurred_at is None else occurred_at,
        )
    )
    return True
