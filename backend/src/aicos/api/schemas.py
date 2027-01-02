"""Schémas de l'API (TASK-038, TASK-017). Les règles de champ viennent du domaine."""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from pydantic_core import PydanticCustomError

from aicos.application.task_commands import TaskDraft
from aicos.domain.agents import AgentLevel, AgentProfile, AgentRecord, AgentState, AgentStatus
from aicos.domain.agents.instructions import (
    DEFAULT_INSTRUCTION_PAGE_SIZE,
    DiffBlock,
    InstructionComment,
    InstructionDraft,
    InstructionSummary,
    InstructionVersion,
)
from aicos.domain.agents.model import MAX_REASON_LENGTH
from aicos.domain.agents.model_config import DEFAULT_CONFIG_PAGE_SIZE, ModelConfigRecord
from aicos.domain.agents.permissions import (
    DEFAULT_PERMISSION_PAGE_SIZE,
    BusinessUnitCode,
    PermissionRecord,
)
from aicos.domain.agents.profile import (
    AvatarReference,
    DepartmentCode,
    Description,
    Items,
    ShortText,
    bounded_text,
)
from aicos.domain.agents.repository import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, MAX_SEARCH_LENGTH
from aicos.domain.tasks import TaskRecord
from aicos.governance.capabilities import Capability, RiskLevel, ScopeType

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

    state: AgentState | None = Field(
        None, description="État métier ; `deleted` n'a pas besoin de `include_deleted`."
    )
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


class InstructionCreate(InstructionDraft):
    """Nouvelle version d'instructions, conservée au caractère près."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"content": "Exemple d'instructions.", "comment": "Première version"}]
        }
    )


class InstructionRestore(BaseModel):
    """Restauration. Sans commentaire, la nouvelle version indique le numéro repris."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    comment: InstructionComment | None = None


class InstructionActivate(BaseModel):
    """Choix de la version active."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version_id: UUID = Field(description="Version de cet agent à activer.")


class InstructionRead(InstructionVersion):
    """Version d'instructions complète, immuable."""


class InstructionPage(BaseModel):
    """Page de versions sans leur contenu, la plus récente d'abord."""

    items: list[InstructionSummary]
    next_cursor: int | None = Field(
        description="À renvoyer dans `cursor` pour la page suivante ; `null` sur la dernière page."
    )


class InstructionListQuery(BaseModel):
    """Pagination de la liste des versions ; tout autre paramètre est refusé."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    limit: int = Field(
        DEFAULT_INSTRUCTION_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="Taille de page."
    )
    cursor: int | None = Field(
        None, ge=1, le=2**31 - 1, description="Valeur `next_cursor` de la page précédente."
    )


class InstructionComparison(BaseModel):
    """Différences ligne à ligne pour passer de `from_version` à `to_version`."""

    from_version: InstructionSummary
    to_version: InstructionSummary
    identical: bool
    blocks: list[DiffBlock]


Reason = Annotated[str, *bounded_text(MAX_REASON_LENGTH)]


class CapabilityRead(BaseModel):
    """Capacité du catalogue."""

    id: Capability
    description: str
    risk: RiskLevel
    scope: ScopeType = Field(description="Périmètre exigé à l'attribution.")


class PermissionGrant(BaseModel):
    """Attribution. L'acteur et la date sont posés par le backend."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        json_schema_extra={
            "examples": [
                {
                    "capability": "tasks.read",
                    "business_unit": "exemple",
                    "reason": "Exemple de motif.",
                }
            ]
        },
    )

    capability: Capability
    business_unit: BusinessUnitCode = Field(
        description="Code exact d'une Business Unit ; ni joker, ni « toutes »."
    )
    reason: Reason


class AgentStateChange(BaseModel):
    """Désactivation ou réactivation, avec son motif."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: Reason


class AgentDelete(AgentStateChange):
    """Suppression logique, définitive."""

    # Un littéral accepterait aussi ``1``, égal à ``True`` en Python.
    confirm: Annotated[
        Literal[True], BeforeValidator(lambda value: value if value is True else None)
    ] = Field(description="Confirmation explicite : `true` obligatoire.")


class PermissionRevoke(BaseModel):
    """Révocation, définitive pour cette attribution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: Reason


class PermissionPage(BaseModel):
    """Page de permissions, la plus récente d'abord."""

    items: list[PermissionRecord]
    next_cursor: UUID | None = Field(
        description="À renvoyer dans `cursor` pour la page suivante ; `null` sur la dernière page."
    )


class PermissionListQuery(BaseModel):
    """Pagination des permissions ; tout autre paramètre est refusé."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    history: bool = Field(False, description="Inclure les permissions révoquées.")
    limit: int = Field(
        DEFAULT_PERMISSION_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="Taille de page."
    )
    cursor: UUID | None = Field(None, description="Valeur `next_cursor` de la page précédente.")


class PermissionCheckQuery(BaseModel):
    """Action à vérifier. Une capacité inconnue donne un refus, pas une erreur."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    capability: Annotated[str, Field(max_length=64)]
    business_unit: BusinessUnitCode


class ModelConfigPage(BaseModel):
    """Page de configurations de modèle, la plus récente d'abord."""

    items: list[ModelConfigRecord]
    next_cursor: int | None = Field(
        description="À renvoyer dans `cursor` pour la page suivante ; `null` sur la dernière page."
    )


class ModelConfigListQuery(BaseModel):
    """Pagination des configurations ; tout autre paramètre est refusé."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    limit: int = Field(
        DEFAULT_CONFIG_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="Taille de page."
    )
    cursor: int | None = Field(
        None, ge=1, le=2**31 - 1, description="Valeur `next_cursor` de la page précédente."
    )


class TaskCreate(TaskDraft):
    """Création : état, version, auteur et dates sont posés par le backend."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "title": "Exemple de tâche",
                    "description": "Texte d'exemple.",
                    "expected_deliverable": "Exemple de livrable.",
                    "priority": "high",
                    "due_at": "2030-01-31T17:00:00Z",
                    "business_unit": "hq",
                }
            ]
        }
    )


class TaskRead(TaskRecord):
    """Tâche renvoyée par l'API ; la Business Unit y figure par son code."""

    business_unit_id: UUID = Field(exclude=True)
    business_unit: BusinessUnitCode

    @classmethod
    def of(cls, task: TaskRecord, *, business_unit: str) -> Self:
        return cls(**task.model_dump(), business_unit=business_unit)
