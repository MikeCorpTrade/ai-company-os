"""Agents : modèle, validation du profil et persistance (TS-028), statuts runtime (TS-020).

Les instructions versionnées (TS-035) sont dans ``instructions``."""

from aicos.domain.agents.enums import AgentLevel, AgentStatus, StatusSource
from aicos.domain.agents.errors import (
    AgentError,
    AgentNameTakenError,
    AgentNotFoundError,
    AgentVersionConflictError,
    InstructionIntegrityError,
    InstructionVersionNotFoundError,
    InvalidAgentError,
    InvalidStatusTransitionError,
    InvalidSupervisorError,
)
from aicos.domain.agents.model import Agent, AgentInstructionVersion, AgentStatusEvent
from aicos.domain.agents.profile import AgentProfile, AgentRecord
from aicos.domain.agents.repository import AgentRepository
from aicos.domain.agents.runtime import record_heartbeat
from aicos.domain.agents.status import change_status

__all__ = [
    "Agent",
    "AgentError",
    "AgentInstructionVersion",
    "AgentLevel",
    "AgentNameTakenError",
    "AgentNotFoundError",
    "AgentProfile",
    "AgentRecord",
    "AgentRepository",
    "AgentStatus",
    "AgentStatusEvent",
    "AgentVersionConflictError",
    "InstructionIntegrityError",
    "InstructionVersionNotFoundError",
    "InvalidAgentError",
    "InvalidStatusTransitionError",
    "InvalidSupervisorError",
    "StatusSource",
    "change_status",
    "record_heartbeat",
]
