"""Table agent_instruction_versions et référence active sur agents (TS-035).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ACTIVE_FK = "fk_agents_active_instruction_version"


def upgrade() -> None:
    op.create_table(
        "agent_instruction_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("author", sa.String(120), nullable=False),
        sa.Column("comment", sa.String(500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_instruction_versions")),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_agent_instruction_versions_agent_id_agents"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "agent_id", "number", name=op.f("uq_agent_instruction_versions_agent_id_number")
        ),
        sa.UniqueConstraint(
            "agent_id", "id", name=op.f("uq_agent_instruction_versions_agent_id_id")
        ),
        sa.CheckConstraint(
            "number >= 1", name=op.f("ck_agent_instruction_versions_number_positive")
        ),
        sa.CheckConstraint(
            r"content ~ '\S' AND char_length(content) <= 50000",
            name=op.f("ck_agent_instruction_versions_content_length"),
        ),
        sa.CheckConstraint(
            "content_sha256 ~ '^[0-9a-f]{64}$'",
            name=op.f("ck_agent_instruction_versions_content_sha256_format"),
        ),
    )
    op.execute(
        """
        CREATE FUNCTION agent_instruction_versions_immutable() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'une version d''instructions est immuable'
                USING ERRCODE = 'restrict_violation';
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON agent_instruction_versions
        FOR EACH ROW EXECUTE FUNCTION agent_instruction_versions_immutable()
        """
    )
    op.add_column("agents", sa.Column("active_instruction_version_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        _ACTIVE_FK,
        "agents",
        "agent_instruction_versions",
        ["id", "active_instruction_version_id"],
        ["agent_id", "id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(_ACTIVE_FK, "agents", type_="foreignkey")
    op.drop_column("agents", "active_instruction_version_id")
    op.drop_table("agent_instruction_versions")
    op.execute("DROP FUNCTION agent_instruction_versions_immutable()")
