"""Table ``task_events`` : historique des tâches, en ajout seul (TS-022, ADR-0021 §2 et §10).

Les tâches déjà présentes n'ont pas d'événement : leur passé n'est pas reconstitué.

Revision ID: 0010
Revises: 0009
Create Date: 2027-01-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TYPES = (
    "('created', 'assigned', 'cancelled', 'relaunched', 'status_changed',"
    " 'deliverable_submitted', 'deliverable_approved', 'deliverable_rejected')"
)
_STATUSES = (
    "('backlog', 'pending', 'assigned', 'in_progress', 'waiting_approval', 'blocked',"
    " 'completed', 'failed', 'cancelled')"
)
_ON_DELIVERABLE = "'deliverable_submitted', 'deliverable_approved', 'deliverable_rejected'"


def upgrade() -> None:
    op.create_table(
        "task_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("actor", sa.String(120), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("from_status", sa.String(20)),
        sa.Column("to_status", sa.String(20)),
        sa.Column("from_assignee_id", sa.Uuid()),
        sa.Column("to_assignee_id", sa.Uuid()),
        sa.Column("deliverable_id", sa.Uuid()),
        sa.Column("reason", sa.String(500)),
        sa.Column("task_version", sa.Integer(), nullable=False),
        sa.Column("relaunch_count", sa.Integer(), nullable=False),
        sa.Column("correlation_id", sa.Uuid()),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_events")),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name=op.f("fk_task_events_task_id_tasks"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["deliverable_id"],
            ["deliverables.id"],
            name=op.f("fk_task_events_deliverable_id_deliverables"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"type IN {_TYPES}", name=op.f("ck_task_events_type")),
        sa.CheckConstraint(
            "source IN ('ceo', 'agent', 'rule', 'runtime')", name=op.f("ck_task_events_source")
        ),
        sa.CheckConstraint(f"from_status IN {_STATUSES}", name=op.f("ck_task_events_from_status")),
        sa.CheckConstraint(f"to_status IN {_STATUSES}", name=op.f("ck_task_events_to_status")),
        sa.CheckConstraint(
            f"(type IN ('created', {_ON_DELIVERABLE})) = (from_status IS NULL)",
            name=op.f("ck_task_events_from_status_matches_type"),
        ),
        sa.CheckConstraint(
            f"(type IN ({_ON_DELIVERABLE})) = (to_status IS NULL)",
            name=op.f("ck_task_events_to_status_matches_type"),
        ),
        sa.CheckConstraint(
            "(to_status IS NULL) = (deliverable_id IS NOT NULL)",
            name=op.f("ck_task_events_deliverable_matches_type"),
        ),
        sa.CheckConstraint(r"reason ~ '\S'", name=op.f("ck_task_events_reason_not_blank")),
        sa.CheckConstraint("task_version >= 1", name=op.f("ck_task_events_task_version_positive")),
        sa.CheckConstraint(
            "relaunch_count >= 0", name=op.f("ck_task_events_relaunch_count_not_negative")
        ),
    )
    op.create_index(op.f("ix_task_events_task_id_id"), "task_events", ["task_id", "id"])
    op.execute(
        """
        CREATE FUNCTION task_events_append_only() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'task_events est en ajout seul'
                USING ERRCODE = 'restrict_violation';
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER append_only BEFORE UPDATE OR DELETE ON task_events
        FOR EACH ROW EXECUTE FUNCTION task_events_append_only()
        """
    )
    op.execute("GRANT SELECT, INSERT ON task_events TO aicos_app")


def downgrade() -> None:
    op.drop_table("task_events")
    op.execute("DROP FUNCTION task_events_append_only()")
