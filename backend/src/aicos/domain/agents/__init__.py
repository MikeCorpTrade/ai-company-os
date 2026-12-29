"""Agents : modèle, validation du profil et persistance (TS-028), statuts runtime (TS-020).

Les instructions versionnées (TS-035) sont dans ``instructions``, le contrôle
des permissions (TS-036) dans ``permissions``, le modèle LLM (TS-037) dans ``model_config``."""

from aicos.domain.agents.enums import AgentLevel, AgentState, AgentStatus, StatusSource
from aicos.domain.agents.errors import (
    AgentDisabledError,
    AgentError,
    AgentHasSubordinatesError,
    AgentNameTakenError,
    AgentNotFoundError,
    AgentVersionConflictError,
    InstructionIntegrityError,
    InstructionVersionNotFoundError,
    InvalidAgentError,
    InvalidStatusTransitionError,
    InvalidSupervisorError,
    ModelRefusedError,
    PermissionAlreadyGrantedError,
    PermissionAlreadyRevokedError,
    PermissionNotFoundError,
)
from aicos.domain.agents.model import (
    Agent,
    AgentInstructionVersion,
    AgentModelConfig,
    AgentPermission,
    AgentStatusEvent,
)
from aicos.domain.agents.profile import AgentProfile, AgentRecord
from aicos.domain.agents.repository import AgentRepository
from aicos.domain.agents.runtime import record_heartbeat
from aicos.domain.agents.status import change_status

__all__ = [
    "Agent",
    "AgentDisabledError",
    "AgentError",
    "AgentHasSubordinatesError",
    "AgentInstructionVersion",
    "AgentLevel",
    "AgentModelConfig",
    "AgentNameTakenError",
    "AgentNotFoundError",
    "AgentPermission",
    "AgentProfile",
    "AgentRecord",
    "AgentRepository",
    "AgentState",
    "AgentStatus",
    "AgentStatusEvent",
    "AgentVersionConflictError",
    "InstructionIntegrityError",
    "InstructionVersionNotFoundError",
    "InvalidAgentError",
    "InvalidStatusTransitionError",
    "InvalidSupervisorError",
    "ModelRefusedError",
    "PermissionAlreadyGrantedError",
    "PermissionAlreadyRevokedError",
    "PermissionNotFoundError",
    "StatusSource",
    "change_status",
    "record_heartbeat",
]
