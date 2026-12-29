"""Erreurs de domaine des agents. Aucun message ne recopie les valeurs refusées."""

from collections.abc import Mapping
from uuid import UUID

from aicos.domain.agents.enums import AgentStatus
from aicos.domain.llm_catalog import ModelState


class AgentError(Exception):
    """Base des erreurs de domaine des agents."""


class InvalidAgentError(AgentError, ValueError):
    """Donnée refusée par la validation ; ``errors`` associe chaque champ à son motif."""

    def __init__(self, errors: Mapping[str, str]) -> None:
        self.errors = dict(errors)
        details = " ; ".join(f"{field} : {reason}" for field, reason in self.errors.items())
        super().__init__(f"Agent invalide ({details})")


class AgentNotFoundError(AgentError):
    """Agent inexistant, ou supprimé pour une opération qui exclut les supprimés."""

    def __init__(self, agent_id: UUID) -> None:
        self.agent_id = agent_id
        super().__init__(f"Agent introuvable : {agent_id}")


class AgentVersionConflictError(AgentError):
    """Le profil a changé depuis la lecture de l'appelant (futur 409, US-012 CA3)."""

    def __init__(self, agent_id: UUID, *, expected: int, current: int) -> None:
        self.agent_id = agent_id
        self.expected = expected
        self.current = current
        super().__init__(
            f"Conflit de version sur l'agent {agent_id} : attendue {expected}, actuelle {current}"
        )


class AgentNameTakenError(AgentError):
    """Un agent non supprimé porte déjà ce nom (casse ignorée)."""

    def __init__(self) -> None:
        super().__init__("Un agent non supprimé porte déjà ce nom")


class InvalidSupervisorError(AgentError):
    """Superviseur inexistant, supprimé, identique à l'agent ou créant une boucle."""


class InvalidStatusTransitionError(AgentError):
    """Transition de statut absente de la matrice (ADR-0020)."""

    def __init__(self, agent_id: UUID, *, current: AgentStatus, to: AgentStatus) -> None:
        self.agent_id = agent_id
        self.current = current
        self.to = to
        super().__init__(f"Transition interdite pour l'agent {agent_id} : {current} → {to}")


class InstructionVersionNotFoundError(AgentError):
    """Version d'instructions inexistante, ou appartenant à un autre agent."""

    def __init__(self, version_id: UUID) -> None:
        self.version_id = version_id
        super().__init__(f"Version d'instructions introuvable : {version_id}")


class InstructionIntegrityError(AgentError):
    """Le contenu lu ne correspond plus à son hash : il ne doit être ni servi, ni activé."""

    def __init__(self, version_id: UUID) -> None:
        self.version_id = version_id
        super().__init__(f"Version d'instructions altérée : {version_id}")


class PermissionAlreadyGrantedError(AgentError):
    """L'agent a déjà cette capacité dans cette Business Unit."""

    def __init__(self) -> None:
        super().__init__("Permission déjà accordée")


class PermissionNotFoundError(AgentError):
    """Permission inexistante, ou appartenant à un autre agent."""

    def __init__(self, permission_id: UUID) -> None:
        self.permission_id = permission_id
        super().__init__(f"Permission introuvable : {permission_id}")


class PermissionAlreadyRevokedError(AgentError):
    """Une révocation est définitive : pour rendre l'accès, il faut une nouvelle attribution."""

    def __init__(self, permission_id: UUID) -> None:
        self.permission_id = permission_id
        super().__init__(f"Permission déjà révoquée : {permission_id}")


class ModelRefusedError(AgentError):
    """Modèle absent, inconnu, désactivé ou payant. Aucun autre n'est choisi à sa place."""

    def __init__(self, state: ModelState) -> None:
        self.state = state
        super().__init__(f"Modèle refusé ({state})")


class AgentDisabledError(AgentError):
    """Agent désactivé : aucune tâche ni aucun run ne peut lui être confié."""

    def __init__(self, agent_id: UUID) -> None:
        self.agent_id = agent_id
        super().__init__(f"Agent désactivé : {agent_id}")


class AgentHasSubordinatesError(AgentError):
    """Suppression refusée : l'agent supervise encore des agents non supprimés."""

    def __init__(self, agent_id: UUID) -> None:
        self.agent_id = agent_id
        super().__init__(f"L'agent {agent_id} supervise encore d'autres agents")
