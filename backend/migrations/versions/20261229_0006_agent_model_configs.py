"""Catalogue LLM, configurations de modèle des agents et budget externe à 0 (TS-037).

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ACTIVE_FK = "fk_agents_model_config"
_COST_CLASS = "cost_class IN ('free', 'paid')"


def _created_at() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


def upgrade() -> None:
    op.create_table(
        "llm_providers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("cost_class", sa.String(8), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        _created_at(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_llm_providers")),
        sa.UniqueConstraint("code", name=op.f("uq_llm_providers_code")),
        sa.CheckConstraint(
            "code ~ '^[a-z][a-z0-9]*(-[a-z0-9]+)*$'", name=op.f("ck_llm_providers_code_format")
        ),
        sa.CheckConstraint(_COST_CLASS, name=op.f("ck_llm_providers_cost_class")),
    )
    op.create_table(
        "llm_models",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(128), nullable=False),
        sa.Column("cost_class", sa.String(8), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("max_output_tokens", sa.Integer(), nullable=False),
        _created_at(),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_llm_models")),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["llm_providers.id"],
            name=op.f("fk_llm_models_provider_id_llm_providers"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("provider_id", "code", name=op.f("uq_llm_models_provider_id_code")),
        sa.CheckConstraint(
            "code ~ '^[A-Za-z0-9][A-Za-z0-9._:/-]*$'", name=op.f("ck_llm_models_code_format")
        ),
        sa.CheckConstraint(_COST_CLASS, name=op.f("ck_llm_models_cost_class")),
        sa.CheckConstraint(
            "max_output_tokens >= 1", name=op.f("ck_llm_models_max_output_tokens_positive")
        ),
    )
    op.create_table(
        "agent_model_configs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("model_id", sa.Uuid(), nullable=False),
        sa.Column("temperature", sa.Double(), nullable=True),
        sa.Column("max_output_tokens", sa.Integer(), nullable=True),
        sa.Column("author", sa.String(120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.clock_timestamp(),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_model_configs")),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_agent_model_configs_agent_id_agents"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["llm_models.id"],
            name=op.f("fk_agent_model_configs_model_id_llm_models"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "agent_id", "number", name=op.f("uq_agent_model_configs_agent_id_number")
        ),
        sa.UniqueConstraint("agent_id", "id", name=op.f("uq_agent_model_configs_agent_id_id")),
        sa.CheckConstraint("number >= 1", name=op.f("ck_agent_model_configs_number_positive")),
        sa.CheckConstraint(
            "temperature BETWEEN 0 AND 2", name=op.f("ck_agent_model_configs_temperature_range")
        ),
        sa.CheckConstraint(
            "max_output_tokens >= 1",
            name=op.f("ck_agent_model_configs_max_output_tokens_positive"),
        ),
    )
    op.execute(
        """
        CREATE FUNCTION llm_history_immutable() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'donnée d''historique LLM immuable (%)', TG_TABLE_NAME
                USING ERRCODE = 'restrict_violation';
        END
        $$
        """
    )
    # Configurations figées. Dans le catalogue, seuls les noms repris par l'historique le sont.
    for table, event, condition in (
        ("agent_model_configs", "UPDATE OR DELETE", ""),
        (
            "llm_providers",
            "UPDATE",
            "WHEN ((OLD.id, OLD.code) IS DISTINCT FROM (NEW.id, NEW.code))",
        ),
        (
            "llm_models",
            "UPDATE",
            "WHEN ((OLD.id, OLD.code, OLD.provider_id)"
            " IS DISTINCT FROM (NEW.id, NEW.code, NEW.provider_id))",
        ),
    ):
        op.execute(
            f"CREATE TRIGGER immutable BEFORE {event} ON {table}"
            f" FOR EACH ROW {condition} EXECUTE FUNCTION llm_history_immutable()"
        )
    # Aucune valeur possible jusqu'ici : la colonne n'avait ni écriture ni clé étrangère (0002).
    op.create_foreign_key(
        _ACTIVE_FK,
        "agents",
        "agent_model_configs",
        ["id", "model_config_id"],
        ["agent_id", "id"],
        ondelete="RESTRICT",
    )
    op.add_column(
        "agents",
        sa.Column(
            "external_budget_cents", sa.BigInteger(), nullable=False, server_default=sa.text("0")
        ),
    )
    op.create_check_constraint(
        op.f("ck_agents_external_budget_not_negative"), "agents", "external_budget_cents >= 0"
    )


def downgrade() -> None:
    op.drop_column("agents", "external_budget_cents")
    op.drop_constraint(_ACTIVE_FK, "agents", type_="foreignkey")
    # Références devenues sans objet ; laissées, elles empêcheraient un nouvel upgrade.
    op.execute("UPDATE agents SET model_config_id = NULL")
    op.drop_table("agent_model_configs")
    op.drop_table("llm_models")
    op.drop_table("llm_providers")
    op.execute("DROP FUNCTION llm_history_immutable()")
