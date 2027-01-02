"""Endpoints des tâches (US-020). Lecture : US-021 ; assignation : US-022."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Response

from aicos.api.agents import BODY_ERRORS, COMMON_ERRORS
from aicos.api.errors import documented_errors
from aicos.api.schemas import TaskCreate, TaskRead
from aicos.api.services import ServicesDep
from aicos.application.task_commands import create_task
from aicos.governance.audit import LOCAL_ACTOR

router = APIRouter(prefix="/tasks", tags=["tasks"], responses=COMMON_ERRORS)

IdempotencyKey = Annotated[
    UUID,
    Header(
        alias="Idempotency-Key",
        description="UUID choisi par l'appelant, un par tâche à créer. Conservé sans limite de"
        " durée : répéter la même demande ne crée rien.",
    ),
]
_LOCATION = {"Location": {"description": "Chemin de la tâche", "schema": {"type": "string"}}}


@router.post(
    "",
    status_code=201,
    summary="Créer une tâche",
    responses={
        200: {
            "model": TaskRead,
            "description": "Demande déjà traitée : tâche dans son état actuel",
            "headers": _LOCATION,
        },
        201: {"description": "Tâche créée", "headers": _LOCATION},
        **documented_errors(
            *BODY_ERRORS,
            "idempotency_key_reused",
            "validation_error",
            "unknown_business_unit",
            "invalid_assignee",
        ),
    },
)
async def post_task(
    payload: TaskCreate, key: IdempotencyKey, response: Response, services: ServicesDep
) -> TaskRead:
    """La tâche naît en `backlog`, ou `assigned` si un agent est fourni.

    Un agent qui ne peut pas travailler (aucune instruction active, aucun modèle utilisable) laisse
    la tâche en `blocked`, avec le motif. Un agent absent, désactivé ou sans `tasks.read` sur la
    Business Unit fait refuser la création.
    """
    async with services.transaction() as session:
        task, created = await create_task(session, payload, actor=LOCAL_ACTOR, key=key)
    response.status_code = 201 if created else 200
    response.headers["Location"] = f"/tasks/{task.id}"
    return TaskRead.of(task, business_unit=payload.business_unit)
