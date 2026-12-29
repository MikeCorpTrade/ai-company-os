"""Catalogue des fournisseurs et modèles LLM (TS-037), socle minimal du contrat d'E5.

Vide au départ : le fournisseur du MVP n'est pas choisi (TS-030). Aucune route ne l'écrit ; l'ajout
d'un fournisseur, son URL et sa clé relèvent d'US-030. Aucun secret ici.
"""

from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ColumnElement,
    DateTime,
    ForeignKey,
    Integer,
    Select,
    String,
    Table,
    UniqueConstraint,
    Uuid,
    func,
    select,
    text,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from aicos.db import Base
from aicos.governance.cost_guard import CostClass, cost_allowed

_COST_CLASS_CHECK = "cost_class IN ('free', 'paid')"


class LlmProvider(Base):
    """Fournisseur. ``code`` ne change jamais (trigger, migration 0006) : l'historique y renvoie."""

    __tablename__ = "llm_providers"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    cost_class: Mapped[str] = mapped_column(String(8))
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("code ~ '^[a-z][a-z0-9]*(-[a-z0-9]+)*$'", name="code_format"),
        CheckConstraint(_COST_CLASS_CHECK, name="cost_class"),
    )


class LlmModel(Base):
    """Modèle d'un fournisseur, qui peut proposer des modèles gratuits et payants."""

    __tablename__ = "llm_models"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    provider_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("llm_providers.id", ondelete="RESTRICT")
    )
    # Nom exact chez le fournisseur (« llama3.2:3b », « org/model:free »).
    code: Mapped[str] = mapped_column(String(128))
    cost_class: Mapped[str] = mapped_column(String(8))
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    max_output_tokens: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("provider_id", "code", name="uq_llm_models_provider_id_code"),
        CheckConstraint("code ~ '^[A-Za-z0-9][A-Za-z0-9._:/-]*$'", name="code_format"),
        CheckConstraint(_COST_CLASS_CHECK, name="cost_class"),
        CheckConstraint("max_output_tokens >= 1", name="max_output_tokens_positive"),
    )


class ModelState(StrEnum):
    """Utilisable, ou motif du refus."""

    AVAILABLE = "available"
    NOT_CONFIGURED = "not_configured"
    UNKNOWN_MODEL = "unknown_model"
    PAID_REFUSED = "paid_refused"
    PROVIDER_DISABLED = "provider_disabled"
    MODEL_DISABLED = "model_disabled"


class CatalogModel(BaseModel):
    """Modèle du catalogue et son état actuel."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: UUID
    provider: str
    code: str
    cost_class: CostClass
    max_output_tokens: int
    state: ModelState


providers = cast(Table, LlmProvider.__table__)
models = cast(Table, LlmModel.__table__)


def _catalog(*where: ColumnElement[bool]) -> Select[tuple[object, ...]]:
    return (
        select(
            models.c.id,
            models.c.code,
            models.c.max_output_tokens,
            models.c.cost_class.label("model_cost"),
            models.c.enabled.label("model_enabled"),
            providers.c.code.label("provider"),
            providers.c.cost_class.label("provider_cost"),
            providers.c.enabled.label("provider_enabled"),
        )
        .join(providers, providers.c.id == models.c.provider_id)
        .where(*where)
        .order_by(providers.c.code, models.c.code)
    )


async def _read(session: AsyncSession, *where: ColumnElement[bool]) -> list[CatalogModel]:
    found = []
    for row in (await session.execute(_catalog(*where))).mappings():
        costs = (CostClass(row["provider_cost"]), CostClass(row["model_cost"]))
        if not cost_allowed(*costs):
            state = ModelState.PAID_REFUSED
        elif not row["provider_enabled"]:
            state = ModelState.PROVIDER_DISABLED
        elif not row["model_enabled"]:
            state = ModelState.MODEL_DISABLED
        else:
            state = ModelState.AVAILABLE
        found.append(
            CatalogModel(
                id=row["id"],
                provider=row["provider"],
                code=row["code"],
                cost_class=CostClass.PAID if CostClass.PAID in costs else CostClass.FREE,
                max_output_tokens=row["max_output_tokens"],
                state=state,
            )
        )
    return found


async def list_models(session: AsyncSession) -> Sequence[CatalogModel]:
    """Tout le catalogue, modèles refusés compris, avec leur état."""
    return await _read(session)


async def find_model(session: AsyncSession, model_id: UUID) -> CatalogModel | None:
    found = await _read(session, models.c.id == model_id)
    return found[0] if found else None
