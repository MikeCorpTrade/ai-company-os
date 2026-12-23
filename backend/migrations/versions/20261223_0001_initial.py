"""Schéma initial : extension pgvector et table schema_info.

Revision ID: 0001
Revises:
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # pgvector (ADR-0002, ADR-0009) : disponible dans l'image pgvector/pgvector.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    # Table à une seule ligne : date d'initialisation de la base.
    op.create_table(
        "schema_info",
        sa.Column("id", sa.SmallInteger(), primary_key=True),
        sa.Column(
            "initialized_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("id = 1", name="single_row"),
    )
    op.execute("INSERT INTO schema_info (id) VALUES (1)")


def downgrade() -> None:
    op.drop_table("schema_info")
    op.execute("DROP EXTENSION IF EXISTS vector")
