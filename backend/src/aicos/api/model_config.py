"""Endpoints du modèle LLM d'un agent (TS-037, US-016). Aucun n'appelle un fournisseur."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from aicos.api.agents import BODY_ERRORS, COMMON_ERRORS
from aicos.api.errors import documented_errors
from aicos.api.schemas import ModelConfigListQuery, ModelConfigPage
from aicos.api.services import ServicesDep
from aicos.domain.agents.model_config import (
    AgentModel,
    ModelChoice,
    ModelConfigRecord,
    choose_model,
    get_agent_model,
    list_model_configs,
)
from aicos.domain.llm_catalog import CatalogModel, ModelState, list_models
from aicos.governance import audit
from aicos.governance.audit import LOCAL_ACTOR, AuditEvent, AuditTarget, field_changes

router = APIRouter(tags=["models"], responses=COMMON_ERRORS)

_AUDITED = {"provider", "model", "model_id", "temperature", "max_output_tokens"}


def _facts(config: ModelConfigRecord) -> dict[str, object]:
    return {"model_config_id": config.id, **config.model_dump(include=_AUDITED)}


@router.get("/models", summary="Lister les modèles du catalogue")
async def list_catalog(services: ServicesDep) -> list[CatalogModel]:
    """Modèles refusés compris, avec le motif. Vide tant qu'aucun fournisseur n'est choisi."""
    async with services.transaction() as session:
        return list(await list_models(session))


@router.get(
    "/agents/{agent_id}/model",
    summary="Consulter le modèle d'un agent",
    responses=documented_errors("agent_not_found"),
)
async def get_model(agent_id: UUID, services: ServicesDep) -> AgentModel:
    """`state` dit si le modèle est utilisable maintenant, même s'il a été choisi avant."""
    async with services.transaction() as session:
        return await get_agent_model(session, agent_id)


@router.put(
    "/agents/{agent_id}/model",
    summary="Choisir le modèle d'un agent",
    responses=documented_errors(
        *BODY_ERRORS,
        "agent_not_found",
        "validation_error",
        "unknown_model",
        "model_disabled",
        "paid_model_refused",
    ),
)
async def put_model(agent_id: UUID, payload: ModelChoice, services: ServicesDep) -> AgentModel:
    """Crée une configuration et l'active. Les précédentes restent dans l'historique."""
    async with services.transaction() as session:
        previous, current = await choose_model(session, agent_id, payload, author=LOCAL_ACTOR)
        if previous is None or previous.id != current.id:
            event = AuditEvent(
                actor=LOCAL_ACTOR,
                action="agent.model_changed",
                target=AuditTarget(type="agent", id=agent_id),
                version=current.number,
                delta=field_changes(
                    None if previous is None else _facts(previous), _facts(current)
                ),
            )
            await audit.append(session, event)
    return AgentModel(config=current, state=ModelState.AVAILABLE)


@router.get(
    "/agents/{agent_id}/model/history",
    summary="Lister les configurations de modèle d'un agent",
    responses=documented_errors("agent_not_found"),
)
async def list_configs(
    agent_id: UUID, query: Annotated[ModelConfigListQuery, Query()], services: ServicesDep
) -> ModelConfigPage:
    """De la plus récente à la plus ancienne."""
    async with services.transaction() as session:
        # Une de plus que demandé : dit s'il existe une page suivante.
        found = await list_model_configs(
            session, agent_id, limit=query.limit + 1, before_number=query.cursor
        )
    items = list(found[: query.limit])
    return ModelConfigPage(
        items=items, next_cursor=items[-1].number if len(found) > query.limit else None
    )
