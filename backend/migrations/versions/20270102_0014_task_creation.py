"""Création manuelle d'une tâche : priorité, échéance, livrable attendu, idempotence (US-020).

Revision ID: 0014
Revises: 0013
Create Date: 2027-01-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("priority", "due_at", "expected_deliverable", "creation_key", "creation_sha256")
_CHECKS = {
    "priority": "priority IN ('low', 'normal', 'high', 'urgent')",
    "expected_deliverable_length": (
        r"expected_deliverable ~ '\S' AND char_length(expected_deliverable) <= 2000"
    ),
    "creation_key_has_digest": "(creation_key IS NULL) = (creation_sha256 IS NULL)",
    "creation_sha256_format": "creation_sha256 ~ '^[0-9a-f]{64}$'",
}


def upgrade() -> None:
    op.add_column(
        "tasks", sa.Column("priority", sa.String(16), nullable=False, server_default="normal")
    )
    op.add_column("tasks", sa.Column("due_at", sa.DateTime(timezone=True)))
    op.add_column("tasks", sa.Column("expected_deliverable", sa.Text()))
    op.add_column("tasks", sa.Column("creation_key", sa.Uuid()))
    op.add_column("tasks", sa.Column("creation_sha256", sa.String(64)))
    for name, condition in _CHECKS.items():
        op.create_check_constraint(op.f(f"ck_tasks_{name}"), "tasks", condition)
    op.create_unique_constraint(
        op.f("uq_tasks_created_by_creation_key"), "tasks", ["created_by", "creation_key"]
    )


def downgrade() -> None:
    op.drop_constraint(op.f("uq_tasks_created_by_creation_key"), "tasks")
    for name in _CHECKS:
        op.drop_constraint(op.f(f"ck_tasks_{name}"), "tasks")
    for column in reversed(_COLUMNS):
        op.drop_column("tasks", column)
