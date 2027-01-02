"""Énumérations des runs (ADR-0021 §3)."""

from enum import IntEnum, StrEnum


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    # Reprise prévue : quota, approbation ou nouvel essai.
    WAITING = "waiting"
    # Attend une décision humaine.
    BLOCKED = "blocked"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunPriority(IntEnum):
    """Rang dans la file : le plus élevé passe d'abord."""

    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3


class StopOutcome(StrEnum):
    """Effet d'une demande d'arrêt."""

    # La tâche n'a aucun run à arrêter.
    NO_RUN = "no_run"
    # Le run est clos.
    CANCELLED = "cancelled"
    # Le run tourne : le worker le clora.
    REQUESTED = "requested"
