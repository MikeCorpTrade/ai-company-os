"""Catalogue des capacités qu'un agent peut recevoir (TS-036, ADR-0008).

Une capacité absente d'ici est refusée. En ajouter une exige une revue de sécurité. Aucune capacité
ne touche à l'argent, aux emails, à la publication ni à la gouvernance (permissions, budgets).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class Capability(StrEnum):
    """Identifiants stables : enregistrés en base et dans l'audit, jamais renommés ni réutilisés."""

    TASKS_READ = "tasks.read"
    TASKS_CREATE = "tasks.create"
    TASKS_RETRY = "tasks.retry"
    MEMORY_READ = "memory.read"
    APPROVALS_REQUEST = "approvals.request"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ScopeType(StrEnum):
    """Nature du périmètre exigé à l'attribution."""

    BUSINESS_UNIT = "business_unit"


@dataclass(frozen=True)
class CapabilityInfo:
    description: str
    risk: RiskLevel
    scope: ScopeType = ScopeType.BUSINESS_UNIT


CATALOG: Mapping[Capability, CapabilityInfo] = {
    Capability.TASKS_READ: CapabilityInfo(
        "Lire les tâches de la Business Unit.",
        RiskLevel.LOW,
    ),
    Capability.TASKS_CREATE: CapabilityInfo(
        "Créer des tâches dans la Business Unit.",
        RiskLevel.MEDIUM,
    ),
    Capability.TASKS_RETRY: CapabilityInfo(
        "Relancer une tâche en échec de la Business Unit, sans pouvoir l'assigner.",
        RiskLevel.MEDIUM,
    ),
    Capability.MEMORY_READ: CapabilityInfo(
        "Lire la mémoire de la Business Unit.",
        RiskLevel.LOW,
    ),
    Capability.APPROVALS_REQUEST: CapabilityInfo(
        "Demander une approbation au CEO, sans pouvoir l'accorder.",
        RiskLevel.LOW,
    ),
}
