"""Baux, échecs et reprise des runs (TS-024, ADR-0020 §5, ADR-0021 §3 et §4).

Un run ``running`` appartient au couple (``worker_id``, ``attempt``) tant que son bail court. Toute
écriture d'un worker sur son run passe par ``lock_owned`` : un ancien propriétaire ne peut plus rien
enregistrer.
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.model import MAX_REASON_LENGTH
from aicos.domain.runs.enums import RunStatus
from aicos.domain.runs.errors import LeaseLostError
from aicos.domain.runs.policy import RunPolicy
from aicos.domain.runs.queue import (
    CANDIDATES,
    RunRecord,
    agents,
    lock_row,
    run_columns,
    run_record,
    runs,
    tasks,
)
from aicos.logs import mask_secrets

# Code d'un échec constaté à l'expiration du bail.
LEASE_EXPIRED = "lease_expired"

_now = func.clock_timestamp()


async def renew_leases(session: AsyncSession, worker_id: UUID, lease: timedelta) -> int:
    """Prolonge les baux encore valides de ce worker ; renvoie leur nombre.

    Un bail échu n'est jamais ranimé : le run a pu être repris.
    """
    renewed = await session.scalars(
        update(runs)
        .where(
            runs.c.worker_id == worker_id,
            runs.c.status == RunStatus.RUNNING,
            runs.c.lease_until > _now,
        )
        .values(lease_until=_now + lease)
        .returning(runs.c.id)
    )
    return sum(1 for _ in renewed)


async def lock_owned(session: AsyncSession, run: RunRecord) -> RunRecord:
    """Verrouille l'agent, la tâche et le run, et rend l'état actuel de ce dernier.

    ``LeaseLostError`` si le run n'appartient plus à ce worker et à cette tentative.
    """
    for table, row_id in ((agents, run.agent_id), (tasks, run.task_id)):
        await session.execute(
            select(table.c.id).where(table.c.id == row_id).with_for_update(key_share=True)
        )
    statement = select(*run_columns).where(
        runs.c.id == run.id,
        runs.c.worker_id == run.worker_id,
        runs.c.attempt == run.attempt,
        runs.c.status == RunStatus.RUNNING,
        runs.c.lease_until > _now,
    )
    row = (await session.execute(statement.with_for_update())).mappings().one_or_none()
    if row is None:
        raise LeaseLostError(run.id)
    return run_record(row)


async def lock_expired(session: AsyncSession, margin: timedelta) -> RunRecord | None:
    """Verrouille un run dont le bail est échu depuis plus de ``margin``, sans jamais attendre."""
    expired = (runs.c.status == RunStatus.RUNNING, runs.c.lease_until < _now - margin)
    candidates = (
        await session.execute(
            select(runs.c.id, runs.c.agent_id, runs.c.task_id)
            .where(*expired)
            .order_by(runs.c.lease_until, runs.c.id)
            .limit(CANDIDATES)
        )
    ).all()
    for run_id, agent_id, task_id in candidates:
        if (
            await lock_row(session, agents, agents.c.id == agent_id)
            and await lock_row(session, tasks, tasks.c.id == task_id)
            and await lock_row(session, runs, runs.c.id == run_id, *expired)
        ):
            row = await session.execute(select(*run_columns).where(runs.c.id == run_id))
            return run_record(row.mappings().one())
    return None


async def end_attempt(
    session: AsyncSession,
    run: RunRecord,
    policy: RunPolicy,
    *,
    code: str,
    message: str,
    retryable: bool,
) -> RunRecord:
    """Enregistre l'échec d'une tentative, sur un run déjà verrouillé.

    Le run finit ``cancelled`` si son arrêt était demandé ; sinon il attend un nouvel essai
    (``waiting``), ou finit ``failed`` si l'échec est définitif ou s'il ne reste plus d'essai.
    Réservée à ``aicos.application.run_recovery``, qui met à jour la tâche, l'agent et l'audit.
    """
    values: dict[str, Any] = {"lease_until": None}
    if run.stop_requested_at is not None:
        values |= {"status": RunStatus.CANCELLED, "finished_at": _now}
    else:
        failures = run.failures + 1
        values |= {
            "failures": failures,
            "error_code": code,
            "error_message": mask_secrets(message)[:MAX_REASON_LENGTH],
        }
        if retryable and failures < policy.max_failures:
            values |= {"status": RunStatus.WAITING, "resume_at": _now + policy.backoff(failures)}
        else:
            values |= {"status": RunStatus.FAILED, "finished_at": _now}
    row = await session.execute(
        update(runs).where(runs.c.id == run.id).values(**values).returning(*run_columns)
    )
    return run_record(row.mappings().one())
