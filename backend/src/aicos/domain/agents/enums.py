"""Énumérations des agents, stockées en ``varchar`` + ``CHECK`` (pas d'enum natif PostgreSQL)."""

from enum import StrEnum


class AgentLevel(StrEnum):
    """Niveau hiérarchique de l'agent."""

    EXECUTIVE = "executive"
    LEAD = "lead"
    SPECIALIST = "specialist"


class AgentState(StrEnum):
    """État métier, décidé par le CEO (TS-034). Indépendant du statut runtime."""

    ACTIVE = "active"
    DISABLED = "disabled"
    DELETED = "deleted"


class AgentStatus(StrEnum):
    """Statut runtime, posé uniquement par le runtime (transitions : TS-020)."""

    IDLE = "idle"
    THINKING = "thinking"
    WORKING = "working"
    WAITING = "waiting"
    BLOCKED = "blocked"
    ERROR = "error"
    OFFLINE = "offline"


class StatusSource(StrEnum):
    """Ce qui a provoqué un changement de statut."""

    HEARTBEAT = "heartbeat"
    # Exécution d'un run (TS-024, TS-040).
    RUN = "run"
