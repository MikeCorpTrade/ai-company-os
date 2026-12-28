"""Table agents (TS-028).

Les valeurs des énumérations et les formats sont écrits en dur : une migration publiée ne doit pas
changer quand le code évolue. tests/test_agent_migrations.py vérifie l'accord avec le modèle.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agents",
        # UUID v7 généré par l'application : pas de valeur par défaut en base.
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("job_title", sa.String(120), nullable=False),
        sa.Column("department", sa.String(64), nullable=True),
        sa.Column("level", sa.String(20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "responsibilities",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "objectives",
            postgresql.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("avatar", sa.String(255), nullable=True),
        sa.Column("supervisor_id", sa.Uuid(), nullable=True),
        # Clé étrangère ajoutée avec agent_model_configs (TS-037).
        sa.Column("model_config_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default=sa.text("'offline'")),
        sa.Column("version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agents")),
        sa.ForeignKeyConstraint(
            ["supervisor_id"],
            ["agents.id"],
            name=op.f("fk_agents_supervisor_id_agents"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(r"name ~ '\S'", name=op.f("ck_agents_name_not_blank")),
        sa.CheckConstraint(r"job_title ~ '\S'", name=op.f("ck_agents_job_title_not_blank")),
        sa.CheckConstraint(
            "department ~ '^[a-z][a-z0-9]*(-[a-z0-9]+)*$'",
            name=op.f("ck_agents_department_format"),
        ),
        sa.CheckConstraint(
            "level IN ('executive', 'lead', 'specialist')", name=op.f("ck_agents_level")
        ),
        sa.CheckConstraint(
            r"description ~ '\S' AND char_length(description) <= 2000",
            name=op.f("ck_agents_description_length"),
        ),
        sa.CheckConstraint(
            "avatar ~ '^[A-Za-z0-9_-]+([./][A-Za-z0-9_-]+)*$'",
            name=op.f("ck_agents_avatar_internal"),
        ),
        sa.CheckConstraint("supervisor_id <> id", name=op.f("ck_agents_supervisor_not_self")),
        sa.CheckConstraint(
            "status IN ('idle', 'thinking', 'working', 'waiting', 'blocked', 'error', 'offline')",
            name=op.f("ck_agents_status"),
        ),
        sa.CheckConstraint("version >= 1", name=op.f("ck_agents_version_positive")),
        sa.CheckConstraint(
            "deleted_at >= created_at", name=op.f("ck_agents_deleted_after_created")
        ),
    )
    op.create_index(op.f("ix_agents_status"), "agents", ["status"])
    op.create_index(op.f("ix_agents_supervisor_id"), "agents", ["supervisor_id"])
    op.create_index(op.f("ix_agents_deleted_at"), "agents", ["deleted_at"])
    op.create_index(
        "uq_agents_lower_name_active",
        "agents",
        [sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    # Les index et contraintes disparaissent avec la table.
    op.drop_table("agents")
