"""Table ``task_runs`` : file d'exécution (TS-023, ADR-0004, ADR-0021 §3).

Le rôle applicatif ne peut modifier que l'avancement d'un run : sa tâche, son agent et sa version
d'instructions sont définitifs (migration 0012).
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from aicos.db import Base, in_enum, varchar_enum
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.model import MAX_REASON_LENGTH
from aicos.domain.runs.enums import RunPriority, RunStatus

# Run actif : il occupe son agent, qui n'en a jamais deux (ADR-0020 §3).
ACTIVE = (RunStatus.RUNNING, RunStatus.WAITING, RunStatus.BLOCKED)
OPEN = (RunStatus.QUEUED, *ACTIVE)


class TaskRun(Base):
    __tablename__ = "task_runs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    task_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("tasks.id", ondelete="RESTRICT"), index=True
    )
    agent_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("agents.id", ondelete="RESTRICT"))
    # Version active à la création du run, utilisée pendant toute son exécution.
    instruction_version_id: Mapped[UUID] = mapped_column(Uuid)
    priority: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[RunStatus] = mapped_column(
        varchar_enum(RunStatus, 16), default=RunStatus.QUEUED, server_default=text("'queued'")
    )
    # Augmente à chaque prise : avec ``worker_id``, il identifie le propriétaire (ADR-0020 §5).
    attempt: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    worker_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="RESTRICT")
    )
    correlation_id: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    # Première prise.
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Demande d'arrêt durable, lue par le worker avant chaque appel LLM et chaque outil.
    stop_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stop_requested_by: Mapped[str | None] = mapped_column(String(120))
    stop_reason: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))
    # Renouvelé à chaque heartbeat de ``worker_id`` (ADR-0020 §5).
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Échecs comptés ; ``attempt`` compte les prises.
    failures: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # Prochain essai. Absent d'un run qui attend autre chose qu'une date.
    resume_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Dernier échec, conservé même si le run a repris.
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))

    __table_args__ = (
        ForeignKeyConstraint(
            ["agent_id", "instruction_version_id"],
            ["agent_instruction_versions.agent_id", "agent_instruction_versions.id"],
            name="fk_task_runs_instruction_version",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_task_runs_open_per_task",
            "task_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running', 'waiting', 'blocked')"),
        ),
        Index(
            "uq_task_runs_active_per_agent",
            "agent_id",
            unique=True,
            postgresql_where=text("status IN ('running', 'waiting', 'blocked')"),
        ),
        Index(
            "ix_task_runs_queue",
            text("priority DESC"),
            "created_at",
            "id",
            postgresql_where=text("status = 'queued'"),
        ),
        CheckConstraint(in_enum("status", RunStatus), name="status"),
        CheckConstraint(
            f"priority BETWEEN {min(RunPriority)} AND {max(RunPriority)}", name="priority_range"
        ),
        CheckConstraint("attempt >= 0", name="attempt_not_negative"),
        CheckConstraint(
            "(attempt = 0) = (worker_id IS NULL) AND (attempt = 0) = (started_at IS NULL)",
            name="attempt_has_owner",
        ),
        CheckConstraint(
            "status IN ('queued', 'cancelled') OR attempt >= 1", name="started_has_attempt"
        ),
        CheckConstraint("status <> 'queued' OR attempt = 0", name="queued_never_started"),
        CheckConstraint(
            "(status IN ('succeeded', 'failed', 'cancelled')) = (finished_at IS NOT NULL)",
            name="finished_at_matches_status",
        ),
        CheckConstraint(
            "num_nulls(stop_requested_at, stop_requested_by, stop_reason) IN (0, 3)",
            name="stop_complete",
        ),
        # Un run à arrêter ne finit que ``cancelled``, et rien d'autre n'y mène (ADR-0021 §4).
        CheckConstraint(
            "CASE WHEN status IN ('succeeded', 'failed') THEN stop_requested_at IS NULL"
            " WHEN status = 'cancelled' THEN stop_requested_at IS NOT NULL ELSE true END",
            name="stop_matches_status",
        ),
        CheckConstraint(
            "(status = 'running') = (lease_until IS NOT NULL)", name="lease_matches_status"
        ),
        CheckConstraint("failures BETWEEN 0 AND attempt", name="failures_within_attempts"),
        CheckConstraint("resume_at IS NULL OR status = 'waiting'", name="resume_only_when_waiting"),
        CheckConstraint("status <> 'failed' OR error_code IS NOT NULL", name="failed_has_error"),
        CheckConstraint("error_code ~ '^[a-z][a-z0-9_]*$'", name="error_code_format"),
        CheckConstraint(r"stop_reason ~ '\S'", name="stop_reason_not_blank"),
    )
