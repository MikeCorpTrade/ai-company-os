"""Audit des mutations : événement, port ``AuditSink`` et implémentation en logs JSON (TS-029).

Limite assumée jusqu'à TS-072 (journal ``audit_log`` en base) : l'événement est émis juste après le
commit, donc un arrêt du processus entre les deux le perd.
"""

import json
import logging
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, TextIO
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from aicos.logs import current_correlation_id

# Pas d'authentification avant E1 : l'acteur est fixé ici, jamais lu dans la requête.
LOCAL_ACTOR = "ceo-local"


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AuditTarget(_Frozen):
    type: str
    id: UUID


class FieldChange(_Frozen):
    before: Any
    after: Any


class AuditEvent(_Frozen):
    """Mutation validée en base. ``delta`` ne contient que les champs réellement modifiés."""

    type: Literal["audit"] = "audit"
    id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    # Même identifiant que les logs de la requête (TS-070).
    correlation_id: UUID | None = Field(default_factory=current_correlation_id)
    actor: str
    action: str
    target: AuditTarget
    version: int
    # Repères inchangés, utiles pour lire l'événement seul (agent concerné, capacité…).
    context: dict[str, str] = Field(default_factory=dict)
    delta: dict[str, FieldChange]


class AuditSink(Protocol):
    """Destination des événements. Appelée après le commit : une implémentation ne lève pas."""

    def record(self, event: AuditEvent) -> None: ...


class JsonLogAuditSink:
    """Écrit chaque événement sur une ligne JSON (sortie standard par défaut)."""

    def __init__(self, stream: TextIO | None = None) -> None:
        # Logger volontairement hors de la hiérarchie globale : ni doublon par propagation, ni
        # niveau ou désactivation hérités de la configuration de journalisation d'uvicorn.
        self._logger = logging.Logger("aicos.audit", logging.INFO)
        self._logger.addHandler(logging.StreamHandler(stream or sys.stdout))

    def record(self, event: AuditEvent) -> None:
        # ASCII seul : sauts de ligne (U+2028 compris) et séquences de terminal sont échappés, un
        # texte de profil ne peut donc pas fabriquer une fausse ligne.
        line = json.dumps(event.model_dump(mode="json"), ensure_ascii=True)
        self._logger.info("%s", line)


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
