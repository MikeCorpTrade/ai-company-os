"""Lecture et contrôle des permissions d'un agent (TS-036). Refus par défaut.

Seule partie destinée au runtime. Attribuer et révoquer sont dans ``permission_admin``, que seule
l'API importe : aucun worker, agent ou outil ne doit y avoir accès (vérifié par un test).
"""

import re
from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import Annotated, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Table, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.enums import AgentStatus
from aicos.domain.agents.errors import AgentNotFoundError
from aicos.domain.agents.model import (
    BUSINESS_UNIT_PATTERN,
    MAX_BUSINESS_UNIT_LENGTH,
    Agent,
    AgentPermission,
)
from aicos.domain.agents.repository import effective_status
from aicos.governance.capabilities import CATALOG, Capability

DEFAULT_PERMISSION_PAGE_SIZE = 50
# Un agent n'agit que pendant un appel LLM ou l'exécution d'un outil (ADR-0020).
ACTING_STATUSES = frozenset({AgentStatus.THINKING, AgentStatus.WORKING})

_agents = cast(Table, Agent.__table__)
_permissions = cast(Table, AgentPermission.__table__)

# Code exact : ni joker, ni « toutes ». Aucune table business_units à référencer avant E3.
BusinessUnitCode = Annotated[
    str, Field(max_length=MAX_BUSINESS_UNIT_LENGTH, pattern=BUSINESS_UNIT_PATTERN)
]


class PermissionRecord(BaseModel):
    """Attribution, révoquée ou non."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: UUID
    agent_id: UUID
    # Texte et non ``Capability`` : l'historique reste lisible si une capacité quitte le catalogue.
    capability: str
    business_unit: str
    granted_by: str
    granted_at: datetime
    grant_reason: str
    revoked_by: str | None
    revoked_at: datetime | None
    revoke_reason: str | None


class DecisionReason(StrEnum):
    GRANTED = "granted"
    UNKNOWN_CAPABILITY = "unknown_capability"
    AGENT_NOT_FOUND = "agent_not_found"
    NOT_GRANTED = "not_granted"
    REVOKED = "revoked"
    OUT_OF_SCOPE = "out_of_scope"
    AGENT_DISABLED = "agent_disabled"
    AGENT_NOT_ACTING = "agent_not_acting"


class Decision(BaseModel):
    """Résultat d'un contrôle ; ``allowed`` n'est vrai que pour le motif ``granted``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    reason: DecisionReason


permission_columns = [_permissions.c[name] for name in PermissionRecord.model_fields]


async def authorize(
    session: AsyncSession, agent_id: UUID, capability: str, business_unit: str
) -> Decision:
    """Dit si l'agent peut utiliser ``capability`` dans ``business_unit``, maintenant.

    À appeler avant chaque action, sans garder le résultat : une révocation validée s'applique dès
    l'appel suivant.
    """
    reason = await _decide(session, agent_id, capability, business_unit)
    return Decision(allowed=reason is DecisionReason.GRANTED, reason=reason)


async def _decide(
    session: AsyncSession, agent_id: UUID, capability: str, business_unit: str
) -> DecisionReason:
    if capability not in CATALOG:
        return DecisionReason.UNKNOWN_CAPABILITY
    if not re.fullmatch(BUSINESS_UNIT_PATTERN, business_unit):
        return DecisionReason.OUT_OF_SCOPE

    granted = exists().where(
        _permissions.c.agent_id == _agents.c.id, _permissions.c.capability == capability
    )
    in_scope = _permissions.c.business_unit == business_unit
    active = _permissions.c.revoked_at.is_(None)
    # Une seule requête : statut et attributions sont lus dans le même état de la base.
    statement = select(
        effective_status.label("status"),
        _agents.c.disabled_at,
        granted.where(in_scope, active).label("active"),
        granted.where(in_scope).label("past"),
        granted.where(active).label("elsewhere"),
    ).where(_agents.c.id == agent_id, _agents.c.deleted_at.is_(None))
    row = (await session.execute(statement)).one_or_none()
    if row is None:
        return DecisionReason.AGENT_NOT_FOUND
    if row.disabled_at is not None:
        return DecisionReason.AGENT_DISABLED
    if row.active:
        if row.status in ACTING_STATUSES:
            return DecisionReason.GRANTED
        return DecisionReason.AGENT_NOT_ACTING
    if row.past:
        return DecisionReason.REVOKED
    return DecisionReason.OUT_OF_SCOPE if row.elsewhere else DecisionReason.NOT_GRANTED


async def list_permissions(
    session: AsyncSession,
    agent_id: UUID,
    *,
    limit: int,
    before_id: UUID | None = None,
    history: bool = False,
) -> Sequence[PermissionRecord]:
    """Permissions effectives, la plus récente d'abord ; ``history`` ajoute les autres."""
    agent = select(exists().where(_agents.c.id == agent_id, _agents.c.deleted_at.is_(None)))
    if not await session.scalar(agent):
        raise AgentNotFoundError(agent_id)
    statement = (
        select(*permission_columns)
        .where(_permissions.c.agent_id == agent_id)
        .order_by(_permissions.c.id.desc())
        .limit(limit)
    )
    if not history:
        # Une capacité retirée du catalogue est refusée : elle n'est donc plus effective.
        statement = statement.where(
            _permissions.c.revoked_at.is_(None),
            _permissions.c.capability.in_([item.value for item in Capability]),
        )
    if before_id is not None:
        statement = statement.where(_permissions.c.id < before_id)
    rows = (await session.execute(statement)).mappings()
    return [PermissionRecord.model_validate(dict(row)) for row in rows]
