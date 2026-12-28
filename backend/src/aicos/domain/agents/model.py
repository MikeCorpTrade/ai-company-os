"""Table ``agents`` (TS-028).

Les contraintes répètent en base les règles du domaine (``profile.py``) : une écriture qui
contourne l'application est refusée aussi. Toute évolution passe par une migration Alembic.
"""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from aicos.db import Base
from aicos.domain.agents.enums import AgentLevel, AgentStatus
from aicos.domain.agents.ids import uuid7

# Code en minuscules : « strategy », « human-resources ».
DEPARTMENT_PATTERN = r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$"
# Référence interne relative (« avatars/coo.png ») : ni schéma, ni « // », ni « .. ».
AVATAR_PATTERN = r"^[A-Za-z0-9_-]+([./][A-Za-z0-9_-]+)*$"

UNIQUE_ACTIVE_NAME_INDEX = "uq_agents_lower_name_active"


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
    """Agent de l'organisation. Ne contient ni secret, ni permission, ni budget."""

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
    # Sans clé étrangère ni écriture possible jusqu'à agent_model_configs (TS-037).
    model_config_id: Mapped[UUID | None] = mapped_column(Uuid)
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
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    __table_args__ = (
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
