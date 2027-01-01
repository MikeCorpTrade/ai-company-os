"""Matrice des transitions d'une tâche (ADR-0021 §2, ADR-0023 §1). Toute paire absente est refusée.

``blocked → in_progress`` ne sert qu'au moteur, pour reprendre un run lui-même ``blocked``. Une
tâche bloquée par le CEO ou par une règle n'a plus de run : elle repasse par ``assigned``.
"""

from collections.abc import Mapping

from aicos.domain.tasks.enums import TaskStatus as S
from aicos.domain.tasks.enums import TransitionSource

_CEO = TransitionSource.CEO
_AGENT = TransitionSource.AGENT
_RULE = TransitionSource.RULE
_RUNTIME = TransitionSource.RUNTIME

TRANSITIONS: Mapping[tuple[S, S], frozenset[TransitionSource]] = {
    (S.BACKLOG, S.PENDING): frozenset({_CEO}),
    (S.BACKLOG, S.CANCELLED): frozenset({_CEO}),
    (S.PENDING, S.BACKLOG): frozenset({_CEO}),
    (S.PENDING, S.ASSIGNED): frozenset({_CEO}),
    (S.PENDING, S.CANCELLED): frozenset({_CEO}),
    (S.ASSIGNED, S.PENDING): frozenset({_CEO}),
    (S.ASSIGNED, S.IN_PROGRESS): frozenset({_RUNTIME}),
    (S.ASSIGNED, S.BLOCKED): frozenset({_CEO, _RULE}),
    (S.ASSIGNED, S.CANCELLED): frozenset({_CEO}),
    (S.IN_PROGRESS, S.WAITING_APPROVAL): frozenset({_RUNTIME}),
    (S.IN_PROGRESS, S.BLOCKED): frozenset({_CEO, _RULE, _RUNTIME}),
    (S.IN_PROGRESS, S.FAILED): frozenset({_RUNTIME}),
    (S.IN_PROGRESS, S.CANCELLED): frozenset({_CEO, _RUNTIME}),
    (S.WAITING_APPROVAL, S.ASSIGNED): frozenset({_CEO}),
    (S.WAITING_APPROVAL, S.BLOCKED): frozenset({_RULE}),
    (S.WAITING_APPROVAL, S.COMPLETED): frozenset({_CEO}),
    (S.WAITING_APPROVAL, S.CANCELLED): frozenset({_CEO}),
    (S.BLOCKED, S.PENDING): frozenset({_CEO}),
    (S.BLOCKED, S.ASSIGNED): frozenset({_CEO}),
    (S.BLOCKED, S.IN_PROGRESS): frozenset({_RUNTIME}),
    (S.BLOCKED, S.CANCELLED): frozenset({_CEO, _RUNTIME}),
    (S.FAILED, S.PENDING): frozenset({_CEO, _AGENT}),
}


def is_allowed(current: S, to: S, source: TransitionSource) -> bool:
    return source in TRANSITIONS.get((current, to), frozenset())


def needs_reason(current: S, to: S) -> bool:
    """Un arrêt, un rejet et une relance s'expliquent."""
    return to in {S.BLOCKED, S.FAILED, S.CANCELLED} or (current, to) in {
        (S.WAITING_APPROVAL, S.ASSIGNED),
        (S.FAILED, S.PENDING),
    }
