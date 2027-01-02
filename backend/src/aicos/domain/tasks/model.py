"""Tables ``business_units``, ``tasks``, ``deliverables`` (TS-021) et ``task_events`` (TS-022)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from aicos.db import Base, in_enum, varchar_enum
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.model import (
    BUSINESS_UNIT_PATTERN,
    MAX_BUSINESS_UNIT_LENGTH,
    MAX_REASON_LENGTH,
)
from aicos.domain.tasks.enums import (
    DeliverableKind,
    ReviewStatus,
    TaskEventType,
    TaskPriority,
    TaskStatus,
    TransitionSource,
)

# Direction centrale (ADR-0002) : aucune tâche n'est « sans Business Unit ».
HQ = "hq"

MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 10_000
MAX_EXPECTED_DELIVERABLE_LENGTH = 2_000
MAX_SUMMARY_LENGTH = 2_000
MAX_REFERENCE_LENGTH = 500
# Chemin interne relatif ou adresse https sans identifiants : ni ``javascript:``, ni ``..``.
REFERENCE_PATTERN = r"^(https://[^\s/@]+(/[^\s]*)?|[A-Za-z0-9_-]+([./][A-Za-z0-9_-]+)*)$"


class BusinessUnit(Base):
    """Minimale : le code sert aussi de périmètre aux permissions des agents."""

    __tablename__ = "business_units"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    code: Mapped[str] = mapped_column(String(MAX_BUSINESS_UNIT_LENGTH), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (CheckConstraint(f"code ~ '{BUSINESS_UNIT_PATTERN}'", name="code_format"),)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    business_unit_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("business_units.id", ondelete="RESTRICT"), index=True
    )
    title: Mapped[str] = mapped_column(String(MAX_TITLE_LENGTH))
    description: Mapped[str | None] = mapped_column(Text)
    expected_deliverable: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[TaskPriority] = mapped_column(
        varchar_enum(TaskPriority, 16),
        default=TaskPriority.NORMAL,
        server_default=text("'normal'"),
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assignee_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("agents.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[TaskStatus] = mapped_column(
        varchar_enum(TaskStatus, 20),
        default=TaskStatus.BACKLOG,
        server_default=text("'backlog'"),
        index=True,
    )
    # Dernière transition. L'historique complet est dans ``task_events`` (TS-022).
    status_changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    status_changed_by: Mapped[str] = mapped_column(String(120))
    status_source: Mapped[TransitionSource] = mapped_column(varchar_enum(TransitionSource, 16))
    status_reason: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))
    # Relances après un échec, par le CEO ou un agent. Distinct des tentatives d'un run (ADR-0020).
    relaunch_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Idempotence de la création (US-020) : clé de l'appelant et empreinte de sa demande.
    creation_key: Mapped[UUID | None] = mapped_column(Uuid)
    creation_sha256: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (
        UniqueConstraint("created_by", "creation_key", name="uq_tasks_created_by_creation_key"),
        CheckConstraint(in_enum("priority", TaskPriority), name="priority"),
        CheckConstraint(
            r"expected_deliverable ~ '\S' AND char_length(expected_deliverable)"
            f" <= {MAX_EXPECTED_DELIVERABLE_LENGTH}",
            name="expected_deliverable_length",
        ),
        CheckConstraint(
            "(creation_key IS NULL) = (creation_sha256 IS NULL)", name="creation_key_has_digest"
        ),
        CheckConstraint("creation_sha256 ~ '^[0-9a-f]{64}$'", name="creation_sha256_format"),
        CheckConstraint(r"title ~ '\S'", name="title_not_blank"),
        CheckConstraint(
            rf"description ~ '\S' AND char_length(description) <= {MAX_DESCRIPTION_LENGTH}",
            name="description_length",
        ),
        CheckConstraint(in_enum("status", TaskStatus), name="status"),
        CheckConstraint(in_enum("status_source", TransitionSource), name="status_source"),
        CheckConstraint(r"status_reason ~ '\S'", name="status_reason_not_blank"),
        CheckConstraint(
            "status NOT IN ('blocked', 'failed', 'cancelled') OR status_reason IS NOT NULL",
            name="stop_has_reason",
        ),
        # Une tâche annulée garde son agent, si elle en avait un.
        CheckConstraint(
            "status = 'cancelled' OR (status IN ('backlog', 'pending')) = (assignee_id IS NULL)",
            name="assignee_matches_status",
        ),
        CheckConstraint("relaunch_count >= 0", name="relaunch_count_not_negative"),
        CheckConstraint("version >= 1", name="version_positive"),
    )


class Deliverable(Base):
    """Résultat déposé par un agent. Aucune donnée libre : les métadonnées sont les colonnes."""

    __tablename__ = "deliverables"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    task_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("tasks.id", ondelete="RESTRICT"))
    # Numéro dans la tâche : un livrable rejeté reste, le suivant prend le numéro d'après.
    number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[DeliverableKind] = mapped_column(varchar_enum(DeliverableKind, 16))
    summary: Mapped[str] = mapped_column(Text)
    reference: Mapped[str | None] = mapped_column(String(MAX_REFERENCE_LENGTH))
    produced_by: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("agents.id", ondelete="RESTRICT"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    review_status: Mapped[ReviewStatus] = mapped_column(
        varchar_enum(ReviewStatus, 16),
        default=ReviewStatus.SUBMITTED,
        server_default=text("'submitted'"),
    )
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_comment: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))

    __table_args__ = (
        UniqueConstraint("task_id", "number"),
        # Un seul livrable à la fois attend une décision.
        Index(
            "uq_deliverables_submitted",
            "task_id",
            unique=True,
            postgresql_where=text("review_status = 'submitted'"),
        ),
        CheckConstraint("number >= 1", name="number_positive"),
        CheckConstraint(in_enum("kind", DeliverableKind), name="kind"),
        CheckConstraint(
            rf"summary ~ '\S' AND char_length(summary) <= {MAX_SUMMARY_LENGTH}",
            name="summary_length",
        ),
        CheckConstraint(f"reference ~ '{REFERENCE_PATTERN}'", name="reference_format"),
        CheckConstraint(
            "(kind = 'document') = (reference IS NOT NULL)", name="document_has_reference"
        ),
        CheckConstraint(in_enum("review_status", ReviewStatus), name="review_status"),
        CheckConstraint(
            "num_nulls(reviewed_by, reviewed_at)"
            " = CASE WHEN review_status = 'submitted' THEN 2 ELSE 0 END",
            name="review_complete",
        ),
        CheckConstraint(
            "review_status <> 'rejected' OR review_comment IS NOT NULL",
            name="rejection_has_comment",
        ),
        CheckConstraint(r"review_comment ~ '\S'", name="review_comment_not_blank"),
    )


class TaskEvent(Base):
    """Historique des tâches, en ajout seul : un trigger (migration 0010) refuse le reste.

    Identifiants, états et motif masqué : ni titre, ni description, ni contenu de livrable.
    """

    __tablename__ = "task_events"

    # Attribué sous le verrou de la tâche : il donne l'ordre exact de ses événements.
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    task_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("tasks.id", ondelete="RESTRICT"))
    type: Mapped[TaskEventType] = mapped_column(varchar_enum(TaskEventType, 32))
    actor: Mapped[str] = mapped_column(String(120))
    source: Mapped[TransitionSource] = mapped_column(varchar_enum(TransitionSource, 16))
    from_status: Mapped[TaskStatus | None] = mapped_column(varchar_enum(TaskStatus, 20))
    to_status: Mapped[TaskStatus | None] = mapped_column(varchar_enum(TaskStatus, 20))
    # Sans clé étrangère : elle verrouillerait l'agent après la tâche, à l'envers de l'ADR-0021 §9.
    from_assignee_id: Mapped[UUID | None] = mapped_column(Uuid)
    to_assignee_id: Mapped[UUID | None] = mapped_column(Uuid)
    deliverable_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("deliverables.id", ondelete="RESTRICT")
    )
    # Run à l'origine de la mutation, quand elle vient du moteur (TS-023).
    run_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("task_runs.id", ondelete="RESTRICT")
    )
    reason: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))
    # État de la tâche après la mutation.
    task_version: Mapped[int] = mapped_column(Integer)
    relaunch_count: Mapped[int] = mapped_column(Integer)
    correlation_id: Mapped[UUID | None] = mapped_column(Uuid)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )

    __table_args__ = (
        Index("ix_task_events_task_id_id", "task_id", "id"),
        CheckConstraint(in_enum("type", TaskEventType), name="type"),
        CheckConstraint(in_enum("source", TransitionSource), name="source"),
        CheckConstraint(in_enum("from_status", TaskStatus), name="from_status"),
        CheckConstraint(in_enum("to_status", TaskStatus), name="to_status"),
        CheckConstraint(
            "(type IN ('created', 'deliverable_submitted', 'deliverable_approved',"
            " 'deliverable_rejected')) = (from_status IS NULL)",
            name="from_status_matches_type",
        ),
        CheckConstraint(
            "(type IN ('deliverable_submitted', 'deliverable_approved', 'deliverable_rejected'))"
            " = (to_status IS NULL)",
            name="to_status_matches_type",
        ),
        CheckConstraint(
            "(to_status IS NULL) = (deliverable_id IS NOT NULL)", name="deliverable_matches_type"
        ),
        CheckConstraint(r"reason ~ '\S'", name="reason_not_blank"),
        CheckConstraint("task_version >= 1", name="task_version_positive"),
        CheckConstraint("relaunch_count >= 0", name="relaunch_count_not_negative"),
    )
