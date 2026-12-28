"""Énumérations des agents, stockées en ``varchar`` + ``CHECK`` (pas d'enum natif PostgreSQL)."""

from enum import StrEnum


class AgentLevel(StrEnum):
    """Niveau hiérarchique de l'agent."""

    EXECUTIVE = "executive"
    LEAD = "lead"
    SPECIALIST = "specialist"


class AgentStatus(StrEnum):
    """Statut runtime, posé uniquement par le runtime (transitions : TS-020)."""

    IDLE = "idle"
    THINKING = "thinking"
    WORKING = "working"
    WAITING = "waiting"
    BLOCKED = "blocked"
    ERROR = "error"
    OFFLINE = "offline"
