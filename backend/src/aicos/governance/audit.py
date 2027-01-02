"""Audit des mutations : événement, règles de conservation et écriture (TS-029, TS-072).

``append`` s'appelle dans la transaction de la mutation, en dernier : si l'audit échoue, la mutation
est annulée. Chaque nouvelle commande du CEO ajoute son événement dans sa propre story.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from aicos.domain.agents.ids import uuid7
from aicos.governance.audit_chain import Checkpoint, append_entry
from aicos.logs import current_correlation_id, mask_secrets

# Pas d'authentification avant E1 : l'acteur est fixé ici, jamais lu dans la requête.
LOCAL_ACTOR = "ceo-local"

# Seuls champs dont la valeur est conservée (TS-072 CA2). De tout autre champ, connu ou futur, il ne
# reste que le nom : en ajouter un ici est une décision de confidentialité.
KEPT_FIELDS = frozenset(
    {
        "state",
        "level",
        "department",
        "supervisor_id",
        "external_budget_cents",
        "provider",
        "model",
        "model_id",
        "model_config_id",
        "temperature",
        "max_output_tokens",
        "capability",
        "business_unit",
        # Identifiants de version, et empreinte à la place du texte des instructions.
        "active_instruction_version_id",
        "restored_from",
        "content_sha256",
        "agent_id",
        "task_id",
    }
)


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AuditTarget(_Frozen):
    type: str
    id: UUID


class FieldChange(_Frozen):
    before: Any
    after: Any


class AuditEvent(_Frozen):
    """Mutation à auditer. ``delta`` ne contient que les champs réellement modifiés."""

    id: UUID = Field(default_factory=uuid7)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    # Même identifiant que les logs de la requête (TS-070).
    correlation_id: UUID | None = Field(default_factory=current_correlation_id)
    actor: str
    action: str
    target: AuditTarget
    version: int
    reason: str | None = None
    # Repères inchangés, utiles pour lire l'événement seul (agent concerné, capacité…).
    context: dict[str, str] = Field(default_factory=dict)
    delta: dict[str, FieldChange]


def stored_event(event: AuditEvent) -> dict[str, Any]:
    """Ce qui est réellement écrit : valeurs de ``KEPT_FIELDS``, sinon le nom du champ seul."""
    return {
        "id": str(event.id),
        "occurred_at": _plain(event.occurred_at),
        "correlation_id": _plain(event.correlation_id),
        "actor": event.actor,
        "action": event.action,
        "target": {"type": event.target.type, "id": str(event.target.id)},
        "version": event.version,
        "reason": None if event.reason is None else mask_secrets(event.reason),
        "context": {key: value for key, value in event.context.items() if key in KEPT_FIELDS},
        "changes": {
            name: {"before": _plain(change.before), "after": _plain(change.after)}
            for name, change in event.delta.items()
            if name in KEPT_FIELDS
        },
        "changed_without_value": sorted(
            name for name in (event.delta.keys() | event.context.keys()) if name not in KEPT_FIELDS
        ),
    }


def _plain(value: object) -> object:
    """Valeur admise par l'encodage canonique ; tout autre type est refusé."""
    if isinstance(value, Enum):
        value = value.value
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, float):
        # Texte exact : l'écriture d'un flottant varie d'un langage à l'autre.
        return repr(value)
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat(timespec="microseconds")
    raise TypeError(f"valeur non auditable : {type(value).__name__}")


async def append(session: AsyncSession, event: AuditEvent) -> Checkpoint:
    """Écrit l'événement dans ``audit_log``, dans la transaction de la mutation."""
    return await append_entry(session, stored_event(event))


def field_changes(
    before: Mapping[str, object] | None, after: Mapping[str, object]
) -> dict[str, FieldChange]:
    """Champs de ``after`` dont la valeur diffère de ``before`` (``None`` pour une création)."""
    previous = before or {}
    return {
        field: FieldChange(before=previous.get(field), after=value)
        for field, value in after.items()
        if value != previous.get(field)
    }
