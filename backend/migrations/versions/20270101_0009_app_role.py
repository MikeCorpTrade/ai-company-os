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
_GRANTS = {
    "agents": "SELECT, INSERT, UPDATE",
    "agent_instruction_versions": "SELECT, INSERT",
    "agent_model_configs": "SELECT, INSERT",
    "agent_permissions": "SELECT, INSERT, UPDATE (revoked_by, revoked_at, revoke_reason)",
    "agent_status_events": "SELECT, INSERT",
    "business_units": "SELECT",
    "deliverables": (
        "SELECT, INSERT, UPDATE (review_status, reviewed_by, reviewed_at, review_comment)"
    ),
    "llm_models": "SELECT",
    "llm_providers": "SELECT",
    "tasks": "SELECT, INSERT, UPDATE",
    "workers": "SELECT, INSERT, UPDATE",
}


def _on_database(statement: str) -> None:
    op.execute(f"DO $$ BEGIN EXECUTE format('{statement}', current_database()); END $$")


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
    _on_database("REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC")
    op.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA public TO aicos_app")
    for table, privileges in _GRANTS.items():
        op.execute(f"GRANT {privileges} ON {table} TO aicos_app")


def downgrade() -> None:
    # Le rôle est conservé : d'autres bases du serveur peuvent l'utiliser.
    for table in _GRANTS:
        op.execute(f"REVOKE ALL ON {table} FROM aicos_app")
    op.execute("REVOKE USAGE ON SCHEMA public FROM aicos_app")
    _on_database("GRANT TEMPORARY ON DATABASE %I TO PUBLIC")
