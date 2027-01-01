"""Endpoints des capacités et permissions d'un agent (TS-036, US-015).

Écriture réservée au CEO : un agent n'appelle jamais l'API (ADR-0008). Avant E1, le CEO est
toute personne qui atteint l'API locale (TS-014).
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from aicos.api.agents import BODY_ERRORS, COMMON_ERRORS
from aicos.api.errors import documented_errors
from aicos.api.schemas import (
    CapabilityRead,
    PermissionCheckQuery,
    PermissionGrant,
    PermissionListQuery,
    PermissionPage,
    PermissionRevoke,
)
from aicos.api.services import ServicesDep
from aicos.domain.agents import AgentNotFoundError
from aicos.domain.agents.permission_admin import grant_permission, revoke_permission
from aicos.domain.agents.permissions import (
    Decision,
    DecisionReason,
    PermissionRecord,
    authorize,
    list_permissions,
)
from aicos.governance import audit
from aicos.governance.audit import LOCAL_ACTOR, AuditEvent, AuditTarget, field_changes
from aicos.governance.capabilities import CATALOG

router = APIRouter(tags=["permissions"], responses=COMMON_ERRORS)


def _event(action: str, after: PermissionRecord) -> AuditEvent:
    """``version`` : 1 à l'attribution, 2 à la révocation, seuls états d'une permission."""
    granted = {
        "state": "granted",
        "capability": after.capability,
        "business_unit": after.business_unit,
    }
    revoking = after.revoked_at is not None
    return AuditEvent(
        actor=LOCAL_ACTOR,
        action=action,
        target=AuditTarget(type="agent_permission", id=after.id),
        version=2 if revoking else 1,
        reason=after.revoke_reason if revoking else after.grant_reason,
        # L'agent, la capacité et la Business Unit figurent aussi dans une révocation, inchangés.
        context={
            "agent_id": str(after.agent_id),
            "capability": str(after.capability),
            "business_unit": after.business_unit,
        },
        delta=field_changes(*((granted, {"state": "revoked"}) if revoking else (None, granted))),
    )


@router.get("/capabilities", summary="Lister les capacités attribuables")
async def list_capabilities() -> list[CapabilityRead]:
    """Catalogue complet : toute autre capacité est refusée."""
    return [
        CapabilityRead(id=item, description=info.description, risk=info.risk, scope=info.scope)
        for item, info in CATALOG.items()
    ]


@router.get(
    "/agents/{agent_id}/permissions",
    summary="Lister les permissions d'un agent",
    responses=documented_errors("agent_not_found"),
)
async def list_agent_permissions(
    agent_id: UUID, query: Annotated[PermissionListQuery, Query()], services: ServicesDep
) -> PermissionPage:
    """Permissions effectives, la plus récente d'abord. Un agent neuf n'en a aucune."""
    async with services.transaction() as session:
        # Une de plus que demandé : dit s'il existe une page suivante.
        found = await list_permissions(
            session,
            agent_id,
            limit=query.limit + 1,
            before_id=query.cursor,
            history=query.history,
        )
    items = list(found[: query.limit])
    return PermissionPage(
        items=items, next_cursor=items[-1].id if len(found) > query.limit else None
    )


@router.post(
    "/agents/{agent_id}/permissions",
    status_code=201,
    summary="Accorder une capacité",
    responses=documented_errors(*BODY_ERRORS, "agent_not_found", "permission_already_granted"),
)
async def grant_agent_permission(
    agent_id: UUID, payload: PermissionGrant, services: ServicesDep
) -> PermissionRecord:
    """Une seule capacité, dans une seule Business Unit, avec un motif."""
    async with services.transaction() as session:
        permission = await grant_permission(
            session,
            agent_id,
            payload.capability,
            payload.business_unit,
            actor=LOCAL_ACTOR,
            reason=payload.reason,
        )
        await audit.append(session, _event("agent.permission_granted", permission))
    return permission


@router.get(
    "/agents/{agent_id}/permissions/check",
    summary="Vérifier une autorisation",
    responses=documented_errors("agent_not_found"),
)
async def check_agent_permission(
    agent_id: UUID, query: Annotated[PermissionCheckQuery, Query()], services: ServicesDep
) -> Decision:
    """Même contrôle que celui appliqué à l'agent, avec le motif du refus. Ne modifie rien."""
    async with services.transaction() as session:
        decision = await authorize(session, agent_id, query.capability, query.business_unit)
    if decision.reason is DecisionReason.AGENT_NOT_FOUND:
        raise AgentNotFoundError(agent_id)
    return decision


@router.post(
    "/agents/{agent_id}/permissions/{permission_id}/revoke",
    summary="Révoquer une permission",
    responses=documented_errors(
        *BODY_ERRORS, "agent_not_found", "permission_not_found", "permission_already_revoked"
    ),
)
async def revoke_agent_permission(
    agent_id: UUID, permission_id: UUID, payload: PermissionRevoke, services: ServicesDep
) -> PermissionRecord:
    """Effet dès le contrôle suivant. L'attribution reste dans l'historique."""
    async with services.transaction() as session:
        permission = await revoke_permission(
            session, agent_id, permission_id, actor=LOCAL_ACTOR, reason=payload.reason
        )
        await audit.append(session, _event("agent.permission_revoked", permission))
    return permission
