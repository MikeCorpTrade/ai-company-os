"""Baux, échecs et reprise des runs (TS-024, ADR-0020 §5 et §6).

Revision ID: 0013
Revises: 0012
Create Date: 2027-01-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("lease_until", "failures", "resume_at", "error_code", "error_message")
_CHECKS = {
    "lease_matches_status": "(status = 'running') = (lease_until IS NOT NULL)",
    "failures_within_attempts": "failures BETWEEN 0 AND attempt",
    "resume_only_when_waiting": "resume_at IS NULL OR status = 'waiting'",
    "failed_has_error": "status <> 'failed' OR error_code IS NOT NULL",
    "error_code_format": "error_code ~ '^[a-z][a-z0-9_]*$'",
}


def upgrade() -> None:
    op.add_column("task_runs", sa.Column("lease_until", sa.DateTime(timezone=True)))
    op.add_column(
        "task_runs", sa.Column("failures", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("task_runs", sa.Column("resume_at", sa.DateTime(timezone=True)))
    op.add_column("task_runs", sa.Column("error_code", sa.String(64)))
    op.add_column("task_runs", sa.Column("error_message", sa.String(500)))
    # Un run déjà pris sans bail sera repris aussitôt ; un échec sans code en reçoit un.
    op.execute("UPDATE task_runs SET lease_until = now() WHERE status = 'running'")
    op.execute("UPDATE task_runs SET error_code = 'unknown' WHERE status = 'failed'")
    for name, condition in _CHECKS.items():
        op.create_check_constraint(op.f(f"ck_task_runs_{name}"), "task_runs", condition)
    op.execute(
        "GRANT UPDATE (lease_until, failures, resume_at, error_code, error_message)"
        " ON task_runs TO aicos_app"
    )


def downgrade() -> None:
    for name in _CHECKS:
        op.drop_constraint(op.f(f"ck_task_runs_{name}"), "task_runs")
    for column in reversed(_COLUMNS):
        op.drop_column("task_runs", column)
