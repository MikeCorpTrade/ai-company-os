"""Rôle applicatif ``aicos_app`` et ses droits (TASK-141, ADR-0021 §10, ADR-0023 §3).

L'API et le worker se connectent avec ce rôle : il ne possède aucun objet et n'exécute aucun DDL.
``aicos-db-role`` lui donne ensuite sa connexion et son mot de passe.

Chaque nouvelle table accorde ses propres droits dans sa migration : rien n'est donné par défaut.

Revision ID: 0009
Revises: 0008
Create Date: 2027-01-01
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Aucun DELETE ni TRUNCATE. ``schema_info`` et ``alembic_version`` restent inaccessibles.
_GRANTS = (
    "GRANT USAGE ON SCHEMA public TO aicos_app",
    "GRANT SELECT ON business_units, llm_models, llm_providers TO aicos_app",
    "GRANT SELECT, INSERT ON agent_instruction_versions, agent_model_configs, agent_permissions,"
    " agent_status_events, deliverables TO aicos_app",
    "GRANT UPDATE (revoked_by, revoked_at, revoke_reason) ON agent_permissions TO aicos_app",
    "GRANT UPDATE (review_status, reviewed_by, reviewed_at, review_comment)"
    " ON deliverables TO aicos_app",
    "GRANT SELECT, INSERT, UPDATE ON agents, tasks, workers TO aicos_app",
)


def upgrade() -> None:
    # Un rôle est commun à tout le serveur : il peut exister, ou être créé au même moment ailleurs.
    op.execute(
        """
        DO $$ BEGIN
            CREATE ROLE aicos_app NOLOGIN;
        EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL;
        END $$
        """
    )
    # Par défaut, tout rôle peut créer des tables temporaires.
    op.execute(
        """
        DO $$ BEGIN
            EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
        END $$
        """
    )
    op.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    for grant in _GRANTS:
        op.execute(grant)


def downgrade() -> None:
    # Le rôle est conservé : d'autres bases du serveur peuvent l'utiliser.
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM aicos_app")
    op.execute("REVOKE USAGE ON SCHEMA public FROM aicos_app")
    op.execute(
        """
        DO $$ BEGIN
            EXECUTE format('GRANT TEMPORARY ON DATABASE %I TO PUBLIC', current_database());
        END $$
        """
    )
