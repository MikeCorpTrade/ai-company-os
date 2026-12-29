"""Tables workers et agent_status_events (TS-020, ADR-0020).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATUSES = "('idle', 'thinking', 'working', 'waiting', 'blocked', 'error', 'offline')"


def upgrade() -> None:
    op.create_table(
        "workers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("offline_after", sa.Interval(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workers")),
        sa.CheckConstraint(
            "offline_after > '00:00:00'::interval", name=op.f("ck_workers_offline_after_positive")
        ),
    )
    op.create_table(
        "agent_status_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("from_status", sa.String(16), nullable=False),
        sa.Column("to_status", sa.String(16), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("reason", sa.String(64), nullable=False),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_status_events")),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_agent_status_events_agent_id_agents"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"from_status IN {_STATUSES}", name=op.f("ck_agent_status_events_from_status")
        ),
        sa.CheckConstraint(
            f"to_status IN {_STATUSES}", name=op.f("ck_agent_status_events_to_status")
        ),
        sa.CheckConstraint(
            "from_status <> to_status", name=op.f("ck_agent_status_events_status_changes")
        ),
        sa.CheckConstraint(
            "source IN ('heartbeat', 'run')", name=op.f("ck_agent_status_events_source")
        ),
        sa.CheckConstraint(
            "reason ~ '^[a-z][a-z0-9_]*$'", name=op.f("ck_agent_status_events_reason_code")
        ),
    )
    op.create_index(
        op.f("ix_agent_status_events_agent_id_id"), "agent_status_events", ["agent_id", "id"]
    )
    op.execute(
        """
        CREATE FUNCTION agent_status_events_append_only() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'agent_status_events est en ajout seul'
                USING ERRCODE = 'restrict_violation';
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER append_only BEFORE UPDATE OR DELETE ON agent_status_events
        FOR EACH ROW EXECUTE FUNCTION agent_status_events_append_only()
        """
    )


def downgrade() -> None:
    op.drop_table("agent_status_events")
    op.execute("DROP FUNCTION agent_status_events_append_only()")
    op.drop_table("workers")
    # Sans heartbeat, plus rien ne justifie un autre statut.
    op.execute("UPDATE agents SET status = 'offline' WHERE status <> 'offline'")
