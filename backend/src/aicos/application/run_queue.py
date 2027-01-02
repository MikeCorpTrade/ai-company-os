"""Prise d'un run par un worker (TS-023, ADR-0021 §3) : le run passe à ``running`` et sa tâche à
``in_progress`` dans la même transaction."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.runs import RunRecord
from aicos.domain.runs import queue as runs
from aicos.domain.tasks import TaskRepository, TaskStatus, TransitionSource
from aicos.logs import correlation_context


async def claim_next_run(session: AsyncSession, worker_id: UUID) -> RunRecord | None:
    """Prend le premier run disponible : priorité décroissante, puis ordre d'arrivée.

    ``None`` si aucun run n'est disponible. L'appelant valide la transaction avant d'exécuter le
    run. Le worker ne l'appelle pas encore : sans boucle d'agent (TS-040), un run pris ne ferait
    rien.
    """
    run = await runs.claim_next(session, worker_id)
    if run is None:
        return None
    with correlation_context(run.correlation_id, run_id=run.id, agent_id=run.agent_id):
        await TaskRepository(session).change_status(
            run.task_id,
            TaskStatus.IN_PROGRESS,
            source=TransitionSource.RUNTIME,
            actor=f"worker:{worker_id}",
            run_id=run.id,
        )
    return run
