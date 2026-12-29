"""Profil d'un agent : champs modifiables, leur validation, et la vue en lecture seule."""

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
)

from aicos.domain.agents.enums import AgentLevel, AgentState, AgentStatus
from aicos.domain.agents.errors import InvalidAgentError
from aicos.domain.agents.model import AVATAR_PATTERN, DEPARTMENT_PATTERN

MAX_LIST_ITEMS = 50
MAX_ITEM_LENGTH = 500


def reject_nul(value: str) -> str:
    if "\x00" in value:  # refusé par PostgreSQL dans tout texte
        raise ValueError("caractère NUL interdit")
    return value


def bounded_text(max_length: int) -> tuple[StringConstraints, AfterValidator]:
    """Espaces de bord retirés avant le contrôle de longueur : « non vide » exclut les blancs."""
    constraints = StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)
    return constraints, AfterValidator(reject_nul)


# Types des champs du profil, partagés avec les schémas de l'API : une règle, un seul endroit.
ShortText = Annotated[str, *bounded_text(120)]
DepartmentCode = Annotated[str, Field(max_length=64, pattern=DEPARTMENT_PATTERN)]
Description = Annotated[str, *bounded_text(2000)]
Items = Annotated[
    list[Annotated[str, *bounded_text(MAX_ITEM_LENGTH)]], Field(max_length=MAX_LIST_ITEMS)
]
AvatarReference = Annotated[str, Field(max_length=255, pattern=AVATAR_PATTERN)]


class AgentProfile(BaseModel):
    """Liste blanche des champs que la création et la modification peuvent renseigner."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: ShortText
    job_title: ShortText
    department: DepartmentCode | None = None
    level: AgentLevel
    description: Description
    responsibilities: Items = Field(default_factory=list)
    objectives: Items = Field(default_factory=list)
    avatar: AvatarReference | None = None
    supervisor_id: UUID | None = None


class AgentRecord(BaseModel):
    """Agent tel que lu en base, immuable. Champs explicites : rien d'autre n'est sérialisé."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: UUID
    name: str
    job_title: str
    department: str | None
    level: AgentLevel
    description: str
    responsibilities: list[str]
    objectives: list[str]
    avatar: str | None
    supervisor_id: UUID | None
    model_config_id: UUID | None
    active_instruction_version_id: UUID | None
    external_budget_cents: int
    state: AgentState
    status: AgentStatus
    version: int
    created_at: datetime
    updated_at: datetime
    disabled_at: datetime | None
    disabled_by: str | None
    disabled_reason: str | None
    deleted_at: datetime | None
    deleted_by: str | None
    deleted_reason: str | None


def reject_foreign_fields(data: Mapping[str, object]) -> None:
    """Refuse tout champ hors profil, en distinguant champ protégé et champ inconnu."""
    errors = {
        str(field): "champ protégé" if field in AgentRecord.model_fields else "champ inconnu"
        for field in data
        if field not in AgentProfile.model_fields
    }
    if errors:
        raise InvalidAgentError(errors)


def validate_profile(data: Mapping[str, object]) -> AgentProfile:
    """Valide un profil complet ; lève ``InvalidAgentError`` avec un motif par champ."""
    reject_foreign_fields(data)
    try:
        return AgentProfile.model_validate(dict(data))
    except ValidationError as exc:
        # Seuls le champ et le motif sont repris, jamais la valeur reçue.
        errors = {".".join(map(str, error["loc"])): error["msg"] for error in exc.errors()}
    raise InvalidAgentError(errors)
