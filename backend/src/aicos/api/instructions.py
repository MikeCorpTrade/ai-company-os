"""Endpoints des instructions versionnées d'un agent (TS-035, US-014).

Ni PUT, ni PATCH, ni DELETE sur une version : elle est immuable. L'audit retient le hash du
contenu, jamais le contenu.
"""

import asyncio
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Query, Response

from aicos.api.agents import BODY_ERRORS, COMMON_ERRORS, read_agent
from aicos.api.errors import documented_errors
from aicos.api.schemas import (
    AgentRead,
    InstructionActivate,
    InstructionComparison,
    InstructionCreate,
    InstructionListQuery,
    InstructionPage,
    InstructionRead,
    InstructionRestore,
)
from aicos.api.services import ServicesDep
from aicos.domain.agents import AgentRepository
from aicos.domain.agents.instructions import (
    InstructionRepository,
    InstructionSummary,
    InstructionVersion,
    compare_contents,
)
from aicos.governance import audit
from aicos.governance.audit import LOCAL_ACTOR, AuditEvent, AuditTarget, field_changes

router = APIRouter(
    prefix="/agents/{agent_id}/instructions", tags=["instructions"], responses=COMMON_ERRORS
)

_VERSION_ERRORS = ("agent_not_found", "instruction_version_not_found")
_CREATED: dict[int | str, dict[str, Any]] = {
    201: {
        "description": "Version créée, non active",
        "headers": {
            "Location": {"description": "Chemin de la version", "schema": {"type": "string"}}
        },
    }
}


def _read(version: InstructionVersion) -> InstructionRead:
    return InstructionRead.model_validate(version.model_dump())


def _summary(version: InstructionVersion) -> InstructionSummary:
    return InstructionSummary.model_validate(version.model_dump(exclude={"content"}))


def _created(
    action: str, version: InstructionVersion, response: Response, **details: object
) -> AuditEvent:
    response.headers["Location"] = f"/agents/{version.agent_id}/instructions/{version.id}"
    facts = version.model_dump(include={"content_sha256", "comment"})
    return AuditEvent(
        actor=LOCAL_ACTOR,
        action=action,
        target=AuditTarget(type="agent_instruction_version", id=version.id),
        version=version.number,
        context={"agent_id": str(version.agent_id)},
        delta=field_changes(None, {**facts, **details}),
    )


@router.post(
    "",
    status_code=201,
    summary="Créer une version d'instructions",
    responses={**_CREATED, **documented_errors(*BODY_ERRORS, "agent_not_found")},
)
async def create_instructions(
    agent_id: UUID, payload: InstructionCreate, response: Response, services: ServicesDep
) -> InstructionRead:
    """La version n'est pas activée : l'activation est une action distincte."""
    async with services.transaction() as session:
        version = await InstructionRepository(session).create(agent_id, payload, author=LOCAL_ACTOR)
        await audit.append(session, _created("agent.instructions_created", version, response))
    return _read(version)


@router.get("", summary="Lister les versions", responses=documented_errors("agent_not_found"))
async def list_instructions(
    agent_id: UUID, query: Annotated[InstructionListQuery, Query()], services: ServicesDep
) -> InstructionPage:
    """Sans le contenu, de la plus récente à la plus ancienne. Version active : voir l'agent."""
    async with services.transaction() as session:
        # Une version de plus que demandé : dit s'il existe une page suivante.
        versions = await InstructionRepository(session).list(
            agent_id, limit=query.limit + 1, before_number=query.cursor
        )
    items = list(versions[: query.limit])
    has_next = len(versions) > query.limit
    return InstructionPage(items=items, next_cursor=items[-1].number if has_next else None)


@router.get(
    "/compare",
    summary="Comparer deux versions",
    responses=documented_errors(*_VERSION_ERRORS, "internal_error", "instruction_integrity_error"),
)
async def compare_instructions(
    agent_id: UUID,
    services: ServicesDep,
    from_id: Annotated[UUID, Query(alias="from", description="Version de départ.")],
    to_id: Annotated[UUID, Query(alias="to", description="Version d'arrivée.")],
) -> InstructionComparison:
    async with services.transaction() as session:
        repository = InstructionRepository(session)
        before = await repository.get(agent_id, from_id)
        after = await repository.get(agent_id, to_id)
    # Calcul long sur de grands textes : hors de la boucle asyncio, l'API continue de répondre.
    blocks = await asyncio.to_thread(compare_contents, before.content, after.content)
    return InstructionComparison(
        from_version=_summary(before),
        to_version=_summary(after),
        identical=before.content_sha256 == after.content_sha256,
        blocks=blocks,
    )


@router.put(
    "/active",
    summary="Activer une version",
    responses=documented_errors(
        *BODY_ERRORS, *_VERSION_ERRORS, "internal_error", "instruction_integrity_error"
    ),
)
async def activate_instructions(
    agent_id: UUID, payload: InstructionActivate, services: ServicesDep
) -> AgentRead:
    """Change la seule référence active. Activer la version déjà active ne modifie rien."""
    async with services.transaction() as session:
        previous = await InstructionRepository(session).activate(agent_id, payload.version_id)
        agent = await AgentRepository(session).get(agent_id)
        if previous != payload.version_id:
            event = AuditEvent(
                actor=LOCAL_ACTOR,
                action="agent.instructions_activated",
                target=AuditTarget(type="agent", id=agent_id),
                version=agent.version,
                delta=field_changes(
                    {"active_instruction_version_id": previous},
                    {"active_instruction_version_id": payload.version_id},
                ),
            )
            await audit.append(session, event)
    return read_agent(agent)


@router.get(
    "/{version_id}",
    summary="Consulter une version",
    responses=documented_errors(*_VERSION_ERRORS, "internal_error", "instruction_integrity_error"),
)
async def get_instructions(
    agent_id: UUID, version_id: UUID, services: ServicesDep
) -> InstructionRead:
    """Le hash du contenu est vérifié à chaque lecture."""
    async with services.transaction() as session:
        version = await InstructionRepository(session).get(agent_id, version_id)
    return _read(version)


@router.post(
    "/{version_id}/restore",
    status_code=201,
    summary="Restaurer une version",
    responses={
        **_CREATED,
        **documented_errors(
            *BODY_ERRORS, *_VERSION_ERRORS, "internal_error", "instruction_integrity_error"
        ),
    },
)
async def restore_instructions(
    agent_id: UUID,
    version_id: UUID,
    payload: InstructionRestore,
    response: Response,
    services: ServicesDep,
) -> InstructionRead:
    """Crée une nouvelle version, non active, avec le même contenu. L'ancienne reste intacte."""
    async with services.transaction() as session:
        version = await InstructionRepository(session).restore(
            agent_id, version_id, author=LOCAL_ACTOR, comment=payload.comment
        )
        await audit.append(
            session,
            _created("agent.instructions_restored", version, response, restored_from=version_id),
        )
    return _read(version)
