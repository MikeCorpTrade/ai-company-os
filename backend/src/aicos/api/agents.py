"""Endpoints de gestion des agents (TS-029) et de leur cycle de vie (TS-034).

Ailleurs : statut runtime (TS-020), instructions
(``instructions.py``), permissions (``permissions.py``) et modèle LLM
(``model_config.py``).
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from aicos.api.errors import documented_errors
from aicos.api.schemas import (
    AgentCreate,
    AgentDelete,
    AgentListQuery,
    AgentPage,
    AgentRead,
    AgentStateChange,
    AgentUpdate,
)
from aicos.api.services import ServicesDep
from aicos.domain.agents import (
    AgentProfile,
    AgentRecord,
    AgentRepository,
    AgentState,
    AgentVersionConflictError,
)
from aicos.governance import audit
from aicos.governance.audit import LOCAL_ACTOR, AuditEvent, AuditTarget, field_changes

COMMON_ERRORS = documented_errors(
    "host_not_allowed",
    "origin_not_allowed",
    "validation_error",
    "internal_error",
    "service_unavailable",
)
router = APIRouter(prefix="/agents", tags=["agents"], responses=COMMON_ERRORS)

BODY_ERRORS = ("bad_request", "payload_too_large", "unsupported_media_type")


def _profile(agent: AgentRecord) -> dict[str, object]:
    return agent.model_dump(include=set(AgentProfile.model_fields))


def read_agent(agent: AgentRecord) -> AgentRead:
    return AgentRead.model_validate(agent.model_dump())


def _event(action: str, agent: AgentRecord, before: AgentRecord | None) -> AuditEvent:
    return AuditEvent(
        actor=LOCAL_ACTOR,
        action=action,
        target=AuditTarget(type="agent", id=agent.id),
        version=agent.version,
        delta=field_changes(None if before is None else _profile(before), _profile(agent)),
    )


@router.post(
    "",
    status_code=201,
    summary="Créer un agent",
    responses={
        201: {
            "description": "Agent créé, statut `offline`, version 1",
            "headers": {
                "Location": {"description": "Chemin de l'agent créé", "schema": {"type": "string"}}
            },
        },
        **documented_errors(
            *BODY_ERRORS, "agent_name_taken", "validation_error", "invalid_supervisor"
        ),
    },
)
async def create_agent(
    payload: AgentCreate, response: Response, services: ServicesDep
) -> AgentRead:
    async with services.transaction() as session:
        agent = await AgentRepository(session).create(payload.model_dump())
        await audit.append(session, _event("agent.created", agent, None))
    response.headers["Location"] = f"/agents/{agent.id}"
    return read_agent(agent)


@router.get("", summary="Lister les agents")
async def list_agents(
    query: Annotated[AgentListQuery, Query()], services: ServicesDep
) -> AgentPage:
    """Agents non supprimés par défaut, triés par identifiant. Les filtres se cumulent."""
    filters = query.model_dump(exclude={"limit", "cursor"})
    async with services.transaction() as session:
        repository = AgentRepository(session)
        agents = await repository.list(**filters, limit=query.limit, after_id=query.cursor)
        # Page pleine : on vérifie qu'il reste un agent, pour ne pas annoncer une page vide.
        has_next = len(agents) == query.limit and bool(
            await repository.list(**filters, limit=1, after_id=agents[-1].id)
        )
    return AgentPage(
        items=[read_agent(agent) for agent in agents],
        next_cursor=agents[-1].id if has_next else None,
    )


@router.get(
    "/{agent_id}", summary="Consulter un agent", responses=documented_errors("agent_not_found")
)
async def get_agent(
    agent_id: UUID,
    services: ServicesDep,
    include_deleted: Annotated[
        bool, Query(description="Renvoyer aussi un agent supprimé.")
    ] = False,
) -> AgentRead:
    async with services.transaction() as session:
        agent = await AgentRepository(session).get(agent_id, include_deleted=include_deleted)
    return read_agent(agent)


@router.patch(
    "/{agent_id}",
    summary="Modifier partiellement un agent",
    responses=documented_errors(
        *BODY_ERRORS,
        "agent_not_found",
        "agent_version_conflict",
        "agent_name_taken",
        "validation_error",
        "invalid_supervisor",
    ),
)
async def update_agent(agent_id: UUID, payload: AgentUpdate, services: ServicesDep) -> AgentRead:
    """Un champ omis reste inchangé ; `null` efface un champ facultatif.

    Des valeurs identiques aux valeurs actuelles sont acceptées sans rien écrire : la version ne
    change pas. Un agent supprimé répond 404.
    """
    async with services.transaction() as session:
        repository = AgentRepository(session)
        before = await repository.get(agent_id)
        # Vérifié ici aussi : `before` est ainsi l'état exact dont part la modification auditée,
        # même si une autre transaction valide la sienne entre cette lecture et l'écriture.
        if before.version != payload.expected_version:
            raise AgentVersionConflictError(
                agent_id, expected=payload.expected_version, current=before.version
            )
        after = await repository.update(
            agent_id, payload.changes(), expected_version=payload.expected_version
        )
        if after.version != before.version:
            await audit.append(session, _event("agent.updated", after, before))
    return read_agent(after)


def _state_event(action: str, agent: AgentRecord, before: AgentState, reason: str) -> AuditEvent:
    return AuditEvent(
        actor=LOCAL_ACTOR,
        action=action,
        target=AuditTarget(type="agent", id=agent.id),
        version=agent.version,
        reason=reason,
        # Un agent supprimé a pu être actif ou désactivé : ``disabled_at`` le dit encore.
        delta=field_changes({"state": before}, {"state": agent.state}),
    )


@router.post(
    "/{agent_id}/disable",
    summary="Désactiver un agent",
    responses=documented_errors(*BODY_ERRORS, "agent_not_found"),
)
async def disable_agent(
    agent_id: UUID, payload: AgentStateChange, services: ServicesDep
) -> AgentRead:
    """Réversible. L'agent ne peut plus agir ni recevoir de travail ; rien n'est effacé.

    Déjà désactivé : aucun changement, le motif d'origine est conservé.
    """
    async with services.transaction() as session:
        agent, changed = await AgentRepository(session).disable(
            agent_id, actor=LOCAL_ACTOR, reason=payload.reason
        )
        if changed:
            await audit.append(
                session, _state_event("agent.disabled", agent, AgentState.ACTIVE, payload.reason)
            )
    return read_agent(agent)


@router.post(
    "/{agent_id}/enable",
    summary="Réactiver un agent",
    responses=documented_errors(*BODY_ERRORS, "agent_not_found"),
)
async def enable_agent(
    agent_id: UUID, payload: AgentStateChange, services: ServicesDep
) -> AgentRead:
    """Ne relance aucun travail. Déjà actif : aucun changement."""
    async with services.transaction() as session:
        agent, changed = await AgentRepository(session).enable(agent_id)
        if changed:
            await audit.append(
                session, _state_event("agent.enabled", agent, AgentState.DISABLED, payload.reason)
            )
    return read_agent(agent)


@router.post(
    "/{agent_id}/delete",
    summary="Supprimer un agent",
    responses=documented_errors(*BODY_ERRORS, "agent_not_found", "agent_has_subordinates"),
)
async def delete_agent(agent_id: UUID, payload: AgentDelete, services: ServicesDep) -> AgentRead:
    """Suppression logique et définitive : l'agent et son historique restent en base.

    Refusée tant que l'agent en supervise d'autres. Déjà supprimé : aucun changement.
    """
    async with services.transaction() as session:
        agent, changed = await AgentRepository(session).soft_delete(
            agent_id, actor=LOCAL_ACTOR, reason=payload.reason
        )
        if changed:
            before = AgentState.ACTIVE if agent.disabled_at is None else AgentState.DISABLED
            await audit.append(
                session, _state_event("agent.deleted", agent, before, payload.reason)
            )
    return read_agent(agent)
