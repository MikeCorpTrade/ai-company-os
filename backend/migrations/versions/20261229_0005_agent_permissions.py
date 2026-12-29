"""Table agent_permissions : attributions et révocations (TS-036).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_permissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("capability", sa.String(64), nullable=False),
        sa.Column("business_unit", sa.String(64), nullable=False),
        sa.Column("granted_by", sa.String(120), nullable=False),
        sa.Column(
            "granted_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.Column("grant_reason", sa.String(500), nullable=False),
        sa.Column("revoked_by", sa.String(120), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(500), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_permissions")),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_agent_permissions_agent_id_agents"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            r"capability ~ '^[a-z]+(_[a-z]+)*\.[a-z]+(_[a-z]+)*$'",
            name=op.f("ck_agent_permissions_capability_format"),
        ),
        sa.CheckConstraint(
            "business_unit ~ '^[a-z][a-z0-9]*(-[a-z0-9]+)*$'",
            name=op.f("ck_agent_permissions_business_unit_format"),
        ),
        sa.CheckConstraint(
            r"grant_reason ~ '\S'", name=op.f("ck_agent_permissions_grant_reason_not_blank")
        ),
        sa.CheckConstraint(
            r"revoke_reason ~ '\S'", name=op.f("ck_agent_permissions_revoke_reason_not_blank")
        ),
        sa.CheckConstraint(
            "num_nulls(revoked_by, revoked_at, revoke_reason) IN (0, 3)",
            name=op.f("ck_agent_permissions_revocation_complete"),
        ),
        sa.CheckConstraint(
            "revoked_at >= granted_at", name=op.f("ck_agent_permissions_revoked_after_granted")
        ),
    )
    op.create_index("ix_agent_permissions_agent_id_id", "agent_permissions", ["agent_id", "id"])
    op.create_index(
        "uq_agent_permissions_active",
        "agent_permissions",
        ["agent_id", "capability", "business_unit"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    # Seule modification possible : révoquer une attribution active, une fois.
    op.execute(
        """
        CREATE FUNCTION agent_permissions_revoke_only() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'UPDATE' AND OLD.revoked_at IS NULL AND NEW.revoked_at IS NOT NULL
                AND (NEW.id, NEW.agent_id, NEW.capability, NEW.business_unit,
                     NEW.granted_by, NEW.granted_at, NEW.grant_reason)
                    IS NOT DISTINCT FROM
                    (OLD.id, OLD.agent_id, OLD.capability, OLD.business_unit,
                     OLD.granted_by, OLD.granted_at, OLD.grant_reason)
            THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'une permission ne peut qu''être révoquée, une seule fois'
                USING ERRCODE = 'restrict_violation';
        END
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER revoke_only BEFORE UPDATE OR DELETE ON agent_permissions
        FOR EACH ROW EXECUTE FUNCTION agent_permissions_revoke_only()
        """
    )


def downgrade() -> None:
    op.drop_table("agent_permissions")
    op.execute("DROP FUNCTION agent_permissions_revoke_only()")
