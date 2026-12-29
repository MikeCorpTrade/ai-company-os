"""Attribution et révocation des permissions, réservées au CEO (TS-036).

Ne doit être importé que par ``aicos.api.permissions``. Un agent n'appelle jamais l'API (ADR-0008)
et aucun outil de gouvernance n'existe de son côté.
"""

from typing import cast
from uuid import UUID

from sqlalchemy import Table, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.errors import (
    AgentNotFoundError,
    PermissionAlreadyGrantedError,
    PermissionAlreadyRevokedError,
    PermissionNotFoundError,
)
from aicos.domain.agents.ids import uuid7
from aicos.domain.agents.model import Agent, AgentPermission
from aicos.domain.agents.permissions import PermissionRecord, permission_columns
from aicos.governance.capabilities import Capability

_agents = cast(Table, Agent.__table__)
_permissions = cast(Table, AgentPermission.__table__)


async def grant_permission(
    session: AsyncSession,
    agent_id: UUID,
    capability: Capability,
    business_unit: str,
    *,
    actor: str,
    reason: str,
) -> PermissionRecord:
    """Accorde une capacité dans une seule Business Unit."""
    await _lock_agent(session, agent_id)
    active = select(_permissions.c.id).where(
        _permissions.c.agent_id == agent_id,
        _permissions.c.capability == capability.value,
        _permissions.c.business_unit == business_unit,
        _permissions.c.revoked_at.is_(None),
    )
    if await session.scalar(active) is not None:
        raise PermissionAlreadyGrantedError
    row = await session.execute(
        insert(_permissions)
        .values(
            id=uuid7(),
            agent_id=agent_id,
            capability=capability.value,
            business_unit=business_unit,
            granted_by=actor,
            grant_reason=reason,
        )
        .returning(*permission_columns)
    )
    return PermissionRecord.model_validate(dict(row.mappings().one()))


async def revoke_permission(
    session: AsyncSession, agent_id: UUID, permission_id: UUID, *, actor: str, reason: str
) -> PermissionRecord:
    """Révoque une attribution, qui reste dans l'historique."""
    await _lock_agent(session, agent_id)
    target = (_permissions.c.id == permission_id, _permissions.c.agent_id == agent_id)
    row = await session.execute(
        update(_permissions)
        .where(*target, _permissions.c.revoked_at.is_(None))
        .values(
            revoked_by=actor,
            # Jamais antérieure à l'attribution, même si l'horloge a reculé.
            revoked_at=func.greatest(func.clock_timestamp(), _permissions.c.granted_at),
            revoke_reason=reason,
        )
        .returning(*permission_columns)
    )
    revoked = row.mappings().one_or_none()
    if revoked is None:
        if await session.scalar(select(_permissions.c.id).where(*target)) is None:
            raise PermissionNotFoundError(permission_id)
        raise PermissionAlreadyRevokedError(permission_id)
    return PermissionRecord.model_validate(dict(revoked))


async def _lock_agent(session: AsyncSession, agent_id: UUID) -> None:
    """Sérialise les écritures d'un agent, et refuse un agent absent ou supprimé."""
    statement = (
        select(_agents.c.id)
        .where(_agents.c.id == agent_id, _agents.c.deleted_at.is_(None))
        .with_for_update(key_share=True)
    )
    if await session.scalar(statement) is None:
        raise AgentNotFoundError(agent_id)
