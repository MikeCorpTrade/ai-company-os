"""Baux, heartbeat et reprise des runs sur PostgreSQL (TS-024, TASK-025, TASK-026, ADR-0020)."""

import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from aicos.application.run_queue import claim_next_run
from aicos.application.run_recovery import recover_expired_run, report_failure
from aicos.config import WorkerSettings
from aicos.db_role import APP_ROLE
from aicos.domain.agents import AgentRepository, AgentStatus, record_heartbeat
from aicos.domain.agents.ids import uuid7
from aicos.domain.runs import (
    LeaseLostError,
    RunPolicy,
    RunRecord,
    RunStatus,
    request_stop,
)
from aicos.domain.runs.lease import renew_leases
from aicos.domain.tasks import TaskRepository, TaskStatus
from aicos.worker.heartbeat import Heartbeat
from tests.postgres import BACKEND
from tests.test_runs import CEO, make_worker, queued, ready_agent, runs
from tests.test_tasks import events, move

pytestmark = pytest.mark.anyio

POLICY = RunPolicy()
R = RunStatus


async def started(session: AsyncSession) -> RunRecord:
    """Run pris par un worker vivant, dont l'agent travaille."""
    await queued(session, await ready_agent(session))
    run = await claim_next_run(session, await make_worker(session), POLICY.lease)
    assert run is not None
    await session.execute(text("UPDATE agents SET status = 'thinking'"))
    return run


async def expire(session: AsyncSession, seconds: float = 11) -> None:
    """Bail échu depuis ``seconds`` : horloge contrôlée, sans attente réelle."""
    await session.execute(
        text(
            "UPDATE task_runs SET lease_until = clock_timestamp() - make_interval(secs => :s)"
            " WHERE status = 'running'"
        ),
        {"s": seconds},
    )


async def come_due(session: AsyncSession) -> None:
    await session.execute(text("UPDATE task_runs SET resume_at = now() WHERE status = 'waiting'"))


async def agent_steps(session: AsyncSession) -> list[tuple[str, str]]:
    rows = await session.execute(
        text("SELECT to_status, reason FROM agent_status_events ORDER BY id")
    )
    return [(row[0], row[1]) for row in rows]


async def audited(session: AsyncSession) -> list[dict[str, Any]]:
    return list(await session.scalars(text("SELECT event FROM audit_log ORDER BY seq")))


# --- Bail (CA1, CA2)


async def test_claim_gives_a_lease_that_heartbeats_renew(session: AsyncSession) -> None:
    run = await started(session)
    assert run.worker_id is not None
    assert run.lease_until is not None
    await session.execute(
        text("UPDATE task_runs SET lease_until = clock_timestamp() + interval '1 second'")
    )

    assert await renew_leases(session, uuid7(), POLICY.lease) == 0
    assert await renew_leases(session, run.worker_id, POLICY.lease) == 1
    (stored,) = await runs(session)
    assert stored["lease_until"] >= run.lease_until

    # Un bail échu n'est pas ranimé, même avant la reprise.
    await expire(session, 1)
    assert await renew_leases(session, run.worker_id, POLICY.lease) == 0


async def test_expiry_is_detected_only_after_the_margin(session: AsyncSession) -> None:
    await started(session)
    for seconds, recovered in ((-30, False), (5, False), (11, True)):
        await expire(session, seconds)
        run = await recover_expired_run(session, uuid7(), POLICY)
        assert (run is not None) is recovered


# --- Reprise et attente (CA3, CA4)


async def test_recovered_run_waits_then_resumes_with_a_new_owner(session: AsyncSession) -> None:
    first = await started(session)
    await expire(session)
    other = await make_worker(session)

    waiting = await recover_expired_run(session, other, POLICY)

    assert waiting is not None
    assert (waiting.status, waiting.attempt, waiting.failures) == (R.WAITING, 1, 1)
    assert (waiting.error_code, waiting.lease_until) == ("lease_expired", None)
    assert await session.scalar(text("SELECT status FROM agents")) == "waiting"
    # Trop tôt : le délai protège du redémarrage en boucle.
    assert await claim_next_run(session, other, POLICY.lease) is None

    await come_due(session)
    second = await claim_next_run(session, other, POLICY.lease)
    assert second is not None
    assert (second.id, second.attempt, second.worker_id) == (first.id, 2, other)
    assert (second.failures, second.resume_at) == (1, None)
    assert (second.started_at, second.instruction_version_id) == (
        first.started_at,
        first.instruction_version_id,
    )
    # La tâche n'a démarré qu'une fois.
    started_events = [e for e in await events(session) if e["to_status"] == TaskStatus.IN_PROGRESS]
    assert len(started_events) == 1


async def test_former_owner_can_no_longer_write(session: AsyncSession) -> None:
    first = await started(session)

    async def refused(run: RunRecord) -> None:
        before = await runs(session)
        with pytest.raises(LeaseLostError):
            await report_failure(
                session, run, POLICY, code="timeout", message="Trop tard.", retryable=True
            )
        assert await runs(session) == before

    await expire(session, 1)
    await refused(first)  # échu, pas encore repris
    await expire(session)
    await recover_expired_run(session, uuid7(), POLICY)
    await refused(first)  # en attente
    await come_due(session)
    assert first.worker_id is not None
    second = await claim_next_run(session, first.worker_id, POLICY.lease)
    assert second is not None
    await refused(first)  # même worker, nouvelle tentative


def test_backoff_doubles_up_to_the_cap() -> None:
    for failures, seconds in ((1, 10), (2, 20), (3, 40), (6, 300), (1000, 300)):
        delays = [POLICY.backoff(failures).total_seconds() for _ in range(50)]
        assert seconds * 0.8 <= min(delays) <= max(delays) <= seconds
        assert len(set(delays)) > 1


# --- Échec définitif (CA5)


async def test_third_failure_ends_the_run_the_task_and_is_audited(session: AsyncSession) -> None:
    run = await started(session)
    worker_id = await make_worker(session)
    for failures in (1, 2, 3):
        await expire(session)
        ended = await recover_expired_run(session, worker_id, POLICY)
        assert ended is not None
        assert ended.failures == failures
        if failures < 3:
            await come_due(session)
            assert await claim_next_run(session, worker_id, POLICY.lease) is not None

    assert ended is not None
    assert (ended.status, ended.attempt, ended.error_code) == (R.FAILED, 3, "lease_expired")
    assert ended.error_message
    assert ended.finished_at is not None
    task = await TaskRepository(session).get(run.task_id)
    assert (task.status, task.status_reason) == (
        TaskStatus.FAILED,
        "Échec du run : lease_expired",
    )
    assert (await events(session))[-1]["run_id"] == run.id
    assert (await agent_steps(session))[-2:] == [
        ("error", "run_failed"),
        ("idle", "run_failure_handled"),
    ]
    event = (await audited(session))[-1]
    assert (event["action"], event["reason"]) == ("run.failed", "lease_expired")
    assert event["target"] == {"type": "run", "id": str(run.id)}
    assert event["context"] == {"agent_id": str(run.agent_id), "task_id": str(run.task_id)}
    assert event["changes"] == {"state": {"before": "running", "after": "failed"}}
    assert event["correlation_id"] == str(run.correlation_id)
    assert await recover_expired_run(session, worker_id, POLICY) is None


async def test_permanent_failure_is_not_retried(session: AsyncSession) -> None:
    run = await started(session)
    ended = await report_failure(
        session,
        run,
        POLICY,
        code="auth",
        message="Refus avec api_key=sk-abcdefghijklmnopqrstuvwxyz0123456789",
        retryable=False,
    )
    assert (ended.status, ended.failures) == (R.FAILED, 1)
    assert "sk-abc" not in str(ended.error_message)


@pytest.mark.parametrize(("max_failures", "steps"), [(3, ["waiting"]), (1, ["error", "idle"])])
async def test_worker_lost_before_its_first_call_leaves_an_idle_agent(
    session: AsyncSession, max_failures: int, steps: list[str]
) -> None:
    """La prise ne change pas le statut : la reprise part alors d'un agent ``idle``."""
    await started(session)
    await session.execute(text("UPDATE agents SET status = 'idle'"))
    before = len(await agent_steps(session))
    await expire(session)

    policy = replace(POLICY, max_failures=max_failures)
    assert await recover_expired_run(session, uuid7(), policy) is not None

    assert [status for status, _ in (await agent_steps(session))[before:]] == steps


async def test_failure_is_recorded_entirely_or_not_at_all(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = await started(session)
    before = await runs(session), await events(session), await agent_steps(session)

    async def broken(*_: object) -> None:
        raise RuntimeError("audit indisponible")

    monkeypatch.setattr("aicos.governance.audit.append", broken)
    savepoint = await session.begin_nested()
    with pytest.raises(RuntimeError):
        await report_failure(session, run, POLICY, code="auth", message="Refus.", retryable=False)
    await savepoint.rollback()

    assert (await runs(session), await events(session), await agent_steps(session)) == before
    assert (await TaskRepository(session).get(run.task_id)).status is TaskStatus.IN_PROGRESS


# --- Arrêt demandé, tâche bloquée, agent supprimé


async def test_stopped_run_of_a_dead_worker_is_cancelled_without_retry(
    session: AsyncSession,
) -> None:
    run = await started(session)
    await request_stop(session, run.task_id, actor=CEO, reason="Plus utile.")
    await expire(session)

    ended = await recover_expired_run(session, uuid7(), POLICY)

    assert ended is not None
    assert (ended.status, ended.failures) == (R.CANCELLED, 0)
    task = await TaskRepository(session).get(run.task_id)
    assert (task.status, task.status_reason) == (TaskStatus.CANCELLED, "Plus utile.")
    assert await session.scalar(text("SELECT status FROM agents")) == "idle"


async def test_task_blocked_by_the_ceo_keeps_its_reason(session: AsyncSession) -> None:
    run = await started(session)
    tasks = TaskRepository(session)
    await move(tasks, await tasks.get(run.task_id), TaskStatus.BLOCKED, reason="À revoir.")
    await request_stop(session, run.task_id, actor=CEO, reason="À revoir.")
    await expire(session)

    ended = await recover_expired_run(session, uuid7(), POLICY)

    assert ended is not None
    assert ended.status is R.CANCELLED
    task = await tasks.get(run.task_id)
    assert (task.status, task.status_reason) == (TaskStatus.BLOCKED, "À revoir.")


async def test_deleted_agent_does_not_prevent_the_recovery(session: AsyncSession) -> None:
    run = await started(session)
    await AgentRepository(session).soft_delete(run.agent_id, actor=CEO, reason="Fin.")
    await expire(session)
    ended = await recover_expired_run(session, uuid7(), POLICY)
    assert ended is not None
    assert ended.status is R.WAITING
    await come_due(session)
    assert await claim_next_run(session, await make_worker(session), POLICY.lease) is None


# --- Statut de l'agent et heartbeat (CA7)


async def silence(session: AsyncSession, worker_id: UUID | None) -> None:
    await session.execute(
        text("UPDATE workers SET last_heartbeat_at = now() - interval '2 hours' WHERE id = :id"),
        {"id": worker_id},
    )


async def test_agent_is_offline_when_its_own_worker_is_silent(session: AsyncSession) -> None:
    run = await started(session)
    await make_worker(session)
    agents = AgentRepository(session)
    bob = await ready_agent(session, "Bob")
    await silence(session, run.worker_id)

    assert (await agents.get(run.agent_id)).status is AgentStatus.OFFLINE
    assert (await agents.get(bob)).status is AgentStatus.IDLE
    assert [a.id for a in await agents.list(status=AgentStatus.OFFLINE)] == [run.agent_id]

    # Repris par un autre worker : en attente, plus hors ligne.
    await expire(session)
    await recover_expired_run(session, uuid7(), POLICY)
    assert (await agents.get(run.agent_id)).status is AgentStatus.WAITING


async def test_provider_failure_never_leads_to_offline(session: AsyncSession) -> None:
    run = await started(session)
    await report_failure(
        session, run, POLICY, code="unavailable", message="Fournisseur en panne.", retryable=True
    )
    assert (await AgentRepository(session).get(run.agent_id)).status is AgentStatus.WAITING
    assert "offline" not in [status for status, _ in await agent_steps(session)]


@pytest.mark.parametrize(
    ("status", "expected"), [(R.RUNNING, "waiting"), (R.WAITING, "waiting"), (R.BLOCKED, "blocked")]
)
async def test_returning_worker_finds_the_agent_status_in_its_run(
    session: AsyncSession, status: RunStatus, expected: str
) -> None:
    run = await started(session)
    if status is not R.RUNNING:
        await session.execute(
            text("UPDATE task_runs SET status = :status, lease_until = NULL"), {"status": status}
        )
    await silence(session, run.worker_id)

    await record_heartbeat(session, uuid7(), offline_after=timedelta(seconds=30))

    assert await session.scalar(text("SELECT status FROM agents")) == expected
    assert [step for step, _ in await agent_steps(session)][-2:] == ["offline", expected]


# --- Base et réglages


@pytest.mark.parametrize(
    ("change", "constraint"),
    [
        ("lease_until = NULL", "lease_matches_status"),
        ("failures = 2", "failures_within_attempts"),
        ("resume_at = now()", "resume_only_when_waiting"),
        ("status = 'failed', lease_until = NULL, finished_at = now()", "failed_has_error"),
        ("error_code = 'Texte libre'", "error_code_format"),
    ],
)
async def test_database_refuses_incoherent_runs(
    session: AsyncSession, change: str, constraint: str
) -> None:
    await started(session)
    with pytest.raises(IntegrityError, match=constraint):
        await session.execute(text(f"UPDATE task_runs SET {change}"))  # noqa: S608


@pytest.mark.parametrize(
    "options",
    [
        {"run_lease_seconds": 30},
        {"run_backoff_max_seconds": 5},
        {"run_max_failures": 0},
    ],
)
def test_incoherent_settings_prevent_startup(options: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        WorkerSettings(database_url="postgresql://u:p@localhost/x", **options)


# --- Concurrence et arrêt brutal (CA3, CA6)


@asynccontextmanager
async def transaction(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine) as session, session.begin():
        await session.execute(text(f"SET LOCAL ROLE {APP_ROLE}"))
        yield session


async def prepare(engine: AsyncEngine) -> RunRecord:
    async with AsyncSession(engine) as session, session.begin():
        return await started(session)


async def test_workers_recover_an_expired_run_once(committing_engine: AsyncEngine) -> None:
    await prepare(committing_engine)
    async with AsyncSession(committing_engine) as session, session.begin():
        await expire(session)

    async def recover() -> RunRecord | None:
        async with transaction(committing_engine) as session:
            return await recover_expired_run(session, uuid7(), POLICY)

    results = await asyncio.gather(*(recover() for _ in range(8)))

    assert len([run for run in results if run]) == 1
    async with AsyncSession(committing_engine) as session, session.begin():
        assert [run["failures"] for run in await runs(session)] == [1]
        await come_due(session)
        workers = [await make_worker(session) for _ in range(8)]

    async def claim(worker_id: UUID) -> RunRecord | None:
        async with transaction(committing_engine) as session:
            return await claim_next_run(session, worker_id, POLICY.lease)

    claimed = [run for run in await asyncio.gather(*map(claim, workers)) if run]
    assert [run.attempt for run in claimed] == [2]


async def test_late_result_and_recovery_never_both_count(committing_engine: AsyncEngine) -> None:
    """Le propriétaire écrit pendant que son bail expire : la reprise saute le run tenu."""
    run = await prepare(committing_engine)
    async with transaction(committing_engine) as owner:
        await report_failure(owner, run, POLICY, code="timeout", message="Délai.", retryable=True)
        async with transaction(committing_engine) as other:
            no_margin = replace(POLICY, margin=timedelta(hours=-1))
            recovered = recover_expired_run(other, uuid7(), no_margin)
            assert await asyncio.wait_for(recovered, timeout=5) is None
    async with AsyncSession(committing_engine) as session:
        assert [(r["failures"], r["error_code"]) for r in await runs(session)] == [(1, "timeout")]


WORKER = """
import asyncio, sys, time
from datetime import timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from aicos.application.run_queue import claim_next_run
from aicos.db import create_engine
from aicos.domain.runs import RunPolicy
from aicos.worker.heartbeat import Heartbeat

url = sys.stdin.readline().strip()
policy = RunPolicy(lease=timedelta(seconds=2), margin=timedelta(0))
heartbeat = Heartbeat(url, interval_seconds=0.5, offline_after_seconds=1, policy=policy)
heartbeat.start()

async def main():
    engine = create_engine(url, pooled=False)
    run = None
    while run is None:
        await asyncio.sleep(0.1)
        try:
            async with AsyncSession(engine) as session, session.begin():
                run = await claim_next_run(session, heartbeat.worker_id, policy.lease)
        except Exception:
            pass  # premier heartbeat pas encore enregistré
    print(heartbeat.worker_id, flush=True)
    await engine.dispose()

asyncio.run(main())
time.sleep(60)
"""


async def poll(engine: AsyncEngine, status: RunStatus) -> dict[str, Any]:
    for _ in range(300):
        async with AsyncSession(engine) as session:
            (run,) = await runs(session)
        if run["status"] == status:
            return run
        await asyncio.sleep(0.05)
    raise AssertionError(f"run jamais {status} : {run}")


async def test_kill_9_then_another_worker_resumes_the_run(
    committing_engine: AsyncEngine, app_url: str
) -> None:
    async with AsyncSession(committing_engine) as session, session.begin():
        await queued(session, await ready_agent(session))

    process = subprocess.Popen(  # noqa: S603 : commande fixe
        [sys.executable, "-c", WORKER],
        cwd=BACKEND,
        env={**os.environ},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdin is not None
        assert process.stdout is not None
        process.stdin.write(app_url + "\n")
        process.stdin.flush()
        line = await asyncio.wait_for(asyncio.to_thread(process.stdout.readline), timeout=30)
        dead_worker = UUID(line.strip())
        # Plus long que le bail : le heartbeat le renouvelle vraiment.
        await asyncio.sleep(3)
        alive = await poll(committing_engine, R.RUNNING)
        assert (alive["worker_id"], alive["attempt"]) == (dead_worker, 1)
    finally:
        process.kill()  # SIGKILL
        process.wait()

    policy = RunPolicy(
        lease=timedelta(seconds=2), margin=timedelta(0), backoff_base=timedelta(milliseconds=100)
    )
    heartbeat = Heartbeat(app_url, interval_seconds=0.5, offline_after_seconds=1, policy=policy)
    heartbeat.start()
    try:
        waiting = await poll(committing_engine, R.WAITING)
        assert (waiting["failures"], waiting["error_code"]) == (1, "lease_expired")
        await asyncio.sleep(0.2)
        async with transaction(committing_engine) as session:
            resumed = await claim_next_run(session, heartbeat.worker_id, policy.lease)
        assert resumed is not None
        assert (resumed.attempt, resumed.worker_id) == (2, heartbeat.worker_id)
    finally:
        heartbeat.stop()

    async with AsyncSession(committing_engine) as session:
        history = [event["to_status"] for event in await events(session)]
    assert history.count(TaskStatus.IN_PROGRESS) == 1
