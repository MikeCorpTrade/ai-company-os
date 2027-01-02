"""Forme d'erreur unique de l'API (TS-029).

Aucune réponse ne recopie une valeur reçue (le 422 par défaut de FastAPI renvoie ``input``), ni une
URL, du SQL ou une trace.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from aicos.api.schemas import NO_CHANGE
from aicos.application.task_commands import AssigneeProblem, InvalidAssigneeError
from aicos.domain.agents import (
    AgentHasSubordinatesError,
    AgentNameTakenError,
    AgentNotFoundError,
    AgentVersionConflictError,
    InstructionIntegrityError,
    InstructionVersionNotFoundError,
    InvalidAgentError,
    InvalidSupervisorError,
    ModelRefusedError,
    PermissionAlreadyGrantedError,
    PermissionAlreadyRevokedError,
    PermissionNotFoundError,
)
from aicos.domain.llm_catalog import ModelState
from aicos.domain.tasks import BusinessUnitNotFoundError, CreationKeyReusedError

logger = logging.getLogger(__name__)

MAX_FIELD_NAME_LENGTH = 100


class FieldError(BaseModel):
    field: str | None = Field(
        description="Champ ou paramètre fautif (`responsibilities.0`) ; `null` : tout le corps."
    )
    message: str


class ApiError(BaseModel):
    """Corps de toutes les réponses d'erreur."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(description="Code stable, destiné aux programmes.")
    message: str = Field(description="Message en français, sans valeur reçue.")
    fields: list[FieldError] = Field(default_factory=list)
    current_version: int | None = Field(
        None, description="Version actuelle, renseignée pour `agent_version_conflict` seulement."
    )


class DatabaseUnavailableError(Exception):
    """Base injoignable ou connexion perdue."""


class DatabaseFailureError(Exception):
    """Erreur inattendue de la base, déjà journalisée sans SQL ni paramètres."""


# Statut, code et message de chaque erreur ; sert aux réponses et à la documentation OpenAPI.
_ERRORS: dict[str, tuple[int, str]] = {
    "bad_request": (400, "Corps de requête illisible"),
    "host_not_allowed": (403, "En-tête Host non autorisé"),
    "origin_not_allowed": (403, "Origine non autorisée"),
    "not_found": (404, "Ressource introuvable"),
    "agent_not_found": (404, "Agent introuvable"),
    "instruction_version_not_found": (404, "Version d'instructions introuvable"),
    "permission_not_found": (404, "Permission introuvable"),
    "method_not_allowed": (405, "Méthode non autorisée"),
    "agent_version_conflict": (409, "L'agent a été modifié depuis sa lecture"),
    "agent_name_taken": (409, "Un agent non supprimé porte déjà ce nom"),
    "agent_has_subordinates": (
        409,
        "Cet agent en supervise d'autres : changez d'abord leur superviseur",
    ),
    "permission_already_granted": (409, "Cette permission est déjà accordée"),
    "permission_already_revoked": (409, "Cette permission est déjà révoquée"),
    "idempotency_key_reused": (409, "Cette clé d'idempotence a servi à une autre demande"),
    "payload_too_large": (413, "Corps de requête trop volumineux"),
    "unsupported_media_type": (415, "Le corps doit être envoyé en application/json"),
    "validation_error": (422, "Requête invalide"),
    "invalid_supervisor": (422, "Superviseur invalide"),
    "unknown_model": (422, "Modèle absent du catalogue"),
    "model_disabled": (422, "Modèle ou fournisseur désactivé"),
    "paid_model_refused": (422, "Modèle payant refusé"),
    "unknown_business_unit": (422, "Business Unit inconnue"),
    "invalid_assignee": (422, "Agent non assignable"),
    "internal_error": (500, "Erreur interne"),
    "instruction_integrity_error": (500, "Version d'instructions altérée"),
    "service_unavailable": (503, "Base de données indisponible"),
}
_HTTP_CODES = {
    400: "bad_request",
    404: "not_found",
    405: "method_not_allowed",
    413: "payload_too_large",
}


def error_response(
    code: str,
    *,
    fields: Sequence[FieldError] = (),
    current_version: int | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    status, message = _ERRORS[code]
    error = ApiError(
        code=code, message=message, fields=list(fields), current_version=current_version
    )
    return JSONResponse(error.model_dump(), status_code=status, headers=headers)


def documented_errors(*codes: str) -> dict[int | str, dict[str, Any]]:
    """Section ``responses`` d'OpenAPI pour ces codes, avec un exemple par code."""
    responses: dict[int | str, dict[str, Any]] = {}
    for code in codes:
        status, message = _ERRORS[code]
        response = responses.setdefault(
            status,
            {
                "model": ApiError,
                "description": "",
                "content": {"application/json": {"examples": {}}},
            },
        )
        response["description"] = " ou ".join(filter(None, [response["description"], message]))
        example = ApiError(
            code=code,
            message=message,
            current_version=2 if code == "agent_version_conflict" else None,
        )
        response["content"]["application/json"]["examples"][code] = {"value": example.model_dump()}
    return responses


# Motifs en français par type d'erreur Pydantic ; les bornes viennent du schéma, pas de la requête.
_REASONS: dict[str, Callable[[Mapping[str, Any]], str]] = {
    "missing": lambda _: "champ obligatoire",
    "extra_forbidden": lambda _: "champ inconnu ou non modifiable par cette opération",
    "string_type": lambda _: "texte attendu",
    "string_too_short": lambda _: "ne peut pas être vide",
    "string_too_long": lambda ctx: f"{ctx['max_length']} caractères au maximum",
    "string_pattern_mismatch": lambda _: "format invalide",
    "too_long": lambda ctx: f"{ctx['max_length']} éléments au maximum",
    "list_type": lambda _: "liste attendue",
    "enum": lambda ctx: f"valeurs autorisées : {str(ctx['expected']).replace(' or ', ' ou ')}",
    "uuid_type": lambda _: "UUID attendu",
    "uuid_parsing": lambda _: "UUID attendu",
    "int_type": lambda _: "entier attendu",
    "int_parsing": lambda _: "entier attendu",
    "bool_parsing": lambda _: "booléen attendu",
    "greater_than_equal": lambda ctx: f"doit être supérieur ou égal à {ctx['ge']}",
    "literal_error": lambda ctx: f"valeur attendue : {ctx['expected'].lower()}",
    "less_than_equal": lambda ctx: f"doit être inférieur ou égal à {ctx['le']}",
    "model_attributes_type": lambda _: "objet JSON attendu",
    "datetime_type": lambda _: "date et heure ISO 8601 attendues",
    "datetime_parsing": lambda _: "date et heure ISO 8601 attendues",
    "datetime_from_date_parsing": lambda _: "date et heure ISO 8601 attendues",
    "timezone_aware": lambda _: "fuseau horaire obligatoire",
    "json_invalid": lambda _: "JSON invalide",
    NO_CHANGE: lambda _: "aucun champ à modifier",
}


def _field_error(error: Mapping[str, Any]) -> FieldError:
    kind = error["type"]
    # loc = (origine, champ, index…) ; pour un JSON invalide, le reste est une position.
    path = () if kind == "json_invalid" else error["loc"][1:]
    # Un nom de champ inconnu vient du client : borné, et toujours encodable en UTF-8.
    field = ".".join(map(str, path))[:MAX_FIELD_NAME_LENGTH].encode(errors="replace").decode()
    reason = _REASONS.get(kind)
    message = reason(error.get("ctx") or {}) if reason else "valeur invalide"
    return FieldError(field=field or None, message=message)


async def _on_validation_error(_: Request, exc: Exception) -> JSONResponse:
    errors = cast(RequestValidationError, exc).errors()
    return error_response("validation_error", fields=[_field_error(error) for error in errors])


async def _on_invalid_agent(_: Request, exc: Exception) -> JSONResponse:
    errors = cast(InvalidAgentError, exc).errors
    return error_response(
        "validation_error",
        fields=[FieldError(field=field, message=reason) for field, reason in errors.items()],
    )


async def _on_invalid_supervisor(_: Request, exc: Exception) -> JSONResponse:
    return error_response(
        "invalid_supervisor", fields=[FieldError(field="supervisor_id", message=str(exc))]
    )


async def _on_not_found(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("agent_not_found")


async def _on_instructions_not_found(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("instruction_version_not_found")


async def _on_subordinates(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("agent_has_subordinates")


async def _on_permission_not_found(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("permission_not_found")


async def _on_permission_granted(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("permission_already_granted")


async def _on_permission_revoked(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("permission_already_revoked")


_MODEL_CODES = {
    ModelState.UNKNOWN_MODEL: "unknown_model",
    ModelState.PAID_REFUSED: "paid_model_refused",
}


async def _on_model_refused(_: Request, exc: Exception) -> JSONResponse:
    code = _MODEL_CODES.get(cast(ModelRefusedError, exc).state, "model_disabled")
    return error_response(code, fields=[FieldError(field="model_id", message=_ERRORS[code][1])])


async def _on_instructions_altered(_: Request, exc: Exception) -> JSONResponse:
    version_id = cast(InstructionIntegrityError, exc).version_id
    logger.error("instruction.integrity_error", extra={"instruction_version_id": version_id})
    return error_response("instruction_integrity_error")


async def _on_unknown_unit(_: Request, _exc: Exception) -> JSONResponse:
    return error_response(
        "unknown_business_unit", fields=[FieldError(field="business_unit", message="inconnue")]
    )


_ASSIGNEE_MESSAGES = {
    AssigneeProblem.NOT_FOUND: "agent introuvable",
    AssigneeProblem.DISABLED: "agent désactivé",
    AssigneeProblem.NOT_AUTHORIZED: "permission `tasks.read` absente sur cette Business Unit",
}


async def _on_invalid_assignee(_: Request, exc: Exception) -> JSONResponse:
    message = _ASSIGNEE_MESSAGES[cast(InvalidAssigneeError, exc).problem]
    return error_response(
        "invalid_assignee", fields=[FieldError(field="assignee_id", message=message)]
    )


async def _on_key_reused(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("idempotency_key_reused")


async def _on_name_taken(_: Request, _exc: Exception) -> JSONResponse:
    return error_response(
        "agent_name_taken", fields=[FieldError(field="name", message="nom déjà utilisé")]
    )


async def _on_version_conflict(_: Request, exc: Exception) -> JSONResponse:
    return error_response(
        "agent_version_conflict", current_version=cast(AgentVersionConflictError, exc).current
    )


async def _on_http_exception(_: Request, exc: Exception) -> JSONResponse:
    error = cast(HTTPException, exc)
    code = _HTTP_CODES.get(error.status_code, "internal_error")
    return error_response(code, headers=error.headers)


async def _on_unavailable(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("service_unavailable")


async def _on_failure(_: Request, _exc: Exception) -> JSONResponse:
    return error_response("internal_error")


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(InvalidAgentError, _on_invalid_agent)
    app.add_exception_handler(InvalidSupervisorError, _on_invalid_supervisor)
    app.add_exception_handler(AgentNotFoundError, _on_not_found)
    app.add_exception_handler(InstructionVersionNotFoundError, _on_instructions_not_found)
    app.add_exception_handler(InstructionIntegrityError, _on_instructions_altered)
    app.add_exception_handler(AgentHasSubordinatesError, _on_subordinates)
    app.add_exception_handler(PermissionNotFoundError, _on_permission_not_found)
    app.add_exception_handler(PermissionAlreadyGrantedError, _on_permission_granted)
    app.add_exception_handler(PermissionAlreadyRevokedError, _on_permission_revoked)
    app.add_exception_handler(ModelRefusedError, _on_model_refused)
    app.add_exception_handler(AgentNameTakenError, _on_name_taken)
    app.add_exception_handler(AgentVersionConflictError, _on_version_conflict)
    app.add_exception_handler(BusinessUnitNotFoundError, _on_unknown_unit)
    app.add_exception_handler(InvalidAssigneeError, _on_invalid_assignee)
    app.add_exception_handler(CreationKeyReusedError, _on_key_reused)
    app.add_exception_handler(HTTPException, _on_http_exception)
    app.add_exception_handler(DatabaseUnavailableError, _on_unavailable)
    app.add_exception_handler(DatabaseFailureError, _on_failure)
    # Dernier recours : ``CorrelationMiddleware`` journalise et traite déjà ces exceptions.
    app.add_exception_handler(Exception, _on_failure)
