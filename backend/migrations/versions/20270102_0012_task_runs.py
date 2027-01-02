"""Table ``task_runs`` : file d'exécution (TS-023, ADR-0021 §3), et run des événements de tâche.

Les tâches déjà assignées n'obtiennent pas de run : il faudra les réassigner.

Revision ID: 0012
Revises: 0011
Create Date: 2027-01-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CHECKS = {
    "status": (
        "status IN ('queued', 'running', 'waiting', 'blocked', 'succeeded', 'failed', 'cancelled')"
    ),
    "priority_range": "priority BETWEEN 0 AND 3",
    "attempt_not_negative": "attempt >= 0",
    "attempt_has_owner": (
        "(attempt = 0) = (worker_id IS NULL) AND (attempt = 0) = (started_at IS NULL)"
    ),
    "started_has_attempt": "status IN ('queued', 'cancelled') OR attempt >= 1",
    "queued_never_started": "status <> 'queued' OR attempt = 0",
    "finished_at_matches_status": (
        "(status IN ('succeeded', 'failed', 'cancelled')) = (finished_at IS NOT NULL)"
    ),
    "stop_complete": "num_nulls(stop_requested_at, stop_requested_by, stop_reason) IN (0, 3)",
    "stop_matches_status": (
        "CASE WHEN status IN ('succeeded', 'failed') THEN stop_requested_at IS NULL"
        " WHEN status = 'cancelled' THEN stop_requested_at IS NOT NULL ELSE true END"
    ),
    "stop_reason_not_blank": r"stop_reason ~ '\S'",
}


def upgrade() -> None:
    op.create_table(
        "task_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("instruction_version_id", sa.Uuid(), nullable=False),
        sa.Column("priority", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default=sa.text("'queued'")),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("worker_id", sa.Uuid()),
        sa.Column("correlation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("stop_requested_at", sa.DateTime(timezone=True)),
        sa.Column("stop_requested_by", sa.String(120)),
        sa.Column("stop_reason", sa.String(500)),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_runs")),
        sa.ForeignKeyConstraint(
            ["task_id"], ["tasks.id"], name=op.f("fk_task_runs_task_id_tasks"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_task_runs_agent_id_agents"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["worker_id"],
            ["workers.id"],
            name=op.f("fk_task_runs_worker_id_workers"),
            ondelete="RESTRICT",
        ),
        # La version épinglée appartient forcément à l'agent du run.
        sa.ForeignKeyConstraint(
            ["agent_id", "instruction_version_id"],
            ["agent_instruction_versions.agent_id", "agent_instruction_versions.id"],
            name=op.f("fk_task_runs_instruction_version"),
            ondelete="RESTRICT",
        ),
        *(
            sa.CheckConstraint(condition, name=op.f(f"ck_task_runs_{name}"))
            for name, condition in _CHECKS.items()
        ),
    )
    op.create_index(op.f("ix_task_runs_task_id"), "task_runs", ["task_id"])
    op.create_index(
        "uq_task_runs_open_per_task",
        "task_runs",
        ["task_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running', 'waiting', 'blocked')"),
    )
    op.create_index(
        "uq_task_runs_active_per_agent",
        "task_runs",
        ["agent_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('running', 'waiting', 'blocked')"),
    )
    op.create_index(
        "ix_task_runs_queue",
        "task_runs",
        [sa.text("priority DESC"), "created_at", "id"],
        postgresql_where=sa.text("status = 'queued'"),
    )
    # Tâche, agent, version épinglée et priorité ne changent plus après la création.
    op.execute("GRANT SELECT, INSERT ON task_runs TO aicos_app")
    op.execute(
        "GRANT UPDATE (status, attempt, worker_id, started_at, finished_at, stop_requested_at,"
        " stop_requested_by, stop_reason) ON task_runs TO aicos_app"
    )

    op.add_column("task_events", sa.Column("run_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_task_events_run_id_task_runs"),
        "task_events",
        "task_runs",
        ["run_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_column("task_events", "run_id")
    op.drop_table("task_runs")
