"""Réglages des baux et de la reprise (ADR-0020 §6)."""

import random
from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class RunPolicy:
    """Valeurs initiales de l'ADR-0020, modifiables par ``AICOS_RUN_*``."""

    lease: timedelta = timedelta(seconds=60)
    # Délai après l'échéance avant qu'un run soit repris.
    margin: timedelta = timedelta(seconds=10)
    # Échecs, et non tentatives : attendre un quota n'est pas un échec (ADR-0021 §3).
    max_failures: int = 3
    backoff_base: timedelta = timedelta(seconds=10)
    backoff_max: timedelta = timedelta(minutes=5)

    def backoff(self, failures: int) -> timedelta:
        """Délai avant le prochain essai : doublé à chaque échec, plafonné, réduit d'au plus 20 %.

        L'aléa évite que plusieurs runs interrompus ensemble repartent ensemble.
        """
        # Exposant borné : au-delà, le plafond est toujours atteint.
        delay = min(self.backoff_base * 2 ** min(failures - 1, 30), self.backoff_max)
        return delay * random.uniform(0.8, 1)  # noqa: S311 : aucun enjeu de sécurité
