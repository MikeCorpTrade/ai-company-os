"""Schémas de l'API agents (TASK-038). Les règles de champ viennent du domaine (``profile.py``)."""

from typing import Annotated, Any, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from aicos.domain.agents import AgentLevel, AgentProfile, AgentRecord, AgentStatus
from aicos.domain.agents.profile import (
    AvatarReference,
    DepartmentCode,
    Description,
    Items,
    ShortText,
)
from aicos.domain.agents.repository import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, MAX_SEARCH_LENGTH

NO_CHANGE = "no_change"

# Champ facultatif sans valeur par défaut publiée dans OpenAPI : omis, il n'est pas lu (voir
# ``AgentUpdate.changes``) ; ``null`` n'est accepté que si le type du champ l'autorise.
_OMITTED: Any = Field(default_factory=lambda: None)

_EXAMPLE_PROFILE: dict[str, Any] = {
    "name": "Exemple d'agent",
    "job_title": "Exemple de fonction",
    "department": "exemple",
    "level": "specialist",
    "description": "Texte d'exemple.",
    "responsibilities": ["Exemple de responsabilité"],
    "objectives": [],
}


class AgentCreate(AgentProfile):
    """Création : champs du profil. Statut, version et dates sont posés par le backend."""

    model_config = ConfigDict(json_schema_extra={"examples": [_EXAMPLE_PROFILE]})


class AgentUpdate(BaseModel):
    """Modification partielle : un champ omis est inchangé, ``null`` efface un champ facultatif."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        json_schema_extra={
            "examples": [{"expected_version": 1, "job_title": "Autre exemple de fonction"}]
        },
    )

    expected_version: Annotated[int, Field(strict=True, ge=1)] = Field(
        description="Version lue par l'appelant ; si elle n'est plus actuelle, réponse 409."
    )
    name: ShortText = _OMITTED
    job_title: ShortText = _OMITTED
    department: DepartmentCode | None = _OMITTED
    level: AgentLevel = _OMITTED
    description: Description = _OMITTED
    responsibilities: Items = _OMITTED
    objectives: Items = _OMITTED
    avatar: AvatarReference | None = _OMITTED
    supervisor_id: UUID | None = _OMITTED

    @model_validator(mode="after")
    def _has_changes(self) -> Self:
        if not self.changes():
            raise PydanticCustomError(NO_CHANGE, "aucun champ à modifier")
        return self

    def changes(self) -> dict[str, object]:
        """Champs présents dans la requête, y compris ceux à ``null``."""
        return self.model_dump(exclude_unset=True, exclude={"expected_version"})


class AgentRead(AgentRecord):
    """Agent renvoyé par l'API. Aucun secret, aucune permission."""


class AgentPage(BaseModel):
    """Page d'agents, triée par identifiant."""

    items: list[AgentRead]
    next_cursor: UUID | None = Field(
        description="À renvoyer dans `cursor` pour la page suivante ; `null` sur la dernière page."
    )


class AgentListQuery(BaseModel):
    """Filtres et pagination de la liste ; tout autre paramètre est refusé."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: AgentStatus | None = Field(None, description="Statut runtime.")
    department: DepartmentCode | None = Field(None, description="Code exact du département.")
    level: AgentLevel | None = Field(None, description="Niveau hiérarchique.")
    supervisor_id: UUID | None = Field(None, description="Superviseur direct.")
    search: (
        Annotated[
            str, StringConstraints(strip_whitespace=True), Field(max_length=MAX_SEARCH_LENGTH)
        ]
        | None
    ) = Field(None, description="Texte contenu dans le nom ou la fonction, casse ignorée.")
    include_deleted: bool = Field(False, description="Inclure les agents supprimés.")
    limit: int = Field(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="Taille de page.")
    cursor: UUID | None = Field(None, description="Valeur `next_cursor` de la page précédente.")
