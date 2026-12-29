"""Heartbeat du worker et statuts qui en découlent (TS-020, ADR-0020)."""

from collections.abc import Sequence
from datetime import timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.enums import AgentStatus, StatusSource
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.model import Agent
from aicos.domain.agents.status import change_status
from aicos.domain.workers import any_worker_alive, heartbeat_deadline, workers

# Sérialise les heartbeats : deux workers de retour ensemble ne constatent la panne qu'une fois.
_HEARTBEAT_LOCK_KEY = 0x48424541


async def record_heartbeat(
    session: AsyncSession, worker_id: UUID, *, offline_after: timedelta
) -> None:
    """Enregistre un heartbeat, et la reprise si plus aucun worker n'était vivant.

    Pendant une panne, personne ne peut écrire ``offline`` : l'API le calcule. Le premier worker
    de retour l'ajoute à l'historique, à la date réelle, puis prend les agents en charge.
    """
    await session.execute(select(func.pg_advisory_xact_lock(_HEARTBEAT_LOCK_KEY)))
    correlation_id = uuid7()

    if not await session.scalar(select(any_worker_alive())):
        lost_at = await session.scalar(select(func.max(heartbeat_deadline)))
        for agent_id in await _agent_ids(session, Agent.status != AgentStatus.OFFLINE):
            await change_status(
                session,
                agent_id,
                AgentStatus.OFFLINE,
                source=StatusSource.HEARTBEAT,
                reason="heartbeat_lost",
                correlation_id=correlation_id,
                occurred_at=lost_at,
            )

    heartbeat = insert(workers).values(
        id=worker_id, last_heartbeat_at=func.clock_timestamp(), offline_after=offline_after
    )
    await session.execute(
        heartbeat.on_conflict_do_update(
            index_elements=[workers.c.id],
            set_={"last_heartbeat_at": heartbeat.excluded.last_heartbeat_at},
        )
    )

    for agent_id in await _agent_ids(session, Agent.status == AgentStatus.OFFLINE):
        # Sans file de runs (TS-023), un agent pris en charge n'a rien à faire. TS-024 calculera
        # ici ``waiting`` ou ``blocked`` d'après son run actif.
        await change_status(
            session,
            agent_id,
            AgentStatus.IDLE,
            source=StatusSource.HEARTBEAT,
            reason="worker_available",
            correlation_id=correlation_id,
        )


async def _agent_ids(session: AsyncSession, condition: ColumnElement[bool]) -> Sequence[UUID]:
    """Agents non supprimés, verrouillés par ordre d'identifiant pour éviter un interblocage."""
    statement = (
        select(Agent.id)
        .where(Agent.deleted_at.is_(None), condition)
        .order_by(Agent.id)
        .with_for_update(key_share=True)
    )
    return (await session.scalars(statement)).all()
