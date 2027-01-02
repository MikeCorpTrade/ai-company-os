"""Échec d'une tentative et reprise après l'arrêt brutal d'un worker (TS-024, ADR-0020 §5).

Run, tâche, statut de l'agent et audit changent dans la même transaction (ADR-0021 §3).
"""

from contextlib import suppress
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents import AgentNotFoundError, AgentStatus, StatusSource, change_status
from aicos.domain.runs import RunPolicy, RunRecord, RunStatus
from aicos.domain.runs import lease as leases
from aicos.domain.tasks import TaskRepository, TaskStatus, TransitionSource
from aicos.governance import audit
from aicos.logs import correlation_context


async def recover_expired_run(
    session: AsyncSession, worker_id: UUID, policy: RunPolicy
) -> RunRecord | None:
    """Reprend un run dont le worker ne répond plus ; ``None`` s'il n'y en a pas.

    L'appelant valide la transaction, puis rappelle la fonction jusqu'à ``None``.
    """
    run = await leases.lock_expired(session, policy.margin)
    if run is None:
        return None
    return await _end_attempt(
        session,
        run,
        policy,
        actor=f"worker:{worker_id}",
        code=leases.LEASE_EXPIRED,
        message="Le worker n'a pas renouvelé son bail.",
        retryable=True,
    )


async def report_failure(
    session: AsyncSession,
    run: RunRecord,
    policy: RunPolicy,
    *,
    code: str,
    message: str,
    retryable: bool,
) -> RunRecord:
    """Le worker propriétaire déclare l'échec de sa tentative.

    ``code`` est court et stable ; ``message`` est affiché au CEO, secrets reconnaissables masqués.
    Lève ``LeaseLostError``, sans rien écrire, si le run ne lui appartient plus.
    """
    return await _end_attempt(
        session,
        await leases.lock_owned(session, run),
        policy,
        actor=f"worker:{run.worker_id}",
        code=code,
        message=message,
        retryable=retryable,
    )


async def _end_attempt(
    session: AsyncSession,
    run: RunRecord,
    policy: RunPolicy,
    *,
    actor: str,
    code: str,
    message: str,
    retryable: bool,
) -> RunRecord:
    with correlation_context(run.correlation_id, run_id=run.id, agent_id=run.agent_id):
        ended = await leases.end_attempt(
            session, run, policy, code=code, message=message, retryable=retryable
        )
        if ended.status is RunStatus.WAITING:
            await _set_agent(session, ended, AgentStatus.WAITING, "run_retry_scheduled")
            return ended

        if ended.status is RunStatus.CANCELLED:
            await _close_task(session, ended, TaskStatus.CANCELLED, actor, str(ended.stop_reason))
            await _set_agent(session, ended, AgentStatus.IDLE, "run_cancelled")
            return ended

        await _close_task(session, ended, TaskStatus.FAILED, actor, f"Échec du run : {code}")
        # L'échec est entièrement traité ici : l'agent passe par ``error``, puis redevient libre.
        await _set_agent(session, ended, AgentStatus.ERROR, "run_failed")
        await _set_agent(session, ended, AgentStatus.IDLE, "run_failure_handled")
        await audit.append(
            session,
            audit.AuditEvent(
                actor=actor,
                action="run.failed",
                target=audit.AuditTarget(type="run", id=ended.id),
                version=ended.attempt,
                reason=code,
                context={"agent_id": str(ended.agent_id), "task_id": str(ended.task_id)},
                delta=audit.field_changes({"state": run.status}, {"state": ended.status}),
            ),
        )
        return ended


async def _close_task(
    session: AsyncSession, run: RunRecord, to: TaskStatus, actor: str, reason: str
) -> None:
    """Une tâche déjà bloquée par le CEO ou par une règle garde son état et son motif."""
    tasks = TaskRepository(session)
    if (await tasks.get(run.task_id)).status is not TaskStatus.IN_PROGRESS:
        return
    await tasks.change_status(
        run.task_id,
        to,
        source=TransitionSource.RUNTIME,
        actor=actor,
        reason=reason,
        run_id=run.id,
    )


async def _set_agent(
    session: AsyncSession, run: RunRecord, status: AgentStatus, reason: str
) -> None:
    # Agent supprimé : son run se clôt, son statut ne change plus (ADR-0021 §5).
    with suppress(AgentNotFoundError):
        await change_status(
            session,
            run.agent_id,
            status,
            source=StatusSource.RUN,
            reason=reason,
            correlation_id=run.correlation_id,
        )
