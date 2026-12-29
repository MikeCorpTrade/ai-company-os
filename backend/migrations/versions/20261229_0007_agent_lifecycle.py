"""Désactivation et suppression tracée des agents (TS-034).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ACTOR = sa.String(120)
_REASON = sa.String(500)


def upgrade() -> None:
    op.add_column("agents", sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("agents", sa.Column("disabled_by", _ACTOR, nullable=True))
    op.add_column("agents", sa.Column("disabled_reason", _REASON, nullable=True))
    op.add_column("agents", sa.Column("deleted_by", _ACTOR, nullable=True))
    op.add_column("agents", sa.Column("deleted_reason", _REASON, nullable=True))
    # Aucune route ne supprimait d'agent avant cette version : ne concerne qu'une écriture directe.
    op.execute(
        "UPDATE agents SET deleted_by = 'inconnu', deleted_reason = 'Antérieure à TS-034'"
        " WHERE deleted_at IS NOT NULL"
    )
    op.create_check_constraint(
        op.f("ck_agents_deletion_complete"),
        "agents",
        "num_nulls(deleted_at, deleted_by, deleted_reason) IN (0, 3)",
    )
    op.create_check_constraint(
        op.f("ck_agents_disabling_complete"),
        "agents",
        "num_nulls(disabled_at, disabled_by, disabled_reason) IN (0, 3)",
    )


def downgrade() -> None:
    # Un agent désactivé redeviendrait actif sans que personne l'ait décidé.
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM agents WHERE disabled_at IS NOT NULL AND deleted_at IS NULL) THEN
                RAISE EXCEPTION 'des agents sont désactivés : les réactiver ou les supprimer avant';
            END IF;
        END $$
        """
    )
    for column in (
        "deleted_reason",
        "deleted_by",
        "disabled_reason",
        "disabled_by",
        "disabled_at",
    ):
        op.drop_column("agents", column)
