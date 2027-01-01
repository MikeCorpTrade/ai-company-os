"""Tables business_units, tasks et deliverables (TS-021).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "business_units",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_units")),
        sa.UniqueConstraint("code", name=op.f("uq_business_units_code")),
        sa.CheckConstraint(
            "code ~ '^[a-z][a-z0-9]*(-[a-z0-9]+)*$'", name=op.f("ck_business_units_code_format")
        ),
    )
    # La direction centrale (ADR-0002) et les codes des permissions existantes, même révoquées.
    op.execute(
        "INSERT INTO business_units (id, code) SELECT gen_random_uuid(), code FROM"
        " (SELECT 'hq' AS code UNION SELECT business_unit FROM agent_permissions) AS codes"
    )

    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_unit_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("assignee_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'backlog'")),
        sa.Column(
            "status_changed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("status_changed_by", sa.String(120), nullable=False),
        sa.Column("status_source", sa.String(16), nullable=False),
        sa.Column("status_reason", sa.String(500), nullable=True),
        sa.Column("relaunch_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tasks")),
        sa.ForeignKeyConstraint(
            ["business_unit_id"],
            ["business_units.id"],
            name=op.f("fk_tasks_business_unit_id_business_units"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["assignee_id"],
            ["agents.id"],
            name=op.f("fk_tasks_assignee_id_agents"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(r"title ~ '\S'", name=op.f("ck_tasks_title_not_blank")),
        sa.CheckConstraint(
            r"description ~ '\S' AND char_length(description) <= 10000",
            name=op.f("ck_tasks_description_length"),
        ),
        sa.CheckConstraint(
            "status IN ('backlog', 'pending', 'assigned', 'in_progress', 'waiting_approval',"
            " 'blocked', 'completed', 'failed', 'cancelled')",
            name=op.f("ck_tasks_status"),
        ),
        sa.CheckConstraint(
            "status_source IN ('ceo', 'agent', 'rule', 'runtime')",
            name=op.f("ck_tasks_status_source"),
        ),
        sa.CheckConstraint(r"status_reason ~ '\S'", name=op.f("ck_tasks_status_reason_not_blank")),
        sa.CheckConstraint(
            "status NOT IN ('blocked', 'failed', 'cancelled') OR status_reason IS NOT NULL",
            name=op.f("ck_tasks_stop_has_reason"),
        ),
        sa.CheckConstraint(
            "status = 'cancelled' OR (status IN ('backlog', 'pending')) = (assignee_id IS NULL)",
            name=op.f("ck_tasks_assignee_matches_status"),
        ),
        sa.CheckConstraint(
            "relaunch_count >= 0", name=op.f("ck_tasks_relaunch_count_not_negative")
        ),
        sa.CheckConstraint("version >= 1", name=op.f("ck_tasks_version_positive")),
    )
    for column in ("business_unit_id", "assignee_id", "status"):
        op.create_index(op.f(f"ix_tasks_{column}"), "tasks", [column])

    op.create_table(
        "deliverables",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("reference", sa.String(500), nullable=True),
        sa.Column("produced_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.Column(
            "review_status", sa.String(16), nullable=False, server_default=sa.text("'submitted'")
        ),
        sa.Column("reviewed_by", sa.String(120), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_comment", sa.String(500), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deliverables")),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["tasks.id"],
            name=op.f("fk_deliverables_task_id_tasks"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["produced_by"],
            ["agents.id"],
            name=op.f("fk_deliverables_produced_by_agents"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("task_id", "number", name=op.f("uq_deliverables_task_id")),
        sa.CheckConstraint("number >= 1", name=op.f("ck_deliverables_number_positive")),
        sa.CheckConstraint("kind IN ('result', 'document')", name=op.f("ck_deliverables_kind")),
        sa.CheckConstraint(
            r"summary ~ '\S' AND char_length(summary) <= 2000",
            name=op.f("ck_deliverables_summary_length"),
        ),
        sa.CheckConstraint(
            r"reference ~ '^(https://[^\s/@]+(/[^\s]*)?|[A-Za-z0-9_-]+([./][A-Za-z0-9_-]+)*)$'",
            name=op.f("ck_deliverables_reference_format"),
        ),
        sa.CheckConstraint(
            "(kind = 'document') = (reference IS NOT NULL)",
            name=op.f("ck_deliverables_document_has_reference"),
        ),
        sa.CheckConstraint(
            "review_status IN ('submitted', 'approved', 'rejected')",
            name=op.f("ck_deliverables_review_status"),
        ),
        sa.CheckConstraint(
            "num_nulls(reviewed_by, reviewed_at)"
            " = CASE WHEN review_status = 'submitted' THEN 2 ELSE 0 END",
            name=op.f("ck_deliverables_review_complete"),
        ),
        sa.CheckConstraint(
            "review_status <> 'rejected' OR review_comment IS NOT NULL",
            name=op.f("ck_deliverables_rejection_has_comment"),
        ),
        sa.CheckConstraint(
            r"review_comment ~ '\S'", name=op.f("ck_deliverables_review_comment_not_blank")
        ),
    )
    op.create_index(op.f("ix_deliverables_produced_by"), "deliverables", ["produced_by"])
    op.create_index(
        "uq_deliverables_submitted",
        "deliverables",
        ["task_id"],
        unique=True,
        postgresql_where=sa.text("review_status = 'submitted'"),
    )


def downgrade() -> None:
    for table in ("deliverables", "tasks", "business_units"):
        op.drop_table(table)
