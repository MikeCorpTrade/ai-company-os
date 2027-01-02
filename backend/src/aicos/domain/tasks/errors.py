"""Erreurs de domaine des tâches. Aucun message ne recopie un texte saisi."""

from enum import StrEnum
from uuid import UUID

from aicos.domain.tasks.enums import TaskStatus, TransitionSource


class TaskError(Exception):
    """Base des erreurs de domaine des tâches."""


class TaskNotFoundError(TaskError):
    def __init__(self, task_id: UUID) -> None:
        self.task_id = task_id
        super().__init__(f"Tâche introuvable : {task_id}")


class BusinessUnitNotFoundError(TaskError):
    def __init__(self) -> None:
        super().__init__("Business Unit introuvable")


class CreationKeyReusedError(TaskError):
    """Cette clé d'idempotence a déjà servi à créer une tâche au contenu différent."""

    def __init__(self) -> None:
        super().__init__("Clé d'idempotence déjà utilisée pour une autre demande")


class TaskVersionConflictError(TaskError):
    """La tâche a changé depuis la lecture de l'appelant (futur 409)."""

    def __init__(self, task_id: UUID, *, expected: int | None, current: int) -> None:
        self.task_id = task_id
        self.expected = expected
        self.current = current
        super().__init__(
            f"Conflit de version sur la tâche {task_id} : attendue {expected}, actuelle {current}"
        )


class InvalidTaskTransitionError(TaskError):
    """Transition absente de la matrice, ou interdite à ce demandeur (ADR-0021 §2)."""

    def __init__(
        self, task_id: UUID, *, current: TaskStatus, to: TaskStatus, source: TransitionSource
    ) -> None:
        self.task_id = task_id
        self.current = current
        self.to = to
        self.source = source
        super().__init__(
            f"Transition interdite pour la tâche {task_id} : {current} → {to} par {source}"
        )


class Requirement(StrEnum):
    """Ce qui manque à une transition par ailleurs permise."""

    AGENT = "agent"
    REASON = "reason"
    DELIVERABLE = "deliverable"


class TaskRequirementError(TaskError):
    def __init__(self, requirement: Requirement) -> None:
        self.requirement = requirement
        super().__init__(f"Élément manquant pour cette transition : {requirement}")


class DeliverablePendingError(TaskError):
    """Un livrable de cette tâche attend déjà une décision."""

    def __init__(self, task_id: UUID) -> None:
        self.task_id = task_id
        super().__init__(f"Un livrable attend déjà une décision : {task_id}")


class AgentNotAuthorizedError(TaskError):
    """L'agent n'a pas la capacité exigée dans la Business Unit de la tâche."""

    def __init__(self, agent_id: UUID) -> None:
        self.agent_id = agent_id
        super().__init__(f"Agent non autorisé dans la Business Unit de la tâche : {agent_id}")
