"""Erreurs de domaine des runs."""

from uuid import UUID


class RunError(Exception):
    """Base des erreurs de domaine des runs."""


class RunRefusedError(RunError):
    """Aucun run créé. ``code`` est stable : E3 en fait le motif de blocage de la tâche."""

    def __init__(self, agent_id: UUID, code: str) -> None:
        self.agent_id = agent_id
        self.code = code
        super().__init__(f"Run refusé pour l'agent {agent_id} : {code}")


class RunNotFinishedError(RunError):
    """La tâche a déjà un run non terminé, confié à un autre agent ou en cours d'arrêt."""

    def __init__(self, task_id: UUID) -> None:
        self.task_id = task_id
        super().__init__(f"Un run de cette tâche n'est pas terminé : {task_id}")
