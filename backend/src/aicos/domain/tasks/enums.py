"""Énumérations des tâches, stockées en ``varchar`` + ``CHECK``."""

from enum import StrEnum


class TaskStatus(StrEnum):
    BACKLOG = "backlog"
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    WAITING_APPROVAL = "waiting_approval"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(StrEnum):
    """Priorité choisie par le CEO ; le run de la tâche la reprend."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class TransitionSource(StrEnum):
    """Qui demande la transition (ADR-0021 §2, ADR-0023 §1)."""

    # Commande du CEO, par l'API. Un outil d'agent n'utilise jamais cette valeur.
    CEO = "ceo"
    # Agent qui relance une tâche en échec, par ``TaskRepository.retry_as_agent`` seulement.
    AGENT = "agent"
    # Règle interne d'E3, par exemple l'agent désactivé (TASK-045).
    RULE = "rule"
    # Moteur d'exécution (E4).
    RUNTIME = "runtime"


class TaskEventType(StrEnum):
    """Mutations enregistrées dans ``task_events`` (TS-022). Une story qui en ajoute une complète
    cette liste."""

    CREATED = "created"
    # Assignation et réassignation.
    ASSIGNED = "assigned"
    CANCELLED = "cancelled"
    RELAUNCHED = "relaunched"
    # Toute autre transition.
    STATUS_CHANGED = "status_changed"
    DELIVERABLE_SUBMITTED = "deliverable_submitted"
    DELIVERABLE_APPROVED = "deliverable_approved"
    DELIVERABLE_REJECTED = "deliverable_rejected"


class DeliverableKind(StrEnum):
    # Résultat documenté : son résumé suffit.
    RESULT = "result"
    # Contenu désigné par ``reference``.
    DOCUMENT = "document"


class ReviewStatus(StrEnum):
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
