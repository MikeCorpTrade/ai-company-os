"""Tables ``agents`` (TS-028), ``agent_status_events`` (TS-020), ``agent_instruction_versions``
(TS-035), ``agent_permissions`` (TS-036) et ``agent_model_configs`` (TS-037).

Les contraintes répètent en base les règles du domaine (``profile.py``) : une écriture qui
contourne l'application est refusée aussi. Toute évolution passe par une migration Alembic.
"""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from aicos.db import Base
from aicos.domain.agents.enums import AgentLevel, AgentStatus, StatusSource
from aicos.domain.agents.ids import uuid7
from aicos.domain.llm_catalog import LlmModel

# Code en minuscules : « strategy », « human-resources ».
DEPARTMENT_PATTERN = r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$"
# Référence interne relative (« avatars/coo.png ») : ni schéma, ni « // », ni « .. ».
AVATAR_PATTERN = r"^[A-Za-z0-9_-]+([./][A-Za-z0-9_-]+)*$"

UNIQUE_ACTIVE_NAME_INDEX = "uq_agents_lower_name_active"

MAX_INSTRUCTIONS_LENGTH = 50_000
MAX_COMMENT_LENGTH = 500

BUSINESS_UNIT_PATTERN = DEPARTMENT_PATTERN
MAX_BUSINESS_UNIT_LENGTH = 64
MAX_REASON_LENGTH = 500

MAX_TEMPERATURE = 2


def _varchar_enum(enum: type[StrEnum], length: int) -> Enum:
    """Enum Python stockée en ``varchar`` ; le ``CHECK`` est déclaré avec la table."""
    return Enum(
        enum,
        native_enum=False,
        create_constraint=False,
        length=length,
        values_callable=lambda members: [member.value for member in members],
    )


def _in_enum(column: str, enum: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(f"'{member.value}'" for member in enum)})"


class Agent(Base):
    """Agent de l'organisation. Ne contient ni secret, ni permission."""

    __tablename__ = "agents"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(120))
    job_title: Mapped[str] = mapped_column(String(120))
    # Code libre tant que la table departments n'existe pas.
    department: Mapped[str | None] = mapped_column(String(64))
    level: Mapped[AgentLevel] = mapped_column(_varchar_enum(AgentLevel, 20))
    description: Mapped[str] = mapped_column(Text)
    responsibilities: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'")
    )
    objectives: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, server_default=text("'{}'")
    )
    avatar: Mapped[str | None] = mapped_column(String(255))
    supervisor_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("agents.id", ondelete="RESTRICT"), index=True
    )
    # Configuration de modèle active, ou aucune (TS-037).
    model_config_id: Mapped[UUID | None] = mapped_column(Uuid)
    # Version d'instructions active, ou aucune (TS-035).
    active_instruction_version_id: Mapped[UUID | None] = mapped_column(Uuid)
    # Dépense externe autorisée, en centimes d'euro : jamais absente, 0 au départ. Aucune route ne
    # la modifie ; l'ouvrir relève d'US-201.
    external_budget_cents: Mapped[int] = mapped_column(
        BigInteger, default=0, server_default=text("0")
    )
    # Dernier état écrit par le runtime. L'API lit l'état effectif (``repository.py``) : il devient
    # ``offline`` sans écriture quand plus aucun worker n'est vivant.
    status: Mapped[AgentStatus] = mapped_column(
        _varchar_enum(AgentStatus, 16),
        default=AgentStatus.OFFLINE,
        server_default=text("'offline'"),
        index=True,
    )
    # Version du profil. Pas de version_id_col : un changement de statut ne l'incrémente pas.
    version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Désactivation en cours : effacée à la réactivation, l'audit en garde la trace (TS-034).
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled_by: Mapped[str | None] = mapped_column(String(120))
    disabled_reason: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    deleted_by: Mapped[str | None] = mapped_column(String(120))
    deleted_reason: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))

    __table_args__ = (
        # Clés composées : la version et la configuration actives sont forcément celles de l'agent.
        ForeignKeyConstraint(
            ["id", "active_instruction_version_id"],
            ["agent_instruction_versions.agent_id", "agent_instruction_versions.id"],
            name="fk_agents_active_instruction_version",
            ondelete="RESTRICT",
            use_alter=True,
        ),
        ForeignKeyConstraint(
            ["id", "model_config_id"],
            ["agent_model_configs.agent_id", "agent_model_configs.id"],
            name="fk_agents_model_config",
            ondelete="RESTRICT",
            use_alter=True,
        ),
        CheckConstraint("external_budget_cents >= 0", name="external_budget_not_negative"),
        CheckConstraint(r"name ~ '\S'", name="name_not_blank"),
        CheckConstraint(r"job_title ~ '\S'", name="job_title_not_blank"),
        CheckConstraint(f"department ~ '{DEPARTMENT_PATTERN}'", name="department_format"),
        CheckConstraint(_in_enum("level", AgentLevel), name="level"),
        CheckConstraint(
            r"description ~ '\S' AND char_length(description) <= 2000", name="description_length"
        ),
        CheckConstraint(f"avatar ~ '{AVATAR_PATTERN}'", name="avatar_internal"),
        CheckConstraint("supervisor_id <> id", name="supervisor_not_self"),
        CheckConstraint(_in_enum("status", AgentStatus), name="status"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("deleted_at >= created_at", name="deleted_after_created"),
        CheckConstraint(
            "num_nulls(deleted_at, deleted_by, deleted_reason) IN (0, 3)", name="deletion_complete"
        ),
        CheckConstraint(
            "num_nulls(disabled_at, disabled_by, disabled_reason) IN (0, 3)",
            name="disabling_complete",
        ),
        # Nom unique parmi les agents non supprimés, casse ignorée.
        Index(
            UNIQUE_ACTIVE_NAME_INDEX,
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    def __repr__(self) -> str:
        return f"<Agent {self.id}>"


class AgentStatusEvent(Base):
    """Historique des statuts, en ajout seul : un trigger (migration 0003) refuse le reste."""

    __tablename__ = "agent_status_events"

    # Compteur et non UUID : il donne l'ordre exact des événements d'un même agent.
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    agent_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("agents.id", ondelete="RESTRICT"))
    from_status: Mapped[AgentStatus] = mapped_column(_varchar_enum(AgentStatus, 16))
    to_status: Mapped[AgentStatus] = mapped_column(_varchar_enum(AgentStatus, 16))
    source: Mapped[StatusSource] = mapped_column(_varchar_enum(StatusSource, 16))
    # Code court et stable, jamais un message d'erreur brut.
    reason: Mapped[str] = mapped_column(String(64))
    correlation_id: Mapped[UUID] = mapped_column(Uuid)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )

    __table_args__ = (
        CheckConstraint(_in_enum("from_status", AgentStatus), name="from_status"),
        CheckConstraint(_in_enum("to_status", AgentStatus), name="to_status"),
        CheckConstraint("from_status <> to_status", name="status_changes"),
        CheckConstraint(_in_enum("source", StatusSource), name="source"),
        CheckConstraint("reason ~ '^[a-z][a-z0-9_]*$'", name="reason_code"),
        Index("ix_agent_status_events_agent_id_id", "agent_id", "id"),
    )


class AgentInstructionVersion(Base):
    """Version d'instructions, immuable : un trigger (migration 0004) refuse toute modification."""

    __tablename__ = "agent_instruction_versions"

    # Identifiant à épingler dans un run ; ``number`` est l'ordre lisible, propre à chaque agent.
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    agent_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("agents.id", ondelete="RESTRICT"))
    number: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    content_sha256: Mapped[str] = mapped_column(String(64))
    author: Mapped[str] = mapped_column(String(120))
    comment: Mapped[str | None] = mapped_column(String(MAX_COMMENT_LENGTH))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )

    __table_args__ = (
        UniqueConstraint(
            "agent_id", "number", name="uq_agent_instruction_versions_agent_id_number"
        ),
        # Cible de la clé composée de ``agents``.
        UniqueConstraint("agent_id", "id", name="uq_agent_instruction_versions_agent_id_id"),
        CheckConstraint("number >= 1", name="number_positive"),
        CheckConstraint(
            rf"content ~ '\S' AND char_length(content) <= {MAX_INSTRUCTIONS_LENGTH}",
            name="content_length",
        ),
        CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", name="content_sha256_format"),
    )


class AgentPermission(Base):
    """Capacité accordée dans une Business Unit. Un trigger (migration 0005) n'autorise qu'une
    modification : la révocation, une seule fois."""

    __tablename__ = "agent_permissions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    agent_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("agents.id", ondelete="RESTRICT"))
    capability: Mapped[str] = mapped_column(String(64))
    # Code libre tant que la table business_units n'existe pas (E3).
    business_unit: Mapped[str] = mapped_column(String(MAX_BUSINESS_UNIT_LENGTH))
    granted_by: Mapped[str] = mapped_column(String(120))
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
    grant_reason: Mapped[str] = mapped_column(String(MAX_REASON_LENGTH))
    revoked_by: Mapped[str | None] = mapped_column(String(120))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(MAX_REASON_LENGTH))

    __table_args__ = (
        CheckConstraint(
            r"capability ~ '^[a-z]+(_[a-z]+)*\.[a-z]+(_[a-z]+)*$'", name="capability_format"
        ),
        CheckConstraint(f"business_unit ~ '{BUSINESS_UNIT_PATTERN}'", name="business_unit_format"),
        CheckConstraint(r"grant_reason ~ '\S'", name="grant_reason_not_blank"),
        CheckConstraint(r"revoke_reason ~ '\S'", name="revoke_reason_not_blank"),
        CheckConstraint(
            "num_nulls(revoked_by, revoked_at, revoke_reason) IN (0, 3)",
            name="revocation_complete",
        ),
        CheckConstraint("revoked_at >= granted_at", name="revoked_after_granted"),
        Index("ix_agent_permissions_agent_id_id", "agent_id", "id"),
        Index(
            "uq_agent_permissions_active",
            "agent_id",
            "capability",
            "business_unit",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )


class AgentModelConfig(Base):
    """Modèle et paramètres d'un agent, immuables : un trigger (migration 0006) le garantit."""

    __tablename__ = "agent_model_configs"

    # Identifiant à épingler dans un run ; ``number`` est l'ordre lisible, propre à chaque agent.
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid7)
    agent_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("agents.id", ondelete="RESTRICT"))
    number: Mapped[int] = mapped_column(Integer)
    model_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey(LlmModel.id, ondelete="RESTRICT"))
    temperature: Mapped[float | None] = mapped_column(Double)
    max_output_tokens: Mapped[int | None] = mapped_column(Integer)
    author: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )

    __table_args__ = (
        UniqueConstraint("agent_id", "number", name="uq_agent_model_configs_agent_id_number"),
        # Cible de la clé composée de ``agents``.
        UniqueConstraint("agent_id", "id", name="uq_agent_model_configs_agent_id_id"),
        CheckConstraint("number >= 1", name="number_positive"),
        CheckConstraint(f"temperature BETWEEN 0 AND {MAX_TEMPERATURE}", name="temperature_range"),
        CheckConstraint("max_output_tokens >= 1", name="max_output_tokens_positive"),
    )
